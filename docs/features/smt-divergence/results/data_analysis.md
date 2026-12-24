# Data analysis (exploration step 2)

Exploration only; nothing here is a finding. Signal dates 2010-01-01 → 2021-12-31, default settings L=5, R=2, Δt=3. `smt` = B diverged (held a higher low / lower high); `control` = B confirmed. Rows = events; dates = distinct signal dates (the real sample size, events bunch).

## Coverage

- Point-in-time S&P 500 / Nasdaq-100 members with total-return bars in the window: 689 tickers.
- Of those, with an industry or sector fund mapped: 688. Industry fund used for 186, sector SPDR for the rest. Unmapped = blank sector in `ticker_sector`.
- Average members per day: 473.

## Event counts (default settings)

| family | variant | side | rows | dates | rows/yr | smt share |
|---|---|---|---|---|---|---|
| index | bull_swing | smt | 365 | 77 | 30 | 14% |
| index | bull_swing | control | 2,282 | 165 | 190 |  |
| index | bull_20d | smt | 308 | 69 | 26 | 13% |
| index | bull_20d | control | 2,089 | 153 | 174 |  |
| index | bear_swing | smt | 472 | 137 | 39 | 11% |
| index | bear_swing | control | 3,987 | 380 | 332 |  |
| stock_vs_fund | bull_swing | smt | 5,255 | 1,055 | 438 | 22% |
| stock_vs_fund | bull_swing | control | 18,628 | 1,179 | 1,552 |  |
| stock_vs_fund | bull_20d | smt | 4,748 | 1,033 | 396 | 22% |
| stock_vs_fund | bull_20d | control | 17,049 | 1,135 | 1,421 |  |
| stock_vs_fund | bear_swing | smt | 5,329 | 1,095 | 444 | 16% |
| stock_vs_fund | bear_swing | control | 27,931 | 1,971 | 2,328 |  |
| stock_vs_spy | bull_swing | smt | 6,067 | 403 | 506 | 30% |
| stock_vs_spy | bull_swing | control | 13,984 | 351 | 1,165 |  |
| stock_vs_spy | bull_20d | smt | 5,500 | 402 | 458 | 30% |
| stock_vs_spy | bull_20d | control | 12,827 | 348 | 1,069 |  |
| stock_vs_spy | bear_swing | smt | 4,540 | 288 | 378 | 15% |
| stock_vs_spy | bear_swing | control | 25,921 | 818 | 2,160 |  |

## How events bunch (bull_swing, smt)

| family | dates | median rows/date | max rows/date | share of rows on busiest 5% of dates |
|---|---|---|---|---|
| index | 77 | 4 | 12 | 10% |
| stock_vs_fund | 1055 | 2 | 70 | 29% |
| stock_vs_spy | 403 | 5 | 248 | 34% |

## Splits (bull_swing): era, panic (VIX/VIX3M > 1), S&P breadth (% above 50-day MA, thirds)

Breadth here is the stored `breadth` table, which is built from current-bar names only (see design note); used as context, not as a matching variable.

| family | split | value | smt rows | smt dates | smt share |
|---|---|---|---|---|---|
| index | era | 2010-13 | 91 | 22 | 9% |
| index | era | 2014-17 | 147 | 26 | 17% |
| index | era | 2018-21 | 127 | 29 | 17% |
| index | panic | False | 362 | 76 | 16% |
| index | panic | True | 3 | 1 | 1% |
| index | breadth | low | 51 | 7 | 7% |
| index | breadth | mid | 205 | 37 | 13% |
| index | breadth | high | 109 | 33 | 31% |
| stock_vs_fund | era | 2010-13 | 1,483 | 314 | 20% |
| stock_vs_fund | era | 2014-17 | 1,616 | 350 | 21% |
| stock_vs_fund | era | 2018-21 | 2,156 | 391 | 25% |
| stock_vs_fund | panic | False | 4,985 | 1,011 | 25% |
| stock_vs_fund | panic | True | 270 | 44 | 7% |
| stock_vs_fund | breadth | low | 516 | 77 | 9% |
| stock_vs_fund | breadth | mid | 2,670 | 461 | 22% |
| stock_vs_fund | breadth | high | 2,069 | 517 | 36% |
| stock_vs_spy | era | 2010-13 | 1,581 | 115 | 23% |
| stock_vs_spy | era | 2014-17 | 2,283 | 152 | 34% |
| stock_vs_spy | era | 2018-21 | 2,203 | 136 | 34% |
| stock_vs_spy | panic | False | 5,800 | 388 | 35% |
| stock_vs_spy | panic | True | 267 | 15 | 8% |
| stock_vs_spy | breadth | low | 500 | 16 | 10% |
| stock_vs_spy | breadth | mid | 3,249 | 200 | 29% |
| stock_vs_spy | breadth | high | 2,318 | 187 | 62% |

## How much has already happened by the entry close

Move of A's close at entry away from its swing extreme, in ATR (positive = in the signal's direction). The swing needs R bars to confirm and the entry is one bar later.

