"""Black (1976) pricing on the forward and the implied-volatility solver.

:func:`implied_vol` uses the compiled C++ solver (``smirkvol._iv``) when it was built at install
time and the NumPy version otherwise. The C++ solver uses safeguarded Newton steps, the NumPy
one plain bisection; they find the same root and agree to about 1e-13 in volatility.
Set the environment variable ``SMIRKVOL_PURE_PYTHON=1`` to force the NumPy version.
"""
from __future__ import annotations

import os

import numpy as np
from scipy.special import ndtr

try:
    from . import _iv
except ImportError:          # no compiler at install time, or installed from the pure-Python wheel
    _iv = None

HAVE_CPP = _iv is not None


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
    """Implied volatility by bisection in log-vol; arrays broadcast.

    Returns NaN where the price is outside the no-arbitrage bounds
    (below intrinsic value or above the forward / strike bound).
    """
    if HAVE_CPP and not os.environ.get("SMIRKVOL_PURE_PYTHON"):
        return implied_vol_cpp(price, F, K, T, is_call, D, lo, hi, iters)
    return implied_vol_py(price, F, K, T, is_call, D, lo, hi, iters)


def implied_vol_cpp(price, F, K, T, is_call, D=1.0, lo=1e-4, hi=5.0, iters=64):
    """The C++ solver; raises ``RuntimeError`` if the extension was not built."""
    if _iv is None:
        raise RuntimeError("smirkvol was installed without its C++ extension")
    arrs = np.broadcast_arrays(*(np.asarray(x, dtype=float) for x in (price, F, K, T, D)), np.asarray(is_call, dtype=bool))
    shape = arrs[0].shape
    p, f, k, t, d, c = (np.ascontiguousarray(a).ravel() for a in arrs)
    # Newton converges in a few steps; allow up to 2 * iters so pure bisection would also finish.
    return _iv.implied_vol(p, f, k, t, c, d, float(lo), float(hi), 2 * int(iters)).reshape(shape)


def implied_vol_py(price, F, K, T, is_call, D=1.0, lo=1e-4, hi=5.0, iters=64):
    """Implied volatility by vectorised bisection in log-vol (NumPy).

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
