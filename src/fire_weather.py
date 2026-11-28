"""
fire_weather.py — VSIM'26 extension: conditional hazard of an AI-complex fire
============================================================================
Consumes rft_fire/ (from download_fireweather_refinitiv.py). Missing inputs
are skipped, not faked: the index is built from whichever layers exist and
the log says which.

Layers (all signed so that higher = more hazard):
  FOREST  rolling correlation network of the AI equity complex:
          density, Molloy-Reed kappa, giant-component share S
  WIND    CDS level & term-slope inversion (ORCL, CRWV); BDC discount to
          NAV (private-credit stress); d(2y yield); MOVE; VIX
  FUEL    quarterly dryness per node from fundamentals; refinancing wall
          (share of bond maturities due within 12 months)
  SPARKS  implied vol, skew, short interest on the thin-equity nodes

FWI     = mean of expanding-window z-scores (no look-ahead, min 252 obs)
HAZARD  = walk-forward logistic model: P(forward 63d drawdown <= -15% | FWI)
LPPLS   = Sornette log-periodic fit on the AI index -> distribution of the
          critical time t_c across estimation windows (a maturity diagnostic,
          not a date; reported with the standard filter conditions)

Outputs -> outputs/fire_weather.csv, fire_weather_hazard.csv, lppls_tc.csv,
           fig_fire_weather.png, and a block appended to RESEARCH_SUMMARY.md
"""

import os
import numpy as np
import pandas as pd
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA, OUTDIR = "rft_fire", "outputs"
os.makedirs(OUTDIR, exist_ok=True)

WIN_CORR   = 63        # forest window (trading days)
RHO_STRONG = 0.5       # display threshold (Feuer-video convention)
RHO_NET    = 0.3       # official kappa network
FWD        = 63        # hazard horizon
DD_EVENT   = -0.15     # event: forward max drawdown at or below this
MIN_TRAIN  = 504       # first walk-forward fit
REFIT      = 63
Z_MIN      = 252       # expanding z-score warm-up
LPPLS_WINDOWS = 24     # estimation windows for t_c distribution


# --------------------------------------------------------------------------- #
def load(name, index_col=0, parse_dates=True):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        print(f"  (missing) {name}")
        return None
    df = pd.read_csv(p, index_col=index_col)
    if parse_dates and index_col == 0:
        df.index = pd.to_datetime(df.index, errors="coerce")
    return df


def zexp(s, minp=Z_MIN):
    """Expanding z-score: uses only information available at each date."""
    mu = s.expanding(minp).mean()
    sd = s.expanding(minp).std()
    return (s - mu) / sd


# --------------------------------------------------------------------------- #
# FOREST
# --------------------------------------------------------------------------- #
def forest(px, classes):
    ai = [c for c in px.columns if classes.get(c, "ctl") != "ctl"]
    r = np.log(px[ai]).diff()
    idx = (r.mean(axis=1)).fillna(0).cumsum().apply(np.exp)     # equal-weight AI index
    rows = {}
    for t in range(WIN_CORR, len(r)):
        win = r.iloc[t - WIN_CORR:t].dropna(axis=1, thresh=int(WIN_CORR * .8))
        if win.shape[1] < 8:
            continue
        C = win.corr().values
        n = C.shape[0]
        A = (np.abs(C) >= RHO_NET).astype(float); np.fill_diagonal(A, 0)
        deg = A.sum(1); k1, k2 = deg.mean(), (deg ** 2).mean()
        G = nx.from_numpy_array(A)
        S = len(max(nx.connected_components(G), key=len)) / n if A.sum() else 1 / n
        Astrong = (np.abs(C) >= RHO_STRONG).astype(float); np.fill_diagonal(Astrong, 0)
        rows[r.index[t]] = {"density": A.sum() / (n * (n - 1)),
                            "kappa": k2 / k1 if k1 else 0.0, "S": S,
                            "density_strong": Astrong.sum() / (n * (n - 1)),
                            "mean_corr": C[np.triu_indices(n, 1)].mean(), "n": n}
    return pd.DataFrame(rows).T, idx


