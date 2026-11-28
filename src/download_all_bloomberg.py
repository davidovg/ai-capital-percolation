"""
download_all_bloomberg.py — ONE pull for the VSIM paper refresh (Bloomberg Desktop API)
=====================================================================================
Run on the terminal machine (logged in, DAPI on localhost:8194):

    pip install blpapi --index-url https://blpapi.bloomberg.com/repository/releases/python/simple/
    python download_all_bloomberg.py            # everything
    python download_all_bloomberg.py prices cds  # only some blocks

Writes exactly the files the analysis scripts already consume, so nothing
downstream changes:

  rft_fire/prices.csv              -> fire_weather.py, bridge_test.py, merton_dd.py
  rft_fire/universe_classes.csv    -> fire_weather.py
  rft_fire/mktcap.csv              -> (optional) merton_dd.py E = market cap
  rft_fire/cds_curves.csv          -> fire_weather.py   (cols <TIC>_<TENOR>, + *_DRSK fallbacks)
  rft_fire/macro.csv               -> fire_weather.py
  rft_fire/bdc.csv                 -> fire_weather.py   (cols <TIC>_px, <TIC>_nav)
  rft_fire/fundamentals.csv        -> fire_weather.py, merton_dd.py  (node,date,item -> $bn)
  rft_fire/maturity_wall_by_year_bn.csv -> fire_weather.py
  rft_fire/sparks.csv              -> fire_weather.py   (cols *_iv, *_skew, *_si)
  bbg_bonds/bond_static.csv, bond_history_raw.csv, spreads_panel.csv -> dd_spreads.py

Everything is tried from candidate lists (tickers and fields); the first that
returns data wins; resolution and failures are written to rft_fire/
bbg_resolution.csv and printed at the end. Fix a failed CDS ticker by opening
CDSW <GO> on the name and pasting the exact ticker into CDS_TICKERS.

Manual bonds (CoreWeave notes if BOND_CHAIN misses them, Beignet/Hyperion
144A, Vantage/Stargate paper): put ISINs in bonds_manual.csv
    isin,issuer,ai,node
    US21873SAA37,CRWV,1,CRWV          <- example row format; verify the ISIN in DES
"""

import os, sys, datetime as dt
import numpy as np, pandas as pd

try:
    import blpapi
except ImportError:
    raise SystemExit("blpapi not installed:  pip install blpapi --index-url "
                     "https://blpapi.bloomberg.com/repository/releases/python/simple/")

START = "20180101"
END = dt.date.today().strftime("%Y%m%d")
FIRE, BONDS = "rft_fire", "bbg_bonds"
NODE_TABLE = "outputs/node_table.csv"      # circularity per node (graph output), for the panel
MANUAL = "bonds_manual.csv"
MIN_FACE, MAX_BONDS_PER_ISSUER = 300e6, 12
for d in (FIRE, BONDS):
    os.makedirs(d, exist_ok=True)
RESOLVED, FAILED = [], []

