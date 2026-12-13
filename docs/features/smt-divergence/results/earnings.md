# Earnings check (power loop step 2)

Exploration only; nothing here is a finding. Stock vs industry/sector fund, default settings, C2r match (date × relative-strength third), bps, 95% CI by block bootstrap over dates. Earnings days = raw `earnings_announcements.reaction_date` (the first session that can react to the report), read through 2021-12-31 only. An event's low counts as 'on earnings' if an earnings day falls within 2 bars of A's second swing low; 'in window' = an earnings day between the bar after entry and the window's end. Both events and controls are filtered the same way, then re-matched. Only tickers with earnings rows are used (coverage below; ~97% of events, so the restriction itself changes little). Removing events by what happens *inside* the window is not tradeable as is (earnings dates are known ahead, but the filter is an analysis cut, not a rule) and shrinks the 20-day sets the most.

## Coverage and how often the low came on earnings

| variant | smt events | smt covered | control covered | smt low on earnings | control low on earnings |
|---|---|---|---|---|---|
| bull_swing | 5,255 | 97% | 98% | 13% | 9% |
| bear_swing | 5,329 | 98% | 98% | 13% | 11% |

## Delta with earnings-touched events removed

| variant | h | set | smt share kept | ex-SPY (bps) | ex-SPY reading | fund-rel (bps) | fund-rel reading | dates |
|---|---|---|---|---|---|---|---|---|
| bull_swing | 5 | all covered | 100% | +7.0 [-13.2, +25.5] | inconclusive | -7.1 [-24.3, +9.3] | inconclusive | 556 |
| bull_swing | 5 | low not on earnings | 87% | +13.2 [-7.6, +32.6] | inconclusive | -3.7 [-23.8, +15.4] | inconclusive | 493 |
| bull_swing | 5 | no earnings at low or in window | 78% | +15.3 [-6.0, +34.5] | inconclusive | -3.0 [-28.3, +16.8] | inconclusive | 470 |
| bull_swing | 10 | all covered | 100% | -4.7 [-37.8, +24.6] | inconclusive | -8.3 [-37.4, +15.4] | inconclusive | 553 |
| bull_swing | 10 | low not on earnings | 87% | -0.1 [-36.7, +32.2] | inconclusive | -6.6 [-40.3, +17.1] | inconclusive | 490 |
| bull_swing | 10 | no earnings at low or in window | 71% | +9.7 [-34.5, +59.4] | inconclusive | +3.3 [-26.1, +33.4] | inconclusive | 436 |
| bull_swing | 20 | all covered | 100% | -7.6 [-96.0, +57.8] | inconclusive | -22.4 [-92.3, +36.4] | inconclusive | 552 |
| bull_swing | 20 | low not on earnings | 87% | -5.8 [-100.2, +59.6] | inconclusive | -21.9 [-101.0, +40.4] | inconclusive | 489 |
| bull_swing | 20 | no earnings at low or in window | 55% | -46.4 [-137.8, +20.1] | inconclusive | -41.3 [-99.0, +9.2] | inconclusive | 358 |
| bear_swing | 5 | all covered | 100% | +17.9 [+1.7, +33.1] | works against the signal | +2.0 [-12.5, +14.8] | dead | 813 |
| bear_swing | 5 | low not on earnings | 87% | +15.8 [-2.3, +33.5] | inconclusive | -2.8 [-20.3, +13.7] | inconclusive | 746 |
| bear_swing | 5 | no earnings at low or in window | 79% | +11.5 [-6.1, +30.0] | inconclusive | -8.1 [-23.9, +7.6] | inconclusive | 712 |
| bear_swing | 10 | all covered | 100% | -2.5 [-25.1, +19.6] | inconclusive | -11.0 [-28.7, +6.5] | inconclusive | 812 |
| bear_swing | 10 | low not on earnings | 87% | -8.1 [-29.9, +13.8] | inconclusive | -16.4 [-35.6, +2.8] | inconclusive | 745 |
| bear_swing | 10 | no earnings at low or in window | 72% | -12.0 [-31.1, +5.1] | inconclusive | -26.7 [-48.4, -7.2] | excludes 0, below cost | 656 |
| bear_swing | 20 | all covered | 100% | +20.2 [-16.9, +55.3] | inconclusive | -2.6 [-30.8, +24.8] | inconclusive | 810 |
| bear_swing | 20 | low not on earnings | 87% | +13.8 [-19.7, +46.1] | inconclusive | -6.8 [-35.7, +23.2] | inconclusive | 742 |
| bear_swing | 20 | no earnings at low or in window | 55% | -15.0 [-55.8, +23.7] | inconclusive | -25.7 [-54.8, +4.6] | inconclusive | 520 |

