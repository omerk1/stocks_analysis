# Earnings check (power loop step 2)

Exploration only; nothing here is a finding. Stock vs industry/sector fund, default settings, C2r match (date × relative-strength third), bps, 95% CI by block bootstrap over dates. Earnings days = raw `earnings_announcements.reaction_date` (the first session that can react to the report), read through 2021-12-31 only. An event's low counts as 'on earnings' if an earnings day falls within 2 bars of A's second swing low; 'in window' = an earnings day between the bar after entry and the window's end. Both events and controls are filtered the same way, then re-matched. Only events inside their ticker's span of earnings rows count as covered (from the first reaction date before the low to the last one on or after the signal): outside it, 'no earnings' would just mean no data. Removing events by what happens *inside* the window is not tradeable as is (earnings dates are known ahead, but the filter is an analysis cut, not a rule) and shrinks the 20-day sets the most.

## Coverage and how often the low came on earnings

| variant | smt events | smt covered | control covered | smt low on earnings | control low on earnings |
|---|---|---|---|---|---|
| bull_swing | 5,255 | 95% | 96% | 13% | 9% |
| bear_swing | 5,329 | 96% | 96% | 13% | 11% |

## Delta with earnings-touched events removed

| variant | h | set | smt share kept | ex-SPY (bps) | ex-SPY reading | fund-rel (bps) | fund-rel reading | dates |
|---|---|---|---|---|---|---|---|---|
| bull_swing | 5 | all covered | 100% | +5.1 [-19.5, +28.1] | inconclusive | -7.2 [-27.0, +11.7] | inconclusive | 544 |
| bull_swing | 5 | low not on earnings | 87% | +11.3 [-11.0, +32.3] | inconclusive | -3.6 [-25.0, +18.0] | inconclusive | 482 |
| bull_swing | 5 | no earnings at low or in window | 78% | +13.2 [-5.0, +34.2] | inconclusive | -2.9 [-27.8, +16.8] | inconclusive | 458 |
| bull_swing | 10 | all covered | 100% | -5.5 [-35.0, +21.5] | inconclusive | -8.0 [-35.7, +14.1] | inconclusive | 544 |
| bull_swing | 10 | low not on earnings | 87% | -1.4 [-38.1, +30.8] | inconclusive | -6.7 [-38.8, +15.8] | inconclusive | 482 |
| bull_swing | 10 | no earnings at low or in window | 70% | +8.8 [-24.8, +46.9] | inconclusive | +4.5 [-22.9, +27.5] | inconclusive | 428 |
| bull_swing | 20 | all covered | 100% | -11.1 [-96.7, +53.4] | inconclusive | -23.8 [-89.7, +34.5] | inconclusive | 544 |
| bull_swing | 20 | low not on earnings | 87% | -10.2 [-105.0, +56.6] | inconclusive | -24.4 [-100.7, +37.7] | inconclusive | 482 |
| bull_swing | 20 | no earnings at low or in window | 54% | -49.9 [-141.4, +28.8] | inconclusive | -40.8 [-104.7, +14.6] | inconclusive | 350 |
| bear_swing | 5 | all covered | 100% | +18.7 [+0.5, +36.4] | works against the signal | +1.2 [-13.2, +13.8] | dead | 801 |
| bear_swing | 5 | low not on earnings | 87% | +16.5 [-1.6, +33.9] | inconclusive | -3.6 [-22.2, +13.3] | inconclusive | 735 |
| bear_swing | 5 | no earnings at low or in window | 79% | +13.0 [-3.7, +29.6] | inconclusive | -8.2 [-25.3, +8.3] | inconclusive | 700 |
| bear_swing | 10 | all covered | 100% | -1.8 [-22.1, +16.4] | inconclusive | -12.8 [-30.3, +4.4] | inconclusive | 801 |
| bear_swing | 10 | low not on earnings | 87% | -7.5 [-30.3, +14.9] | inconclusive | -18.4 [-39.5, +1.1] | inconclusive | 735 |
| bear_swing | 10 | no earnings at low or in window | 71% | -10.2 [-35.4, +10.1] | inconclusive | -27.8 [-48.6, -10.0] | alive | 645 |
| bear_swing | 20 | all covered | 100% | +16.0 [-19.9, +50.4] | inconclusive | -6.8 [-35.9, +20.8] | inconclusive | 801 |
| bear_swing | 20 | low not on earnings | 87% | +10.2 [-24.1, +44.8] | inconclusive | -9.6 [-38.1, +18.6] | inconclusive | 734 |
| bear_swing | 20 | no earnings at low or in window | 54% | -19.4 [-70.7, +28.5] | inconclusive | -27.7 [-60.6, +5.4] | inconclusive | 510 |