# =========================================================================== #
# UNIVERSE  (canonical column name -> Bloomberg ticker).  Canonical names are
# the RIC-style names the analysis scripts already use; do not rename them.
# =========================================================================== #
PRICES = {
    # semis & memory
    "NVDA.O": ("NVDA US Equity", "semi"), "AMD.O": ("AMD US Equity", "semi"),
    "AVGO.O": ("AVGO US Equity", "semi"), "MU.O": ("MU US Equity", "semi"),
    "MRVL.O": ("MRVL US Equity", "semi"), "ARM.O": ("ARM US Equity", "semi"),
    "TSM.N": ("TSM US Equity", "semi"), "ASML.O": ("ASML US Equity", "semi"),
    "000660.KS": ("000660 KS Equity", "semi"), "005930.KS": ("005930 KS Equity", "semi"),
    # hyperscalers
    "MSFT.O": ("MSFT US Equity", "hyper"), "AMZN.O": ("AMZN US Equity", "hyper"),
    "GOOGL.O": ("GOOGL US Equity", "hyper"), "META.O": ("META US Equity", "hyper"),
    "ORCL.N": ("ORCL US Equity", "hyper"),
    # neoclouds & contagion set (Oct-Nov 2026)
    "CRWV.O": ("CRWV US Equity", "neo"), "NBIS.O": ("NBIS US Equity", "neo"),
    "APLD.O": ("APLD US Equity", "neo"), "IREN.O": ("IREN US Equity", "neo"),
    "CORZ.O": ("CORZ US Equity", "neo"),
    # servers / networking / power / REITs
    "SMCI.O": ("SMCI US Equity", "infra"), "DELL.N": ("DELL US Equity", "infra"),
    "ANET.N": ("ANET US Equity", "infra"), "VRT.N": ("VRT US Equity", "infra"),
    "BE.N": ("BE US Equity", "infra"),
    "VST.N": ("VST US Equity", "power"), "CEG.O": ("CEG US Equity", "power"),
    "NRG.N": ("NRG US Equity", "power"), "GEV.N": ("GEV US Equity", "power"),
    "EQIX.O": ("EQIX US Equity", "reit"), "DLR.N": ("DLR US Equity", "reit"),
    # capital providers
    "OWL.N": ("OWL US Equity", "lender"), "ARES.N": ("ARES US Equity", "lender"),
    "BX.N": ("BX US Equity", "lender"), "9984.T": ("9984 JP Equity", "lender"),
    "ARCC.O": ("ARCC US Equity", "bdc"), "BXSL.N": ("BXSL US Equity", "bdc"),
    "OBDC.N": ("OBDC US Equity", "bdc"),
    # AI software
    "PLTR.O": ("PLTR US Equity", "soft"), "NOW.N": ("NOW US Equity", "soft"),
    "SNOW.N": ("SNOW US Equity", "soft"), "DDOG.O": ("DDOG US Equity", "soft"),
    # controls (no AI-infra financing exposure)
    "CSCO.O": ("CSCO US Equity", "ctl"), "IBM.N": ("IBM US Equity", "ctl"),
    "INTU.O": ("INTU US Equity", "ctl"), "ADBE.O": ("ADBE US Equity", "ctl"),
    "T.N": ("T US Equity", "ctl"), "VZ.N": ("VZ US Equity", "ctl"),
    "SAP.DE": ("SAP GR Equity", "ctl"),
}
# listed deal-graph nodes: ticker root -> bbg equity (fundamentals, Merton, sparks)
NODES = {"NVDA": "NVDA US Equity", "AMD": "AMD US Equity", "MSFT": "MSFT US Equity",
         "GOOGL": "GOOGL US Equity", "AMZN": "AMZN US Equity", "META": "META US Equity",
         "ORCL": "ORCL US Equity", "CRWV": "CRWV US Equity", "NBIS": "NBIS US Equity",
         "SOFTBANK": "9984 JP Equity", "OWL": "OWL US Equity", "DELL": "DELL US Equity"}

# CDS: name -> candidate ticker patterns ({T} = tenor). Verify failures in CDSW <GO>.
CDS_TICKERS = {
    "ORCL": ["ORCL CDS USD SR {T} D14 Corp", "ORCL CDS USD SR {T} D14 CBIN Corp"],
    "CRWV": ["CRWV CDS USD SR {T} D14 Corp", "COREWV CDS USD SR {T} D14 Corp", "CRWV CDS USD SR {T} D14 CBIN Corp"],
    "NVDA": ["NVDA CDS USD SR {T} D14 Corp", "NVDA CDS USD SR {T} D14 CBIN Corp"],
    "MSFT": ["MSFT CDS USD SR {T} D14 Corp"], "AMZN": ["AMZN CDS USD SR {T} D14 Corp"],
    "GOOGL": ["GOOGL CDS USD SR {T} D14 Corp", "GOOG CDS USD SR {T} D14 Corp"],
    "META": ["META CDS USD SR {T} D14 Corp", "FB CDS USD SR {T} D14 Corp"],
    "AMD": ["AMD CDS USD SR {T} D14 Corp"], "DELL": ["DELL CDS USD SR {T} D14 Corp"],
    "SOFTBANK": ["SOFTBK CDS USD SR {T} D14 Corp", "SOFTBK CDS JPY SR {T} D14 Corp", "SBG CDS USD SR {T} D14 Corp"],
    "IBM": ["IBM CDS USD SR {T} D14 Corp"], "CSCO": ["CSCO CDS USD SR {T} D14 Corp"],
    "INTU": ["INTU CDS USD SR {T} D14 Corp"], "T": ["T CDS USD SR {T} D14 Corp"],
    "VZ": ["VZ CDS USD SR {T} D14 Corp"],
}
CDS_TENORS = ["1Y", "3Y", "5Y", "10Y"]
CDS_FIELDS = ["PX_LAST", "PX_MID", "CDS_FLAT_SPREAD"]
# Bloomberg default-risk model as an entitlement-free fallback (on the equity ticker)
DRSK_FIELDS = {"5Y_DRSK": ["RSK_BB_IMPLIED_CDS_SPREAD", "BB_5Y_CDS_SPREAD"],
               "1Y_PD_DRSK": ["BB_1YR_DEFAULT_PROB"], "5Y_PD_DRSK": ["BB_5YR_DEFAULT_PROB"]}

