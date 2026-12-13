# Final measurement: liquid universe, fund-relative outcome (power loop step 5)

Exploration only; nothing here is a finding. Chosen by CI width in steps 1–3, not by the estimate: the point-in-time liquid top-1,000 universe (`liquid_universe.md`, survivorship caveat there) and the outcome net of beta × the stock's own fund (`fund_relative.md`). Stock vs industry/sector fund, C2r match (date × relative-strength third), 95% CI by block bootstrap over dates (blocks of 40 event dates). Reading as before: dead = whole CI inside ±20 bps; alive = whole CI beyond the 10 bps cost in the signal's direction (bear as a short).

## Main cells (default L=5, R=2, Δt=3)

| variant | h | delta (bps) | delta (ATR) | events | dates | matched | reading |
|---|---|---|---|---|---|---|---|
| bull_swing | 5 | -2.1 [-17.5, +14.1] | -0.009 [-0.062, +0.046] | 8,288 | 797 | 73% | dead |
| bull_swing | 10 | +4.7 [-15.8, +27.1] | -0.001 [-0.074, +0.079] | 8,189 | 794 | 73% | inconclusive |
| bull_swing | 20 | +3.7 [-29.2, +36.8] | -0.003 [-0.139, +0.133] | 8,188 | 793 | 73% | inconclusive |
| bull_20d | 5 | +3.4 [-13.9, +22.3] | +0.009 [-0.049, +0.067] | 7,456 | 755 | 72% | inconclusive |
| bull_20d | 10 | +7.7 [-9.1, +25.4] | +0.016 [-0.050, +0.084] | 7,358 | 752 | 72% | inconclusive |
| bull_20d | 20 | +11.3 [-21.5, +48.4] | +0.031 [-0.111, +0.179] | 7,357 | 751 | 72% | inconclusive |
| bear_swing | 5 | -9.8 [-27.2, +7.1] | -0.032 [-0.095, +0.026] | 9,573 | 1,147 | 86% | inconclusive |
| bear_swing | 10 | -31.4 [-57.4, -7.1] | -0.095 [-0.175, -0.020] | 9,566 | 1,146 | 86% | excludes 0, below cost |
| bear_swing | 20 | -30.2 [-71.2, +7.7] | -0.077 [-0.203, +0.049] | 9,549 | 1,143 | 86% | inconclusive |

## Costs (10-day horizon)

CI ends in the signal's own direction minus the cost per trade. 10 bps is the large-cap tier; this universe reaches into mid caps, so 20 bps is shown too.

| variant | signals/yr | cost/trade (bps) | net at CI low (bps) | net at CI high (bps) |
|---|---|---|---|---|
| bull_swing | 960 | 10 | -26 | +17 |
| bull_swing | 960 | 20 | -36 | +7 |
| bull_20d | 872 | 10 | -19 | +15 |
| bull_20d | 872 | 20 | -29 | +5 |
| bear_swing | 938 | 10 | -3 | +47 |
| bear_swing | 938 | 20 | -13 | +37 |

## Distribution shape, 10-day fund-relative return in ATR (description only)

| variant | set | rows | dates | mean | date-SE | median | hit | win/loss | skew |
|---|---|---|---|---|---|---|---|---|---|
| bull_swing | smt | 11,272 | 1,360 | -0.003 | 0.039 | -0.029 | 49.3% | 1.02 | -0.13 |
| bull_swing | control | 37,265 | 1,423 | +0.024 | 0.031 | +0.010 | 50.3% | 1.03 | +0.38 |
| bull_20d | smt | 10,229 | 1,342 | +0.002 | 0.040 | -0.030 | 49.3% | 1.03 | -0.02 |
| bull_20d | control | 34,093 | 1,371 | +0.026 | 0.033 | +0.012 | 50.4% | 1.03 | +0.44 |
| bear_swing | smt | 11,112 | 1,382 | -0.040 | 0.034 | -0.036 | 49.1% | 0.98 | -0.07 |
| bear_swing | control | 54,266 | 2,173 | +0.006 | 0.021 | -0.003 | 49.9% | 1.01 | +2.35 |

## Plateau check: the fixed 18-setting grid

Bps, fund-relative, C2r. Bear: a working signal is negative. The bullish reading is shown per cell; the question is whether neighbours agree, not which cell is best. Dates = matched dates at 10 days.

