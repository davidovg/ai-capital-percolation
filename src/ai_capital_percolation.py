"""
ai_capital_percolation.py — VSIM'26
===================================
Percolation in the AI capital stack.

The circular-deals diagram is treated as a weighted directed graph and four
things are computed on it:

  1. EIGENVECTOR CENTRALITY   — which node is the keystone, empirically.
  2. REVENUE CIRCULARITY      — per node, the share of committed inflows that
                                come from counterparties the node itself funds
                                (directly or within L hops).  This is the
                                measurable version of "the same dollar shows up
                                as revenue twice".
  3. DEBTRANK                 — Battiston et al. (2012) systemic impact of each
                                node, run as a distress-propagation process on
                                exposures scaled by each node's capital.
  4. PERCOLATION SWEEP        — shock end-demand (model-lab revenue) by s in
                                [0,1] and trace value-weighted cascade size;
                                the threshold is where dC/ds peaks.

Two-layer reading, as in the duration paper: the GRAPH sets how far a failure
travels; the FUEL (utilisation, GPU depreciation, power cost, refi spreads)
sets whether one starts.  Only the first is modelled here.

DATA HEALTH WARNING.  data/nodes.csv and data/edges.csv ship with a mix of
reported figures and clearly-flagged estimates (verified column).  The script
refuses to run silently on unverified inputs: it prints the exposure of every
result to the unverified share.  Fix the numbers before publication.

Outputs -> outputs/
"""

import os
import numpy as np
import pandas as pd
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# --------------------------------------------------------------------------- #
# CONFIG
# --------------------------------------------------------------------------- #
DATA        = "data"
OUTDIR      = "outputs"
ANNUALISE   = True      # divide multi-year commitments by their year count
CYCLE_HOPS  = 3         # max path length counted as "circular" revenue
SHOCK_GRID  = np.round(np.arange(0.0, 1.001, 0.02), 3)
SHOCK_REF   = 0.50      # shock level used for the keystone-removal test
EQUITY_HAIRCUT = 1.0    # equity stakes are first-loss: full pass-through
DEBT_HAIRCUT   = 0.60
GUAR_HAIRCUT   = 0.30   # expected draw on capped contingent guarantees   # secured DC debt recovers ~40% in default (assumption)
SEED        = 7

os.makedirs(OUTDIR, exist_ok=True)


# --------------------------------------------------------------------------- #
# 1. Load
# --------------------------------------------------------------------------- #
def load():
    N = pd.read_csv(os.path.join(DATA, "nodes.csv")).set_index("node")
    E = pd.read_csv(os.path.join(DATA, "edges.csv"))
    E["amount_bn"] = pd.to_numeric(E["amount_bn"], errors="coerce")
    E["years"] = pd.to_numeric(E["years"], errors="coerce").fillna(1).clip(lower=1)
    E["flow"] = E["amount_bn"] / E["years"] if ANNUALISE else E["amount_bn"]

    bad = set(E["payer"]) | set(E["receiver"]) - set(N.index)
    missing = [x for x in bad if x not in N.index]
    if missing:
        raise SystemExit(f"edges reference unknown nodes: {missing}")

    unv_n = (N["verified"] == "N").mean()
    unv_e = (E["verified"] == "N")
    print(f"Nodes: {len(N)} ({unv_n:.0%} unverified) | Edges: {len(E)} "
          f"({unv_e.mean():.0%} unverified, {E.loc[unv_e,'flow'].sum()/E['flow'].sum():.0%} "
          f"of flow by value)")
    return N, E


