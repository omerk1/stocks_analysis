# Book ideas: pre-registrations

The confirmation tests from `docs/book-ideas/TASKS.md`, each written and committed here
**before** it runs. This follows the same discipline as
`docs/fundamentals/PREREGISTRATION.md` and `docs/modeling/PREREGISTRATION.md`: once an
entry has run, its text is frozen, and a result or any change of scope is a new dated
addendum below it, never an edit. Every run is logged whatever it finds, in a result
addendum under its entry (and in `docs/modeling/TRIALS.csv` only if it fits the
combined model).

---

## Earnings-day reaction and whether it holds (registered 2026-11-24)

- **Promoted from:** `docs/book-ideas/TASKS.md`, "7. Earnings-day reaction and whether
  it holds" (ideas 28 and 29 in `docs/book-ideas/IDEAS.md`). The book judges the
  market's reaction to a report rather than the reported numbers.
- **Why a new test:** the drift after a large own-history earnings surprise was
  inconclusive (`docs/fundamentals/PREREGISTRATION.md`, "F1: post-earnings drift beyond
  momentum", Result). That test sorted on the reported numbers and started from the
  10-Q filing, a median 6 days after the announcement. This one sorts on the price's
  reaction on the announcement day itself, and adds whether that reaction holds.
- **Not run before:** no reaction-day return has been sorted, plotted or scored against
  later returns in this repo. Counting the events below read dates only, no prices.

### Shared rules

The shared rules of `docs/fundamentals/PREREGISTRATION.md` ("Shared rules") apply
unchanged, except where this section says otherwise:

- **Window:** development only. Bars, events and outcomes end on 2021-12-31. An event
  whose 63-day window reaches past it is dropped, never truncated. Nothing after
  2021-12-31 is read.
- **Universe:** the point-in-time S&P 500 of the modeling caches
  (`dataset.universe_mask`: $20M dollar-volume floor, history-break rules), through the
  feature cache the drift test used, `data/models/features/sp500_fund` (end 2021-12-31,
  holdout closed). Delisted members stay in, with their terminal returns.
- **Lag:** the decision is made at the close of the hold-check day t (below) and trades
  at the open of t+1. Nothing after the close of t is used to form it.
- **Three verdicts**, against the band below:
  - **dead:** the whole interval sits inside the band. An effect big enough to matter is
    ruled out.
  - **inconclusive:** the interval spans zero and reaches past the band. That means
    underpowered, never "no effect".
  - **effect:** the interval excludes zero. The sign says which way. An effect whose
    point estimate is inside the band is reported as "real but too small to trade".
- **Effective N:** distinct decision dates, next to every event count.
- **Descriptive, never a verdict:** hit rate, average win over average loss, and skew
  next to every mean; per era and per year. No interval is put on these and nothing is
  killed on them.

### Hypothesis

Stocks whose earnings reaction-day return is in the top 10% of recent reactions, and
whose close 10 trading days later is still above the reaction day's close, outperform
their momentum-matched controls over the next 63 trading days. Mirrored as the short
side: stocks in the bottom 10% whose close 10 days later is still below the reaction
day's close underperform theirs.

### Events

- **The reaction day:** an `earnings_announcements` row's `reaction_date`, the first
  session whose bar can reflect the announcement (`docs/done.md` #137: the first item
  2.02 8-K after the period end, else the 10-Q/10-K itself; timing from the exact
  acceptance time in New York time). This is the same table and column the
  company-financials features read for `days_since_earnings`
  (`fundamentals.load_tables`). The drift test itself did not use the reaction day: its
  event was the filing's `known_at`, days later. So the reaction day comes from the
  table as built, with no change.
  - One event per `earnings_announcements` row, per ticker, as the drift test kept one
    per ticker. Share classes (GOOG/GOOGL) can repeat a company's event; it is 54 of
    ~19,000 events and stays in. Effective N is in dates either way.
  - The reaction day must be an eligible cache row for the ticker, so the cut is taken
    over index members.
- **The reaction-day return:** the total-return log return from the previous session's
  close to the reaction day's close, on `total_return` bars (Tiingo for delisted
  members), minus the same day's equal-weighted mean over eligible rows.
  - Close to close, so it holds the gap and the day's move whatever the timing (before
    the open, during the session, after the previous close).
  - Net of the day's universe mean so that a market-wide day doesn't move every
    reporter into one tail of the trailing cut. The cut is taken over a year of days, so
    the raw return would sort partly on the market.