MACRO = {"US2Y": "USGG2YR Index", "US10Y": "USGG10YR Index", "US30Y": "USGG30YR Index",
         "TERMPREM10": "ACMTP10 Index", "VIX": "VIX Index", "MOVE": "MOVE Index",
         "DXY": "DXY Curncy", "HY_OAS": "LF98OAS Index", "IG_OAS": "LUACOAS Index",
         "HY_YTW": "LF98YW Index", "SOX": "SOX Index", "NDX": "NDX Index", "SPX": "SPX Index"}

BDC = {"ARCC": "ARCC US Equity", "BXSL": "BXSL US Equity", "OBDC": "OBDC US Equity",
       "FSK": "FSK US Equity", "MAIN": "MAIN US Equity", "GBDC": "GBDC US Equity"}

FUND = {  # item -> candidate fields (quarterly BDH); written in $bn
    "revenue": ["SALES_REV_TURN"], "ocf": ["CF_CASH_FROM_OPER"],
    "capex": ["CAPITAL_EXPEND", "CF_CAP_EXPEND_PRPTY_ADD"], "interest": ["IS_INT_EXPENSE"],
    "debt": ["SHORT_AND_LONG_TERM_DEBT", "BS_TOT_DEBT"], "cash": ["BS_CASH_NEAR_CASH_ITEM", "CASH_AND_MARKETABLE_SECURITIES"],
    "equity": ["TOTAL_EQUITY"], "leases": ["BS_OPERATING_LEASE_LIABILITIES", "OPERATING_LEASE_LIABILITIES"],
    "shares": ["BS_SH_OUT", "EQY_SH_OUT"],
}
SPARK_FIELDS = {"iv": ["30DAY_IMPVOL_100.0%MNY_DF"], "iv_put90": ["30DAY_IMPVOL_90.0%MNY_DF"],
                "iv_call110": ["30DAY_IMPVOL_110.0%MNY_DF"], "si": ["SHORT_INT_RATIO", "SI_PERCENT_EQUITY_FLOAT"],
                "pcr": ["PUT_CALL_VOLUME_RATIO_CUR_DAY"]}

BOND_ISSUERS = {"ORCL US Equity": (1, "ORCL"), "MSFT US Equity": (1, "MSFT"), "META US Equity": (1, "META"),
                "AMZN US Equity": (1, "AMZN"), "GOOGL US Equity": (1, "GOOGL"), "NVDA US Equity": (1, "NVDA"),
                "AMD US Equity": (1, "AMD"), "CRWV US Equity": (1, "CRWV"), "DELL US Equity": (0, None),
                "CSCO US Equity": (0, None), "ADBE US Equity": (0, None), "CRM US Equity": (0, None),
                "INTU US Equity": (0, None), "VZ US Equity": (0, None), "T US Equity": (0, None),
                "TMUS US Equity": (0, None), "CMCSA US Equity": (0, None), "SAP GR Equity": (0, None),
                "IBM US Equity": (0, None)}
