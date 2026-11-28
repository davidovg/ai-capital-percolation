"""
bridge_test.py — do the two percolations agree?
================================================
The deal graph (weights = disclosed dollar flows) and the correlation graph
(edges = |rho| >= 0.3 between equity returns) are two measurements of the
same forest. This tests whether they agree: does balance-sheet linkage
between two listed nodes predict their return co-movement?

  rho_ij  =  a + b * log(1 + X_ij + X_ji) + c * same_class_ij + e_ij

Dyadic data violate independence, so the p-value is a Mantel (QAP) test:
node labels of the exposure matrix are permuted 2,000 times and the slope
re-estimated; the reported p is the share of permuted |b| >= observed.

Also reported: Spearman rank correlation of the two matrices' upper
triangles, and a monthly series of mean correlation among LINKED pairs vs
UNLINKED pairs (is the market starting to price the links?), overlaid on
the forest kappa from fire_weather.csv if present.

Inputs : rft_fire/prices.csv, data/edges.csv + data/nodes.csv (via
         ai_capital_percolation.py), optional outputs/fire_weather.csv
Outputs: outputs/bridge_pairs.csv, outputs/bridge_linked_vs_unlinked.csv,
         outputs/fig_bridge.png
"""

import os, importlib.util
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.abspath(__file__))
PRICES = os.path.join(BASE, "rft_fire", "prices.csv")
OUTDIR = os.path.join(BASE, "outputs"); os.makedirs(OUTDIR, exist_ok=True)
WINDOW_DAYS = 252          # primary cross-section: last year (all 9 listed nodes trade)
CORR_WIN = 63              # for the monthly linked-vs-unlinked series
N_PERM = 2000
SEED = 7

NODE2RIC = {"NVDA": "NVDA.O", "AMD": "AMD.O", "MSFT": "MSFT.O", "GOOGL": "GOOGL.O",
            "AMZN": "AMZN.O", "META": "META.O", "ORCL": "ORCL.N", "CRWV": "CRWV.O",
            "NEBIUS": "NBIS.O"}


def load_model():
    spec = importlib.util.spec_from_file_location("m", os.path.join(BASE, "ai_capital_percolation.py"))
    m = importlib.util.module_from_spec(spec)
    cwd = os.getcwd(); os.chdir(BASE)
    spec.loader.exec_module(m)
    N, E = m.load(); F, X, W, K = m.build_matrices(N, E)
    os.chdir(cwd)
    return N, F, X


def upper(Mx):
    iu = np.triu_indices_from(Mx, 1)
    return Mx[iu]


def mantel(rho, expo, same, hub, n_perm=N_PERM, seed=SEED):
    """Slope of rho on log(1+expo) controlling same-class and hub-pair, QAP permutation p."""
    rng = np.random.default_rng(seed)
    n = rho.shape[0]
    y = upper(rho)
    def fit(Ex):
        Xd = np.column_stack([np.ones_like(y), np.log1p(upper(Ex)), upper(same), upper(hub)])
        b = np.linalg.lstsq(Xd, y, rcond=None)[0]
        r = y - Xd @ b
        r2 = 1 - r.var() / y.var()
        return b, r2
    b_obs, r2 = fit(expo)
    cnt = 0
    for _ in range(n_perm):
        p = rng.permutation(n)
        b_p, _ = fit(expo[np.ix_(p, p)])
        cnt += abs(b_p[1]) >= abs(b_obs[1])
    return b_obs, r2, cnt / n_perm


