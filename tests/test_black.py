import numpy as np

from smirkvol.black import black76, implied_vol


def test_iv_round_trip():
    F, T, D = 22000.0, 30 / 365, np.exp(-0.065 * 30 / 365)
    K = np.array([19000, 21000, 22000, 23000, 25000], float)
    sig = np.array([0.30, 0.20, 0.15, 0.13, 0.16])
    for is_call in (True, False):
        p = black76(F, K, T, sig, is_call, D)
        assert np.allclose(implied_vol(p, F, K, T, is_call, D), sig, atol=1e-8)


def test_put_call_parity():
    F, K, T, D = 100.0, 95.0, 0.5, 0.97
    c = black76(F, K, T, 0.2, True, D)
    p = black76(F, K, T, 0.2, False, D)
    assert np.isclose(c - p, D * (F - K))


def test_iv_nan_outside_bounds():
    # below intrinsic value, and above the forward bound
    assert np.isnan(implied_vol(4.0, 105.0, 100.0, 0.1, True))
    assert np.isnan(implied_vol(120.0, 105.0, 100.0, 0.1, True))
