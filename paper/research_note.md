---
title: "Where Is the Volatility Premium in NIFTY Options? Evidence from Daily Arbitrage-Free Surfaces, 2019--2026"
author: '`Priyanka Banik\thanks{Code and data pipeline: \url{https://github.com/PriyankaCreates/smirk}}\\[2pt] \normalsize Birla Institute of Technology and Science, Pilani`{=latex}'
author-meta: "Priyanka Banik"
date: "30 December 2026"
abstract: |
  I build an implied volatility surface for every NSE trading day from January 2019 to December 2026 (1,968 days, 453,008 cleaned NIFTY option quotes) using only the exchange's public end-of-day files. Forwards come from put-call parity, quotes that violate static arbitrage are removed, each expiry is fitted with SVI and each day with an arbitrage-free SSVI surface. The surface reproduces India VIX with a correlation of 0.997 and a mean absolute error of 0.47 vol points. I then ask where NIFTY's volatility premium sits. Weekly at-the-money straddles were fairly priced: over 409 weekly expiries they collected 0.98 times what they paid out, and ATM implied variance was 1.01 times realized variance. The premium is in the out-of-the-money puts: 30-day model-free implied variance (India VIX) was 1.17 times realized against 1.03 for ATM (1.42 against 1.21 outside the COVID crash). SEBI's November 2024 curbs on index derivatives left ATM pricing unchanged.
documentclass: article
fontsize: 11pt
geometry: margin=1in
fontfamily: lmodern
numbersections: true
colorlinks: true
linkcolor: black
urlcolor: black
citecolor: black
header-includes:
  - \makeatletter\def\fps@figure{!htbp}\makeatother
  - \usepackage{flafter}
  - \usepackage[font=small,labelfont=bf]{caption}
  - \setlength{\LTcapwidth}{\textwidth}
---
# Question

Indian retail traders buy weekly index options in very large numbers, and SEBI's 2024 study found most of them lose money. A common inference is that weekly options are overpriced, so that selling them earns a premium. Option prices can be expensive in two different ways: at the money, where a straddle bets on the size of the move, or in the wings, where an out-of-the-money put insures against a crash. These have different economics and different risks, and public NSE data is enough to tell them apart.

# Data

NSE publishes one F&O bhavcopy per day: for each contract the open, high, low, close and settlement prices, contracts traded and open interest. I keep the NIFTY index options and futures from the legacy format (to 5 July 2024) and the UDiFF format (from 8 July 2024). Closing prices in F&O are the volume-weighted average of the last 30 minutes, which lines up with the index close used for settlement. India VIX and NIFTY closes come from Yahoo Finance; the NIFTY closes match NSE's underlying price exactly.

# Building the surface

For each day and expiry:

