import numpy as np

from smirkvol.ssvi import _unpack, fit_ssvi, ssvi_w
from smirkvol.svi import butterfly_g


def _derivs(k, theta, rho, eta, gamma, h=1e-4):
    w = ssvi_w(k, theta, rho, eta, gamma)
    wp = ssvi_w(k + h, theta, rho, eta, gamma)
    wm = ssvi_w(k - h, theta, rho, eta, gamma)
    return w, (wp - wm) / (2 * h), (wp - 2 * w + wm) / h**2


def test_parametrisation_is_arbitrage_free():
    rng = np.random.default_rng(0)
    k = np.linspace(-1.0, 1.0, 401)
    thetas = np.array([0.0005, 0.002, 0.01, 0.04, 0.1])
    for _ in range(25):
        rho, eta, gamma = _unpack(rng.normal(0, 2, 3))
        assert eta * (1 + abs(rho)) <= 2 + 1e-12 and 0 < gamma <= 0.5
        prev = None
        for th in thetas:
            w, w1, w2 = _derivs(k, th, rho, eta, gamma)
            assert np.min(butterfly_g(k, w, w1, w2)) > -1e-6
            if prev is not None:
                assert np.all(w >= prev - 1e-12)   # no calendar arbitrage when theta rises
            prev = w


def test_fit_recovers_surface():
    T = np.repeat([7, 30, 90], 30) / 365
    theta = 0.14**2 * T
    k = np.tile(np.linspace(-0.12, 0.08, 30), 3)
    rho, eta, gamma = -0.6, 0.9, 0.35
    iv = np.sqrt(ssvi_w(k, theta, rho, eta, gamma) / T)
    fit = fit_ssvi(k, T, iv, theta)
    assert fit["rmse"] < 1e-4 and abs(fit["rho"] - rho) < 0.02
