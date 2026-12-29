import numpy as np
import pandas as pd

from smirkvol.black import black76
from smirkvol.forward import implied_forward, parity_pairs


def chain(F, T, D, sig=0.15):
    K = np.arange(F * 0.9 // 50 * 50, F * 1.1, 50.0)
    rows = []
    for kind, call in (("CE", True), ("PE", False)):
        p = black76(F, K, T, sig, call, D)
        rows += [{"strike": k, "kind": kind, "close": v, "contracts": 100} for k, v in zip(K, p)]
    return pd.DataFrame(rows)


def test_forward_and_discount_from_parity():
    F, T = 24137.0, 0.25
    D = np.exp(-0.07 * T)
    pairs = parity_pairs(chain(F, T, D))
    est = implied_forward(pairs, T, F_guess=24000.0)
    assert abs(est["F"] - F) < 1e-6 and abs(est["D"] - D) < 1e-9


def test_forward_with_fixed_rate_is_robust_to_one_bad_quote():
    F, T = 24137.0, 7 / 365
    D = np.exp(-0.065 * T)
    c = chain(F, T, D)
    c.loc[(c["kind"] == "CE") & (c["strike"] == 24200), "close"] += 25  # stale quote
    est = implied_forward(parity_pairs(c), T, F_guess=24100.0, rate=0.065)
    assert abs(est["F"] - F) < 3
