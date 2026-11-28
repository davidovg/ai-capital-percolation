"""
download_fireweather_refinitiv.py — VSIM'26 extension: crash-timing data
=========================================================================
Run on the machine with LSEG Workspace logged in:   pip install lseg-data

Pulls the inputs for the fire-weather index, one block per layer:
  A. FOREST   daily prices for the AI equity complex + controls
              -> rolling correlation network (kappa, giant component)
  B. WIND     CDS curves (1y/3y/5y/10y) incl. ORCL; BDC prices & NAV;
              rates, VIX, MOVE, DXY, HY index; PJM power fwd; DRAM spot
  C. FUEL     quarterly fundamentals -> dynamic dryness per node
  D. WALL     bond maturity schedule per issuer -> refinancing wall
  E. SPARKS   implied vol / skew / short interest (entitlement-dependent)

Every field and RIC is tried from a candidate list; the first that returns
data wins and the resolution is logged to outputs/fireweather_resolution.csv.
Anything that fails is listed at the end so you can fix RICs in one pass.

Outputs -> rft_fire/  ->  prices.csv, cds_curves.csv, bdc.csv, macro.csv,
                          fundamentals.csv, maturity_wall.csv, sparks.csv
"""

import os
import datetime as dt
import numpy as np
import pandas as pd

try:
    import lseg.data as ld
except ImportError:
    import refinitiv.data as ld

START  = "2018-01-01"           # long enough to include 2020 and 2022 fires
END    = dt.date.today().isoformat()
OUTDIR = "rft_fire"
os.makedirs(OUTDIR, exist_ok=True)
FAILED, RESOLVED = [], []

# --------------------------------------------------------------------------- #
# A. FOREST — the AI equity complex (verify .O/.N suffixes in Workspace)
# --------------------------------------------------------------------------- #
UNIVERSE = {
    # semis & memory
    "NVDA.O": "semi", "AMD.O": "semi", "AVGO.O": "semi", "MU.O": "semi",
    "MRVL.O": "semi", "ARM.O": "semi", "TSM.N": "semi", "ASML.O": "semi",
    "000660.KS": "semi", "005930.KS": "semi",
    # hyperscalers
    "MSFT.O": "hyper", "AMZN.O": "hyper", "GOOGL.O": "hyper", "META.O": "hyper",
    "ORCL.N": "hyper",
    # neoclouds / infra
    "CRWV.O": "neo", "NBIS.O": "neo", "SMCI.O": "infra", "DELL.N": "infra",
    "ANET.N": "infra", "VRT.N": "infra", "BE.N": "infra",
    # power
    "VST.N": "power", "CEG.O": "power", "NRG.N": "power", "GEV.N": "power",
    # data-centre REITs
    "EQIX.O": "reit", "DLR.N": "reit",
    # private credit / lenders / sponsors
    "OWL.N": "lender", "ARES.N": "lender", "BX.N": "lender", "ARCC.O": "bdc",
    "BXSL.N": "bdc", "OBDC.N": "bdc", "9984.T": "lender",
    # AI software
    "PLTR.O": "soft", "NOW.N": "soft", "SNOW.N": "soft", "DDOG.O": "soft",
    # controls (no AI-infra financing exposure)
    "CSCO.O": "ctl", "IBM.N": "ctl", "INTU.O": "ctl", "ADBE.O": "ctl",
    "T.N": "ctl", "VZ.N": "ctl",
}
PRICE_FIELDS = ["TRDPRC_1", "CLOSE", "TR.PriceClose"]

# --------------------------------------------------------------------------- #
# B. WIND — CDS curves, BDC NAV, macro
# --------------------------------------------------------------------------- #
CDS_NAMES = ["ORCL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "AMD", "IBM",
             "CSCO", "INTU", "T", "VZ", "DELL", "CRWV"]
CDS_TENORS = ["1Y", "3Y", "5Y", "10Y"]
def cds_candidates(tic, tenor):
    # Refinitiv composite conventions vary by entitlement — VERIFY on first run
    return [f"{tic}{tenor}USAX=R", f"{tic}{tenor}USAC=R", f"{tic}{tenor}USAM=MG",
            f"{tic}{tenor}USAX=MP"]
CDS_FIELDS = ["MID_SPREAD", "PRIMACT_1", "TRDPRC_1", "CLOSE"]

BDC = ["ARCC.O", "BXSL.N", "OBDC.N", "FSK.N", "MAIN.N", "GBDC.O"]
BDC_NAV_FIELDS = ["TR.BookValuePerShare", "TR.NAVPerShare", "TR.TangibleBookValuePerShare"]