- **"Top 10%", defined before looking at any return:** at or above the 90th percentile,
  or at or below the 10th, of every reaction event's reaction-day return over the
  previous 365 calendar days, strictly before the reaction day. Trailing, never
  full-sample, as the drift test's cut (`earnings_drift.trailing_cuts`), with at least
  200 such events; earlier events are left out.
- **Whether it holds:** the hold-check day t is the ticker's own 10th bar after the
  reaction day. A top-tail event holds if its close at t is above the reaction day's
  close; a bottom-tail event holds if its close at t is below it. Both on
  `total_return` closes. An event that doesn't hold is not an event for the verdict (it
  is a readout below). A ticker that stops trading before t has no event.
- **The event row is (ticker, t):** the ticker must be an eligible cache row on t with
  both momentum ranks, as the drift test required on its event date.
- **Dates:** reaction days from 2011-01-01 (the drift test's first event date; the
  cache starts 2010-01-04, so the trailing cut has a year behind it). The window t+1 to
  t+63 must end by 2021-12-31.

### Outcome and control

Both copied from the drift test (`docs/fundamentals/PREREGISTRATION.md`, F1, "Outcome
and control"; code `src/analysis/earnings_drift.py`), with the event row moved to t:

- **Outcome:** the total-return log return from the open of t+1 to the close of t+63,
  on `total_return` bars (`earnings_drift.forward_returns`).
  - A delisted ticker that stops trading inside the window keeps its return to its
    last close: the terminal return, never dropped. A live series that merely ends a
    few days early is not a delisting (more than 5 business days before the data's
    end counts as delisted).
  - Rows whose window a disputed price day reaches are dropped, events and controls
    alike (`dataset.drop_disputed`).
- **Horizon:** H = 63 only. The task asks about the following 63 days. No secondary
  horizon.
- **Control, momentum-matched:** on the same date t, eligible rows that
  - aren't within ±5 sessions of an event row (any reaction, any size, at its own t)
    of their own ticker, counted on the calendar (`earnings_drift.near_events`); and
  - whose latest reaction known at t isn't in either tail of the cut (the drift test's
    "current SUE isn't large"). A reaction counts as current for 200 calendar days, the
    staleness rule of the company-financials features.
  - They are bucketed by `mom_12_1_rank` quintile × `mom_1_0_rank` tercile. The event's
    delta is its outcome minus its bucket's mean control outcome. A bucket with fewer
    than 5 controls drops the event.
- **Why this control:** the question is "beyond momentum", and the task asks for
  momentum at least (`docs/book-ideas/TASKS.md`, "Analysis tasks"): momentum is what
  explained away the 52-week-high and pattern looks before. At t, the one-month rank
  `mom_1_0_rank` contains the reaction day and the 10 days after it, so the match takes
  out what the reaction's own short-term momentum already predicts. Size and volatility
  are a robustness tier, reported and not judged:
  - the same buckets × `log_dollar_volume_20d_rank` tercile;
  - the same buckets × `realized_vol_63_rank` tercile. A big reaction-day move is
    partly a volatile stock, so this one matters most for reading the result.

### Primary metric and kill criterion

- **Metric:** S = the date-weighted mean, over decision dates t, of each date's mean
  *signed* delta: + for top-tail events that held, − for bottom-tail events that held.
  That is the long-top / short-bottom return beyond momentum, per event.
- **Interval:** the 99% date-block bootstrap interval over the decision dates
  (`inference.bootstrap_ratio`, circular blocks of 2H = 126 decision dates, 1,000
  draws), as in the drift test. The shared rules explain why 99%: the nominal levels
  under-cover at these block counts. A precision check at 10,000 draws is reported
  next to it, as there, and doesn't replace it.
- **Band: ±10 bps per event.** Each event is one round trip, and 10 bps is one
  realistic round-trip cost for an S&P 500 name.
- **Verdict at the primary setting** (90/10 cut, 10-day hold, momentum match):
  - **dead** if the interval sits inside [−0.10%, +0.10%];
  - **inconclusive** if it spans zero and reaches past the band;
  - **effect** if it excludes zero.
- **Per side,** reported with intervals and the same three verdicts: the top tail's
  mean delta and the bottom tail's. The question's answer is S.

### Neighbours checked

Each with its point, interval and verdict, judged by the plateau rule: a verdict that
holds at the primary setting but flips sign at its neighbours is a lone pixel, not a
result.

- **Cuts:** 80/20 and 95/5, at the 10-day hold.
- **Hold windows:** 5 and 20 days, at the 90/10 cut. The outcome still runs from t+1 to
  t+63, so a longer hold starts the outcome later.
