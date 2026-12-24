# SMT divergence: confirmation test, DRAFT 2026-12-13 (not frozen, not run)

**Status: draft for the owner's review. Nothing here has been run on data after
2021-12-31, and nothing will be until the owner freezes this text and says
"open holdout".** Edits before the freeze are recorded under "Draft history".

Promoted from: `EXPLORATION_LOG.md`, 2026-12-13 (power loop), the "Final
measurement" line; first seen as the L=10 lead on 2026-12-07 (the "diverged
stock lags" lead). The bullish half of that lead did not hold in the liquid
universe (10-day bullish delta +5 bps), so only the bearish cell is promoted.

## Hypothesis

When a stock makes a higher swing high that its industry or sector fund does
not confirm (the fund's matching swing high is lower than its previous one),
the stock **trails its own fund** over the next 10 trading days, compared with
stocks that made a higher high on the same date, in the same
relative-strength third, where the fund confirmed.

Why it could be real: a stock that pushes to a new high alone, without its
group, is the most likely to be running on stock-specific news, crowding or
short covering that fades. Why it could be an artefact (to be checked, not
assumed): survivorship in the universe, mean reversion of the stock's own
recent outperformance that the relative-strength match doesn't fully absorb,
earnings timing (checked in exploration: removing earnings-touched events
didn't change the sign).

## Event set (fixed from exploration, no re-tuning)

- Detector: `src/signals/smt_divergence/detect.py` at the default settings,
  L=5, R=2, Δt=3, max gap 60 bars. A = the stock, B = its fund
  (`data.INDUSTRY_FUND`, else `data.SECTOR_FUND`, today's classification).
- Event: a bearish pair (`kind="high"`) with `is_smt` true. Control: the same
  kind with `is_smt` false (the fund also made a higher high).
- Signal dated at max(t2, t'2) + R; entry at the close one bar later
  (`outcomes.ENTRY_LAG`).
- Universe: the point-in-time liquid top 1,000 (`data.liquid_member_mask`:
  monthly, median dollar volume over the 60 bars before the month), common
  stocks with total-return bars, delisted included; the stock must be a
  member on the signal date.

## Outcome, effect, inference

- Outcome: 10-day forward return of the stock minus beta × its fund's over
  the same window (`outcomes.event_relative_returns`), beta from the trailing
  252 bars (`outcomes.trailing_beta`), in bps. Delisted names exit at their
  last close.
- Effect: the stratified matched delta (`compare.matched_delta`), strata =
  signal date × relative-strength third (126-bar return percentile within
  the liquid universe on the signal date). Events without a same-stratum
  control drop out; the matched share is reported.
- CI: 95% block bootstrap over event dates, blocks of 40, 2,000 draws, seed 0.
- Effective N: distinct signal dates of matched events, reported with the row
  count.

## Registered test grid and multiplicity

**One primary cell**: bearish SMT, 10 days, fund-relative, default settings.
No correction needed for one cell. Reported alongside it, description only
(no verdict): the 5- and 20-day horizons, the ex-SPY outcome, the 18-setting
grid, and hit rate / win-loss / skew.

## Verdicts and kill criteria (pre-committed; three-verdict rule as in the divergence-context study)

Read in the signal's direction: as a short, gain = −delta. Cost hurdle **20
bps round trip** (the universe reaches into mid caps; the stricter number so a
survivor isn't flattered), 10 bps annotated alongside, with signals per year.

Checked in this order (the study's own `explore.reading()`), every outcome
covered:

- **Dead** (a successful outcome): the whole CI of the short's gain sits
  inside ±20 bps.
- **Alive**: the whole CI sits above the 20 bps hurdle (its low end clears
  the cost, so the trade is net positive at the conservative end).
- **Works against the signal**: the whole CI sits below 0.
- **Excludes 0, below hurdle**: the CI is above 0 but its low end doesn't
  clear 20 bps. Not Alive; logged as a real but untradeable difference.
- **Inconclusive**: anything else (the CI spans 0 and reaches past the
  band); logged as underpowered, never as dead.
- A cell can't be Alive if the plateau fails: the sign of the 10-day bearish
  delta must be negative in a majority of the grid's settings that have a CI.

For reference, not a prediction: the development window gave a gain of
about +31 bps [+7, +57] as a short (1,146 dates; see `results/final.md` for
the current numbers), which reads **Excludes 0, below hurdle** under this
rule (Alive would need the CI's low end above 20 bps).

## Holdout window and power (the load-bearing part)

- Proposed window: signal dates 2022-01-03 → 2026-08-18 (the data end
  registered for the modeling holdout test, done.md #196), forward windows
  allowed to run to the last bar before 2026-08-18 + 10 trading days only if
  the bars exist; otherwise the window ends 10 bars earlier. Owner's call.
- Power: about 95 event dates a year in development → about 440 in the
  holdout. The CI width scales roughly with 1/√dates, so expect about 50 ×
  √(1,146 / 440) ≈ 80 bps, a half-width of ~40. If the true gain is ~30 bps
  the likely reading is **Inconclusive**; Alive needs a gain of roughly 60
  bps or more (low end above 20 with a ±40 half-width), well beyond what
  development showed, and Dead needs the effect to be near zero. **Read
  plainly: this test can't make the idea tradeable at the 20 bps hurdle
  unless the holdout is much stronger than development.** The owner may
  decide that's not worth spending the holdout on. This
  is stated now so an Inconclusive result is read as expected, not as a
  failure of the idea.
- Pre-committed disposition if Inconclusive: no re-run with new settings; a
  power amendment (pooling development and holdout is **not** allowed) may be
  proposed as a dated addendum only before any further data is read.

## Prerequisites before this can run (separate PR)

1. The owner freezes this text (a dated "Frozen" line) and says "open
   holdout".
2. `data.load_wide` and the liquid-universe loader take an explicit
   holdout end (today they are capped at 2021-12-31 by design).
3. Holdout coverage check, as for the modeling test: how many liquid names
   that delisted in 2022–2026 have bars (survivorship is the biggest caveat
   in development: 70 of 1,841 names flagged delisted).
4. Earnings dates and fund mapping available through the window.

## Draft history

- 2026-12-13: first draft (power loop step 6).
- 2026-12-13: verdicts aligned with `explore.reading()` after code review: Alive = whole CI above the hurdle (was: CI excludes 0 and the point estimate clears it); added "works against the signal" and "excludes 0, below hurdle" so every outcome has a pre-committed reading; power paragraph says what Alive would need.