# --------------------------------------------------------------------------- #
# WIND / FUEL / SPARKS
# --------------------------------------------------------------------------- #
def wind(cds, bdc, macro):
    out = {}
    if cds is not None:
        cds = cds.replace(0, np.nan)             # feed returns 0 where it has no quote
        for tic in ["ORCL", "CRWV", "NVDA", "MSFT"]:
            if f"{tic}_5Y" in cds:
                out[f"cds5_{tic}"] = cds[f"{tic}_5Y"]
            if f"{tic}_5Y" in cds and f"{tic}_1Y" in cds:
                out[f"cds_inv_{tic}"] = cds[f"{tic}_1Y"] - cds[f"{tic}_5Y"]   # >0 = inverted
    if bdc is not None:
        disc = {}
        for c in bdc.columns:
            if c.endswith("_px") and c.replace("_px", "_nav") in bdc:
                disc[c] = 1 - bdc[c] / bdc[c.replace("_px", "_nav")]          # discount to NAV
        if disc:
            out["bdc_discount"] = pd.DataFrame(disc).median(axis=1)
    if macro is not None:
        if "US2Y" in macro: out["d2y_63"] = macro["US2Y"].diff(63)
        for k in ["MOVE", "VIX"]:
            if k in macro: out[k] = macro[k]
        if "PJM_WEST_FWD" in macro: out["power_fwd"] = macro["PJM_WEST_FWD"]
        if "DRAM_DDR5_SPOT" in macro: out["dram_spot"] = macro["DRAM_DDR5_SPOT"]
    return pd.DataFrame(out).sort_index()


def fuel(fund, wall, dates):
    out = {}
    if fund is not None:
        f = fund.reset_index()
        need = {"ocf", "capex", "interest"} <= set(f.columns)
        if need:
            f["capinv"] = f["capex"].abs() + f["interest"].abs()
            f["dry"] = ((f["capinv"] - f["ocf"]) / f["capinv"]).clip(0, 1)
            d = f.pivot_table(index="date", columns="node", values="dry")
            out["dryness"] = d.mean(axis=1).reindex(dates, method="ffill")
            for nd in ["ORCL", "CRWV", "NVDA"]:
                if nd in d: out[f"dry_{nd}"] = d[nd].reindex(dates, method="ffill")
    if wall is not None:
        # share of all USD maturities within the next 12 months, as of each date
        W = wall.copy(); W.index = W.index.astype(int)
        tot = W.sum().sum()
        yrs = pd.Series(index=dates, dtype=float)
        for d in dates:
            due = W.loc[[y for y in W.index if d.year <= y <= d.year + 1]].sum().sum()
            yrs[d] = due / tot if tot else np.nan
        out["wall_12m"] = yrs
    return pd.DataFrame(out)


def sparks(sp):
    if sp is None:
        return pd.DataFrame()
    out = {}
    for c in sp.columns:
        if any(c.endswith(x) for x in ["_iv", "_skew", "_si"]):
            out[c] = sp[c]
    return pd.DataFrame(out)


