"""Build the daily volatility surface for every trading day in the cache.

Writes to $SMIRK_DATA_DIR:
    surface_slices.parquet   one row per (day, expiry): forward, SVI fit, checks
    surface_quotes.parquet   every cleaned out-of-the-money quote with its implied vol
and to results/:
    daily_surface.csv        one row per day: ATM term structure, skew, VIX replica, fit quality

    python scripts/build_surfaces.py [--workers 4] [--years 2024 2025]
"""
from __future__ import annotations

import argparse
import os
import warnings
from multiprocessing import Pool

os.environ.setdefault("OMP_NUM_THREADS", "1")

import pandas as pd

from _common import ROOT, data_dir
from smirkvol.data import load_fo, load_index
from smirkvol.surface import build_day

_FO = None
_SPOT = None


def _init(years):
    global _FO, _SPOT
    warnings.filterwarnings("ignore")
    _FO = dict(tuple(load_fo(data_dir(), years).groupby("date")))
    _SPOT = load_index(data_dir())["nifty"]


def _one(date):
    spot = _SPOT.get(date, float("nan"))
    try:
        return build_day(_FO[date], spot)
    except Exception as e:  # keep going; report the day
        print(f"{date:%Y-%m-%d}: {type(e).__name__}: {e}")
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--years", type=int, nargs="*")
    a = ap.parse_args()
    fo = load_fo(data_dir(), a.years)
    dates = sorted(fo["date"].unique())
    years = sorted(set(pd.DatetimeIndex(dates).year))
    del fo
    print(f"building {len(dates)} days ({years[0]}-{years[-1]})")
    with Pool(a.workers, initializer=_init, initargs=(years,)) as pool:
        out = [r for r in pool.imap(_one, dates, chunksize=8) if r is not None]
    slices = pd.concat([r["slices"] for r in out], ignore_index=True)
    quotes = pd.concat([r["quotes"] for r in out if len(r["quotes"])], ignore_index=True)
    daily = pd.DataFrame([r["day"] for r in out]).sort_values("date")
    slices.to_parquet(data_dir() / "surface_slices.parquet", index=False)
    quotes.to_parquet(data_dir() / "surface_quotes.parquet", index=False)
    (ROOT / "results").mkdir(exist_ok=True)
    daily.to_csv(ROOT / "results" / "daily_surface.csv", index=False, float_format="%.6g")
    print(f"{len(daily)} days, {len(slices)} slices, {len(quotes)} quotes")


if __name__ == "__main__":
    main()
