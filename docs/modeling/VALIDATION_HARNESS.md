# Validation harness — design

**Status:** design, 2026-09-30. Steps 1–4 built (§9). This is the first modeling code, and
every model result depends on it, so it gets built and checked before any real fit.

**What it is:** one pipeline that takes a feature panel and a model, and returns
out-of-sample metrics with honest confidence intervals, logging every trial. It
*enforces* the requirements `ma_study_insights.md` already derived, and doesn't restate
them:
- **§3** — the baselines the model has to beat (the harness uses B0, B2–B4; §5).
- **§4** — the barrier target and horizons.
- **§5** — the requirements table: purge, embargo, effective N, seeds, plateau,
  synthetic gate, costs.

Where this doc says "per §5", that table is the source.

---

## 1. Invariants the harness enforces in code (not by convention)

| # | invariant | enforced by |
|---|---|---|
| H1 | **Holdout locked.** No row dated after 2021-12-31 is loaded unless `open_holdout=True` is passed explicitly, and that flag is recorded in the trial log. | `dataset.load(...)` raises; test asserts it. |
| H2 | **One-bar lag.** Features are known at the close of *t*; the position is entered at the **open of t+1**. | Barrier labels start at t+1 (§3); features come through `apply_lag` or the level-snapshot roll-forward (`LRP.md` §4); leakage test (§8). |
| H3 | **Point-in-time universe.** A row exists only if the ticker was a member on *t* (`db.read_index_membership(as_of=t)`, with `ticker_renames.apply_renames` so renamed members keep their prices), passes the liquidity floor on trailing data, and passes `history_breaks.training_eligibility`. | `dataset.universe_mask(...)`; the same function is used at training and prediction time (backlog, history-breaks follow-up (b)). |
| H4 | **No full-sample statistics.** Every normalisation and rank is trailing or per-date. | Feature registry declares each feature's construction; leakage test perturbs the future (§8). |
| H5 | **No overlap leakage.** Training rows whose label window reaches into a test fold are purged; an embargo follows each test fold. | `splits.py` (§4), with a test that no train label window intersects a test date. |
| H6 | **Effective N.** Every metric row carries `n_rows` and `n_dates`; a fold or subgroup under `MIN_BLOCKS × block_length` dates is reported as "not computable", never silently pooled. | `metrics.py` + the existing `InsufficientBlocksError`. |
| H7 | **Every trial logged**, including failed and abandoned ones. | `trial_log.py` appends before returning results (§6). |

---

## 2. Data contract

The harness consumes one long table, one row per (ticker, date) in the universe:

```
ticker, date                      keys
universe flags                    in_sp500, in_ndx100, in_r1000_proxy, ... (PIT, per row)
eligible                          H3 mask (membership ∧ liquidity ∧ training_eligibility)
features ...                      float32, already lagged; each registered (§7)
label columns ...                 one per barrier cell (§3), plus label_end_date
```

- **Assembly:** from the cached MA panel (`features/panel.py::read_panel`, extended per
  `ma_study_insights.md` §7) plus new feature families, joined on (ticker, date).
  Families never recompute each other's inputs (CLAUDE.md style: "every module reads
  from cache").
