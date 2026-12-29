"""Weekly at-the-money straddle held to expiry, and the 30-day variance risk premium.

The straddle study asks a simple question: did NIFTY's weekly options price in
more movement than the index then delivered? Each week the ATM call and put of
the next weekly expiry are sold at the close of the previous expiry day and held
to cash settlement at the index close on expiry. Positions never overlap.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Seller-side statutory charges on option premium (fractions). Sources: Finance Acts
# and NSE circulars. STT on the sale of options: 0.05% to Mar 2023, 0.0625% from
# 1 Apr 2023, 0.1% from 1 Oct 2024. NSE transaction charge on premium: 0.053% until
# 30 Sep 2024, 0.03503% from 1 Oct 2024. GST of 18% applies to exchange charges.
STT_SCHEDULE = [("2000-01-01", 0.0005), ("2023-04-01", 0.000625), ("2024-10-01", 0.001)]
EXCH_SCHEDULE = [("2000-01-01", 0.00053), ("2024-10-01", 0.0003503)]
GST = 0.18


def _rate(schedule, date: pd.Timestamp) -> float:
    r = schedule[0][1]
    for start, v in schedule:
        if date >= pd.Timestamp(start):
            r = v
    return r


def statutory_cost(date: pd.Timestamp) -> float:
    """Charges paid by the seller when the straddle is sold, as a fraction of premium."""
    exch = _rate(EXCH_SCHEDULE, date)
    return _rate(STT_SCHEDULE, date) + exch * (1 + GST)


def weekly_cycle(fo: pd.DataFrame, trading_days: pd.DatetimeIndex, min_gap: int = 3, max_gap: int = 10) -> pd.DataFrame:
    """(entry, expiry) pairs: enter at the close of one weekly expiry, exit at the next."""
    opts = fo[fo["kind"] != "FUT"]
    dte = (opts["expiry"] - opts["date"]).dt.days
    near = np.sort(opts.loc[dte.between(0, 8), "expiry"].unique())
    near = pd.DatetimeIndex(near)
    near = near[near.isin(trading_days)]
    rows = []
    for e0, e1 in zip(near[:-1], near[1:]):
        gap = (e1 - e0).days
        if min_gap <= gap <= max_gap:
            rows.append({"entry": e0, "expiry": e1, "dte": gap})
    return pd.DataFrame(rows)


def straddle_trades(fo: pd.DataFrame, slices: pd.DataFrame, spot: pd.Series,
                    min_contracts: int = 5) -> pd.DataFrame:
    """Short ATM straddle per weekly cycle, priced at NSE closing prices."""
    cyc = weekly_cycle(fo, spot.index)
    fwd = slices.set_index(["date", "expiry"])[["F", "atm_iv"]]
    opt = fo[fo["kind"] != "FUT"].set_index(["date", "expiry", "kind", "strike"]).sort_index()
    rows = []
    for _, c in cyc.iterrows():
        key = (c["entry"], c["expiry"])
        if key not in fwd.index or c["expiry"] not in spot.index:
            continue
        F, atm_iv = fwd.loc[key, "F"], fwd.loc[key, "atm_iv"]
        try:
            ce = opt.loc[(c["entry"], c["expiry"], "CE")]
            pe = opt.loc[(c["entry"], c["expiry"], "PE")]
        except KeyError:
            continue
        both = ce.join(pe, lsuffix="_c", rsuffix="_p", how="inner")
        both = both[(both["contracts_c"] >= min_contracts) & (both["contracts_p"] >= min_contracts)]
        if both.empty:
            continue
        K = both.index[np.argmin(np.abs(both.index.to_numpy() - F))]
        if abs(K / F - 1) > 0.01:
            continue
        call, put = both.loc[K, "close_c"], both.loc[K, "close_p"]
        S0, ST = spot.loc[c["entry"]], spot.loc[c["expiry"]]
        payoff = abs(ST - K)
        path = spot.loc[c["entry"]:c["expiry"]]
        r = np.log(path).diff().dropna()
        rows.append({"entry": c["entry"], "expiry": c["expiry"], "dte": c["dte"], "F": F, "K": K,
                     "call": call, "put": put, "premium": call + put, "S0": S0, "ST": ST, "payoff": payoff,
                     "atm_iv": atm_iv, "realized_vol": float(np.sqrt((r**2).sum() * 365 / c["dte"])),
                     "stat_cost": statutory_cost(c["entry"])})
    return pd.DataFrame(rows)


def straddle_pnl(trades: pd.DataFrame, slippage: float = 0.01) -> pd.DataFrame:
    """Short-straddle P&L. ``slippage`` is paid on the premium when selling, as a fraction."""
    t = trades.copy()
    t["cost"] = t["premium"] * (t["stat_cost"] + slippage)
    t["pnl_pts"] = t["premium"] - t["payoff"] - t["cost"]
    t["pnl_gross_pts"] = t["premium"] - t["payoff"]
    t["ret_premium"] = t["pnl_pts"] / t["premium"]          # per rupee of premium collected
    t["ret_notional"] = t["pnl_pts"] / t["S0"]              # per rupee of index notional
    t["ret_notional_gross"] = t["pnl_gross_pts"] / t["S0"]
    return t


def forward_realized_variance(spot: pd.Series, horizon_days: int = 30) -> pd.Series:
    """Annualised realised variance of daily log returns over the next ``horizon_days`` calendar days."""
    r2 = np.log(spot).diff() ** 2
    out = {}
    idx = spot.index
    for d in idx:
        end = d + pd.Timedelta(days=horizon_days)
        if end > idx[-1]:
            break
        out[d] = r2[(idx > d) & (idx <= end)].sum() * 365 / horizon_days
    return pd.Series(out)


DELTA_LEGS = (("10-delta put", "PE", -0.10), ("25-delta put", "PE", -0.25),
              ("25-delta call", "CE", 0.25), ("10-delta call", "CE", 0.10))


def weekly_wing_trades(quotes: pd.DataFrame, cycles: pd.DataFrame, spot: pd.Series,
                       legs=DELTA_LEGS, tol: float = 0.05) -> pd.DataFrame:
    """Sell one out-of-the-money option per leg each week, chosen by Black-76 delta.

    ``quotes`` are the cleaned quotes from the surface build (traded, at least
    5 contracts, static-arbitrage free), so every option used actually traded.
    """
    from .black import black76_delta

    q = quotes.merge(cycles.rename(columns={"entry": "date"})[["date", "expiry"]], on=["date", "expiry"])
    q = q.assign(delta=black76_delta(q["F"], q["strike"], q["T"], q["iv"], q["kind"] == "CE"))
    rows = []
    for (d, e), g in q.groupby(["date", "expiry"]):
        if e not in spot.index:
            continue
        ST = spot.loc[e]
        for name, kind, target in legs:
            h = g[g["kind"] == kind]
            if h.empty:
                continue
            r = h.loc[(h["delta"] - target).abs().idxmin()]
            if abs(r["delta"] - target) > tol:
                continue
            pay = max(ST - r["strike"], 0.0) if kind == "CE" else max(r["strike"] - ST, 0.0)
            rows.append({"entry": d, "expiry": e, "leg": name, "strike": r["strike"], "F": r["F"],
                         "moneyness": r["strike"] / r["F"], "delta": r["delta"], "iv": r["iv"],
                         "premium": r["close"], "payoff": pay, "S0": spot.loc[d], "dte": int(r["dte"]),
                         "stat_cost": statutory_cost(d)})
    return pd.DataFrame(rows)
