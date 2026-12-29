"""Defined-risk short put spreads on NIFTY options, with Indian costs and margin-based returns.

Each cycle, at the close of one expiry day, sell a put chosen by Black-76 delta
and buy a further out-of-the-money put a fixed distance below it, then hold both
to cash settlement at the index close on the next expiry. Every input is known
at the entry close; nothing from later dates is used to pick strikes.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .black import black76_delta
from .strategies import EXCH_SCHEDULE, GST, STT_SCHEDULE, _rate

STT_EXERCISE = 0.00125      # on the intrinsic value of a long option exercised at expiry
STAMP_BUY = 0.00003         # stamp duty on the buy side of an options trade, on premium
SEBI_FEE = 0.000001         # 10 rupees per crore of turnover
BROKERAGE_PER_ORDER = 20.0  # rupees, flat-fee discount broker


@dataclass(frozen=True)
class SpreadSpec:
    short_delta: float = -0.10     # delta of the put sold
    width: float = 0.02            # long put strike sits this fraction of the forward below the short strike
    min_contracts: int = 5         # both legs must have traded at least this many contracts at entry


@dataclass(frozen=True)
class Slippage:
    """Half the bid-ask spread paid on each leg: max(floor points, fraction of price)."""
    floor_pts: float = 0.10
    frac: float = 0.03

    def cost(self, price):
        return np.maximum(self.floor_pts, self.frac * np.asarray(price, float))


def monthly_cycle(fo: pd.DataFrame, trading_days: pd.DatetimeIndex, min_gap: int = 20, max_gap: int = 45) -> pd.DataFrame:
    """(entry, expiry) pairs from one monthly expiry (futures expiry) to the next."""
    exp = pd.DatetimeIndex(np.sort(fo.loc[fo["kind"] == "FUT", "expiry"].unique()))
    exp = exp[exp.isin(trading_days)]
    rows = [{"entry": a, "expiry": b, "dte": (b - a).days} for a, b in zip(exp[:-1], exp[1:])
            if min_gap <= (b - a).days <= max_gap]
    return pd.DataFrame(rows)


def select_spreads(fo: pd.DataFrame, quotes: pd.DataFrame, cycles: pd.DataFrame, spec: SpreadSpec,
                   tol: float = 0.06, force: bool = False) -> pd.DataFrame:
    """Pick both legs for every cycle using entry-day data only.

    The short put comes from the cleaned surface quotes (traded, arbitrage
    free) as the strike whose delta is closest to ``spec.short_delta``. The
    long put is the traded strike closest to short strike minus width x forward.

    With ``force`` the delta tolerance is dropped and an untraded long strike
    may be used at NSE's settlement (theoretical) price. That is for checking
    what skipping weeks with no suitable strikes does to the result.
    """
    q = quotes.merge(cycles[["entry", "expiry"]].rename(columns={"entry": "date"}), on=["date", "expiry"])
    q = q[q["kind"] == "PE"]
    q = q.assign(delta=black76_delta(q["F"], q["strike"], q["T"], q["iv"], False))
    raw = fo[fo["kind"] == "PE"].copy()
    traded = (raw["contracts"] >= spec.min_contracts) & (raw["close"] > 0)
    if force:
        raw["close"] = raw["close"].where(traded, raw["settle"])
        raw = raw[raw["close"] > 0]
    else:
        raw = raw[traded]
    raw = raw.set_index(["date", "expiry"]).sort_index()
    rows = []
    for (d, e), g in q.groupby(["date", "expiry"]):
        s = g.loc[(g["delta"] - spec.short_delta).abs().idxmin()]
        if abs(s["delta"] - spec.short_delta) > tol and not force:
            continue
        try:
            cand = raw.loc[(d, e)]
        except KeyError:
            continue
        target = s["strike"] - spec.width * s["F"]
        cand = cand[cand["strike"] < s["strike"]]
        if cand.empty:
            continue
        lg = cand.iloc[np.argmin(np.abs(cand["strike"].to_numpy() - target))]
        if abs(lg["strike"] - target) > 0.5 * spec.width * s["F"] and not force:
            continue
        rows.append({"entry": d, "expiry": e, "F": s["F"], "short_k": s["strike"], "short_px": s["close"],
                     "short_delta": s["delta"], "short_iv": s["iv"], "long_k": lg["strike"], "long_px": lg["close"]})
    return pd.DataFrame(rows)


def settle(spreads: pd.DataFrame, spot: pd.Series, slip: Slippage = Slippage()) -> pd.DataFrame:
    """Per-unit (one index unit) P&L of each spread after statutory costs and slippage, in index points."""
    t = spreads[spreads["expiry"].isin(spot.index) & spreads["entry"].isin(spot.index)].copy()
    t["S0"] = spot.reindex(t["entry"]).to_numpy()
    t["ST"] = spot.reindex(t["expiry"]).to_numpy()
    sl_s, sl_l = slip.cost(t["short_px"]), slip.cost(t["long_px"])
    t["credit"] = (t["short_px"] - sl_s) - (t["long_px"] + sl_l)          # what actually reaches the account
    stt = np.array([_rate(STT_SCHEDULE, d) for d in t["entry"]])
    exch = np.array([_rate(EXCH_SCHEDULE, d) for d in t["entry"]])
    turnover = t["short_px"] + t["long_px"]
    t["stat_cost"] = (stt * t["short_px"] + (exch + SEBI_FEE) * (1 + GST) * turnover + STAMP_BUY * t["long_px"])
    t["width_pts"] = t["short_k"] - t["long_k"]
    short_pay = np.maximum(t["short_k"] - t["ST"], 0)
    long_pay = np.maximum(t["long_k"] - t["ST"], 0)
    t["payout"] = short_pay - long_pay
    t["stt_exercise"] = STT_EXERCISE * long_pay                           # paid on the long put if it ends in the money
    t["max_loss"] = t["width_pts"] - t["credit"] + t["stat_cost"]          # margin blocked for a hedged spread
    t["pnl"] = t["credit"] - t["stat_cost"] - t["payout"] - t["stt_exercise"]
    t["ret_margin"] = t["pnl"] / t["max_loss"]
    t["slippage"] = sl_s + sl_l
    return t[t["max_loss"] > 0].reset_index(drop=True)


def simulate(trades: pd.DataFrame, risk_frac: float, capital: float = 1_000_000.0) -> pd.DataFrame:
    """Compounding account that blocks ``risk_frac`` of equity as spread margin each cycle.

    Quantity is fractional (no lot rounding); brokerage is 20 rupees per order
    plus GST on the two opening orders. Cash-settled expiry needs no closing order.
    """
    eq = capital
    rows = []
    for _, t in trades.sort_values("entry").iterrows():
        qty = risk_frac * eq / t["max_loss"]
        pnl = qty * t["pnl"] - 2 * BROKERAGE_PER_ORDER * (1 + GST)
        eq = max(eq + pnl, 0.0)
        rows.append({"entry": t["entry"], "expiry": t["expiry"], "qty": qty, "pnl": pnl, "equity": eq})
        if eq <= 0:
            break
    return pd.DataFrame(rows)


def perf(equity: pd.Series, dates: pd.Series, start_value: float) -> dict:
    """CAGR, annualised vol and Sharpe (zero rate), max drawdown from an equity path."""
    e = pd.Series(np.r_[start_value, equity.to_numpy()])
    r = e.pct_change().dropna()
    years = (pd.Timestamp(dates.iloc[-1]) - pd.Timestamp(dates.iloc[0])).days / 365.25
    per_year = len(r) / years if years > 0 else np.nan
    cagr = (e.iloc[-1] / e.iloc[0]) ** (1 / years) - 1 if years > 0 and e.iloc[-1] > 0 else -1.0
    dd = e / e.cummax() - 1
    return {"CAGR %": 100 * cagr, "vol %": 100 * r.std(ddof=1) * np.sqrt(per_year),
            "Sharpe": r.mean() / r.std(ddof=1) * np.sqrt(per_year) if r.std() > 0 else np.nan,
            "max drawdown %": 100 * dd.min(), "worst period %": 100 * r.min(), "periods": len(r)}


def mark_to_market(fo: pd.DataFrame, trade: pd.Series) -> pd.DataFrame:
    """Daily closing value of the open spread (per unit), from entry to expiry.

    Holding to expiry hides what the position showed in between; this is the
    loss an account would have marked (and margined) on each close.
    """
    legs = fo[(fo["kind"] == "PE") & (fo["expiry"] == trade["expiry"]) & fo["strike"].isin([trade["short_k"], trade["long_k"]])
              & (fo["date"] >= trade["entry"]) & (fo["date"] < trade["expiry"])]
    px = legs.pivot_table(index="date", columns="strike", values="close")
    if trade["short_k"] not in px or trade["long_k"] not in px:
        return pd.DataFrame()
    value = px[trade["short_k"]] - px[trade["long_k"]]          # cost to buy the spread back
    entry_val = trade["short_px"] - trade["long_px"]
    return pd.DataFrame({"spread_value": value, "mtm_pnl": entry_val - value})
