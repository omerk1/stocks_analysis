# Bigger universe: point-in-time liquid top 1,000 (power loop step 3)

Exploration only; nothing here is a finding. Universe: every common stock in `tickers` (listed and delisted) with total-return bars; on the first trading day of each month, the 1,000 with the highest median dollar volume over the 60 bars ending the day before, held for the month (trailing data only). Stock vs its industry/sector fund as before (today's classification, names without a sector left out). Delisted names exit at their last close when the listing table records a delisting within a month of the last bar. Relative strength = 126-bar return percentile within this universe. Default settings, C2r match (date × relative-strength third), bps, 95% CI by block bootstrap over dates (blocks of 40). Index-universe numbers for comparison: `fund_relative.md`. Cost 10 bps a trade; band ±20 bps. Names outside the S&P 500 are smaller and costlier to trade than the 10 bps large-cap tier assumes.

**Survivorship caveat:** `bars_1d` holds total-return bars for 4,145 of the 11,930 common stocks in `tickers`; most of the missing ones are delisted. Only 70 of the 1,841 ever-liquid names are flagged delisted, far fewer than 12 years of turnover in a top-1,000 list implies, so this universe leans to names that survived to be fetched. Events and controls are matched on the same date, so the bias hits both sides, but it is not the point-in-time universe the index study uses.

## Coverage

- common stocks with bars: 4,145
- ever in the liquid top 1,000 (2010–21), fund mapped: 1,841
- ever liquid but no sector/fund (left out): 1
- members per day with a fund (mean): 999
- of the ever-liquid, flagged delisted (exit at last close): 70
- of the ever-liquid, ever an S&P 500 / Nasdaq-100 member: 768

## Events

| variant | smt events | smt dates | control events | smt signals/yr | net at fund-rel 10d CI (bps) |
|---|---|---|---|---|---|
| bull_swing | 11,520 | 1,372 | 37,784 | 960 | [-26, +17] |
| bear_swing | 11,252 | 1,390 | 54,828 | 938 | [-3, +47] |

## C2r delta in bps

| variant | h | ex-SPY (bps) | ex-SPY width | ex-SPY reading | fund-rel (bps) | fund-rel width | fund-rel reading | dates | matched |
|---|---|---|---|---|---|---|---|---|---|
| bull_swing | 5 | +9.5 [-16.6, +36.5] | 53 | inconclusive | -2.1 [-17.5, +14.1] | 32 | dead | 797 | 73% |
| bull_swing | 10 | +9.1 [-21.5, +41.1] | 63 | inconclusive | +4.7 [-15.8, +27.1] | 43 | inconclusive | 794 | 73% |
| bull_swing | 20 | +18.3 [-33.3, +62.2] | 96 | inconclusive | +3.7 [-29.2, +36.8] | 66 | inconclusive | 793 | 73% |
| bear_swing | 5 | +2.8 [-16.9, +21.2] | 38 | inconclusive | -9.8 [-27.2, +7.1] | 34 | inconclusive | 1,147 | 86% |
| bear_swing | 10 | -24.1 [-50.0, +0.8] | 51 | inconclusive | -31.4 [-57.4, -7.1] | 50 | excludes 0, below cost | 1,146 | 86% |
| bear_swing | 20 | -5.8 [-50.3, +37.6] | 88 | inconclusive | -30.2 [-71.2, +7.7] | 79 | inconclusive | 1,143 | 86% |

