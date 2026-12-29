"""Figures for the README and research note (everything except the headline chart)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from _common import ROOT, data_dir
from smirkvol.plots import GRID, SERIES, TEXT, TEXT2, mark_events, save, title
from smirkvol.svi import svi_w

RES, FIG = ROOT / "results", ROOT / "figures"
CURBS = pd.Timestamp("2024-11-20")
EVENTS = [(pd.Timestamp("2020-03-23"), "COVID low"), (CURBS, "SEBI curbs")]


def example_day(slices, quotes, date=None):
    fitted = slices.dropna(subset=["svi_a"])
    if date is None:
        date = fitted["date"].max()
    s = fitted[(fitted["date"] == date) & (fitted["dte"] <= 120)].sort_values("dte")
    q = quotes[quotes["date"] == date]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1.15, 1]})
    ax = axes[0]
    for i, (_, r) in enumerate(s.iterrows()):
        qq = q[q["expiry"] == r["expiry"]]
        c = SERIES[i % len(SERIES)]
        ax.scatter(np.exp(qq["k"]), 100 * qq["iv"], s=9, color=c, alpha=0.6, lw=0)
        kg = np.linspace(qq["k"].min(), qq["k"].max(), 200)
        iv = np.sqrt(np.maximum(svi_w(kg, r["svi_a"], r["svi_b"], r["svi_rho"], r["svi_m"], r["svi_s"]), 0) / r["T"])
        ax.plot(np.exp(kg), 100 * iv, color=c, lw=1.5, label=f"{r['expiry']:%d %b} ({r['dte']}d)")
    ax.set_xlabel("Strike / forward")
    ax.set_ylabel("Implied volatility, %")
    ax.legend(fontsize=7.5, ncol=2, loc="upper right")
    title(ax, f"NIFTY smiles on {pd.Timestamp(date):%d %b %Y}", "Dots: traded, arbitrage-cleaned closing prices. Lines: SVI fit per expiry.")
    ax = axes[1]
    all_s = fitted[(fitted["date"] == date) & (fitted["dte"] <= 200)].sort_values("dte")
    kg = np.linspace(np.log(0.88), np.log(1.08), 60)
    T = all_s["T"].to_numpy()
    W = np.array([svi_w(kg, r["svi_a"], r["svi_b"], r["svi_rho"], r["svi_m"], r["svi_s"]) for _, r in all_s.iterrows()])
    tg = np.linspace(T.min(), T.max(), 80)
    lo, hi = all_s["kmin"].to_numpy(), all_s["kmax"].to_numpy()
    Wg = np.full((len(tg), len(kg)), np.nan)
    for i, t in enumerate(tg):
        j = min(np.searchsorted(T, t), len(T) - 1)
        a, b = max(j - 1, 0), j
        ok = (kg >= max(lo[a], lo[b])) & (kg <= min(hi[a], hi[b]))   # only where both expiries have quotes
        Wg[i, ok] = [np.interp(t, T, W[:, c]) for c in np.where(ok)[0]]
    IV = 100 * np.sqrt(np.maximum(Wg, 1e-12) / tg[:, None])
    im = ax.pcolormesh(np.exp(kg), tg * 365, IV, cmap="Blues", shading="auto")
    cs = ax.contour(np.exp(kg), tg * 365, IV, levels=8, colors="white", linewidths=0.5)
    ax.clabel(cs, fontsize=6.5, fmt="%.0f")
    ax.set_xlabel("Strike / forward")
    ax.set_ylabel("Days to expiry")
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="Implied volatility, %")
    title(ax, "The surface", "Total variance linear in time between fitted expiries; blank where no strikes traded.")
    fig.tight_layout()
    save(fig, FIG / "surface_example.png")


def vix_figure():
    j = pd.read_csv(RES / "vix_rebuild_daily.csv", parse_dates=["date"], index_col="date")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [2.2, 1]})
    ax = axes[0]
    ax.plot(j.index, j["india_vix"], color=SERIES[0], lw=1.2, label="India VIX (NSE)")
    ax.plot(j.index, j["replica"], color=SERIES[1], lw=0.9, label="Rebuilt from bhavcopy closes")
    ax.set_ylabel("Volatility, %")
    ax.legend(fontsize=8.5)
    mark_events(ax, EVENTS)
    title(ax, "India VIX rebuilt from end-of-day option prices", "CBOE model-free formula on the two nearest monthly expiries, 30-day interpolation.")
    ax = axes[1]
    e = j["replica"] - j["india_vix"]
    ax.hist(e.clip(-4, 4), bins=60, color=SERIES[0])
    ax.axvline(0, color=TEXT2, lw=0.8)
    ax.set_xlabel("Rebuilt minus official, vol points")
    title(ax, "Error", f"Mean {e.mean():+.2f}, mean absolute {e.abs().mean():.2f}")
    fig.tight_layout()
    save(fig, FIG / "vix_rebuild.png")


def variance_figure():
    v = pd.read_csv(RES / "variance_decomposition.csv")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    groups = [("1 week (weekly expiry)", "1 week"), ("30 days", "30 days"),
              ("1 week (weekly expiry), excluding Feb-May 2020", "1 week, ex COVID"),
              ("30 days, excluding Feb-May 2020", "30 days, ex COVID")]
    x = np.arange(len(groups))
    for i, (meas, lab) in enumerate((("ATM", "At the money"), ("model-free|VIX", "All strikes (model-free / India VIX)"))):
        vals = [v[(v["horizon"] == g) & v["implied measure"].str.contains(meas)]["implied / realized variance"].iloc[0] for g, _ in groups]
        bars = ax.bar(x + (i - 0.5) * 0.36, vals, width=0.34, color=SERIES[i], label=lab)
        ax.bar_label(bars, fmt="%.2f", fontsize=8, color=TEXT2, padding=2)
    ax.axhline(1, color=TEXT, lw=0.9)
    ax.set_xticks(x, [g[1] for g in groups])
    ax.set_ylabel("Implied variance / realized variance")
    ax.set_ylim(0.8, max(1.55, ax.get_ylim()[1]))
    ax.legend(fontsize=8.5, loc="upper left")
    title(ax, "At-the-money options price realized variance; the premium is in the wings",
          "Implied variance at entry vs realized variance (daily closes) to expiry or over the next 30 days, 2019-2026.")
    save(fig, FIG / "variance_premium.png")


def smile_dynamics_figure(daily, spot):
    from smirkvol.stats import ols_nw
    d = daily.set_index("date").sort_index()
    ret = np.log(spot).diff().reindex(d.index)
    j = pd.DataFrame({"dv": d["atm_iv_30d"].diff() * 100, "pred": d["atm_slope30"].shift(1) * ret * 100}).dropna()
    j = j[j.index.to_series().diff().dt.days <= 5]          # same sample as results/smile_dynamics
    b = ols_nw(j["dv"], np.column_stack([np.ones(len(j)), j["pred"]]), 5)["beta"][1]
    fig, ax = plt.subplots(figsize=(6.4, 5))
    ax.scatter(j["pred"], j["dv"], s=5, alpha=0.35, color=SERIES[0], lw=0)
    xx = np.linspace(j["pred"].min(), j["pred"].max(), 10)
    for slope, lab, c in ((1, "sticky strike (1)", TEXT2), (2, "sticky local vol (2)", SERIES[3])):
        ax.plot(xx, slope * xx, color=c, lw=1, ls="--", label=lab)
    ax.plot(xx, b * xx, color=SERIES[1], lw=2, label=f"fitted: {b:.2f}")
    ax.axhline(0, color=GRID)
    ax.set_xlabel("ATM vol change if the smile stayed put in strike (vol pts)")
    ax.set_ylabel("Actual change in 30-day ATM vol (vol pts)")
    ax.legend(fontsize=8.5, loc="upper left")
    title(ax, f"ATM vol moves {b:.1f}x along the smile", "Daily, 2019-2026. Slope 0 = sticky moneyness, 1 = sticky strike.")
    save(fig, FIG / "smile_dynamics.png")


def term_skew_figure(daily):
    d = daily.set_index("date").sort_index()
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    ax = axes[0]
    for i, c in enumerate(("atm_iv_7d", "atm_iv_30d", "atm_iv_90d")):
        ax.plot(d.index, 100 * d[c].rolling(5, min_periods=3).median(), color=SERIES[i], lw=1, label=c.split("_")[-1].replace("d", " days"))
    ax.set_ylabel("ATM implied vol, %")
    ax.set_ylim(5, 45)
    ax.legend(fontsize=8.5, ncol=3, loc="upper center")
    mark_events(ax, EVENTS)
    title(ax, "NIFTY ATM term structure and skew, 2019-2026", "5-day rolling medians from the daily SVI surfaces.")
    ax = axes[1]
    ax.plot(d.index, 100 * d["skew30_95_105"].rolling(5, min_periods=3).median(), color=SERIES[1], lw=1)
    ax.set_ylabel("30-day skew: IV(95%) - IV(105%), vol pts")
    mark_events(ax, EVENTS)
    fig.tight_layout()
    save(fig, FIG / "term_skew.png")


def main():
    daily = pd.read_csv(RES / "daily_surface.csv", parse_dates=["date"])
    slices = pd.read_parquet(data_dir() / "surface_slices.parquet")
    quotes = pd.read_parquet(data_dir() / "surface_quotes.parquet")
    idx = pd.read_csv(data_dir() / "index_daily.csv", parse_dates=["date"], index_col="date")
    example_day(slices, quotes)
    vix_figure()
    variance_figure()
    smile_dynamics_figure(daily, idx["nifty"])
    term_skew_figure(daily)
    print("figures saved")


if __name__ == "__main__":
    main()
