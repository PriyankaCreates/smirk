"""Model-free implied variance (the CBOE VIX formula) and 30-day interpolation."""
from __future__ import annotations

import numpy as np
import pandas as pd


def model_free_variance(strikes, otm_prices, F, T, D=1.0) -> float:
    """sigma^2 = 2/T sum dK/K^2 Q(K)/D - 1/T (F/K0 - 1)^2.

    ``otm_prices`` are out-of-the-money option prices (puts below F, calls above),
    with the average of call and put at K0, the first strike at or below F.
    """
    K = np.asarray(strikes, float)
    Q = np.asarray(otm_prices, float)
    order = np.argsort(K)
    K, Q = K[order], Q[order]
    if len(K) < 3:
        return np.nan
    dK = np.empty_like(K)
    dK[1:-1] = (K[2:] - K[:-2]) / 2
    dK[0] = K[1] - K[0]
    dK[-1] = K[-1] - K[-2]
    below = K[K <= F]
    if len(below) == 0:
        return np.nan
    K0 = below.max()
    return float(2 / T * np.sum(dK / K**2 * Q / D) - (F / K0 - 1) ** 2 / T)


def otm_strip(slice_quotes: pd.DataFrame, F: float) -> pd.DataFrame:
    """OTM strip from traded quotes; at K0 both legs are averaged when available."""
    c = slice_quotes[slice_quotes["kind"] == "CE"].set_index("strike")["close"]
    p = slice_quotes[slice_quotes["kind"] == "PE"].set_index("strike")["close"]
    strikes = np.union1d(c.index, p.index)
    below = strikes[strikes <= F]
    K0 = below.max() if len(below) else np.nan
    rows = []
    for K in strikes:
        if K < K0 and K in p.index:
            rows.append((K, p[K]))
        elif K > K0 and K in c.index:
            rows.append((K, c[K]))
        elif K == K0:
            legs = [x[K] for x in (c, p) if K in x.index]
            rows.append((K, float(np.mean(legs))))
    return pd.DataFrame(rows, columns=["strike", "price"])


def interpolate_30d(T1, v1, T2, v2, target_days: float = 30.0) -> float:
    """CBOE time interpolation of variance (T in calendar days); returns annualised variance."""
    N1, N2, N = T1, T2, target_days
    tv = (T1 / 365 * v1 * (N2 - N) + T2 / 365 * v2 * (N - N1)) / (N2 - N1)
    return float(tv * 365 / N)