# --------------------------------------------------------------------------- #
# 2. Matrices
# --------------------------------------------------------------------------- #
def build_matrices(N, E):
    """
    F  — money-flow matrix.  F[p, r] = annual flow from payer p to receiver r.
         Equity and debt count as flows too (investor -> investee).
    X  — exposure matrix.  X[i, j] = value node i loses if node j fails.
         A receiver is exposed to its payer (the commitment may not be honoured);
         an equity holder is exposed to the investee; a lender likewise, net of
         assumed recovery.
    """
    idx = list(N.index)
    n = len(idx)
    pos = {c: i for i, c in enumerate(idx)}
    F = np.zeros((n, n))
    X = np.zeros((n, n))
    K = {"commitment": np.zeros((n, n)), "equity": np.zeros((n, n)),
         "debt": np.zeros((n, n)), "guarantee": np.zeros((n, n))}

    for _, r in E.iterrows():
        p, q, f = pos[r["payer"]], pos[r["receiver"]], float(r["flow"])
        F[p, q] += f
        K[r["kind"]][p, q] += f
        if r["kind"] == "commitment":
            X[q, p] += f                      # receiver exposed to payer
        elif r["kind"] == "equity":
            X[p, q] += f * EQUITY_HAIRCUT     # investor exposed to investee
        elif r["kind"] == "debt":
            X[p, q] += f * DEBT_HAIRCUT       # lender exposed to borrower
        elif r["kind"] == "guarantee":
            F[p, q] -= f                      # remove from money-flow graph
            X[p, q] += f * GUAR_HAIRCUT       # guarantor exposed to obligor

    F = pd.DataFrame(F, index=idx, columns=idx)
    X = pd.DataFrame(X, index=idx, columns=idx)
    K = {k: pd.DataFrame(v, index=idx, columns=idx) for k, v in K.items()}

    cap = N["capital_bn"].astype(float).clip(lower=1e-6)
    W = X.div(cap, axis=0).clip(upper=1.0)    # DebtRank impact matrix
    return F, X, W, K


# --------------------------------------------------------------------------- #
# 3. Centrality and circularity
# --------------------------------------------------------------------------- #
def centrality(F):
    G = nx.from_pandas_adjacency(F, create_using=nx.DiGraph)
    try:
        eig = nx.eigenvector_centrality_numpy(G, weight="weight")
    except Exception:
        eig = nx.pagerank(G, weight="weight")
    pr = nx.pagerank(G, weight="weight")
    return pd.DataFrame({"eigc": pd.Series(eig), "pagerank": pd.Series(pr)})


def circularity(F, N, hops=CYCLE_HOPS):
    """
    For each node i, the share of its inflows that arrive from counterparties
    reachable FROM i within `hops` steps of the money-flow graph — i.e. revenue
    that i is, directly or indirectly, itself funding.
    """
    G = nx.from_pandas_adjacency(F, create_using=nx.DiGraph)
    out = {}
    for i in F.index:
        reach = set(nx.single_source_shortest_path_length(G, i, cutoff=hops)) - {i}
        inflow = F[i].clip(lower=0)                     # column = money into i
        tot = inflow.sum() + float(N.loc[i, "ext_rev_bn"])
        circ = inflow[[j for j in inflow.index if j in reach]].sum()
        out[i] = {"inflow_bn": tot, "circular_bn": circ,
                  "circularity": circ / tot if tot > 0 else 0.0}
    return pd.DataFrame(out).T


# --------------------------------------------------------------------------- #
# 4. DebtRank (Battiston et al. 2012)
# --------------------------------------------------------------------------- #
def debtrank(W, v, h0, max_iter=200):
    """
    W    : impact matrix, W[i,j] = loss to i per unit distress of j, in [0,1]
    v    : economic value weights (normalised inside)
    h0   : initial distress vector in [0,1]
    Returns (DebtRank, final distress vector).
    States: 0 undistressed, 1 distressed, 2 inactive (already propagated).
    """
    Wm = W.values
    v = np.asarray(v, dtype=float)
    v = v / v.sum()
    h = np.asarray(h0, dtype=float).copy()
    state = np.where(h > 0, 1, 0)

    for _ in range(max_iter):
        active = state == 1
        if not active.any():
            break
        h_new = np.minimum(1.0, h + Wm[:, active] @ h[active])
        state_new = state.copy()
        state_new[active] = 2
        state_new[(h_new > h) & (state_new == 0)] = 1
        if np.allclose(h_new, h) and (state_new == state).all():
            break
        h, state = h_new, state_new

    return float(v @ h - v @ np.asarray(h0, dtype=float)), h


