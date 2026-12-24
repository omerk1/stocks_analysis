# Final measurement: liquid universe, fund-relative outcome (power loop step 5)

Exploration only; nothing here is a finding. Chosen by CI width in steps 1–3, not by the estimate: the point-in-time liquid top-1,000 universe (`liquid_universe.md`, survivorship caveat there) and the outcome net of beta × the stock's own fund (`fund_relative.md`). Stock vs industry/sector fund, C2r match (date × relative-strength third), 95% CI by block bootstrap over dates (blocks of 40 event dates). Reading as before: dead = whole CI inside ±20 bps; alive = whole CI beyond the 10 bps cost in the signal's direction (bear as a short).

## Main cells (default L=5, R=2, Δt=3)

| variant | h | delta (bps) | delta (ATR) | events | dates | matched | reading |
|---|---|---|---|---|---|---|---|
| bull_swing | 5 | -1.8 [-17.4, +14.5] | -0.008 [-0.061, +0.047] | 8,295 | 797 | 73% | dead |
| bull_swing | 10 | +4.7 [-15.7, +26.9] | -0.001 [-0.074, +0.079] | 8,196 | 794 | 73% | inconclusive |
| bull_swing | 20 | +3.7 [-28.8, +36.4] | -0.003 [-0.139, +0.133] | 8,195 | 793 | 73% | inconclusive |
| bull_20d | 5 | +3.8 [-13.6, +22.6] | +0.010 [-0.048, +0.068] | 7,463 | 755 | 72% | inconclusive |
| bull_20d | 10 | +7.8 [-9.0, +25.7] | +0.017 [-0.050, +0.086] | 7,365 | 752 | 72% | inconclusive |
| bull_20d | 20 | +11.7 [-21.5, +48.7] | +0.034 [-0.109, +0.181] | 7,364 | 751 | 72% | inconclusive |
| bear_swing | 5 | -9.3 [-26.6, +7.6] | -0.033 [-0.094, +0.025] | 9,579 | 1,148 | 86% | inconclusive |
| bear_swing | 10 | -31.3 [-57.0, -7.1] | -0.093 [-0.175, -0.018] | 9,572 | 1,147 | 86% | excludes 0, below cost |
| bear_swing | 20 | -30.5 [-71.3, +7.4] | -0.080 [-0.205, +0.045] | 9,555 | 1,144 | 86% | inconclusive |

## Costs (10-day horizon)

CI ends in the signal's own direction minus the cost per trade. 10 bps is the large-cap tier; this universe reaches into mid caps, so 20 bps is shown too.

| variant | matched signals/yr | cost/trade (bps) | net at CI low (bps) | net at CI high (bps) |
|---|---|---|---|---|
| bull_swing | 683 | 10 | -26 | +17 |
| bull_swing | 683 | 20 | -36 | +7 |
| bull_20d | 614 | 10 | -19 | +16 |
| bull_20d | 614 | 20 | -29 | +6 |
| bear_swing | 798 | 10 | -3 | +47 |
| bear_swing | 798 | 20 | -13 | +37 |

## Distribution shape, 10-day fund-relative return in ATR (description only)

| variant | set | rows | dates | mean | date-SE | median | hit | win/loss | skew |
|---|---|---|---|---|---|---|---|---|---|
| bull_swing | smt | 11,280 | 1,361 | -0.002 | 0.039 | -0.029 | 49.3% | 1.03 | -0.13 |
| bull_swing | control | 37,288 | 1,424 | +0.024 | 0.031 | +0.011 | 50.3% | 1.03 | +0.38 |
| bull_20d | smt | 10,236 | 1,343 | +0.003 | 0.040 | -0.029 | 49.3% | 1.03 | -0.02 |
| bull_20d | control | 34,116 | 1,372 | +0.026 | 0.033 | +0.012 | 50.3% | 1.03 | +0.44 |
| bear_swing | smt | 11,119 | 1,383 | -0.040 | 0.034 | -0.036 | 49.1% | 0.98 | -0.07 |
| bear_swing | control | 54,289 | 2,173 | +0.006 | 0.021 | -0.003 | 49.9% | 1.01 | +2.34 |

## Plateau check: the fixed 18-setting grid

Bps, fund-relative, C2r. Bear: a working signal is negative; its reading is as a short. Bear 10d: negative in 17 of 18 settings, CI wholly below 0 in 5. The question is whether neighbours agree, not which cell is best. Dates = matched dates at 10 days.

