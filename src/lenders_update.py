"""
lenders_update.py — the three layers the second Bloomberg pull adds
  1. the lenders' mark: secondary prices of the CoreWeave / Oracle / Amazon term loans
  2. the options surface: 3m ATM implied vol and 90/110 skew at the peak and after
  3. the wall: debt due in years 2-5 from the filed debt schedule, against operating cash
  (+ CDS 1y-5y slopes where both tenors quote)
Outputs: outputs/lenders_loans.csv, lenders_options.csv, lenders_wall.csv, lenders_summary.json,
         slides_fig/fig_lenders_wall.png
"""
import json, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import matplotlib.dates as mdates, matplotlib.ticker as mticker
PRE, PEAK, POST = "2026-09-07", "2026-10-06", "2026-11-13"
EMBER, STEEL, PURP, GREY, ORANGE, SAGE = "#c0392b", "#2c6fbb", "#7d3c98", "#6b7280", "#e67e22", "#2e8b57"
plt.rcParams.update({"font.size": 12})
S = {}

# ---------------- 1. loans ----------------
ci = pd.read_csv("rft_fire/credit_instrument_panel.csv", parse_dates=["date"])
ci = ci[ci.instrument_type == "loan"]
px = ci[ci.field == "PX_LAST"].pivot_table(index="date", columns="bond_id", values="value")
meta = ci.groupby("bond_id")[["issuer", "description", "maturity", "amount_outstanding"]].first()
meta["amt_bn"] = meta.amount_outstanding / 1e9
rows = []
for b in px.columns:
    s = px[b].dropna()
    if len(s) < 30: continue
    rows.append({"loan": b, "issuer": meta.loc[b, "issuer"], "description": meta.loc[b, "description"], "amt_bn": meta.loc[b, "amt_bn"],
                 "px_pre": s.asof(PRE), "px_peak": s.asof(PEAK), "px_post": s.iloc[-1], "px_min_since_sep": s.loc["2026-09":].min(),
                 "min_date": str(s.loc["2026-09":].idxmin().date()), "n_obs": len(s), "n_changes_since_sep": int((s.loc["2026-09":].diff().abs() > 0).sum())})
L = pd.DataFrame(rows).sort_values(["issuer", "amt_bn"], ascending=[True, False]); L.to_csv("outputs/lenders_loans.csv", index=False)
crwv = L[L.issuer == "CRWV"]
S["crwv_loans_n"] = int(len(crwv)); S["crwv_loans_bn"] = float(crwv.amt_bn.sum())
S["crwv_loans_px_post_range"] = [float(crwv.px_post.min()), float(crwv.px_post.max())]
S["crwv_loans_wavg_change"] = float(((crwv.px_post - crwv.px_pre) * crwv.amt_bn).sum() / crwv.amt_bn.sum())
S["crwv_worst_loan"] = crwv.sort_values("px_post").iloc[0][["description", "amt_bn", "px_pre", "px_post"]].to_dict()
S["orcl_tl"] = L[L.issuer == "ORCL"].iloc[0][["description", "amt_bn", "px_pre", "px_post"]].to_dict()
S["amzn_tl"] = L[L.issuer == "AMZN"].iloc[0][["description", "amt_bn", "px_pre", "px_post"]].to_dict()
print("=== loans ===\n", L[["issuer", "description", "amt_bn", "px_pre", "px_peak", "px_post", "px_min_since_sep", "n_changes_since_sep"]].round(1).to_string(index=False))
print(f"CRWV secured facilities: {S['crwv_loans_n']} loans, ${S['crwv_loans_bn']:.1f}bn, post range {S['crwv_loans_px_post_range']}, $-weighted change {S['crwv_loans_wavg_change']:+.1f} pts")