SPREAD_FIELDS = ["Z_SPRD_MID", "BLOOMBERG_MID_G_SPRD", "OAS_SPREAD_MID", "OAS_SPREAD_BID", "YLD_YTM_MID"]
STATIC_FIELDS = ["MATURITY", "CPN", "AMT_OUTSTANDING", "CRNCY", "PAYMENT_RANK", "RTG_SP", "ID_ISIN", "SECURITY_DES"]


# =========================================================================== #
# blpapi plumbing
# =========================================================================== #
_SESSION = None
def session():
    global _SESSION
    if _SESSION is None:
        o = blpapi.SessionOptions(); o.setServerHost("localhost"); o.setServerPort(8194)
        s = blpapi.Session(o)
        if not s.start(): raise SystemExit("Bloomberg session failed — is the terminal running?")
        if not s.openService("//blp/refdata"): raise SystemExit("cannot open //blp/refdata")
        _SESSION = s
    return _SESSION


def bdh(securities, fields, start=START, end=END, periodicity="DAILY", chunk=20):
    """HistoricalDataRequest -> {security: DataFrame(date x field)}; per-security errors skipped."""
    svc = session().getService("//blp/refdata"); out = {}
    securities = list(dict.fromkeys(securities))
    for c0 in range(0, len(securities), chunk):
        req = svc.createRequest("HistoricalDataRequest")
        for s in securities[c0:c0 + chunk]: req.getElement("securities").appendValue(s)
        for f in fields: req.getElement("fields").appendValue(f)
        req.set("startDate", start); req.set("endDate", end)
        req.set("periodicitySelection", periodicity)
        req.set("nonTradingDayFillOption", "ACTIVE_DAYS_ONLY")
        session().sendRequest(req)
        while True:
            ev = session().nextEvent(500)
            for msg in ev:
                if not msg.hasElement("securityData"): continue
                sd = msg.getElement("securityData"); sec = sd.getElementAsString("security")
                if sd.hasElement("securityError"): continue
                fd = sd.getElement("fieldData"); rows = {}
                for i in range(fd.numValues()):
                    pt = fd.getValueAsElement(i)
                    rows[pt.getElementAsDatetime("date")] = {f: pt.getElementAsFloat(f) for f in fields if pt.hasElement(f)}
                if rows:
                    df = pd.DataFrame(rows).T; df.index = pd.to_datetime(df.index); out[sec] = df.sort_index()
            if ev.eventType() == blpapi.Event.RESPONSE: break
    return out


def ref(securities, fields, chunk=50):
    """ReferenceDataRequest -> {security: {field: scalar | list[dict]}} (bulk fields as lists)."""
    svc = session().getService("//blp/refdata"); out = {}
    for c0 in range(0, len(securities), chunk):
        req = svc.createRequest("ReferenceDataRequest")
        for s in securities[c0:c0 + chunk]: req.getElement("securities").appendValue(s)
        for f in fields: req.getElement("fields").appendValue(f)
        session().sendRequest(req)
        while True:
            ev = session().nextEvent(500)
            for msg in ev:
                if not msg.hasElement("securityData"): continue
                arr = msg.getElement("securityData")
                for i in range(arr.numValues()):
                    sd = arr.getValueAsElement(i); sec = sd.getElementAsString("security")
                    if sd.hasElement("securityError"): continue
                    fd = sd.getElement("fieldData"); rec = {}
                    for f in fields:
                        if not fd.hasElement(f): continue
                        el = fd.getElement(f)
                        if el.isArray():
                            rows = []
                            for j in range(el.numValues()):
                                row = el.getValueAsElement(j); d = {}
                                for k in range(row.numElements()):
                                    sub = row.getElement(k)
                                    d[str(sub.name())] = sub.getValueAsString() if sub.numValues() else None
                                rows.append(d)
                            rec[f] = rows
                        else:
                            try: rec[f] = el.getValueAsString()
                            except Exception: rec[f] = None
                    out[sec] = rec
            if ev.eventType() == blpapi.Event.RESPONSE: break
    return out