# --------------------------------------------------------------------------- #
# FWI + hazard
# --------------------------------------------------------------------------- #
def build_fwi(parts):
    X = pd.concat(parts, axis=1).sort_index().ffill(limit=5)
    signs = {c: 1.0 for c in X.columns}
    # components where LOWER = more hazard
    for c in X.columns:
        if c.startswith("bdc_discount"):
            signs[c] = 1.0          # discount already signed (1 - px/nav)
    X = X.loc[:, X.std() > 0]                      # drop constant components (z undefined)
    Z = pd.DataFrame({c: zexp(X[c]) * signs[c] for c in X.columns})
    fwi = Z.mean(axis=1)
    fwi[Z.notna().sum(axis=1) < max(2, Z.shape[1] // 3)] = np.nan
    return X, Z, fwi


def forward_drawdown(idx, h=FWD):
    fut_min = idx[::-1].rolling(h, min_periods=1).min()[::-1].shift(-1)
    return fut_min / idx - 1


def logit_fit(X, y, iters=50):
    """Tiny IRLS logistic regression (no sklearn dependency)."""
    Xb = np.column_stack([np.ones(len(X)), X])
    b = np.zeros(Xb.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-Xb @ b))
        Wd = p * (1 - p) + 1e-9
        H = Xb.T @ (Xb * Wd[:, None]) + 1e-6 * np.eye(Xb.shape[1])
        g = Xb.T @ (y - p)
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-8:
            break
    return b


def auc(y, s):
    y, s = np.asarray(y), np.asarray(s)
    pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return np.nan
    return (pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean()


def hazard(fwi, idx):
    dd = forward_drawdown(idx).reindex(fwi.index)
    df = pd.DataFrame({"fwi": fwi, "dfwi": fwi.diff(21), "event": (dd <= DD_EVENT).astype(float),
                       "dd": dd}).dropna()
    df["p_hat"] = np.nan
    for t in range(MIN_TRAIN, len(df), REFIT):
        tr = df.iloc[:t - FWD]                        # labels known only after FWD days
        if tr["event"].sum() < 3:
            continue
        b = logit_fit(tr[["fwi", "dfwi"]].values, tr["event"].values)
        te = df.iloc[t:t + REFIT]
        df.loc[te.index, "p_hat"] = 1 / (1 + np.exp(-(b[0] + te[["fwi", "dfwi"]].values @ b[1:])))
    oos = df.dropna(subset=["p_hat"])
    res = {"n_obs": len(df), "n_events": int(df["event"].sum()),
           "event_rate": df["event"].mean(),
           "auc_oos": auc(oos["event"], oos["p_hat"]) if len(oos) else np.nan,
           "n_oos": len(oos)}
    ter = pd.qcut(df["fwi"], 3, labels=["low", "mid", "high"])
    res["event_rate_by_tercile"] = df.groupby(ter, observed=True)["event"].mean().round(3).to_dict()
    res["current_fwi"] = float(fwi.dropna().iloc[-1])
    res["current_p_hat"] = float(oos["p_hat"].iloc[-1]) if len(oos) else np.nan
    return df, res


# --------------------------------------------------------------------------- #
# LPPLS (Sornette) — critical-time distribution across windows
# --------------------------------------------------------------------------- #
def lppls_fit(logp, t):
    """Grid over (tc, m, w); linear params by OLS. Returns best (sse, tc, m, w, B)."""
    best = (np.inf, None, None, None, None)
    T = t[-1]
    for tc in np.linspace(T + 5, T + 0.6 * (T - t[0]), 60):
        dt_ = tc - t
        for m_ in np.linspace(0.05, 0.95, 19):
            f = dt_ ** m_
            for w in np.linspace(5, 14, 19):
                g = f * np.cos(w * np.log(dt_)); h = f * np.sin(w * np.log(dt_))
                Xd = np.column_stack([np.ones_like(t), f, g, h])
                beta, *_ = np.linalg.lstsq(Xd, logp, rcond=None)
                sse = ((logp - Xd @ beta) ** 2).sum()
                if sse < best[0] and beta[1] < 0:            # B < 0: super-exponential
                    best = (sse, tc, m_, w, beta[1])
    return best


def lppls_t2_robustness(idx, shifts=(0, 5, 10, 20, 40), start_frac=0.4):
    """Sornette's stability test: refit with the window END moved back by
    `shifts` days; a real critical time should not walk with t2."""
    y = np.log(idx.dropna()); n = len(y); rows = []
    for sh in shifts:
        seg = y.iloc[int(n * start_frac): n - sh]
        t = np.arange(len(seg), dtype=float)
        sse, tc, m_, w, B = lppls_fit(seg.values, t)
        if tc is None or m_ <= 0.1 or m_ >= 0.9 or w <= 6 or w >= 13:
            rows.append({"t2_shift_days": sh, "tc_date": pd.NaT, "m": m_, "w": w}); continue
        tc_date = seg.index[-1] + pd.tseries.offsets.BDay(int(tc - t[-1]))
        rows.append({"t2_shift_days": sh, "tc_date": tc_date, "m": m_, "w": w})
    return pd.DataFrame(rows)


def lppls(idx, windows=LPPLS_WINDOWS):
    y = np.log(idx.dropna())
    n = len(y)
    tcs = []
    for k in range(windows):
        start = int(n * (0.35 + 0.45 * k / windows))   # windows from 65% to 20% of history
        seg = y.iloc[start:]
        t = np.arange(len(seg), dtype=float)
        sse, tc, m_, w, B = lppls_fit(seg.values, t)
        if tc is None:
            continue
        days_ahead = tc - t[-1]
        if m_ <= 0.1 or m_ >= 0.9 or w <= 6 or w >= 13:      # grid-edge = unreliable fit
            continue
        tcs.append({"window_start": seg.index[0], "n": len(seg), "m": m_, "w": w, "B": B,
                    "tc_days_ahead": days_ahead,
                    "tc_date": idx.index[-1] + pd.tseries.offsets.BDay(int(days_ahead))})
    return pd.DataFrame(tcs)


# --------------------------------------------------------------------------- #
def main():
    print("Loading rft_fire/ ...")
    px = load("prices.csv")
    classes = load("universe_classes.csv", parse_dates=False)
    classes = classes.iloc[:, 0].to_dict() if classes is not None else {}
    cds = load("cds_curves.csv"); bdc = load("bdc.csv"); macro = load("macro.csv")
    fund = load("fundamentals.csv", index_col=[0, 1], parse_dates=False)
    if fund is not None:
        fund.index = fund.index.set_levels(pd.to_datetime(fund.index.levels[1]), level=1)
    wall = load("maturity_wall_by_year_bn.csv", parse_dates=False); sp = load("sparks.csv")
    if px is None:
        raise SystemExit("prices.csv is required (the forest).")

    FO, idx = forest(px, classes)
    WI = wind(cds, bdc, macro)
    FU = fuel(fund, wall, FO.index)
    SP = sparks(sp)
    parts = [FO[["kappa", "S", "density_strong"]], WI, FU, SP]
    X, Z, fwi = build_fwi([p for p in parts if p is not None and not p.empty])
    print(f"FWI components ({Z.shape[1]}): {list(Z.columns)}")

    H, res = hazard(fwi, idx)
    print("\n=== Hazard model (forward 63d drawdown <= -15%) ===")
    for k, v in res.items():
        print(f"  {k}: {v}")

    L = lppls(idx)
    R2 = lppls_t2_robustness(idx)
    print("\n=== LPPLS t2-robustness (does t_c walk with the window end?) ===")
    print(R2.to_string(index=False))
    R2.to_csv(os.path.join(OUTDIR, "lppls_t2_robustness.csv"), index=False)
    if len(L):
        print("\n=== LPPLS critical time across windows ===")
        print(f"  median t_c: {L['tc_date'].median().date()}  "
              f"IQR days ahead: {L['tc_days_ahead'].quantile(.25):.0f}-{L['tc_days_ahead'].quantile(.75):.0f}  "
              f"(filter: 0.1<m<0.9, 6<w<13, B<0)  windows kept {len(L)}/{LPPLS_WINDOWS}")

    # ---- figure ----
    fig, ax = plt.subplots(3, 1, figsize=(11, 10), sharex=False)
    ax[0].plot(idx.index, idx / idx.iloc[0], c="#2c6fbb", lw=1.4, label="AI complex index (eq-wt)")
    ev = H.index[H["event"] == 1]
    for d in ev[::5]:
        ax[0].axvspan(d, d + pd.Timedelta(days=1), color="#c0392b", alpha=.08)
    ax[0].set_title("AI complex and forward-drawdown events (shaded)", fontsize=10); ax[0].legend(fontsize=8)
    ax[1].plot(fwi.index, fwi, c="#c0392b", lw=1.4, label="Fire-Weather Index (mean z)")
    if H["p_hat"].notna().any():
        a2 = ax[1].twinx(); a2.plot(H.index, H["p_hat"], c="#5d6d7e", lw=1, ls="--", label="P(event) walk-forward")
        a2.set_ylim(0, 1); a2.legend(fontsize=8, loc="upper left")
    ax[1].axhline(0, c="grey", lw=.6); ax[1].legend(fontsize=8); ax[1].set_title("Fire-weather index and out-of-sample hazard", fontsize=10)
    Zs = Z.dropna(how="all").resample("W").last().T
    im = ax[2].imshow(Zs.values, aspect="auto", cmap="RdBu_r", vmin=-2.5, vmax=2.5)
    ax[2].set_yticks(range(len(Zs.index))); ax[2].set_yticklabels(Zs.index, fontsize=7)
    ax[2].set_xticks(np.linspace(0, Zs.shape[1] - 1, 6).astype(int))
    ax[2].set_xticklabels([str(d.date()) for d in Zs.columns[np.linspace(0, Zs.shape[1] - 1, 6).astype(int)]], fontsize=7)
    ax[2].set_title("Components (expanding z-scores; red = more hazard)", fontsize=10)
    fig.colorbar(im, ax=ax[2], fraction=.02)
    fig.tight_layout(); fig.savefig(os.path.join(OUTDIR, "fig_fire_weather.png"), dpi=150)

    pd.concat([X, fwi.rename("FWI")], axis=1).to_csv(os.path.join(OUTDIR, "fire_weather.csv"))
    H.to_csv(os.path.join(OUTDIR, "fire_weather_hazard.csv"))
    if len(L): L.to_csv(os.path.join(OUTDIR, "lppls_tc.csv"), index=False)

    with open("RESEARCH_SUMMARY.md", "a") as f:
        f.write(f"\n## Fire-weather index — {pd.Timestamp.today().date()}\n")
        f.write(f"- components: {list(Z.columns)}\n- hazard: {res}\n")
        if len(L):
            f.write(f"- LPPLS median t_c {L['tc_date'].median().date()}, {len(L)}/{LPPLS_WINDOWS} windows pass filters\n")
    print(f"\nSaved -> {OUTDIR}/")


if __name__ == "__main__":
    main()
