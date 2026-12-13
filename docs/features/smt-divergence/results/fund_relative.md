# Fund-relative outcome (power loop step 1)

Exploration only; nothing here is a finding. Stock vs industry/sector fund, default settings (L=5, R=2, Δt=3), C2r match (date × relative-strength third), 95% CI by block bootstrap over dates (blocks of 40 event dates, 2,000 draws). Two outcomes for the same events:

- **ex-SPY**: the stock's forward return minus SPY's (as in `measurement.md`).
- **fund-relative**: the stock's forward return minus beta × its own fund's, beta = OLS beta of daily returns over the trailing 252 bars ending at the signal date (at least 126). Removes the sector move the SPY-excess outcome leaves in, which is noise for a stock-vs-fund question. It also changes the question slightly: 'does the stock beat its own fund', not 'does it beat the market'.

Reading: dead = whole CI inside ±20 bps; alive = whole CI beyond the 10 bps cost in the signal's direction (bear as a short); otherwise as in `measurement.md`. Width = CI high − low in bps. Dates = distinct signal dates of matched events (effective N).

Beta over member-days 2010–2021: median 0.98, 10–90% 0.64–1.34.

## C2r delta in bps

| variant | h | ex-SPY delta (bps) | ex-SPY width | ex-SPY reading | fund-relative delta (bps) | fund-rel width | fund-rel reading | dates | matched | signals/yr | fund-rel net at CI ends, 10 bps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bull_swing | 5 | +5.1 [-17.6, +23.5] | 41 | inconclusive | -8.2 [-29.2, +11.3] | 41 | inconclusive | 561 | 66% | 289 | [-39, +1] |
| bull_swing | 10 | -7.3 [-41.6, +23.3] | 65 | inconclusive | -11.2 [-43.9, +22.1] | 66 | inconclusive | 558 | 67% | 287 | [-54, +12] |
| bull_swing | 20 | -10.8 [-99.0, +56.5] | 155 | inconclusive | -21.9 [-92.9, +36.4] | 129 | inconclusive | 557 | 67% | 286 | [-103, +26] |
| bear_swing | 5 | +15.0 [-2.1, +30.8] | 33 | inconclusive | +0.1 [-16.9, +15.3] | 32 | dead | 822 | 78% | 343 | [-25, +7] |
| bear_swing | 10 | -3.9 [-26.0, +17.9] | 44 | inconclusive | -12.3 [-31.5, +6.8] | 38 | inconclusive | 821 | 78% | 342 | [-17, +22] |
| bear_swing | 20 | +17.2 [-17.7, +51.5] | 69 | inconclusive | -5.0 [-31.8, +23.3] | 55 | inconclusive | 819 | 78% | 342 | [-33, +22] |

## The same in ATR units

| variant | h | ex-SPY (ATR) | fund-relative (ATR) |
|---|---|---|---|
| bull_swing | 5 | +0.035 [-0.042, +0.102] | -0.025 [-0.094, +0.039] |
| bull_swing | 10 | +0.003 [-0.122, +0.116] | -0.036 [-0.160, +0.064] |
| bull_swing | 20 | +0.023 [-0.241, +0.260] | -0.065 [-0.317, +0.137] |
| bear_swing | 5 | +0.059 [-0.023, +0.135] | -0.015 [-0.107, +0.072] |
| bear_swing | 10 | -0.004 [-0.106, +0.098] | -0.057 [-0.156, +0.046] |
| bear_swing | 20 | +0.082 [-0.091, +0.238] | -0.037 [-0.170, +0.101] |

## Event-level spread of the two outcomes (all events, smt and control)

| variant | h | rows | sd ex-SPY (bps) | sd fund-relative (bps) | ratio |
|---|---|---|---|---|---|
| bull_swing | 5 | 23,708 | 411 | 351 | 0.85 |
| bull_swing | 10 | 23,610 | 549 | 481 | 0.88 |
| bull_swing | 20 | 23,399 | 754 | 660 | 0.87 |
| bear_swing | 5 | 33,047 | 333 | 293 | 0.88 |
| bear_swing | 10 | 32,971 | 464 | 406 | 0.87 |
| bear_swing | 20 | 32,931 | 649 | 569 | 0.88 |

## Distribution shape, 10-day fund-relative return in ATR (description only)

| variant | set | rows | dates | mean | date-SE | median | hit | win/loss | skew |
|---|---|---|---|---|---|---|---|---|---|
| bull_swing | smt | 5,169 | 1,046 | -0.003 | 0.042 | -0.026 | 49.5% | 1.02 | -0.63 |
| bull_swing | control | 18,431 | 1,172 | +0.037 | 0.034 | +0.025 | 50.9% | 1.03 | +1.19 |
| bear_swing | smt | 5,283 | 1,090 | -0.036 | 0.040 | -0.020 | 49.6% | 0.96 | -0.42 |
| bear_swing | control | 27,670 | 1,962 | +0.003 | 0.024 | +0.001 | 50.0% | 1.00 | +4.91 |

