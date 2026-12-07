# Measurement: SMT events against the control (exploration step 5)

Exploration only; nothing here is a finding. Outcome: forward return in excess of SPY, in ATR units (1.0 = one average daily range), from the close one bar after the signal. Delta = SMT events minus control events (A's same lower low, B also broke down). **Pooled** = no matching (regimes differ, see data analysis); **C1** = within the same signal date; **C2** = within date × relative-strength third × sector (the headline). 95% CIs: 20-day block bootstrap over dates, 2,000 draws. Dates = distinct signal dates of the matched events (effective N). Settings L=5, R=2, Δt=3. 2010–2021 only.

**C2r** (date × relative-strength third, no sector) was added after the first run, for a structural reason, not a result: matching on sector puts most stocks against the *same* fund, whose swing is either a higher low or a lower low for all of them, so an SMT event and a control rarely share a stratum (C2 keeps ~20% of events). The same holds harder for stock vs SPY: on any date SPY's verdict is shared by every stock, so that family can't be date-matched at all (8–25% kept) and is description only, like the index pairs.

## Stock families

| family | variant | h | pooled | C1 date | C2 date×rs×sector | C2 events | C2 dates | C2 matched | C2r date×rs | C2r dates | C2r matched |
|---|---|---|---|---|---|---|---|---|---|---|---|
| stock_vs_fund | bull_swing | 5 | -0.028 | +0.057 [-0.029, +0.154] | -0.026 [-0.181, +0.129] | 1,037 | 285 | 20% | +0.039 [-0.042, +0.118] | 565 | 67% |
| stock_vs_fund | bull_swing | 10 | -0.045 | +0.033 [-0.115, +0.174] | -0.067 [-0.221, +0.086] | 1,029 | 284 | 20% | +0.006 [-0.123, +0.131] | 562 | 67% |
| stock_vs_fund | bull_swing | 20 | -0.018 | +0.037 [-0.192, +0.246] | +0.166 [-0.014, +0.339] | 1,028 | 283 | 20% | +0.035 [-0.198, +0.243] | 561 | 67% |
| stock_vs_fund | bull_20d | 5 | -0.027 | +0.068 [-0.031, +0.169] | -0.032 [-0.174, +0.094] | 935 | 263 | 20% | +0.055 [-0.023, +0.127] | 539 | 66% |
| stock_vs_fund | bull_20d | 10 | -0.024 | +0.043 [-0.109, +0.183] | -0.108 [-0.263, +0.036] | 927 | 262 | 20% | +0.032 [-0.089, +0.146] | 536 | 66% |
| stock_vs_fund | bull_20d | 20 | -0.006 | +0.073 [-0.158, +0.284] | +0.130 [-0.113, +0.377] | 926 | 261 | 20% | +0.066 [-0.142, +0.249] | 535 | 66% |
| stock_vs_fund | bear_swing | 5 | -0.003 | +0.023 [-0.068, +0.110] | -0.069 [-0.195, +0.074] | 1,175 | 377 | 22% | +0.060 [-0.025, +0.143] | 822 | 78% |
| stock_vs_fund | bear_swing | 10 | -0.020 | -0.021 [-0.133, +0.089] | -0.059 [-0.261, +0.145] | 1,169 | 376 | 22% | -0.006 [-0.122, +0.122] | 821 | 78% |
| stock_vs_fund | bear_swing | 20 | +0.055 | +0.012 [-0.217, +0.216] | +0.040 [-0.206, +0.318] | 1,164 | 374 | 22% | +0.079 [-0.101, +0.277] | 819 | 78% |
| stock_vs_spy | bull_swing | 5 | -0.052 | -0.165 [-0.791, +0.360] | -0.096 [-0.363, +0.084] | 492 | 67 | 8% | -0.046 [-0.469, +0.538] | 81 | 14% |
| stock_vs_spy | bull_swing | 10 | -0.019 | -0.408 [-1.732, +0.715] | -0.064 [-0.555, +0.053] | 492 | 67 | 8% | -0.088 [-1.009, +1.123] | 81 | 15% |
| stock_vs_spy | bull_swing | 20 | +0.001 | -0.673 [-2.147, +0.578] | -0.111 [-0.669, +0.114] | 491 | 67 | 8% | -0.242 [-1.160, +0.803] | 81 | 15% |
| stock_vs_spy | bull_20d | 5 | -0.045 | -0.175 [-0.757, +0.424] | -0.099 [-0.528, +0.052] | 446 | 59 | 8% | -0.074 [-0.503, +0.414] | 79 | 15% |
| stock_vs_spy | bull_20d | 10 | -0.011 | -0.410 [-1.615, +0.844] | -0.053 [-0.590, +0.452] | 446 | 59 | 8% | -0.138 [-0.955, +0.963] | 79 | 15% |
| stock_vs_spy | bull_20d | 20 | +0.005 | -0.742 [-2.223, +0.524] | -0.130 [-0.735, +0.544] | 445 | 59 | 8% | -0.300 [-1.239, +0.793] | 79 | 15% |
| stock_vs_spy | bear_swing | 5 | -0.015 | +0.018 [-0.240, +0.346] | +0.197 [-0.036, +0.401] | 677 | 90 | 15% | +0.101 [-0.093, +0.312] | 112 | 31% |
| stock_vs_spy | bear_swing | 10 | +0.059 | +0.020 [-0.389, +0.373] | +0.263 [-0.020, +0.579] | 661 | 88 | 15% | +0.125 [-0.053, +0.405] | 110 | 31% |
| stock_vs_spy | bear_swing | 20 | +0.069 | -0.369 [-0.811, +0.117] | +0.145 [-0.059, +0.413] | 645 | 86 | 15% | -0.143 [-0.584, +0.321] | 108 | 30% |

## The C2 delta in basis points, against the draft kill band

Dead = whole CI inside ±20 bps; alive = CI clear of 0 and beyond the 10 bps round-trip cost; excludes 0 but below cost; else inconclusive. Bear rows: a working bearish signal is negative.

| family | variant | h | C2 delta (bps) | 95% CI (bps) | reading vs ±20 bps band | C2r delta (bps) | C2r 95% CI (bps) |
|---|---|---|---|---|---|---|---|
| stock_vs_fund | bull_swing | 5 | -8.9 | [-49.5, +31.0] | inconclusive | +5.7 | [-14.8, +26.0] |
| stock_vs_fund | bull_swing | 10 | -25.0 | [-69.8, +18.3] | inconclusive | -7.0 | [-44.2, +27.3] |
| stock_vs_fund | bull_swing | 20 | +50.9 | [-18.9, +125.5] | inconclusive | -9.4 | [-87.2, +52.8] |
| stock_vs_fund | bull_20d | 5 | -8.0 | [-45.2, +25.8] | inconclusive | +9.5 | [-11.8, +29.9] |
| stock_vs_fund | bull_20d | 10 | -35.7 | [-75.2, +0.3] | inconclusive | -3.0 | [-35.6, +29.1] |
| stock_vs_fund | bull_20d | 20 | +40.2 | [-32.7, +116.2] | inconclusive | -3.1 | [-75.8, +54.4] |
| stock_vs_fund | bear_swing | 5 | -5.4 | [-32.3, +23.7] | inconclusive | +15.3 | [-3.1, +32.4] |
| stock_vs_fund | bear_swing | 10 | -11.5 | [-50.7, +28.4] | inconclusive | -4.0 | [-32.4, +24.7] |
| stock_vs_fund | bear_swing | 20 | -5.4 | [-69.0, +57.9] | inconclusive | +17.4 | [-22.2, +61.0] |
| stock_vs_spy | bull_swing | 5 | -18.4 | [-120.3, +38.6] | inconclusive | -41.6 | [-143.0, +69.7] |
| stock_vs_spy | bull_swing | 10 | -28.0 | [-192.2, +12.1] | inconclusive | -90.1 | [-338.0, +165.5] |
| stock_vs_spy | bull_swing | 20 | -29.6 | [-207.1, +38.7] | inconclusive | -112.2 | [-396.3, +124.3] |
| stock_vs_spy | bull_20d | 5 | -16.3 | [-176.7, +38.3] | inconclusive | -47.9 | [-163.6, +65.1] |
| stock_vs_spy | bull_20d | 10 | -38.0 | [-231.0, +69.2] | inconclusive | -113.9 | [-350.2, +170.6] |
| stock_vs_spy | bull_20d | 20 | -54.1 | [-274.3, +124.5] | inconclusive | -146.9 | [-418.0, +166.5] |
| stock_vs_spy | bear_swing | 5 | +57.4 | [-16.8, +120.9] | inconclusive | +24.5 | [-25.4, +82.0] |
| stock_vs_spy | bear_swing | 10 | +83.8 | [-11.0, +196.4] | inconclusive | +36.5 | [-25.7, +123.1] |
| stock_vs_spy | bear_swing | 20 | +44.2 | [-55.7, +136.8] | inconclusive | -46.5 | [-179.3, +78.4] |

## Costs (10-day horizon)

Annual drag if every SMT signal were traded = signals/yr × 10 bps.

| family | variant | signals/yr | cost/trade (bps) | C2 at CI low (bps, net) | C2 at CI high (bps, net) |
|---|---|---|---|---|---|
| stock_vs_fund | bull_swing | 438 | 10 | -79.8 | +8.3 |
| stock_vs_fund | bull_20d | 396 | 10 | -85.2 | -9.7 |
| stock_vs_fund | bear_swing | 444 | 10 | -60.7 | +18.4 |
| stock_vs_spy | bull_swing | 506 | 10 | -202.2 | +2.1 |
| stock_vs_spy | bull_20d | 458 | 10 | -241.0 | +59.2 |
| stock_vs_spy | bear_swing | 378 | 10 | -21.0 | +186.4 |

## Distribution shape, 10-day excess return in ATR (description only)

| family | variant | set | rows | dates | mean | date-SE | median | hit | win/loss | skew |
|---|---|---|---|---|---|---|---|---|---|---|
| stock_vs_fund | bull_swing | smt | 5,208 | 1,050 | +0.008 | 0.048 | +0.010 | 50.2% | 1.00 | -0.48 |
| stock_vs_fund | bull_swing | control | 18,552 | 1,175 | +0.053 | 0.047 | +0.033 | 50.9% | 1.04 | +0.72 |
| stock_vs_fund | bull_20d | smt | 4,703 | 1,028 | +0.033 | 0.049 | +0.025 | 50.5% | 1.03 | -0.31 |
| stock_vs_fund | bull_20d | control | 16,983 | 1,131 | +0.057 | 0.047 | +0.035 | 50.9% | 1.05 | +0.81 |
| stock_vs_fund | bear_swing | smt | 5,307 | 1,092 | -0.083 | 0.048 | -0.024 | 49.4% | 0.92 | -0.18 |
| stock_vs_fund | bear_swing | control | 27,819 | 1,965 | -0.063 | 0.031 | -0.074 | 48.3% | 0.99 | +1.80 |
| stock_vs_spy | bull_swing | smt | 5,962 | 401 | +0.051 | 0.062 | +0.013 | 50.4% | 1.06 | +0.04 |
| stock_vs_spy | bull_swing | control | 13,968 | 351 | +0.070 | 0.053 | +0.058 | 51.6% | 1.05 | +2.05 |
| stock_vs_spy | bull_20d | smt | 5,398 | 400 | +0.063 | 0.063 | +0.031 | 50.8% | 1.06 | +0.01 |
| stock_vs_spy | bull_20d | control | 12,821 | 348 | +0.075 | 0.054 | +0.061 | 51.7% | 1.05 | +0.85 |
| stock_vs_spy | bear_swing | smt | 4,511 | 285 | +0.002 | 0.080 | -0.007 | 49.8% | 1.01 | +0.22 |
| stock_vs_spy | bear_swing | control | 25,804 | 814 | -0.057 | 0.034 | -0.052 | 48.8% | 0.98 | -0.25 |

## Index pairs: pooled delta only (raw return in ATR; cannot be date-matched)

| variant | h | delta | 95% CI | events | dates | matched |
|---|---|---|---|---|---|---|
| bull_swing | 5 | +0.015 | [-0.301, +0.340] | 365 | 77 | 100% |
| bull_swing | 10 | +0.253 | [-0.138, +0.713] | 356 | 76 | 100% |
| bull_swing | 20 | -0.129 | [-0.649, +0.610] | 356 | 76 | 100% |
| bull_20d | 5 | +0.001 | [-0.653, +0.542] | 308 | 69 | 100% |
| bull_20d | 10 | +0.243 | [-0.409, +0.988] | 299 | 68 | 100% |
| bull_20d | 20 | -0.148 | [-0.675, +0.371] | 299 | 68 | 100% |
| bear_swing | 5 | -0.023 | [-0.460, +0.397] | 467 | 135 | 100% |
| bear_swing | 10 | +0.055 | [-0.524, +0.653] | 467 | 135 | 100% |
| bear_swing | 20 | +0.231 | [-0.639, +1.101] | 467 | 135 | 100% |

## Context splits: C1 delta, bull_swing, 10 days (description only)

| family | split | value | delta | 95% CI | events | dates | matched |
|---|---|---|---|---|---|---|---|
| stock_vs_fund | panic (VIX/VIX3M>1) | no | +0.076 | [-0.057, +0.211] | 3,767 | 601 | 76% |
| stock_vs_fund | panic (VIX/VIX3M>1) | yes | -0.652 | [-1.006, -0.526] | 237 | 30 | 88% |
| stock_vs_fund | breadth third | high | +0.110 | [-0.194, +0.365] | 1,330 | 258 | 64% |
| stock_vs_fund | breadth third | low | -0.295 | [-0.776, +0.074] | 464 | 55 | 90% |
| stock_vs_fund | breadth third | mid | +0.055 | [-0.096, +0.203] | 2,210 | 318 | 84% |
| stock_vs_fund | era | 2010-13 | -0.013 | [-0.318, +0.285] | 1,121 | 167 | 76% |
| stock_vs_fund | era | 2014-17 | +0.032 | [-0.264, +0.284] | 1,345 | 245 | 83% |
| stock_vs_fund | era | 2018-21 | +0.067 | [-0.100, +0.230] | 1,538 | 219 | 73% |
| stock_vs_spy | panic (VIX/VIX3M>1) | no | -0.371 | [-1.684, +0.880] | 1,098 | 83 | 19% |
| stock_vs_spy | panic (VIX/VIX3M>1) | yes | -1.406 | [-1.406, -1.406] | 41 | 6 | 15% |
| stock_vs_spy | breadth third | high | +0.211 | [+0.114, +0.241] | 149 | 28 | 6% |
| stock_vs_spy | breadth third | low | -2.929 | [-2.929, -2.929] | 159 | 4 | 32% |
| stock_vs_spy | breadth third | mid | -0.037 | [-1.733, +0.880] | 831 | 57 | 26% |
| stock_vs_spy | era | 2010-13 | -2.426 | [-2.426, -2.426] | 294 | 20 | 19% |
| stock_vs_spy | era | 2014-17 | +0.709 | [+0.122, +1.542] | 329 | 35 | 14% |
| stock_vs_spy | era | 2018-21 | +0.029 | [-0.142, +0.100] | 516 | 34 | 25% |

