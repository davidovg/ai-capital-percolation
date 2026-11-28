"""
robustness_update.py — additions for the journal version
 1. sensitivity of the crystallisation result to the haircut / equity assumptions
 2. event-study robustness: placebo dates, four-week windows, SoftBank dropped
 3. liquidity layer: turnover, bid-ask and short interest through the drawdown
Outputs: outputs/sens_table.csv, outputs/ddd_robust.csv, outputs/liquidity_table.csv, outputs/robust_summary.json
"""
import json, importlib.util, numpy as np, pandas as pd
rng = np.random.default_rng(7)

# ---------- 1. sensitivity of the cascade ----------
spec = importlib.util.spec_from_file_location("acp", "ai_capital_percolation.py"); acp = importlib.util.module_from_spec(spec); spec.loader.exec_module(acp)
N0, E = acp.load()

def lab_default(N, K, who="OPENAI", m=1.0):
    """A model laboratory defaults outright: its payments stop, its equity is written off and the
    guarantees written on it are called at the assumed draw rate; the cascade then runs as before."""
    idx = list(N.index); cap = N["capital_bn"].astype(float).values; val = N["value_bn"].astype(float).values
    C = K["commitment"].values * m; Q = K["equity"].values; D = K["debt"].values * m; G = K["guarantee"].values
    loss = np.zeros(len(idx)); failed = np.zeros(len(idx), bool); f = idx.index(who); failed[f] = True
    loss += C[f, :] + Q[:, f] + acp.DEBT_HAIRCUT * D[:, f] + acp.GUAR_HAIRCUT * G[:, f]
    hub_direct = float(Q[idx.index("NVDA"), f] + acp.GUAR_HAIRCUT * G[idx.index("NVDA"), f])
    for _ in range(50):
        new = (~failed) & (loss > cap)
        if not new.any(): break
        for g in np.where(new)[0]:
            loss += C[g, :] + Q[:, g] + acp.DEBT_HAIRCUT * D[:, g] + acp.GUAR_HAIRCUT * G[:, g]
        failed |= new; loss[failed] = np.maximum(loss[failed], cap[failed])
    return {"failed_nodes": [idx[i] for i in np.where(failed)[0]], "failed_value": float((val * failed).sum() / val.sum()),
            "hub_direct_loss": hub_direct, "hub_loss": float(loss[idx.index("NVDA")])}

def run(debt=0.60, guar=0.30, caps=None):
    acp.DEBT_HAIRCUT, acp.GUAR_HAIRCUT = debt, guar
    N = N0.copy()
    for k, v in (caps or {}).items(): N.loc[k, "capital_bn"] = v
    F, X, W, K = acp.build_matrices(N, E)
    fv = lambda s, m: acp.cascade_threshold(N, K, s, mult=m)["failed_value"]
    # smallest multiplier at which failed value reaches 10% of network value, at s = 0.5
    mstar = next((m for m in np.arange(1.0, 10.01, 0.25) if fv(0.5, m) >= 0.10), np.nan)
    # smallest demand shock at which anything fails under orderly amortisation
    sstar = next((s for s in np.arange(0.0, 1.001, 0.02) if fv(s, 1.0) > 0), np.nan)
    ld1 = lab_default(N, K, m=1.0)
    m_hub = next((m for m in np.arange(1.0, 10.01, 0.25) if "NVDA" in lab_default(N, K, m=m)["failed_nodes"]), np.nan)
    return {"s_star": round(float(sstar), 2), "fv_s1_m1": fv(1.0, 1.0), "fv_s05_m3": fv(0.5, 3.0), "fv_s05_m5": fv(0.5, 5.0), "m_star": mstar,
            "nvda_fails_m3": "NVDA" in acp.cascade_threshold(N, K, 0.5, mult=3.0)["failed_nodes"], "fv_s05_m5b": fv(0.5, 5.0), "failed_m5": " ".join(acp.cascade_threshold(N, K, 0.5, mult=5.0)["failed_nodes"]),
            "ld_fv_m1": ld1["failed_value"], "ld_failed_m1": " ".join(ld1["failed_nodes"]), "ld_hub_direct": ld1["hub_direct_loss"],
            "ld_hub_loss_m1": ld1["hub_loss"], "ld_m_hub": m_hub}

