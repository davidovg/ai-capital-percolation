"""
make_paper_figs_2x2.py — paper versions of the three-panel figures as 2x2 grids
(wide 1x3 versions stay for the 16:9 slides). Each grid gains a fourth panel
that was previously text only.
  fig_fire_weather_today_2x2.png : 7 Sep snapshot  (ORCL CDS | Merton DD | kappa | LPPLS t_c windows)
  fig_fire_before_after_2x2.png  : the fire        (class indices | kappa | node CDS | Merton DD)
  fig_lenders_wall_2x2.png       : lenders etc.    (loans | 3m IV | 90/110 skew | the wall)
"""
import numpy as np, pandas as pd, json
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import matplotlib.dates as mdates, matplotlib.ticker as mticker
plt.rcParams.update({"font.size": 11, "axes.titlesize": 11.5})
EMBER, STEEL, PURP, GREY, ORANGE, SAGE = "#c0392b", "#2c6fbb", "#7d3c98", "#6b7280", "#e67e22", "#2e8b57"
PRE, PEAK, POST = "2026-09-07", "2026-10-06", "2026-11-13"
U = "/mnt/user-data/uploads/"
def months(ax, fmt="%b"):
    ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter(fmt))
def tidy(axs):
    for a in axs.flat: a.spines[["top", "right"]].set_visible(False)

# ===================== 1. 7 September snapshot =====================
fw = pd.read_csv(U + "1788810020582_fire_weather.csv", index_col=0, parse_dates=True)
H0 = pd.read_csv(U + "1788810020582_fire_weather_hazard.csv", index_col=0, parse_dates=True)
M0 = pd.read_csv(U + "1788810020583_merton_dd.csv", index_col=0, parse_dates=True)
L0 = pd.read_csv(U + "1788810020583_lppls_tc.csv", parse_dates=["window_start", "tc_date"])
fig, ax = plt.subplots(2, 2, figsize=(11, 8))
o = fw["cds5_ORCL"].replace(0, np.nan).dropna()
ax[0, 0].plot(o.index, o, c=EMBER, lw=1.8, label="ORCL 5y CDS (bp, Refinitiv)")
ax[0, 0].annotate(f"{o.iloc[-1]:.0f} bp, 98th pct", (o.index[-1], o.iloc[-1]), xytext=(-95, -35), textcoords="offset points", fontsize=9.5, color=EMBER, fontweight="bold")
ax[0, 0].annotate("2024 average: 3 bp", (pd.Timestamp("2024-06-01"), 3), xytext=(-10, 28), textcoords="offset points", fontsize=9, color=GREY, arrowprops=dict(arrowstyle="-", color=GREY, lw=.7))
ax[0, 0].set_title("(a) The node: Oracle credit, 3 bp → 193 bp in two years"); ax[0, 0].legend(fontsize=8.5, loc="upper left")
for tic, c, lw in [("ORCL", EMBER, 1.9), ("NVDA", STEEL, 1.1), ("MSFT", GREY, 1.1), ("CRWV", PURP, 1.7)]:
    s = M0[tic].dropna(); s = s["2025-04":] if tic == "CRWV" else s
    ax[0, 1].plot(s.index, s.clip(upper=12), c=c, lw=lw, label=tic)
