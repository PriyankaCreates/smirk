"""One trading day: forwards, implied vols, cleaning, SVI slices, SSVI surface and summary numbers."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .black import black76_delta, implied_vol
from .forward import implied_forward, parity_pairs
from .ssvi import fit_ssvi, ssvi_w
from .svi import butterfly_violation, calendar_violation, fit_svi, svi_w
from .vix import interpolate_30d, model_free_variance, otm_strip

RATE = 0.065          # flat INR rate for discounting; IVs are insensitive to it at these maturities
MIN_DAYS, MAX_DAYS = 2, 400
MIN_PRICE = 0.5       # rupees; ten ticks
MIN_CONTRACTS = 5
MIN_DELTA = 0.02


def forward_curve(day: pd.DataFrame, spot: float):
    """Forward as a function of days to expiry, from spot and the futures closes.

    ln F is linear in T between futures expiries; beyond the last futures the
    carry of that contract is extrapolated. Used only where put-call parity
    has too few traded pairs.
    """
    fut = day[(day["kind"] == "FUT") & (day["dte"] >= 1)].sort_values("dte")
    if not np.isfinite(spot):
        return None
    t = np.r_[0.0, fut["dte"].to_numpy(float)]
    lf = np.r_[np.log(spot), np.log(fut["close"].to_numpy(float))]

    def f(dte: float) -> float:
        if len(t) == 1:
            return spot
        if dte <= t[-1]:
            return float(np.exp(np.interp(dte, t, lf)))
        return float(np.exp(lf[0] + (lf[-1] - lf[0]) * dte / t[-1]))
    return f


def remove_static_arbitrage(q: pd.DataFrame, F: float, D: float, tick_tol: float = 0.25,
                            rel_tol: float = 0.005) -> tuple[pd.DataFrame, int]:
    """Drop quotes until undiscounted call prices are decreasing and convex in strike.

    OTM puts are mapped to calls by parity. Prices are quoted in 0.05 rupee
    ticks, so a violation must exceed ``tick_tol`` rupees plus ``rel_tol`` of the
    price to count. Among the quotes involved in a violation, the least traded
    one is removed first, then the check is repeated.
    """
    q = q.sort_values("strike").copy()
    q["c"] = np.where(q["kind"] == "CE", q["close"], q["close"] + D * (F - q["strike"])) / D
    removed = 0
    while len(q) >= 3:
        K, c = q["strike"].to_numpy(float), q["c"].to_numpy(float)
        tol = tick_tol + rel_tol * q["close"].to_numpy(float)
        dK = np.diff(K)
        dc = np.diff(c)
        seg_tol = np.maximum(tol[:-1], tol[1:])
        bad_mono = np.where((dc > seg_tol) | (-dc > dK + seg_tol))[0]
        lam = (K[2:] - K[1:-1]) / (K[2:] - K[:-2])
        fly = lam * c[:-2] + (1 - lam) * c[2:] - c[1:-1]
        bad_conv = np.where(fly < -tol[1:-1])[0]
        if len(bad_mono) == 0 and len(bad_conv) == 0:
            break
        cand = set()
        for i in bad_mono:
            cand.update([i, i + 1])
        for i in bad_conv:
            cand.update([i, i + 1, i + 2])
        drop = q.iloc[sorted(cand)]["contracts"].idxmin()
        q = q.drop(index=drop)
        removed += 1
    return q.drop(columns="c"), removed


def build_day(day: pd.DataFrame, spot: float, kgrid_n: int = 81) -> dict:
    """Build the surface for one day. ``day`` holds one trading day of one underlying, as returned by
    :func:`smirkvol.fetch_bhavcopy` (options and futures rows), and ``spot`` is that day's index close."""
    date = day["date"].iloc[0]
    day = day.copy()
    day["dte"] = (day["expiry"] - date).dt.days
    fcurve = forward_curve(day, spot)
    opts = day[(day["kind"] != "FUT") & day["dte"].between(MIN_DAYS, MAX_DAYS)]
    slices, quotes = [], []
    for expiry, g in opts.groupby("expiry"):
        dte = int(g["dte"].iloc[0])
        T = dte / 365
        F_guess = fcurve(dte) if fcurve is not None else np.nan
        fut = day[(day["kind"] == "FUT") & (day["expiry"] == expiry)]
        if not fut.empty:
            F_guess = float(fut["close"].iloc[0])
        if not np.isfinite(F_guess):
            continue
        fw = implied_forward(parity_pairs(g), T, F_guess, rate=RATE)
        F, D = fw["F"], np.exp(-RATE * T)
        src = "parity"
        if not np.isfinite(F) or fw["n_pairs"] < 3:
            F, src = F_guess, ("futures" if not fut.empty else "curve")
        tr = g[(g["contracts"] >= MIN_CONTRACTS) & (g["close"] >= MIN_PRICE)]
        otm = tr[((tr["kind"] == "PE") & (tr["strike"] < F)) | ((tr["kind"] == "CE") & (tr["strike"] >= F))]
        n_raw = len(otm)
        if n_raw < 3:
            continue
        otm, n_arb = remove_static_arbitrage(otm, F, D)
        iv = implied_vol(otm["close"].to_numpy(), F, otm["strike"].to_numpy(), T, (otm["kind"] == "CE").to_numpy(), D)
        otm = otm.assign(iv=iv, k=np.log(otm["strike"] / F)).dropna(subset=["iv"])
        delta = black76_delta(F, otm["strike"], T, otm["iv"], otm["kind"] == "CE")
        otm = otm[np.abs(delta) >= MIN_DELTA]
        row = {"date": date, "expiry": expiry, "dte": dte, "T": T, "F": F, "D": D, "fwd_source": src,
               "fut_close": float(fut["close"].iloc[0]) if not fut.empty else np.nan,
               "n_pairs": fw["n_pairs"], "n_raw": n_raw, "n_arb_removed": n_arb, "n": len(otm),
               "monthly": not fut.empty,
               "kmin": float(otm["k"].min()) if len(otm) else np.nan,
               "kmax": float(otm["k"].max()) if len(otm) else np.nan}
        # model-free variance from the same cleaned strip
        strip = otm_strip(otm, F)
        row["mfiv_var"] = model_free_variance(strip["strike"], strip["price"], F, T, D) if len(strip) >= 5 else np.nan
        both_sides = (otm["k"] < 0).sum() >= 2 and (otm["k"] > 0).sum() >= 2
        if len(otm) >= 6 and both_sides:
            p = fit_svi(otm["k"].to_numpy(), otm["iv"].to_numpy(), T)
            row.update({f"svi_{x}": p[x] for x in ("a", "b", "rho", "m", "s")})
            row.update(svi_rmse=p["rmse"], svi_ok=p["ok"])
            kg = np.linspace(otm["k"].min(), otm["k"].max(), kgrid_n)
            row["svi_butterfly"] = butterfly_violation(p, kg)
            row["atm_iv"] = float(np.sqrt(max(svi_w(0.0, p["a"], p["b"], p["rho"], p["m"], p["s"]), 0) / T))
        slices.append(row)
        quotes.append(otm.assign(date=date, dte=dte, T=T, F=F)[["date", "expiry", "dte", "T", "F", "strike", "kind", "close", "contracts", "k", "iv"]])
    sl = pd.DataFrame(slices)
    qt = pd.concat(quotes, ignore_index=True) if quotes else pd.DataFrame()
    if sl.empty or "svi_a" not in sl:
        return {"slices": sl, "quotes": qt, "day": {"date": date}}
    fitted = sl.dropna(subset=["svi_a"]).sort_values("dte").reset_index(drop=True)
    # calendar arbitrage between consecutive fitted slices, on their common strike range
    cal = []
    for i in range(len(fitted) - 1):
        s1, s2 = fitted.iloc[i], fitted.iloc[i + 1]
        q1 = qt[qt["expiry"] == s1["expiry"]]["k"]
        q2 = qt[qt["expiry"] == s2["expiry"]]["k"]
        lo, hi = max(q1.min(), q2.min()), min(q1.max(), q2.max())
        if hi > lo:
            kg = np.linspace(lo, hi, kgrid_n)
            ps = {x: s1[f"svi_{x}"] for x in ("a", "b", "rho", "m", "s")}
            pl = {x: s2[f"svi_{x}"] for x in ("a", "b", "rho", "m", "s")}
            cal.append(calendar_violation(ps, pl, kg))
        else:
            cal.append(np.nan)
    fitted["cal_violation_next"] = cal + [np.nan]
    sl = sl.merge(fitted[["expiry", "cal_violation_next"]], on="expiry", how="left")
    summary = {"date": date, "spot": spot, "n_slices": len(sl), "n_fitted": len(fitted),
               "n_quotes": int(sl["n"].sum()), "n_arb_removed": int(sl["n_arb_removed"].sum()),
               "n_raw": int(sl["n_raw"].sum()),
               "svi_rmse_median": float(fitted["svi_rmse"].median()),
               "butterfly_slices": int((fitted["svi_butterfly"] < -1e-6).sum()),
               "calendar_pairs": int((fitted["cal_violation_next"] > 1e-6).sum())}
    # SSVI on all quotes of fitted slices, theta from SVI ATM total variance made monotone in T
    th = (fitted["atm_iv"] ** 2 * fitted["T"]).to_numpy()
    th = np.maximum.accumulate(th)
    fitted["theta"] = th
    qf = qt.merge(fitted[["expiry", "theta"]], on="expiry")
    if len(fitted) >= 2 and len(qf) >= 20:
        ss = fit_ssvi(qf["k"], qf["T"], qf["iv"], qf["theta"])
        svi_err = []
        for _, s in fitted.iterrows():
            qq = qf[qf["expiry"] == s["expiry"]]
            w = svi_w(qq["k"], s["svi_a"], s["svi_b"], s["svi_rho"], s["svi_m"], s["svi_s"])
            svi_err.append(np.sqrt(np.maximum(w, 1e-12) / s["T"]) - qq["iv"])
        e = np.concatenate(svi_err)
        summary.update(ssvi_rho=ss["rho"], ssvi_eta=ss["eta"], ssvi_gamma=ss["gamma"], ssvi_rmse=ss["rmse"],
                       svi_rmse_pooled=float(np.sqrt(np.mean(e**2))))
    summary.update(term_and_skew(fitted))
    summary.update(vix_replica(sl))
    return {"slices": sl, "quotes": qt, "day": summary}


