"""
edge_uncertainty.py — how much do the results depend on the 19 estimated edges?
Scales every edge flagged verified = N by a common factor (0.5 … 1.5) and, separately, draws
200 graphs in which each estimated edge is multiplied by an independent U(0.5, 1.5) factor.
Outputs: outputs/edge_uncertainty.csv (scaling grid), outputs/edge_uncertainty_mc.csv (Monte Carlo ranges)
"""
import importlib.util, numpy as np, pandas as pd
spec = importlib.util.spec_from_file_location("acp", "ai_capital_percolation.py"); acp = importlib.util.module_from_spec(spec); spec.loader.exec_module(acp)
N0, E0 = acp.load()
rng = np.random.default_rng(11)

def lab_default_hub_m(N, K):
    idx = list(N.index); cap = N["capital_bn"].astype(float).values
    for m in np.arange(1.0, 10.01, 0.25):
        C = K["commitment"].values * m; Q = K["equity"].values; D = K["debt"].values * m; G = K["guarantee"].values
        loss = np.zeros(len(idx)); failed = np.zeros(len(idx), bool); f = idx.index("OPENAI"); failed[f] = True
        loss += C[f, :] + Q[:, f] + acp.DEBT_HAIRCUT * D[:, f] + acp.GUAR_HAIRCUT * G[:, f]
        for _ in range(50):
            new = (~failed) & (loss > cap)
            if not new.any(): break
            for g in np.where(new)[0]: loss += C[g, :] + Q[:, g] + acp.DEBT_HAIRCUT * D[:, g] + acp.GUAR_HAIRCUT * G[:, g]
            failed |= new; loss[failed] = np.maximum(loss[failed], cap[failed])
        if failed[idx.index("NVDA")]: return m
    return np.nan

def evaluate(E):
    N = N0.copy(); F, X, W, K = acp.build_matrices(N, E)
    idx = list(N.index)
    cen = acp.centrality(F); circ = acp.circularity(F, N); dr = acp.debtrank_by_node(W, N["value_bn"].astype(float).values, idx)
    T = pd.DataFrame({"eigc": cen["eigc"], "circularity": circ if isinstance(circ, pd.Series) else circ.iloc[:, 0], "debtrank": dr["debtrank"].astype(float),
                      "vulnerability": X.sum(axis=1) / N["capital_bn"].astype(float)})
    fv = lambda s, m: acp.cascade_threshold(N, K, s, mult=m)["failed_value"]
    sstar = next((s for s in np.arange(0.0, 1.001, 0.02) if fv(s, 1.0) > 0), np.nan)
    mstar = next((m for m in np.arange(1.0, 10.01, 0.25) if fv(0.5, m) >= 0.10), np.nan)
    out = {"s_star": sstar, "fv_s1": fv(1.0, 1.0), "fv_m3": fv(0.5, 3.0), "m_hub": mstar, "ld_m_hub": lab_default_hub_m(N, K)}
    if T is not None:
        for n in ("NVDA", "OPENAI", "ORCL", "CRWV"):
            for c in ("eigc", "circularity", "debtrank", "vulnerability"):
                if c in T: out[f"{c}_{n}"] = float(T.loc[n, c])
        out["top_eigc"] = T["eigc"].idxmax(); out["top_debtrank"] = T["debtrank"].idxmax()
    return out

rows = []
for f in (0.5, 0.75, 1.0, 1.25, 1.5):
    E = E0.copy(); est = E.verified == "N"; E.loc[est, "amount_bn"] = E0.loc[est, "amount_bn"] * f
    E["flow"] = E["amount_bn"] / E["years"]
    rows.append({"scale": f, **evaluate(E)})
G = pd.DataFrame(rows); G.to_csv("outputs/edge_uncertainty.csv", index=False); print(G.round(3).to_string(index=False))

mc = []
for _ in range(200):
    E = E0.copy(); est = E.verified == "N"
    E.loc[est, "amount_bn"] = E0.loc[est, "amount_bn"].values * rng.uniform(0.5, 1.5, est.sum()); E["flow"] = E["amount_bn"] / E["years"]
    mc.append(evaluate(E))
M = pd.DataFrame(mc)
num = M.select_dtypes("number"); S = pd.DataFrame({"p05": num.quantile(.05), "median": num.median(), "p95": num.quantile(.95)})
S.to_csv("outputs/edge_uncertainty_mc.csv"); print(S.round(3).to_string())
print("top eigc:", M["top_eigc"].value_counts().to_dict(), "| top debtrank:", M["top_debtrank"].value_counts().to_dict())