- Only these four plus the two robustness tiers. No other cut, hold, horizon or
  definition of "holds" is read without a new dated entry.

### Readouts (descriptive, never a verdict)

- **Raw, unmatched:** the event's outcome minus the same-date eligible mean. It shows
  how much the momentum match moves the number.
- **Does the hold add anything?** At the primary cut, the same signed delta for every
  tail event regardless of the hold check, and for the tail events that failed it.
  The book's claim is that the held ones are better than both.
- **The hold rate:** the share of tail events that held, per side.
- **Shape:** hit rate (signed delta > 0), average win over average loss, skew.
- **Per era:** 2011–2016 and 2017–2021; per year.
- **By timing:** before the open, after the close, during the session. The 8-K's
  acceptance time is a weaker clock for during-session filings (#137's check).
- **Costs:** events per year × 10 bps next to S, with 0 and 25 bps beside it.

### How it runs

- **Command:** `python -m src.analysis.earnings_reaction --db data/raw/market_data.sqlite
  --features data/models/features/sp500_fund` (a new module, built in the run's PR,
  that reuses `earnings_drift`'s forward returns, event exclusion, buckets, summary and
  trailing cut instead of copying them). It opens the database read-only, checks the
  holdout boundary, and writes nothing but its report (and a JSON copy with `--out`
  under `output/`).
- **No scorecard and no trial machinery:** this is an event test, not a model fit, so
  it gets no `docs/modeling/TRIALS.csv` row and no trial id, the same as the drift test.
  Its record is the result addendum under this entry.
- **Tests before the run:** the module gets unit tests on hand-made bars (the reaction
  return, the trailing cut, the hold check, the event row on t, the control exclusion,
  the terminal return) and a planted-effect check: on synthetic bars with a known drift
  after held tail reactions, the metric must recover it, and on bars without one it
  must not find one.

### Power

Counted from dates only (`earnings_announcements` against the cache's eligible rows,
no prices read):

- **Reaction events:** 19,084 from 2011 to 2021 whose 10-day hold and 63-day window fit
  before 2021-12-31 (about 1,735 a year), on 2,116 distinct reaction dates. The 5- and
  20-day holds give nearly the same counts (19,094 and 19,078).
- **Tail events:** the 90/10 cut keeps about 20% of them, ~3,800. The hold check is
  expected to keep roughly half of those (not measured: it needs prices), so ~1,500 to
  2,500 events on an estimated ~900 to 1,300 decision dates.
- **Expected interval:** the drift test, on the same universe, cache, outcome and
  interval, had 3,480 events on 1,167 dates and a 99% half-width of ~0.54% per event. It
  also found that the dates, not the events, carry the uncertainty (its 80/20 cut, with
  nearly twice the events, was no narrower). With fewer events on a similar number of
  dates, this test should come out at a half-width of about **0.55% to 0.70%**, five to
  seven times the ±0.10% band.
- **What that means up front:** a **dead** verdict is out of reach: it would need the
  whole interval within ±0.10%. The test can only say **effect**, if the signed return
  beyond momentum is above roughly 0.6% per event over 63 days, or **inconclusive**.
  The 80/20 neighbour won't fix that. The owner may prefer to approve it knowing this,
  or to widen the question before it runs (a new dated entry, not a silent edit).

### Known confounds

- **Volatility:** large reaction-day moves come mostly from volatile stocks, and the
  primary match is momentum only. The volatility tier is reported to show how much of
  the result that explains.
- **The same news as the drift test:** a big reaction usually goes with a big
  surprise. If both are inconclusive, the reaction day doesn't rescue the surprise; if
  this one shows an effect, it is not evidence for the surprise drift.
- **Missing companies:** the earnings table covers 91% (2010) to 97% (2021) of each
  quarter's members (#137); the rest are mostly delisted members with no verified CIK.
  Their reactions are missing, not their returns as controls, which biases the
  bottom tail toward zero (the names that kept falling are the ones that left).
- **During-session filings:** the 8-K can trail the press release, so some reaction
  days may be a day late. The timing readout shows whether those events differ.
- **Clustering:** events crowd into earnings seasons, which is why effective N is in
  dates and the interval uses date blocks.

### Outcomes

- **Effect, positive:** the reaction-and-hold rule carries information beyond
  momentum. It could become a combined-model input; that is a later, separately
  registered scorecard test, not adopted from this result.
- **Effect, negative:** the held reaction reverses. Logged as such; no "fade" rule is
  built from it without its own entry.
- **Dead or inconclusive:** logged as such. Not reframed (another cut, another hold,
  another horizon, reactions in ATR units) without a new dated entry.
