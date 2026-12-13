# SMT divergence study: overnight loop state

Exploration only: nothing here is a finding. Daily bars, development window
2010-01-01 → 2021-12-31; nothing after 2021 is read. One step per loop
iteration, committed after each.

| step | what | status |
|---|---|---|
| 0 | setup: worktree, 13 ETFs, VIX3M | done 2026-12-07 |
| 1 | design note (`DESIGN.md`) | done 2026-12-07 |
| 2 | data analysis: minimal detector, counts, clustering, regimes | done 2026-12-07 |
| 3 | baseline: forward returns for control and unconditional | done 2026-12-07 |
| 4 | module `src/signals/smt_divergence/` + tests | done 2026-12-07 |
| 5 | measure vs control | done 2026-12-07 |
| 6 | one error-analysis pass over the fixed grid | done 2026-12-07 |
| 7 | logs, findings, draft pre-registration, review, done.md, PR | done 2026-12-07 (PR) |

## Notes

- Step 0: ETFs logged in `docs/backfills.md`. VIX3M = FRED `VXVCLS`, added to
  `fred_client.CURATED_SERIES` / `SAME_DAY_PUBLISHED_SERIES` (code change →
  done.md entry at the end). Decided: skip VIX9D/VVIX/SKEW (one context
  variable keeps the number of looks down).
- Breadth already exists: `data/derived/analysis.sqlite` table `breadth`
  (pct_above_sma50/200, n_advancing/declining, ad_ratio, per index slice),
  so step 2 reads it instead of computing a new series.
- Worktree has untracked symlinks: `.env`, `data/raw/market_data.sqlite`,
  `data/derived/analysis.sqlite`. Don't commit them.
- Step 1: fractal swings (L/R) chosen over the zigzag pivots (fixed
  confirmation lag). Control = same A lower low where B also broke down;
  unmatched pairs dropped from both sides. Relative-strength rank computed
  in-study over the point-in-time universe (stored table misses delisted).
  Industry → fund mapping still to be written in step 2.
