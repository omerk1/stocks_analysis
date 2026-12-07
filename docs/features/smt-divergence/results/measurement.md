# Measurement: SMT events against the control (exploration step 5)

Exploration only; nothing here is a finding. Outcome: forward return in excess of SPY, in ATR units (1.0 = one average daily range), from the close one bar after the signal. Delta = SMT events minus control events (A's same lower low, B also broke down). **Pooled** = no matching (regimes differ, see data analysis); **C1** = within the same signal date; **C2** = within date × relative-strength third × sector (the headline). 95% CIs: bootstrap over dates in blocks of 40 consecutive event dates, 2,000 draws. Dates = distinct signal dates of the matched events (effective N). Settings L=5, R=2, Δt=3. 2010–2021 only.

**C2r** (date × relative-strength third, no sector) was added after the first run, for a structural reason, not a result: matching on sector puts most stocks against the *same* fund, whose swing is either a higher low or a lower low for all of them, so an SMT event and a control rarely share a stratum (C2 keeps ~20% of events). The same holds harder for stock vs SPY: on any date SPY's verdict is shared by every stock, so that family can't be date-matched at all (8–25% kept) and is description only, like the index pairs.

## Stock families

| family | variant | h | pooled | C1 date | C2 date×rs×sector | C2 events | C2 dates | C2 matched | C2r date×rs | C2r dates | C2r matched |
|---|---|---|---|---|---|---|---|---|---|---|---|
| stock_vs_fund | bull_swing | 5 | -0.029 | +0.057 [-0.028, +0.151] | -0.026 [-0.106, +0.064] | 1,037 | 285 | 20% | +0.039 [-0.025, +0.101] | 565 | 67% |
| stock_vs_fund | bull_swing | 10 | -0.046 | +0.033 [-0.110, +0.174] | -0.067 [-0.171, +0.059] | 1,029 | 284 | 20% | +0.006 [-0.142, +0.149] | 562 | 67% |
| stock_vs_fund | bull_swing | 20 | -0.025 | +0.032 [-0.202, +0.236] | +0.166 [+0.061, +0.266] | 1,028 | 283 | 20% | +0.028 [-0.222, +0.226] | 561 | 67% |
| stock_vs_fund | bull_20d | 5 | -0.028 | +0.067 [-0.042, +0.183] | -0.032 [-0.181, +0.110] | 935 | 263 | 20% | +0.054 [-0.025, +0.124] | 539 | 66% |
| stock_vs_fund | bull_20d | 10 | -0.025 | +0.043 [-0.117, +0.192] | -0.108 [-0.201, -0.004] | 927 | 262 | 20% | +0.031 [-0.097, +0.147] | 536 | 66% |
| stock_vs_fund | bull_20d | 20 | -0.013 | +0.066 [-0.183, +0.291] | +0.130 [+0.005, +0.269] | 926 | 261 | 20% | +0.059 [-0.159, +0.261] | 535 | 66% |
| stock_vs_fund | bear_swing | 5 | -0.003 | +0.022 [-0.064, +0.097] | -0.069 [-0.148, +0.023] | 1,175 | 377 | 22% | +0.060 [-0.022, +0.136] | 822 | 78% |
| stock_vs_fund | bear_swing | 10 | -0.019 | -0.021 [-0.116, +0.070] | -0.055 [-0.236, +0.145] | 1,170 | 376 | 22% | -0.004 [-0.104, +0.096] | 821 | 78% |
| stock_vs_fund | bear_swing | 20 | +0.061 | +0.013 [-0.237, +0.221] | +0.062 [-0.193, +0.355] | 1,165 | 374 | 22% | +0.082 [-0.092, +0.243] | 819 | 78% |
| stock_vs_spy | bull_swing | 5 | -0.051 | -0.165 [+nan, +nan] | -0.096 [+nan, +nan] | 492 | 67 | 8% | -0.046 [+nan, +nan] | 81 | 14% |
| stock_vs_spy | bull_swing | 10 | -0.017 | -0.408 [+nan, +nan] | -0.064 [+nan, +nan] | 492 | 67 | 8% | -0.088 [+nan, +nan] | 81 | 15% |
| stock_vs_spy | bull_swing | 20 | +0.002 | -0.667 [+nan, +nan] | -0.113 [+nan, +nan] | 492 | 67 | 8% | -0.237 [+nan, +nan] | 81 | 15% |
| stock_vs_spy | bull_20d | 5 | -0.045 | -0.175 [+nan, +nan] | -0.099 [+nan, +nan] | 446 | 59 | 8% | -0.074 [+nan, +nan] | 79 | 15% |
| stock_vs_spy | bull_20d | 10 | -0.011 | -0.410 [+nan, +nan] | -0.053 [+nan, +nan] | 446 | 59 | 8% | -0.138 [+nan, +nan] | 79 | 15% |
| stock_vs_spy | bull_20d | 20 | +0.005 | -0.735 [+nan, +nan] | -0.132 [+nan, +nan] | 446 | 59 | 8% | -0.293 [+nan, +nan] | 79 | 15% |
| stock_vs_spy | bear_swing | 5 | -0.012 | +0.025 [+nan, +nan] | +0.214 [+nan, +nan] | 678 | 90 | 15% | +0.110 [+nan, +nan] | 112 | 31% |
| stock_vs_spy | bear_swing | 10 | +0.065 | +0.027 [+nan, +nan] | +0.282 [+nan, +nan] | 662 | 88 | 15% | +0.134 [+nan, +nan] | 110 | 31% |
| stock_vs_spy | bear_swing | 20 | +0.073 | -0.357 [+nan, +nan] | +0.169 [+nan, +nan] | 646 | 86 | 15% | -0.128 [+nan, +nan] | 108 | 30% |

## The delta in basis points, against the draft kill band

The reading uses C2r (the headline match), in the signal's own direction (bear rows as a short). Checked in this order: dead = whole CI inside ±20 bps; alive = whole CI beyond the 10 bps round-trip cost; works against the signal = whole CI on the wrong side of 0; excludes 0 but below cost; else inconclusive. No CI when the cell has too few dates for the bootstrap. Raw deltas: a working bearish signal is negative.

| family | variant | h | C2 delta (bps) | C2 95% CI (bps) | C2r delta (bps) | C2r 95% CI (bps) | C2r reading vs ±20 bps band |
|---|---|---|---|---|---|---|---|
| stock_vs_fund | bull_swing | 5 | -8.9 | [-29.2, +11.3] | +5.7 | [-8.5, +20.6] | inconclusive |
| stock_vs_fund | bull_swing | 10 | -25.0 | [-53.8, +3.7] | -6.8 | [-47.0, +32.3] | inconclusive |
| stock_vs_fund | bull_swing | 20 | +50.9 | [+20.9, +94.0] | -9.5 | [-95.9, +52.0] | inconclusive |
| stock_vs_fund | bull_20d | 5 | -8.0 | [-41.1, +27.4] | +9.5 | [-12.1, +30.2] | inconclusive |
| stock_vs_fund | bull_20d | 10 | -35.7 | [-63.9, -7.4] | -2.8 | [-36.4, +29.5] | inconclusive |
| stock_vs_fund | bull_20d | 20 | +40.2 | [-3.0, +88.6] | -3.3 | [-83.4, +63.0] | inconclusive |
| stock_vs_fund | bear_swing | 5 | -5.4 | [-27.3, +18.6] | +15.3 | [-1.5, +30.4] | inconclusive |
| stock_vs_fund | bear_swing | 10 | -11.6 | [-46.1, +21.9] | -4.1 | [-25.8, +18.3] | inconclusive |
| stock_vs_fund | bear_swing | 20 | -5.4 | [-59.7, +58.7] | +17.5 | [-16.7, +52.1] | inconclusive |
| stock_vs_spy | bull_swing | 5 | -18.4 | [+nan, +nan] | -41.6 | [+nan, +nan] | no CI (too few dates) |
| stock_vs_spy | bull_swing | 10 | -28.0 | [+nan, +nan] | -90.1 | [+nan, +nan] | no CI (too few dates) |
| stock_vs_spy | bull_swing | 20 | -30.4 | [+nan, +nan] | -111.5 | [+nan, +nan] | no CI (too few dates) |
| stock_vs_spy | bull_20d | 5 | -16.3 | [+nan, +nan] | -47.9 | [+nan, +nan] | no CI (too few dates) |
| stock_vs_spy | bull_20d | 10 | -38.0 | [+nan, +nan] | -113.9 | [+nan, +nan] | no CI (too few dates) |
| stock_vs_spy | bull_20d | 20 | -54.9 | [+nan, +nan] | -146.0 | [+nan, +nan] | no CI (too few dates) |
| stock_vs_spy | bear_swing | 5 | +57.8 | [+nan, +nan] | +24.8 | [+nan, +nan] | no CI (too few dates) |
| stock_vs_spy | bear_swing | 10 | +84.5 | [+nan, +nan] | +36.9 | [+nan, +nan] | no CI (too few dates) |
| stock_vs_spy | bear_swing | 20 | +45.3 | [+nan, +nan] | -45.0 | [+nan, +nan] | no CI (too few dates) |

## Costs (10-day horizon)

Annual drag if every SMT signal were traded = signals/yr × 10 bps. Net = the C2r (date × relative strength) delta's CI ends in the signal's own direction (bear rows as a short, so −delta) minus the cost per trade.

| family | variant | signals/yr | cost/trade (bps) | net at CI low (bps) | net at CI high (bps) |
|---|---|---|---|---|---|
| stock_vs_fund | bull_swing | 438 | 10 | -57.0 | +22.3 |
| stock_vs_fund | bull_20d | 396 | 10 | -46.4 | +19.5 |
| stock_vs_fund | bear_swing | 444 | 10 | -28.3 | +15.8 |
| stock_vs_spy | bull_swing | 506 | 10 | +nan | +nan |
| stock_vs_spy | bull_20d | 458 | 10 | +nan | +nan |
| stock_vs_spy | bear_swing | 378 | 10 | +nan | +nan |

## Distribution shape, 10-day excess return in ATR (description only)

| family | variant | set | rows | dates | mean | date-SE | median | hit | win/loss | skew |
|---|---|---|---|---|---|---|---|---|---|---|
| stock_vs_fund | bull_swing | smt | 5,209 | 1,050 | +0.007 | 0.049 | +0.009 | 50.2% | 1.00 | -0.48 |
| stock_vs_fund | bull_swing | control | 18,559 | 1,175 | +0.053 | 0.047 | +0.033 | 50.9% | 1.04 | +0.72 |
| stock_vs_fund | bull_20d | smt | 4,704 | 1,028 | +0.032 | 0.049 | +0.024 | 50.5% | 1.02 | -0.31 |
| stock_vs_fund | bull_20d | control | 16,989 | 1,131 | +0.057 | 0.047 | +0.035 | 50.9% | 1.05 | +0.81 |
| stock_vs_fund | bear_swing | smt | 5,309 | 1,092 | -0.082 | 0.048 | -0.024 | 49.4% | 0.92 | -0.18 |
| stock_vs_fund | bear_swing | control | 27,830 | 1,965 | -0.062 | 0.031 | -0.074 | 48.3% | 0.99 | +1.81 |
| stock_vs_spy | bull_swing | smt | 5,962 | 401 | +0.051 | 0.062 | +0.013 | 50.4% | 1.06 | +0.04 |
| stock_vs_spy | bull_swing | control | 13,973 | 351 | +0.069 | 0.053 | +0.057 | 51.5% | 1.04 | +2.01 |
| stock_vs_spy | bull_20d | smt | 5,398 | 400 | +0.063 | 0.063 | +0.031 | 50.8% | 1.06 | +0.01 |
| stock_vs_spy | bull_20d | control | 12,825 | 348 | +0.074 | 0.054 | +0.060 | 51.7% | 1.05 | +0.85 |
| stock_vs_spy | bear_swing | smt | 4,514 | 285 | +0.009 | 0.080 | -0.006 | 49.8% | 1.02 | +0.32 |
| stock_vs_spy | bear_swing | control | 25,817 | 814 | -0.056 | 0.034 | -0.052 | 48.8% | 0.98 | -0.22 |

## Index pairs: pooled delta only (raw return in ATR; cannot be date-matched)

| variant | h | delta | 95% CI | events | dates | matched |
|---|---|---|---|---|---|---|
| bull_swing | 5 | +0.015 | [-0.399, +0.446] | 365 | 77 | 100% |
| bull_swing | 10 | +0.253 | [-0.170, +0.828] | 356 | 76 | 100% |
| bull_swing | 20 | -0.129 | [-0.622, +0.521] | 356 | 76 | 100% |
| bull_20d | 5 | +0.001 | [-0.654, +0.607] | 308 | 69 | 100% |
| bull_20d | 10 | +0.243 | [-0.455, +1.017] | 299 | 68 | 100% |
| bull_20d | 20 | -0.148 | [-0.656, +0.517] | 299 | 68 | 100% |
| bear_swing | 5 | -0.023 | [-0.334, +0.276] | 467 | 135 | 100% |
| bear_swing | 10 | +0.055 | [-0.317, +0.516] | 467 | 135 | 100% |
| bear_swing | 20 | +0.231 | [-0.513, +0.990] | 467 | 135 | 100% |

## Context splits: C1 delta, bull_swing, 10 days (description only)

| family | split | value | delta | 95% CI | events | dates | matched |
|---|---|---|---|---|---|---|---|
| stock_vs_fund | panic (VIX/VIX3M>1) | no | +0.076 | [-0.077, +0.217] | 3,768 | 601 | 76% |
| stock_vs_fund | panic (VIX/VIX3M>1) | yes | -0.652 | [+nan, +nan] | 237 | 30 | 88% |
| stock_vs_fund | breadth third | high | +0.110 | [-0.190, +0.284] | 1,331 | 258 | 64% |
| stock_vs_fund | breadth third | low | -0.295 | [+nan, +nan] | 464 | 55 | 90% |
| stock_vs_fund | breadth third | mid | +0.055 | [-0.093, +0.194] | 2,210 | 318 | 84% |
| stock_vs_fund | era | 2010-13 | -0.013 | [-0.404, +0.243] | 1,121 | 167 | 76% |
| stock_vs_fund | era | 2014-17 | +0.032 | [-0.186, +0.285] | 1,346 | 245 | 83% |
| stock_vs_fund | era | 2018-21 | +0.067 | [-0.165, +0.281] | 1,538 | 219 | 73% |
| stock_vs_spy | panic (VIX/VIX3M>1) | no | -0.371 | [+nan, +nan] | 1,098 | 83 | 19% |
| stock_vs_spy | panic (VIX/VIX3M>1) | yes | -1.406 | [+nan, +nan] | 41 | 6 | 15% |
| stock_vs_spy | breadth third | high | +0.211 | [+nan, +nan] | 149 | 28 | 6% |
| stock_vs_spy | breadth third | low | -2.929 | [+nan, +nan] | 159 | 4 | 32% |
| stock_vs_spy | breadth third | mid | -0.037 | [+nan, +nan] | 831 | 57 | 26% |
| stock_vs_spy | era | 2010-13 | -2.426 | [+nan, +nan] | 294 | 20 | 19% |
| stock_vs_spy | era | 2014-17 | +0.709 | [+nan, +nan] | 329 | 35 | 14% |
| stock_vs_spy | era | 2018-21 | +0.029 | [+nan, +nan] | 516 | 34 | 25% |