# ---------------- 2. options surface ----------------
ot = pd.read_csv("rft_fire/options_term_structure.csv", index_col=0, parse_dates=True)
orow = []
for t in ["ORCL", "CRWV", "NBIS", "NVDA", "AMD", "MSFT", "AMZN", "GOOGL", "META"]:
    if f"{t}_iv_3m_atm" not in ot: continue
    iv = ot[f"{t}_iv_3m_atm"].dropna(); sk = (ot[f"{t}_iv_3m_put90"] - ot[f"{t}_iv_3m_call110"]).dropna()
    r = {"name": t}
    for lab, d in [("jun", "2026-06-01"), ("pre", PRE), ("peak", PEAK), ("oct15", "2026-10-15"), ("nov5", "2026-11-05"), ("post", POST)]:
        r[f"iv_{lab}"] = iv.asof(d); r[f"skew_{lab}"] = sk.asof(d)
    r["iv_pct_at_peak"] = float((iv.loc[:PEAK] < iv.asof(PEAK)).mean())        # percentile of the peak-day IV in its own history
    orow.append(r)
O = pd.DataFrame(orow).set_index("name"); O.to_csv("outputs/lenders_options.csv")
print("\n=== options (3m ATM IV, put90-call110 skew) ===\n", O[["iv_jun", "iv_pre", "iv_peak", "iv_nov5", "iv_post", "skew_pre", "skew_peak", "skew_nov5", "iv_pct_at_peak"]].round(1).to_string())
S["options"] = O[["iv_jun", "iv_peak", "iv_nov5", "skew_peak", "skew_nov5", "iv_pct_at_peak"]].round(2).to_dict("index")

# ---------------- 3. CDS slopes ----------------
C = pd.read_csv("rft_fire/cds_curves.csv", index_col=0, parse_dates=True)
sl = {}
for t in ["AMD", "AMZN", "META", "GOOGL", "MSFT", "DELL", "IBM", "CSCO", "INTU"]:
    if f"{t}_1Y" in C and f"{t}_5Y" in C:
        s = (C[f"{t}_5Y"] - C[f"{t}_1Y"]).dropna()
        if len(s): sl[t] = {"pre": float(s.asof(PRE)), "post": float(s.iloc[-1]), "min": float(s.loc["2026-09":].min()), "min_date": str(s.loc["2026-09":].idxmin().date())}
S["cds_slope_5y_minus_1y"] = sl
print("\n=== CDS 5y-1y slope ===", {k: tuple(None if pd.isna(x) else round(x) for x in (v["pre"], v["post"], v["min"])) + (v["min_date"],) for k, v in sl.items()})

# ---------------- 4. the wall ----------------
fo = pd.read_csv("rft_fire/financial_obligations.csv", parse_dates=["date"])
W = fo.pivot_table(index=["issuer", "date"], columns="item", values="value") / 1e3     # $bn
fund = pd.read_csv("rft_fire/fundamentals.csv", parse_dates=["date"]).set_index(["node", "date"])
wrows = []
for t in ["CRWV", "NBIS", "ORCL", "NVDA", "AMD", "MSFT", "AMZN", "GOOGL", "META", "SOFTBANK", "DELL"]:
    if t not in W.index.get_level_values(0): continue
    w = W.loc[t].sort_index(); last = w.iloc[-1]; prev = w.iloc[-2] if len(w) > 1 else last
    ocf = fund.loc[t]["ocf"].dropna() if t in fund.index.get_level_values(0) else pd.Series(dtype=float)
    ocf4 = float(ocf.iloc[-4:].sum()) if len(ocf) >= 4 else np.nan           # trailing four quarters, $bn
    due25 = last.get("debt_schedule_years_2_5", np.nan); due23 = last.get("debt_schedule_years_2_3", np.nan)
    if pd.isna(due25) and "debt_schedule_years_2_5" in w: due25 = w["debt_schedule_years_2_5"].dropna().iloc[-1] if w["debt_schedule_years_2_5"].notna().any() else np.nan
    wrows.append({"node": t, "asof": str(w.index[-1].date()), "total_debt_bn": last.get("total_debt", np.nan), "total_debt_prev_bn": prev.get("total_debt", np.nan),
                  "lt_debt_bn": last.get("long_debt", np.nan), "op_leases_bn": last.get("operating_lease_total", np.nan),
                  "due_2_5y_bn": due25, "due_2_3y_bn": due23, "ocf_ttm_bn": ocf4,
                  "wall_x_ocf": (due25 / ocf4) if (ocf4 and ocf4 > 0 and not pd.isna(due25)) else np.nan,
                  "rpo_bn": last.get("remaining_performance_obligations", np.nan)})
