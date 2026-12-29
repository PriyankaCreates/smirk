"""Raw SVI smiles (Gatheral 2004) and static-arbitrage checks.

Total implied variance w(k) = sigma_BS(k)^2 T at log-moneyness k = ln(K/F):

    w(k) = a + b (rho (k - m) + sqrt((k - m)^2 + s^2))
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares


def svi_w(k, a, b, rho, m, s):
    x = np.asarray(k, dtype=float) - m
    return a + b * (rho * x + np.sqrt(x * x + s * s))


def svi_derivs(k, a, b, rho, m, s):
    x = np.asarray(k, dtype=float) - m
    r = np.sqrt(x * x + s * s)
    w = a + b * (rho * x + r)
    w1 = b * (rho + x / r)
    w2 = b * s * s / r**3
    return w, w1, w2


def butterfly_g(k, w, w1, w2):
    """Gatheral's density function g(k); the risk-neutral density is >= 0 iff g >= 0."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return (1 - k * w1 / (2 * w)) ** 2 - (w1**2 / 4) * (1 / w + 0.25) + w2 / 2


def min_variance(a, b, rho, s):
    return a + b * s * np.sqrt(1 - rho * rho)


def fit_svi(k: np.ndarray, iv: np.ndarray, T: float, weights: np.ndarray | None = None) -> dict:
    """Fit raw SVI to implied vols of one expiry (residuals in vol points, robust loss).

    Returns parameters, RMSE in vol points and a convergence flag.
    """
    k = np.asarray(k, float)
    iv = np.asarray(iv, float)
    wt = np.ones_like(k) if weights is None else np.asarray(weights, float)
    wt = np.sqrt(wt / wt.mean())
    w_obs = iv**2 * T
    kmin, kmax = k.min(), k.max()
    span = max(kmax - kmin, 0.02)

    def resid(p):
        a, b, rho, m, s = p
        w = svi_w(k, a, b, rho, m, s)
        model = np.sqrt(np.maximum(w, 1e-12) / T)
        pen = 10.0 * max(0.0, -min_variance(a, b, rho, s)) / max(w_obs.mean(), 1e-8)
        return np.append(wt * (model - iv), pen)

    def jac(p):
        a, b, rho, m, s = p
        x = k - m
        R = np.sqrt(x * x + s * s)
        w = a + b * (rho * x + R)
        sig = np.sqrt(np.maximum(w, 1e-12) / T)
        f = (wt / (2 * sig * T))[:, None]
        J = f * np.column_stack([np.ones_like(k), rho * x + R, b * x, b * (-rho - x / R), b * s / R])
        mv = min_variance(a, b, rho, s)
        pen = np.zeros(5)
        if mv < 0:
            q = np.sqrt(1 - rho * rho)
            c = -10.0 / max(w_obs.mean(), 1e-8)
            pen = c * np.array([1.0, s * q, -b * s * rho / q, 0.0, b * q])
        return np.vstack([J, pen])

    lb = [-w_obs.max(), 1e-6, -0.999, kmin - span, 1e-4]
    ub = [w_obs.max() * 2, 10.0, 0.999, kmax + span, 2.0]
    atm = float(np.interp(0.0, k, w_obs)) if kmin < 0 < kmax else float(w_obs.min())
    best = None
    for rho0, s0 in ((-0.6, 0.1 * span), (-0.3, 0.3 * span), (0.0, 0.05 * span)):
        b0 = max((w_obs.max() - w_obs.min()) / span, 1e-4)
        a0 = max(atm - b0 * s0, -0.5 * atm)
        x0 = np.clip([a0, b0, rho0, 0.0, s0], np.array(lb) + 1e-9, np.array(ub) - 1e-9)
        try:
            r = least_squares(resid, x0, jac=jac, bounds=(lb, ub), loss="soft_l1", f_scale=0.01, max_nfev=2000)
        except ValueError:
            continue
        if best is None or r.cost < best.cost:
            best = r
    a, b, rho, m, s = best.x
    model = np.sqrt(np.maximum(svi_w(k, *best.x), 1e-12) / T)
    err = model - iv
    return {"a": a, "b": b, "rho": rho, "m": m, "s": s,
            "rmse": float(np.sqrt(np.mean(err**2))), "mae": float(np.mean(np.abs(err))),
            "ok": bool(best.success) and min_variance(a, b, rho, s) >= -1e-10}


def butterfly_violation(params: dict, kgrid: np.ndarray) -> float:
    """Most negative value of g(k) on the grid (0 if none)."""
    w, w1, w2 = svi_derivs(kgrid, params["a"], params["b"], params["rho"], params["m"], params["s"])
    g = butterfly_g(kgrid, w, w1, w2)
    g = np.where(w > 0, g, -1.0)
    return float(min(0.0, np.nanmin(g)))


def calendar_violation(p_short: dict, p_long: dict, kgrid: np.ndarray) -> float:
    """Largest drop in total variance from a shorter to a longer expiry (0 if none)."""
    ws = svi_w(kgrid, p_short["a"], p_short["b"], p_short["rho"], p_short["m"], p_short["s"])
    wl = svi_w(kgrid, p_long["a"], p_long["b"], p_long["rho"], p_long["m"], p_long["s"])
    return float(max(0.0, np.max(ws - wl)))
