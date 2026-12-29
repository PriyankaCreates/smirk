"""All studies on the fitted surfaces: fit quality, India VIX rebuild, weekly straddle
before and after SEBI's November 2024 rules, the 30-day variance risk premium and
smile dynamics. Needs scripts/build_surfaces.py to have run.

    python scripts/run_studies.py
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd

from _common import ROOT, data_dir
from smirkvol.data import load_fo, load_index
from smirkvol.stats import block_bootstrap_ratio, max_drawdown, newey_west_se, nw_tstat, ols_nw
from smirkvol.strategies import forward_realized_variance, straddle_pnl, straddle_trades, weekly_cycle, weekly_wing_trades
from smirkvol.vix import interpolate_30d

warnings.filterwarnings("ignore")
RES = ROOT / "results"
CURBS = pd.Timestamp("2024-11-20")      # SEBI: one weekly expiry per exchange, larger contracts, extra expiry-day margin
WEEKLY_START = pd.Timestamp("2019-02-11")
KEY: dict = {}


def save(df: pd.DataFrame, name: str, floatfmt=".2f", index=False) -> None:
    df.to_csv(RES / f"{name}.csv", index=index, float_format="%.6g")
    (RES / f"{name}.md").write_text(df.to_markdown(index=index, floatfmt=floatfmt) + "\n")


def regime(d: pd.Series) -> pd.Series:
    return np.where(d >= CURBS, "after curbs", "before curbs")


# ---------------------------------------------------------------- surface quality
def surface_quality(daily: pd.DataFrame, slices: pd.DataFrame) -> None:
    fitted = slices.dropna(subset=["svi_a"])
    d = daily.assign(year=daily["date"].dt.year)
    f = fitted.assign(year=fitted["date"].dt.year)
    m = slices[slices["monthly"] & (slices["fwd_source"] == "parity")].dropna(subset=["fut_close"])
    m = m.assign(year=m["date"].dt.year, fwd_gap_bp=(m["F"] / m["fut_close"] - 1) * 1e4)
    g = pd.DataFrame({
        "days": d.groupby("year").size(),
        "quotes per day": d.groupby("year")["n_quotes"].mean(),
        "expiries fitted per day": d.groupby("year")["n_fitted"].mean(),
        "% quotes removed (static arbitrage)": d.groupby("year").apply(lambda x: 100 * x["n_arb_removed"].sum() / x["n_raw"].sum()),
        "SVI RMSE (vol pts)": d.groupby("year")["svi_rmse_pooled"].median() * 100,
        "SSVI RMSE (vol pts)": d.groupby("year")["ssvi_rmse"].median() * 100,
        "% SVI slices with butterfly arbitrage": f.groupby("year").apply(lambda x: 100 * (x["svi_butterfly"] < -1e-6).mean()),
        "% adjacent SVI pairs with calendar arbitrage": f.groupby("year").apply(lambda x: 100 * (x["cal_violation_next"] > 1e-6).sum() / x["cal_violation_next"].notna().sum()),
        "parity forward minus futures (bp, median abs)": m.groupby("year")["fwd_gap_bp"].apply(lambda x: x.abs().median()),
    })
    g.index.name = "year"
    save(g.reset_index(), "surface_quality")
    KEY["surface"] = {
        "days": int(len(daily)), "slices_fitted": int(len(fitted)),
        "quotes_used": int(daily["n_quotes"].sum()),
        "pct_quotes_removed_arbitrage": float(100 * daily["n_arb_removed"].sum() / daily["n_raw"].sum()),
        "svi_rmse_volpts_median": float(daily["svi_rmse_pooled"].median() * 100),
        "ssvi_rmse_volpts_median": float(daily["ssvi_rmse"].median() * 100),
        "pct_svi_slices_butterfly": float(100 * (fitted["svi_butterfly"] < -1e-6).mean()),
        "pct_pairs_calendar": float(100 * (fitted["cal_violation_next"] > 1e-6).sum() / fitted["cal_violation_next"].notna().sum()),
        "parity_vs_futures_bp_median_abs": float(m["fwd_gap_bp"].abs().median()),
        "ssvi_rho_median": float(daily["ssvi_rho"].median()),
    }


# ---------------------------------------------------------------- India VIX rebuild
def vix_rebuild(slices: pd.DataFrame, idx: pd.DataFrame) -> pd.DataFrame:
    out = {}
    for roll in (0, 3, 7):
        vals = {}
        for date, g in slices[slices["monthly"]].groupby("date"):
            g = g[(g["dte"] > roll) & (g["mfiv_var"] > 0)].sort_values("dte")
            if len(g) >= 2:
                v = interpolate_30d(g.iloc[0]["dte"], g.iloc[0]["mfiv_var"], g.iloc[1]["dte"], g.iloc[1]["mfiv_var"])
                vals[date] = 100 * np.sqrt(v) if v > 0 else np.nan
        out[roll] = pd.Series(vals)
    rows = []
    for roll, s in out.items():
        j = pd.concat([s.rename("replica"), idx["india_vix"]], axis=1, join="inner").dropna()
        e = j["replica"] - j["india_vix"]
        rows.append({"roll rule": f"skip monthly expiries with {roll} days or fewer left", "days": len(j),
                     "correlation": j.corr().iloc[0, 1], "mean error (pts)": e.mean(),
                     "mean abs error (pts)": e.abs().mean(), "RMSE (pts)": np.sqrt((e**2).mean()),
                     "corr of daily changes": j.diff().corr().iloc[0, 1]})
    tab = pd.DataFrame(rows)
    save(tab, "vix_rebuild", floatfmt=".3f")
    best = min(out, key=lambda r: tab.loc[list(out).index(r), "mean abs error (pts)"])
    j = pd.concat([out[best].rename("replica"), idx["india_vix"]], axis=1, join="inner").dropna()
    j.rename_axis("date").to_csv(RES / "vix_rebuild_daily.csv", float_format="%.4f")
    r = tab.iloc[list(out).index(best)]
    KEY["vix"] = {"roll_days": int(best), "days": int(r["days"]), "corr": float(r["correlation"]),
                  "mean_error": float(r["mean error (pts)"]), "mae": float(r["mean abs error (pts)"]),
                  "rmse": float(r["RMSE (pts)"]), "corr_changes": float(r["corr of daily changes"])}
    return j


# ---------------------------------------------------------------- weekly straddle
def summarize(t: pd.DataFrame, label: str) -> dict:
    x = t["ret_notional"].to_numpy() * 100
    return {"period": label, "weeks": len(t), "first": t["entry"].min().date(), "last": t["expiry"].max().date(),
            "premium (% of index)": 100 * (t["premium"] / t["S0"]).mean(),
            "payoff (% of index)": 100 * (t["payoff"] / t["S0"]).mean(),
            "premium / payoff": t["premium"].sum() / t["payoff"].sum(),
            "mean P&L (% of premium)": 100 * t["pnl_pts"].sum() / t["premium"].sum(),
            "mean P&L (% of index)": x.mean(), "NW t": nw_tstat(x, 4),
            "win rate %": 100 * (t["pnl_pts"] > 0).mean(),
            "Sharpe (ann.)": x.mean() / x.std(ddof=1) * np.sqrt(365 / t["dte"].mean()),
            "worst week (% of index)": x.min(),
            "max drawdown (% of index)": max_drawdown(pd.Series(x).cumsum()),
            "ATM IV %": 100 * t["atm_iv"].mean(), "realized vol %": 100 * np.sqrt((t["realized_vol"] ** 2).mean())}


def straddle_study(fo: pd.DataFrame, slices: pd.DataFrame, spot: pd.Series) -> pd.DataFrame:
    trades = straddle_trades(fo, slices, spot)
    trades = trades[trades["entry"] >= WEEKLY_START].reset_index(drop=True)
    t = straddle_pnl(trades, slippage=0.01)
    t.to_csv(RES / "straddle_trades.csv", index=False, float_format="%.6g")
    pre, post = t[t["entry"] < CURBS], t[t["entry"] >= CURBS]
    covid = (t["entry"] >= "2020-02-15") & (t["entry"] <= "2020-05-31")
    rows = [summarize(t, "all weeks"), summarize(pre, "before curbs (to 19 Nov 2024)"),
            summarize(post, "after curbs (from 20 Nov 2024)"), summarize(pre[~covid[pre.index]], "before curbs, excluding Feb-May 2020")]
    tab = pd.DataFrame(rows)
    save(tab, "straddle_summary")
    by_year = pd.DataFrame([summarize(g, str(y)) for y, g in t.groupby(t["entry"].dt.year)])
    save(by_year.drop(columns=["first", "last"]), "straddle_by_year")
    # difference after minus before, with Newey-West standard errors
    a, b = post["ret_notional"].to_numpy() * 100, pre["ret_notional"].to_numpy() * 100
    diff = a.mean() - b.mean()
    se = np.sqrt(newey_west_se(a, 4) ** 2 + newey_west_se(b, 4) ** 2)
    ra, rb = post["premium"].sum() / post["payoff"].sum(), pre["premium"].sum() / pre["payoff"].sum()
    # same comparison on premium per unit of realized move, to separate pricing from the vol regime
    va = (post["atm_iv"] / post["realized_vol"]).median()
    vb = (pre["atm_iv"] / pre["realized_vol"]).median()
    # cost sensitivity
    cs = []
    for slip in (0.0, 0.005, 0.01, 0.02, 0.05):
        tt = straddle_pnl(trades, slippage=slip)
        for lab, g in (("before curbs", tt[tt["entry"] < CURBS]), ("after curbs", tt[tt["entry"] >= CURBS])):
            x = g["ret_notional"].to_numpy() * 100
            cs.append({"slippage (% of premium)": 100 * slip, "period": lab,
                       "mean P&L (% of premium)": 100 * g["pnl_pts"].sum() / g["premium"].sum(),
                       "mean P&L (% of index)": x.mean(), "NW t": nw_tstat(x, 4)})
    save(pd.DataFrame(cs), "straddle_cost_sensitivity")
    gross = (t["premium"] - t["payoff"]).sum() / t["premium"].sum()
    KEY["straddle"] = {"weeks": len(t), "weeks_pre": len(pre), "weeks_post": len(post),
                       "pre": {k: (str(v) if not isinstance(v, (int, float, np.floating, np.integer)) else float(v)) for k, v in rows[1].items()},
                       "post": {k: (str(v) if not isinstance(v, (int, float, np.floating, np.integer)) else float(v)) for k, v in rows[2].items()},
                       "all": {k: (str(v) if not isinstance(v, (int, float, np.floating, np.integer)) else float(v)) for k, v in rows[0].items()},
                       "diff_post_minus_pre_pct_index": float(diff), "diff_t": float(diff / se),
                       "premium_payoff_pre": float(rb), "premium_payoff_post": float(ra),
                       "median_iv_over_rv_pre": float(vb), "median_iv_over_rv_post": float(va),
                       "gross_edge_pct_premium_all": float(100 * gross),
                       "breakeven_slippage_pct_premium_pre": float(100 * (pre["pnl_gross_pts"].sum() / pre["premium"].sum() - (pre["stat_cost"] * pre["premium"]).sum() / pre["premium"].sum())),
                       "breakeven_slippage_pct_premium_post": float(100 * (post["pnl_gross_pts"].sum() / post["premium"].sum() - (post["stat_cost"] * post["premium"]).sum() / post["premium"].sum()))}
    return t


# ---------------------------------------------------------------- where the premium sits across strikes
def wings_study(fo, quotes, straddles: pd.DataFrame, spot: pd.Series, slippage: float = 0.01) -> pd.DataFrame:
    cyc = weekly_cycle(fo, spot.index)
    cyc = cyc[cyc["entry"] >= WEEKLY_START]
    w = weekly_wing_trades(quotes, cyc, spot)
    st = straddles.assign(leg="ATM straddle", moneyness=straddles["K"] / straddles["F"])
    allt = pd.concat([w, st[["entry", "expiry", "leg", "moneyness", "premium", "payoff", "S0", "dte", "stat_cost"]]], ignore_index=True)
    allt["pnl"] = allt["premium"] - allt["payoff"] - allt["premium"] * (allt["stat_cost"] + slippage)
    allt.to_csv(RES / "weekly_legs_trades.csv", index=False, float_format="%.6g")
    order = ["10-delta put", "25-delta put", "ATM straddle", "25-delta call", "10-delta call"]
    rows = []
    for leg in order:
        for lab, g in (("all weeks", allt), ("before curbs", allt[allt["entry"] < CURBS]), ("after curbs", allt[allt["entry"] >= CURBS])):
            g = g[g["leg"] == leg].sort_values("entry")
            lo, hi = block_bootstrap_ratio(g["premium"].to_numpy(), g["payoff"].to_numpy())
            x = (g["pnl"] / g["S0"]).to_numpy() * 100
            rows.append({"leg": leg, "period": lab, "weeks": len(g), "strike / forward": g["moneyness"].mean(),
                         "premium / payoff": g["premium"].sum() / g["payoff"].sum(), "95% CI low": lo, "95% CI high": hi,
                         "P&L after costs (% of premium)": 100 * g["pnl"].sum() / g["premium"].sum(),
                         "NW t": nw_tstat(x, 4), "win rate %": 100 * (g["pnl"] > 0).mean(),
                         "worst week (% of index)": x.min()})
    tab = pd.DataFrame(rows)
    save(tab, "weekly_legs")
    KEY["weekly_legs"] = {f"{r['leg']} | {r['period']}": {k: float(r[k]) for k in ("weeks", "strike / forward", "premium / payoff", "95% CI low", "95% CI high", "P&L after costs (% of premium)", "NW t", "win rate %", "worst week (% of index)")} for _, r in tab.iterrows()}
    return allt


def variance_decomposition(straddles: pd.DataFrame, slices: pd.DataFrame, daily: pd.DataFrame, idx: pd.DataFrame) -> None:
    """Implied over realized variance, at the money versus model-free (all strikes), weekly and 30-day."""
    t = straddles.merge(slices[["date", "expiry", "mfiv_var"]].rename(columns={"date": "entry"}), on=["entry", "expiry"], how="left")
    t["rv2"] = t["realized_vol"] ** 2
    rv = forward_realized_variance(idx["nifty"], 30).rename("rv2")
    d = daily.set_index("date").join(rv, how="inner").join(idx["india_vix"])
    d["atm2"] = d["atm_iv_30d"] ** 2
    d["vix2"] = (d["india_vix"] / 100) ** 2
    rows = []

    def add(horizon, label, imp, real, lags, n_label):
        ok = np.isfinite(imp) & np.isfinite(real)
        imp, real = imp[ok], real[ok]
        diff = (imp - real) * 1e4          # in (vol pts)^2
        rows.append({"horizon": horizon, "implied measure": label, n_label: int(ok.sum()),
                     "implied vol (RMS %)": 100 * np.sqrt(imp.mean()), "realized vol (RMS %)": 100 * np.sqrt(real.mean()),
                     "implied / realized variance": imp.mean() / real.mean(),
                     "NW t (variance gap)": nw_tstat(diff, lags)})
    for lab, mask_t, mask_d in (("all", slice(None), slice(None)),):
        add("1 week (weekly expiry)", "ATM implied vol", t["atm_iv"].to_numpy() ** 2, t["rv2"].to_numpy(), 4, "observations")
        add("1 week (weekly expiry)", "model-free (all strikes)", t["mfiv_var"].to_numpy(), t["rv2"].to_numpy(), 4, "observations")
        add("30 days", "ATM implied vol (surface)", d["atm2"].to_numpy(), d["rv2"].to_numpy(), 21, "observations")
        add("30 days", "India VIX (model-free)", d["vix2"].to_numpy(), d["rv2"].to_numpy(), 21, "observations")
    covid = ~(t["entry"].between("2020-02-15", "2020-05-31"))
    dcov = ~((d.index >= "2020-02-01") & (d.index <= "2020-05-31"))
    for lab, imp, real, lags in (("1 week (weekly expiry), excluding Feb-May 2020", t.loc[covid, "atm_iv"] ** 2, t.loc[covid, "rv2"], 4),):
        add(lab, "ATM implied vol", imp.to_numpy(), real.to_numpy(), lags, "observations")
        add(lab, "model-free (all strikes)", t.loc[covid, "mfiv_var"].to_numpy(), real.to_numpy(), lags, "observations")
    add("30 days, excluding Feb-May 2020", "ATM implied vol (surface)", d.loc[dcov, "atm2"].to_numpy(), d.loc[dcov, "rv2"].to_numpy(), 21, "observations")
    add("30 days, excluding Feb-May 2020", "India VIX (model-free)", d.loc[dcov, "vix2"].to_numpy(), d.loc[dcov, "rv2"].to_numpy(), 21, "observations")
    tab = pd.DataFrame(rows)
    save(tab, "variance_decomposition")
    KEY["variance_decomposition"] = [{k: (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v) for k, v in r.items()} for r in rows]


# ---------------------------------------------------------------- 30-day variance risk premium
def vrp_study(idx: pd.DataFrame) -> pd.DataFrame:
    rv = forward_realized_variance(idx["nifty"], 30)
    j = pd.DataFrame({"vix": idx["india_vix"], "rv": 100 * np.sqrt(rv)}).dropna()
    j["vrp_var"] = (j["vix"] ** 2 - j["rv"] ** 2) / 100      # in (vol pts)^2 / 100, i.e. % variance
    j["vrp_vol"] = j["vix"] - j["rv"]
    j["regime"] = regime(j.index.to_series())
    rows = []
    for lab, g in [("all", j)] + list(j.groupby("regime")):
        rows.append({"period": lab, "days": len(g), "India VIX (mean)": g["vix"].mean(),
                     "next-30-day realized vol (mean)": g["rv"].mean(),
                     "VIX minus realized (vol pts)": g["vrp_vol"].mean(), "NW t (21 lags)": nw_tstat(g["vrp_vol"], 21),
                     "% of days VIX above realized": 100 * (g["vrp_vol"] > 0).mean()})
    save(pd.DataFrame(rows), "vrp_30d")
    j.rename_axis("date").to_csv(RES / "vrp_30d_daily.csv", float_format="%.4f")
    KEY["vrp30"] = {r["period"]: {"vix": float(r["India VIX (mean)"]), "rv": float(r["next-30-day realized vol (mean)"]),
                                  "gap": float(r["VIX minus realized (vol pts)"]), "t": float(r["NW t (21 lags)"]),
                                  "pct_days": float(r["% of days VIX above realized"])} for r in rows}
    return j


# ---------------------------------------------------------------- smile dynamics
def smile_dynamics(daily: pd.DataFrame, spot: pd.Series) -> pd.DataFrame:
    d = daily.set_index("date").sort_index()
    ret = np.log(spot).diff().reindex(d.index)
    dv = d["atm_iv_30d"].diff()
    pred = d["atm_slope30"].shift(1) * ret          # ATM vol change if the smile stayed fixed in strike
    j = pd.DataFrame({"d_atm": dv * 100, "sticky_strike": pred * 100, "ret": ret * 100}).dropna()
    j = j[(j.index.to_series().diff().dt.days <= 5)]
    rows = []
    for lab, g in [("all", j), ("before curbs", j[j.index < CURBS]), ("after curbs", j[j.index >= CURBS])]:
        r = ols_nw(g["d_atm"], np.column_stack([np.ones(len(g)), g["sticky_strike"]]), 5)
        up, dn = g[g["ret"] > 0], g[g["ret"] < 0]
        bu = ols_nw(up["d_atm"], np.column_stack([np.ones(len(up)), up["ret"]]), 5)
        bd = ols_nw(dn["d_atm"], np.column_stack([np.ones(len(dn)), dn["ret"]]), 5)
        rows.append({"period": lab, "days": r["n"], "beta on sticky-strike move": r["beta"][1], "NW t": r["t"][1], "R2": r["r2"],
                     "vol pts per 1% rise": bu["beta"][1], "vol pts per 1% fall": -bd["beta"][1]})
    tab = pd.DataFrame(rows)
    save(tab, "smile_dynamics", floatfmt=".3f")
    a = tab.iloc[0]
    KEY["smile"] = {"beta": float(a["beta on sticky-strike move"]), "t": float(a["NW t"]), "r2": float(a["R2"]),
                    "up": float(a["vol pts per 1% rise"]), "down": float(a["vol pts per 1% fall"]),
                    "beta_pre": float(tab.iloc[1]["beta on sticky-strike move"]), "beta_post": float(tab.iloc[2]["beta on sticky-strike move"])}
    return j


def term_skew(daily: pd.DataFrame) -> None:
    d = daily.assign(regime=regime(daily["date"]))
    cols = {"atm_iv_7d": "ATM IV 7d %", "atm_iv_30d": "ATM IV 30d %", "atm_iv_90d": "ATM IV 90d %",
            "skew30_95_105": "30d skew, 95%-105% (vol pts)"}
    tab = d.groupby("regime")[list(cols)].median().mul(100).rename(columns=cols)
    tab.loc["all"] = d[list(cols)].median().mul(100).rename(cols)
    save(tab.reset_index().rename(columns={"regime": "period"}), "term_and_skew")
    KEY["term_skew"] = {r: {c: float(tab.loc[r, c]) for c in tab.columns} for r in tab.index}


def main() -> None:
    RES.mkdir(exist_ok=True)
    daily = pd.read_csv(RES / "daily_surface.csv", parse_dates=["date"])
    slices = pd.read_parquet(data_dir() / "surface_slices.parquet")
    fo = load_fo(data_dir())
    idx = load_index(data_dir())
    idx = idx[idx.index.isin(fo["date"].unique())]          # only days with an NSE file (drops partial sessions)
    spot = idx["nifty"].dropna()
    KEY["sample"] = {"first": str(fo["date"].min().date()), "last": str(fo["date"].max().date()),
                     "days": int(fo["date"].nunique()), "curbs_date": str(CURBS.date())}
    surface_quality(daily, slices)
    vix_rebuild(slices, idx)
    straddles = straddle_study(fo, slices, spot)
    wings_study(fo, pd.read_parquet(data_dir() / "surface_quotes.parquet"), straddles, spot)
    variance_decomposition(straddles, slices, daily, idx)
    vrp_study(idx)
    smile_dynamics(daily, spot)
    term_skew(daily)
    (RES / "key_numbers.json").write_text(json.dumps(KEY, indent=2, default=float) + "\n")
    print(json.dumps(KEY, indent=2, default=float))


if __name__ == "__main__":
    main()