def first_series(sec_candidates, field_candidates, label, min_obs=10, **kw):
    """Try each (security, field) until one returns >= min_obs points; log it."""
    for sec in sec_candidates:
        H = bdh([sec], field_candidates, **kw)
        if sec not in H: continue
        df = H[sec]
        for f in field_candidates:
            if f in df and df[f].notna().sum() >= min_obs:
                s = pd.to_numeric(df[f], errors="coerce").dropna()
                RESOLVED.append((label, sec, f, len(s), str(s.index[0].date()), str(s.index[-1].date())))
                return s
    FAILED.append((label, " | ".join(sec_candidates), " | ".join(field_candidates)))
    return None


# =========================================================================== #
# blocks
# =========================================================================== #
def block_prices():
    tick = {c: t for c, (t, _) in PRICES.items()}
    H = bdh(list(tick.values()), ["PX_LAST"])
    px = {}
    for c, t in tick.items():
        if t in H and "PX_LAST" in H[t]:
            px[c] = H[t]["PX_LAST"]; RESOLVED.append(("price", t, "PX_LAST", len(px[c]), str(px[c].index[0].date()), str(px[c].index[-1].date())))
        else:
            FAILED.append(("price", t, "PX_LAST"))
    P = pd.DataFrame(px).sort_index(); P.to_csv(f"{FIRE}/prices.csv")
    pd.Series({c: cls for c, (_, cls) in PRICES.items() if c in P}).to_csv(f"{FIRE}/universe_classes.csv")
    M = bdh(list(NODES.values()), ["CUR_MKT_CAP"])
    mc = {n: M[t]["CUR_MKT_CAP"] for n, t in NODES.items() if t in M and "CUR_MKT_CAP" in M[t]}
    if mc: pd.DataFrame(mc).sort_index().to_csv(f"{FIRE}/mktcap.csv")
    print(f"A prices: {P.shape[1]}/{len(PRICES)} names, mktcap {len(mc)}")


def block_cds():
    out = {}
    for name, pats in CDS_TICKERS.items():
        for ten in CDS_TENORS:
            s = first_series([p.format(T=ten) for p in pats], CDS_FIELDS, f"cds {name} {ten}")
            if s is not None: out[f"{name}_{ten}"] = s
    for name, eq in NODES.items():
        for suf, flds in DRSK_FIELDS.items():
            s = first_series([eq], flds, f"drsk {name} {suf}")
            if s is not None: out[f"{name}_{suf}"] = s
    C = pd.DataFrame(out).sort_index(); C.to_csv(f"{FIRE}/cds_curves.csv")
    have = sorted({k.split("_")[0] for k in out if not k.endswith("DRSK")})
    print(f"B cds: {C.shape[1]} series; quoted names: {have}")


def block_macro():
    out = {}
    for k, t in MACRO.items():
        s = first_series([t], ["PX_LAST"], f"macro {k}")
        if s is not None: out[k] = s
    pd.DataFrame(out).sort_index().to_csv(f"{FIRE}/macro.csv"); print(f"C macro: {list(out)}")


def block_bdc():
    H = bdh(list(BDC.values()), ["PX_LAST", "PX_TO_BOOK_RATIO"])
    out = {}
    for k, t in BDC.items():
        if t in H and {"PX_LAST", "PX_TO_BOOK_RATIO"} <= set(H[t].columns):
            out[f"{k}_px"] = H[t]["PX_LAST"]
            out[f"{k}_nav"] = H[t]["PX_LAST"] / H[t]["PX_TO_BOOK_RATIO"]     # discount = 1 - px/nav
            RESOLVED.append(("bdc", t, "PX_LAST,PX_TO_BOOK_RATIO", len(out[f"{k}_px"]), "", ""))
        else:
            FAILED.append(("bdc", t, "PX_LAST,PX_TO_BOOK_RATIO"))
    pd.DataFrame(out).sort_index().to_csv(f"{FIRE}/bdc.csv"); print(f"D bdc: {len(out)//2} names")


