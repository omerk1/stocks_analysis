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

| variant | smt events | smt dates | control events | matched smt signals/yr (10d) | net at fund-rel 10d CI (bps) |
|---|---|---|---|---|---|
| bull_swing | 11,528 | 1,373 | 37,806 | 683 | [-26, +17] |
| bear_swing | 11,260 | 1,391 | 54,850 | 798 | [-3, +47] |

## C2r delta in bps

| variant | h | ex-SPY (bps) | ex-SPY width | ex-SPY reading | fund-rel (bps) | fund-rel width | fund-rel reading | dates | matched |
|---|---|---|---|---|---|---|---|---|---|
| bull_swing | 5 | +9.4 [-18.2, +38.7] | 57 | inconclusive | -1.8 [-17.4, +14.5] | 32 | dead | 797 | 73% |
| bull_swing | 10 | +8.6 [-23.6, +42.2] | 66 | inconclusive | +4.7 [-15.7, +26.9] | 43 | inconclusive | 794 | 73% |
| bull_swing | 20 | +16.2 [-33.4, +59.5] | 93 | inconclusive | +3.7 [-28.8, +36.4] | 65 | inconclusive | 793 | 73% |
| bear_swing | 5 | +3.2 [-16.7, +22.0] | 39 | inconclusive | -9.3 [-26.6, +7.6] | 34 | inconclusive | 1,148 | 86% |
| bear_swing | 10 | -23.1 [-48.4, +1.5] | 50 | inconclusive | -31.3 [-57.0, -7.1] | 50 | excludes 0, below cost | 1,147 | 86% |
| bear_swing | 20 | -5.6 [-46.1, +35.7] | 82 | inconclusive | -30.5 [-71.3, +7.4] | 79 | inconclusive | 1,144 | 86% |

