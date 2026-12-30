import numpy as np
import pytest

from smirkvol import black

pytestmark = pytest.mark.skipif(not black.HAVE_CPP, reason="C++ extension not built")


def _quotes(n=20_000, seed=1):
    rng = np.random.default_rng(seed)
    F = rng.uniform(15_000, 26_000, n)
    K = F * np.exp(rng.normal(0, 0.1, n))
    T = rng.integers(1, 400, n) / 365
    s = rng.uniform(0.05, 0.9, n)
    c = rng.random(n) < 0.5
    D = np.exp(-0.065 * T)
    return black.black76(F, K, T, s, c, D), F, K, T, c, D, s


def test_cpp_matches_numpy_solver():
    P, F, K, T, c, D, _ = _quotes()
    c = K >= F                # out of the money, as the surface uses them
    P = black.black76(F, K, T, _quotes()[-1], c, D)
    P[::37] = 0.0             # below intrinsic
    P[5::41] *= 1e6           # above the forward / strike bound
    T[7::53] = 0.0            # expired
    a = black.implied_vol_py(P, F, K, T, c, D)
    b = black.implied_vol_cpp(P, F, K, T, c, D)
    assert np.array_equal(np.isnan(a), np.isnan(b))
    assert np.nanmax(np.abs(a - b)) < 1e-10


def test_cpp_in_the_money_uses_parity():
    P, F, K, T, c, D, s = _quotes()
    intrinsic = np.where(c, np.maximum(F - K, 0), np.maximum(K - F, 0))
    itm = intrinsic > 0
    time_value = P / D - intrinsic
    iv = black.implied_vol_cpp(P, F, K, T, c, D)
    good = itm & (time_value > 0.5)       # half a rupee of time value: the vol is well determined
    assert good.sum() > 1000
    assert np.max(np.abs(iv[good] - s[good])) < 1e-6


def test_cpp_recovers_vol_and_broadcasts():
    iv = black.implied_vol_cpp(black.black76(20_000, [19_000, 20_000, 21_000], 30 / 365, 0.15, [False, True, True]),
                               20_000, [19_000, 20_000, 21_000], 30 / 365, [False, True, True])
    assert iv.shape == (3,)
    assert np.allclose(iv, 0.15, atol=1e-9)
    grid = black.implied_vol_cpp(np.full((2, 3), 300.0), 20_000, 20_000, 30 / 365, True)
    assert grid.shape == (2, 3)


def test_default_solver_is_cpp_unless_disabled(monkeypatch):
    P, F, K, T, c, D, _ = _quotes(200)
    monkeypatch.delenv("SMIRKVOL_PURE_PYTHON", raising=False)
    assert np.array_equal(black.implied_vol(P, F, K, T, c, D), black.implied_vol_cpp(P, F, K, T, c, D), equal_nan=True)
    monkeypatch.setenv("SMIRKVOL_PURE_PYTHON", "1")
    assert np.array_equal(black.implied_vol(P, F, K, T, c, D), black.implied_vol_py(P, F, K, T, c, D), equal_nan=True)
