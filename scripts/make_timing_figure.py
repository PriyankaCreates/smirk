"""Chart for the timed put spreads: account paths and results by India VIX level."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from _common import ROOT
from smirkvol.plots import SERIES, TEXT, TEXT2, save, signed

RES = ROOT / "results"


def main():
    eq = pd.read_csv(RES / "put_spread_timing_equity.csv", parse_dates=["date"], index_col="date")
    by = pd.read_csv(RES / "put_spread_by_signal.csv")
    k = json.loads((RES / "key_numbers_timing.json").read_text())
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.9), gridspec_kw={"width_ratios": [1.5, 1]})
    ax = axes[0]
    style = {"buy and hold NIFTY": (SERIES[0], 1.8), "always on": (SERIES[7], 1.4),
             "India VIX in top 33%": (SERIES[1], 1.8), "skew in top 33%": (SERIES[2], 1.4),
             "India VIX and skew in top 33%": (SERIES[6], 1.4)}
    for col, (c, lw) in style.items():
        cagr = k["buy_hold"]["CAGR %"] if col == "buy and hold NIFTY" else k["rows"][col]["CAGR %"]
        ax.plot(eq.index, eq[col] / 1e5, color=c, lw=lw, label=f"{col}: {signed(cagr, '+.1f')}% a year")
    ax.set_ylabel("Account value, rupees lakh (starts at 10)")
    ax.legend(fontsize=8, loc="upper left")
    ax.set_title("Timed and always-on put spreads", loc="left", color=TEXT)
    ax = axes[1]
    v = by[by["signal"] == "India VIX"]
    x = np.arange(len(v))
    bars = ax.bar(x, v["mean per trade %"], color=[SERIES[7], SERIES[3], SERIES[1]], width=0.6)
    ax.bar_label(bars, labels=[f"{signed(m)}%\nt = {signed(t, '.1f')}" for m, t in zip(v["mean per trade %"], v["NW t"])], fontsize=8, color=TEXT2, padding=2)
    ax.axhline(0, color=TEXT, lw=0.9)
    ax.set_xticks(x, [f"{l}\n({n} weeks)" for l, n in zip(v["level vs own history"], v["weeks"])], fontsize=8.5)
    ax.set_ylabel("Mean return on margin per trade, %")
    ax.set_ylim(min(-2.5, v["mean per trade %"].min() - 1), max(2.5, v["mean per trade %"].max() + 1))
    ax.set_title("Return per trade by India VIX percentile", loc="left", color=TEXT)
    fig.subplots_adjust(top=0.92, wspace=0.25)
    save(fig, ROOT / "figures" / "put_spread_timing.png")
    print("saved figures/put_spread_timing.png")


if __name__ == "__main__":
    main()