ax[0, 1].axhline(2, c="grey", lw=.6, ls=":"); ax[0, 1].text(pd.Timestamp("2019-01-01"), 2.2, "DD ≈ 2", fontsize=8, color="grey")
ax[0, 1].annotate("ORCL: 2.8 (2024) → 1.0", (pd.Timestamp("2025-06-01"), 1.0), xytext=(-150, 60), textcoords="offset points", fontsize=9.5, color=EMBER, fontweight="bold", arrowprops=dict(arrowstyle="-", color=EMBER, lw=.7))
ax[0, 1].set_ylim(0, 12); ax[0, 1].set_title("(b) The fuel: equity-implied distance to default"); ax[0, 1].legend(fontsize=8.5, ncol=2)
k = fw["kappa"].dropna()
ax[1, 0].plot(k.index, k, c=STEEL, lw=1.2, label="κ, AI-complex correlation network")
for d in H0.index[H0.event == 1][::3]: ax[1, 0].axvspan(d, d + pd.Timedelta(days=3), color=EMBER, alpha=.06)
ax[1, 0].axhline(k.quantile(.95), c=EMBER, lw=.8, ls=":"); ax[1, 0].text(k.index[0], k.quantile(.95) * 1.02, "95th pct", fontsize=8, color=EMBER)
ax[1, 0].annotate(f"7 Sep: {k.iloc[-1]:.0f} (51st pct)", (k.index[-1], k.iloc[-1]), xytext=(-110, 30), textcoords="offset points", fontsize=9.5, color=STEEL, fontweight="bold")
ax[1, 0].set_title("(c) The forest: sparse; dense into 2020, 2022, 2025"); ax[1, 0].legend(fontsize=8.5, loc="upper left")
Lk = L0[(L0.m > 0.1) & (L0.m < 0.9) & (L0.w > 6) & (L0.w < 13)].sort_values("window_start")
ax[1, 1].scatter(Lk.window_start, Lk.tc_date, s=40, c=np.where((Lk.tc_date >= "2026-09-25") & (Lk.tc_date <= "2026-10-15"), EMBER, GREY), zorder=3)
ax[1, 1].axhspan(pd.Timestamp("2026-09-25"), pd.Timestamp("2026-10-15"), color=ORANGE, alpha=.15, label="25 Sep – 15 Oct band (12 of 15 windows)")
ax[1, 1].axhline(pd.Timestamp(PEAK), c=EMBER, ls="--", lw=1, label="realised peak, 6 Oct")
ax[1, 1].axhline(pd.Timestamp(PRE), c="k", ls=":", lw=1, label="estimation date, 7 Sep")
ax[1, 1].set_xlabel("start of estimation window"); ax[1, 1].set_ylabel("fitted critical time $t_c$")
ax[1, 1].yaxis.set_major_locator(mdates.MonthLocator()); ax[1, 1].yaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
ax[1, 1].xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7])); ax[1, 1].xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
ax[1, 1].set_title("(d) LPPLS critical time across windows, as of 7 Sep"); ax[1, 1].legend(fontsize=8, loc="upper left")
tidy(ax); fig.tight_layout(); fig.savefig("slides_fig/fig_fire_weather_today_2x2.png", dpi=170); plt.close(fig)

# ===================== 2. the fire =====================
px = pd.read_csv("rft_fire/prices.csv", index_col=0, parse_dates=True)
cls = pd.read_csv("rft_fire/universe_classes.csv", index_col=0).iloc[:, 0]
C = pd.read_csv("rft_fire/cds_curves.csv", index_col=0, parse_dates=True)
M = pd.read_csv("outputs/merton_dd.csv", index_col=0, parse_dates=True)
fwn = pd.read_csv("outputs/fire_weather.csv", index_col=0, parse_dates=True)
fig, ax = plt.subplots(2, 2, figsize=(11, 8))
for c, col, lab in [("neo", PURP, "neoclouds"), ("semi", EMBER, "semiconductors"), ("hyper", STEEL, "hyperscalers"), ("ctl", GREY, "controls")]:
    names = [n for n in px.columns if cls.get(n) == c]
    s = np.log(px[names].loc["2026-06":]).diff().mean(axis=1).fillna(0).cumsum().apply(np.exp)
    ax[0, 0].plot(s.index, 100 * s, c=col, lw=2 if c != "ctl" else 1.2, label=lab)
