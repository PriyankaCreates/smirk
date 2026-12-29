"""Chart for the put-spread backtest: account vs buy-and-hold NIFTY, and where each trade's money went."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from _common import ROOT
from smirkvol.plots import SERIES, TEXT, TEXT2, mark_events, save

RES = ROOT / "results"


def main():
    k = json.loads((RES / "key_numbers_put_spreads.json").read_text())
    eq = pd.read_csv(RES / "put_spread_equity.csv", parse_dates=["entry", "expiry"])
    bh = pd.read_csv(RES / "nifty_buy_hold_weekly.csv", parse_dates=["date"], index_col="date")["buy_hold"]
    att = pd.read_csv(RES / "put_spread_attribution.csv")
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.9), gridspec_kw={"width_ratios": [1.5, 1]})
    ax = axes[0]
    start = pd.Series([1_000_000.0], index=[bh.index[0]])
    acct = pd.concat([start, eq.set_index("expiry")["equity"]])
    ax.plot(bh.index, bh / 1e5, color=SERIES[0], lw=1.6, label=f"Buy and hold NIFTY 50: {k['buy_hold']['CAGR %']:.1f}% a year")
    ax.plot(acct.index, acct / 1e5, color=SERIES[1], lw=1.6,
            label=f"Sell weekly put spreads: {k['account']['CAGR %']:.1f}% a year")
    ax.set_ylabel("Account value, rupees lakh (starts at 10)")
    ax.legend(fontsize=8.5, loc="upper left")
    mark_events(ax, [(pd.Timestamp("2020-03-12"), "COVID crash")], y=0.08)
    mark_events(ax, [(pd.Timestamp("2024-11-20"), "SEBI curbs")], y=0.5)
    ax.axvline(pd.Timestamp("2024-06-04"), color=TEXT2, lw=0.8, ls=":")
    ax.text(pd.Timestamp("2024-06-04"), 0.99, "Election result ", transform=ax.get_xaxis_transform(), va="top", ha="right", fontsize=8, color=TEXT2)
    ax.set_title("Weekly 10-delta put spreads vs buy and hold", loc="left", color=TEXT)
    ax = axes[1]
    labels = ["Short put\nearned", "Long put\ncost", "Slippage", "Charges", "Net"]
    vals = att["points per trade"].to_numpy()
    colors = [SERIES[2], SERIES[7], SERIES[7], SERIES[7], SERIES[1]]
    bars = ax.bar(range(5), vals, color=colors, width=0.6)
    ax.bar_label(bars, fmt="%+.2f", fontsize=8.5, color=TEXT2, padding=2)
    ax.axhline(0, color=TEXT, lw=0.9)
    ax.set_xticks(range(5), labels, fontsize=8.5)
    ax.set_ylabel("Index points per trade (1 unit)")
    ax.set_title("Where each trade's money went", loc="left", color=TEXT)
    fig.suptitle("Selling put spreads did not pay: the hedge cost as much as the short put earned.",
                 x=0.06, ha="left", fontsize=12.5, fontweight="bold", color=TEXT)
    fig.text(0.06, 0.905, f"{k['primary']['trades']} weeks, {k['first'][:4]}-{k['last'][:4]}. Sell the next weekly's 10-delta put, buy the put 2% lower, hold to expiry. "
             f"{int(100 * k['risk_frac'])}% of equity as margin, NSE charges and slippage included.", fontsize=9, color=TEXT2)
    fig.subplots_adjust(top=0.8, wspace=0.25)
    save(fig, ROOT / "figures" / "put_spread.png")
    print("saved figures/put_spread.png")


if __name__ == "__main__":
    main()