MACRO = {
    "US2Y": ["US2YT=RR"], "US10Y": ["US10YT=RR"], "VIX": [".VIX"], "MOVE": [".MOVE"],
    "DXY": [".DXY"], "HY_INDEX": [".MERH0A0", ".MERH0A0TR"],
    "IG_INDEX": [".MERC0A0"], "SOX": [".SOX"], "NDX": [".NDX"],
    "PJM_WEST_FWD": ["PJMWHRTDA=", "PJMWHRTC=W"],           # verify
    "DRAM_DDR5_SPOT": ["DRAMDDR5-16G=", "DDR5-16G8GB=DXC"],    # verify (DRAMeXchange)
}
MACRO_FIELDS = ["TRDPRC_1", "CLOSE", "CF_LAST", "PRIMACT_1", "RY"]

# --------------------------------------------------------------------------- #
# C. FUEL — quarterly fundamentals for the 14 nodes
# --------------------------------------------------------------------------- #
NODES = {"NVDA.O": "NVDA", "AMD.O": "AMD", "MSFT.O": "MSFT", "GOOGL.O": "GOOGL",
         "AMZN.O": "AMZN", "META.O": "META", "ORCL.N": "ORCL", "CRWV.O": "CRWV",
         "NBIS.O": "NEBIUS", "9984.T": "SOFTBANK", "OWL.N": "PRIVCRED_PROXY"}
FUND_FIELDS = {
    "revenue":  ["TR.TotalRevenue", "TR.Revenue"],
    "ocf":      ["TR.NetCashFlowFromOperatingActivities", "TR.CashFromOperatingActivities", "TR.CashFlowFromOperations"],
    "capex":    ["TR.CapitalExpenditures", "TR.CapexTotal", "TR.PurchaseOfFixedAssets"],
    "interest": ["TR.InterestExpense", "TR.InterestExpenseNet"],
    "debt":     ["TR.TotalDebtOutstanding", "TR.TotalDebt"],
    "cash":     ["TR.CashAndSTInvestments", "TR.Cash"],
    "equity":   ["TR.TotalEquity", "TR.ShareholdersEquity"],
    "leases":   ["TR.OperatingLeaseLiabilities", "TR.TotalOperatingLeases"],
}

