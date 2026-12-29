"""Implied forwards and discount factors from put-call parity.

For European options on the same expiry, C(K) - P(K) = D (F - K). Across strikes
this is a straight line in K with slope -D and intercept D F. NSE index options
are European and cash settled on the index close, so parity holds up to
quote noise.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def parity_pairs(slice_df: pd.DataFrame, min_contracts: int = 1) -> pd.DataFrame:
    """Strikes where both the call and the put traded."""
    tr = slice_df[(slice_df["contracts"] >= min_contracts) & (slice_df["close"] > 0)]
    c = tr[tr["kind"] == "CE"].set_index("strike")["close"]
    p = tr[tr["kind"] == "PE"].set_index("strike")["close"]
    j = pd.concat({"call": c, "put": p}, axis=1, join="inner").sort_index()
    return j


def robust_line(x: np.ndarray, y: np.ndarray, iters: int = 20) -> tuple[float, float]:
    """Huber-weighted least squares y = a + b x."""
    w = np.ones_like(x)
    a = b = np.nan
    for _ in range(iters):
        X = np.column_stack([np.ones_like(x), x]) * np.sqrt(w)[:, None]
        a, b = np.linalg.lstsq(X, y * np.sqrt(w), rcond=None)[0]
        r = y - (a + b * x)
        s = 1.4826 * np.median(np.abs(r - np.median(r))) + 1e-9
        u = np.abs(r) / (1.345 * s)
        w = np.where(u <= 1, 1.0, 1.0 / u)
    return float(a), float(b)


def implied_forward(pairs: pd.DataFrame, T: float, F_guess: float, rate: float | None = None,
                    band: float = 0.06) -> dict:
    """Forward and discount factor for one expiry.

    If ``rate`` is given, the discount factor is fixed at exp(-rate T) and only
    the forward is estimated (more stable for short expiries, where the slope
    carries almost no information about D).
    """
    near = pairs[(pairs.index > F_guess * (1 - band)) & (pairs.index < F_guess * (1 + band))]
    if len(near) < 3:
        return {"F": np.nan, "D": np.nan, "n_pairs": len(near)}
    K = near.index.to_numpy(float)
    diff = (near["call"] - near["put"]).to_numpy(float)
    if rate is None:
        a, b = robust_line(K, diff)
        D = -b
        F = a / D if D > 0 else np.nan
    else:
        D = float(np.exp(-rate * T))
        F = float(np.median(K + diff / D))
        # one refinement around the first estimate, weighting strikes near the money
        wts = np.exp(-(((K - F) / (0.02 * F)) ** 2))
        F = float(np.sum(wts * (K + diff / D)) / np.sum(wts))
    return {"F": F, "D": D, "n_pairs": len(near)}
