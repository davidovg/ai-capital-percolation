"""
get_cds.py — three routes to a credit-spread history for the AI nodes
=====================================================================
Route A  Refinitiv: DISCOVER the CDS RICs via the CDS search views instead
         of guessing, then pull history.  If RICs resolve but history is
         empty -> CDS pricing is not in your entitlement; use B or C.
Route B  Bloomberg: source-qualified CDS tickers (copy the exact one from
         CDSW), plus the DRSK model spread as an entitlement-free fallback.
Route C  Bond-implied: G-spread history on each issuer's liquid bonds
         (works on both terminals; Oracle's bonds give 10+ years).

Run whichever you have:  python get_cds.py refinitiv | bloomberg
Outputs -> rft_fire/cds_curves.csv  (same schema fire_weather.py expects:
           columns <TIC>_<TENOR>, e.g. ORCL_5Y) and cds_resolution.csv
"""

import sys, os, datetime as dt
import numpy as np, pandas as pd

OUTDIR = "rft_fire"; os.makedirs(OUTDIR, exist_ok=True)
START, END = "2018-01-01", dt.date.today().isoformat()
NAMES = {"ORCL": "Oracle", "MSFT": "Microsoft", "AMZN": "Amazon", "GOOGL": "Alphabet",
         "META": "Meta Platforms", "NVDA": "NVIDIA", "AMD": "Advanced Micro Devices",
         "IBM": "International Business Machines", "CSCO": "Cisco", "DELL": "Dell",
         "T": "AT&T", "VZ": "Verizon", "CRWV": "CoreWeave"}
TENORS = ["1Y", "3Y", "5Y", "10Y"]


# =========================================================================== #
# Route A — Refinitiv
# =========================================================================== #
def refinitiv():
    import lseg.data as ld
    ld.open_session()
    found, hist = [], {}

    # A1. discover RICs in the CDS views (names of views differ by library
    #     version; try each)
    views = []
    for v in ["CDS_INSTRUMENTS", "CDS_QUOTES", "CdsInstruments", "CdsQuotes"]:
        if hasattr(ld.discovery.Views, v):
            views.append(getattr(ld.discovery.Views, v))
    if not views:
        print("no CDS view in this lseg-data version; falling back to free-text search")
        views = [None]

    for tic, name in NAMES.items():
        hits = pd.DataFrame()
        for view in views:
            try:
                kw = dict(query=f"{name} CDS", top=50,
                          select="RIC,DocumentTitle,Tenor,CreditTier,DocClause,Currency,ReferenceEntity")
                if view is not None:
                    kw["view"] = view
                res = ld.discovery.search(**kw)
                df = pd.DataFrame(res.data.df) if hasattr(res, "data") else pd.DataFrame(res)
                if not df.empty:
                    hits = df; break
            except Exception as e:
                continue
        if hits.empty:
            print(f"  {tic}: no CDS instruments found"); continue
        # keep USD senior, prefer XR/CR doc clause; pick one RIC per tenor
        hits["title"] = hits.get("DocumentTitle", "").astype(str)
        for ten in TENORS:
            cand = hits[hits["title"].str.contains(ten, na=False) &
                        hits["title"].str.contains("USD", na=False) &
                        ~hits["title"].str.contains("SUB", case=False, na=False)]
            if cand.empty:
                continue
            ric = cand.iloc[0]["RIC"]
            found.append((tic, ten, ric, cand.iloc[0]["title"]))

    # A2. history — if this comes back empty for RICs that exist, it is entitlement
    for tic, ten, ric, title in found:
        for f in ["MID_SPREAD", "PRIMACT_1", "TRDPRC_1", "CLOSE", "BID"]:
            try:
                h = ld.get_history(universe=ric, fields=[f], start=START, end=END)
                s = pd.to_numeric(h.iloc[:, 0], errors="coerce").dropna()
                if len(s) > 10:
                    s.index = pd.to_datetime(s.index); hist[f"{tic}_{ten}"] = s
                    print(f"  ok {tic} {ten} {ric} via {f}: {len(s)} obs"); break
            except Exception:
                continue
        else:
            print(f"  RIC exists but no history: {tic} {ten} {ric}  -> entitlement?")
    ld.close_session()
    pd.DataFrame(found, columns=["tic", "tenor", "ric", "title"]).to_csv(
        os.path.join(OUTDIR, "cds_resolution.csv"), index=False)
    return hist


