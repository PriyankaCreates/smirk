"""Black (1976) pricing on the forward and a vectorised implied-volatility solver."""
from __future__ import annotations

import numpy as np
from scipy.special import ndtr


def black76(F, K, T, sigma, is_call, D=1.0):
    """Discounted Black-76 price. Arrays broadcast; ``is_call`` is boolean."""
    F, K, T, sigma = (np.asarray(x, dtype=float) for x in (F, K, T, sigma))
    sd = sigma * np.sqrt(T)
    with np.errstate(divide="ignore", invalid="ignore"):
        d1 = (np.log(F / K) + 0.5 * sd**2) / sd
    d2 = d1 - sd
    call = F * ndtr(d1) - K * ndtr(d2)
    put = K * ndtr(-d2) - F * ndtr(-d1)
    return D * np.where(is_call, call, put)


def black76_delta(F, K, T, sigma, is_call):
    """Forward (undiscounted) delta."""
    sd = np.asarray(sigma) * np.sqrt(T)
    d1 = (np.log(np.asarray(F) / np.asarray(K)) + 0.5 * sd**2) / sd
    return np.where(is_call, ndtr(d1), ndtr(d1) - 1.0)


def implied_vol(price, F, K, T, is_call, D=1.0, lo=1e-4, hi=5.0, iters=64):
    """Implied volatility by vectorised bisection in log-vol.

    Returns NaN where the price is outside the no-arbitrage bounds
    (below intrinsic value or above the forward / strike bound).
    """
    price, F, K, T = np.broadcast_arrays(*(np.asarray(x, dtype=float) for x in (price, F, K, T)))
    is_call = np.broadcast_to(np.asarray(is_call, dtype=bool), price.shape)
    D = np.broadcast_to(np.asarray(D, dtype=float), price.shape)
    u = price / D  # undiscounted
    intrinsic = np.where(is_call, np.maximum(F - K, 0.0), np.maximum(K - F, 0.0))
    upper = np.where(is_call, F, K)
    ok = (u > intrinsic + 1e-12) & (u < upper) & (T > 0)
    a = np.full(price.shape, np.log(lo))
    b = np.full(price.shape, np.log(hi))
    for _ in range(iters):
        mid = 0.5 * (a + b)
        p = black76(F, K, T, np.exp(mid), is_call)
        high = p > u
        b = np.where(high, mid, b)
        a = np.where(high, a, mid)
    iv = np.exp(0.5 * (a + b))
    return np.where(ok & (iv < hi * 0.999), iv, np.nan)
