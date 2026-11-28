"""
merton_dd.py — equity-implied credit risk for the AI nodes (no CDS needed)
=========================================================================
Bharath & Shumway (2008, RFS) "naive" distance-to-default:

    sigma_V = E/(E+F) * sigma_E + F/(E+F) * (0.05 + 0.25 * sigma_E)
    DD      = [ ln((E+F)/F) + (r - 0.5 sigma_V^2) T ] / (sigma_V sqrt(T))
    PD      = N(-DD)
    spread  = -(1/T) ln(1 - LGD * PD)          (risk-neutral approximation)

E  = market equity (price x shares), sigma_E = 252d realised vol
F  = default barrier = short-term debt + 0.5 x long-term debt (KMV rule)
T  = 1y (and 5y for comparability with 5Y CDS), r = 2y Treasury or RF const

Inputs : rft_fire/prices.csv (already pulled) + the DEBT table below
         (from filings; verified flags as in the rest of the project).
         If rft_fire/fundamentals.csv exists with 'debt' and 'cash', the
         barrier is taken from it quarterly instead of the static table.
Outputs: rft_fire/cds_curves_merton.csv  (<TIC>_5Y_MERTON, <TIC>_1Y_MERTON)
         and outputs/fig_merton.png.  Drop it into fire_weather.py as a
         cds_curves.csv stand-in by renaming, or merge both.
"""

import os
import numpy as np, pandas as pd
from scipy.stats import norm
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA, OUTDIR = "rft_fire", "outputs"
os.makedirs(OUTDIR, exist_ok=True)
RF, LGD, VOL_WIN = 0.04, 0.6, 252

# ticker -> (price column in prices.csv, shares out (bn), ST debt (bn), LT debt (bn), verified)
DEBT = {
    "ORCL": ("ORCL.N", 2.84, 7.2, 122.3, "Y"),   # 10-K: 129.5 total borrowings; 7.2 due FY27
    "MSFT": ("MSFT.O", 7.43, 8.0, 42.0, "N"),    # verify from 10-K
    "NVDA": ("NVDA.O", 24.4, 1.3, 8.5, "N"),     # verify; guarantee is off-balance-sheet
    "AMZN": ("AMZN.O", 10.6, 10.0, 60.0, "N"),
    "META": ("META.O", 2.52, 0.0, 29.0, "N"),
    "GOOGL": ("GOOGL.O", 12.1, 2.0, 12.0, "N"),
    "AMD": ("AMD.O", 1.62, 0.0, 1.7, "N"),
    "CRWV": ("CRWV.O", 0.49, 2.5, 14.0, "N"),    # verify from 10-Q; debt-heavy
    "NBIS": ("NBIS.O", 0.24, 0.3, 3.0, "N"),
}


def merton(E, sigE, F, r=RF, T=1.0):
    F = np.maximum(F, 1e-6)
    sigV = E / (E + F) * sigE + F / (E + F) * (0.05 + 0.25 * sigE)
    dd = (np.log((E + F) / F) + (r - 0.5 * sigV ** 2) * T) / (sigV * np.sqrt(T))
    pd_ = norm.cdf(-dd)
    spread = -np.log(np.clip(1 - LGD * pd_, 1e-9, 1)) / T
    return dd, pd_, spread


