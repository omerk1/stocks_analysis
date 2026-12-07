# Settings grid and error analysis (exploration step 6)

Exploration only; nothing here is a finding. Stock vs industry/sector fund, delta = SMT events minus control in **bps** of 5- and 10-day return in excess of SPY, matched within date × relative-strength third (C2r, see measurement.md for why not sector), 95% CI by bootstrap over dates in blocks of 40 consecutive event dates. Bear: a working signal is negative. The grid was fixed before any result (DESIGN.md); the question is whether neighbouring settings agree, not which one is best. Dates = distinct signal dates of matched events at 10 days.

| L | R | Δt | bull 5d bps | bull 10d bps | bull dates | bear 5d bps | bear 10d bps | bear dates |
|---|---|---|---|---|---|---|---|---|
| 3 | 2 | 0 | -4 [-31, +22] | -19 [-44, +5] | 348 | -7 [-31, +18] | -29 [-69, +12] | 374 |
| 3 | 2 | 1 | +0 [-18, +19] | +5 [-22, +33] | 615 | +11 [-6, +26] | -2 [-31, +27] | 768 |
| 3 | 2 | 3 | +4 [-12, +20] | +12 [-6, +30] | 935 | +9 [-4, +21] | -6 [-25, +15] | 1,191 |
| 3 | 3 | 0 | +20 [-10, +46] | +9 [-19, +42] | 305 | -20 [-37, -2] | -21 [-48, +11] | 313 |
| 3 | 3 | 1 | +10 [-5, +24] | +9 [-13, +30] | 524 | -15 [-37, +7] | -13 [-38, +14] | 641 |
| 3 | 3 | 3 | +2 [-14, +18] | +1 [-25, +26] | 814 | -5 [-23, +12] | -9 [-35, +20] | 1,030 |
| 5 | 2 | 0 | +16 [-23, +58] | -5 [-30, +24] | 200 | -2 [-29, +29] | -21 [-132, +56] | 210 |
| 5 | 2 | 1 | +11 [-14, +41] | -1 [-37, +34] | 338 | +17 [-4, +36] | +2 [-31, +35] | 490 |
| 5 | 2 | 3 | +6 [-8, +21] | -7 [-47, +32] | 562 | +15 [-2, +30] | -4 [-26, +18] | 822 |
| 5 | 3 | 0 | +17 [-37, +65] | -7 [-43, +48] | 188 | -25 [-62, +15] | -12 [-85, +46] | 202 |
| 5 | 3 | 1 | +4 [-24, +33] | -9 [-31, +22] | 326 | -12 [-33, +5] | -0 [-27, +19] | 427 |
| 5 | 3 | 3 | -3 [-32, +26] | -16 [-59, +20] | 509 | -5 [-24, +15] | -5 [-35, +26] | 720 |
| 10 | 2 | 0 | +71 [+nan, +nan] | -5 [+nan, +nan] | 76 | +21 [+nan, +nan] | -40 [+nan, +nan] | 76 |
| 10 | 2 | 1 | +26 [+nan, +nan] | -17 [+nan, +nan] | 127 | -12 [-33, +15] | -63 [-101, -12] | 185 |
| 10 | 2 | 3 | +2 [-18, +30] | -47 [-77, -15] | 196 | +1 [-15, +21] | -41 [-79, -4] | 355 |
| 10 | 3 | 0 | -2 [+nan, +nan] | -29 [+nan, +nan] | 83 | -5 [+nan, +nan] | -19 [+nan, +nan] | 75 |
| 10 | 3 | 1 | -14 [+nan, +nan] | -15 [+nan, +nan] | 136 | -32 [-48, -13] | -57 [-110, +3] | 185 |
| 10 | 3 | 3 | -20 [-30, -6] | -49 [-92, -10] | 209 | -32 [-56, -9] | -50 [-83, -20] | 331 |

## Error analysis: bull swing, default setting (L=5, R=2, Δt=3), 10 days

Each slice compares SMT events with controls in the same slice. Sweep depth = how far A's second low went below the first, in ATR. Rebound = how far A had already come off the low by the entry close. Description only: these are 11 more looks.

| cut | value | smt rows | delta 10d (bps) | 95% CI | dates | matched |
|---|---|---|---|---|---|---|
| fund_type | industry fund | 1,176 | -52 | [-146, +23] | 176 | 41% |
| fund_type | sector SPDR | 4,079 | +30 | [-13, +73] | 401 | 59% |
| depth third | deep | 866 | +13 | [-30, +53] | 207 | 46% |
| depth third | mid | 1,608 | -2 | [-37, +36] | 277 | 54% |
| depth third | shallow | 2,779 | -41 | [-85, +6] | 333 | 57% |
| gap | 11-20 | 2,441 | -7 | [-79, +51] | 252 | 48% |
| gap | 21-60 | 349 | -27 | [+nan, +nan] | 36 | 25% |
| gap | ≤10 bars | 2,465 | -2 | [-47, +37] | 252 | 64% |
| rebound third | large | 1,484 | -18 | [-99, +65] | 214 | 52% |
| rebound third | mid | 1,714 | -17 | [-67, +39] | 265 | 56% |
| rebound third | small | 2,055 | +0 | [-37, +34] | 310 | 53% |

