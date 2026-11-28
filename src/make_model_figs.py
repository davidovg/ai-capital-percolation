"""
make_model_figs.py — figures of the graph model on the 2026 balance sheets
  slides_fig/fuel.png      fuel decomposition (paper Fig. 1)
  slides_fig/cascade.png   demand-shock sweep: failed value and DebtRank
  slides_fig/crystal.png   crystallisation surface, extended to eight years so the hub boundary is visible
Reads outputs/node_table.csv, outputs/cascade_curve.csv and recomputes the surface with ai_capital_percolation.py.
"""
import importlib.util, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 13})
EMBER, STEEL, PURP, GREY, ORANGE = "#c0392b", "#2c6fbb", "#7d3c98", "#6b7280", "#e67e22"
COL = {"supplier": EMBER, "hyperscaler": STEEL, "neocloud": PURP, "model_lab": ORANGE, "lender": GREY}

T = pd.read_csv("outputs/node_table.csv", index_col=0)
N = pd.read_csv("data/nodes.csv").set_index("node")

# ---------- fuel ----------
fig, ax = plt.subplots(figsize=(8.6, 6.0))
size = 1800 * np.sqrt(N["value_bn"] / N["value_bn"].max()) + 60
for n in T.index:
    ax.scatter(T.loc[n, "dryness"], T.loc[n, "vulnerability"], s=size[n], c=COL[N.loc[n, "class"]], alpha=.85, edgecolor="white", lw=1.2, zorder=3)
off = {"NVDA": (0, 0), "MSFT": (18, 8), "PRIVCRED": (-12, -22), "AMD": (-30, 6), "SOFTBANK": (22, 2), "OPENAI": (14, 12), "ANTHROPIC": (-6, -24), "XAI": (16, -4),
       "GOOGL": (0, 14), "AMZN": (0, 16), "META": (0, 14), "NEBIUS": (-30, 8), "CRWV": (-8, 14), "ORCL": (16, 0)}
for n in T.index:
    dx, dy = off.get(n, (8, 6)); inside = n == "NVDA"
    ax.annotate(n, (T.loc[n, "dryness"], T.loc[n, "vulnerability"]), xytext=(dx, dy), textcoords="offset points", fontsize=10.5, fontweight="bold",
                ha="center" if inside else "left", va="center", color="white" if inside else "#222")
ax.axhline(1.0, ls=":", c="grey"); ax.axvline(0.5, ls=":", c="grey")
ax.set_xlabel("dryness  =  uncovered share of capex + fixed charges   (the fuel)"); ax.set_ylabel("network exposure / equity   (the forest)")
ax.set_xlim(-0.12, 1.12); ax.set_ylim(-0.2, 1.75)
ax.text(0.98, 1.62, "equity: balance sheets filed to August 2026", ha="right", fontsize=9.5, color=GREY)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("slides_fig/fuel.png", dpi=170); plt.close(fig)

# ---------- cascade ----------
C = pd.read_csv("outputs/cascade_curve.csv", index_col=0)
fig, ax = plt.subplots(figsize=(8.6, 5.4))
ax.plot(C.index, C["failed_value"], c=EMBER, lw=3, label="failed share of network value")
ax.plot(C.index, C["debtrank"], c=STEEL, lw=2, ls="--", label="DebtRank distress (continuous)")
s_star = float(C.index[(C["failed_value"] > 0)][0]) if (C["failed_value"] > 0).any() else np.nan
ax.axvline(s_star, ls=":", c="grey"); ax.text(s_star + 0.01, 0.9 * ax.get_ylim()[1], f"s* = {s_star:.2f}: Oracle fails", fontsize=10.5, color=GREY)
ax.set_xlabel("shock to end-user AI revenue"); ax.set_ylabel("share of network value"); ax.legend(loc="center right")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("slides_fig/cascade.png", dpi=170); plt.close(fig)

# ---------- crystallisation surface to eight years ----------
spec = importlib.util.spec_from_file_location("acp", "ai_capital_percolation.py"); acp = importlib.util.module_from_spec(spec); spec.loader.exec_module(acp)
N2, E = acp.load(); F, X, W, K = acp.build_matrices(N2, E)
shocks = np.round(np.arange(0.1, 1.001, 0.05), 2); mults = np.round(np.arange(1.0, 8.01, 0.25), 2)
M = np.zeros((len(mults), len(shocks)))
for a, m in enumerate(mults):
    for b, s in enumerate(shocks): M[a, b] = acp.cascade_threshold(N2, K, s, mult=m)["failed_value"]
pd.DataFrame(M, index=mults, columns=shocks).to_csv("outputs/crystallisation_map_8y.csv")
fig, ax = plt.subplots(figsize=(8.6, 5.4))
im = ax.pcolormesh(shocks, mults, M, cmap="OrRd", vmin=0, vmax=0.35, shading="nearest")
cb = fig.colorbar(im, ax=ax); cb.set_label("failed value share")
ax.axhline(5.0, ls="--", c=GREY, lw=1.2); ax.text(0.12, 5.12, "term of the largest commitments (5 years)", color=GREY, fontsize=9.5)
ax.text(0.55, 2.0, "Oracle, then CoreWeave (2–3%)", color=PURP, fontsize=12, fontweight="bold", ha="center")
hub = next((m for m in mults if M[list(mults).index(m), list(shocks).index(0.5)] >= 0.10), None)
if hub: ax.text(0.55, hub + 0.3, f"+ Nvidia (29%) only from m = {hub:.2f}", color="white", fontsize=12, fontweight="bold", ha="center")
ax.set_xlabel("shock to end-user AI revenue"); ax.set_ylabel("years of commitments due at once")
fig.tight_layout(); fig.savefig("slides_fig/crystal.png", dpi=170); plt.close(fig)
print("figures written; hub boundary at m =", hub, "| s* =", s_star)