# =========================================================================== #
# Route B — Bloomberg
# =========================================================================== #
def bloomberg():
    import blpapi
    opts = blpapi.SessionOptions(); opts.setServerHost("localhost"); opts.setServerPort(8194)
    s = blpapi.Session(opts); s.start(); s.openService("//blp/refdata")
    svc = s.getService("//blp/refdata")

    def bdh(sec, fields):
        req = svc.createRequest("HistoricalDataRequest")
        req.getElement("securities").appendValue(sec)
        for f in fields: req.getElement("fields").appendValue(f)
        req.set("startDate", START.replace("-", "")); req.set("endDate", END.replace("-", ""))
        req.set("periodicitySelection", "DAILY"); s.sendRequest(req)
        rows = {}
        while True:
            ev = s.nextEvent(500)
            for msg in ev:
                if not msg.hasElement("securityData"): continue
                sd = msg.getElement("securityData")
                if sd.hasElement("securityError"): return None
                fd = sd.getElement("fieldData")
                for i in range(fd.numValues()):
                    pt = fd.getValueAsElement(i)
                    for f in fields:
                        if pt.hasElement(f):
                            rows[pt.getElementAsDatetime("date")] = pt.getElementAsFloat(f); break
            if ev.eventType() == blpapi.Event.RESPONSE: break
        if not rows: return None
        out = pd.Series(rows); out.index = pd.to_datetime(out.index); return out.sort_index()

    hist = {}
    for tic in NAMES:
        for ten in TENORS:
            # source-qualified tickers first (copy the exact one from CDSW if these fail)
            cands = [f"{tic} CDS USD SR {ten} D14 CBIN Corp",
                     f"{tic} CDS USD SR {ten} D14 CMAN Corp",
                     f"{tic} CDS USD SR {ten} D14 Corp",
                     f"{tic} CDS USD SR {ten} Corp"]
            for sec in cands:
                sr = bdh(sec, ["PX_LAST", "PX_MID"])
                if sr is not None and len(sr) > 10:
                    hist[f"{tic}_{ten}"] = sr; print(f"  ok {sec}: {len(sr)} obs"); break
            else:
                print(f"  missing {tic} {ten}")
        # DRSK model spread (Bloomberg default-risk model) — entitlement-free fallback
        eq = f"{tic} US Equity"
        for f in ["BB_5Y_CDS_SPREAD", "DRSK_5Y_CDS_SPREAD", "BLOOMBERG_5Y_CDS_MODEL_SPREAD"]:
            sr = bdh(eq, [f])
            if sr is not None and len(sr) > 10:
                hist[f"{tic}_5Y_DRSK"] = sr; print(f"  ok DRSK {tic} via {f}"); break
    s.stop()
    return hist


# =========================================================================== #
def main():
    route = sys.argv[1] if len(sys.argv) > 1 else "refinitiv"
    hist = refinitiv() if route == "refinitiv" else bloomberg()
    if not hist:
        print("\nNothing retrieved. Next: run merton_dd.py (needs no entitlement) "
              "and/or pull G-spreads on the issuers' liquid bonds (route C, see docstring).")
        return
    C = pd.DataFrame(hist).sort_index()
    C.to_csv(os.path.join(OUTDIR, "cds_curves.csv"))
    print(f"\nSaved {C.shape[1]} series -> {OUTDIR}/cds_curves.csv  "
          f"(ORCL 5Y present: {'ORCL_5Y' in C or 'ORCL_5Y_DRSK' in C})")


if __name__ == "__main__":
    main()
