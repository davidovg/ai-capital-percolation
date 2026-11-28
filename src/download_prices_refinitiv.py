"""
download_prices_refinitiv.py — daily closes for the listed deal-graph nodes
===========================================================================
Run with LSEG Workspace open:   python download_prices_refinitiv.py

Writes rft_fire/prices.csv with exactly the column names bridge_test.py and
fire_weather.py expect (NVDA.O, AMD.O, MSFT.O, GOOGL.O, AMZN.O, META.O,
ORCL.N, CRWV.O, NBIS.O ...). Each name is tried under several RIC spellings;
whichever resolves is stored under the CANONICAL column name, so downstream
scripts never see the variant. If prices.csv already exists, columns are
updated/added, never dropped.

Set FULL_UNIVERSE = True to also pull the 45-name AI complex for the forest.
"""

import os, datetime as dt
import pandas as pd

try:
    import lseg.data as ld
except ImportError:
    import refinitiv.data as ld

START, END = "2018-01-01", dt.date.today().isoformat()
OUTDIR = "rft_fire"; os.makedirs(OUTDIR, exist_ok=True)
OUT = os.path.join(OUTDIR, "prices.csv")
FULL_UNIVERSE = False

# canonical column -> RIC candidates (first that returns data wins)
CORE = {
    "NVDA.O":  ["NVDA.O", "NVDA.OQ"],
    "AMD.O":   ["AMD.O", "AMD.OQ"],
    "MSFT.O":  ["MSFT.O", "MSFT.OQ"],
    "GOOGL.O": ["GOOGL.O", "GOOGL.OQ", "GOOG.O"],
    "AMZN.O":  ["AMZN.O", "AMZN.OQ"],
    "META.O":  ["META.O", "META.OQ"],
    "ORCL.N":  ["ORCL.N", "ORCL.K"],
    "CRWV.O":  ["CRWV.O", "CRWV.OQ"],
    "NBIS.O":  ["NBIS.O", "NBIS.OQ"],
}
EXTRA = {  # rest of the AI complex for the forest (fire_weather.py)
    "AVGO.O": ["AVGO.O"], "MU.O": ["MU.O"], "MRVL.O": ["MRVL.O"], "ARM.O": ["ARM.O"],
    "TSM.N": ["TSM.N"], "ASML.O": ["ASML.O"], "000660.KS": ["000660.KS"], "005930.KS": ["005930.KS"],
    "SMCI.O": ["SMCI.O"], "DELL.N": ["DELL.N"], "ANET.N": ["ANET.N"], "VRT.N": ["VRT.N"], "BE.N": ["BE.N"],
    "VST.N": ["VST.N"], "CEG.O": ["CEG.O"], "NRG.N": ["NRG.N"], "GEV.N": ["GEV.N"],
    "EQIX.O": ["EQIX.O"], "DLR.N": ["DLR.N"],
    "OWL.N": ["OWL.N"], "ARES.N": ["ARES.N"], "BX.N": ["BX.N"], "ARCC.O": ["ARCC.O"],
    "BXSL.N": ["BXSL.N"], "OBDC.N": ["OBDC.N"], "9984.T": ["9984.T"],
    "PLTR.O": ["PLTR.O"], "NOW.N": ["NOW.N"], "SNOW.N": ["SNOW.N"], "DDOG.O": ["DDOG.O"],
    "CSCO.O": ["CSCO.O"], "IBM.N": ["IBM.N"], "INTU.O": ["INTU.O"], "ADBE.O": ["ADBE.O"],
    "T.N": ["T.N"], "VZ.N": ["VZ.N"],
}
FIELDS = ["TRDPRC_1", "CLOSE", "TR.PriceClose", "TR.CLOSEPRICE"]


def pull(ric):
    for f in FIELDS:
        try:
            h = ld.get_history(universe=ric, fields=[f], start=START, end=END, interval="daily")
            s = pd.to_numeric(h.iloc[:, 0], errors="coerce").dropna()
            if len(s) > 50:
                s.index = pd.to_datetime(s.index)
                return s.sort_index(), f
        except Exception:
            continue
    return None, None


def main():
    ld.open_session()
    universe = dict(CORE, **EXTRA) if FULL_UNIVERSE else CORE
    old = pd.read_csv(OUT, index_col=0, parse_dates=True) if os.path.exists(OUT) else pd.DataFrame()
    got, failed = {}, []
    for col, cands in universe.items():
        for ric in cands:
            s, f = pull(ric)
            if s is not None:
                got[col] = s
                print(f"  ok {col:10s} <- {ric:10s} via {f:14s} {len(s):5d} obs  {s.index[0].date()} .. {s.index[-1].date()}")
                break
        else:
            failed.append(col)
            print(f"  !! {col}: no data under {cands}")
    ld.close_session()

    new = pd.DataFrame(got).sort_index()
    merged = old.copy()
    for c in new.columns:
        merged[c] = new[c].reindex(merged.index.union(new.index)) if not merged.empty else new[c]
    merged = merged.reindex(merged.index.union(new.index)).sort_index() if not merged.empty else new
    for c in new.columns:
        merged[c] = new[c]
    merged.to_csv(OUT)

    core_ok = [c for c in CORE if c in merged.columns and merged[c].notna().sum() > 50]
    print(f"\nprices.csv: {merged.shape[1]} columns, {merged.index.min().date()} .. {merged.index.max().date()}")
    print(f"bridge_test needs 9 core columns: {len(core_ok)}/9 present -> {core_ok}")
    if failed:
        print(f"failed: {failed}  (check the RIC in Workspace; add the spelling to the candidate list)")


if __name__ == "__main__":
    main()
