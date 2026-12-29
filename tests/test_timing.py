import numpy as np
import pandas as pd

from smirkvol.timing import expanding_rank, signal_mask


def test_rank_uses_only_earlier_days():
    s = pd.Series(np.arange(300, dtype=float), index=pd.bdate_range("2020-01-01", periods=300))
    r = expanding_rank(s, min_obs=250)
    assert r.iloc[:250].isna().all()
    assert r.iloc[250] == 1.0                     # rising series: every earlier day is at or below today
    # changing a later value never changes an earlier rank
    s2 = s.copy()
    s2.iloc[-1] = -1e9
    assert np.allclose(expanding_rank(s2, 250).iloc[250:-1], r.iloc[250:-1], equal_nan=True)


def test_rank_of_a_high_value_is_near_one():
    rng = np.random.default_rng(0)
    s = pd.Series(rng.normal(size=400), index=pd.bdate_range("2020-01-01", periods=400))
    s.iloc[-1] = 10.0
    assert expanding_rank(s, 250).iloc[-1] == 1.0  # every earlier day is below it


def test_signal_mask_requires_every_signal():
    d = pd.bdate_range("2021-01-01", periods=3)
    ranks = {"a": pd.Series([0.9, 0.9, 0.1], index=d), "b": pd.Series([0.9, 0.1, 0.9], index=d)}
    entries = pd.Series(d)
    assert list(signal_mask(entries, ranks, ("a",), 0.67)) == [True, True, False]
    assert list(signal_mask(entries, ranks, ("a", "b"), 0.67)) == [True, False, False]
