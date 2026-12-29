import numpy as np

from smirkvol.svi import butterfly_violation, calendar_violation, fit_svi, svi_w


def test_fit_recovers_known_smile():
    T = 30 / 365
    p = dict(a=0.0008, b=0.012, rho=-0.55, m=0.01, s=0.05)
    k = np.linspace(-0.15, 0.08, 40)
    iv = np.sqrt(svi_w(k, **p) / T)
    fit = fit_svi(k, iv, T)
    assert fit["rmse"] < 1e-4
    assert np.allclose(np.sqrt(svi_w(k, *(fit[x] for x in "a b rho m s".split())) / T), iv, atol=2e-4)


def test_butterfly_check_flags_known_arbitrage():
    # Axel Vogt's example (Gatheral and Jacquier 2014): raw SVI with butterfly arbitrage
    bad = dict(a=-0.0410, b=0.1331, rho=0.3060, m=0.3586, s=0.4153)
    good = dict(a=0.04, b=0.1, rho=-0.5, m=0.0, s=0.2)
    k = np.linspace(-1.5, 1.5, 301)
    assert butterfly_violation(bad, k) < -1e-3
    assert butterfly_violation(good, k) == 0.0


def test_calendar_check():
    short = dict(a=0.01, b=0.1, rho=-0.5, m=0.0, s=0.1)
    longer = dict(short, a=0.02)
    k = np.linspace(-0.3, 0.3, 61)
    assert calendar_violation(short, longer, k) == 0.0
    assert calendar_violation(longer, short, k) > 0
