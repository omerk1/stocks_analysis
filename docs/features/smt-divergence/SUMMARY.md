# SMT divergence on daily bars: what the exploration found

**Exploration only (2010–2021, nothing after 2021 read). No finding.** Design:
`DESIGN.md`. Every look: `EXPLORATION_LOG.md`. Numbers: `results/`. A draft
pre-registration for the one lead that held up: `PREREGISTRATION.md`.

## The question

When a stock makes a lower swing low while its industry or sector fund holds
a higher one, does the stock do better over the next 5–20 days than when the
fund broke down too? And the bearish mirror: a higher high the fund doesn't
confirm. (The daily-bar version of the intraday "SMT divergence" idea; the
intraday version needs minute data from before 2022 that this repo doesn't
have.)

## Answer

**Bullish: no sign of it. Ruled out at 5 days, not ruled out at 10–20.**
Best-powered setup (`results/final.md`): the point-in-time liquid top-1,000
universe, outcome = the stock's return minus beta × its own fund's, matched
on signal date and relative-strength third.

| cell | delta (bps, 95% CI) | dates | reading |
|---|---|---|---|
| bullish, 5 days | −2 [−18, +14] | 797 | dead (whole CI inside ±20 bps) |
| bullish, 10 days | +5 [−16, +27] | 794 | inconclusive, just past the band |
| bullish, 20 days | +4 [−29, +37] | 793 | inconclusive |
| bearish, 10 days | −31 [−57, −7] | 1,146 | stock trails its fund; as a short, not shown to clear cost |

- **No bullish plateau.** Over the fixed 18-setting grid the bullish delta
  stays near zero along the well-populated settings and never forms a
  positive patch.
- **The bearish side has a plateau.** At 10 days the bearish delta is
  negative in 17 of 18 settings, with the CI below 0 in 5 neighbouring ones. As a short at the default setting: +31 [+7, +57] bps
  gross, net [−3, +47] at 10 bps a trade, [−13, +37] at 20 bps; about 800
  matched signals a year. Not shown to clear cost. It's the one lead carried forward (draft pre-registration).
- Earlier, on the S&P 500 / Nasdaq-100 universe with returns in excess of
  SPY, every cell was inconclusive (10-day bullish −7 [−47, +32], 562
  dates). On that universe the fund-relative outcome cuts the event-level
  spread ~12% but, compared on the same events, doesn't narrow the CIs
  (`results/fund_relative.md`). The liquid universe adds ~40% more matched
  dates, and there the fund-relative CIs are much narrower than ex-SPY ones
  (5 days: 32 vs 57 bps wide; `results/liquid_universe.md`).
- Earnings don't explain it: SMT lows fall on earnings slightly more often
  than control lows (13% vs 9–11%), and removing them changes no reading
  (`results/earnings.md`).
- Shape (description only): hit rates 49–50%, win/loss ~1.0 on both sides.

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

## Limits

- **Survivorship.** The liquid universe draws from the 4,145 common stocks
  with total-return bars (of 11,930 listed); only 70 of its 1,841 names are
  flagged delisted, so it leans to survivors. The index universe misses 98 of
  794 members (7.2% of member-days, 71 a day in 2010 down to 9 in 2021),
  which the existing Tiingo ingest has already ruled out
  (`results/delisting_gap.md`). Same-date matching puts the bias on both
  sides, not into the delta directly.
- Delisted stocks that do have bars exit at their last close, which
  understates the loss when a stock is cancelled near zero.
- Sector and industry are today's classification, not point-in-time.
- The liquid universe reaches into mid caps, where 10 bps a trade is low.
- Intraday SMT (the original design) remains untested.

## Code

`src/signals/smt_divergence/`: `detect.py` (vectorised fractal swings and
pairing; the signal is dated when the later of the two assets' swings is
confirmed), `outcomes.py` (forward returns with the one-bar lag, trailing
beta, fund-relative returns), `compare.py` (matched delta, block bootstrap
over dates), `data.py` (loading capped at 2021-12-31, the liquid universe),
`explore.py` (first pass:
`python -m src.signals.smt_divergence.explore {data-analysis,baseline,measure,grid}`),
`power.py` (power pass:
`python -m src.signals.smt_divergence.power {fund-relative,earnings,liquid,delisting-gap,final}`).
Tests: `tests/test_smt_divergence_detect.py`.