def main():
    N, F, X = load_model()
    px = pd.read_csv(PRICES, index_col=0, parse_dates=True)
    nodes = [n for n, r in NODE2RIC.items() if r in px.columns]
    rics = [NODE2RIC[n] for n in nodes]
    print(f"listed deal-graph nodes with prices: {nodes}")

    r = np.log(px[rics]).diff()
    r.columns = nodes
    n = len(nodes)

    # --- pairwise objects on the deal graph ---
    Xs = X.loc[nodes, nodes].values; Xm = Xs + Xs.T                      # mutual exposure
    Fs = F.loc[nodes, nodes].clip(lower=0).values; Fm = Fs + Fs.T         # mutual money flow
    cls = np.array(N.loc[nodes, "class"].astype(str).tolist(), dtype=object)
    same = np.array([[float(a == b_) for b_ in cls] for a in cls])
    linked = (Xm > 0)
    hub = np.zeros((n, n)); hub[nodes.index("NVDA"), :] = 1; hub[:, nodes.index("NVDA")] = 1   # NVDA-pair dummy
    print(f"NOTE: among listed nodes, {int(upper(linked).sum())} linked pairs, of which "
          f"{int((upper(linked) & (upper(hub) > 0)).sum())} involve NVDA — linkage is nearly 'paired with the hub'; "
          f"the hub dummy and the factor-residual spec below control for that.")

    # --- primary cross-section: last WINDOW_DAYS ---
    rw = r.iloc[-WINDOW_DAYS:]
    rho = rw.corr(min_periods=int(WINDOW_DAYS * 0.6)).values
    ok = ~np.isnan(upper(rho))
    # factor residuals: strip the common AI factor (equal-weight index of all price columns)
    fac = np.log(px).diff().iloc[-WINDOW_DAYS:].mean(axis=1)
    res = rw.apply(lambda c: c - np.polyfit(fac[c.notna()], c.dropna(), 1)[0] * fac if c.notna().sum() > 30 else c)
    rho_res = res.corr(min_periods=int(WINDOW_DAYS * 0.6)).values
    print(f"\nCross-section: last {WINDOW_DAYS} trading days, {ok.sum()} of {n*(n-1)//2} pairs with data")

    for label, R in [("raw correlation", rho), ("factor-residual correlation", rho_res)]:
        b, r2, p = mantel(np.nan_to_num(R, nan=np.nanmean(upper(R))), Xm, same, hub)
        print(f"  [{label}]  rho_ij = {b[0]:.3f} + {b[1]:.3f} * log(1 + X_ij + X_ji) + {b[2]:.3f} * same_class + {b[3]:.3f} * NVDA_pair")
        print(f"             R2 = {r2:.3f}   Mantel/QAP p for the exposure slope = {p:.3f}  ({N_PERM} node permutations)")
    b, r2, p = mantel(np.nan_to_num(rho, nan=np.nanmean(upper(rho))), Xm, same, hub)
    from scipy.stats import spearmanr
    rs, ps = spearmanr(upper(Xm)[ok], upper(rho)[ok])
    print(f"  Spearman(exposure, correlation) = {rs:.3f} (naive p = {ps:.3f}; dyadic, so trust the Mantel p)")
    ml, mu = upper(rho)[ok & upper(linked)].mean(), upper(rho)[ok & ~upper(linked)].mean()
    print(f"  mean rho: linked pairs {ml:.3f} vs unlinked pairs {mu:.3f}  (n = {(ok & upper(linked)).sum()} / {(ok & ~upper(linked)).sum()})")

    # pair table
    iu = np.triu_indices(n, 1)
    pairs = pd.DataFrame({"i": [nodes[a] for a in iu[0]], "j": [nodes[b_] for b_ in iu[1]],
                          "rho": upper(rho), "mutual_exposure_bn": upper(Xm), "mutual_flow_bn": upper(Fm),
                          "same_class": upper(same).astype(int)}).sort_values("mutual_exposure_bn", ascending=False)
    pairs.to_csv(os.path.join(OUTDIR, "bridge_pairs.csv"), index=False)
    print("\nTop pairs by mutual exposure:")
    print(pairs.head(10).round(3).to_string(index=False))

    # --- monthly linked vs unlinked mean correlation ---
    rows = {}
    for t in range(CORR_WIN, len(r), 21):
        C = r.iloc[t - CORR_WIN:t].corr(min_periods=int(CORR_WIN * 0.8)).values
        u = upper(C); okk = ~np.isnan(u)
        L = okk & upper(linked); U = okk & ~upper(linked)
        if L.sum() >= 3 and U.sum() >= 3:
            rows[r.index[t]] = {"linked": u[L].mean(), "unlinked": u[U].mean()}
    S = pd.DataFrame(rows).T
    S["gap"] = S["linked"] - S["unlinked"]
    S.to_csv(os.path.join(OUTDIR, "bridge_linked_vs_unlinked.csv"))
    print(f"\nLinked-minus-unlinked correlation gap: mean {S['gap'].mean():.3f}, last 12m {S['gap'].iloc[-12:].mean():.3f}, "
          f"now {S['gap'].iloc[-1]:.3f}")

    # --- figure ---
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
    x = np.log1p(upper(Xm)); y = upper(rho)
    ax[0].scatter(x[ok], y[ok], c=np.where(upper(same)[ok] == 1, "#5d6d7e", "#2c6fbb"), s=45, alpha=.85)
    for a_, b_, xx, yy in zip(iu[0], iu[1], x, y):
        if ok[list(zip(iu[0], iu[1])).index((a_, b_))] and (xx > 1.5 or yy > 0.75):
            ax[0].annotate(f"{nodes[a_]}\u2013{nodes[b_]}", (xx, yy), fontsize=7, xytext=(3, 3), textcoords="offset points")
    xs = np.linspace(0, x.max(), 50)
    ax[0].plot(xs, b[0] + b[1] * xs, c="#c0392b", lw=1.5, label=f"slope {b[1]:.3f}, QAP p = {p:.2f}")
    ax[0].set_xlabel("log(1 + mutual exposure, $bn)"); ax[0].set_ylabel(f"return correlation, last {WINDOW_DAYS}d")
    ax[0].set_title("Does the deal graph predict co-movement?", fontsize=11); ax[0].legend(fontsize=9)
    ax[1].plot(S.index, S["linked"], c="#c0392b", lw=1.6, label="linked pairs (X>0)")
    ax[1].plot(S.index, S["unlinked"], c="#2c6fbb", lw=1.6, label="unlinked pairs")
    ax[1].fill_between(S.index, S["unlinked"], S["linked"], color="#c0392b", alpha=.08)
    fw = os.path.join(OUTDIR, "fire_weather.csv")
    if os.path.exists(fw):
        k = pd.read_csv(fw, index_col=0, parse_dates=True)["kappa"].dropna()
        a2 = ax[1].twinx(); a2.plot(k.index, k, c="grey", lw=.8, alpha=.6, label="forest \u03ba (right)")
        a2.set_ylabel("\u03ba", color="grey"); a2.legend(fontsize=8, loc="upper left")
    ax[1].set_title("Mean 63d correlation: linked vs unlinked deal-graph pairs", fontsize=11); ax[1].legend(fontsize=9, loc="upper right")
    for a in ax: a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(OUTDIR, "fig_bridge.png"), dpi=150)

    print("\nReading guide: a positive slope with QAP p < 0.05 means disclosed linkage predicts co-movement "
          "and the two percolations are one story. A null means the market-implied forest is pricing "
          "something other than the disclosed flows (industry, factor, or sentiment) \u2014 report either.")
    print(f"Saved -> {OUTDIR}/bridge_pairs.csv, bridge_linked_vs_unlinked.csv, fig_bridge.png")


if __name__ == "__main__":
    main()
