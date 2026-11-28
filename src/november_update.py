"""
november_update.py — the fire, measured: 7 Sep (pre) vs 13 Nov 2026 (post)
Produces: outputs/nov_cds_table.csv, nov_ddd.csv, nov_lppls_sep07.csv,
          slides_fig/fig_fire_before_after.png, outputs/nov_summary.json
"""
import json, importlib.util, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import matplotlib.dates as mdates, matplotlib.ticker as mticker
rng = np.random.default_rng(7)
PRE, POST = "2026-09-07", "2026-11-13"
EMBER, STEEL, PURP, GREY, ORANGE = "#c0392b", "#2c6fbb", "#7d3c98", "#6b7280", "#e67e22"

px = pd.read_csv("rft_fire/prices.csv", index_col=0, parse_dates=True)
cls = pd.read_csv("rft_fire/universe_classes.csv", index_col=0).iloc[:, 0]
C = pd.read_csv("rft_fire/cds_curves.csv", index_col=0, parse_dates=True)
M = pd.read_csv("outputs/merton_dd.csv", index_col=0, parse_dates=True)
fw = pd.read_csv("outputs/fire_weather.csv", index_col=0, parse_dates=True)
H = pd.read_csv("outputs/fire_weather_hazard.csv", index_col=0, parse_dates=True)
mac = pd.read_csv("rft_fire/macro.csv", index_col=0, parse_dates=True)
T = pd.read_csv("outputs/node_table.csv", index_col=0)
summary = {}

# ---------------- 1. CDS and DD, before/after ----------------
rows = []
for tic in ["ORCL", "CRWV", "NBIS", "NVDA", "SOFTBANK", "AMZN", "MSFT", "META", "GOOGL", "AMD", "DELL", "IBM", "CSCO", "INTU"]:
    r = {"name": tic}
    s5 = C.get(f"{tic}_5Y") if f"{tic}_5Y" in C else None
    if s5 is not None and s5.notna().sum():
        s5 = s5.dropna(); r["cds5_pre"] = s5.asof(PRE); r["cds5_post"] = s5.iloc[-1]; r["cds5_max"] = s5.loc[PRE:].max()
        r["cds5_max_date"] = str(s5.loc[PRE:].idxmax().date())
    if f"{tic}_1Y" in C and s5 is not None:
        s1 = C[f"{tic}_1Y"].dropna()
        if len(s1): r["slope15_pre"] = s5.asof(PRE) - s1.asof(PRE); r["slope15_post"] = s5.iloc[-1] - s1.iloc[-1]
    if f"{tic}_5Y_DRSK" in C:
        d = C[f"{tic}_5Y_DRSK"].dropna(); r["drsk_pre"] = d.asof(PRE); r["drsk_post"] = d.iloc[-1]
    if tic in M:
        m = M[tic].dropna(); r["dd_pre"] = m.asof(PRE); r["dd_post"] = m.iloc[-1]
    col = {"ORCL": "ORCL.N", "CRWV": "CRWV.O", "NBIS": "NBIS.O", "NVDA": "NVDA.O", "SOFTBANK": "9984.T", "AMZN": "AMZN.O",
           "MSFT": "MSFT.O", "META": "META.O", "GOOGL": "GOOGL.O", "AMD": "AMD.O", "DELL": "DELL.N", "IBM": "IBM.N", "CSCO": "CSCO.O", "INTU": "INTU.O"}[tic]
    if col in px:
        p = px[col].dropna(); r["eq_ret"] = p.iloc[-1] / p.asof(PRE) - 1
        pk = p.loc["2026-06":].idxmax(); r["eq_dd_from_peak"] = p.loc[pk:].min() / p[pk] - 1
    rows.append(r)
tab = pd.DataFrame(rows).set_index("name"); tab.to_csv("outputs/nov_cds_table.csv")
print("=== before/after ===\n", tab.round(2).to_string())

# ---------------- 2. index, kappa, forest ----------------
ai = [c for c in px.columns if cls.get(c, "ctl") != "ctl"]
idx = np.log(px[ai]).diff().mean(axis=1).fillna(0).cumsum().apply(np.exp)
pk = idx.loc["2026-06":].idxmax(); tr = idx.loc[pk:].idxmin()
k = fw["kappa"].dropna(); q95 = k.quantile(.95)
summary.update({"index_peak": str(pk.date()), "index_trough": str(tr.date()), "index_dd": float(idx[tr] / idx[pk] - 1),
                "index_now_vs_peak": float(idx.iloc[-1] / idx[pk] - 1),
                "kappa_pre": float(k.asof(PRE)), "kappa_oct15": float(k.asof("2026-10-15")), "kappa_nov05": float(k.asof("2026-11-05")),
                "kappa_post": float(k.iloc[-1]), "kappa_q95": float(q95), "kappa_max_since_sep": float(k.loc["2026-09":].max()),
                "kappa_pct_post": float((k < k.iloc[-1]).mean()),
                "fwd63_dd_on_sep07": float(H["dd"].asof(PRE)), "auc_oos": None})