| L | R | Δt | bull 5d | bull 5d reading | bull 10d | bull 10d reading | bull dates | bear 5d | bear 10d | bear dates |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 2 | 0 | -4 [-34.4, +21.4] | inconclusive | -17.2 [-71.2, +25.9] | inconclusive | 447 | -17.2 [-43.7, +7.2] | -27.1 [-67, +9.4] | 525 |
| 3 | 2 | 1 | +6.2 [-6.4, +20.5] | inconclusive | +3.5 [-18.4, +25.2] | inconclusive | 819 | -3.8 [-15.7, +8.3] | -16.1 [-38, +6] | 1,013 |
| 3 | 2 | 3 | +9.3 [-3, +22.7] | inconclusive | +3.9 [-15.8, +24.5] | inconclusive | 1,255 | -6.1 [-17.1, +4.3] | -19 [-36.9, -1.4] | 1,555 |
| 3 | 3 | 0 | -11.3 [-32.8, +9.9] | inconclusive | -0.2 [-40.2, +47.1] | inconclusive | 402 | -12.2 [-38.5, +18.8] | -25.4 [-64.8, +18.7] | 435 |
| 3 | 3 | 1 | -4.5 [-22.9, +16.6] | inconclusive | -9.4 [-47.3, +33] | inconclusive | 698 | -14.7 [-26.5, -1.5] | -21.9 [-42.9, -0] | 858 |
| 3 | 3 | 3 | -7.3 [-17.5, +2.6] | dead | -18.7 [-36, +0.5] | inconclusive | 1,105 | -15.9 [-29.4, -1.2] | -30.1 [-55.7, -4.4] | 1,370 |
| 5 | 2 | 0 | -4.6 [-32.5, +21.2] | inconclusive | +7.7 [-32.2, +40.8] | inconclusive | 265 | -20.3 [-70.2, +26.2] | -28.3 [-94.7, +39.5] | 329 |
| 5 | 2 | 1 | +3.8 [-15.4, +27.3] | inconclusive | +32.3 [-13.4, +81.2] | inconclusive | 460 | -11.7 [-32.9, +9.2] | -27.3 [-67.9, +8.8] | 707 |
| 5 | 2 | 3 | -2.1 [-17.5, +14.1] | dead | +4.7 [-15.8, +27.1] | inconclusive | 794 | -9.8 [-27.2, +7.1] | -31.4 [-57.4, -7.1] | 1,146 |
| 5 | 3 | 0 | +17.1 [-4.8, +41.7] | inconclusive | +30.2 [-26.9, +82] | inconclusive | 253 | -15.5 [-59.1, +23.9] | -10.3 [-73.5, +48.2] | 296 |
| 5 | 3 | 1 | +3 [-13.3, +23] | inconclusive | +12.2 [-33.5, +58.8] | inconclusive | 431 | -4 [-20.3, +15.6] | -13.6 [-47.4, +22.7] | 613 |
| 5 | 3 | 3 | -4.9 [-23.1, +13] | inconclusive | -15 [-45.4, +17.6] | inconclusive | 720 | -18.3 [-38.7, +2.9] | -32.6 [-66.2, -4.1] | 1,025 |
| 10 | 2 | 0 | +0.6 (no CI) | no CI (too few dates) | -27.1 (no CI) | no CI (too few dates) | 115 | -18.4 (no CI) | -58.3 (no CI) | 128 |
| 10 | 2 | 1 | +10.6 [-42.5, +67] | inconclusive | -18.4 [-127, +77.8] | inconclusive | 195 | +5.5 [-25.5, +46.6] | -31.4 [-70.7, +12.9] | 316 |
| 10 | 2 | 3 | -2.8 [-40.2, +30] | inconclusive | -16.4 [-80.5, +39.3] | inconclusive | 301 | -11.9 [-30.2, +7.9] | -47 [-72.5, -18.6] | 562 |
| 10 | 3 | 0 | +20.4 (no CI) | no CI (too few dates) | +31.4 (no CI) | no CI (too few dates) | 120 | -15.3 (no CI) | -66.6 (no CI) | 131 |
| 10 | 3 | 1 | +12.6 [-33, +58.9] | inconclusive | +8.9 [-91.1, +83.5] | inconclusive | 198 | +10.3 [-25.1, +52.7] | -15.8 [-69.9, +49.8] | 289 |
| 10 | 3 | 3 | +10.4 [-25.8, +44] | inconclusive | -1.9 [-102.8, +83.7] | inconclusive | 316 | -1.5 [-30.5, +26.3] | -29.5 [-62.5, +3.6] | 522 |

