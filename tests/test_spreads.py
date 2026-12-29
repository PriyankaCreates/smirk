import numpy as np
import pandas as pd

from smirkvol.spreads import Slippage, SpreadSpec, mark_to_market, settle, simulate


def one_trade(ST, short_px=12.0, long_px=4.0, short_k=21500.0, long_k=21100.0, S0=22000.0):
    spreads = pd.DataFrame({"entry": [pd.Timestamp("2025-01-02")], "expiry": [pd.Timestamp("2025-01-09")],
                            "F": [S0], "short_k": [short_k], "short_px": [short_px], "short_delta": [-0.1],
                            "short_iv": [0.15], "long_k": [long_k], "long_px": [long_px]})
    spot = pd.Series([S0, ST], index=[pd.Timestamp("2025-01-02"), pd.Timestamp("2025-01-09")])
    return settle(spreads, spot, Slippage(0.0, 0.0)).iloc[0]


def test_expires_worthless_keeps_credit_less_costs():
    t = one_trade(ST=22500.0)
    assert t["payout"] == 0 and t["stt_exercise"] == 0
    assert 7.9 < t["pnl"] < 8.0                       # 8 points of credit, a few paise of charges


def test_loss_is_capped_at_width_minus_credit():
    t = one_trade(ST=18000.0)                          # far below both strikes
    assert np.isclose(t["payout"], 400.0)
    assert t["pnl"] < 0 and np.isclose(t["ret_margin"], -1.0, atol=0.03)   # STT on the exercised long put is the only extra
    assert t["max_loss"] > 0


def test_slippage_reduces_credit_on_both_legs():
    spreads = pd.DataFrame({"entry": [pd.Timestamp("2025-01-02")], "expiry": [pd.Timestamp("2025-01-09")], "F": [22000.0],
                            "short_k": [21500.0], "short_px": [12.0], "short_delta": [-0.1], "short_iv": [0.15],
                            "long_k": [21100.0], "long_px": [4.0]})
    spot = pd.Series([22000.0, 22500.0], index=[pd.Timestamp("2025-01-02"), pd.Timestamp("2025-01-09")])
    a = settle(spreads, spot, Slippage(0.0, 0.0)).iloc[0]
    b = settle(spreads, spot, Slippage(0.10, 0.03)).iloc[0]
    assert np.isclose(a["credit"] - b["credit"], 0.36 + 0.12)


def test_account_never_risks_more_than_its_fraction():
    trades = pd.DataFrame({"entry": pd.date_range("2025-01-02", periods=3, freq="7D"),
                           "expiry": pd.date_range("2025-01-09", periods=3, freq="7D"),
                           "max_loss": [100.0, 100.0, 100.0], "pnl": [-100.0, 5.0, 5.0]})
    acct = simulate(trades, risk_frac=0.2, capital=1_000_000)
    assert np.isclose(acct["equity"].iloc[0], 800_000 - 2 * 20 * 1.18)


def test_mark_to_market_uses_only_dates_before_expiry():
    rows = []
    for d, s, l in (("2025-01-02", 12, 4), ("2025-01-03", 30, 9), ("2025-01-09", 0.05, 0.05)):
        rows += [{"date": pd.Timestamp(d), "expiry": pd.Timestamp("2025-01-09"), "strike": 21500.0, "kind": "PE", "close": s},
                 {"date": pd.Timestamp(d), "expiry": pd.Timestamp("2025-01-09"), "strike": 21100.0, "kind": "PE", "close": l}]
    tr = pd.Series({"entry": pd.Timestamp("2025-01-02"), "expiry": pd.Timestamp("2025-01-09"), "short_k": 21500.0,
                    "long_k": 21100.0, "short_px": 12.0, "long_px": 4.0})
    m = mark_to_market(pd.DataFrame(rows), tr)
    assert list(m.index) == [pd.Timestamp("2025-01-02"), pd.Timestamp("2025-01-03")]
    assert np.isclose(m["mtm_pnl"].min(), 8 - 21)
