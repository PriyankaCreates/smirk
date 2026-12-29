"""Small statistics helpers: Newey-West standard errors and summary tables."""
from __future__ import annotations

import numpy as np
import pandas as pd


def newey_west_se(x: np.ndarray, lags: int) -> float:
    """Newey-West (Bartlett kernel) standard error of the mean."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 3:
        return np.nan
    e = x - x.mean()
    s = e @ e / n
    for L in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - L / (lags + 1)) * (e[L:] @ e[:-L]) / n
    return float(np.sqrt(max(s, 0) / n))


def nw_tstat(x, lags: int) -> float:
    x = np.asarray(x, float)
    se = newey_west_se(x, lags)
    return float(np.nanmean(x) / se) if se and np.isfinite(se) else np.nan


def ols_nw(y, X, lags: int) -> dict:
    """OLS with Newey-West (HAC) standard errors. X should include a constant column."""
    y, X = np.asarray(y, float), np.asarray(X, float)
    ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    y, X = y[ok], X[ok]
    n, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    u = y - X @ beta
    Xu = X * u[:, None]
    S = Xu.T @ Xu / n
    for L in range(1, lags + 1):
        G = Xu[L:].T @ Xu[:-L] / n
        S += (1 - L / (lags + 1)) * (G + G.T)
    V = n * XtX_inv @ S @ XtX_inv
    se = np.sqrt(np.diag(V))
    r2 = 1 - (u @ u) / ((y - y.mean()) @ (y - y.mean()))
    return {"beta": beta, "se": se, "t": beta / se, "r2": float(r2), "n": int(n)}


def max_drawdown(cum: pd.Series) -> float:
    """Largest peak-to-trough fall of a cumulative (additive) P&L series."""
    return float((cum - cum.cummax()).min())


def block_bootstrap_ratio(num: np.ndarray, den: np.ndarray, block: int = 4, reps: int = 2000,
                          seed: int = 0) -> tuple[float, float]:
    """95% interval for sum(num)/sum(den) by a moving-block bootstrap over time."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    n = len(num)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    out = np.empty(reps)
    for i in range(reps):
        starts = rng.integers(0, n - block + 1, nb)
        idx = (starts[:, None] + np.arange(block)).ravel()[:n]
        out[i] = num[idx].sum() / den[idx].sum()
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))
