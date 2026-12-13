# Fund-relative outcome (power loop step 1)

Exploration only; nothing here is a finding. Stock vs industry/sector fund, default settings (L=5, R=2, Δt=3), C2r match (date × relative-strength third), 95% CI by block bootstrap over dates (blocks of 40 event dates, 2,000 draws). Two outcomes for the same events:

- **ex-SPY**: the stock's forward return minus SPY's (as in `measurement.md`).
- **fund-relative**: the stock's forward return minus beta × its own fund's, beta = OLS beta of daily returns over the trailing 252 bars ending at the signal date (at least 126). Removes the sector move the SPY-excess outcome leaves in, which is noise for a stock-vs-fund question. It also changes the question slightly: 'does the stock beat its own fund', not 'does it beat the market'.

Reading: dead = whole CI inside ±20 bps; alive = whole CI beyond the 10 bps cost in the signal's direction (bear as a short); otherwise as in `measurement.md`. Width = CI high − low in bps. Dates = distinct signal dates of matched events (effective N).

Beta over member-days 2010–2021: median 0.98, 10–90% 0.64–1.34.

## C2r delta in bps

| variant | h | ex-SPY delta (bps) | ex-SPY width | ex-SPY reading | fund-relative delta (bps) | fund-rel width | fund-rel reading | dates | matched |
|---|---|---|---|---|---|---|---|---|---|
| bull_swing | 5 | +5.7 [-8.5, +20.6] | 29 | inconclusive | -8.2 [-29.2, +11.3] | 40 | inconclusive | 561 | 66% |
| bull_swing | 10 | -6.8 [-47.0, +32.3] | 79 | inconclusive | -11.2 [-44.0, +22.1] | 66 | inconclusive | 558 | 67% |
| bull_swing | 20 | -9.5 [-95.9, +52.0] | 148 | inconclusive | -22.1 [-93.0, +35.9] | 129 | inconclusive | 557 | 67% |
| bear_swing | 5 | +15.3 [-1.5, +30.4] | 32 | inconclusive | +0.1 [-16.9, +15.3] | 32 | dead | 822 | 78% |
| bear_swing | 10 | -4.1 [-25.8, +18.3] | 44 | inconclusive | -12.2 [-31.5, +6.9] | 38 | inconclusive | 821 | 78% |
| bear_swing | 20 | +17.5 [-16.7, +52.1] | 69 | inconclusive | -4.8 [-31.7, +23.6] | 55 | inconclusive | 819 | 78% |

## The same in ATR units

| variant | h | ex-SPY (ATR) | fund-relative (ATR) |
|---|---|---|---|
| bull_swing | 5 | +0.039 [-0.025, +0.101] | -0.025 [-0.094, +0.036] |
| bull_swing | 10 | +0.006 [-0.142, +0.149] | -0.038 [-0.160, +0.063] |
| bull_swing | 20 | +0.028 [-0.222, +0.226] | -0.069 [-0.321, +0.133] |
| bear_swing | 5 | +0.060 [-0.022, +0.136] | -0.015 [-0.107, +0.072] |
| bear_swing | 10 | -0.004 [-0.104, +0.096] | -0.056 [-0.156, +0.046] |
| bear_swing | 20 | +0.082 [-0.092, +0.243] | -0.030 [-0.167, +0.111] |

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
| bull_swing | smt | 5,169 | 1,046 | -0.004 | 0.042 | -0.028 | 49.5% | 1.01 | -0.63 |
| bull_swing | control | 18,431 | 1,172 | +0.036 | 0.034 | +0.025 | 50.9% | 1.03 | +1.19 |
| bear_swing | smt | 5,283 | 1,090 | -0.036 | 0.040 | -0.020 | 49.6% | 0.96 | -0.43 |
| bear_swing | control | 27,670 | 1,962 | +0.004 | 0.024 | +0.001 | 50.0% | 1.01 | +4.92 |

