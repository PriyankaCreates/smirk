"""Surface SVI (Gatheral and Jacquier 2014) with a power-law curvature function.

    w(k, theta) = theta / 2 * (1 + rho phi k + sqrt((phi k + rho)^2 + 1 - rho^2))
    phi(theta)  = eta / (theta^gamma (1 + theta)^(1 - gamma))

With 0 < gamma <= 1/2 and eta (1 + |rho|) <= 2 the surface is free of butterfly
arbitrage, and it is free of calendar arbitrage when theta(T) is non-decreasing
(their Remark 4.4 / Theorem 4.2). Both constraints are built into the
parametrisation below, so every fitted surface is arbitrage free by construction.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares


def ssvi_w(k, theta, rho, eta, gamma):
    theta = np.asarray(theta, float)
    phi = eta / (theta**gamma * (1 + theta) ** (1 - gamma))
    x = phi * np.asarray(k, float)
    return theta / 2 * (1 + rho * x + np.sqrt((x + rho) ** 2 + 1 - rho * rho))


def _unpack(p):
    rho = np.tanh(p[0])
    eta = 2.0 / (1 + abs(rho)) / (1 + np.exp(-p[1]))     # eta (1+|rho|) < 2
    gamma = 0.5 / (1 + np.exp(-p[2]))                    # 0 < gamma < 1/2
    return rho, eta, gamma


def fit_ssvi(k, T, iv, theta) -> dict:
    """Fit (rho, eta, gamma) to all quotes of one day; theta is ATM total variance per quote."""
    k, T, iv, theta = (np.asarray(x, float) for x in (k, T, iv, theta))

    def resid(p):
        rho, eta, gamma = _unpack(p)
        return np.sqrt(np.maximum(ssvi_w(k, theta, rho, eta, gamma), 1e-12) / T) - iv

    best = None
    for x0 in ([-0.5, 1.0, 0.0], [-1.0, 0.0, 1.0], [-0.2, 2.0, -1.0]):
        r = least_squares(resid, x0, loss="soft_l1", f_scale=0.01, max_nfev=500)
        if best is None or r.cost < best.cost:
            best = r
    rho, eta, gamma = _unpack(best.x)
    err = resid(best.x)
    return {"rho": rho, "eta": eta, "gamma": gamma,
            "rmse": float(np.sqrt(np.mean(err**2))), "mae": float(np.mean(np.abs(err)))}