# hazard AUC
oos = H.dropna(subset=["p_hat"]); pos = oos[oos.event == 1].p_hat.values; neg = oos[oos.event == 0].p_hat.values
summary["auc_oos"] = float((pos[:, None] > neg[None, :]).mean() + .5 * (pos[:, None] == neg[None, :]).mean())
# class returns since PRE
cr = {}
for c in sorted(set(cls.values)):
    names = [n for n in px.columns if cls.get(n) == c]
    rets = [px[n].dropna().iloc[-1] / px[n].dropna().asof(PRE) - 1 for n in names]
    cr[c] = float(np.mean(rets))
summary["class_ret_since_pre"] = cr
print("\nindex", summary["index_peak"], "->", summary["index_trough"], f"{summary['index_dd']:+.1%}")
print("kappa pre/oct15/nov5/now/q95:", [round(summary[x], 1) for x in ["kappa_pre", "kappa_oct15", "kappa_nov05", "kappa_post", "kappa_q95"]])
print("class returns since Sep 7:", {k_: f"{v:+.0%}" for k_, v in cr.items()})
print("hazard OOS AUC:", round(summary["auc_oos"], 2))

# ---------------- 3. LPPLS: what the 7-Sep data said, with the window-end test ----------------
spec = importlib.util.spec_from_file_location("fwm", "fire_weather.py"); fwm = importlib.util.module_from_spec(spec); spec.loader.exec_module(fwm)
L = []
for cut in ["2026-09-07", "2026-09-25"]:
    sub = idx.loc[:cut]
    R = fwm.lppls_t2_robustness(sub); R["data_cut"] = cut; L.append(R)
L = pd.concat(L); L.to_csv("outputs/nov_lppls_sep07.csv", index=False)
print("\nLPPLS window-end test on the pre-event data:\n", L.to_string(index=False))

# ---------------- 4. CDS DDD on four events ----------------
AI = {"NVDA": "NVDA", "AMD": "AMD", "CRWV": "CRWV", "META": "META", "GOOGL": "GOOGL", "MSFT": "MSFT", "AMZN": "AMZN", "SOFTBANK": "SOFTBANK"}
CTL = ["IBM", "CSCO", "INTU"]
circ = T["circularity"]
P = []
for tic in list(AI) + CTL:
    s = C[f"{tic}_5Y"].dropna() if f"{tic}_5Y" in C else None
    if s is None or len(s) < 60: continue
    P.append(pd.DataFrame({"date": s.index, "issuer": tic, "spread_bps": s.values, "ai": int(tic in AI),
                           "circ": float(circ.get(AI[tic], 0.0)) if tic in AI else 0.0}))
P = pd.concat(P, ignore_index=True)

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
    d = d[d.groupby("issuer")["date"].transform("min") < ev - pd.Timedelta(days=10)]      # issuer must have pre-period data
    cc = d.groupby("issuer")["circ"].transform("first")
    if perm:
        m = d.groupby("issuer")[["ai", "circ"]].first(); aiI = m[m.ai == 1].index
        cc = d["issuer"].map(pd.Series(rng.permutation(m.loc[aiI, "circ"].values), index=aiI)).fillna(0.0)
    d["x1"] = d.ai * (d.date >= ev); d["x2"] = d["x1"] * cc
    Z = demean(d, ["spread_bps", "x1", "x2"]); y = Z.spread_bps.values; X = Z[["x1", "x2"]].values
    b = np.linalg.lstsq(X, y, rcond=None)[0]; u = y - X @ b
    V = cvc(X, u, d.issuer.values) + cvc(X, u, d.date.astype(str).values) - cvc(X, u, (d.issuer.astype(str) + d.date.astype(str)).values)
    return b, b / np.sqrt(np.maximum(np.diag(V), 1e-12)), d.issuer.nunique(), int(d.groupby("issuer")["ai"].first().sum())