def debtrank_by_node(W, v, nodes):
    """Systemic impact of each node failing alone."""
    rows = {}
    for k, name in enumerate(nodes):
        h0 = np.zeros(len(nodes)); h0[k] = 1.0
        R, h = debtrank(W, v, h0)
        rows[name] = {"debtrank": R,
                      "nodes_hit": int((h > 0.01).sum()) - 1,
                      "mean_distress": float(h.mean())}
    return pd.DataFrame(rows).T.sort_values("debtrank", ascending=False)


# --------------------------------------------------------------------------- #
# 5b. Threshold cascade (bootstrap percolation)
# --------------------------------------------------------------------------- #
def cascade_threshold(N, K, s, drop=None, mult=1.0):
    """
    Discrete contagion.  DebtRank is linear in the initial shock by
    construction, so it cannot produce a phase transition; this model can.

    Event: end-demand revenue falls by s, so the model labs honour only
    (1 - s) of their committed payments.  A counterparty fails when cumulative
    losses exceed its capital buffer.  A failed node stops paying entirely,
    its equity is written off, and secured lenders recover (1 - DEBT_HAIRCUT).
    Iterate to a fixed point.
    """
    idx = list(N.index)
    if drop:
        idx = [c for c in idx if c != drop]
    C = K["commitment"].loc[idx, idx].values * mult
    Q = K["equity"].loc[idx, idx].values
    D = K["debt"].loc[idx, idx].values * mult
    G = K["guarantee"].loc[idx, idx].values
    cap = N.loc[idx, "capital_bn"].astype(float).values
    val = N.loc[idx, "value_bn"].astype(float).values
    lab = N.loc[idx, "end_demand"].astype(float).values.astype(bool)

    loss = np.zeros(len(idx))
    failed = np.zeros(len(idx), dtype=bool)

    loss += s * C[lab, :].sum(axis=0)          # labs cut payments by s

    for _ in range(100):
        new = (~failed) & (loss > cap)
        if not new.any():
            break
        for f in np.where(new)[0]:
            residual = (1 - s) if lab[f] else 1.0
            loss += residual * C[f, :]         # unpaid commitments
            loss += Q[:, f]                    # equity written off
            loss += DEBT_HAIRCUT * D[:, f]     # lender loss given default
            loss += GUAR_HAIRCUT * G[:, f]     # guarantees called
        failed |= new
        loss[failed] = np.maximum(loss[failed], cap[failed])

    return {
        "failed_share": float(failed.mean()),
        "failed_value": float((val * failed).sum() / val.sum()),
        "stress": float(np.minimum(loss / cap, 1.0).mean()),
        "failed_nodes": [idx[i] for i in np.where(failed)[0]],
    }


# --------------------------------------------------------------------------- #
# 6. Percolation sweep on end demand
# --------------------------------------------------------------------------- #
def sweep(W, N, K, grid=SHOCK_GRID, drop=None):
    N_full = N
    idx = list(N.index)
    if drop:
        keep = [c for c in idx if c != drop]
        W = W.loc[keep, keep]
        N = N.loc[keep]
        idx = keep
    v = N["value_bn"].astype(float).values
    demand = N["end_demand"].astype(float).values
    rows = []
    for s in grid:
        h0 = demand * s
        R, h = debtrank(W, v, h0)
        vw = float((v * h).sum() / v.sum())
        ct = cascade_threshold(N_full, K, s, drop=drop)
        rows.append({"shock": s, "debtrank": R, "cascade": vw,
                     "nodes_hit": int((h > 0.05).sum()),
                     "failed_share": ct["failed_share"],
                     "failed_value": ct["failed_value"],
                     "stress": ct["stress"]})
    return pd.DataFrame(rows).set_index("shock")


def crystallisation_map(N, K, shocks=np.arange(0.1, 1.01, 0.05),
                        mults=np.arange(1.0, 5.01, 0.25)):
    """
    The central sensitivity.  `mult` is how many years of committed payments
    crystallise at once: 1 = orderly annual amortisation, 5 = the whole
    multi-year commitment stack comes due in one refinancing window.  The
    honest deliverable of this paper is this surface, not a point forecast.
    """
    M = np.zeros((len(mults), len(shocks)))
    for a, m in enumerate(mults):
        for b, s in enumerate(shocks):
            M[a, b] = cascade_threshold(N, K, s, mult=m)["failed_value"]
    return pd.DataFrame(M, index=np.round(mults, 2), columns=np.round(shocks, 2))


