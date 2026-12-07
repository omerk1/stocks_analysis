# Baseline (exploration step 3)

Exploration only; nothing here is a finding. Forward returns from the close one bar after the signal (or after day t for the unconditional rows), over 5/10/20 bars, divided by ATR14 as a fraction of price at the signal date: 1.0 = one average daily range. `ex` = in excess of SPY over the same window. Mean with a date-clustered SE (per-date means, then across dates); hit rate, win/loss and skew are description only. Signal dates 2010-01-01 → 2021-12-31; windows that run past 2021-12-31 are dropped, not filled. Default settings L=5, R=2, Δt=3.

## Unconditional: every member-day

Index family: each of the 7 funds once (not once per partner).

| family | h | measure | rows | dates | mean | date-SE | median | hit | win/loss | skew |
|---|---|---|---|---|---|---|---|---|---|---|
| index | 5 | raw | 21,054 | 3,015 | +0.205 | 0.030 | +0.381 | 59.6% | 0.92 | -0.89 |
| index | 10 | raw | 21,019 | 3,010 | +0.398 | 0.042 | +0.656 | 62.2% | 0.93 | -0.99 |
| index | 20 | raw | 20,949 | 3,000 | +0.766 | 0.063 | +1.327 | 66.6% | 0.88 | -1.95 |
| stock_vs_fund | 5 | raw | 1,405,039 | 3,015 | +0.130 | 0.017 | +0.179 | 55.0% | 1.00 | -0.10 |
| stock_vs_fund | 5 | ex | 1,405,039 | 3,015 | -0.002 | 0.004 | -0.010 | 49.6% | 1.01 | +0.91 |
| stock_vs_fund | 10 | raw | 1,402,445 | 3,010 | +0.252 | 0.023 | +0.335 | 56.6% | 1.01 | -0.21 |
| stock_vs_fund | 10 | ex | 1,402,445 | 3,010 | -0.004 | 0.005 | -0.016 | 49.6% | 1.01 | +0.58 |
| stock_vs_fund | 20 | raw | 1,397,258 | 3,000 | +0.490 | 0.034 | +0.636 | 58.6% | 1.03 | -0.60 |
| stock_vs_fund | 20 | ex | 1,397,258 | 3,000 | -0.012 | 0.007 | -0.018 | 49.7% | 1.00 | +0.91 |
| stock_vs_spy | 5 | raw | 1,408,054 | 3,015 | +0.130 | 0.017 | +0.179 | 55.0% | 1.00 | -0.10 |
| stock_vs_spy | 5 | ex | 1,408,054 | 3,015 | -0.002 | 0.004 | -0.010 | 49.7% | 1.01 | +0.91 |
| stock_vs_spy | 10 | raw | 1,405,455 | 3,010 | +0.253 | 0.023 | +0.335 | 56.6% | 1.01 | -0.21 |
| stock_vs_spy | 10 | ex | 1,405,455 | 3,010 | -0.004 | 0.005 | -0.015 | 49.6% | 1.01 | +0.58 |
| stock_vs_spy | 20 | raw | 1,400,258 | 3,000 | +0.491 | 0.034 | +0.637 | 58.6% | 1.03 | -0.60 |
| stock_vs_spy | 20 | ex | 1,400,258 | 3,000 | -0.011 | 0.007 | -0.018 | 49.7% | 1.00 | +0.91 |

## Control events: A made the lower low (higher high) and B confirmed

These are the comparison set for step 5. Bear rows are long returns: a bearish signal 'works' if these are negative.

