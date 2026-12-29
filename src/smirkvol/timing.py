"""Timing the put-spread trade with signals known at the entry close.

A week is traded only when a signal is high relative to its own history up to
that day (an expanding-window percentile), so no threshold uses later data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def expanding_rank(series: pd.Series, min_obs: int = 250) -> pd.Series:
    """Percentile of each day's value among all earlier days (strictly before it).

    NaN until ``min_obs`` earlier observations exist.
    """
    s = series.dropna().sort_index()
    vals = s.to_numpy()
    out = np.full(len(vals), np.nan)
    for i in range(min_obs, len(vals)):
        out[i] = np.mean(vals[:i] <= vals[i])
    return pd.Series(out, index=s.index)


def signal_mask(entries: pd.Series, ranks: dict[str, pd.Series], use: tuple[str, ...], pct: float) -> pd.Series:
    """True where every signal in ``use`` is at or above ``pct`` on the entry date."""
    ok = pd.Series(True, index=entries.index)
    for name in use:
        r = ranks[name].reindex(pd.DatetimeIndex(entries)).to_numpy()
        ok &= pd.Series(np.nan_to_num(r, nan=-1.0) >= pct, index=entries.index)
    return ok