- **Liquidity floor:** trailing 20-day median dollar volume, per universe. Defaults:
  - S&P 500, Nasdaq-100, R1000 proxy: $20M.
  - R2000 proxy: $5M, plus a $5 price floor.

  Measured on the 2021 rank day: $20M removes 8% of R1000-proxy members but 86% of
  R2000-proxy members (PR #129). Both levels are config values, and each trial logs the
  ones it used.
- **Survivorship tag:** each row carries `capped_bucket` (the weak/bearish states the MA
  study caps). Every metric table reports the fraction of evaluated rows in it (per §5).

---

## 3. Labels: the barrier surface

New `src/models/labels/barriers.py`. It's the triple-barrier labeler `ma_study_insights.md`
§4 found missing; the MA layout's `labels/barriers.py` was never built.

For entry at the **open of t+1**, price `P0`, ATR `A = atr_14(t)` (already lagged),
upper `P0 + U·s·A`, lower `P0 − D·s·A` with `s = √(H/21)` (the grid's barriers are quoted
at H = 21 and widen with the horizon; see Grid below), horizon `H` trading days
(bars t+1 … t+H):

| output | meaning |
|---|---|
| `hit(H,U,D)` | +1 upper first, −1 lower first, 0 neither by t+H |
| `hit_day` | bars until the first hit (NaN if none) |
| `terminal_ret` | close(t+H) / P0 − 1, used for "neither" rows and for EV |
| `mfe`, `mae` | max favourable / adverse excursion in ATR over the horizon (extends `path_metrics.py`) |
| `label_end_date` | date of bar t+H, used for purging |

Rules:
- **Same-bar tie** (one bar's high ≥ upper and low ≤ lower): counted as **the stop
  first** (−1), the conservative reading of daily bars. `tie_count` is logged per cell.
  The share of ties is reported per horizon; it's the reason H=5 is diagnostic only.
- **Gap through a barrier** at the open: the fill is the open price, not the barrier.
  EV uses the actual fill, so a gap down through the stop costs more than D.
- **Delisting inside the horizon:** the label resolves on the last available bar, and
  the row is flagged. This fires for the 132 delisted members read from Tiingo
  (Done #83); the 101 still missing never reach it (backlog).
- **Disputed price days:** a label is dropped, not resolved, when its ticker's vendor
  has a reviewed disputed day (`market_common/price_disputes.csv`: a corporate action
  one vendor gets wrong, or the vendors disagree and it's unknown which is right) in
  its window or in the 42 bars before it (the ATR its barriers are sized with), counted
  on the ticker's own bars. The label manifest records how many (`n_disputed_dropped`);
  0.41–0.61% of eligible S&P 500 rows, 2010–2021 (Done #86). A ticker whose yfinance
  error masking can't fix (T's dividend drift) is read from Tiingo instead
  (`market_common/vendor_overrides.PREFER_TIINGO`).
- **Grid (v1):** H ∈ {5 (diagnostic), 10, 21, 42, 63}, U ∈ {2, 3, 4}, D ∈ {1, 1.5, 2},
  every distance × √(H/21). That's 45 cells, fixed before any fit. 126-day horizons (M18's
  52-week family) are a separate, later grid, because at H=126 the study had about 10
  independent blocks (§4 of the insights doc).

  **Revised 2026-10-06, before any fit.** The original grid used U ∈ {1, 2, 3} ATR at
  every horizon. A label check on eligible S&P 500 point-in-time rows (2010–2021, 1.37M
  rows, 642 tickers) showed that made the horizon nominal:
  - The time to reach a barrier grows with the square of its distance, so a fixed 1–3 ATR
    barrier is reached in days, whatever H is.
  - 1/1 resolved in 3.4 days on average at H = 21, 42 and 63 alike, 85% within 5 days.
  - Even 3/1.5 resolved in its first third 85% of the time at H = 63, with 1% "neither".

  Scaled by √(H/21), a cell keeps its shape across horizons. 2/2 is 48/40/12% (target /
  stop / neither) at H = 10 and 55/36/8% at H = 63, and resolves in about the first third
  at every H.

  U = 1 is dropped: it's decided by a few days of noise, costs eat a 1-ATR target, and
  tight 1:1 targets aren't how positions are managed. U = 4 is added, so R/R runs 1:1 to
  4:1.

  A random-walk check confirmed the labeler itself. On an intraday-simulated walk it named
  the true first barrier on every row except two same-bar ties, and P(target first)
  matched D/(U+D) (`test_labels_match_first_passage_on_a_random_walk`).

  `BarrierCell` keeps the nominal U, D (`upper`, `lower`) and the actual distances
  (`upper_atr`, `lower_atr`); labels and EV use the actual ones. At H = 5 the scaled
  barriers are ~0.5 ATR and ties reach ~5%, so H = 5 stays diagnostic.
- **Short side:** the same labeler with the barriers mirrored. It's computed from day
  one as a diagnostic (`IDEAS.md` §6).

---

## 4. Splits

New `src/models/splits.py`. Dates are the unit, never rows.

- **Outer folds:** walk-forward with **yearly test folds 2014–2021**. Features need
  about a year of warmup from 2010, and 2011–2013 is the first training window.
  - **Expanding** (train on everything before the fold) is the primary scheme.
  - **Sliding** (train on the last 3 years) is secondary.

  A large gap between the two is reported as a regime-drift signal.
- **Purge:** drop training rows with `label_end_date ≥ test_start`.
- **Embargo:** 21 trading days (≥ H for H ≤ 21; H for longer horizons), applied on both
  sides for any scheme where training data follows test data. That's only the nested
  inner folds here.
- **Nested inner folds** (inside each outer training window, same walk-forward shape)
  for hyperparameters and for stacking family scores (`IDEAS.md` §2b option 2). The
  outer fold never sees a model or score tuned on it.
- **Reporting splits:** per calendar year, and 2010–2015 vs 2016–2021 (per §5). A
  feature group whose sign flips between the halves does not ship.

---

## 5. Models and baselines

One interface: `fit(X, y, sample_weight) → self`, `predict_proba(X) → P(+1), P(−1), P(0)`.

- **Baselines B0, B2–B4** (`baselines.py`), from `ma_study_insights.md` §3. Each is a
  model with a fixed column set (`features/baseline.py`, the study's own definitions,
  as per-date ranks):
  - B0: the training class frequencies, the same for every row
  - B2: momentum (`mom_12_1`), volatility (`realized_vol_63`), sector
  - B3: B2 + reversal (`mom_1_0`)
  - B4: B3 + extension (`dist_pct_sma_50`)

  B2–B4 are the v1 learner itself on those columns, so beating B4 means the extra
  columns carry information. B2 is also run once in its matched-stratum form, to
  confirm the two agree.

  Dropped 2026-10-03:
  - **B1 (the date's own outcome rate).** Within-day skill is measured directly by the
    IC and the top-k excess over that day's mean return (`metrics.py`).
  - **B5 (the Tier-2 slope percentile).** One fragile cell out of 107 is too weak to be
    a rung.
- **v1 learner:** gradient-boosted trees (scikit-learn's `HistGradientBoostingClassifier`, already
  installed; LightGBM-style histogram boosting without a new dependency), one three-class model (+1 / −1 / 0)
  per (H, U, D) cell. That's option (a) of `IDEAS.md` §1,
  chosen for v1 because it's simplest to calibrate and check. Option (b), the path
  distribution, comes later and is judged against (a) on the same folds.
- **Monotonicity check after prediction:** for fixed H and U, P(stop first) must not
  fall as D shrinks. Violations are counted and reported, not silently fixed.
- **Calibration:** isotonic, fitted on the inner folds only.
- **Seeds:** every trial runs at 3 seeds; the across-seed spread is reported next to the
  across-fold spread (per §5).

---

## 6. Metrics, inference, and the trial log

**Per fold, per cell:**
- Brier score and log loss.
- Reliability curve (10 bins).
- Per-date Spearman IC of P(+1) vs realised outcome.
- `n_rows`, `n_dates`, `tie_share`, `capped_bucket` share.

**The notification metric (`IDEAS.md` §11):** each day, take the top k (k ∈ {5, 20}) rows
by expected value, where
`EV = P(+1)·U·A − P(−1)·D·A + P(0)·E[terminal_ret | 0]`, net of cost. Report their
realised hit rate and realised EV after cost at 10 and 25 bps round trip. The
best-cell-per-ticker choice happens *before* evaluation, so the winner's curse (`IDEAS.md`
§1) is inside the measured number, not outside it.

**Model vs baseline:** every comparison is a difference on the same rows, with a
date-block bootstrap CI.
- Block = 2H.
- Draws are **archived**, not just the CI (per §5), via a draws-returning variant of
  `stats/inference.py::block_bootstrap_series`.
- Models are ranked by the near CI edge, not by an extrapolated p-value.

**Multiple testing:** each experiment pre-registers its trial count. BH at q = 0.10 runs
once at the experiment's close. "Best of K models" claims use White's Reality Check
(`stats/multiple_testing.py`). A finished experiment is never re-ranked against a later
experiment's denominator.

**Plateau:** for every tuned hyperparameter or threshold, the ±20% neighbours' metric is
reported next to the chosen value. A lone best is noise.

**Trial log:** `docs/modeling/TRIALS.csv`, append-only like the study's
`EXPERIMENTS.csv`. One row per trial, including failed ones:
- `trial_id`, date, `experiment_id`
- git SHA; feature groups and their priors
- universe and liquidity floor; label cell(s); fold scheme; seeds; hyperparameters
- the metric summary with CIs, `n_dates`
- `open_holdout`
- an outcome line

Draws and per-fold detail go to `data/models/<trial_id>/` (untracked). The pre-registration
text per experiment goes in `docs/modeling/PREREGISTRATION.md`, the same two-phase commit
as the MA study: pre-register, commit, run, log.

---

## 7. Feature registry

New `src/models/features/registry.py`. Every feature column declares:
- **family and shape:** dense / event / level-set / static / market-wide
  (`IDEAS.md` §2b);
- **prior:** supported / weak / null (`IDEAS.md` §2);
- **source function, warmup in bars, and whether it's per-date ranked.**

Ablations run by *group*, in prior order: supported, then weak, then null. A null group
stays only on an out-of-sample gain over the step before it. Dropping a group is an
operational decision; the trial's recorded outcome distinguishes a **demonstrated null**
(the whole CI sits inside the pre-committed minimum-relevant-improvement band) from
**inconclusive** (the CI spans zero but extends beyond the band — underpowered, not
evidence of no effect). Rule and dating: `LRP.md` §3 kill criterion, amended 2026-10-07.

**Built (step 4), minimal.** `registry.py` declares every column decided at the close of
*t*, not just model inputs: each entry has a `role` (`model`, `universe` for the H3
filters, `decision` for the EV ranking's ATR %). The leakage gate (§8) runs every
registered source, so a feature registered later is covered automatically.
`BoostedModel` refuses a column that isn't registered (`check_columns`); only the
synthetic gates and unit tests opt out. The baseline columns, the
universe filters and `atr_pct` are registered today. `sector` is registered as static
(not bar-derived, so the leakage gate can't cover it).

**MA family (E1 step 1, 2026-10-06).** `features/ma_family.py` registers the
`ma_study_insights.md` §2.2 v1 list as group `ma`, computed on the harness's timing (row t =
close of t) with the study's own functions, all scale-free:
- **supported:** `slope_log_21_sma_50` (rank) and `ribbon_agreement_state`;
- **weak:** `dist_z_sma_20`, `dist_from_52w_low`, `stack_fully_bearish`,
  `log_dollar_volume_20d` (rank), `macd_hist_pct`, `ribbon_width_pctile`, `dist_z_sma_200`,
  `slope_log_63_sma_50` and `adx_14`. The last three priors were assigned when E1 was
  planned.

Changes from §2.2:
- the absolute-slope column is dropped (it's for linear models; the learner is a tree);
- MACD is its histogram over the close (price units fail the leakage gate);
- dollar volume is a per-date rank, not a tercile;
- ADX is the level, not the regime bucket.

**Indicators and market regime (combined-model step 2b, 2026-10-10).** The lean list, one
column per idea (`IDEAS.md` §2's near-copy rule), every prior null:
- **volatility** (`features/indicators.py`): `bb_width_pctile` (Bollinger 20/2 width as a
  trailing 252-day percentile), `atr_ratio_5_63`, `rvol_21_pctile_252`;
- **volume:** `rel_volume_20` (rank), `updown_volume_20` (signed volume share, OBV's 20-day
  change made scale-free);
- **oscillator:** `rsi_14` only. %K, Williams %R and Bollinger %b are left out (M17: RSI/%K
  corr 0.86 with `dist_z_sma_20`; %R = 100 − %K; %b is another SMA20 z-score). RSI stays for
  M17's sign flip near the MA, an interaction for the tree.
- **market** (`features/market.py`, the same value for every ticker on a date): SPY's
  `spy_dist_sma_200`, `spy_slope_log_63` (of its SMA50) and `spy_rvol_21`; breadth
  `breadth_above_sma50`, `breadth_above_sma200` and `adv_dec_10` over the point-in-time
  members, delisted ones included (Tiingo fallback). `signals/breadth` isn't reused: it
  reads one vendor with no fallback, so delisted members would drop out;
- **relative:** `sector_rel_mom_63` (63-day return minus the median of that day's sector
  members) and `sector_rank_mom_63` (its rank among them). Sector ETFs can't cover 2010–21
  (XLRE starts in 2015, XLC in 2018). The current-state `sector` leak carries over.

Market-wide and sector columns come from a `PanelSource`: it sees every member's bars at
once, plus a `market.PanelContext` (membership, sectors, the benchmark). The leakage gate
perturbs all of those bars, so these columns are gated like the rest. The synthetic inputs
add a SPY, three sectors, and one ticker out of the index for a year. `--smoke-db` reads the
real membership. A market-wide column's warmup is counted on the benchmark's bars. A
market-wide column can't change which names make a day's top k on its own (every name has
the same value that day); it acts only through interactions. In the vendor check the panel
columns treat the compared tickers as the index, on the rows both vendors have (so a coverage
difference doesn't pass for a value difference). A market-wide gap is scaled by the SD over
time (there is no cross-section), and a column that neither vendor defines is reported, not
failed.

The gate caught one tie: two windows of cent prices can hold the same values, so their widths
or vols tie exactly. Pandas' running-sum rolling std breaks the tie in float after a later
split or dividend, and a trailing percentile rank would then depend on it. Values are rounded
to 9 decimals before ranking; the same goes for the cross-sectionally ranked
`rel_volume_20` and the sector returns, where two names can tie exactly. The cache's panel
source reads every name that was a member of the universe's indices in the window (recorded
as `panel_membership_indices`); the per-ticker sources are still computed on the eligible names only.

**Ties.** Comparisons between price moves or levels use a tie tolerance (1e-9 × close):
ADX's "which move is larger", the ribbon's "slope > 0" and the stack's ordering. Quoted
(cent-rounded) prices tie exactly, and a later split or dividend breaks such ties in
floating point. A strict comparison would then make the value at *t* depend on corporate
actions after *t*. The real-bar smoke run caught it on ADX (Tiingo's cent prices; up to 3.9
ADX points). The gate's synthetic bars are now cent-rounded, so the synthetic gate catches
this class too.

`features/cache.py` builds one cache of every registered model column for a universe's
eligible rows, ranked per date over those rows (`python -m src.models.cli build-features`).
S&P 500 2010–2021: 1,371,246 rows, 642 tickers (112 from Tiingo), no column more than 1.0%
missing.

---

## 8. Gates that run before any real fit

`python -m src.models.cli run-gates` (`gates.py`, data from `synthetic.py`; the tests in
`tests/test_models_gates.py` call the same pass/fail functions at a smaller size). Gate
CIs are 99%, not the 90% used for reporting, so that a gate fails on a bug, not on one
draw in ten.

1. **Synthetic planted-effect gate** (port of `moving_averages/synthetic.py`, per §5):
   - Labels are drawn straight from known probabilities, not from simulated prices, so
     the size of the effect is exact. A per-ticker AR(1) feature `x` raises P(+1) by
     δ = 0.10 when it's above 0, taking it from P(−1). A market-wide regime moves every
     ticker's base rates together; no feature sees it. Tickers join late and delist
     early, as in the point-in-time universe.
   - Run through the real `fit_predict` (with calibration) on walk-forward folds, and the
     real paired bootstrap against B0. The Brier gain's CI must contain the exact oracle
     gain, −δ²/2.
   - A pure-noise feature with the same persistence must show no gain (its CI's near edge
     doesn't clear 0).
   - The feature one bar late must lose the expected share of the gain. With persistence
     ρ = 0.7, the oracle gain is −2δ²·arcsin(c²/(1+c²))/2π, where c = ρ/√(1−ρ²); that's
     about a third of the unshifted gain. Its CI must contain that value and lie entirely
     above the unshifted CI.
   - The recovered uplift in P(+1) is reported too: δ, and 2δ·arcsin(ρ)/π one bar late.
2. **Label-shuffle gate:** outcomes are permuted among each date's rows. Each date keeps
   its outcome mix, but which ticker got which outcome is lost. Within-day skill must
   vanish: the mean daily IC and the top-5 and top-20 excess over the day's mean have CIs
   containing 0. The Brier gain over B0 must vanish too. That last check is valid only
   because no synthetic feature knows the date's regime; on real data a market-wide
   feature could keep a legitimate gain. The same within-day measures on the unshuffled
   panel must detect the planted skill, so a pass isn't vacuous. (Replaces "collapse to
   B1", dropped 2026-10-03.)
3. **Leakage gate:** every registered source (§7) is recomputed after perturbing
   everything after *t*:
   - the future price path;
   - a future split: earlier adjusted prices and volumes are rescaled, and the split is
     added to that vendor's splits;
   - a future dividend: earlier total-return prices are rescaled;
   - a delisting right after *t*: later bars are removed (catches a column that reads
     whether a next bar exists).

   Every value dated ≤ *t* must be unchanged. A split or dividend after *t* rescales every
   earlier adjusted price, so a column may use price *ratios* from the past, never
   adjusted price *levels*. Two planted canaries (tomorrow's close, an adjusted price
   level) must be caught, the labels across *t* must move, and each column's first value
   must sit at its declared warmup. It runs on synthetic bars; a read-only smoke run
   (`--smoke-db`) repeats it on real bars from both vendors.
4. **Purge gate:** labels come from the real `barrier_labels` on synthetic bars (with
   holidays and delistings, so some windows are truncated). For every v1 horizon, both
   fold schemes and their inner folds, with and without the embargo: no training label
   window touches its test period. Then `fit_predict` is traced with a recording model.
   No row it fits on reaches the period it's evaluated on, or the outer test year, and
   the calibration rows are exactly the inner test years. A canary (the training window
   without the purge) must touch the test period in every fold.

Any gate failing means no result from the harness is trusted. This is the same rule as
the MA study's `validate-synth`.

**Not covered by any gate:** a column that is constant over time but differs by data
vendor. A ticker is read from Tiingo only when yfinance has no bars for it at all, which
in practice means it was later delisted. Delisted members' sectors also come from SEC SIC
codes, everyone else's from Yahoo. If Tiingo's bars differ systematically (volume scale,
gaps), a model could learn "Tiingo-looking" = "will delist". Perturbing the future can't
show that, so `python -m src.models.cli vendor-check` covers it: a same-ticker gate (live
tickers stored on both vendors, every model input, and the raw value behind each ranked one,
computed from each; passes when a vendor classifier stays at AUC <= 0.55 and, per column,
the median gap is < 0.05 SD, <= 5% of rows are off by > 0.1 SD and <= 1% are missing on one
vendor only; non-zero exit otherwise), plus, with `--features`, the delisted-vs-live
read-outs. Rerun it whenever a model feature is registered. First full run (2026-10-07,
345 tickers, 21 columns): pass, AUC 0.524, largest median gap 0.011 SD (Done #87, #91).

---

## 9. Code layout and build order

```
src/models/
  dataset.py          H1 holdout lock, H3 universe mask, panel assembly
  labels/barriers.py  §3
  splits.py           §4
  baselines.py        B0, B2–B4 (+ B2's stratum form)
  learners.py         gradient-boosting wrapper, calibration, monotonicity check
  metrics.py          §6 metrics, n_dates gate
  inference.py        draws-returning bootstrap wrapper over moving_averages/stats
  trial_log.py        TRIALS.csv + data/models/<trial_id>/
  features/baseline.py  the baselines' factor columns
  features/registry.py
  synthetic.py        §8 synthetic data
  gates.py            §8 gates and their pass/fail checks
  cli.py              run-gates (run-trial with step 5)
tests/test_models_*.py
```

Build order, one PR each, each with its own tests:
1. `labels/barriers.py` + `splits.py` + purge test. **Done (#140).**
2. `dataset.py` (holdout lock, universe mask, liquidity floor) + `metrics.py`
   + `inference.py`. **Done (#152).** Choices made there:
   - **Two price bases** (`docs/decisions/price-basis.md`): labels, ATR and
     the decision close on `total_return`; dollar volume and the traded-price
     checks on `traded`.
   - **Labels are cached one horizon at a time**, one parquet per side and
     horizon (`data/models/labels/<universe>/<side>/h=<H>.parquet` + a JSON
     manifest). Only member rows are stored, with liquidity and eligibility not
     applied, so changing a floor doesn't mean relabeling. Bars are cut at
     2021-12-31, so windows crossing it are NaN.
   - **Metrics:** three-class Brier and log loss; IC against the ordinal `hit`.
     EV ranks on ATR / decision close, never the next open. `neither_ret` comes
     from the training folds.
   - **Inference:** the bootstrap is row-weighted for losses (the point equals
     the pooled metric) and date-weighted for per-date statistics. Draws are
     archived as `.npz` files.

   Notes for step 3, from the 2019–2021 S&P 500 smoke run:
   - ~10% of member-rows have no bars: 74 names that left by 2026 (AVB, EA,
     ATVI, SIVB, …) were never ingested. They're flagged `has_bars=False`, not
     dropped, so the delisted-price fetch fills them in place (Tiingo, Done #83:
     S&P 500 member-days with prices 2019–2021 88–92% → 97–98%).
   - **BBT carries another company's prices.** The symbol was reused after BB&T
     became TFC (same CIK), and `ticker_renames` only considers price-less
     symbols, so BBT was never checked (`docs/backlog.md`, survivorship research).
     Fixed (Done #92): `symbol_reuse.py` checks former members with bars; BBT and five
     others are whole-history disputes, so their labels are dropped.
   - The reverse-split cooldown flags DD (2019) and GE (2021) for a year each.
     Both were large-cap reverse splits around spin-offs, not distress. This
     feeds the with/without sensitivity in history-breaks follow-up (b).
3. `baselines.py` + `learners.py` + `trial_log.py`. **Done (#157).** Choices made
   there:
   - **Baseline features** come from `features/baseline.py`: the study's definitions,
     computed on bars up to t for the point-in-time universe, and cached as parquet.
     The MA panel isn't reused: it is lagged one row, and it only covers the 405
     tickers that survived to 2021.
   - **The learner** is three-class `HistGradientBoostingClassifier` with fixed v1
     defaults (`BoostingConfig`). Isotonic calibration (one class against the rest,
     renormalised) is fitted on inner-fold out-of-sample predictions. Inner test rows
     whose label window reaches the outer test year are purged as well.
   - **Seeds:** `max_features=0.8` makes seeds matter only with 5 or more columns. B2
     and B3 are deterministic, so their seed spread is a true 0.
   - **Trial log:** `trial(...)` writes a `TRIALS.csv` row on exit, whether the trial
     ends `ok`, `abandoned` or `failed`. A spec missing a design field (e.g.
     `open_holdout`) is refused before the trial runs.

   Smoke run (S&P 500 2010–2021, no fit): the B2–B4 columns are complete on 99.3% of
   eligible rows. 187 rows have a split-only bar but no total-return bar (and so no
   label), and FISV has no sector.
4. The four gates (§8). Real data is used only after these pass. **Done.** Choices
   made there:
   - **Planted labels, not planted prices.** Labels drawn from known probabilities make
     the gate's target an exact number. The labeler's own timing is covered by its tests
     and by gate 3, which includes the labeler's decision-day ATR.
   - **Gate runs are not trials.** They write nothing to `TRIALS.csv`, so they don't
     count toward any experiment's multiple-testing count.
   - **Full run** (v1 folds, 200 tickers, 341k test rows, 1,985 dates):
     - planted Brier gain −0.00507 (oracle −0.00500);
     - one bar late −0.00148 (oracle −0.00163);
     - noise −0.00026, CI [−0.00061, +0.00005];
     - planted uplift 0.0997 (δ = 0.10);
     - after the shuffle: IC +0.0002, top-20 excess −0.0001, both CIs spanning 0. The
       shuffled Brier gain is −0.00031, CI [−0.00068, +0.00001]: a pass, but only just
       (with noise's −0.00026, it's the same small, not significant edge for a calibrated
       boosted model over B0).

     All gates pass, including the read-only smoke run on 20 real S&P 500 tickers (4 of
     them delisted and read from Tiingo, with real splits from both vendors). About 10
     minutes.
   - **Isotonic calibration shrinks a weak, smooth signal.** The one-bar-late feature's
     expected uplift is 0.049.
     - Uncalibrated, the boosted model recovers it in full (0.048 at the tests' size).
     - Calibrated, it's cut to 0.036 at the tests' size (2–4 training years) and 0.043 at
       the full size. At the tests' size its Brier gain then misses the oracle, so the
       quick tests skip only that one amount check. At the full size the Brier gain still
       matches.
     - The likely cause: the isotonic maps are fitted on inner-fold models trained on
       fewer years, whose noisier predictions get flattened more, and the map is then
       applied to the better final model.

     Worth a look before the sliding (3-year) scheme or a weak feature group is judged on
     real data (e.g. compare uncalibrated, isotonic, and a 1-parameter scaling).
5. First pre-registered experiment: E1 from `ma_study_insights.md` §8, run on the
   harness end to end.
   - **Registered 2026-10-07** in `docs/modeling/PREREGISTRATION.md`, revised from the
     §8 draft. It uses B4, cell 2/2 at H = 10/21/42/63, T1 = supported and
     T2 = + weak, 8 trials and a 10 bps relevance band.
   - **Runner:** `src/models/ablation.py`. Its CLI commands are `build-labels`,
     `run-experiment E1` (one `TRIALS.csv` row per trial) and `close-experiment E1`
     (BH, then the three verdicts).
   - **Label caches:** a cache now records its disputes list, and `read_labels` refuses
     a cache built with a different one.
   - **Run:** after the reused-symbol disputes PR (#184), the feature and label caches
     are rebuilt from `main`. The feature cache also records its disputes list, since
     whole-history disputes leave the universe.
   - **Result (2026-10-08):** both groups are **inconclusive** at every horizon, and
     nothing is BH-significant. The CIs are 10–100× wider than the band. v1 stays on
     B4's columns. All 8 trials are worse in 2014–17 and better in 2018–21; the
     sliding scheme would tell more training data from a regime change. Details are in
     the `PREREGISTRATION.md` result addendum.
6. **The combined model, judged on trading** (direction set 2026-10-08, after E1). The
   goal of the modeling phase is one model over many simple features (MA family,
   indicators, point-in-time zones and levels, divergences, patterns, volume, breadth)
   whose top picks make trades with a good reward/risk after costs. Single simple
   features aren't expected to carry an edge alone. So the headline is the realised
   trading result of the model's top-k picks across the barrier grid, against B4's
   picks and the market. Feature-group ablations like E1 become diagnostics, not the
   question.
   - **Step 1 (Track A): the trading scorecard.** `src/models/trading.py`, CLI
     `run-scorecard`. At every barrier cell, the model (every registered column) and
     B4 are fitted as E1's are, but at one seed, not three (a shakedown; E1-size runs
     come with the pre-registered test). Each day's top 5 and top 20 by EV are scored against
     B4's top k and the market (every eligible row's trade). The readouts are target,
     stop and timeout rates, win rate, average win and loss (the realised R/R),
     expectancy, profit factor, skew and the daily signal count, each at 0, 10 and
     25 bps. Each strategy also gets an era split and a non-overlapping portfolio:
     annual return, drawdown and Sharpe, as the median over the H possible start days, and
     its yearly cost drag (one round trip per hold, 252 / H holds a year).
     The model minus B4, and minus the market, get date-block CIs. Every cell is a
     `TRIALS.csv` row (`S1`), with no verdict. This is a shakedown on today's features
     (B4 + MA). E1 has already shown these features' top picks at cell 2/2, so no look
     at them on 2010–2021 is fresh.
   - **Step 1 result (2026-10-09, 18 cells: H = 21 and 63, all 9 U/D; `TRIALS.csv`
     `S1` rows at 84e8452, ~4 h).** Track A looks, 36 cell × k readouts with no
     correction, in a 2014–2021 market where taking every long trade made money.
     - **Against the market (every eligible trade), no clear edge either way.**
       Model minus market spans zero at 34 of 36 cell × k readouts. The split by
       horizon matters: at H = 21 the estimates are small and mostly negative; at
       H = 63 top-5 all 9 are positive (+0.06% to +1.47% per trade), two clear zero
       (2/1.5 +1.21% [+0.01%, +2.44%], 2/2 +1.47% [+0.10%, +2.80%]) and 3/1 nearly does.
       The CIs are about ±1% per trade wide at H = 63, so an edge large enough to trade
       isn't ruled out there: inconclusive, not "no edge". Top-20 never clears.
     - **Per unit of risk, the picks are worse than the market basket.** Non-overlapping
       portfolio, net 10 bps: model 2–10% a year, Sharpe 0.18–0.58, max drawdown −17% to
       −48%; market basket 3–8%, Sharpe 0.49–0.79, drawdown −7% to −13%. Two causes,
       checked on three cells (H21 3/2, H63 2/2, H63 3/1.5) after the run:
       concentration (k random names a day: drawdown −15% to −19% at k = 5, −10% to
       −14% at k = 20, Sharpe 0.52–0.69) and a volatility tilt (the picks' mean ATR is
       3.4–4.7% of price vs 2.4% for the universe and for random picks; drawdown −30% to
       −48% at k = 5). B4's picks have the same tilt. EV in return units scales with
       ATR, so ranking on it favours volatile names.
     - **The realised R/R is set by the barriers, not the picks.** Average win over
       average loss runs from ~1.0 at 2/2 to ~2.2–3.1 at 4/1 for model, B4 and market
       alike, and the market's is close to or above the picks' in most cells. Win
       rates differ by a few points at most.
     - **Model vs B4 is mixed, not a win.** Model minus B4 is positive at every U = 3 and
       4 cell at H = 63, and its uncorrected CI clears zero at 10 of 36 readouts (H = 63
       top-5 3/1.5, 4/1, 4/2; top-20 3/1.5, 4/1, 4/1.5, 4/2; H = 21 4/2 both k, 4/1.5
       top-20), several only just (e.g. H63 4/1 top-20 [+0.02%, +0.85%]). B4 is ahead
       at 2/1 (spanning zero). B4's own picks trail or roughly match the market at wide
       targets, so this reads as B4 weak there more than the model strong.
     - **Era pattern again:** model minus market is lower in 2014–17 than in 2018–21 at
       34 of 36 readouts, as in E1.
     - **Against the result:** one seed; 36 uncorrected looks; 2014–2021 is one long
       bull market, so "every long trade" is a strong benchmark here and a weak one in
       a bear market; the portfolio ties capital up for the whole H even after an early
       exit.
     - **What it means for the plan:** the scorecard works end to end. On today's
       features, the picks' edge over the market is unresolved (H = 63 leans positive,
       H = 21 doesn't), and their risk is too high. Before step 2's run: rank by
       risk-adjusted EV (EV / ATR) as well as by EV, add a random-k basket to the
       scorecard so concentration and selection are separated, and keep the market
       basket as the benchmark.
   - **Step 1b (Track A, 2026-10-10): risk-adjusted ranking and a random-k baseline.**
     `rank="ev_atr"` ranks on EV in ATR units, P(+1) U − P(−1) D + P(0) n (n = the
     training window's mean "neither" return in ATRs), i.e. the trade's expected
     R-multiple. B4 is ranked the same way. A random-k basket (20 draws) gives the
     portfolio of k names without selection. `rescore-scorecard` re-scored S1's
     archived predictions, no refit: 18 `S1b` rows, each pointing at its S1 trial.
     - **The volatility tilt is gone.** The picks' mean ATR is 2.3–2.7% of price, vs
       2.4% for the universe.
     - **The picks' point estimate is above the market at every readout.** Model minus
       market is positive at 36 of 36 cell × k readouts (H = 21: +0.07% to +0.27% per trade; H = 63:
       +0.19% to +0.61%), and the 90% CI clears zero at 17 (9 at H = 21, 8 at H = 63);
       none is below. Against B4 ranked the same way: positive at 36, clearing zero at
       15, none below.
     - **No era flip.** Model minus market is positive in 2014–17 at 35 of 36 readouts
       and in 2018–21 at 34; neither era dominates (2014–17 lower at 17 of 36). S1 was
       lower in 2014–17 at 34 of 36, E1 in every trial.
     - **Portfolio, net 10 bps:** Sharpe 0.45–0.92 (EV-ranked: 0.18–0.58; higher at all
       36), above the random-k basket at all 36, above the market basket at 21 (all 18
       top-20 readouts, 3 of 18 top-5). Annual return 3.8–10.4% vs the market's
       2.9–8.1%. Drawdown −7% to −20%, about the random-k basket's (−9% to −19%), so
       what's left of the drawdown gap to the market (−7% to −13%) is concentration.
     - **R/R is still set by the barriers:** average win over average loss 1.0–2.85,
       as before.
     - **Against the result:** this is a second look at the same 2014–2021 predictions,
       chosen after S1 (planned in #201's write-up before it ran, but still a fork);
       the 36 readouts share one model's predictions and overlapping cells, so 36 of 36
       is far from 36 independent confirmations, and none is corrected; one seed; one
       bull market, long only; the per-trade edge (+0.1–0.6%) is small next to the
       trade's spread. B4 ranked the same way is still beaten, so the gain isn't only
       the ranking rule.
     - **What it means:** the first readout where the combined model's picks look
       better than buying everything, in both eras, at the same risk per name. Rank on
       EV in ATR units from here on; top-20 is the better trade-off (Sharpe above the
       market everywhere). Still Track A: the confirmation is the pre-registered test
       after step 2–3, then the holdout.
   - **Step 2b (Track A, in parallel with step 2): indicator and market-regime features.**
     14 null-prior columns registered (§7): volatility regime, volume, RSI, SPY trend and vol,
     point-in-time breadth, sector-relative momentum. Cache rebuilt as
     `data/models/features/sp500_s2` (same 1,368,478 rows and 641 tickers; the S1 columns
     identical); `vendor-check` same-ticker passes (AUC 0.527, largest median gap 0.0099 SD
     on `rel_volume_20_rank`, at most 3.3% of rows off). `run-scorecard --columns S2 --rank
     ev_atr`, H 21 and 63, one seed: 18 `S2` rows (2026-10-11/12).
     - **S1's fit doesn't reproduce, so the comparison is against a refit, `S1r`.** S1's
       archived B4 predictions differ from today's refit (median |Δ P(+1)| 0.004–0.007 per
       fold, max 0.12) with the same columns, cache values, row order, labels, trial spec,
       seed, sklearn 1.5.1 and thread count, and even at S1's own commit; today's fit is
       deterministic and gives S2's B4 exactly. Cause not found. `S1r` is the S1 column set
       refitted on the S2 cache (`--columns S1 --experiment-id S1r`, 18 rows, 2026-10-17);
       its B4 equals S2's, so S2 vs S1r differs only in the 14 columns.
     - Paired comparisons below: `scripts/compare_scorecard_runs.py S2 S1r` (and `S1r S1b`),
       which rebuilds both runs' picks from the archived predictions on one frame.
     - **Refit noise is small.** S1r vs S1b: picks overlap 55–74%, the paired per-date
       difference averages 0.05% per trade in size, its CI clears zero at 4 of 36 (2 each
       way). S1b's readouts reproduce: model − market positive at 36 of 36 (CI clears zero at
       16, S1b 17), Sharpe above random-k at 36 and above the market at 23 (S1b 21).
     - **S2's picks are worse than S1r's.** Paired S2 − S1r is negative at 34 of 36 readouts
       (median −0.21% per trade, down to −0.81% at H63 4/2 top-5); the CI is below zero at 8
       (H21 2/2 top-5, 3/1.5, 4/1.5 and 4/2 top-20; H63 4/1 top-5, 4/1.5 both k, 4/2 top-5)
       and never above. The picks overlap only 6–23%: a different ranking, not a nudge.
     - **Model − market:** positive at 21 of 36 (S1r 36), CI clears zero at 1 (S1r 16), none
       below. Mean per trade: H21 top-5 −0.01%, top-20 +0.03% (S1r +0.16%, +0.17%); H63
       +0.03%, +0.05% (S1r +0.40%, +0.32%). **Model − B4:** positive at 26, clears at 2 (S1r
       35, 13).
     - **Portfolio, net 10 bps:** Sharpe 0.29–0.72, below S1r at 35 of 36 (by 0.17 on
       average), below the random-k basket at 25, above the market at 3 (S1r 23). Drawdown
       −10% to −30%, deeper than S1r at 31. Annual return 3.3–8.7% (S1r 4.1–10.2%).
     - **Picks' ATR** 2.3–3.1% of price, above S1r's at 34 of 36 (S1r 2.3–2.65%, universe
       2.4%): part of the volatility tilt S1b removed is back.
     - **Era:** model − market averages −0.03% in 2014–17 and +0.06% in 2018–21 (S1r +0.24%,
       +0.26%); at H21 2014–17 is lower at 16 of 18. **R/R** is set by the barriers as
       before (0.99–2.65).
     - **Against the result:** one seed, 36 uncorrected looks on overlapping cells, one bull
       market. But the gap is about five times the refit noise (mean size 0.25% vs 0.05%),
       has one sign at 34 of 36, and S1r and S2 share every input but the 14 columns, so
       "noise" or "environment drift" doesn't explain it. What does is not tested. Two
       candidates: the market-wide columns are the same for every name on a date, so they
       rank nothing by themselves and act only through interactions, fitted on a few years
       of regimes (2011–13 in the first fold), which is how a tree overfits time (and
       2014–17 is the weak era); the volatility columns (`bb_width_pctile`,
       `atr_ratio_5_63`, `rvol_21_pctile_252`) may pull the ranking back toward volatile
       names, as the ATR shift suggests.
     - **What it means:** as a block, the 14 columns make the picks worse; don't carry them
       into step 2's set as they are. A diagnostic run of S2 without the market-wide group
       would tell which part did it (run below: the market-wide group, most likely). S1r, reproducible here, replaces S1b as the
       reference for later scorecard runs; why S1 doesn't reproduce stays open.
     - **Diagnostic: S2 without the market-wide group (`S2_no_market`, 18 rows, 2026-10-17).**
       S1 + the 8 per-name step-2b columns (volatility, volume, RSI, sector-relative; the 6
       `market` columns out), same cache, flags and seed; its B4 equals S1r's. Paired
       `S2_no_market` − S1r: negative at 8 of 36, CI above zero at 9 (H21 2/2 top-20; H63
       2/1, 3/1, 3/1.5, 3/2, each at both k) and never below; median +0.04% per trade, mean
       size 0.13%; picks overlap 24–50%. Against S2: positive at 35, CI above zero at 18.
       Model − market positive at 36 (CI clears zero at 25, S1r 16); model − B4 at 35
       (clears at 21, S1r 13). Sharpe 0.48–0.99, above random-k at 36 and the market at 30
       (S1r 23); drawdown shallower than S1r at 33. Picks' ATR 2.24–2.53% (S1r 2.33–2.65%).
       Era: +0.32% / +0.38% (S1r +0.24% / +0.26%). The gain sits at H63 (median +0.10% to
       +0.19% per trade); H21 is a wash.
     - **Against it:** one seed, 36 uncorrected looks, and this diagnostic was chosen after
       seeing S2, so it's a second look at the same data. Refit noise put 4 of 36 CIs past
       zero, 2 each way; this puts 9, all one way, but they're 9 neighbouring H63 cells, not
       9 independent ones. The per-name columns could be standing in for a single
       volatility tilt (the picks' ATR fell): not tested. **Read:** the market-wide group
       looks like what hurt S2, not the 14 as a block; the 8 per-name columns are a
       candidate to add back after S3. Exploration, not a finding.
     - **Rerun in the venv against S1v (`S2_no_market_v`, 18 rows, 2026-11-06, Done #174).**
       The same 8 columns on S1, cache `sp500_levels`, same flags and seed; its B4 equals
       S1v's exactly in all 18 cells (`compare_scorecard_runs.py S2_no_market_v S1v
       --features data/models/features/sp500_levels --across-environments`, needed because
       S1v predates the environment field). Paired `S2_no_market_v` − S1v: negative at 11 of
       36, CI above zero at 6 (H21 2/1.5 and 2/2 top-20; H63 2/1.5 top-5, 3/1 top-20, 3/2
       both k) and never below; median +0.05% per trade, mean size 0.12%; picks overlap
       25–49%. H63 again carries it (median +0.13%, H21 +0.01%). Model − market positive at
       36 (CI clears zero at 25, S1v 16); model − B4 at 36 (clears at 24, S1v 16). Sharpe
       0.42–0.99, above random-k at 36 and the market at 31 (S1v 22). Picks' ATR 2.24–2.51%
       (S1v 2.33–2.67%). Era: +0.31% / +0.38% (S1v +0.23% / +0.29%), better in both.
     - **Against it:** the same one seed and the same data as the Anaconda look, so this
       shows the result survives the environment change, not that it's real; 4 of the 6
       cells past zero were among the earlier 9 (H21 2/2 top-20, H63 3/1 top-20 and 3/2 both
       k). The calmer picks (ATR down again) leave the single-volatility-tilt reading
       untested. **Read:** the 8 per-name columns are the best step-2b candidate so far and
       the one to carry into step 3's set. Exploration, not a finding.
   - **Step 2:** point-in-time zones and levels as registered features. Source list, timing and
     build plan: `LRP.md` §4 addendum (2026-10-11); the scorecard, not a Brier ablation,
     judges them (`LRP.md` §3 addendum). The point-in-time snapshot builder and cache are
     done (Done #125: `build-levels`), and so are the 57 level features (Done #156, as built:
     `LRP.md` "Addendum (2026-10-15)"; cache `data/models/features/sp500_levels`, every
     `sp500_s2` column identical). The levels fail the same-ticker vendor rule on history
     depth, a known limit (`LRP.md` addendum). S2's 14 columns stay out of S3 (step 2b).
   - **Step 2 scorecard (Track A, Done #172): `S3` = S1's 16 columns + the 57 levels, 18 rows,
     2026-10-31.** Same flags as S1r (`--rank ev_atr`, H21/63, one seed), cache `sp500_levels`.
     - **The reference is a new refit, `S1v`, not S1r.** Since Done #168 the code runs in the
       project venv (pandas 3.0.3, numpy 2.5.1, scikit-learn 1.9.0); S1r and every run before
       it ran on Anaconda (pandas 2.2.3, scikit-learn 1.5.1). Refitted in the venv, one S1r
       cell (H63 2/1) differs on every row (B4 mean |Δp| 0.002, S1 0.005, max ≈ 0.48). So S1
       was refitted in the venv on `sp500_levels` as `S1v` (`--columns S1 --experiment-id
       S1v`, 18 rows); S3's archived B4 predictions equal S1v's exactly in all 18 cells.
       Trials now log their library versions, and runs from different environments
       aren't paired (Done #173).
     - **The environment change alone is refit-sized.** S1v − S1r: picks overlap 55–74%,
       negative at 17 of 36, CI below zero at 1, above at none, mean size 0.05%, the same as
       S1r vs S1b's refit noise above. Readouts vs market and B4 are unchanged in kind.
     - **The levels change the picks but don't improve them.** Paired S3 − S1v
       (`scripts/compare_scorecard_runs.py S3 S1v --features data/models/features/sp500_levels`):
       picks overlap 25–46%, negative at 23 of 36, CI below zero at 2 (H63 4/1, top-5 and
       top-20), above at none, median −0.03%, mean size 0.09%. The negatives gather at H63's
       wide targets (4/1, 4/1.5, 4/2, 3/1, 3/1.5 all below zero at top-5); H21 is noise
       around zero.
     - **Model − market** positive at 36 (CI clears zero at 16, S1v 16); **model − B4** at 36
       (clears at 13, S1v 16). Sharpe 0.38–0.92 (S1v 0.42–0.88), above random-k at 35 and the
       market at 27 (S1v 22). Picks' ATR 2.23–2.50% (S1v 2.33–2.67%): slightly calmer names.
       **Era:** model − market averages +0.29% in 2014–17 and +0.14% in 2018–21 (S1v +0.23%,
       +0.29%): better early, worse late.
     - **Against the result:** the 57 columns dilute S1's 16 (each split samples 80% of the
       columns, so the S1 columns are candidates less often); the level values carry the
       vendor history-depth limit; one seed. Exploration, not a finding: as added columns,
       the levels don't help the picks here. Next candidates: the 8 per-name step-2b
       columns on S1v (step 2b diagnostic; run, Done #174: the picks look better), or a dilution check (fewer level columns, or
       `max_features` 1.0) before dropping the levels.
   - **Freeze checks (Track A, decided 2026-11-07, before the runs).** Exploration stops
     here: the model for the pre-registered trading test is S1 + the 8 per-name step-2b
     columns, unless these two checks say otherwise. Levels and step 3 stay out (a later
     version, tested against the frozen one). Same flags as S1v (cache `sp500_levels`,
     `--rank ev_atr`, H21/63).
     - **Seeds.** `--seed 1` and `--seed 2` refits of both S1 (`S1v_seed1`, `S1v_seed2`)
       and the 8 (`S2_no_market_v_seed1`, `S2_no_market_v_seed2`), paired per seed with
       `compare_scorecard_runs.py`. The 8 stay only if, at both seeds, the paired median
       is above zero and the CI is below zero at no more than 2 of 36 readouts (the
       refit-noise level, S1r vs S1b). Otherwise the frozen model is S1.
     - **Volatility.** `S1_vol` = S1 + the 3 volatility columns alone (seed 0), paired
       against `S2_no_market_v`. The 8 beat it only if the paired median is above zero and
       the CI is above zero at more than 2 of 36 (past the same refit-noise level);
       otherwise the other 5 add nothing past the volatility columns and the frozen model
       is `S1_vol`. Either way the trading test gets a low-volatility baseline as a
       control, since part of the gain may be a tilt toward calmer names, which is
       a known effect on its own.
     - Every pair's B4 predictions must be equal, which `compare_scorecard_runs.py` now
       reports per cell; it also refuses a pair fitted on different seeds. `S1_vol` is
       compared with S1v too, for its B4 alone: the `traded` bars were refreshed
       2026-11-07, and a drift in the inputs would show there. That pair needs
       `--across-environments` (S1v predates the field); the others don't.
     - **Result (2026-11-08, Track A, no claim): frozen model = S1 + the 8 per-name
       columns** (`COLUMN_SETS["S2_no_market"]`). B4 predictions equal at 18 of 18 cells
       in every pair.

       | Pair | Median | CI below zero | CI above zero | Rule |
       |---|---|---|---|---|
       | the 8 − S1, seed 1 | +0.08% | 0 of 36 | 9 | holds |
       | the 8 − S1, seed 2 | +0.07% | 0 of 36 | 11 | holds |
       | the 8 − `S1_vol` (seed 0) | +0.03% | 0 of 36 | 6 | the 8 beat the 3 |
       | `S1_vol` − S1v (B4 check only) | +0.02% | 1 | 2 | — |

       The gain over S1 repeats at every seed (seed 0, #269: +0.05%, 6 above), mostly at
       H63, and the 3 volatility columns alone take about half of it: `S1_vol` − S1v is
       inside refit noise, and the 8 still clear `S1_vol` at 6 readouts. The picks are a
       little calmer (ATR 2.2–2.5% vs S1's 2.3–2.7%), so the trading test keeps the
       low-volatility control. Comparison logs: `data/models/{seed1,seed2,vol}_compare.log`,
       `s1vol_vs_s1v.log`.
     - **The trading test is registered as HT1** (`PREREGISTRATION.md`, 2026-11-09;
       `trading.PREREGISTERED["HT1"]`), not yet run: its prerequisites come first.
       (Run 2026-11-17, inconclusive at both horizons: its "Result" addendum there.)
   - **A market-relative target (2026-11-23, Track A, dev window only, no claim).**
     After the holdout test, the holdout is spent for model selection; this round is
     built and judged on 2010–2021 only. The idea: the model predicts absolute barrier
     probabilities but is judged on its top 20 minus the market, so train on that.
     - **Design** (`src/models/excess_target.py`, `cli run-excess-target` /
       `close-excess-target`): target = each row's barrier return (same 9 cells, same
       exits) minus that date's equal-weight mean over the scorecard's market pool,
       clipped to each date's 1st–99th percentile for training. Purged on the date's
       latest label end, since the target uses every name's exit that day. A regressor
       (`learners.BoostedRegressor`, squared loss, v1 settings, no calibration, which
       wouldn't change a date's ranking), seeds 0/1/2 averaged, on the frozen model's 24
       columns and on B4's 5. Top 20 by predicted excess. Compared on the same test dates
       (2014–2021, expanding, purged) with the frozen model's archived dev predictions
       (`S2_no_market_v`, `_seed1`, `_seed2`, probabilities averaged, ranked by EV in
       ATRs) and their B4. Every trading side is net of 10 bps, the market at none.
       Pooled over the 9 cells per horizon, 99% date-block CI, 10,000 draws.
     - **Rule fixed before the run** (`excess_target.carry_forward`): carry forward if, at
       one horizon or more, new − frozen ≥ +10 bps, positive in ≥ 5 of the 8 years, with
       picks of lower beta or ATR / close than the frozen model's (the idea's mechanism);
       and at no horizon does that CI sit wholly below zero.
     - **Result: not carried forward.** 18 rows under `excess_target` in `TRIALS.csv`;
       2,001 pooled dates per horizon, none left out.

       | H | new − market | new − frozen | new on B4 cols − B4 | frozen − market |
       |---|---|---|---|---|
       | 21 | +0.20% [−0.11, +0.56] | +0.10% [−0.22, +0.47], 5 of 8 years | +0.19% [−0.16, +0.58] | +0.10% [−0.08, +0.27] |
       | 63 | +0.73% [−0.29, +1.96] | +0.35% [−0.87, +1.95], 2 of 8 years | +0.84% [−0.65, +3.08] | +0.38% [−0.12, +0.89] |

       | H | picks' beta to the market: new / frozen / new on B4 / B4 | ATR / close: new / frozen / market |
       |---|---|---|
       | 21 | 1.34 / 0.92 / 1.51 / 0.87 | 3.2% / 2.4% / 2.4% |
       | 63 | 1.51 / 0.82 / 1.63 / 0.76 | 3.4% / 2.4% / 2.4% |

       The new target does the opposite of what the idea predicted: its picks carry *more*
       market beta and volatility, not less. Squared loss on a % return is set by the
       names with the widest swings, so the regressor learns "volatile names move more",
       and in a mostly rising 2014–2021 an equal-weight basket with beta 1.3–1.5 beats
       the market by about half the market's own move. The by-year swings show it: new −
       frozen at H63 is +5.1% in 2020 (the rebound) and negative in 6 other years; at H21,
       −0.56% in 2015 and +0.61% in 2020. Every cell is positive at both horizons, but the
       cells share the dates and the beta, so that isn't 9 independent looks. Pick overlap
       with the frozen model is 20–23%. Trades per year × cost: 20 picks a day ≈ 5,000
       signals a year × 10 bps, the same for every side, so the cost doesn't separate
       them. Late-2021 dates carry only rows that resolved before the data end (the
       partly-resolved-dates flaw in `PREREGISTRATION.md` HT1 "Result"). It affects every
       dev scorecard and both sides alike. Readout: `data/models/excess_close.{log,json}`.
     - **If revisited:** a target in ATR units, or the excess return with the date's beta
       taken out, would test the idea without rewarding beta. That's a new look, not this
       one.
   - **Short-term reversal (2026-12-07, Track A, dev window only, no claim).** Last
     week's losers tend to bounce against the market. B4 already holds the 1-month form
     (`mom_1_0_rank`); this round adds 5-day forms and asks whether the combined model
     picks better with them.
     - **Columns** (`features/reversal.py`, registry group `reversal`, prior weak):
       `mom_5_0_rank` (the 5-day return, ranked per date), `ret_5_atr` (that return in
       the name's own ATR(14) units, so it doesn't just favour volatile names: the
       market-relative round's lesson) and `sector_rel_ret_5` (minus the equal-weight
       mean of that date's same-sector members; sector is current-state, its documented
       leak inherited). Ratios of prices up to t only; covered by the leakage gate as
       registered sources, then the same-ticker vendor check on the three. They live in
       their own cache (`build-features --group reversal`, `sp500_reversal`) joined to
       `sp500_levels` on (ticker, date), so the frozen model's cache and the check that
       its archived fits used it stay as they were.
     - **Sides** (`src/models/reversal.py`, `cli run-reversal` / `close-reversal`):
       *new* = the frozen 24 columns + the three, refitted the frozen model's way (v1
       classifier, inner-fold isotonic calibration, seeds 0/1/2 averaged), ranked by EV
       in ATRs, top 20; *rule* = each date's 20 lowest `ret_5_atr` from the same pool, no
       fit, a benchmark only; *frozen* and *B4* = the archived dev predictions
       (`S2_no_market_v`, `_seed1`, `_seed2`); *market* = every pool row. Same test dates
       (2014–2021, expanding, purged), every trading side net of 10 bps, the market at
       none, pooled over the 9 cells per horizon, 99% date-block CI, 10,000 draws. Each
       side's picks' beta, ATR / close, expectancy at 0/10/25 bps, and *repeat share*
       (the share of a day's picks also picked the day before: low means a held portfolio
       would trade more than the scorecard's one round trip per pick already charges).
     - **Rule fixed before the run** (`reversal.carry_forward`): carry forward if, at one
       horizon or more, new − frozen ≥ +10 bps, positive in ≥ 5 of the 8 years, with the
       new picks' beta ≤ the frozen picks' + 0.05 and ATR / close ≤ the frozen picks' ×
       1.10 (a gain bought with beta or volatility doesn't count); and at no horizon does
       that CI sit wholly below zero. The rule's own readout decides nothing.
     - **Checks before the run:** the side cache has the frozen cache's rows exactly
       (1,368,478, 641 tickers; `sector_rel_ret_5` missing on 0.2%). Gates 1–4 pass with
       the three registered; the leakage gate on real bars passes for the three (no leak,
       canaries caught; the full `run-gates --smoke-db` stops earlier, in the
       company-financials canary, on a date-unit mismatch under pandas 3, unrelated to
       these columns). Same-ticker vendor check: pass, AUC 0.512.
     - **Result (2026-12-08): not carried forward.** 18 rows under `reversal` in
       `TRIALS.csv` (run from 180af57, 2026-12-07 23:43 to 2026-12-08 08:45); 2,001
       pooled dates per horizon, none left out.

       | H | new − frozen | new − market | frozen − market | rule − market |
       |---|---|---|---|---|
       | 21 | +0.004% [−0.030, +0.040], 4 of 8 years | +0.10% [−0.08, +0.28] | +0.10% [−0.08, +0.27] | −0.08% [−0.30, +0.16], 0 of 9 cells |
       | 63 | +0.003% [−0.035, +0.041], 4 of 8 years | +0.38% [−0.10, +0.88] | +0.38% [−0.12, +0.89] | +0.18% [−0.24, +0.64] |

       | H | beta: new / frozen / rule | ATR / close: new / frozen / rule / market | repeat share: new / frozen / rule |
       |---|---|---|---|
       | 21 | 0.92 / 0.92 / 1.15 | 2.33% / 2.35% / 2.79% / 2.39% | 63% / 65% / 53% |
       | 63 | 0.82 / 0.82 / 1.19 | 2.37% / 2.37% / 2.78% / 2.39% | 70% / 71% / 54% |

       Adding the three changes nothing the scorecard can see: the picks overlap the
       frozen model's 75% (H21) and 79% (H63), about refit noise, and new − frozen is
       under half a basis point with a 99% CI of about ±4 bps, inside the ±10 bps band at
       both horizons, so a gain that size is ruled out here, not just unseen. The tree
       model already has the 1-month reversal and the distance from the 50-day average,
       and the 5-day forms add nothing past them. The rule on its own loses at H21 (all 9
       cells negative) and its H63 gain comes with beta 1.19 and the most volatile picks
       (2020 alone +1.0%), the beta tilt the last round warned about, so it isn't an
       edge either. It also turns over most: about half its picks change each day. Trades
       per year × cost is the same for every side (about 5,000 × 10 bps), so the cost
       doesn't separate them; at 25 bps the ordering holds. Readout:
       `data/models/reversal_close.{log,json}`.
   - **Step 3:**
     divergences, patterns and the rest. Divergence features must follow the four
     divergence-feature constraints in `LRP.md` §2.4 (Done #107); read them there, not
     here. Two would fail silently: the stored `confluence_count` /
     `agreeing_indicators` are full-run values (look-ahead; recompute with
     `pit_confluence()`), and the event tables were survivors-only until the 2026-10-10
     recompute (Done #112; anything built before it needs a rebuild or a mark). Then one
     pre-registered trading test of the full set, and the holdout opened once at the end.

---

## 10. Open questions

- **Entry at the next open vs the next close.** The open is realistic for an after-close
  notification but adds overnight gap noise. The MA study used close-to-close. v1 uses
  the open; one trial at the close checks the sensitivity.
- **Universe for v1 fits:** S&P 500 only (cleanest point-in-time membership), with
  R1000/R2000 proxies added once they're stored (PR #129 is built but not stored;
  delisted prices exist only for former S&P 500 / Nasdaq-100 members, Done #82).
- **Sector is not point-in-time** (`ma_study_insights.md` §2.4): used in B2 as-is, with
  the leak documented, until a PIT sector table exists.