def block_fundamentals():
    rows = []
    for node, eq in NODES.items():
        for item, flds in FUND.items():
            s = first_series([eq], flds, f"fund {node} {item}", min_obs=4, periodicity="QUARTERLY")
            if s is None: continue
            for d, v in s.items(): rows.append({"node": node, "date": d, "item": item, "value": float(v)})
    if not rows:
        print("E fundamentals: nothing"); return
    F = pd.DataFrame(rows).pivot_table(index=["node", "date"], columns="item", values="value")
    # scale to $bn: Bloomberg fundamentals usually arrive in millions; detect from MSFT revenue
    ref_rev = F.xs("MSFT", level=0)["revenue"].median() if ("MSFT" in F.index.get_level_values(0) and "revenue" in F) else np.nan
    scale = 1e-9 if ref_rev > 1e9 else (1e-3 if ref_rev > 1e3 else 1.0)
    money = [c for c in F.columns if c not in ("shares",)]
    F[money] = F[money] * scale
    F.to_csv(f"{FIRE}/fundamentals.csv")
    print(f"E fundamentals: {F.index.get_level_values(0).nunique()} nodes, items {list(F.columns)}, scale x{scale:g} -> $bn")


def block_sparks():
    out = {}
    for node, eq in NODES.items():
        got = {}
        for k, flds in SPARK_FIELDS.items():
            s = first_series([eq], flds, f"spark {node} {k}")
            if s is not None: got[k] = s
        if "iv" in got: out[f"{node}_iv"] = got["iv"]
        if {"iv_put90", "iv_call110"} <= set(got): out[f"{node}_skew"] = got["iv_put90"] - got["iv_call110"]
        if "si" in got: out[f"{node}_si"] = got["si"]
        if "pcr" in got: out[f"{node}_pcr"] = got["pcr"]
    pd.DataFrame(out).sort_index().to_csv(f"{FIRE}/sparks.csv"); print(f"F sparks: {list(out)}")


def _chain_members(rec):
    out = []
    for r in rec.get("BOND_CHAIN", []) or []:
        for v in r.values():
            if isinstance(v, str) and v.strip():
                out.append(v if v.endswith(("Corp", "corp")) else f"{v} Corp"); break
    return out


