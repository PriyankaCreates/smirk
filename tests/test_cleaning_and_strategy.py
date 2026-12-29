import numpy as np
import pandas as pd

from smirkvol.black import black76
from smirkvol.stats import newey_west_se
from smirkvol.strategies import statutory_cost, straddle_pnl
from smirkvol.surface import remove_static_arbitrage


def test_static_arbitrage_cleaning_removes_bad_quote_only():
    F, T, D = 22000.0, 14 / 365, 1.0
    K = np.arange(21000, 23050, 100.0)
    kind = np.where(K < F, "PE", "CE")
    px = np.where(K < F, black76(F, K, T, 0.15, False), black76(F, K, T, 0.15, True))
    q = pd.DataFrame({"strike": K, "kind": kind, "close": px, "contracts": 500})
    clean, n = remove_static_arbitrage(q, F, D)
    assert n == 0 and len(clean) == len(q)
    i = q.index[q["strike"] == 22500][0]
    q.loc[i, "close"] += 30          # breaks convexity
    q.loc[i, "contracts"] = 3        # and it is the thinnest quote
    clean, n = remove_static_arbitrage(q, F, D)
    assert n == 1 and 22500 not in clean["strike"].to_numpy()


def test_statutory_cost_schedule():
    assert np.isclose(statutory_cost(pd.Timestamp("2022-01-03")), 0.0005 + 0.00053 * 1.18)
    assert np.isclose(statutory_cost(pd.Timestamp("2024-10-03")), 0.001 + 0.0003503 * 1.18)


def test_straddle_pnl_arithmetic():
    t = pd.DataFrame({"premium": [200.0], "payoff": [150.0], "S0": [20000.0], "stat_cost": [0.001]})
    out = straddle_pnl(t, slippage=0.01).iloc[0]
    assert np.isclose(out["pnl_pts"], 200 - 150 - 200 * 0.011)
    assert np.isclose(out["ret_notional"], out["pnl_pts"] / 20000)


def test_newey_west_matches_iid_se_without_autocorrelation():
    x = np.random.default_rng(1).normal(size=20000)
    assert abs(newey_west_se(x, 0) - x.std() / np.sqrt(len(x))) < 1e-4