ax[0, 0].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1); ax[0, 0].text(pd.Timestamp(PRE), 102, " 7 Sep snapshot", fontsize=8.5)
ax[0, 0].axvspan(pd.Timestamp("2026-09-25"), pd.Timestamp("2026-10-15"), color=ORANGE, alpha=.12); ax[0, 0].text(pd.Timestamp("2026-09-26"), 113, "LPPLS $t_c$ band", fontsize=8, color=ORANGE)
ax[0, 0].set_title("(a) The fire: equal-weight group indices (1 Jun = 100)"); ax[0, 0].legend(fontsize=8.5, loc="lower left"); months(ax[0, 0])
k = fwn["kappa"].dropna(); kk = k.loc["2024":]; q95 = k.quantile(.95)
ax[0, 1].plot(kk.index, kk, c=STEEL, lw=1.3, label="κ, AI-complex correlation network")
ax[0, 1].axhline(q95, ls=":", c=EMBER); ax[0, 1].text(kk.index[0], q95 * 1.02, "95th pct", fontsize=8, color=EMBER)
ax[0, 1].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1); ax[0, 1].axvspan(pd.Timestamp(PEAK), pd.Timestamp("2026-11-05"), color=EMBER, alpha=.08)
ax[0, 1].annotate(f"{k.iloc[-1]:.0f} (80th pct)", (k.index[-1], k.iloc[-1]), xytext=(-80, 25), textcoords="offset points", fontsize=9.5, color=STEEL, fontweight="bold")
ax[0, 1].set_title("(b) The forest never percolated"); ax[0, 1].legend(fontsize=8.5, loc="upper left")
ax[0, 1].xaxis.set_major_locator(mdates.YearLocator()); ax[0, 1].xaxis.set_major_formatter(mdates.DateFormatter("%Y")); ax[0, 1].xaxis.set_minor_locator(mticker.NullLocator())
for tic, col, lab, lw in [("CRWV", PURP, "CoreWeave", 1.8), ("SOFTBANK", GREY, "SoftBank", 1.2), ("AMD", ORANGE, "AMD", 1.2), ("NVDA", EMBER, "Nvidia", 1.8)]:
    s = C[f"{tic}_5Y"].dropna().loc["2026-06":]; ax[1, 0].plot(s.index, s, c=col, lw=lw, label=f"{lab} 5y CDS")
o = C["ORCL_5Y_DRSK"].dropna().loc["2026-06":]; ax[1, 0].plot(o.index, o, c=STEEL, lw=1.8, ls="--", label="Oracle (DRSK model, 5y)")
ax[1, 0].set_yscale("log"); ax[1, 0].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1)
ax[1, 0].yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}")); ax[1, 0].yaxis.set_minor_formatter(mticker.NullFormatter())
ax[1, 0].set_yticks([20, 30, 50, 100, 200, 400, 600]); ax[1, 0].set_ylabel("bp (log)")
ax[1, 0].set_title("(c) Credit repriced at the dry nodes; the hub barely moved"); ax[1, 0].legend(fontsize=8, loc="lower right"); months(ax[1, 0])
for tic, col, lw in [("ORCL", STEEL, 1.8), ("CRWV", PURP, 1.8), ("NBIS", ORANGE, 1.2), ("NVDA", EMBER, 1.4), ("MSFT", GREY, 1.1)]:
    s = M[tic].dropna().loc["2026-06":]; ax[1, 1].plot(s.index, s.clip(lower=-1, upper=9), c=col, lw=lw, label=tic)
ax[1, 1].axhline(0, c="k", lw=.6); ax[1, 1].axhline(2, c="grey", lw=.6, ls=":"); ax[1, 1].text(pd.Timestamp("2026-06-02"), 2.15, "DD ≈ 2", fontsize=8, color="grey")
ax[1, 1].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1); ax[1, 1].set_ylabel("distance to default")
ax[1, 1].set_title("(d) Merton distance to default through the fire"); ax[1, 1].legend(fontsize=8.5, ncol=3, loc="upper right"); months(ax[1, 1])
tidy(ax); fig.tight_layout(); fig.savefig("slides_fig/fig_fire_before_after_2x2.png", dpi=170); plt.close(fig)

# ===================== 3. lenders, options, wall =====================
ci = pd.read_csv("rft_fire/credit_instrument_panel.csv", parse_dates=["date"]); ci = ci[ci.instrument_type == "loan"]
lpx = ci[ci.field == "PX_LAST"].pivot_table(index="date", columns="bond_id", values="value")
meta = ci.groupby("bond_id")[["issuer", "description", "amount_outstanding"]].first(); meta["amt_bn"] = meta.amount_outstanding / 1e9
ot = pd.read_csv("rft_fire/options_term_structure.csv", index_col=0, parse_dates=True)
WL = pd.read_csv("outputs/lenders_wall.csv", index_col=0)
fig, ax = plt.subplots(2, 2, figsize=(11, 8))
cr = meta[meta.issuer == "CRWV"].sort_values("amt_bn", ascending=False)
for i, (b, r) in enumerate(cr.iterrows()):
    s = lpx[b].dropna().loc["2026-06":]
    if len(s) < 30: continue
    ax[0, 0].plot(s.index, s, lw=1.6 if i < 3 else 1.0, c=PURP, alpha=0.95 - 0.1 * i, label=f"CRWV {r.description.split('USD ')[-1]} (${r.amt_bn:.1f}bn)" if i < 4 else None)