rows = []
FY25 = {'NVDA': 95, 'AMD': 58, 'MSFT': 343, 'GOOGL': 340, 'AMZN': 290, 'META': 190, 'ORCL': 21, 'CRWV': 5, 'NEBIUS': 4, 'SOFTBANK': 45}
rows.append({"case": "baseline: balance sheets filed to August 2026", **run()})
for d, lab in [(0.40, "recovery 60%"), (0.80, "recovery 20%")]: rows.append({"case": f"debt loss given default: {lab}", **run(debt=d)})
for g in [0.10, 0.50, 1.00]: rows.append({"case": f"guarantee draw {int(g*100)}%", **run(guar=g)})
rows.append({"case": "Nvidia equity 150bn", **run(caps={"NVDA": 150})})
rows.append({"case": "Nvidia equity 95bn (FY2025)", **run(caps={"NVDA": 95})})
rows.append({"case": "Oracle equity 67bn (August 2026)", **run(caps={"ORCL": 67})})
rows.append({"case": "Oracle equity 21bn (FY2025)", **run(caps={"ORCL": 21})})
rows.append({"case": "all nodes at FY2025 equity (September draft)", **run(caps=FY25)})
rows.append({"case": "FY2025 equity, draw 100%", **run(guar=1.0, caps=FY25)})
rows.append({"case": "worst case: recovery 20%, draw 100%, Nvidia 150bn", **run(debt=0.80, guar=1.0, caps={"NVDA": 150})})
S = pd.DataFrame(rows); S.to_csv("outputs/sens_table.csv", index=False)
print("=== sensitivity ===\n", S.to_string(index=False))
acp.DEBT_HAIRCUT, acp.GUAR_HAIRCUT = 0.60, 0.30


# ---------- 2. event-study robustness ----------
C = pd.read_csv("rft_fire/cds_curves.csv", index_col=0, parse_dates=True)
T = pd.read_csv("outputs/node_table.csv", index_col=0); circ = T["circularity"]
AI = ["NVDA", "AMD", "CRWV", "META", "GOOGL", "MSFT", "AMZN", "SOFTBANK"]; CTL = ["IBM", "CSCO", "INTU"]

def panel(ai_names):
    P = []
    for tic in ai_names + CTL:
        if f"{tic}_5Y" not in C: continue
        s = C[f"{tic}_5Y"].replace(0, np.nan).dropna()
        if len(s) < 60: continue
        P.append(pd.DataFrame({"date": s.index, "issuer": tic, "spread_bps": s.values, "ai": int(tic in ai_names),
                               "circ": float(circ.get(tic, 0.0)) if tic in ai_names else 0.0}))
    return pd.concat(P, ignore_index=True)

def demean(df, cols):
    X = df[cols].astype(float).copy()
    for _ in range(80):
        X0 = X.copy(); X = X - X.groupby(df["issuer"].values).transform("mean"); X = X - X.groupby(df["date"].values).transform("mean")
        if (X - X0).abs().values.max() < 1e-9: break
    return X
def cvc(X, u, g):
    XtXi = np.linalg.pinv(X.T @ X); S = np.zeros((X.shape[1],) * 2)
    for _, i in pd.Series(range(len(g)), index=g).groupby(level=0):
        s = X[i.values].T @ u[i.values]; S += np.outer(s, s)
    return XtXi @ S @ XtXi
def ddd(P, event, win=35, perm=False):
    ev = pd.Timestamp(event)
    d = P[(P.date >= ev - pd.Timedelta(days=win * 1.6)) & (P.date <= ev + pd.Timedelta(days=win * 1.6))].copy()
    d = d[d.groupby("issuer")["date"].transform("min") < ev - pd.Timedelta(days=10)]
    cc = d.groupby("issuer")["circ"].transform("first")
    if perm:
        m = d.groupby("issuer")[["ai", "circ"]].first(); aiI = m[m.ai == 1].index
        cc = d["issuer"].map(pd.Series(rng.permutation(m.loc[aiI, "circ"].values), index=aiI)).fillna(0.0)
    d["x1"] = d.ai * (d.date >= ev); d["x2"] = d["x1"] * cc
    Z = demean(d, ["spread_bps", "x1", "x2"]); y = Z.spread_bps.values; X = Z[["x1", "x2"]].values
    b = np.linalg.lstsq(X, y, rcond=None)[0]; u = y - X @ b
    V = cvc(X, u, d.issuer.values) + cvc(X, u, d.date.astype(str).values) - cvc(X, u, (d.issuer.astype(str) + d.date.astype(str)).values)
    return b, b / np.sqrt(np.maximum(np.diag(V), 1e-12)), d.issuer.nunique(), int(d.groupby("issuer")["ai"].first().sum())