def main():
    px = pd.read_csv(os.path.join(DATA, "prices.csv"), index_col=0, parse_dates=True)
    fund = None
    fp = os.path.join(DATA, "fundamentals.csv")
    if os.path.exists(fp):
        fund = pd.read_csv(fp)
        fund["date"] = pd.to_datetime(fund["date"])

    # KMV barrier from the balance-sheet schedule when available: ST debt + 0.5 x LT debt ($mn -> $bn)
    obl = None
    op = os.path.join(DATA, "financial_obligations.csv")
    if os.path.exists(op):
        o = pd.read_csv(op, parse_dates=["date"])
        o = o[o["item"].isin(["short_debt", "long_debt"])].pivot_table(index=["issuer", "date"], columns="item", values="value")
        if {"short_debt", "long_debt"} <= set(o.columns):
            obl = ((o["short_debt"].fillna(0) + 0.5 * o["long_debt"].fillna(0)) / 1e3).rename("barrier")   # $bn

    mcap = None
    mp = os.path.join(DATA, "mktcap.csv")
    if os.path.exists(mp):
        mcap = pd.read_csv(mp, index_col=0, parse_dates=True)
        # Bloomberg CUR_MKT_CAP arrives in millions; normalise to $bn
        if mcap.abs().max().max() > 1e7:
            mcap = mcap / 1e3
    out, dd_out = {}, {}
    for tic, (col, shares, st, lt, ver) in DEBT.items():
        if col not in px:
            print(f"  {tic}: no price column {col}"); continue
        p = px[col].dropna()
        E = p * shares
        esrc = "price x static shares"
        if mcap is not None and tic in mcap.columns and mcap[tic].notna().sum() > 100:
            E = mcap[tic].reindex(p.index).ffill().fillna(E); esrc = "mktcap.csv"
        sigE = np.log(p).diff().rolling(VOL_WIN).std() * np.sqrt(252)
        F = pd.Series(st + 0.5 * lt, index=p.index)
        src = "static table (%s)" % ver
        if fund is not None and "debt" in fund.columns:
            fq = fund[fund["node"] == tic].set_index("date").sort_index()
            if len(fq) > 2:
                Fq = (fq["debt"].astype(float) * 0.5 / 1e9 if fq["debt"].abs().max() > 1e6
                      else fq["debt"].astype(float) * 0.5)          # KMV: half of total debt ($bn)
                F = Fq.reindex(p.index, method="ffill").fillna(F); src = "fundamentals.csv"
        if obl is not None and tic in obl.index.get_level_values(0):
            bq = obl.loc[tic].sort_index()
            if len(bq) > 2 and bq.iloc[-1] > 0:
                F = bq.reindex(p.index, method="ffill").fillna(F); src = "financial_obligations.csv (ST + 0.5 LT)"
        for T in (1.0, 5.0):
            dd, pd_, sp = merton(E.values, sigE.values, F.values, T=T)
            out[f"{tic}_{int(T)}Y_MERTON"] = pd.Series(sp * 1e4, index=p.index)   # bps
            if T == 5.0:
                dd_out[tic] = pd.Series(dd, index=p.index)
        print(f"  {tic}: E from {esrc}, barrier from {src}; latest 5y implied spread "
              f"{out[f'{tic}_5Y_MERTON'].dropna().iloc[-1]:.0f} bp, DD {dd_out[tic].dropna().iloc[-1]:.2f}")

    S = pd.DataFrame(out).sort_index()
    S.to_csv(os.path.join(DATA, "cds_curves_merton.csv"))
    pd.DataFrame(dd_out).to_csv(os.path.join(OUTDIR, "merton_dd.csv"))

    fig, ax = plt.subplots(figsize=(10, 5))
    for tic in ["ORCL", "CRWV", "NVDA", "MSFT", "NBIS"]:
        c = f"{tic}_5Y_MERTON"
        if c in S: ax.plot(S.index, S[c], lw=1.4, label=tic)
    ax.set_yscale("log"); ax.set_ylabel("equity-implied 5y spread (bp, log)")
    ax.set_title("Merton / Bharath-Shumway implied credit spreads", fontsize=11)
    ax.legend(fontsize=9); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(OUTDIR, "fig_merton.png"), dpi=150)
    print(f"\nSaved -> {DATA}/cds_curves_merton.csv, {OUTDIR}/fig_merton.png")
    print("To use in fire_weather.py: rename to cds_curves.csv (columns ORCL_5Y etc.) "
          "or merge with real CDS where available.")


if __name__ == "__main__":
    main()
