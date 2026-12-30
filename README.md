# Smirk

[![tests](https://github.com/PriyankaCreates/smirk/actions/workflows/tests.yml/badge.svg)](https://github.com/PriyankaCreates/smirk/actions/workflows/tests.yml) ![Data](https://img.shields.io/badge/NSE%20data-2019--2026-blue) ![Days](https://img.shields.io/badge/surfaces-1968%20days-blue)

*A NIFTY 50 options volatility surface study: equity index smiles slope down to the left, a shape traders call a smirk.*

**Are India's weekly options overpriced? Eight years of NSE end-of-day option prices, an arbitrage-free implied volatility surface for every trading day from 2019 to 2026, a rebuild of India VIX from scratch, and a test of where the volatility premium in NIFTY options actually sits, before and after SEBI's November 2024 rules for index derivatives.**

![Weekly at-the-money NIFTY options priced the coming week's move almost exactly. Any extra premium sat in the puts.](figures/headline.png)

*Left: premium collected over payoff at expiry for weekly NIFTY options sold at the NSE close on the previous expiry and held to settlement, 409 expiries from February 2019 to December 2026, with 95% block-bootstrap intervals. Right: cumulative P&L after STT, exchange fees and 1% slippage, in percent of the index.*

<!-- daily:start -->
**Today's surface, updated 29 Dec 2026** (NSE close; refreshed every weekday evening by [a scheduled workflow](.github/workflows/daily.yml)).

| NIFTY | ATM vol 7d | ATM vol 30d | ATM vol 90d | 30-day skew (95%-105%) | India VIX rebuilt |
|---:|---:|---:|---:|---:|---:|
| 25,274.85 | 11.2% | 12.7% | 13.5% | 2.1 vol pts | 12.8 |

![Today's NIFTY smiles and term structure](figures/latest_surface.png)
<!-- daily:end -->

## Headline findings

1. **Weekly at-the-money NIFTY options were fairly priced.** Over 409 weekly expiries (Feb 2019 to Dec 2026), the at-the-money straddle sold at the close of one expiry collected 0.98 rupees for every rupee it paid out at the next (95% interval 0.91 to 1.06). The seller won 55% of weeks but lost 2.9% of premium overall after STT, exchange fees and 1% slippage (Newey-West t = −0.6). In variance terms, weekly ATM implied variance was 1.01 times the variance the index then delivered.
2. **The volatility premium lives in the wings, mostly the puts.** Over 30 days, India VIX (which prices every strike) implied 1.17 times realized variance, while 30-day ATM vol implied 1.03 times. Outside the COVID crash ATM options also carried a premium, but the all-strike one was about twice as large (1.42 vs 1.21), and only it survived the crash. Weekly 10-delta puts collected 1.33 times their payout and 10-delta calls only 0.86 times, though with one crash in the sample both intervals include 1. The put premium is insurance, and in March 2020 it paid out.
3. **SEBI's November 2024 curbs did not change at-the-money pricing.** Before 20 November 2024 the weekly straddle collected 0.98x its payout; after, 0.99x (difference in weekly P&L: t = 0.1). Far out-of-the-money puts looked much richer after the curbs (2.5x, t = 3.2), but the 109 weeks since contain no crash, so this cannot yet be told apart from luck.
4. **The surface is tight and nearly arbitrage free.** Raw SVI fits each expiry to a median 0.21 vol points; the arbitrage-free SSVI surface to 0.65. Only 0.3% of SVI smiles have butterfly arbitrage and 1.6% of neighbouring expiries cross (calendar arbitrage). Forwards from put-call parity sit a median 2.1 bp from the futures price. India VIX rebuilt from bhavcopy closing prices tracks NSE's official index with a correlation of 0.997 and a mean absolute error of 0.47 vol points.
5. **When NIFTY moves, ATM vol moves 1.5 times along the smile.** A sticky-strike smile would give 1 and a local-volatility model about 2 (Derman, 1999). Vol rises 1.28 points for each 1% fall in NIFTY and falls 0.85 points for each 1% rise.
6. **Turning the put premium into a strategy did not pay.** Selling the next weekly's 10-delta put and buying the put 2% lower every week for 405 weeks won 92% of the time but averaged −0.27% on margin per week (t = −0.4). The short put earned 5.03 points a trade and the protective put cost 5.07, because the further-out put is even more overpriced (the sold puts collected 1.3 times their payout, the hedge puts cost 3.1 times theirs). With 20% of the account as margin, ₹10 lakh became ₹6.3 lakh (−5.7% a year, worst drawdown −54%), while buy-and-hold NIFTY grew it to ₹23.7 lakh.
7. **Timing the spreads with India VIX or the skew did not create an edge either.** Trading only when India VIX was in the top third of its own history (63 of 354 weeks) averaged +1.48% on margin per trade (t = 0.9) and turned ₹10 lakh into ₹11.6 lakh from 2020-02 to 2026-12, against ₹6.5 lakh always on. Skew alone (₹9.4 lakh) and both together (₹9.3 lakh) did no better, none of the 9 rules beats always-on by a significant margin, and every rule was in the market for the March 2020 crash week. Buy-and-hold NIFTY earned 11.4% a year over the same weeks.

Every number above comes from code in this repo, run on NSE's own end-of-day files. See [What ran on what data](#what-ran-on-what-data) and [Limitations](#limitations).

## Why this project

Retail traders in India buy enormous numbers of weekly index options, and SEBI's own study found that most of them lose money. The usual conclusion is that weekly options are "overpriced" and that selling them is easy money. That is a testable claim, and it needs three things most option repos skip:

- **A clean surface from messy public data.** NSE's daily bhavcopy has one closing price per contract, with no bid or ask, thousands of stale deep-wing quotes and no published forward. Forwards come from put-call parity, quotes that break static arbitrage are removed, and every expiry gets an SVI fit that is checked for butterfly and calendar arbitrage.
- **A check against an official number.** If the surface is right, it should reproduce India VIX. It does, to under half a vol point on average.
- **The right comparison.** Option prices have to be compared with what the index then did, strike by strike and horizon by horizon, after Indian costs (STT, exchange fees, GST) and with the one crash in the sample left in.

## What ran on what data

| Part | Data | Ran here? |
|---|---|---|
| Daily surfaces, fit quality, arbitrage checks | NSE F&O bhavcopies, every NIFTY index option and future, 2019-01-02 to 2026-12-28 (1,968 trading days, 453,008 cleaned option quotes) | Yes, real data |
| India VIX rebuild, 30-day variance premium | Same, plus India VIX and NIFTY 50 closes from Yahoo Finance (NIFTY closes match NSE's underlying price to the paisa) | Yes, real data |
| Weekly options study | 409 non-overlapping weekly expiries, Feb 2019 (weekly NIFTY options launch) to Dec 2026 | Yes, real data |

NSE publishes the bhavcopy in two formats: the legacy file up to 5 July 2024 and the UDiFF file from 8 July 2024. `scripts/download_data.py` reads both into one table. `scripts/build_db.py` loads that table and the index closes into a SQLite database. The schema and the queries are plain SQL files in [`src/smirkvol/sql/`](src/smirkvol/sql): `build_surfaces.py` reads each day with `surface_inputs.sql` (every future, and every option between 2 and 400 days), and `coverage.sql` writes the coverage table below.

Coverage of the database, from `coverage.sql` (`results/data_coverage.csv`):

| year   |   trading days |   expiries listed (avg) |   options traded per day (avg) |   option contracts per day, millions (avg) |   days without India VIX close |
|:-------|---------------:|------------------------:|-------------------------------:|-------------------------------------------:|-------------------------------:|
| 2019   |            241 |                    20.2 |                            332 |                                        4.8 |                              0 |
| 2020   |            250 |                    21.0 |                            480 |                                        9.5 |                              1 |
| 2021   |            247 |                    21.0 |                            636 |                                       22.0 |                             10 |
| 2022   |            248 |                    20.9 |                            843 |                                       55.1 |                              1 |
| 2023   |            245 |                    18.0 |                            725 |                                       92.7 |                              0 |
| 2024   |            246 |                    18.0 |                            871 |                                      187.4 |                              2 |
| 2025   |            249 |                    18.0 |                            935 |                                      116.0 |                              2 |
| 2026   |            242 |                    18.0 |                          1,093 |                                      151.3 |                              1 |

## Method

**Forwards and discounting.** For each day and expiry, the forward comes from put-call parity, C(K) - P(K) = D (F - K), using strikes within 6% of the futures price where both the call and the put traded: the median of K + (C - P)/D, refined with weights on strikes near the money. Discounting uses a flat 6.5% rupee rate; at these maturities implied vols are insensitive to it. Where too few pairs traded, the forward is read from the futures curve.

**Quotes.** Out-of-the-money options only (puts below the forward, calls above), at least 5 contracts traded, price at least 0.50 rupees and absolute delta at least 0.02. Prices are NSE closing prices, which for F&O are the volume-weighted average of the last half hour, so they line up with the index close.

**Static-arbitrage cleaning.** Puts are mapped to calls by parity, then call prices must fall with strike, by no more than the strike step, and be convex. The tolerance is 0.25 rupees plus 0.5% of the price, to allow for the 0.05-rupee tick. Inside each violation the least-traded quote is removed first. 19% of traded OTM quotes are removed, nearly all of them far-wing contracts stuck at a 2-3 rupee floor.

**Implied vols and SVI.** Black-76 implied vols from a C++ solver (safeguarded Newton steps in log-vol, called from Python through pybind11), with a NumPy bisection solver as the fallback when the extension is not compiled; the two agree to about 1e-13 in vol on out-of-the-money quotes, and the C++ one is about seven times faster (see [Speed](#speed-of-the-implied-vol-solver)). Each expiry with at least 6 quotes (2 on each side of the money) gets a raw SVI fit (Gatheral, 2004) with residuals in vol points, a robust loss and the no-negative-variance constraint. Butterfly arbitrage is checked with Gatheral's density function g(k) and calendar arbitrage by comparing total variance of neighbouring expiries over their common strikes.

**SSVI.** A surface SVI (Gatheral and Jacquier, 2014) with power-law curvature is fitted to all quotes of each day. The parameterisation enforces eta (1 + |rho|) <= 2 and 0 < gamma <= 1/2, and ATM total variance is made non-decreasing in maturity, so every SSVI surface is free of static arbitrage by construction.

**India VIX rebuild.** The CBOE model-free variance formula on the cleaned OTM strip of the two nearest monthly expiries (the ones with a futures contract), skipping one with 3 days or fewer left, interpolated to 30 calendar days.

**Weekly options study.** At the close of each weekly expiry day, sell the next weekly's ATM straddle (strike nearest the parity forward) and, separately, the 10- and 25-delta puts and calls, then hold to cash settlement at the index close on expiry. Positions never overlap. Costs for the seller: STT on the sale (0.05% of premium to March 2023, 0.0625% to September 2024, 0.1% after), NSE transaction charges with 18% GST, and 1% of premium for slippage; `results/straddle_cost_sensitivity.md` shows 0% to 5%. Statistics use Newey-West standard errors and a 4-week moving-block bootstrap.

**Variance comparisons.** Implied variance (ATM, model-free, or India VIX squared) at entry against realized variance of daily log closes to expiry, or over the next 30 calendar days.

**Smile dynamics.** Regress the daily change in 30-day ATM vol on the change a sticky-strike smile would produce: yesterday's ATM smile slope times today's index return.

## Results

### 1. Weekly options: premium collected versus payoff at expiry

| leg           | period       |   weeks |   strike / forward |   premium / payoff |   95% CI low |   95% CI high |   P&L after costs (% of premium) |   NW t |   win rate % |   worst week (% of index) |
|:--------------|:-------------|--------:|-------------------:|-------------------:|-------------:|--------------:|---------------------------------:|-------:|-------------:|--------------------------:|
| 10-delta put  | all weeks    |     406 |               0.97 |               1.33 |         0.89 |          2.23 |                            23.56 |   0.86 |        92.86 |                     −9.18 |
| 10-delta put  | before curbs |     297 |               0.97 |               1.08 |         0.69 |          2.02 |                             6.51 |   0.24 |        92.59 |                     −9.18 |
| 10-delta put  | after curbs  |     109 |               0.97 |               2.51 |         1.27 |          7.58 |                            58.99 |   3.21 |        93.58 |                     −1.19 |
| 25-delta put  | all weeks    |     409 |               0.99 |               1.12 |         0.87 |          1.52 |                             9.45 |   0.65 |        83.37 |                    −11.53 |
| 25-delta put  | before curbs |     300 |               0.98 |               1.08 |         0.78 |          1.58 |                             6.49 |   0.42 |        86.00 |                    −11.53 |
| 25-delta put  | after curbs  |     109 |               0.99 |               1.20 |         0.84 |          1.82 |                            15.73 |   1.02 |        76.15 |                     −2.12 |
| ATM straddle  | all weeks    |     409 |               1.00 |               0.98 |         0.91 |          1.06 |                            −2.85 |  −0.65 |        55.26 |                    −12.22 |
| ATM straddle  | before curbs |     300 |               1.00 |               0.98 |         0.89 |          1.07 |                            −3.31 |  −0.56 |        57.33 |                    −12.22 |
| ATM straddle  | after curbs  |     109 |               1.00 |               0.99 |         0.87 |          1.14 |                            −1.90 |  −0.35 |        49.54 |                     −4.10 |
| 25-delta call | all weeks    |     409 |               1.01 |               0.88 |         0.72 |          1.13 |                           −14.14 |  −1.33 |        77.02 |                     −6.41 |
| 25-delta call | before curbs |     300 |               1.01 |               0.88 |         0.70 |          1.13 |                           −14.95 |  −1.24 |        75.67 |                     −6.41 |
| 25-delta call | after curbs  |     109 |               1.01 |               0.90 |         0.60 |          1.66 |                           −12.48 |  −0.53 |        80.73 |                     −3.90 |
| 10-delta call | all weeks    |     409 |               1.03 |               0.86 |         0.60 |          1.34 |                           −17.70 |  −0.95 |        89.73 |                     −5.23 |
| 10-delta call | before curbs |     300 |               1.03 |               0.90 |         0.62 |          1.44 |                           −11.89 |  −0.72 |        89.33 |                     −5.23 |
| 10-delta call | after curbs  |     109 |               1.02 |               0.78 |         0.41 |          2.16 |                           −29.39 |  −0.63 |        90.83 |                     −2.62 |

### 2. Implied versus realized variance

| horizon                                        | implied measure           |   observations |   implied vol (RMS %) |   realized vol (RMS %) |   implied / realized variance |   NW t (variance gap) |
|:-----------------------------------------------|:--------------------------|---------------:|----------------------:|-----------------------:|------------------------------:|----------------------:|
| 1 week (weekly expiry)                         | ATM implied vol           |            409 |                 17.36 |                  17.29 |                          1.01 |                  0.10 |
| 1 week (weekly expiry)                         | model-free (all strikes)  |            409 |                 18.30 |                  17.29 |                          1.12 |                  1.32 |
| 30 days                                        | ATM implied vol (surface) |           1948 |                 17.23 |                  17.02 |                          1.03 |                  0.16 |
| 30 days                                        | India VIX (model-free)    |           1931 |                 18.46 |                  17.04 |                          1.17 |                  1.02 |
| 1 week (weekly expiry), excluding Feb-May 2020 | ATM implied vol           |            394 |                 14.91 |                  14.22 |                          1.10 |                  1.78 |
| 1 week (weekly expiry), excluding Feb-May 2020 | model-free (all strikes)  |            394 |                 15.85 |                  14.22 |                          1.24 |                  4.11 |
| 30 days, excluding Feb-May 2020                | ATM implied vol (surface) |           1871 |                 15.48 |                  14.09 |                          1.21 |                  3.31 |
| 30 days, excluding Feb-May 2020                | India VIX (model-free)    |           1854 |                 16.77 |                  14.09 |                          1.42 |                  6.03 |

![Implied over realized variance](figures/variance_premium.png)

*Mean implied variance at entry over the variance realized (daily closes) to expiry or over the next 30 days, 2019 to 2026.*

### 3. Weekly ATM straddle before and after SEBI's curbs

| period                               |   weeks | first      | last       |   premium (% of index) |   payoff (% of index) |   premium / payoff |   mean P&L (% of premium) |   mean P&L (% of index) |   NW t |   win rate % |   Sharpe (ann.) |   worst week (% of index) |   max drawdown (% of index) |   ATM IV % |   realized vol % |
|:-------------------------------------|--------:|:-----------|:-----------|-----------------------:|----------------------:|-------------------:|--------------------------:|------------------------:|-------:|-------------:|----------------:|--------------------------:|----------------------------:|-----------:|-----------------:|
| all weeks                            |     409 | 2019-02-14 | 2026-12-22 |                   1.68 |                  1.71 |               0.98 |                     −2.85 |                   −0.05 |  −0.65 |        55.26 |           −0.22 |                    −12.22 |                      −30.13 |      15.11 |            17.29 |
| before curbs (to 19 Nov 2024)        |     300 | 2019-02-14 | 2024-11-21 |                   1.76 |                  1.79 |               0.98 |                     −3.31 |                   −0.05 |  −0.56 |        57.33 |           −0.22 |                    −12.22 |                      −29.45 |      15.82 |            18.48 |
| after curbs (from 20 Nov 2024)       |     109 | 2024-11-21 | 2026-12-22 |                   1.46 |                  1.48 |               0.99 |                     −1.90 |                   −0.04 |  −0.35 |        49.54 |           −0.23 |                     −4.10 |                       −9.51 |      13.13 |            13.45 |
| before curbs, excluding Feb-May 2020 |     285 | 2019-02-14 | 2024-11-21 |                   1.61 |                  1.59 |               1.00 |                     −0.95 |                    0.00 |   0.06 |        58.25 |            0.02 |                     −6.47 |                      −20.18 |      14.45 |            14.51 |

By year: [results/straddle_by_year.md](results/straddle_by_year.md). Cost sensitivity: [results/straddle_cost_sensitivity.md](results/straddle_cost_sensitivity.md).

The 30-day picture is the same. India VIX sat above the next month's realized volatility on 80% of days, by 2.6 vol points on average before and after the curbs (2.8 before, 1.9 after): [results/vrp_30d.md](results/vrp_30d.md).

### 4. Surface quality

|    year |   days |   quotes per day |   expiries fitted per day |   % quotes removed (static arbitrage) |   SVI RMSE (vol pts) |   SSVI RMSE (vol pts) |   % SVI slices with butterfly arbitrage |   % adjacent SVI pairs with calendar arbitrage |   parity forward minus futures (bp, median abs) |
|--------:|-------:|-----------------:|--------------------------:|--------------------------------------:|---------------------:|----------------------:|----------------------------------------:|-----------------------------------------------:|------------------------------------------------:|
| 2019.00 | 241.00 |           103.10 |                      5.25 |                                 13.93 |                 0.25 |                  0.81 |                                    0.71 |                                           0.49 |                                            2.32 |
| 2020.00 | 250.00 |           146.21 |                      5.96 |                                 16.90 |                 0.33 |                  1.20 |                                    0.40 |                                           2.10 |                                            2.09 |
| 2021.00 | 247.00 |           205.64 |                      7.14 |                                 17.91 |                 0.29 |                  0.86 |                                    0.34 |                                           2.24 |                                            1.99 |
| 2022.00 | 248.00 |           260.72 |                      8.51 |                                 20.20 |                 0.24 |                  0.66 |                                    0.81 |                                           2.74 |                                            2.18 |
| 2023.00 | 245.00 |           228.41 |                      8.37 |                                 17.89 |                 0.20 |                  0.58 |                                    0.29 |                                           2.60 |                                            1.72 |
| 2024.00 | 246.00 |           259.29 |                      8.46 |                                 23.72 |                 0.16 |                  0.48 |                                    0.19 |                                           1.31 |                                            1.83 |
| 2025.00 | 249.00 |           298.15 |                      8.57 |                                 17.16 |                 0.12 |                  0.46 |                                    0.05 |                                           0.64 |                                            2.10 |
| 2026.00 | 242.00 |           339.55 |                      8.71 |                                 21.61 |                 0.15 |                  0.58 |                                    0.00 |                                           0.32 |                                            2.94 |

![NIFTY smiles and surface](figures/surface_example.png)

*Left: traded, arbitrage-cleaned closing quotes (dots) and the SVI fit per expiry (lines). Right: the surface, with total variance interpolated linearly in time between fitted expiries; blank where no strikes traded.*

On 28 December 2026 the 2 February 2027 weekly sits above its neighbours: it is the first expiry after the Union Budget on 1 February, and the market prices the event into that one week.

### 5. India VIX rebuilt from bhavcopy prices

| roll rule                                       |   days |   correlation |   mean error (pts) |   mean abs error (pts) |   RMSE (pts) |   corr of daily changes |
|:------------------------------------------------|-------:|--------------:|-------------------:|-----------------------:|-------------:|------------------------:|
| skip monthly expiries with 0 days or fewer left |   1951 |         0.997 |             −0.454 |                  0.477 |        0.733 |                   0.922 |
| skip monthly expiries with 3 days or fewer left |   1951 |         0.997 |             −0.449 |                  0.473 |        0.711 |                   0.920 |
| skip monthly expiries with 7 days or fewer left |   1951 |         0.996 |             −0.430 |                  0.493 |        0.765 |                   0.887 |

![India VIX rebuild](figures/vix_rebuild.png)

*India VIX rebuilt with the CBOE model-free formula on the two nearest monthly expiries, interpolated to 30 days, against the official index (left), and the daily differences (right).*

The rebuild runs about 0.4 points below the official index. NSE computes India VIX from live best bid and ask quotes through the day; the bhavcopy only has closing prices for contracts that traded, so the far wings, which add variance, are thinner here.

### 6. Smile dynamics and the term structure

| period       |   days |   beta on sticky-strike move |   NW t |    R2 |   vol pts per 1% rise |   vol pts per 1% fall |
|:-------------|-------:|-----------------------------:|-------:|------:|----------------------:|----------------------:|
| all          |   1966 |                        1.486 | 18.834 | 0.564 |                −0.852 |                 1.285 |
| before curbs |   1447 |                        1.459 | 16.627 | 0.571 |                −0.871 |                 1.272 |
| after curbs  |    519 |                        1.706 |  9.434 | 0.534 |                −0.766 |                 1.435 |

![Smile dynamics](figures/smile_dynamics.png)

*Daily change in 30-day ATM implied volatility against the change a sticky-strike smile would imply, 2019 to 2026. A slope of 1 is sticky strike, 2 the local-volatility benchmark.*

| period       |   ATM IV 7d % |   ATM IV 30d % |   ATM IV 90d % |   30d skew, 95%-105% (vol pts) |
|:-------------|--------------:|---------------:|---------------:|-------------------------------:|
| after curbs  |         12.44 |          12.69 |          12.66 |                           2.91 |
| before curbs |         13.97 |          14.82 |          15.06 |                           3.86 |
| all          |         13.62 |          14.06 |          13.97 |                           3.65 |

![Term structure and skew](figures/term_skew.png)

*5-day rolling medians from the daily SVI surfaces.*

### 7. Can you earn the put premium? A put-spread backtest

The findings above say out-of-the-money puts are priced above what they pay. The natural trade is to sell them, with a cheaper put below as a hedge so the loss is capped. `scripts/run_spreads.py` tests that.

**Rule, fixed before looking at results.** At the close of each weekly expiry day, sell the next weekly put whose Black-76 delta is closest to −0.10, and buy the traded put closest to 2% of the forward below it. Hold both to cash settlement at the index close. Strikes are chosen only from that day's closing prices, and only from contracts that traded at least 5 lots.

**Costs.** STT on the sold put (0.05%, 0.0625% from April 2023, 0.1% from October 2024), STT of 0.125% on the intrinsic value of the long put if it is exercised, NSE transaction charges, the SEBI fee, 18% GST on those, stamp duty on the bought put, ₹20 brokerage per order, and slippage of max(0.10 points, 3% of the price) on each leg, since the bhavcopy has no bid or ask.

**Margin and sizing.** A hedged spread blocks roughly its maximum loss (width minus credit) as margin. The account puts 20% of its equity at risk each week, so a full loss costs 20%. Lots are fractional (no rounding to lot size).

![Put spread backtest](figures/put_spread.png)

*Sell the next weekly's 10-delta put and buy the put 2% lower at each weekly expiry, hold to expiry, 20% of equity as margin, NSE charges and slippage included. Right: average P&L per trade by component, in index points.*

| strategy                             |   CAGR % |   vol % |   Sharpe |   max drawdown % |   worst period % |   periods |   final value (lakh) |
|:-------------------------------------|---------:|--------:|---------:|-----------------:|-----------------:|----------:|---------------------:|
| put spreads, 20% of equity as margin |    −5.66 |   22.14 |    −0.14 |           −53.63 |           −20.09 |       405 |                 6.33 |
| buy and hold NIFTY 50 (price index)  |    11.61 |   17.24 |     0.73 |           −33.20 |           −14.90 |       405 |                23.70 |

Where each trade's money went (index points per unit, averages over 405 weeks):

| item                                 |   points per trade |
|:-------------------------------------|-------------------:|
| short put: premium minus payout      |               5.03 |
| long put: payout minus premium       |              −5.07 |
| slippage (both legs)                 |              −0.85 |
| STT, exchange, SEBI, GST, stamp duty |              −0.03 |
| net P&L                              |              −0.92 |

**Before and after SEBI's curbs, and with other slippage assumptions:**

| slippage assumption                      | period       |   trades |   mean return on margin % |   NW t |   win rate % |   worst % |
|:-----------------------------------------|:-------------|---------:|--------------------------:|-------:|-------------:|----------:|
| no slippage                              | all          |      405 |                     −0.01 |  −0.01 |        92.59 |   −100.43 |
| no slippage                              | before curbs |      297 |                     −0.50 |  −0.53 |        92.59 |   −100.43 |
| no slippage                              | after curbs  |      108 |                      1.34 |   1.42 |        92.59 |    −65.42 |
| base: max(0.10 pts, 3% of price) per leg | all          |      405 |                     −0.27 |  −0.37 |        92.35 |   −100.42 |
| base: max(0.10 pts, 3% of price) per leg | before curbs |      297 |                     −0.77 |  −0.83 |        92.26 |   −100.42 |
| base: max(0.10 pts, 3% of price) per leg | after curbs  |      108 |                      1.12 |   1.20 |        92.59 |    −65.49 |
| double                                   | all          |      405 |                     −0.53 |  −0.72 |        92.10 |   −100.42 |
| double                                   | before curbs |      297 |                     −1.05 |  −1.12 |        91.92 |   −100.42 |
| double                                   | after curbs  |      108 |                      0.90 |   0.97 |        92.59 |    −65.56 |

Even with no slippage at all the strategy averaged −0.01% a week. After the curbs it made +1.12% a week (t = 1.2), but those 108 weeks contain no crash.

**Stress periods.** Worst trades, COVID and the June 2024 election, with the worst closing mark along the way:

| entry      | expiry     |   NIFTY move % |   short strike / spot |   result on margin % |   worst daily mark on margin % |
|:-----------|:-----------|---------------:|----------------------:|---------------------:|-------------------------------:|
| 2019-05-02 | 2019-05-09 |          −3.61 |                  0.98 |               −78.94 |                         −44.95 |
| 2020-02-20 | 2020-02-27 |          −3.70 |                  0.98 |               −65.99 |                         −41.03 |
| 2020-02-27 | 2020-03-05 |          −3.13 |                  0.96 |                 4.15 |                         −32.23 |
| 2020-03-05 | 2020-03-12 |         −14.90 |                  0.95 |              −100.42 |                         −53.94 |
| 2020-03-26 | 2020-04-01 |          −4.49 |                  0.80 |                 7.42 |                           0.00 |
| 2020-04-01 | 2020-04-09 |          10.40 |                  0.89 |                 6.67 |                          −1.42 |
| 2020-04-09 | 2020-04-16 |          −1.31 |                  0.90 |                 5.74 |                           0.00 |
| 2020-09-17 | 2020-09-24 |          −6.17 |                  0.96 |               −97.70 |                          −7.30 |
| 2022-06-09 | 2022-06-16 |          −6.78 |                  0.96 |              −100.07 |                         −49.16 |
| 2023-10-19 | 2023-10-26 |          −3.91 |                  0.98 |               −85.36 |                         −22.62 |
| 2024-05-30 | 2024-06-06 |           1.48 |                  0.93 |                 8.94 |                          −0.38 |
| 2024-06-06 | 2024-06-13 |           2.53 |                  0.96 |                 3.87 |                           0.00 |
| 2024-09-26 | 2024-10-03 |          −3.68 |                  0.98 |               −69.11 |                          −3.48 |

The week of 5 March 2020 lost the full margin. Across the 6 COVID-period trades the losses added up to −142% of one week's margin. The June 2024 election week was fine: high implied vol pushed the 10-delta strike 7% below the index, and NIFTY recovered by expiry. The deepest mark-to-market loss before any expiry was −64% of margin, so holding to expiry did not hide larger interim losses.

**Weeks the rule could not trade.** 5 of 410 weeks had no put near 10 delta, or no traded hedge strike: 2020-03-12 (NIFTY −13.8% to expiry), 2020-03-19 (NIFTY +4.6% to expiry), 2022-02-24 (NIFTY +1.5% to expiry), 2023-06-22 (NIFTY +1.1% to expiry), 2026-03-02 (NIFTY −2.4% to expiry). On 12 March 2020 NSE had not yet listed strikes far enough below the crashed index. A trader who forced a spread on that week would very likely have lost the full margin, so the results above flatter the strategy slightly.

**Other deltas, widths and a monthly version.** Reported as a robustness check, not a search for the best. With 12 variants tried, the best (monthly, 20-delta short, 1% wide, +7.0% a month, t = 1.1) is well within what chance alone would produce.

| primary   | strategy                         |   trades |   credit (pts) |   width (pts) |   slippage (pts) |   mean return on margin % |   NW t |   win rate % |   full losses % |   worst % |
|:----------|:---------------------------------|---------:|---------------:|--------------:|-----------------:|--------------------------:|-------:|-------------:|----------------:|----------:|
|           | weekly, 10-delta short, 1% wide  |      405 |           8.05 |        184.81 |             0.97 |                     −1.33 |  −1.22 |        92.10 |            3.95 |   −101.26 |
| yes       | weekly, 10-delta short, 2% wide  |      405 |          12.26 |        370.12 |             0.85 |                     −0.27 |  −0.37 |        92.35 |            0.74 |   −100.42 |
|           | weekly, 10-delta short, 4% wide  |      405 |          15.66 |        737.90 |             0.76 |                      0.17 |   0.38 |        92.59 |            0.25 |   −100.18 |
|           | weekly, 20-delta short, 1% wide  |      407 |          19.21 |        185.38 |             2.06 |                     −0.94 |  −0.58 |        83.78 |            7.62 |   −101.69 |
|           | weekly, 20-delta short, 2% wide  |      407 |          29.17 |        370.27 |             1.77 |                     −0.44 |  −0.34 |        84.52 |            4.67 |   −100.59 |
|           | weekly, 20-delta short, 4% wide  |      407 |          36.64 |        740.05 |             1.56 |                      0.24 |   0.32 |        85.01 |            0.74 |   −100.26 |
|           | monthly, 10-delta short, 1% wide |       89 |           9.66 |        183.15 |             2.38 |                      0.64 |   0.28 |        94.38 |            4.49 |   −102.73 |
|           | monthly, 10-delta short, 2% wide |       89 |          18.54 |        362.36 |             2.12 |                      0.70 |   0.31 |        94.38 |            4.49 |   −101.29 |
|           | monthly, 10-delta short, 4% wide |       88 |          27.69 |        708.52 |             1.87 |                      0.21 |   0.11 |        95.45 |            2.27 |   −100.50 |
|           | monthly, 20-delta short, 1% wide |       91 |          22.61 |        180.22 |             5.37 |                      7.04 |   1.07 |        85.71 |            8.79 |   −103.31 |
|           | monthly, 20-delta short, 2% wide |       91 |          41.27 |        365.38 |             4.83 |                      2.40 |   0.79 |        87.91 |            6.59 |   −101.59 |
|           | monthly, 20-delta short, 4% wide |       92 |          65.23 |        722.83 |             4.18 |                      2.83 |   1.17 |        89.13 |            4.35 |   −100.61 |

**What this means.** The put premium in finding 2 is real, but the same premium is in the put you buy as a hedge, and slippage takes the rest. Selling naked puts keeps more of the premium but brings back the crash risk that the hedge removes.

### 8. Timing the put spreads with India VIX and the skew

Selling insurance should pay best when insurance is expensive. `scripts/run_timing.py` trades the same weekly spreads only when India VIX, the 30-day 95%-105% skew from the fitted surfaces, or both are high.

**No look-ahead.** "High" means at or above a percentile of the signal's own history up to that day (an expanding window that needs at least 250 earlier trading days, so the test starts in 2020-02). The main threshold, the top third, was fixed before looking at results; the top half and top fifth are shown to check sensitivity. Weeks sat out earn nothing. Same trades, costs, slippage and 20% margin as section 7.

![Timed put spreads](figures/put_spread_timing.png)

*Thresholds are percentiles of each signal's own past only. Same trades, NSE costs and slippage as the always-on version.*

| primary   | rule                          |   weeks traded |   % of weeks |   mean per trade % |   NW t |   win rate % |   full losses |   CAGR % |   max drawdown % |   final value (lakh) |   vs always on, t |
|:----------|:------------------------------|---------------:|-------------:|-------------------:|-------:|-------------:|--------------:|---------:|-----------------:|---------------------:|------------------:|
|           | always on                     |            354 |       100.00 |              −0.30 |  −0.37 |        92.37 |             3 |    −6.02 |           −50.63 |                 6.53 |            nan    |
|           | India VIX in top 50%          |            126 |        35.59 |              −0.33 |  −0.23 |        92.06 |             3 |    −2.69 |           −39.21 |                 8.29 |              0.31 |
|           | skew in top 50%               |            107 |        30.23 |               0.39 |   0.25 |        94.39 |             2 |     0.11 |           −28.28 |                10.08 |              0.64 |
|           | India VIX and skew in top 50% |             74 |        20.90 |               0.70 |   0.37 |        94.59 |             2 |     0.69 |           −28.28 |                10.48 |              0.64 |
| yes       | India VIX in top 33%          |             63 |        17.80 |               1.48 |   0.87 |        93.65 |             1 |     2.23 |           −20.09 |                11.64 |              0.78 |
| yes       | skew in top 33%               |             63 |        17.80 |              −0.02 |  −0.01 |        93.65 |             2 |    −0.86 |           −30.67 |                 9.43 |              0.43 |
| yes       | India VIX and skew in top 33% |             32 |         9.04 |              −0.66 |  −0.21 |        90.62 |             1 |    −1.06 |           −20.09 |                 9.29 |              0.33 |
|           | India VIX in top 20%          |             26 |         7.34 |               0.37 |   0.10 |        92.31 |             1 |    −0.12 |           −20.09 |                 9.92 |              0.44 |
|           | skew in top 20%               |             36 |        10.17 |              −3.22 |  −0.84 |        88.89 |             2 |    −4.07 |           −36.31 |                 7.52 |             −0.05 |
|           | India VIX and skew in top 20% |             13 |         3.67 |              −4.63 |  −0.66 |        84.62 |             1 |    −2.10 |           −20.09 |                 8.64 |              0.17 |

*vs always on, t: Newey-West t-statistic of the weekly difference from trading every week.*

**What the signals sort.** Returns per trade by where each signal stood against its own history:

| signal    | level vs own history   |   weeks |   mean per trade % |   NW t |   full losses |   mean credit (pts) |   mean width (pts) |
|:----------|:-----------------------|--------:|-------------------:|-------:|--------------:|--------------------:|-------------------:|
| India VIX | low third              |     176 |              −1.45 |  −1.35 |             0 |               12.01 |             426.14 |
| India VIX | middle third           |     114 |               0.47 |   0.30 |             2 |               14.35 |             381.58 |
| India VIX | top third              |      63 |               1.48 |   0.87 |             1 |               13.67 |             305.56 |
| skew      | low third              |     193 |              −0.32 |  −0.31 |             1 |               12.45 |             409.07 |
| skew      | middle third           |      98 |              −0.42 |  −0.31 |             0 |               13.63 |             382.65 |
| skew      | top third              |      63 |              −0.02 |  −0.01 |             2 |               14.06 |             342.86 |

Spreads sold when India VIX was low lost 1.45% per trade and those sold when it was high made money, which is the expected direction, but none of the thirds is statistically different from zero. The skew sorts nothing.

**Stress weeks.** The eight worst weeks of the always-on version, and whether each rule was trading:

| entry      |   result on margin % |   India VIX |   VIX rank |   skew (vol pts) |   skew rank | India VIX rule   | skew rule   | India VIX and skew rule   |
|:-----------|---------------------:|------------:|-----------:|-----------------:|------------:|:-----------------|:------------|:--------------------------|
| 2020-02-20 |               −65.99 |       13.70 |       0.15 |             3.78 |        0.34 | sat out          | sat out     | sat out                   |
| 2020-03-05 |              −100.42 |       23.25 |       0.93 |             7.15 |        0.98 | traded           | traded      | traded                    |
| 2020-09-17 |               −97.70 |       20.10 |       0.62 |             5.52 |        0.83 | sat out          | traded      | sat out                   |
| 2022-06-09 |              −100.07 |       19.14 |       0.53 |             3.31 |        0.21 | sat out          | sat out     | sat out                   |
| 2023-10-19 |               −85.36 |       10.90 |       0.02 |             3.15 |        0.20 | sat out          | sat out     | sat out                   |
| 2024-04-10 |               −66.46 |       11.11 |       0.04 |             2.66 |        0.14 | sat out          | sat out     | sat out                   |
| 2024-09-26 |               −69.11 |       12.00 |       0.11 |             3.73 |        0.45 | sat out          | sat out     | sat out                   |
| 2025-04-03 |               −65.49 |       13.60 |       0.24 |             3.56 |        0.42 | sat out          | sat out     | sat out                   |

The rules mostly avoided the losses that came out of calm markets (low India VIX, flat skew). They did not avoid the one that mattered most: on 5 March 2020 India VIX and the skew were both already high, every rule traded, and the spread lost its full margin.

**Reading this honestly.** With 9 timed rules tried, the best one (India VIX in the top third) would need a far larger t-statistic to count as a discovery. What timing really did was keep the account out of the market more than four weeks in five, which cut the losses of a strategy with no edge. Cash not used as margin earns nothing here (80% of the account even in weeks traded); in a liquid fund it would add roughly 5% to 6% a year to every version, including always-on, so the comparison between rules would not change.

## Speed of the implied-vol solver

`scripts/bench_iv.py` solves the same one million NIFTY-like quotes with both solvers on one core (`results/iv_benchmark.csv`):

| solver | seconds | quotes per second |
|:--|--:|--:|
| NumPy, vectorised bisection | 5.68 | 176,000 |
| C++ (pybind11), safeguarded Newton | 0.84 | 1,191,000 |

The C++ solver is 6.8 times faster, and the two agree to 3e−14 in volatility with the same quotes rejected. It also solves in-the-money quotes through their out-of-the-money twin (put-call parity), which is better conditioned. For this study the gain is small: implied vols are a few percent of the time a daily surface takes, which goes mostly to the SVI and SSVI fits. Rebuilding all 1,968 days from the database with the C++ solver gave the same 453,008 quotes, implied vols within 1e−14 and every number in this README unchanged.

## Limitations

- **Closing prices, not quotes.** The bhavcopy has no bid or ask. Trades are assumed to happen at the closing price (last half-hour VWAP) plus a slippage charge. ATM weekly options are among the most liquid contracts in the world, so this is reasonable there; it is weaker for 10-delta options.
- **One crash.** The sample has one market crash (March 2020). Out-of-the-money put results depend heavily on whether a crash happens inside the window, which is why the confidence intervals are wide and why the post-curbs put result is not evidence of a change.
- **Margin is not modelled.** Returns are per rupee of premium or of index notional. A short straddle ties up margin (SPAN plus exposure margin), so return on capital is lower and the drawdowns hurt more than the percentages here suggest.
- **Expiry day changed.** NSE moved weekly NIFTY expiries from Thursday to Tuesday in September 2025; the cycle follows whatever the bhavcopy lists, so a few holding periods are 5, 6 or 8 days instead of 7.
- **Flat discount rate.** A flat 6.5% rate is used for discounting. Changing it by 3 percentage points moves a 30-day ATM implied vol by about 0.03 vol points.

## Reproduce

```bash
pip install -r requirements.txt
make cpp         # optional: compile the C++ implied-vol solver (needs a C++17 compiler)
make test        # 36 tests, including a synthetic end-to-end day and C++ against NumPy
make data        # NSE bhavcopies 2019 on (about 10 minutes), NIFTY and India VIX closes, then the database
make surfaces    # every daily surface, read day by day from the database (about 15 minutes on 4 cores)
make studies     # all tables in results/
make spreads     # put-spread backtest and the India VIX / skew timing test (results/put_spread_*.md)
make figures headline
make paper       # research note PDF (needs pandoc and TeX Live)
```

Data is cached in `data/` (or `$SMIRK_DATA_DIR`) and is not committed: per-year parquet files from the download, and `smirk.db`, a SQLite database built from them (about 600 MB for 2019 to 2026). Without `make cpp` everything runs on the NumPy solver and gives the same results. `requirements-lock.txt` pins the versions used for the committed results.

## Use it as a library

The download, cleaning and fitting code is packaged as `smirkvol` (the name `smirk` was taken on PyPI). It downloads NSE's files on your machine; no NSE data ships with it.

```bash
pip install smirkvol          # once it is on PyPI; until then: pip install git+https://github.com/PriyankaCreates/smirk
```

```python
import smirkvol as sv

day = sv.fetch_bhavcopy("2025-06-16", symbols=["NIFTY"])   # both NSE file layouts, one tidy table
spot = float(day["underlying"].dropna().iloc[0])
surface = sv.build_day(day, spot)                           # forwards, cleaning, IVs, SVI, SSVI, VIX-style vol
print(surface["day"]["atm_iv_30d"], surface["day"]["vix_replica"])
```

`fetch_range(start, end, symbols=None)` downloads every underlying over a date range. The research scripts in `scripts/` use the same package.

## Repo layout

```
src/smirkvol/
  nse.py          download and parse NSE F&O bhavcopies (legacy and UDiFF layouts)
  black.py        Black-76 prices, deltas and the implied-vol solver (C++ if built, NumPy otherwise)
  _iv.cpp         C++ implied-vol solver (pybind11): safeguarded Newton in log-vol
  db.py           SQLite storage: runs the SQL files below
  sql/            schema.sql, and the queries the pipeline uses (load_fo, surface_inputs, coverage, ...)
  forward.py      forwards and discount factors from put-call parity
  svi.py          raw SVI fit, butterfly and calendar arbitrage checks
  ssvi.py         arbitrage-free surface SVI
  vix.py          model-free variance and 30-day interpolation (India VIX rebuild)
  surface.py      one trading day: cleaning, fits, term structure, skew
  strategies.py   weekly option legs, Indian costs, forward realized variance
  spreads.py      put-spread backtest: strike selection, costs, margin, account simulation
  timing.py       expanding-window signal ranks for timing the spreads
  stats.py        Newey-West, HAC regression, block bootstrap
scripts/          download, build the database, build surfaces, run studies, figures, solver benchmark
results/          every table quoted above (csv + md) and key_numbers.json
paper/            research note (md + pdf)
```

## References

- Carr, P. and Wu, L. (2009). Variance risk premiums. *Review of Financial Studies*.
- CBOE (2019). *Cboe Volatility Index (VIX) white paper*.
- Derman, E. (1999). Regimes of volatility. *Risk*.
- Gatheral, J. (2004). A parsimonious arbitrage-free implied volatility parameterization. Presentation, Global Derivatives.
- Gatheral, J. and Jacquier, A. (2014). Arbitrage-free SVI volatility surfaces. *Quantitative Finance*.
- NSE. *India VIX computation methodology*.
- SEBI (1 October 2024). Measures to strengthen equity index derivatives framework for increased investor protection and market stability (circular).

## License

MIT