def _w_at(fitted: pd.DataFrame, k: float, dte: float, pad: float = 0.005) -> float:
    """Total variance at log-moneyness k and maturity dte (days), linear in T between SVI slices.

    Only slices whose traded strikes reach k are used, so the number is an
    interpolation of fitted smiles, never an SVI extrapolation into the wings.
    """
    fitted = fitted[(fitted["kmin"] <= k + pad) & (fitted["kmax"] >= k - pad)]
    if len(fitted) < 2:
        return np.nan
    T = fitted["T"].to_numpy()
    w = np.array([svi_w(k, r["svi_a"], r["svi_b"], r["svi_rho"], r["svi_m"], r["svi_s"]) for _, r in fitted.iterrows()])
    t = dte / 365
    if t < T.min() or t > T.max():
        return np.nan
    return float(np.interp(t, T, w))


def term_and_skew(fitted: pd.DataFrame) -> dict:
    out = {}
    for d in (7, 30, 90):
        w = _w_at(fitted, 0.0, d)
        out[f"atm_iv_{d}d"] = np.sqrt(w / (d / 365)) if np.isfinite(w) and w > 0 else np.nan
    for lab, m in (("90", 0.9), ("95", 0.95), ("105", 1.05), ("110", 1.1)):
        w = _w_at(fitted, np.log(m), 30)
        out[f"iv30_{lab}"] = np.sqrt(w / (30 / 365)) if np.isfinite(w) and w > 0 else np.nan
    # ATM smile slope d(sigma)/dk at 30 days, for the sticky-strike test
    wl, wh = _w_at(fitted, -0.01, 30), _w_at(fitted, 0.01, 30)
    t = 30 / 365
    out["atm_slope30"] = (np.sqrt(wh / t) - np.sqrt(wl / t)) / 0.02 if np.isfinite(wl) and np.isfinite(wh) and min(wl, wh) > 0 else np.nan
    out["skew30_90_110"] = out["iv30_90"] - out["iv30_110"]
    out["skew30_95_105"] = out["iv30_95"] - out["iv30_105"]
    return out


def vix_replica(sl: pd.DataFrame, roll_days: int = 3) -> dict:
    """30-day model-free vol from the two nearest monthly expiries (India VIX style)."""
    m = sl[sl["monthly"] & (sl["dte"] > roll_days)].dropna(subset=["mfiv_var"]).sort_values("dte")
    m = m[m["mfiv_var"] > 0]
    if len(m) < 2:
        return {"vix_replica": np.nan}
    a, b = m.iloc[0], m.iloc[1]
    v = interpolate_30d(a["dte"], a["mfiv_var"], b["dte"], b["mfiv_var"])
    return {"vix_replica": float(np.sqrt(v)) * 100 if v > 0 else np.nan}
