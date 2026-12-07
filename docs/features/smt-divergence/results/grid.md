# Settings grid and error analysis (exploration step 6)

Exploration only; nothing here is a finding. Stock vs industry/sector fund, delta = SMT events minus control in **bps** of 5- and 10-day return in excess of SPY, matched within date × relative-strength third (C2r, see measurement.md for why not sector), 95% CI by 20-day block bootstrap over dates. Bear: a working signal is negative. The grid was fixed before any result (DESIGN.md); the question is whether neighbouring settings agree, not which one is best. Dates = distinct signal dates of matched events at 10 days.

| L | R | Δt | bull 5d bps | bull 10d bps | bull dates | bear 5d bps | bear 10d bps | bear dates |
|---|---|---|---|---|---|---|---|---|
| 3 | 2 | 0 | -4 [-29, +19] | -19 [-48, +16] | 348 | -7 [-39, +26] | -29 [-85, +24] | 374 |
| 3 | 2 | 1 | +0 [-23, +24] | +5 [-26, +34] | 614 | +11 [-8, +30] | -2 [-32, +26] | 768 |
| 3 | 2 | 3 | +4 [-12, +22] | +12 [-9, +33] | 935 | +9 [-4, +22] | -6 [-25, +14] | 1,189 |
| 3 | 3 | 0 | +20 [-13, +51] | +9 [-40, +60] | 305 | -20 [-49, +9] | -21 [-66, +23] | 313 |
| 3 | 3 | 1 | +10 [-3, +21] | +10 [-13, +32] | 524 | -15 [-36, +6] | -13 [-38, +13] | 641 |
| 3 | 3 | 3 | +2 [-17, +20] | +1 [-22, +24] | 814 | -5 [-21, +11] | -8 [-31, +17] | 1,029 |
| 5 | 2 | 0 | +16 [-31, +64] | -5 [-43, +32] | 200 | -2 [-27, +24] | -21 [-113, +52] | 210 |
| 5 | 2 | 1 | +11 [-16, +38] | -2 [-47, +38] | 337 | +17 [-3, +35] | +2 [-32, +33] | 490 |
| 5 | 2 | 3 | +6 [-15, +26] | -7 [-44, +27] | 562 | +15 [-3, +32] | -4 [-32, +25] | 822 |
| 5 | 3 | 0 | +17 [-20, +54] | -7 [-49, +39] | 188 | -25 [-58, +8] | -12 [-75, +47] | 202 |
| 5 | 3 | 1 | +4 [-21, +29] | -9 [-46, +27] | 326 | -12 [-35, +10] | -0 [-32, +30] | 427 |
| 5 | 3 | 3 | -3 [-28, +22] | -16 [-56, +17] | 509 | -5 [-25, +14] | -5 [-30, +20] | 720 |
| 10 | 2 | 0 | +71 [-35, +168] | -5 [-111, +81] | 76 | +21 [-1, +42] | -40 [-137, +60] | 76 |
| 10 | 2 | 1 | +26 [-26, +93] | -17 [-75, +54] | 127 | -12 [-40, +18] | -63 [-109, -15] | 185 |
| 10 | 2 | 3 | +1 [-37, +40] | -47 [-100, +7] | 196 | +1 [-18, +23] | -41 [-77, -0] | 355 |
| 10 | 3 | 0 | -2 [-24, +28] | -29 [-99, +36] | 83 | -5 [-53, +36] | -19 [-92, +77] | 75 |
| 10 | 3 | 1 | -14 [-64, +43] | -15 [-63, +18] | 136 | -32 [-66, -3] | -57 [-119, -0] | 185 |
| 10 | 3 | 3 | -20 [-49, +8] | -49 [-116, -3] | 209 | -32 [-63, +0] | -50 [-96, -5] | 331 |

## Error analysis: bull swing, default setting (L=5, R=2, Δt=3), 10 days

Each slice compares SMT events with controls in the same slice. Sweep depth = how far A's second low went below the first, in ATR. Rebound = how far A had already come off the low by the entry close. Description only: these are 11 more looks.

| cut | value | smt rows | delta 10d (bps) | 95% CI | dates | matched |
|---|---|---|---|---|---|---|
| fund_type | industry fund | 1,176 | -52 | [-129, +11] | 176 | 41% |
| fund_type | sector SPDR | 4,079 | +30 | [-6, +67] | 401 | 59% |
| depth third | deep | 866 | +13 | [-39, +61] | 207 | 46% |
| depth third | mid | 1,608 | -2 | [-45, +37] | 277 | 54% |
| depth third | shallow | 2,779 | -41 | [-90, +4] | 333 | 57% |
| gap | 11-20 | 2,441 | -7 | [-61, +41] | 251 | 48% |
| gap | 21-60 | 349 | -27 | [-131, +68] | 36 | 25% |
| gap | ≤10 bars | 2,465 | -2 | [-56, +41] | 252 | 64% |
| rebound third | large | 1,484 | -18 | [-81, +52] | 214 | 52% |
| rebound third | mid | 1,714 | -17 | [-60, +29] | 265 | 56% |
| rebound third | small | 2,055 | +0 | [-36, +40] | 310 | 53% |

