import numpy as np

from smirkvol.black import black76
from smirkvol.vix import interpolate_30d, model_free_variance


def test_model_free_variance_recovers_flat_vol():
    F, T, D, sig = 22000.0, 30 / 365, np.exp(-0.065 * 30 / 365), 0.18
    K = np.arange(12000, 34000, 50.0)
    otm = np.where(K < F, black76(F, K, T, sig, False, D), black76(F, K, T, sig, True, D))
    v = model_free_variance(K, otm, F, T, D)
    assert abs(np.sqrt(v) - sig) < 0.002


def test_interpolation_hits_endpoints():
    assert np.isclose(interpolate_30d(30, 0.04, 58, 0.09), 0.04)
    assert np.isclose(interpolate_30d(2, 0.09, 30, 0.04), 0.04)