WL = pd.DataFrame(wrows).set_index("node"); WL.to_csv("outputs/lenders_wall.csv")
print("\n=== the wall ($bn) ===\n", WL[["asof", "total_debt_prev_bn", "total_debt_bn", "due_2_3y_bn", "due_2_5y_bn", "ocf_ttm_bn", "wall_x_ocf", "rpo_bn"]].round(1).to_string())
S["wall"] = WL[["asof", "total_debt_prev_bn", "total_debt_bn", "due_2_5y_bn", "ocf_ttm_bn", "wall_x_ocf"]].round(2).to_dict("index")

# ---------------- figure ----------------
fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
cl = crwv.sort_values("amt_bn", ascending=False)
for i, (_, r) in enumerate(cl.iterrows()):
    s = px[r.loan].dropna().loc["2026-06":]
    ax[0].plot(s.index, s, lw=1.6 if i < 3 else 1.0, c=PURP, alpha=0.95 - 0.1 * i, label=f"CRWV {r.description.split('USD ')[-1]} (${r.amt_bn:.1f}bn)" if i < 4 else None)
o = px[L[L.issuer == "ORCL"].iloc[0].loan].dropna().loc["2026-06":]; ax[0].plot(o.index, o, lw=1.8, c=STEEL, label="ORCL TL A 2027 ($4.9bn)")
a = px[L[L.issuer == "AMZN"].iloc[0].loan].dropna().loc["2026-06":]; ax[0].plot(a.index, a, lw=1.2, c=GREY, label="AMZN capex DDTL 2029 ($17.5bn)")
ax[0].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1); ax[0].axvspan(pd.Timestamp(PEAK), pd.Timestamp("2026-11-05"), color=EMBER, alpha=.08)
ax[0].set_ylim(90, 105); ax[0].set_ylabel("loan price (% of par)"); ax[0].legend(fontsize=7.5, loc="lower left")
ax[0].set_title("The lenders' mark: secured term loans held near par", fontsize=11)
ax[0].xaxis.set_major_locator(mdates.MonthLocator()); ax[0].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
for t, c in [("ORCL", STEEL), ("CRWV", PURP), ("NVDA", EMBER), ("MSFT", GREY)]:
    s = ot[f"{t}_iv_3m_atm"].dropna().loc["2026-06":]; ax[1].plot(s.index, s, lw=1.8 if t != "MSFT" else 1.1, c=c, label=f"{t} 3m ATM IV")
ax[1].axvline(pd.Timestamp(PEAK), ls="--", c=EMBER, lw=1); ax[1].text(pd.Timestamp(PEAK), 103, " peak 6 Oct", fontsize=8, color=EMBER)
ax[1].axvline(pd.Timestamp(PRE), ls=":", c="k", lw=1); ax[1].set_ylabel("implied vol (%)"); ax[1].legend(fontsize=8, loc="upper left")
ax[1].set_title("The options surface: calmest on the day of the peak", fontsize=11)
ax[1].xaxis.set_major_locator(mdates.MonthLocator()); ax[1].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
wl = WL.dropna(subset=["wall_x_ocf"]).sort_values("wall_x_ocf")
ax[2].barh(wl.index, wl.wall_x_ocf, color=[PURP if n in ("CRWV", "NBIS") else (STEEL if n == "ORCL" else (EMBER if n == "NVDA" else GREY)) for n in wl.index], alpha=.9)
for n, v in wl.wall_x_ocf.items(): ax[2].text(v + 0.1, n, f"{v:.1f}×  (${wl.loc[n,'due_2_5y_bn']:.0f}bn)", va="center", fontsize=9)
ax[2].set_xlabel("debt due in years 2–5  ÷  trailing operating cash flow"); ax[2].set_xlim(0, wl.wall_x_ocf.max() * 1.35)
ax[2].set_title("The wall, from the filed debt schedules", fontsize=11)
for x in ax: x.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("slides_fig/fig_lenders_wall.png", dpi=170)
json.dump(S, open("outputs/lenders_summary.json", "w"), indent=1, default=str)
print("\nsaved")