def threshold(C, col="failed_value"):
    d = C[col].diff() / pd.Series(C.index, index=C.index).diff()
    return float(d.idxmax()), float(d.max())


# --------------------------------------------------------------------------- #
# 6. Run
# --------------------------------------------------------------------------- #
def main():
    N, E = load()
    F, X, W, K = build_matrices(N, E)
    idx = list(N.index)

    cen = centrality(F)
    circ = circularity(F, N)
    dr = debtrank_by_node(W, N["value_bn"].astype(float).values, idx)

    tbl = cen.join(circ).join(dr).sort_values("debtrank", ascending=False)
    print("\n=== Node table ===")
    print(tbl.round(3).to_string())
    print(f"\nKeystone by eigenvector centrality: {cen['eigc'].idxmax()}"
          f"  | by DebtRank: {dr.index[0]}")

    C = sweep(W, N, K)
    s_crit, slope = threshold(C)
    print("\n=== Percolation sweep (shock to end demand) ===")
    print(C[["debtrank","cascade","failed_share","failed_value","stress"]].loc[::5].round(3).to_string())
    print(f"\nthreshold: steepest cascade growth at s = {s_crit:.2f} "
          f"(dC/ds = {slope:.2f})")
    for s_ in (0.2, 0.4, 0.6, 0.8, 1.0):
        r = cascade_threshold(N, K, s_)
        print(f"  s={s_:.1f}  failed {r['failed_share']:.0%} of nodes / "
              f"{r['failed_value']:.0%} of value -> {r['failed_nodes']}")

    print("\n=== Keystone removal (cascade at s = %.2f) ===" % SHOCK_REF)
    base = C.loc[SHOCK_REF, "failed_value"]
    rem = {}
    for nd in idx:
        if N.loc[nd, "end_demand"] == 1:
            continue
        c = sweep(W, N, K, grid=np.array([SHOCK_REF]), drop=nd)["failed_value"].iloc[0]
        rem[nd] = {"cascade_without": c, "delta": c - base}
    R = pd.DataFrame(rem).T.sort_values("delta")
    print(R.round(3).to_string())

    M = crystallisation_map(N, K)
    print("\n=== Crystallisation map (rows = years of commitments due at once) ===")
    print(M.iloc[::4, ::3].round(2).to_string())

    # ---- figures --------------------------------------------------------- #
    fig = plt.figure(figsize=(14, 9))
    G = nx.from_pandas_adjacency(F, create_using=nx.DiGraph)
    ax0 = fig.add_subplot(2, 2, 1)
    pos = nx.spring_layout(G, seed=SEED, k=0.9, weight="weight")
    size = 200 + 4200 * (cen["eigc"] / cen["eigc"].max()).reindex(list(G.nodes))
    cmap = {"supplier": "#c0392b", "hyperscaler": "#2c6fbb", "neocloud": "#7d3c98",
            "model_lab": "#e67e22", "lender": "#5d6d7e"}
    cols = [cmap.get(N.loc[nd, "class"], "grey") for nd in G.nodes]
    wid = [0.4 + 3.0 * G[u][v]["weight"] / F.values.max() for u, v in G.edges]
    nx.draw_networkx_edges(G, pos, ax=ax0, width=wid, alpha=.35,
                           arrowsize=8, connectionstyle="arc3,rad=0.08")
    nx.draw_networkx_nodes(G, pos, ax=ax0, node_size=size, node_color=cols, alpha=.9)
    nx.draw_networkx_labels(G, pos, ax=ax0, font_size=7, font_color="white")
    ax0.set_title("Money-flow graph (size = eigenvector centrality)", fontsize=10)
    ax0.axis("off")

    ax1 = fig.add_subplot(2, 2, 2)
    ax1.plot(C.index, C["failed_value"], lw=2, c="#c0392b", label="failed (value share)")
    ax1.plot(C.index, C["cascade"], lw=1.4, c="#2c6fbb", ls="--", label="DebtRank distress")
    ax1.legend(fontsize=8)
    ax1.axvline(s_crit, ls=":", c="grey")
    ax1.annotate(f"steepest at s={s_crit:.2f}", (s_crit, 0.05), fontsize=8,
                 xytext=(s_crit + 0.05, 0.08), color="grey")
    ax1.set_xlabel("shock to end-user AI revenue")
    ax1.set_ylabel("value-weighted cascade size")
    ax1.set_title("Percolation of the capital stack", fontsize=10)

    ax2 = fig.add_subplot(2, 2, 3)
    t = tbl.sort_values("circularity", ascending=True)
    t = t[t["inflow_bn"] > 0]
    ax2.barh(t.index, t["circularity"], color="#2c6fbb", alpha=.85)
    ax2.set_xlabel("share of inflows funded by own counterparties")
    ax2.set_title(f"Revenue circularity (<= {CYCLE_HOPS} hops)", fontsize=10)

    ax3 = fig.add_subplot(2, 2, 4)
    im = ax3.imshow(M.values, origin="lower", aspect="auto", cmap="OrRd",
                    extent=[M.columns.min(), M.columns.max(),
                            M.index.min(), M.index.max()], vmin=0, vmax=max(0.1, float(M.values.max())))
    ax3.set_xlabel("shock to end-user AI revenue")
    ax3.set_ylabel("years of commitments crystallising at once")
    ax3.set_title("Failed share of network value", fontsize=10)
    fig.colorbar(im, ax=ax3, fraction=.046)

    for a in (ax1, ax2):
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUTDIR, "fig_ai_percolation.png"), dpi=150)

    # fuel layer: how dry is each tree
    ocf = N["ocf_bn"].astype(float); cap = N["capinv_bn"].astype(float)
    dry = ((cap - ocf) / cap.where(cap > 0, np.nan)).clip(0, 1)
    dry = dry.fillna((ocf < 0).astype(float))
    vul = X.sum(axis=1) / N["capital_bn"].astype(float)   # exposure / equity
    tbl["dryness"] = dry
    tbl["vulnerability"] = vul

    figf, axf = plt.subplots(figsize=(7.5, 6))
    sizes = 120 + 2400 * (N["value_bn"] / N["value_bn"].max())
    colsf = [cmap.get(N.loc[nd, "class"], "grey") for nd in N.index]
    axf.scatter(dry, vul, s=sizes, c=colsf, alpha=.85, edgecolor="white")
    for nd in N.index:
        axf.annotate(nd, (dry[nd], vul[nd]), fontsize=8, ha="center",
                     va="center", color="black")
    axf.axvline(0.5, ls=":", c="grey", lw=1); axf.axhline(1.0, ls=":", c="grey", lw=1)
    axf.set_xlabel("dryness: uncovered share of capex + fixed charges (fuel)")
    axf.set_ylabel("vulnerability: network exposure / equity capital (forest)")
    axf.set_title("The forest and how dry it is", fontsize=11)
    axf.spines[["top", "right"]].set_visible(False)
    figf.tight_layout()
    figf.savefig(os.path.join(OUTDIR, "fig_fuel.png"), dpi=150)

    tbl.to_csv(os.path.join(OUTDIR, "node_table.csv"))
    C.to_csv(os.path.join(OUTDIR, "cascade_curve.csv"))
    R.to_csv(os.path.join(OUTDIR, "keystone_removal.csv"))
    M.to_csv(os.path.join(OUTDIR, "crystallisation_map.csv"))
    X.to_csv(os.path.join(OUTDIR, "exposure_matrix.csv"))
    print(f"\nSaved -> {OUTDIR}/")

    unv = E["verified"] == "N"
    print(f"\nCAVEAT: {unv.mean():.0%} of edges and "
          f"{unv.groupby(E['kind']).mean().to_dict()} by kind are unverified "
          f"estimates. Every number above inherits that.")


if __name__ == "__main__":
    main()
