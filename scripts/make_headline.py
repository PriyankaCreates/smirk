"""The one chart: what each weekly option leg collected versus what it paid out."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from _common import ROOT
from smirkvol.plots import SERIES, TEXT, TEXT2, mark_events, save

RES = ROOT / "results"
ORDER = ["10-delta put", "25-delta put", "ATM straddle", "25-delta call", "10-delta call"]
CURBS = pd.Timestamp("2024-11-20")


def main():
    legs = pd.read_csv(RES / "weekly_legs.csv")
    trades = pd.read_csv(RES / "weekly_legs_trades.csv", parse_dates=["entry", "expiry"])
    a = legs[legs["period"] == "all weeks"].set_index("leg").loc[ORDER]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.0), gridspec_kw={"width_ratios": [1, 1.35]})
    ax = axes[0]
    colors = [SERIES[1], SERIES[1], SERIES[0], SERIES[2], SERIES[2]]
    x = np.arange(len(ORDER))
    r = a["premium / payoff"].to_numpy()
    err = np.vstack([r - a["95% CI low"], a["95% CI high"] - r])
    ax.bar(x, r, color=colors, width=0.62)
    ax.errorbar(x, r, yerr=err, fmt="none", ecolor=TEXT2, capsize=3, lw=1)
    for xi, ri in zip(x, r):
        ax.text(xi, 0.06, f"{ri:.2f}", ha="center", fontsize=9, color="white", fontweight="bold")
    ax.axhline(1, color=TEXT, lw=1)
    ax.set_xticks(x, [o.replace(" ", "\n", 1) for o in ORDER], fontsize=8.5)
    ax.set_ylabel("Premium collected / payoff at expiry")
    ax.set_ylim(0, max(2.4, ax.get_ylim()[1]))
    ax.set_title("Premium over payoff, by strike", loc="left", color=TEXT)
    ax = axes[1]
    for leg, c in (("ATM straddle", SERIES[0]), ("10-delta put", SERIES[1]), ("10-delta call", SERIES[2])):
        g = trades[trades["leg"] == leg].sort_values("expiry")
        cum = (g["pnl"] / g["S0"] * 100).cumsum()
        ax.plot(g["expiry"], cum, color=c, lw=1.7, label=f"Sell {leg}")
    ax.axhline(0, color=TEXT2, lw=0.8)
    mark_events(ax, [(pd.Timestamp("2020-03-23"), "COVID crash"), (CURBS, "SEBI curbs")], y=0.99)
    ax.set_ylabel("Cumulative P&L after costs, % of index")
    ax.legend(fontsize=8.5, loc="upper left", bbox_to_anchor=(0, -0.08), ncol=3)
    ax.set_title("Cumulative P&L from selling each leg weekly", loc="left", color=TEXT)
    fig.subplots_adjust(top=0.92, wspace=0.22, bottom=0.2)
    save(fig, ROOT / "figures" / "headline.png")
    print("saved figures/headline.png")


if __name__ == "__main__":
    main()