def row(label, P, ev, win=35, nperm=400):
    b, t, n, nt = ddd(P, ev, win=win)
    tp = [ddd(P, ev, win=win, perm=True)[0][1] for _ in range(nperm)]
    return {"spec": label, "event": ev, "window_days": win, "b1": b[0], "t1": t[0], "b2": b[1], "t2": t[1],
            "perm_p": float(np.mean(np.abs(tp) >= abs(b[1]))), "issuers": n, "treated": nt}

P_all = panel(AI); P_nosb = panel([a for a in AI if a != "SOFTBANK"])
EV = ["2026-07-08", "2026-07-27", "2026-10-08", "2026-11-04"]
R = []
for ev in EV: R.append(row("four-week windows", P_all, ev, win=20))
for ev in EV: R.append(row("SoftBank excluded", P_nosb, ev))
for ev in ["2026-06-10", "2026-08-19", "2026-09-07"]: R.append(row("placebo date", P_all, ev))
R = pd.DataFrame(R); R.to_csv("outputs/ddd_robust.csv", index=False)
print("\n=== event-study robustness ===\n", R.round(2).to_string(index=False))

# ---------- 3. liquidity through the drawdown ----------
L = pd.read_csv("rft_fire/market_liquidity.csv", index_col=0, parse_dates=True)
px = pd.read_csv("rft_fire/prices.csv", index_col=0, parse_dates=True)
names = {"CRWV.O": "CoreWeave", "NBIS.O": "Nebius", "ORCL.N": "Oracle", "NVDA.O": "Nvidia", "AMD.O": "AMD", "MSFT.O": "Microsoft", "AMZN.O": "Amazon", "9984.T": "SoftBank", "IBM.N": "IBM", "CSCO.O": "Cisco"}
calm, fire = slice("2026-06-01", "2026-09-30"), slice("2026-10-06", "2026-11-05")
rows = []
for tic, nm in names.items():
    r = {"name": nm}
    if f"{tic}_turnover" in L:
        v = L[f"{tic}_turnover"]; r["turnover_calm"] = v.loc[calm].mean(); r["turnover_fire"] = v.loc[fire].mean()
        r["turnover_ratio"] = r["turnover_fire"] / r["turnover_calm"]; r["turnover_peak_ratio"] = v.loc[fire].max() / r["turnover_calm"]
        r["turnover_peak_date"] = str(v.loc[fire].idxmax().date())
    if f"{tic}_volume" in L and tic in px:
        dv = (L[f"{tic}_volume"] * px[tic]); r["dollar_vol_ratio"] = dv.loc[fire].mean() / dv.loc[calm].mean()
    if f"{tic}_bid_ask_spread_pct" in L:
        b = L[f"{tic}_bid_ask_spread_pct"]; r["ba_calm_bp"] = 100 * b.loc[calm].mean(); r["ba_fire_bp"] = 100 * b.loc[fire].mean()
    if f"{tic}_short_interest_pct_float" in L:
        s = L[f"{tic}_short_interest_pct_float"].dropna()
        if len(s): r["si_sep07"] = s.asof("2026-09-07"); r["si_latest"] = s.iloc[-1]; r["si_latest_date"] = str(s.index[-1].date()); r["si_max_2026"] = s.loc["2026"].max()
    if f"{tic}_short_interest_ratio" in L:
        s = L[f"{tic}_short_interest_ratio"].dropna()
        if len(s): r["dtc_sep07"] = s.asof("2026-09-07"); r["dtc_latest"] = s.iloc[-1]
    rows.append(r)
Q = pd.DataFrame(rows).set_index("name"); Q.to_csv("outputs/liquidity_table.csv")
print("\n=== liquidity ===\n", Q.round(2).to_string())

json.dump({"sensitivity": S.to_dict("records"), "ddd_robust": R.to_dict("records"), "liquidity": Q.reset_index().to_dict("records")},
          open("outputs/robust_summary.json", "w"), indent=1, default=str)
print("\nwritten: outputs/sens_table.csv, ddd_robust.csv, liquidity_table.csv, robust_summary.json")
