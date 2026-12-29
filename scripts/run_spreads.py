"""Backtest: sell out-of-the-money NIFTY put spreads, with Indian costs, slippage and margin.

Primary strategy (fixed before looking at results): every week, at the close of
the weekly expiry, sell the next weekly's 10-delta put and buy the put 2% of the
forward below it; hold to cash settlement. A grid of other deltas, widths and a
monthly version is reported as a robustness check, not as a search for the best.

    python scripts/run_spreads.py
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd

from _common import ROOT, data_dir
from smirkvol.data import load_fo, load_index
from smirkvol.spreads import Slippage, SpreadSpec, mark_to_market, monthly_cycle, perf, select_spreads, settle, simulate
from smirkvol.stats import max_drawdown, nw_tstat
from smirkvol.strategies import weekly_cycle

warnings.filterwarnings("ignore")
RES = ROOT / "results"
CURBS = pd.Timestamp("2024-11-20")
WEEKLY_START = pd.Timestamp("2019-02-11")
PRIMARY = SpreadSpec(short_delta=-0.10, width=0.02)
RISK_FRAC = 0.20          # 20% of equity blocked as margin (= the most one cycle can lose)
KEY: dict = {}


def save(df, name, floatfmt=".2f", index=False):
    df.to_csv(RES / f"{name}.csv", index=index, float_format="%.6g")
    (RES / f"{name}.md").write_text(df.to_markdown(index=index, floatfmt=floatfmt) + "\n")


def per_trade_stats(t: pd.DataFrame, label: str, lags: int) -> dict:
    r = t["ret_margin"].to_numpy() * 100
    return {"strategy": label, "trades": len(t), "credit (pts)": t["credit"].mean(), "width (pts)": t["width_pts"].mean(),
            "slippage (pts)": t["slippage"].mean(), "mean return on margin %": r.mean(), "NW t": nw_tstat(r, lags),
            "win rate %": 100 * (t["pnl"] > 0).mean(), "full losses %": 100 * (t["ret_margin"] < -0.95).mean(),
            "worst %": r.min()}


def main():
    fo = load_fo(data_dir())
    idx = load_index(data_dir())
    idx = idx[idx.index.isin(fo["date"].unique())]
    spot = idx["nifty"].dropna()
    quotes = pd.read_parquet(data_dir() / "surface_quotes.parquet")
    wc = weekly_cycle(fo, spot.index)
    wc = wc[wc["entry"] >= WEEKLY_START]
    mc = monthly_cycle(fo, spot.index)

    # ---- grid (primary first)
    rows, books = [], {}
    for freq, cyc, lags in (("weekly", wc, 4), ("monthly", mc, 1)):
        for d in (-0.10, -0.20):
            for w in (0.01, 0.02, 0.04):
                spec = SpreadSpec(d, w)
                t = settle(select_spreads(fo, quotes, cyc, spec), spot)
                lab = f"{freq}, {int(-100 * d)}-delta short, {int(100 * w)}% wide"
                books[lab] = t
                rows.append(per_trade_stats(t, lab, lags))
    grid = pd.DataFrame(rows)
    prim_lab = "weekly, 10-delta short, 2% wide"
    grid.insert(0, "primary", np.where(grid["strategy"] == prim_lab, "yes", ""))
    save(grid, "put_spread_grid")
    t = books[prim_lab]
    t.to_csv(RES / "put_spread_trades.csv", index=False, float_format="%.6g")
    skipped = wc[~wc["entry"].isin(t["entry"])]
    # weeks the rule could not trade: no put near 10 delta was listed, or no hedge strike traded
    skipped = skipped.assign(nifty_move_pct=100 * (spot.reindex(skipped["expiry"]).to_numpy() / spot.reindex(skipped["entry"]).to_numpy() - 1))
    skipped.to_csv(RES / "put_spread_skipped_weeks.csv", index=False, float_format="%.4g")

    # ---- where the money goes: short leg vs long leg vs costs (primary, per trade, points)
    sl = Slippage()
    legs = pd.DataFrame([{
        "item": "short put: premium minus payout", "points per trade": (t["short_px"] - np.maximum(t["short_k"] - t["ST"], 0)).mean()},
        {"item": "long put: payout minus premium", "points per trade": (np.maximum(t["long_k"] - t["ST"], 0) - t["long_px"]).mean()},
        {"item": "slippage (both legs)", "points per trade": -t["slippage"].mean()},
        {"item": "STT, exchange, SEBI, GST, stamp duty", "points per trade": -(t["stat_cost"] + t["stt_exercise"]).mean()},
        {"item": "net P&L", "points per trade": t["pnl"].mean()}])
    save(legs, "put_spread_attribution")

    # ---- cost sensitivity and before/after SEBI curbs (primary)
    sens = []
    for lab, s in (("no slippage", Slippage(0.0, 0.0)), ("base: max(0.10 pts, 3% of price) per leg", sl),
                   ("double", Slippage(0.20, 0.06))):
        tt = settle(select_spreads(fo, quotes, wc, PRIMARY), spot, s)
        for per, g in (("all", tt), ("before curbs", tt[tt["entry"] < CURBS]), ("after curbs", tt[tt["entry"] >= CURBS])):
            d = per_trade_stats(g, per, 4)
            d["slippage assumption"] = lab
            sens.append(d)
    sens = pd.DataFrame(sens)[["slippage assumption", "strategy", "trades", "mean return on margin %", "NW t", "win rate %", "worst %"]]
    sens = sens.rename(columns={"strategy": "period"})
    save(sens, "put_spread_costs")

    # ---- account simulation vs buy-and-hold NIFTY over the same dates
    acct = simulate(t, RISK_FRAC)
    acct.to_csv(RES / "put_spread_equity.csv", index=False, float_format="%.6g")
    first, last = t["entry"].min(), t["expiry"].max()
    nifty = spot.loc[first:last]
    wk = nifty.reindex(pd.DatetimeIndex(np.r_[[first], acct["expiry"].to_numpy()])).ffill()
    bh = 1_000_000 * wk / wk.iloc[0]
    p_s = perf(acct["equity"], pd.Series(np.r_[[first], acct["expiry"].to_numpy()]), 1_000_000)
    p_b = perf(bh.iloc[1:], pd.Series(wk.index), 1_000_000)
    fr = []
    for f in (0.10, 0.20, 0.50, 1.00):
        a = simulate(t, f)
        p = perf(a["equity"], pd.Series(np.r_[[first], a["expiry"].to_numpy()]), 1_000_000)
        fr.append({"margin used (% of equity)": 100 * f, **p, "final value (lakh)": a["equity"].iloc[-1] / 1e5})
    port = pd.DataFrame([{"strategy": f"put spreads, {int(100 * RISK_FRAC)}% of equity as margin", **p_s, "final value (lakh)": acct["equity"].iloc[-1] / 1e5},
                         {"strategy": "buy and hold NIFTY 50 (price index)", **p_b, "final value (lakh)": bh.iloc[-1] / 1e5}])
    save(port, "put_spread_vs_nifty")
    save(pd.DataFrame(fr), "put_spread_sizing")
    bh.rename("buy_hold").rename_axis("date").to_csv(RES / "nifty_buy_hold_weekly.csv", float_format="%.6g")

    # ---- stress: worst trades, March 2020, June 2024 election week, with marks along the way
    tw = t.sort_values("ret_margin").head(6)
    stress_dates = list(tw["entry"])
    for a, b in (("2020-02-20", "2020-04-09"), ("2024-05-30", "2024-06-06")):
        stress_dates += list(t[(t["entry"] >= a) & (t["entry"] <= b)]["entry"])
    srows = []
    for d in sorted(set(stress_dates)):
        tr = t[t["entry"] == d].iloc[0]
        m = mark_to_market(fo, tr)
        worst_mark = (m["mtm_pnl"].min() / tr["max_loss"] * 100) if len(m) else np.nan
        srows.append({"entry": d.date(), "expiry": tr["expiry"].date(), "NIFTY move %": 100 * (tr["ST"] / tr["S0"] - 1),
                      "short strike / spot": tr["short_k"] / tr["S0"], "result on margin %": 100 * tr["ret_margin"],
                      "worst daily mark on margin %": worst_mark})
    stress = pd.DataFrame(srows)
    save(stress, "put_spread_stress")
    # largest mark-to-market loss across all trades (pre-expiry closes)
    marks = []
    for _, tr in t.iterrows():
        m = mark_to_market(fo, tr)
        if len(m):
            marks.append(m["mtm_pnl"].min() / tr["max_loss"])
    marks = np.array(marks) * 100

    covid = t[(t["entry"] >= "2020-02-20") & (t["entry"] <= "2020-04-09")]
    june = t[(t["entry"] == pd.Timestamp("2024-05-30"))]
    g = grid.set_index("strategy")
    KEY.update({
        "primary": per_trade_stats(t, prim_lab, 4),
        "primary_pre": per_trade_stats(t[t["entry"] < CURBS], "pre", 4),
        "primary_post": per_trade_stats(t[t["entry"] >= CURBS], "post", 4),
        "attribution": dict(zip(legs["item"], legs["points per trade"])),
        "no_slippage_mean_ret": float(sens[(sens["slippage assumption"] == "no slippage") & (sens["period"] == "all")]["mean return on margin %"].iloc[0]),
        "account": p_s, "buy_hold": p_b, "risk_frac": RISK_FRAC,
        "account_final_lakh": float(acct["equity"].iloc[-1] / 1e5), "buy_hold_final_lakh": float(bh.iloc[-1] / 1e5),
        "covid_trades": len(covid), "covid_sum_ret_margin": float(100 * covid["ret_margin"].sum()),
        "covid_worst": float(100 * covid["ret_margin"].min()) if len(covid) else None,
        "june2024_ret_margin": float(100 * june["ret_margin"].iloc[0]) if len(june) else None,
        "worst_mark_pct_margin": float(np.nanmin(marks)), "pct_trades_marked_below_minus50": float(100 * np.mean(marks < -50)),
        "grid_best": g["mean return on margin %"].idxmax(), "grid_best_ret": float(g["mean return on margin %"].max()),
        "grid_best_t": float(g.loc[g["mean return on margin %"].idxmax(), "NW t"]), "grid_size": len(g),
        "skipped_weeks": [str(d.date()) for d in skipped["entry"]], "cycles": len(wc),
        "skipped": [{"entry": str(r.entry.date()), "nifty_move_pct": float(r.nifty_move_pct)} for r in skipped.itertuples()],
        "first": str(first.date()), "last": str(last.date()),
    })
    (RES / "key_numbers_put_spreads.json").write_text(json.dumps(KEY, indent=2, default=float) + "\n")
    print(json.dumps(KEY, indent=2, default=float))
    for n in ("put_spread_grid", "put_spread_attribution", "put_spread_costs", "put_spread_vs_nifty", "put_spread_sizing", "put_spread_stress"):
        print((RES / f"{n}.md").read_text())


if __name__ == "__main__":
    main()
