"""Speed of the C++ and NumPy implied-volatility solvers on the same random option quotes.

Writes results/iv_benchmark.csv (unless --no-save) and prints the table.

    python scripts/bench_iv.py [--n 1000000]
"""
from __future__ import annotations

import argparse
import platform
import time

import numpy as np
import pandas as pd

from _common import ROOT
from smirkvol.black import HAVE_CPP, black76, implied_vol_cpp, implied_vol_py


def quotes(n: int, seed: int = 0):
    """NIFTY-like quotes: strikes within about 25% of the forward, 2 to 400 days."""
    rng = np.random.default_rng(seed)
    F = rng.uniform(15_000, 26_000, n)
    K = np.round(F * np.exp(rng.normal(0, 0.08, n)) / 50) * 50
    T = rng.integers(2, 400, n) / 365
    sigma = rng.uniform(0.08, 0.6, n)
    call = K >= F
    D = np.exp(-0.065 * T)
    return black76(F, K, T, sigma, call, D), F, K, T, call, D


def best_of(fn, args, repeats: int) -> float:
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn(*args)
        times.append(time.perf_counter() - t0)
    return min(times)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1_000_000)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args()
    if not HAVE_CPP:
        raise SystemExit("the C++ extension is not built: run `make cpp` first")
    args = quotes(a.n)
    iv_py, iv_cpp = implied_vol_py(*args), implied_vol_cpp(*args)
    agree = np.array_equal(np.isnan(iv_py), np.isnan(iv_cpp))
    diff = float(np.nanmax(np.abs(iv_py - iv_cpp)))
    t_py, t_cpp = best_of(implied_vol_py, args, a.repeats), best_of(implied_vol_cpp, args, a.repeats)
    rows = [{"solver": "NumPy (vectorised bisection)", "quotes": a.n, "seconds": t_py, "quotes per second": a.n / t_py},
            {"solver": "C++ (pybind11)", "quotes": a.n, "seconds": t_cpp, "quotes per second": a.n / t_cpp}]
    out = pd.DataFrame(rows)
    print(out.to_string(index=False, float_format=lambda v: f"{v:,.3f}"))
    print(f"speed-up {t_py / t_cpp:.1f}x; same NaNs: {agree}; largest difference {diff:.1e} vol; "
          f"single thread, {platform.processor() or platform.machine()}")
    if not agree or diff > 1e-10:
        raise SystemExit("the two solvers disagree")
    if not a.no_save:
        out.assign(speedup=t_py / t_cpp, max_abs_diff=diff).to_csv(ROOT / "results" / "iv_benchmark.csv", index=False, float_format="%.6g")


if __name__ == "__main__":
    main()