ob = meta[meta.issuer == "ORCL"].index[0]; s = lpx[ob].dropna().loc["2026-06":]; ax[0, 0].plot(s.index, s, lw=1.8, c=STEEL, label="ORCL TL A 2027 ($4.9bn)")
ab = meta[meta.issuer == "AMZN"].index[0]; s = lpx[ab].dropna().loc["2026-06":]; ax[0, 0].plot(s.index, s, lw=1.2, c=GREY, label="AMZN capex DDTL 2029 ($17.5bn)")
ax[0, 0].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1); ax[0, 0].axvspan(pd.Timestamp(PEAK), pd.Timestamp("2026-11-05"), color=EMBER, alpha=.08)
ax[0, 0].set_ylim(90, 105); ax[0, 0].set_ylabel("loan price (% of par)"); ax[0, 0].legend(fontsize=7.5, loc="lower left")
ax[0, 0].set_title("(a) The lenders' mark: secured term loans held near par"); months(ax[0, 0])
for t, c in [("ORCL", STEEL), ("CRWV", PURP), ("NVDA", EMBER), ("MSFT", GREY)]:
    s = ot[f"{t}_iv_3m_atm"].dropna().loc["2026-06":]; ax[0, 1].plot(s.index, s, lw=1.8 if t != "MSFT" else 1.1, c=c, label=f"{t}")
ax[0, 1].axvline(pd.Timestamp(PEAK), ls="--", c=EMBER, lw=1); ax[0, 1].text(pd.Timestamp(PEAK), 100, " peak 6 Oct", fontsize=8, color=EMBER)
ax[0, 1].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1); ax[0, 1].set_ylabel("3m ATM implied vol (%)"); ax[0, 1].legend(fontsize=8.5, loc="upper left")
ax[0, 1].set_title("(b) The options surface: calmest on the day of the peak"); months(ax[0, 1])
for t, c in [("ORCL", STEEL), ("CRWV", PURP), ("NVDA", EMBER), ("AMD", ORANGE)]:
    s = (ot[f"{t}_iv_3m_put90"] - ot[f"{t}_iv_3m_call110"]).dropna().rolling(5).mean().loc["2026-06":]; ax[1, 0].plot(s.index, s, lw=1.5, c=c, label=t)
ax[1, 0].axhline(0, c="k", lw=.6); ax[1, 0].axvline(pd.Timestamp(PEAK), ls="--", c=EMBER, lw=1); ax[1, 0].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1)
ax[1, 0].set_ylabel("90% put IV − 110% call IV (vol pts)"); ax[1, 0].legend(fontsize=8.5, loc="upper left")
ax[1, 0].set_title("(c) The price of crash protection: near zero at the peak, 4–6 points after"); months(ax[1, 0])
wl = WL.dropna(subset=["wall_x_ocf"]).sort_values("wall_x_ocf")
ax[1, 1].barh(wl.index, wl.wall_x_ocf, color=[PURP if n in ("CRWV", "NBIS") else (STEEL if n == "ORCL" else (EMBER if n == "NVDA" else GREY)) for n in wl.index], alpha=.9)
for n, v in wl.wall_x_ocf.items(): ax[1, 1].text(v + 0.08, n, f"{v:.1f}×  (${wl.loc[n, 'due_2_5y_bn']:.0f}bn)", va="center", fontsize=9)
ax[1, 1].set_xlabel("borrowings due in years 2–5 as a multiple of trailing operating cash flow"); ax[1, 1].set_xlim(0, wl.wall_x_ocf.max() * 1.4)
ax[1, 1].set_title("(d) The wall, from the filed debt schedules")
tidy(ax); fig.tight_layout(); fig.savefig("slides_fig/fig_lenders_wall_2x2.png", dpi=170); plt.close(fig)
print("2x2 figures written")
