# smirkvol

Implied volatility surfaces for NSE index options, built from NSE's own end-of-day F&O bhavcopies.

`smirkvol` downloads the daily bhavcopy from NSE's public archive (both the legacy layout used up to 5 July 2024 and the UDiFF layout used since), turns it into one tidy table, and builds a volatility surface for any trading day: forwards from put-call parity, static-arbitrage cleaning, Black-76 implied vols, an SVI fit per expiry, an arbitrage-free SSVI surface, and a VIX-style model-free variance. No NSE data ships with the package; everything is downloaded on your machine, under NSE's terms of use.

## Install

```bash
pip install smirkvol
```

## Quick start

```python
import smirkvol as sv

day = sv.fetch_bhavcopy("2025-06-16", symbols=["NIFTY"])   # one row per contract
print(day[day["kind"] == "FUT"][["expiry", "close"]])

spot = float(day["underlying"].dropna().iloc[0])           # NIFTY close (UDiFF files carry it)
surface = sv.build_day(day, spot)

print(surface["day"]["atm_iv_30d"], surface["day"]["vix_replica"])
print(surface["slices"][["expiry", "dte", "F", "n", "svi_rmse", "atm_iv"]])
```

`build_day` returns three things:

- `slices`: one row per expiry with the parity forward, quote counts, SVI parameters, fit error and arbitrage checks
- `quotes`: every cleaned out-of-the-money quote with its implied vol and log-moneyness
- `day`: ATM vol at 7, 30 and 90 days, 30-day skew, SSVI parameters and a 30-day VIX-style volatility

A range of days, every underlying:

```python
df = sv.fetch_range("2025-06-02", "2025-06-06", symbols=None)   # holidays are skipped
```

Pricing and fitting on your own data:

```python
iv = sv.implied_vol(price=120.0, F=24000.0, K=23500.0, T=14 / 365, is_call=False)
fit = sv.fit_svi(k, iv_array, T)          # raw SVI, residuals in vol points
```

Columns of the tidy table: `date, symbol, instrument (IDO, IDF, STO, STF), expiry, strike, kind (CE, PE, FUT), open, high, low, close, settle, contracts, oi, underlying`. Pre-July-2024 files have no underlying price; use the index close from another source.

## C++ solver and SQLite storage

`implied_vol` runs a compiled C++ solver when one is available and a NumPy solver otherwise; both give the same vols. The wheel on PyPI is pure Python. To compile the C++ solver (about seven times faster on large batches), install from source with a C++17 compiler present:

```bash
pip install --no-binary smirkvol smirkvol
python -c "import smirkvol.black as b; print(b.HAVE_CPP)"
```

`smirkvol.db` keeps downloaded days in a SQLite file, with the schema and queries shipped as plain SQL:

```python
from smirkvol import db

con = db.connect("smirk.db")
db.insert_fo(con, day)                                 # rows from fetch_bhavcopy
day_again = db.surface_inputs(con, "2025-06-16", 2, 400)
print(db.coverage(con))                               # trading days and traded strikes by year
```

## The research behind it

The package comes from [Smirk](https://github.com/PriyankaCreates/smirk), a study of eight years of NIFTY option prices: where the volatility premium sits, whether SEBI's November 2024 rules changed option pricing, and whether selling put spreads pays after Indian costs.

## License

MIT