| family | set | h | measure | rows | dates | mean | date-SE | median | hit | win/loss | skew |
|---|---|---|---|---|---|---|---|---|---|---|---|
| index | bull_swing control | 5 | raw | 2,282 | 165 | +0.163 | 0.135 | +0.616 | 61.3% | 0.78 | -0.73 |
| index | bear_swing control | 5 | raw | 3,987 | 380 | +0.194 | 0.093 | +0.367 | 61.9% | 0.81 | -0.92 |
| index | bull_swing control | 10 | raw | 2,273 | 164 | +0.500 | 0.182 | +0.683 | 61.2% | 1.06 | -1.39 |
| index | bear_swing control | 10 | raw | 3,985 | 379 | +0.348 | 0.130 | +0.513 | 60.9% | 0.93 | -0.63 |
| index | bull_swing control | 20 | raw | 2,263 | 162 | +1.132 | 0.239 | +1.501 | 70.2% | 1.08 | -1.04 |
| index | bear_swing control | 20 | raw | 3,982 | 379 | +0.492 | 0.205 | +1.062 | 62.8% | 0.85 | -1.16 |
| stock_vs_fund | bull_swing control | 5 | raw | 18,615 | 1,178 | +0.167 | 0.039 | +0.271 | 57.3% | 0.96 | +0.39 |
| stock_vs_fund | bull_swing control | 5 | ex | 18,615 | 1,178 | +0.020 | 0.030 | -0.010 | 49.6% | 1.06 | +2.01 |
| stock_vs_fund | bear_swing control | 5 | raw | 27,900 | 1,968 | +0.112 | 0.029 | +0.180 | 55.1% | 0.97 | -0.29 |
| stock_vs_fund | bear_swing control | 5 | ex | 27,900 | 1,968 | -0.024 | 0.023 | -0.038 | 48.7% | 1.01 | +5.87 |
| stock_vs_fund | bull_swing control | 10 | raw | 18,559 | 1,175 | +0.378 | 0.058 | +0.504 | 59.9% | 1.02 | -0.85 |
| stock_vs_fund | bull_swing control | 10 | ex | 18,559 | 1,175 | +0.053 | 0.047 | +0.033 | 50.9% | 1.04 | +0.72 |
| stock_vs_fund | bear_swing control | 10 | raw | 27,830 | 1,965 | +0.167 | 0.039 | +0.268 | 55.4% | 0.97 | +0.02 |
| stock_vs_fund | bear_swing control | 10 | ex | 27,830 | 1,965 | -0.062 | 0.031 | -0.074 | 48.3% | 0.99 | +1.81 |
| stock_vs_fund | bull_swing control | 20 | raw | 18,350 | 1,168 | +0.751 | 0.084 | +0.903 | 62.0% | 1.12 | -0.16 |
| stock_vs_fund | bull_swing control | 20 | ex | 18,350 | 1,168 | +0.101 | 0.069 | +0.087 | 51.6% | 1.04 | +0.72 |
| stock_vs_fund | bear_swing control | 20 | raw | 27,807 | 1,960 | +0.254 | 0.058 | +0.437 | 55.9% | 0.95 | -0.91 |
| stock_vs_fund | bear_swing control | 20 | ex | 27,807 | 1,960 | -0.128 | 0.043 | -0.141 | 47.7% | 0.98 | +7.02 |
| stock_vs_spy | bull_swing control | 5 | raw | 13,974 | 351 | +0.147 | 0.065 | +0.272 | 56.9% | 0.94 | +0.60 |
| stock_vs_spy | bull_swing control | 5 | ex | 13,974 | 351 | +0.037 | 0.031 | +0.015 | 50.7% | 1.05 | +3.14 |
| stock_vs_spy | bear_swing control | 5 | raw | 25,898 | 817 | +0.137 | 0.037 | +0.201 | 55.8% | 0.98 | -0.40 |
| stock_vs_spy | bear_swing control | 5 | ex | 25,898 | 817 | -0.009 | 0.024 | -0.004 | 49.8% | 0.99 | -0.20 |
| stock_vs_spy | bull_swing control | 10 | raw | 13,973 | 351 | +0.406 | 0.094 | +0.530 | 60.1% | 1.03 | -0.52 |
| stock_vs_spy | bull_swing control | 10 | ex | 13,973 | 351 | +0.069 | 0.053 | +0.057 | 51.5% | 1.04 | +2.01 |
| stock_vs_spy | bear_swing control | 10 | raw | 25,817 | 814 | +0.242 | 0.054 | +0.347 | 56.9% | 0.99 | -0.39 |
| stock_vs_spy | bear_swing control | 10 | ex | 25,817 | 814 | -0.056 | 0.034 | -0.052 | 48.8% | 0.98 | -0.22 |
| stock_vs_spy | bull_swing control | 20 | raw | 13,972 | 351 | +0.810 | 0.120 | +0.917 | 62.1% | 1.18 | +0.28 |
| stock_vs_spy | bull_swing control | 20 | ex | 13,972 | 351 | +0.142 | 0.076 | +0.113 | 52.1% | 1.07 | +1.53 |
| stock_vs_spy | bear_swing control | 20 | raw | 25,804 | 812 | +0.392 | 0.088 | +0.572 | 57.3% | 1.00 | -0.68 |
| stock_vs_spy | bear_swing control | 20 | ex | 25,804 | 812 | -0.111 | 0.049 | -0.075 | 48.7% | 0.95 | -0.12 |

## Control events minus the same-date average of all members (stock families, ex, ATR)

How a confirmed lower low compares with an ordinary stock on the same day: the short-term-reversal baseline the SMT events must beat in step 5.

| family | set | h | rows | dates | mean | date-SE | median | hit | win/loss | skew |
|---|---|---|---|---|---|---|---|---|---|---|
| stock_vs_fund | bull_swing control | 5 | 18,615 | 1,178 | +0.016 | 0.029 | -0.015 | 49.5% | 1.06 | +2.05 |
| stock_vs_fund | bear_swing control | 5 | 27,900 | 1,968 | -0.022 | 0.023 | -0.031 | 48.9% | 1.00 | +5.96 |
| stock_vs_fund | bull_swing control | 10 | 18,559 | 1,175 | +0.022 | 0.046 | -0.004 | 49.8% | 1.04 | +0.80 |
| stock_vs_fund | bear_swing control | 10 | 27,830 | 1,965 | -0.041 | 0.031 | -0.057 | 48.8% | 1.00 | +1.89 |
| stock_vs_fund | bull_swing control | 20 | 18,350 | 1,168 | +0.060 | 0.068 | +0.032 | 50.6% | 1.04 | +0.79 |
| stock_vs_fund | bear_swing control | 20 | 27,807 | 1,960 | -0.088 | 0.043 | -0.114 | 48.1% | 1.00 | +7.33 |
| stock_vs_spy | bull_swing control | 5 | 13,974 | 351 | +0.012 | 0.029 | -0.010 | 49.7% | 1.04 | +3.24 |
| stock_vs_spy | bear_swing control | 5 | 25,898 | 817 | -0.017 | 0.024 | -0.012 | 49.6% | 0.98 | -0.21 |
| stock_vs_spy | bull_swing control | 10 | 13,973 | 351 | +0.017 | 0.051 | -0.005 | 49.8% | 1.03 | +2.18 |
| stock_vs_spy | bear_swing control | 10 | 25,817 | 814 | -0.030 | 0.034 | -0.021 | 49.5% | 0.98 | -0.22 |
| stock_vs_spy | bull_swing control | 20 | 13,972 | 351 | +0.062 | 0.073 | +0.029 | 50.5% | 1.05 | +1.60 |
| stock_vs_spy | bear_swing control | 20 | 25,804 | 812 | -0.072 | 0.048 | -0.048 | 49.3% | 0.96 | -0.09 |