| family | variant | side | median bars swing→entry | median move off swing by entry (ATR) | p75 |
|---|---|---|---|---|---|
| index | bull_swing | smt | 3 | 1.69 | 2.42 |
| index | bull_swing | control | 3 | 2.08 | 2.59 |
| index | bull_20d | smt | 3 | 1.56 | 2.26 |
| index | bull_20d | control | 3 | 2.10 | 2.58 |
| index | bear_swing | smt | 3 | 1.08 | 1.90 |
| index | bear_swing | control | 3 | 1.10 | 1.86 |
| stock_vs_fund | bull_swing | smt | 3 | 1.38 | 2.04 |
| stock_vs_fund | bull_swing | control | 3 | 1.58 | 2.24 |
| stock_vs_fund | bull_20d | smt | 3 | 1.38 | 2.03 |
| stock_vs_fund | bull_20d | control | 3 | 1.58 | 2.24 |
| stock_vs_fund | bear_swing | smt | 3 | 1.20 | 2.02 |
| stock_vs_fund | bear_swing | control | 3 | 1.21 | 1.92 |
| stock_vs_spy | bull_swing | smt | 3 | 1.37 | 2.03 |
| stock_vs_spy | bull_swing | control | 3 | 1.69 | 2.35 |
| stock_vs_spy | bull_20d | smt | 3 | 1.36 | 2.02 |
| stock_vs_spy | bull_20d | control | 3 | 1.69 | 2.35 |
| stock_vs_spy | bear_swing | smt | 3 | 1.34 | 2.17 |
| stock_vs_spy | bear_swing | control | 3 | 1.26 | 1.99 |

## Index pairs: 20-day return correlation (the original design's 0.75 switch)

| pair | median 20d corr | days below 0.75 |
|---|---|---|
| SPY/DIA | 0.96 | 1.8% |
| SPY/QQQ | 0.92 | 5.5% |
| SPY/IWM | 0.88 | 13.8% |
| SPY/RSP | 0.98 | 1.6% |
| SPY/MDY | 0.92 | 6.0% |
| SPY/IJR | 0.87 | 17.4% |
| DIA/QQQ | 0.84 | 29.8% |
| DIA/IWM | 0.84 | 29.6% |
| DIA/RSP | 0.94 | 3.5% |
| DIA/MDY | 0.88 | 16.0% |
| DIA/IJR | 0.84 | 29.1% |
| QQQ/IWM | 0.83 | 35.1% |
| QQQ/RSP | 0.87 | 26.9% |
| QQQ/MDY | 0.83 | 32.1% |
| QQQ/IJR | 0.80 | 39.8% |
| IWM/RSP | 0.92 | 4.2% |
| IWM/MDY | 0.96 | 0.0% |
| IWM/IJR | 0.99 | 0.0% |
| RSP/MDY | 0.96 | 0.1% |
| RSP/IJR | 0.91 | 5.9% |
| MDY/IJR | 0.96 | 0.6% |

## Counts over the settings grid (bull_swing, smt)

| L | R | Δt | index rows | index dates | stock_vs_fund rows | stock_vs_fund dates | stock_vs_spy rows | stock_vs_spy dates |
|---|---|---|---|---|---|---|---|---|
| 3 | 2 | 0 | 353 | 81 | 3,094 | 697 | 2,800 | 203 |
| 3 | 2 | 1 | 485 | 101 | 6,195 | 1,112 | 6,759 | 406 |
| 3 | 2 | 3 | 643 | 122 | 10,816 | 1,573 | 13,366 | 705 |
| 3 | 3 | 0 | 345 | 85 | 2,823 | 652 | 2,723 | 201 |
| 3 | 3 | 1 | 472 | 105 | 5,586 | 1,043 | 6,354 | 393 |
| 3 | 3 | 3 | 641 | 126 | 10,149 | 1,506 | 12,765 | 699 |
| 5 | 2 | 0 | 209 | 53 | 1,562 | 442 | 1,463 | 121 |
| 5 | 2 | 1 | 287 | 64 | 3,026 | 723 | 3,159 | 234 |
| 5 | 2 | 3 | 365 | 77 | 5,255 | 1,055 | 6,067 | 403 |
| 5 | 3 | 0 | 208 | 56 | 1,563 | 421 | 1,530 | 118 |
| 5 | 3 | 1 | 285 | 67 | 2,950 | 700 | 3,259 | 229 |
| 5 | 3 | 3 | 387 | 82 | 5,287 | 1,039 | 6,304 | 411 |
| 10 | 2 | 0 | 86 | 23 | 656 | 200 | 497 | 59 |
| 10 | 2 | 1 | 117 | 26 | 1,130 | 334 | 1,056 | 114 |
| 10 | 2 | 3 | 135 | 30 | 1,825 | 494 | 1,889 | 184 |
| 10 | 3 | 0 | 83 | 23 | 720 | 213 | 539 | 61 |
| 10 | 3 | 1 | 113 | 26 | 1,175 | 340 | 1,090 | 116 |
| 10 | 3 | 3 | 142 | 31 | 1,950 | 503 | 2,079 | 190 |

