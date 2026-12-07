# SMT divergence study: overnight loop state

Exploration only: nothing here is a finding. Daily bars, development window
2010-01-01 → 2021-12-31; nothing after 2021 is read. One step per loop
iteration, committed after each.

| step | what | status |
|---|---|---|
| 0 | setup: worktree, 13 ETFs, VIX3M | done 2026-12-07 |
| 1 | design note (`DESIGN.md`) | next |
| 2 | data analysis: minimal detector, counts, clustering, regimes | |
| 3 | baseline: forward returns for control and unconditional | |
| 4 | module `src/signals/smt_divergence/` + tests | |
| 5 | measure vs control | |
| 6 | one error-analysis pass over the fixed grid | |
| 7 | logs, findings, draft pre-registration, review, done.md, PR | |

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