1. **Forward.** From put-call parity, $C(K) - P(K) = D\,(F - K)$: the median of $K + (C - P)/D$ over strikes within 6% of the futures price where both legs traded, refined with weights near the money, with $D$ from a flat 6.5% rate. Monthly forwards from parity sit a median 2.1 bp from the futures close.
2. **Quotes.** Out-of-the-money options with at least 5 contracts traded, a price of at least 0.50 rupees and $|\Delta| \ge 0.02$.
3. **Static arbitrage.** Mapped to calls by parity, prices must fall with strike, by no more than the strike step, and be convex, within a tick-sized tolerance. 19% of traded quotes fail, nearly all far-wing contracts stuck near a 2 rupee floor.
4. **SVI.** With log-moneyness $k = \ln(K/F)$ and total implied variance $w(k) = \sigma_{\mathrm{BS}}^2(k)\,T$, each expiry with at least 6 quotes is fitted with raw SVI (Gatheral, 2004),
   $$w(k) = a + b\left\{\rho\,(k - m) + \sqrt{(k - m)^2 + s^2}\right\},$$
   in volatility space with a robust loss. Median error 0.21 vol points. Butterfly arbitrage (Gatheral's $g(k) < 0$) appears in 0.3% of smiles, calendar arbitrage in 1.6% of neighbouring pairs.
5. **SSVI.** Each day is also fitted with a single SSVI surface (Gatheral and Jacquier, 2014),
   $$w(k, \theta_t) = \frac{\theta_t}{2}\left\{1 + \rho\,\varphi(\theta_t)\,k + \sqrt{\left(\varphi(\theta_t)\,k + \rho\right)^2 + 1 - \rho^2}\right\}, \qquad \varphi(\theta) = \frac{\eta}{\theta^{\gamma}(1 + \theta)^{1 - \gamma}},$$
   where $\theta_t$ is the at-the-money total variance of expiry $t$. With this power-law $\varphi$ the surface is free of static arbitrage by construction. Its median error is 0.65 vol points, higher than for the separate SVI smiles, because one set of parameters cannot follow NIFTY's steep short-dated put skew as closely.

![NIFTY implied volatility on 28 December 2026. Left: traded, arbitrage-cleaned closing quotes (dots) and the SVI fit for each expiry up to 120 days (lines). Right: the surface, with total variance interpolated linearly in time between fitted expiries; blank where no strikes traded.](../figures/surface_example.png){width=95%}

**Validation.** The CBOE model-free variance for an expiry $T$ is
$$\sigma^2 = \frac{2}{T}\sum_i \frac{\Delta K_i}{K_i^2}\,\frac{Q(K_i)}{D} - \frac{1}{T}\left(\frac{F}{K_0} - 1\right)^2,$$
where $Q(K_i)$ is the out-of-the-money option price at strike $K_i$ and $K_0$ is the first strike at or below $F$. Applying it to the two nearest monthly expiries and interpolating to 30 days rebuilds India VIX with a correlation of 0.997 in levels and 0.92 in daily changes. The rebuild runs 0.45 points low on average because the bhavcopy has thinner far wings than the live quotes NSE uses.

![India VIX rebuilt from bhavcopy closing prices with the CBOE model-free formula on the two nearest monthly expiries, against the official index (left), and the distribution of daily differences (right).](../figures/vix_rebuild.png){width=95%}

# Where the premium sits

Each week, at the close of one weekly expiry, I sell the next weekly's ATM straddle and, separately, its 10- and 25-delta puts and calls, and hold them to cash settlement. The 409 holding periods do not overlap. Costs are STT on the sale, NSE transaction charges with GST, and 1% of premium for slippage. For each leg I report the ratio $\sum_j \Pi_j / \sum_j X_j$ of total premium collected to total payoff at expiry over all weeks $j$.

| leg           |   weeks |   $K/F$ |   ratio |   CI low |   CI high |   P&L % |     $t$ |
|:--------------|--------:|------:|--------:|---------:|----------:|--------:|------:|
| 10-delta put  |     406 |  0.97 |    1.33 |     0.89 |      2.23 |   23.56 |  0.86 |
| 25-delta put  |     409 |  0.99 |    1.12 |     0.87 |      1.52 |    9.45 |  0.65 |
| ATM straddle  |     409 |  1.00 |    0.98 |     0.91 |      1.06 |   $-2.85$ | $-0.65$ |
| 25-delta call |     409 |  1.01 |    0.88 |     0.72 |      1.13 |  $-14.14$ | $-1.33$ |
| 10-delta call |     409 |  1.03 |    0.86 |     0.60 |      1.34 |  $-17.70$ | $-0.95$ |

Table: Weekly option legs, all 409 weeks. $K/F$: strike over forward. Ratio: premium collected over payoff at expiry. CI: 95% moving-block bootstrap interval for the ratio. P&L %: after costs, in percent of premium. $t$: Newey-West $t$-statistic.

![Weekly option legs sold at the close of each weekly expiry and held to settlement, February 2019 to December 2026. Left: premium collected divided by payoff at expiry, with 95% moving-block bootstrap intervals. Right: cumulative P&L after STT, exchange fees and 1% slippage, in percent of the index.](../figures/headline.png){width=95%}

The straddle collected 0.98 rupees per rupee of payout, with an interval that sits around 1. It won 55% of weeks and still lost money after costs, because the losing weeks are large. Puts collected more than they paid and calls less, a pattern that fits an index that mostly rose (calls were cheap in hindsight) and crashed once (puts paid out in March 2020).

A comparison of implied with realized variance, which does not depend on a choice of strikes, gives the same result (Table 2). The variance ratio is the mean implied variance divided by the mean variance subsequently realized over the same horizon.

| horizon           | implied                |   IV % |   RV % |   var ratio |    $t$ |
|:------------------|:-----------------------|-------:|-------:|------------:|-----:|
| 1 week            | ATM implied vol        |  17.36 |  17.29 |        1.01 | 0.10 |
| 1 week            | model-free             |  18.30 |  17.29 |        1.12 | 1.32 |
| 30 days           | ATM implied vol        |  17.23 |  17.02 |        1.03 | 0.16 |
| 30 days           | India VIX (model-free) |  18.46 |  17.04 |        1.17 | 1.02 |
| 1 week, ex COVID  | ATM implied vol        |  14.91 |  14.22 |        1.10 | 1.78 |
| 1 week, ex COVID  | model-free             |  15.85 |  14.22 |        1.24 | 4.11 |
| 30 days, ex COVID | ATM implied vol        |  15.48 |  14.09 |        1.21 | 3.31 |
| 30 days, ex COVID | India VIX (model-free) |  16.77 |  14.09 |        1.42 | 6.03 |

Table: Implied against realized variance. IV and RV are root-mean-square implied and realized volatility; var ratio is mean implied over mean realized variance; $t$ is the Newey-West $t$-statistic of the variance gap. Ex COVID excludes February to May 2020.

Over the full sample, ATM implied variance is within a few percent of what the index delivered; across all strikes it is 12% to 17% higher. Outside the COVID crash, ATM options did carry a premium (1.10 weekly, 1.21 over 30 days), but over the full sample the crash offsets it. The premium measured across all strikes is roughly twice as large and remains positive when the crash is included, which indicates that most of NIFTY's volatility premium is compensation for crash risk.

# SEBI's curbs

From 20 November 2024 SEBI allowed one weekly index expiry per exchange, raised the minimum contract size and added an extra margin on expiry day, with more measures from February and April 2025. If retail demand had pushed weekly prices up, these rules should have lowered them.

| leg           | period       |   weeks |   ratio |   CI low |   CI high |     $t$ |
|:--------------|:-------------|--------:|--------:|---------:|----------:|------:|
| 10-delta put  | before curbs |     297 |    1.08 |     0.69 |      2.02 |  0.24 |
| 10-delta put  | after curbs  |     109 |    2.51 |     1.27 |      7.58 |  3.21 |
| 25-delta put  | before curbs |     300 |    1.08 |     0.78 |      1.58 |  0.42 |
| 25-delta put  | after curbs  |     109 |    1.20 |     0.84 |      1.82 |  1.02 |
| ATM straddle  | before curbs |     300 |    0.98 |     0.89 |      1.07 | $-0.56$ |
| ATM straddle  | after curbs  |     109 |    0.99 |     0.87 |      1.14 | $-0.35$ |
| 25-delta call | before curbs |     300 |    0.88 |     0.70 |      1.13 | $-1.24$ |
| 25-delta call | after curbs  |     109 |    0.90 |     0.60 |      1.66 | $-0.53$ |
| 10-delta call | before curbs |     300 |    0.90 |     0.62 |      1.44 | $-0.72$ |
| 10-delta call | after curbs  |     109 |    0.78 |     0.41 |      2.16 | $-0.63$ |

Table: Weekly option legs before and after SEBI's curbs of 20 November 2024. Columns as in Table 1.

ATM pricing did not change (0.98 before, 0.99 after; $t = 0.1$ for the difference in weekly P&L). Far out-of-the-money puts look more expensive after the curbs, but the 109 weeks since contain no crash. Put sellers earn the most in a sample without a crash, so this difference is not evidence of a change in pricing.

# Smile dynamics

| period       |   days |   $\beta$ |     $t$ |   $R^2$ |   per 1% rise |   per 1% fall |
|:-------------|-------:|-------:|------:|-----:|--------------:|--------------:|
| all          |   1966 |   1.49 | 18.83 | 0.56 |         $-0.85$ |          1.28 |
| before curbs |   1447 |   1.46 | 16.63 | 0.57 |         $-0.87$ |          1.27 |
| after curbs  |    519 |   1.71 |  9.43 | 0.53 |         $-0.77$ |          1.43 |

Table: Daily change in 30-day ATM implied volatility regressed on the change implied by a sticky-strike smile ($\beta$), with Newey-West $t$-statistics, and the average move in vol points per 1% rise or fall in NIFTY.

I regress the daily change in 30-day ATM implied volatility on the change a sticky-strike smile would imply,
$$\Delta\sigma_t = \alpha + \beta\,\Delta\sigma_t^{\mathrm{SS}} + \varepsilon_t, \qquad \Delta\sigma_t^{\mathrm{SS}} = \left.\frac{\partial \sigma_{t-1}}{\partial k}\right|_{k=0} r_t,$$
where $r_t$ is the daily log return of NIFTY (Table 4). When NIFTY moves, 30-day ATM vol moves $\beta = 1.49$ times the amount implied by sliding along the previous day's smile, between sticky strike (1) and the local-volatility benchmark (about 2; Derman, 1999). Vol rises 1.28 points for each 1% fall and falls 0.85 points for each 1% rise. For hedging, this means a sticky-strike assumption understates how much the value of a NIFTY put rises through volatility in a sell-off.

# Limitations

The bhavcopy has closing prices, not bid and ask, so trades are assumed at the close plus slippage; this is reasonable for ATM weeklies and weaker for 10-delta options. Margin is not modelled. The sample has one crash, which dominates every out-of-the-money result. Weekly expiries moved from Thursday to Tuesday in September 2025, so a few holding periods are 5, 6 or 8 days. Discounting uses a flat 6.5% rate; moving it by 3 percentage points changes a 30-day ATM implied vol by about 0.03 vol points.

# References {-}

Carr, P. and Wu, L. (2009). Variance risk premiums. *Review of Financial Studies* 22(3).

CBOE (2019). Cboe Volatility Index white paper.

Derman, E. (1999). Regimes of volatility. *Risk* 12(4).

Gatheral, J. (2004). A parsimonious arbitrage-free implied volatility parameterization. Global Derivatives.

Gatheral, J. and Jacquier, A. (2014). Arbitrage-free SVI volatility surfaces. *Quantitative Finance* 14(1).

NSE. India VIX computation methodology.

SEBI (1 October 2024). Measures to strengthen equity index derivatives framework for increased investor protection and market stability.