out = []
for ev, name in [("2026-07-08", "chip selloff"), ("2026-07-27", "capex/OpenAI credit"), ("2026-10-08", "funding shock"), ("2026-11-04", "correction / moratoria")]:
    b, t, n, nt = ddd(P, ev)
    tp = [ddd(P, ev, perm=True)[0][1] for _ in range(400)]
    pv = float(np.mean(np.abs(tp) >= abs(b[1])))
    out.append({"event": ev, "label": name, "b1": b[0], "t1": t[0], "b2": b[1], "t2": t[1], "perm_p": pv, "issuers": n, "treated": nt})
    print(f"{ev} {name:24s} b1={b[0]:+7.1f} (t={t[0]:5.2f})  b2={b[1]:+7.1f} (t={t[1]:5.2f})  perm p={pv:.2f}  n={n} ({nt} treated)")
D = pd.DataFrame(out); D.to_csv("outputs/nov_ddd.csv", index=False)
summary["ddd"] = out

# ---------------- 5. figure: before / after ----------------
plt.rcParams.update({"font.size": 12})
fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
# panel 1: the fire — index and the three classes
for c, col, lab in [("neo", PURP, "neoclouds"), ("semi", EMBER, "semis"), ("hyper", STEEL, "hyperscalers"), ("ctl", GREY, "controls")]:
    names = [n for n in px.columns if cls.get(n) == c]
    s = np.log(px[names].loc["2026-06":]).diff().mean(axis=1).fillna(0).cumsum().apply(np.exp)
    ax[0].plot(s.index, 100 * s, c=col, lw=2 if c != "ctl" else 1.2, label=lab)
ax[0].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1); ax[0].text(pd.Timestamp(PRE), 103, " 7 Sep snapshot", fontsize=9)
ax[0].axvspan(pd.Timestamp("2026-09-25"), pd.Timestamp("2026-10-15"), color=ORANGE, alpha=.12)
ax[0].text(pd.Timestamp("2026-09-26"), 113, "LPPLS t$_c$ band", fontsize=8, color=ORANGE)
ax[0].set_title("The fire: equal-weight class indices (1 Jun = 100)", fontsize=11); ax[0].legend(fontsize=9, loc="lower left")
ax[0].xaxis.set_major_locator(mdates.MonthLocator()); ax[0].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
# panel 2: kappa
kk = k.loc["2024":]
ax[1].plot(kk.index, kk, c=STEEL, lw=1.4, label="κ, AI-complex correlation network")
ax[1].axhline(q95, ls=":", c=EMBER); ax[1].text(kk.index[0], q95 * 1.02, "95th pct", fontsize=8, color=EMBER)
ax[1].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1)
ax[1].axvspan(pd.Timestamp("2026-10-06"), pd.Timestamp("2026-11-05"), color=EMBER, alpha=.08)
ax[1].annotate(f"{k.iloc[-1]:.0f} (80th pct)", (k.index[-1], k.iloc[-1]), xytext=(-80, 25), textcoords="offset points", fontsize=10, color=STEEL, fontweight="bold")
ax[1].set_title("The forest never percolated: κ stayed below its 95th pct", fontsize=11); ax[1].legend(fontsize=9, loc="upper left")
ax[1].xaxis.set_major_locator(mdates.YearLocator()); ax[1].xaxis.set_major_formatter(mdates.DateFormatter("%Y")); ax[1].xaxis.set_minor_locator(mticker.NullLocator()); ax[1].set_xlim(pd.Timestamp("2024-01-01"), pd.Timestamp("2026-12-31"))
# panel 3: credit at the nodes
for tic, col, lab in [("CRWV", PURP, "CoreWeave 5y CDS"), ("SOFTBANK", GREY, "SoftBank 5y CDS"), ("AMD", ORANGE, "AMD 5y CDS"), ("NVDA", EMBER, "Nvidia 5y CDS")]:
    s = C[f"{tic}_5Y"].dropna().loc["2026-06":]; ax[2].plot(s.index, s, c=col, lw=1.8 if tic in ("CRWV", "NVDA") else 1.2, label=lab)
o = C["ORCL_5Y_DRSK"].dropna().loc["2026-06":]; ax[2].plot(o.index, o, c=STEEL, lw=1.8, ls="--", label="Oracle (DRSK model, 5y)")
ax[2].set_yscale("log"); ax[2].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1)
ax[2].set_title("Credit repriced at the dry nodes; the hub barely moved", fontsize=11); ax[2].legend(fontsize=8, loc="lower right")
ax[2].yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}")); ax[2].yaxis.set_minor_formatter(mticker.NullFormatter())
ax[2].set_yticks([20, 30, 50, 100, 200, 400, 600]); ax[2].set_ylabel("bp (log)")
ax[2].xaxis.set_major_locator(mdates.MonthLocator()); ax[2].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("slides_fig/fig_fire_before_after.png", dpi=170)
json.dump(summary, open("outputs/nov_summary.json", "w"), indent=1, default=str)
print("\nsaved")
