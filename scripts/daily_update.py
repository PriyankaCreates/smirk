"""Daily refresh: fetch the latest NSE F&O bhavcopy and rebuild today's NIFTY surface.

Run once each weekday evening (the GitHub Actions workflow does this after the
NSE close). It looks for the newest bhavcopy from today back over the last
week, so holidays and late files are handled without errors, and it does
nothing when the newest file is already in results/latest/.

Writes:
    results/latest/summary.json      headline numbers for the newest day
    results/latest/expiries.csv      one row per expiry: forward, ATM vol, SVI fit
    results/latest/history.csv       one row per day the job has run
    figures/latest_surface.png       smiles, term structure and a one-year history
    README.md                        the block between the daily markers

    python scripts/daily_update.py [--date 2026-12-24] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

import numpy as np
import pandas as pd

from _common import ROOT
from smirkvol import build_day, fetch_bhavcopy, svi_w

OUT = ROOT / "results" / "latest"
FIG = ROOT / "figures" / "latest_surface.png"
README = ROOT / "README.md"
START, END = "<!-- daily:start -->", "<!-- daily:end -->"
STALE_DAYS = 7          # fail loudly if nothing new has arrived for this many calendar days


def note(level: str, msg: str) -> None:
    """Print, and annotate the GitHub Actions run when running there."""
    print(msg)
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::{level}::{msg}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"- {msg}\n")


def newest_file(today: pd.Timestamp, lookback: int = 7):
    """Newest (date, rows) with an NSE file, searching back from ``today``."""
    errors = []
    for k in range(lookback + 1):
        d = today - pd.Timedelta(days=k)
        if d.weekday() >= 5:
            continue
        try:
            day = fetch_bhavcopy(d, symbols=["NIFTY"], retries=2)
        except RuntimeError as e:
            errors.append(f"{d:%Y-%m-%d}: {e}")
            continue
        if day is not None and len(day):
            return d, day, errors
    return None, None, errors


def summarize(date: pd.Timestamp, day: pd.DataFrame, built: dict) -> dict:
    d = built["day"]
    pick = lambda k: (round(float(d[k]), 6) if k in d and np.isfinite(d[k]) else None)
    fut = day[day["kind"] == "FUT"].sort_values("expiry")
    return {
        "date": f"{date:%Y-%m-%d}", "spot": round(float(day["underlying"].dropna().iloc[0]), 2),
        "near_future": round(float(fut["close"].iloc[0]), 2) if len(fut) else None,
        "atm_iv_7d": pick("atm_iv_7d"), "atm_iv_30d": pick("atm_iv_30d"), "atm_iv_90d": pick("atm_iv_90d"),
        "skew30_95_105": pick("skew30_95_105"), "vix_rebuild": pick("vix_replica"),
        "svi_rmse_volpts": round(100 * float(d["svi_rmse_pooled"]), 3) if "svi_rmse_pooled" in d else None,
        "expiries_fitted": int(d.get("n_fitted", 0)), "quotes": int(d.get("n_quotes", 0)),
    }


def figure(built: dict, s: dict, hist: pd.DataFrame) -> None:
    import matplotlib.pyplot as plt

    from smirkvol.plots import SERIES, TEXT, TEXT2, save, title

    sl = built["slices"].dropna(subset=["svi_a"]).sort_values("dte")
    q = built["quotes"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4), gridspec_kw={"width_ratios": [1.3, 1, 1.2]})
    ax = axes[0]
    for i, (_, r) in enumerate(sl[sl["dte"] <= 120].head(6).iterrows()):
        qq, c = q[q["expiry"] == r["expiry"]], SERIES[i % len(SERIES)]
        ax.scatter(np.exp(qq["k"]), 100 * qq["iv"], s=8, color=c, alpha=0.6, lw=0)
        kg = np.linspace(qq["k"].min(), qq["k"].max(), 150)
        iv = np.sqrt(np.maximum(svi_w(kg, r["svi_a"], r["svi_b"], r["svi_rho"], r["svi_m"], r["svi_s"]), 0) / r["T"])
        ax.plot(np.exp(kg), 100 * iv, color=c, lw=1.4, label=f"{pd.Timestamp(r['expiry']):%d %b} ({int(r['dte'])}d)")
    ax.set_xlabel("Strike / forward")
    ax.set_ylabel("Implied volatility, %")
    ax.legend(fontsize=7.5, ncol=2)
    title(ax, f"NIFTY smiles, {pd.Timestamp(s['date']):%d %b %Y}", "Dots: traded closing prices. Lines: SVI fits.")
    ax = axes[1]
    ax.plot(sl["dte"], 100 * sl["atm_iv"], "o-", color=SERIES[0], ms=4)
    ax.set_xlabel("Days to expiry")
    ax.set_ylabel("ATM implied volatility, %")
    title(ax, "Term structure", f"30-day ATM {100 * s['atm_iv_30d']:.1f}%" if s["atm_iv_30d"] else None)
    ax = axes[2]
    h = hist.tail(260)
    ax.plot(h["date"], 100 * h["atm_iv_30d"], color=SERIES[0], lw=1.3, label="30-day ATM vol")
    ax.plot(h["date"], 100 * h["skew30_95_105"], color=SERIES[1], lw=1.3, label="30-day skew, 95%-105%")
    ax.set_ylabel("Vol points")
    import matplotlib.dates as mdates
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    ax.legend(fontsize=8, loc="upper left")
    title(ax, "The last year", "Daily, from the fitted surfaces.")
    fig.tight_layout()
    save(fig, FIG)


def readme_block(s: dict) -> str:
    pct = lambda x: f"{100 * x:.1f}%" if x is not None else "n/a"
    pts = lambda x: f"{100 * x:.1f} vol pts" if x is not None else "n/a"
    vix = f"{s['vix_rebuild']:.1f}" if s["vix_rebuild"] is not None else "n/a"
    return (f"{START}\n**Today's surface, updated {pd.Timestamp(s['date']):%d %b %Y}** (NSE close; refreshed every weekday evening by "
            f"[a scheduled workflow](.github/workflows/daily.yml)).\n\n"
            f"| NIFTY | ATM vol 7d | ATM vol 30d | ATM vol 90d | 30-day skew (95%-105%) | India VIX rebuilt |\n|---:|---:|---:|---:|---:|---:|\n"
            f"| {s['spot']:,.2f} | {pct(s['atm_iv_7d'])} | {pct(s['atm_iv_30d'])} | {pct(s['atm_iv_90d'])} | {pts(s['skew30_95_105'])} | {vix} |\n\n"
            f"![Today's NIFTY smiles and term structure](figures/latest_surface.png)\n{END}")


def update_readme(s: dict) -> None:
    text = README.read_text()
    block = readme_block(s)
    if START in text:
        text = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda m: block, text, flags=re.S)
    else:
        text = text.replace("\n## Headline findings", "\n" + block + "\n\n## Headline findings", 1)
    README.write_text(text)


def load_history() -> pd.DataFrame:
    """Past daily numbers: the research run's daily table, then whatever this job has added."""
    cols = ["date", "spot", "atm_iv_7d", "atm_iv_30d", "atm_iv_90d", "skew30_95_105", "vix_replica"]
    parts = []
    base = ROOT / "results" / "daily_surface.csv"
    if base.exists():
        parts.append(pd.read_csv(base, parse_dates=["date"]).reindex(columns=cols))
    if (OUT / "history.csv").exists():
        parts.append(pd.read_csv(OUT / "history.csv", parse_dates=["date"]).reindex(columns=cols))
    if not parts:
        return pd.DataFrame(columns=cols)
    return pd.concat(parts).drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="build this date instead of the newest available")
    ap.add_argument("--dry-run", action="store_true", help="fetch and build, but write nothing")
    a = ap.parse_args()
    today = pd.Timestamp(a.date) if a.date else pd.Timestamp.now(tz="Asia/Kolkata").normalize().tz_localize(None)
    last = json.loads((OUT / "summary.json").read_text())["date"] if (OUT / "summary.json").exists() else None

    date, day, errors = newest_file(today, lookback=0 if a.date else 7)
    for e in errors:
        note("warning", f"NSE download failed for {e}")
    if date is None:
        age = (today - pd.Timestamp(last)).days if last else None
        if age is not None and age > STALE_DAYS:
            note("error", f"No NSE file could be fetched, and the last update ({last}) is {age} days old.")
            return 1
        note("notice", "No new NSE file yet (holiday, weekend, or not published). Nothing to update.")
        return 0
    if last == f"{date:%Y-%m-%d}" and not a.date:
        note("notice", f"Already up to date ({last}).")
        return 0

    spot = float(day["underlying"].dropna().iloc[0])
    built = build_day(day, spot)
    s = summarize(date, day, built)
    note("notice", f"Built the {s['date']} surface: NIFTY {s['spot']:,.2f}, 30-day ATM vol "
         f"{100 * s['atm_iv_30d']:.2f}%, {s['expiries_fitted']} expiries fitted.")
    if a.dry_run:
        print(json.dumps(s, indent=2))
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(s, indent=2) + "\n")
    keep = ["expiry", "dte", "F", "fwd_source", "n", "atm_iv", "svi_a", "svi_b", "svi_rho", "svi_m", "svi_s", "svi_rmse", "mfiv_var"]
    built["slices"].reindex(columns=keep).to_csv(OUT / "expiries.csv", index=False, float_format="%.6g")
    hist_path = OUT / "history.csv"
    row = pd.DataFrame([{"date": s["date"], "spot": s["spot"], "atm_iv_7d": s["atm_iv_7d"], "atm_iv_30d": s["atm_iv_30d"],
                         "atm_iv_90d": s["atm_iv_90d"], "skew30_95_105": s["skew30_95_105"], "vix_replica": s["vix_rebuild"]}])
    h = pd.concat([pd.read_csv(hist_path), row]) if hist_path.exists() else row
    h.drop_duplicates("date", keep="last").sort_values("date").to_csv(hist_path, index=False, float_format="%.6g")
    figure(built, s, load_history())
    update_readme(s)
    print(json.dumps(s, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