| L | R | Δt | bull 5d | bull 5d reading | bull 10d | bull 10d reading | bull dates | bear 5d | bear 5d reading | bear 10d | bear 10d reading | bear dates |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 2 | 0 | -3.9 [-34.7, +21.6] | inconclusive | -17.2 [-71.0, +26.0] | inconclusive | 447 | -15.0 [-40.1, +6.3] | inconclusive | -25.4 [-63.2, +9.3] | inconclusive | 526 |
| 3 | 2 | 1 | +6.4 [-6.2, +20.7] | inconclusive | +4.0 [-17.7, +25.5] | inconclusive | 819 | -3.4 [-15.7, +8.8] | dead | -16.2 [-38.2, +6.0] | inconclusive | 1,013 |
| 3 | 2 | 3 | +9.4 [-3.1, +22.6] | inconclusive | +4.0 [-15.5, +24.9] | inconclusive | 1,256 | -5.8 [-16.9, +4.5] | dead | -19.2 [-37.0, -1.5] | excludes 0, below cost | 1,555 |
| 3 | 3 | 0 | -11.1 [-32.9, +10.5] | inconclusive | +0.1 [-39.7, +47.5] | inconclusive | 402 | -10.6 [-35.4, +18.9] | inconclusive | -23.6 [-61.3, +17.6] | inconclusive | 435 |
| 3 | 3 | 1 | -4.3 [-22.7, +16.9] | inconclusive | -9.3 [-47.2, +33.2] | inconclusive | 698 | -13.4 [-24.6, -0.9] | excludes 0, below cost | -20.6 [-40.7, +0.2] | inconclusive | 857 |
| 3 | 3 | 3 | -7.4 [-18.2, +2.8] | dead | -18.7 [-35.8, +0.4] | inconclusive | 1,106 | -15.5 [-28.4, -1.1] | excludes 0, below cost | -30.1 [-55.0, -4.8] | excludes 0, below cost | 1,370 |
| 5 | 2 | 0 | -5.2 [-32.9, +20.1] | inconclusive | +6.7 [-33.3, +39.6] | inconclusive | 265 | -15.0 [-58.3, +25.3] | inconclusive | -25.1 [-88.5, +39.1] | inconclusive | 329 |
| 5 | 2 | 1 | +3.5 [-15.6, +27.0] | inconclusive | +31.9 [-13.6, +80.6] | inconclusive | 460 | -10.3 [-32.0, +10.3] | inconclusive | -26.6 [-67.3, +9.2] | inconclusive | 707 |
| 5 | 2 | 3 | -1.8 [-17.4, +14.5] | dead | +4.7 [-15.7, +26.9] | inconclusive | 794 | -9.3 [-26.6, +7.6] | inconclusive | -31.3 [-57.0, -7.1] | excludes 0, below cost | 1,147 |
| 5 | 3 | 0 | +17.2 [-4.8, +41.6] | inconclusive | +29.9 [-27.6, +81.9] | inconclusive | 253 | -5.8 [-35.8, +23.9] | inconclusive | +1.0 [-49.6, +48.2] | inconclusive | 296 |
| 5 | 3 | 1 | +3.3 [-13.1, +23.3] | inconclusive | +12.1 [-33.8, +58.9] | inconclusive | 431 | +0.1 [-17.2, +19.4] | dead | -9.5 [-39.4, +23.4] | inconclusive | 613 |
| 5 | 3 | 3 | -4.7 [-22.8, +13.0] | inconclusive | -15.0 [-45.2, +17.9] | inconclusive | 720 | -17.5 [-36.9, +3.1] | inconclusive | -32.0 [-64.7, -4.1] | excludes 0, below cost | 1,026 |
| 10 | 2 | 0 | +0.9 (no CI) | no CI (too few dates) | -27.5 (no CI) | no CI (too few dates) | 115 | -18.7 (no CI) | no CI (too few dates) | -58.7 (no CI) | no CI (too few dates) | 128 |
| 10 | 2 | 1 | +11.0 [-41.5, +66.8] | inconclusive | -18.3 [-126.1, +78.2] | inconclusive | 195 | +5.9 [-25.0, +46.8] | inconclusive | -31.1 [-70.5, +13.7] | inconclusive | 316 |
| 10 | 2 | 3 | -2.0 [-39.7, +30.5] | inconclusive | -15.6 [-79.8, +40.2] | inconclusive | 301 | -11.6 [-29.6, +7.8] | inconclusive | -46.9 [-72.6, -18.4] | alive | 563 |
| 10 | 3 | 0 | +20.7 (no CI) | no CI (too few dates) | +31.4 (no CI) | no CI (too few dates) | 120 | -15.5 (no CI) | no CI (too few dates) | -67.1 (no CI) | no CI (too few dates) | 131 |
| 10 | 3 | 1 | +12.8 [-32.8, +59.2] | inconclusive | +8.9 [-91.1, +83.6] | inconclusive | 198 | +9.8 [-26.2, +52.8] | inconclusive | -17.7 [-73.8, +50.3] | inconclusive | 289 |
| 10 | 3 | 3 | +10.4 [-25.7, +43.9] | inconclusive | -1.8 [-102.6, +83.6] | inconclusive | 316 | -2.4 [-31.2, +25.5] | inconclusive | -31.0 [-64.9, +2.9] | inconclusive | 523 |