- Step 2: minimal detector `src/signals/smt_divergence/detect.py` (vectorised,
  signal = max(t2, t'2) + R so a later B swing never leaks), loader `data.py`,
  runs in `explore.py data-analysis` (~2 min). Results in
  `results/data_analysis.md`, one line in `EXPLORATION_LOG.md`. Things for
  later steps:
  - Universe gap: ~473 members/day with bars against ~600 expected. Delisted
    names without Tiingo bars are missing (the same gap the divergence study
    logged). Report as a limit; not fixable tonight.
  - Event and control live in different regimes (SMT rare in sell-offs), so
    the stock comparison must be same-date (C1) at minimum. Index pairs can
    only be described.
  - Main family for steps 3–5: stock vs fund (most distinct dates).
  - `bull_20d` ≈ 90% of `bull_swing`; report it, don't lean on it.
- Step 3: `explore.py baseline` (~40 s), `results/baseline.md`. Control ≈
  same-date average (no reversal edge to net out). Step 5 should also give
  the delta in bps (ATR × median atr_pct) to read against the ±20 bps band.
- Step 4: one-bar lag moved into `outcomes.py` (the only place it's
  applied); `tests/test_smt_divergence_detect.py`, 21 tests: swing timing,
  flat bottoms, NaN windows, SMT vs control, signal = max(t2, t'2) + R,
  bearish mirror, max gap, 20-day flag, tie-breaking, a truncation
  look-ahead test, ATR NaN, the loader's 2021-12-31 cap, entry lag and NaN
  past the last bar. Baseline rerun after the refactor: results identical.
- Step 5: `compare.py` (stratified matched delta + pooled delta, 20-day block
  bootstrap over dates; 4 tests), `explore.py measure` (~40 s),
  `results/measurement.md`. Null across the board, inconclusive by the
  three-verdict rule. Added C2r (date × RS third) after the first run for a
  structural reason (sector match ≈ same fund), disclosed in the results
  header. Step 6 should use C2r, stock vs fund, bull_swing, 5 and 10 days,
  as its plateau read.
- Step 6: `explore.py grid` (~70 s), `results/grid.md`. No plateau; the
  L=10 corner (both directions underperform) is a lead at most. Step 7:
  findings summary should say "inconclusive, no pre-registration warranted
  for the SMT reading"; the L=10 "diverged stock lags" lead could be a
  separate, later idea (owner's call), not part of this PR.

## Power loop (2026-12-13)

Branch `smt-divergence-power` (from `smt-divergence`, PR base `smt-divergence`).
Goal: a firmer verdict for the stock-vs-fund bullish idea, plus a draft
pre-registration for the "diverged stock lags" lead. Code for the reruns:
`src/signals/smt_divergence/power.py` (one subcommand per look).

| step | what | status |
|---|---|---|
| 1 | fund-relative outcome (minus beta × own fund) | done 2026-12-13 |
| 2 | earnings check | done 2026-12-13 |
| 3 | bigger point-in-time liquid universe (top 1000 by dollar volume) | done 2026-12-13 |
| 4 | delisting gap: count, fill via existing Tiingo tools if possible | done 2026-12-13 (no fetch possible) |
| 5 | final measurement on the best-powered combination + grid plateau | done 2026-12-13 |
| 6 | draft PREREGISTRATION.md for the lag lead (no holdout run) | done 2026-12-13 (draft) |
| 7 | review, done.md, PR, stop | done 2026-12-14 |

Notes:
- Step 1: `outcomes.trailing_beta` (252 bars, min 126, known at the signal
  close) and `outcomes.event_relative_returns`; `Family` carries `b_close`
  and `beta` for stock vs fund; events gain `relret_{h}` / `relret_{h}_atr`.
  Verdict logic factored into `explore.reading()`. Spread only −12%, so the
  outcome alone won't settle the bullish cell; bear 5d reads dead. For step 5,
  CI width decides: fund-relative is narrower at 10/20d, ex-SPY at bull 5d.
  Runs take ~45 s (`venv/bin/python` in the main checkout).
- Step 2: `power.py earnings` (~45 s), `results/earnings.md`. Earnings
  confound small (SMT lows on earnings 13% vs 9–11% for controls); filtering
  costs dates and widens CIs, so step 5 uses all events (no earnings
  filter), with the filtered cells as a robustness line.
- Step 3: `power.py liquid` (~5 min: `source_members` scans bars_1d once),
  `results/liquid_universe.md`. New in `data.py`: `liquid_member_mask`,
  `common_stocks`, `delisted_flags_listing`; `load_wide(members=...)`.
  Best-powered so far: liquid universe + fund-relative (bull 5d dead,
  10d width 43). Survivorship is the big caveat — step 4 decides whether
  Tiingo can fill delisted names (that would help both universes).
- Step 4: `power.py delisting-gap`, `results/delisting_gap.md`. Nothing to
  fetch with existing tools (all 233 Tiingo targets decided); no
  backfills.md entry since nothing was fetched. Owner question for later,
  not blocking: whether to add hand-entered names for the 17
  `no_reference_name` members. Step 5: liquid universe + fund-relative
  outcome (narrowest CIs: bull 5d width 32, 10d 43); run the fixed 18-cell
  grid on it plus the cost table and shape.
- Step 5: `power.py final` (~6 min), `results/final.md`; SUMMARY.md
  rewritten to the current state. Bullish 5d dead, 10/20d inconclusive, no
  plateau. Bearish 10d plateau (negative in 16/18, CI < 0 in 6). The
  bullish half of the lag lead didn't hold in the liquid universe, so the
  pre-registration (step 6) should name the bearish cell: stock's higher
  high unconfirmed by its fund → trails its fund over 10 days.
- Step 6: `PREREGISTRATION.md` drafted: one primary cell (bearish, 10d,
  fund-relative, liquid universe, default settings), 20 bps hurdle (10
  annotated), proposed holdout 2022-01-03 → 2026-08-18, expected CI
  half-width ~40 bps so Inconclusive is the likely reading. Owner decides
  whether to freeze; nothing run.
- Step 7: one review round (5 important, 5 nits). Fixed: fund leg at
  delisting, liquid-mask stale slots, same-event comparison, per-event
  earnings coverage, pre-registration verdicts aligned with `reading()`;
  plus bear readings in the grid, matched signals/yr, cost lines in
  fund_relative.md. Skipped nits: hardcoded counts in the survivorship
  caveat, RS rank over fund-mapped names only. All four results rerun; no
  third review (owner's no-patch-spiral rule).