def block_bonds():
    try: circ = pd.read_csv(NODE_TABLE, index_col=0)["circularity"]
    except Exception: circ = pd.Series(dtype=float); print("  (no node_table.csv: circ=0 — run ai_capital_percolation.py first)")
    statics, hist, wall = [], {}, []

    def take(sec, meta):
        H = bdh([sec], SPREAD_FIELDS)
        if sec not in H: FAILED.append(("bond", sec, "no history")); return
        df = H[sec]; f = next((f for f in SPREAD_FIELDS if f in df and df[f].notna().sum() > 20), None)
        if f is None: FAILED.append(("bond", sec, "no usable field")); return
        hist[sec] = pd.to_numeric(df[f], errors="coerce").dropna()
        meta.update({"bond_id": sec, "field": f}); statics.append(meta)
        RESOLVED.append(("bond", sec, f, len(hist[sec]), str(hist[sec].index[0].date()), str(hist[sec].index[-1].date())))

    for eq, (ai, node) in BOND_ISSUERS.items():
        tic = eq.split()[0]
        members = _chain_members(ref([eq], ["BOND_CHAIN"]).get(eq, {}))
        if not members: FAILED.append(("bond_chain", eq, "empty — add ISINs to bonds_manual.csv")); continue
        st = ref(members, STATIC_FIELDS); rows = []
        for sec, r in st.items():
            try:
                mat = pd.to_datetime(r.get("MATURITY"), errors="coerce"); amt = float(r.get("AMT_OUTSTANDING") or 0)
            except Exception: continue
            if pd.isna(mat) or amt <= 0: continue
            usd = (r.get("CRNCY") or "").upper() == "USD"
            wall.append({"issuer": tic, "year": mat.year, "amt_bn": amt / 1e9, "usd": usd})
            rank = r.get("PAYMENT_RANK") or ""
            if usd and amt >= MIN_FACE and mat > pd.Timestamp.today() and ("Sr" in rank or "Senior" in rank or not rank):
                rows.append({"sec": sec, "mat": mat, "amt": amt, "cpn": r.get("CPN"), "rating": r.get("RTG_SP") or "", "isin": r.get("ID_ISIN")})
        rows.sort(key=lambda x: x["mat"])
        if len(rows) > MAX_BONDS_PER_ISSUER:
            rows = [rows[i] for i in np.linspace(0, len(rows) - 1, MAX_BONDS_PER_ISSUER).astype(int)]
        for b in rows:
            take(b["sec"], {"isin": b["isin"], "issuer": tic, "ai": ai, "node": node, "rating": b["rating"],
                            "maturity_yrs": (b["mat"] - pd.Timestamp.today()).days / 365.25, "coupon": b["cpn"], "face": b["amt"]})
        print(f"  {tic}: chain {len(members)}, selected {len(rows)}")

    if os.path.exists(MANUAL):
        man = pd.read_csv(MANUAL, comment="#")
        for _, m in man.iterrows():
            secs = [f"/isin/{m['isin']}", f"/isin/{m['isin']} Corp"]
            st = ref(secs, STATIC_FIELDS); sec = next((s for s in secs if s in st), None)
            if sec is None: FAILED.append(("manual", m["isin"], "unresolved ISIN")); continue
            r = st[sec]; mat = pd.to_datetime(r.get("MATURITY"), errors="coerce")
            take(sec, {"isin": m["isin"], "issuer": m["issuer"], "ai": int(m["ai"]), "node": m.get("node"), "rating": r.get("RTG_SP") or "",
                       "maturity_yrs": ((mat - pd.Timestamp.today()).days / 365.25 if pd.notna(mat) else np.nan),
                       "coupon": r.get("CPN"), "face": r.get("AMT_OUTSTANDING")})

    if wall:
        W = pd.DataFrame(wall); W = W[W.usd]
        W.groupby(["year", "issuer"])["amt_bn"].sum().unstack().round(2).to_csv(f"{FIRE}/maturity_wall_by_year_bn.csv")
    if not statics:
        print("G bonds: nothing downloaded"); return
    S = pd.DataFrame(statics).set_index("bond_id"); S.to_csv(f"{BONDS}/bond_static.csv")
    pd.DataFrame(hist).sort_index().to_csv(f"{BONDS}/bond_history_raw.csv")
    panel = []
    for sec, meta in S.iterrows():
        if meta["field"] == "YLD_YTM_MID": continue          # keep units homogeneous (spreads only)
        s = hist[sec]
        panel.append(pd.DataFrame({"date": s.index, "issuer": meta["issuer"], "bond_id": sec, "spread_bps": s.values,
                                   "rating": meta["rating"], "maturity_yrs": meta["maturity_yrs"], "ai": meta["ai"],
                                   "circ": float(circ.get(meta["node"], 0.0)) if meta["ai"] else 0.0}))
    P = pd.concat(panel, ignore_index=True); P.to_csv(f"{BONDS}/spreads_panel.csv", index=False)
    print(f"G bonds: {P.bond_id.nunique()} bonds, {P.issuer.nunique()} issuers, {P.date.min().date()}..{P.date.max().date()}; "
          f"field mix {S.field.value_counts().to_dict()}")


# =========================================================================== #
BLOCKS = {"prices": block_prices, "cds": block_cds, "macro": block_macro, "bdc": block_bdc,
          "fundamentals": block_fundamentals, "sparks": block_sparks, "bonds": block_bonds}

def main():
    want = [a for a in sys.argv[1:] if a in BLOCKS] or list(BLOCKS)
    for b in want:
        print(f"\n=== {b} ===")
        try: BLOCKS[b]()
        except Exception as e: print(f"  !! block {b} crashed: {e}"); FAILED.append((b, "block", str(e)))
    pd.DataFrame(RESOLVED, columns=["block", "security", "field", "obs", "first", "last"]).to_csv(f"{FIRE}/bbg_resolution.csv", index=False)
    pd.DataFrame(FAILED, columns=["block", "security", "detail"]).to_csv(f"{FIRE}/bbg_failed.csv", index=False)
    print("\n=== FAILED (everything else is saved) ===")
    for row in FAILED: print("  " + " | ".join(str(x) for x in row))
    print(f"\nNext: python merton_dd.py && python fire_weather.py && python bridge_test.py && python dd_spreads.py")
    if _SESSION is not None: _SESSION.stop()


if __name__ == "__main__":
    main()
