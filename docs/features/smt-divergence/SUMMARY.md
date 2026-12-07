# SMT divergence on daily bars: what the exploration found

**Exploration only (2010–2021, nothing after 2021 read). No finding, no
pre-registration.** Design: `DESIGN.md`. Every look: `EXPLORATION_LOG.md`.
Numbers: `results/`.

## The question

When a stock makes a lower swing low while its industry or sector fund holds
a higher one, does the stock do better over the next 5–20 days than when the
fund broke down too? (The daily-bar version of the intraday "SMT divergence"
idea; the intraday version needs minute data from before 2022 that this repo
doesn't have.)

## Answer: no sign of it, and not enough data to rule it out

- **Main cell**, stock vs fund, bullish, 10-day return in excess of SPY,
  matched on signal date and relative-strength third: **−7 bps, 95% CI
  [−47, +32]**, 562 distinct dates, 67% of events matched. Inconclusive by
  the three-verdict rule: the CI includes 0 but reaches past ±20 bps.
- 5 days is the closest to ruled out: +6 bps [−9, +21], just past the band.
- **No plateau.** Over the fixed grid of 18 settings (swing lookback 3/5/10,
  confirmation 2/3, pairing window 0/1/3) the sign flips between neighbours.
- Costs: about 440 signals a year; at 10 bps a trade the 10-day CI runs
  from −57 to +22 bps net.
- CIs: block bootstrap over dates, blocks of 40 event dates; cells with
  fewer than 5 blocks (under ~200 dates) get no CI rather than a falsely
  tight one.
- Hit rate 50.2%, win/loss 1.00, skew −0.48 for the SMT events at 10 days
  (control 50.9%, 1.04, +0.72): nothing in the shape either.

## Why some families can't be tested

- **Stock vs SPY:** on a given date SPY's swing is the same for every stock,
  so an SMT event and a control almost never share a date. Without same-date
  matching the comparison mixes market regimes (SMT events are rare in
  sell-offs: 7–8% of lower lows when VIX is above VIX3M, ~25% otherwise).
- **Index fund pairs** (SPY, DIA, QQQ, IWM, RSP, MDY, IJR): 365 events on 77
  dates in 12 years, one asset per date. Description only.
- **Sector matching** was planned but conflicts with the definition: same
  sector usually means the same fund, so the same B verdict. Dropped for
  date × relative strength, disclosed in `results/measurement.md`.

## Leads, not findings

- **"A stock that just diverged from its fund lags, either way."** With the
  10-bar swing lookback, both bullish and bearish SMT events trail their
  controls by ~40–50 bps at 10 days (the two settings with a ±3-bar pairing
  window, CIs below 0, 196–355 dates; the neighbours with a narrower window
  have too few dates for a CI). It sits at the edge of the grid on the
  fewest dates, and it's the opposite of the bullish reading. A separate
  idea if ever picked up.
- **Panics:** SMT stocks trailed their controls by 0.65 ATR when VIX was
  above VIX3M, on 30 dates (too few for a CI); one of ~16 context splits.
  Noise unless something independent points the same way.

## Limits

- About 473 index members a day have bars, against roughly 600 expected:
  delisted names without Tiingo bars are missing (the same gap the
  divergence study logged).
- Delisted stocks that do have bars exit at their last close (62 of the 83
  stocks whose data ends before 2021; the other 21 were still index members
  when their data stopped, so their later windows are left out). The last
  close understates the loss when a stock is cancelled near zero.
- Sector and industry are today's classification, not point-in-time.
- Not checked: whether earnings news behind stock-specific lows cancels a
  bounce.
- Intraday SMT (the original design) remains untested; it would need bought
  minute history from before 2022.

## Code

`src/signals/smt_divergence/`: `detect.py` (vectorised fractal swings and
pairing; the signal is dated when the later of the two assets' swings is
confirmed), `outcomes.py` (forward returns, the one-bar lag), `compare.py`
(matched delta, block bootstrap over dates), `data.py` (loading, capped at
2021-12-31), `explore.py` (the runs:
`python -m src.signals.smt_divergence.explore {data-analysis,baseline,measure,grid}`).
Tests: `tests/test_smt_divergence_detect.py`.
