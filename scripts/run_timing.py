"""Conditional put spreads: trade only when India VIX and/or the 30-day skew is high.

Thresholds are percentiles of each signal's own history up to the entry day
(expanding window, at least 250 earlier trading days), so nothing uses future
data. The primary threshold, the top third (67th percentile), was fixed before
looking at results; 50th and 80th are reported as sensitivity. Same trades,
costs and slippage as scripts/run_spreads.py.

    python scripts/run_timing.py      (after run_spreads.py)
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd

from _common import ROOT, data_dir
from smirkvol.data import load_index
from smirkvol.spreads import perf, simulate
from smirkvol.stats import max_drawdown, nw_tstat
from smirkvol.timing import expanding_rank, signal_mask

warnings.filterwarnings("ignore")
RES = ROOT / "results"
RISK_FRAC = 0.20
PRIMARY_PCT = 2 / 3
CURBS = pd.Timestamp("2024-11-20")


def save(df, name, floatfmt=".2f"):
    df.to_csv(RES / f"{name}.csv", index=False, float_format="%.6g")
    (RES / f"{name}.md").write_text(df.to_markdown(index=False, floatfmt=floatfmt) + "\n")


def main():
    trades = pd.read_csv(RES / "put_spread_trades.csv", parse_dates=["entry", "expiry"])
    daily = pd.read_csv(RES / "daily_surface.csv", parse_dates=["date"]).set_index("date")
    idx = load_index(data_dir())
    ranks = {"India VIX": expanding_rank(idx["india_vix"]), "skew": expanding_rank(daily["skew30_95_105"])}
    start = max(r.first_valid_index() for r in ranks.values())
    t = trades[trades["entry"] >= start].reset_index(drop=True)
    t["vix"] = idx["india_vix"].reindex(t["entry"]).to_numpy()
    t["skew"] = 100 * daily["skew30_95_105"].reindex(t["entry"]).to_numpy()
    for k, r in ranks.items():
        t[f"rank_{k}"] = r.reindex(t["entry"]).to_numpy()
    first, last = t["entry"].min(), t["expiry"].max()
    nifty = idx["nifty"].reindex(pd.DatetimeIndex(np.r_[[first], t["expiry"].to_numpy()])).ffill()
    bh = perf(1_000_000 * nifty.iloc[1:] / nifty.iloc[0], pd.Series(nifty.index), 1_000_000)

    rows, books = [], {}
    variants = [("always on", (), 0.0)]
    for pct in (0.5, PRIMARY_PCT, 0.8):
        for use in (("India VIX",), ("skew",), ("India VIX", "skew")):
            variants.append((" and ".join(use) + f" in top {int(round(100 * (1 - pct)))}%", use, pct))
    base_w = t["ret_margin"].to_numpy() * 100
    for lab, use, pct in variants:
        m = signal_mask(t["entry"], ranks, use, pct) if use else pd.Series(True, index=t.index)
        g = t[m.to_numpy()]
        books[lab] = (g, m)
        weekly = np.where(m, t["ret_margin"] * 100, 0.0)         # zero in weeks sat out
        acct = simulate(g, RISK_FRAC) if len(g) else pd.DataFrame({"equity": [1_000_000.0]})
        # account value marked weekly over the whole window, flat in weeks sat out
        eq = pd.Series(np.nan, index=t["expiry"])
        if len(g):
            eq.loc[g["expiry"].to_numpy()] = acct["equity"].to_numpy()
        eq = eq.ffill().fillna(1_000_000.0)
        p = perf(eq, pd.Series(np.r_[[first], t["expiry"].to_numpy()]), 1_000_000)
        x = g["ret_margin"].to_numpy() * 100
        diff = weekly - base_w
        rows.append({"rule": lab, "pct": pct, "weeks traded": len(g), "% of weeks": 100 * len(g) / len(t),
                     "mean per trade %": x.mean() if len(x) else np.nan, "NW t": nw_tstat(x, 4) if len(x) > 3 else np.nan,
                     "win rate %": 100 * (g["pnl"] > 0).mean() if len(g) else np.nan,
                     "full losses": int((g["ret_margin"] < -0.95).sum()),
                     "CAGR %": p["CAGR %"], "max drawdown %": p["max drawdown %"],
                     "final value (lakh)": eq.iloc[-1] / 1e5,
                     "vs always on, t": nw_tstat(diff, 4) if use else np.nan})
    tab = pd.DataFrame(rows)
    tab["primary"] = np.where(np.isclose(tab["pct"], PRIMARY_PCT), "yes", "")
    tab = tab[["primary", "rule", "weeks traded", "% of weeks", "mean per trade %", "NW t", "win rate %", "full losses",
               "CAGR %", "max drawdown %", "final value (lakh)", "vs always on, t"]]
    save(tab, "put_spread_timing")

    # stress weeks: was each rule in the market, and what happened
    worst = t.sort_values("ret_margin").head(8).sort_values("entry")
    srows = []
    for _, r in worst.iterrows():
        row = {"entry": r["entry"].date(), "result on margin %": 100 * r["ret_margin"], "India VIX": r["vix"],
               "VIX rank": r["rank_India VIX"], "skew (vol pts)": r["skew"], "skew rank": r["rank_skew"]}
        for lab in ("India VIX in top 33%", "skew in top 33%", "India VIX and skew in top 33%"):
            row[lab.replace(" in top 33%", " rule")] = "traded" if r["entry"] in set(books[lab][0]["entry"]) else "sat out"
        srows.append(row)
    save(pd.DataFrame(srows), "put_spread_timing_stress")

    # does the signal sort outcomes at all? returns by signal tercile (ranks at entry)
    terc = []
    for k in ("India VIX", "skew"):
        q = pd.cut(t[f"rank_{k}"], [-0.01, 1 / 3, 2 / 3, 1.0], labels=["low third", "middle third", "top third"])
        for lab, g in t.groupby(q):
            x = g["ret_margin"].to_numpy() * 100
            terc.append({"signal": k, "level vs own history": lab, "weeks": len(g), "mean per trade %": x.mean(),
                         "NW t": nw_tstat(x, 4), "full losses": int((g["ret_margin"] < -0.95).sum()),
                         "mean credit (pts)": g["credit"].mean(), "mean width (pts)": g["width_pts"].mean()})
    save(pd.DataFrame(terc), "put_spread_by_signal")

    tab_i = tab.set_index("rule")
    key = {"start": str(first.date()), "end": str(last.date()), "weeks": len(t), "buy_hold": bh,
           "rows": {r: {c: (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v) for c, v in tab_i.loc[r].items()} for r in tab_i.index},
           "n_variants": len(variants) - 1, "primary_pct": PRIMARY_PCT}
    (RES / "key_numbers_timing.json").write_text(json.dumps(key, indent=2, default=float) + "\n")
    eqs = {}
    for lab in ("always on", "India VIX in top 33%", "skew in top 33%", "India VIX and skew in top 33%"):
        g, m = books[lab]
        acct = simulate(g, RISK_FRAC)
        eq = pd.Series(np.nan, index=t["expiry"])
        eq.loc[g["expiry"].to_numpy()] = acct["equity"].to_numpy()
        eqs[lab] = eq.ffill().fillna(1_000_000.0).to_numpy()
    out = pd.DataFrame(eqs, index=t["expiry"])
    out["buy and hold NIFTY"] = (1_000_000 * nifty.iloc[1:] / nifty.iloc[0]).to_numpy()
    out.rename_axis("date").to_csv(RES / "put_spread_timing_equity.csv", float_format="%.6g")
    for n in ("put_spread_timing", "put_spread_by_signal", "put_spread_timing_stress"):
        print((RES / f"{n}.md").read_text())
    print("buy and hold", bh)


if __name__ == "__main__":
    main()
