"""
bridge_figure.py — honest version of the bridge-test figure.
Among the listed nodes every deal-linked pair is a Nvidia pair (7 of 7), so a
regression line on log(exposure) is a projection fitted to seven points; the
figure shows the comparison the test actually makes (linked vs unlinked pairs)
and reports a node-permutation (QAP) p-value for the group difference.
Outputs: slides_fig/fig_bridge.png, outputs/bridge_groups.json
"""
import json, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.dates as mdates, matplotlib.ticker as mticker
plt.rcParams.update({"font.size": 11, "axes.titlesize": 11.5})
EMBER, STEEL, PURP, GREY, ORANGE = "#c0392b", "#2c6fbb", "#7d3c98", "#6b7280", "#e67e22"
rng = np.random.default_rng(7)

P = pd.read_csv("outputs/bridge_pairs.csv"); P["linked"] = P.mutual_exposure_bn > 0
nodes = sorted(set(P.i) | set(P.j)); n = len(nodes); ix = {v: k for k, v in enumerate(nodes)}
R = np.full((n, n), np.nan); Lk = np.zeros((n, n), bool)
for _, r in P.iterrows():
    a, b = ix[r.i], ix[r.j]; R[a, b] = R[b, a] = r.rho; Lk[a, b] = Lk[b, a] = r.linked
iu = np.triu_indices(n, 1)
def gap(Lm): return np.nanmean(R[iu][Lm[iu]]) - np.nanmean(R[iu][~Lm[iu]])
obs = gap(Lk)
perm = []
for _ in range(5000):
    p = rng.permutation(n); perm.append(gap(Lk[np.ix_(p, p)]))
pval = float(np.mean(np.abs(perm) >= abs(obs)))
# within the seven linked pairs: does the size of the flow order co-movement?
lk = P[P.linked]; rho_s = lk[["rho", "mutual_exposure_bn"]].rank().corr().iloc[0, 1]
S = {"linked_mean": float(P[P.linked].rho.mean()), "unlinked_mean": float(P[~P.linked].rho.mean()), "gap": float(obs), "qap_p_gap": pval,
     "n_linked": int(P.linked.sum()), "n_unlinked": int((~P.linked).sum()), "spearman_within_linked": float(rho_s),
     "same_class_mean": float(P[P.same_class == 1].rho.mean()), "cross_class_mean": float(P[P.same_class == 0].rho.mean())}
json.dump(S, open("outputs/bridge_groups.json", "w"), indent=1); print(S)

T = pd.read_csv("outputs/bridge_linked_vs_unlinked.csv", index_col=0, parse_dates=True)
fw = pd.read_csv("outputs/fire_weather.csv", index_col=0, parse_dates=True)

fig, ax = plt.subplots(1, 2, figsize=(12, 4.8), gridspec_kw={"width_ratios": [1, 1.25]})
x0 = np.where(P.linked, 1.0, 0.0) + rng.uniform(-0.12, 0.12, len(P))
col = np.where(P.same_class == 1, GREY, STEEL)
ax[0].scatter(x0, P.rho, c=col, s=42, alpha=.85, zorder=3)
for g, xx in [(False, 0.0), (True, 1.0)]:
    m = P[P.linked == g].rho.mean(); ax[0].hlines(m, xx - 0.25, xx + 0.25, color=EMBER, lw=2.2, zorder=4); ax[0].text(xx + 0.27, m, f"mean {m:.3f}", va="center", fontsize=9, color=EMBER)
lab = {("CRWV", "NEBIUS"), ("ORCL", "CRWV"), ("ORCL", "NEBIUS"), ("NVDA", "CRWV"), ("NVDA", "ORCL"), ("NVDA", "AMZN"), ("GOOGL", "AMZN")}
for k, r in P.iterrows():
    if (r.i, r.j) in lab or (r.j, r.i) in lab:
        ax[0].annotate(f"{r.i}–{r.j}", (x0[k], r.rho), xytext=(6, 0), textcoords="offset points", fontsize=7.5, va="center")
ax[0].set_xticks([0, 1]); ax[0].set_xticklabels([f"no disclosed flow\n({S['n_unlinked']} pairs)", f"deal-linked\n({S['n_linked']} pairs, all with Nvidia)"])
ax[0].set_xlim(-0.6, 1.9); ax[0].set_ylabel("return correlation, last 252 days")
ax[0].scatter([], [], c=GREY, s=42, label="same industry class"); ax[0].scatter([], [], c=STEEL, s=42, label="different class"); ax[0].legend(fontsize=8, loc="upper right")
ax[0].set_title(f"Linked vs unlinked pairs: gap {obs:+.3f}, QAP p = {pval:.2f}")
ax[1].plot(T.index, T["linked"], c=EMBER, lw=1.6, label="deal-linked pairs")
ax[1].plot(T.index, T["unlinked"], c=STEEL, lw=1.6, label="unlinked pairs")
ax[1].fill_between(T.index, T["unlinked"], T["linked"], color=EMBER, alpha=.08)
k = fw["kappa"].dropna(); a2 = ax[1].twinx(); a2.plot(k.index, k, c="grey", lw=.8, alpha=.6, label="forest κ (right)"); a2.set_ylabel("κ", color="grey"); a2.legend(fontsize=8, loc="upper left")
ax[1].set_ylabel("mean 63-day correlation"); ax[1].set_title("Linked vs unlinked pairs over time"); ax[1].legend(fontsize=8.5, loc="upper right")
ax[1].xaxis.set_major_locator(mdates.YearLocator()); ax[1].xaxis.set_major_formatter(mdates.DateFormatter("%Y")); ax[1].xaxis.set_minor_locator(mticker.NullLocator())
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("slides_fig/fig_bridge.png", dpi=170); print("figure written")
