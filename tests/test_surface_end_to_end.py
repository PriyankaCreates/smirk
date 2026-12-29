"""Build one synthetic trading day in the bhavcopy layout and check the pipeline recovers it."""
import numpy as np
import pandas as pd

from smirkvol.black import black76
from smirkvol.surface import RATE, build_day
from smirkvol.svi import svi_w


def synthetic_day(spot=22000.0, date="2025-03-03"):
    date = pd.Timestamp(date)
    rows = []
    carry = 0.055
    for dte, monthly in ((3, False), (10, False), (24, True), (52, True), (87, True)):
        T = dte / 365
        F = spot * np.exp(carry * T)
        D = np.exp(-RATE * T)
        # a realistic equity-index smile: ATM 14%, steep put skew
        atm = 0.14
        p = dict(a=atm**2 * T * 0.6, b=0.18 * np.sqrt(T), rho=-0.7, m=0.002, s=0.03 * np.sqrt(T / 0.08))
        p["a"] = atm**2 * T - p["b"] * (p["rho"] * (-p["m"]) + np.sqrt(p["m"] ** 2 + p["s"] ** 2))
        K = np.arange(np.floor(F * 0.88 / 50) * 50, F * 1.10, 50.0)
        iv = np.sqrt(svi_w(np.log(K / F), **p) / T)
        expiry = date + pd.Timedelta(days=dte)
        for kind, call in (("CE", True), ("PE", False)):
            px = np.round(black76(F, K, T, iv, call, D) / 0.05) * 0.05
            for k, v in zip(K, px):
                rows.append({"date": date, "expiry": expiry, "strike": k, "kind": kind, "close": v,
                             "contracts": 1000, "oi": 0, "underlying": spot})
        if monthly:
            rows.append({"date": date, "expiry": expiry, "strike": 0.0, "kind": "FUT", "close": F,
                         "contracts": 1000, "oi": 0, "underlying": spot})
    return pd.DataFrame(rows), spot


def test_build_day_recovers_synthetic_surface():
    day, spot = synthetic_day()
    out = build_day(day, spot)
    sl, d = out["slices"], out["day"]
    assert (sl["fwd_source"] == "parity").all()
    F_true = spot * np.exp(0.055 * sl["dte"] / 365)
    assert np.all(np.abs(sl["F"] / F_true - 1) < 2e-4)
    assert np.allclose(sl["atm_iv"], 0.14, atol=0.003)
    assert d["svi_rmse_pooled"] < 0.002            # under 0.2 vol points on tick-rounded prices
    assert d["butterfly_slices"] == 0
    assert abs(d["atm_iv_30d"] - 0.14) < 0.003
    assert d["skew30_95_105"] > 0.02               # put skew survives
    assert np.isnan(d["skew30_90_110"])            # 110% call strikes were never quoted: no extrapolation
    assert 13 < d["vix_replica"] < 20              # wings add variance above ATM