# --------------------------------------------------------------------------- #
# D. WALL — bond maturities per issuer
# --------------------------------------------------------------------------- #
WALL_ISSUERS = ["ORCL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "CRWV", "DELL", "AMD"]

# --------------------------------------------------------------------------- #
# E. SPARKS — implied vol / skew / short interest (entitlement-dependent)
# --------------------------------------------------------------------------- #
SPARK_NAMES = ["ORCL.N", "CRWV.O", "NVDA.O", "MSFT.O", "NBIS.O", "OWL.N"]
IV_FIELDS   = ["TR.30DayATMImpliedVolatility", "TR.ImpliedVolatility30D", "TR.IVOL30D"]
SKEW_FIELDS = ["TR.25DeltaSkew30D", "TR.PutCallSkew30D"]
SI_FIELDS   = ["TR.ShortInterestPct", "TR.ShortInterest", "TR.SharesShort"]


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def hist(ric, fields, start=START, end=END, interval="daily"):
    for f in fields:
        try:
            h = ld.get_history(universe=ric, fields=[f], start=start, end=end, interval=interval)
            s = pd.to_numeric(h.iloc[:, 0], errors="coerce").dropna()
            if len(s) > 10:
                s.index = pd.to_datetime(s.index)
                RESOLVED.append((ric, f, len(s)))
                return s.sort_index()
        except Exception:
            continue
    FAILED.append((ric, "|".join(fields)))
    return None


def first_ok(cands, fields, **kw):
    for ric in cands:
        s = hist(ric, fields, **kw)
        if s is not None:
            return s, ric
    return None, None


def quarterly(ric, fields):
    """get_data with a quarterly period range; tries field candidates."""
    for f in fields:
        try:
            d, err = ld.get_data(universe=[ric], fields=[f, f + ".date"],
                                 parameters={"SDate": "2018-01-01", "EDate": END,
                                             "Frq": "FQ", "Period": "FQ0"})
            df = pd.DataFrame(d)
            if df.shape[0] > 2:
                dates = pd.to_datetime(df.iloc[:, -1], errors="coerce")
                vals = pd.to_numeric(df.iloc[:, 1], errors="coerce")
                s = pd.Series(vals.values, index=dates).dropna().sort_index()
                RESOLVED.append((ric, f, len(s)))
                return s
        except Exception:
            continue
    FAILED.append((ric, "|".join(fields)))
    return None


# --------------------------------------------------------------------------- #
def main():
    ld.open_session()

    # A. forest
    px = {}
    for ric in UNIVERSE:
        s = hist(ric, PRICE_FIELDS)
        if s is not None:
            px[ric] = s
    PX = pd.DataFrame(px).sort_index()
    PX.to_csv(os.path.join(OUTDIR, "prices.csv"))
    pd.Series(UNIVERSE).to_csv(os.path.join(OUTDIR, "universe_classes.csv"))
    print(f"A. prices: {PX.shape[1]}/{len(UNIVERSE)} names")

    # B1. CDS curves
    cds = {}
    for tic in CDS_NAMES:
        for ten in CDS_TENORS:
            s, ric = first_ok(cds_candidates(tic, ten), CDS_FIELDS)
            if s is not None:
                cds[f"{tic}_{ten}"] = s
    pd.DataFrame(cds).sort_index().to_csv(os.path.join(OUTDIR, "cds_curves.csv"))
    print(f"B1. CDS series: {len(cds)}  (ORCL present: {any(k.startswith('ORCL') for k in cds)})")

    # B2. BDC price and NAV -> discount
    bdc = {}
    for ric in BDC:
        p = hist(ric, PRICE_FIELDS)
        nav = quarterly(ric, BDC_NAV_FIELDS)
        if p is not None and nav is not None:
            bdc[ric + "_px"] = p
            bdc[ric + "_nav"] = nav.reindex(p.index, method="ffill")
    pd.DataFrame(bdc).sort_index().to_csv(os.path.join(OUTDIR, "bdc.csv"))
    print(f"B2. BDC pairs: {len(bdc)//2}")

    # B3. macro
    mac = {}
    for name, cands in MACRO.items():
        s, ric = first_ok(cands, MACRO_FIELDS)
        if s is not None:
            mac[name] = s
    pd.DataFrame(mac).sort_index().to_csv(os.path.join(OUTDIR, "macro.csv"))
    print(f"B3. macro: {list(mac)}")

    # C. fundamentals
    rows = []
    for ric, node in NODES.items():
        for k, fields in FUND_FIELDS.items():
            s = quarterly(ric, fields)
            if s is not None:
                for d, v in s.items():
                    rows.append({"node": node, "date": d, "item": k, "value": v})
    FU = pd.DataFrame(rows)
    if not FU.empty:
        FU = FU.pivot_table(index=["node", "date"], columns="item", values="value")
        FU.to_csv(os.path.join(OUTDIR, "fundamentals.csv"))
        print(f"C. fundamentals: {FU.index.get_level_values(0).nunique()} nodes, items {list(FU.columns)}")

    # D. maturity wall — minimal filter (the earlier CurrencyCode error)
    wall = []
    for tic in WALL_ISSUERS:
        try:
            res = ld.discovery.search(
                view=ld.discovery.Views.GOV_CORP_INSTRUMENTS,
                filter=f"IssuerTicker eq '{tic}' and IsActive eq true",
                select="RIC,ISIN,DocumentTitle,MaturityDate,FaceIssuedTotal,IssuerTicker",
                top=500)
            df = pd.DataFrame(res.data.df) if hasattr(res, "data") else pd.DataFrame(res)
            if df.empty:
                FAILED.append((tic, "search")); continue
            df["MaturityDate"] = pd.to_datetime(df["MaturityDate"], errors="coerce")
            df["FaceIssuedTotal"] = pd.to_numeric(df["FaceIssuedTotal"], errors="coerce")
            df = df.dropna(subset=["MaturityDate", "FaceIssuedTotal"])
            df["usd"] = df["DocumentTitle"].astype(str).str.contains("USD", na=False)
            df["issuer"] = tic
            wall.append(df)
        except Exception as e:
            FAILED.append((tic, f"search: {e}"))
    if wall:
        W = pd.concat(wall, ignore_index=True)
        W.to_csv(os.path.join(OUTDIR, "maturity_wall.csv"), index=False)
        yr = W[W.usd].assign(year=W.MaturityDate.dt.year).groupby(["issuer", "year"])["FaceIssuedTotal"].sum() / 1e9
        yr.unstack(0).round(1).to_csv(os.path.join(OUTDIR, "maturity_wall_by_year_bn.csv"))
        print("D. maturity wall built")

    # E. sparks
    sp = {}
    for ric in SPARK_NAMES:
        for lab, flds in [("iv", IV_FIELDS), ("skew", SKEW_FIELDS)]:
            s = hist(ric, flds)
            if s is not None:
                sp[f"{ric}_{lab}"] = s
        si = quarterly(ric, SI_FIELDS)
        if si is not None:
            sp[f"{ric}_si"] = si
    if sp:
        pd.DataFrame(sp).sort_index().to_csv(os.path.join(OUTDIR, "sparks.csv"))
        print(f"E. sparks: {list(sp)}")

    pd.DataFrame(RESOLVED, columns=["ric", "field", "obs"]).to_csv(
        os.path.join(OUTDIR, "fireweather_resolution.csv"), index=False)
    ld.close_session()

    print("\n=== FAILED (fix RICs/fields and rerun; everything else is saved) ===")
    for r, f in FAILED:
        print(f"  {r:22s} {f}")
    print(f"\nSaved -> {OUTDIR}/")


if __name__ == "__main__":
    main()
