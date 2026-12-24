"""python -m src.models.cli <command>

Commands:
  run-gates       The four gates of `docs/modeling/VALIDATION_HARNESS.md` §8 on
                  synthetic data. Exits 1 if any check fails: no harness result
                  is trusted until they pass. `--quick` runs the tests' size;
                  `--smoke-db` also runs the leakage gate on real bars (read-only).
  build-features  The model-feature cache (`features/cache.py`) for a
                  point-in-time universe, 2010-2021 by default. Reads the
                  database; writes only the parquet cache under `--out`.
                  `--scorecard HT1` builds only that pre-registered test's
                  columns (none of the level columns' detector runs if it has none).
  vendor-check    Can a model tell Tiingo rows (later-delisted members) from
                  yfinance rows? Same-ticker gate always; delisted-vs-live
                  read-outs with --features (`vendor_check.py`). Read-only.
  build-labels    The barrier-label cache (`dataset.build_labels`), one file
                  per horizon, for the same universe. Reads the database;
                  writes only under `--out`.
  build-levels    The point-in-time level-snapshot cache (`features/level_cache.py`).
  run-experiment  A pre-registered ablation (`ablation.PREREGISTERED`) on the
                  feature and label caches: one TRIALS.csv row per trial.
  close-experiment  BH and the three verdicts over an experiment's logged
                  trials. Read-only.
  run-scorecard   The trading scorecard (`trading.py`, Track A): the combined
                  model's top picks vs B4's and the market at every barrier
                  cell of the chosen horizons, one TRIALS.csv row per cell;
                  `--columns` picks the model's column set (S1, S2, S2_no_market, S3, S1_vol);
                  `--experiment-id` logs it under another id; `--seed` fits
                  on another seed than 0 (an id holds one seed set; the
                  default id becomes e.g. `S1_vol_seed1`).
                  `--preregistered F2` runs a Track B one (`trading.PREREGISTERED`).
  close-scorecard  The three-way verdict of a pre-registered scorecard from
                  its logged trials' archived predictions. Read-only.
  fit-paper-models  Paper trading (`paper_trading.py`): one year's models fitted
                  once and saved (trained through the year before).
  score-paper     Paper trading: every forward date in the caches not yet
                  recorded, scored with its year's models and recorded under
                  docs/modeling/paper_trading/ (commit it), late dates flagged.
  rescore-scorecard  Score run-scorecard's archived predictions again (e.g.
                  `--rank ev_atr`, plus the random-k baseline), no refit; one
                  TRIALS.csv row per cell (S1b).

  run-excess-target  The market-relative target (`excess_target.py`, Track A):
                  a regressor on each row's return minus the date's market,
                  the 24 frozen columns and B4's 5, against the frozen model's
                  archived dev-window predictions; one TRIALS.csv row per cell.
  close-excess-target  Its readouts pooled per horizon. Read-only.
  run-reversal    Short-term reversal (`reversal.py`, Track A): the 24 frozen
                  columns plus three 5-day reversal columns (their own cache,
                  `build-features --group reversal`) refitted, and the
                  biggest-weekly-losers rule, against the frozen model's
                  archived dev-window predictions; one TRIALS.csv row per cell.
  close-reversal  Its readouts pooled per horizon. Read-only.

Only run-experiment, run-scorecard, rescore-scorecard, run-excess-target and run-reversal are trials: the other commands write
nothing to TRIALS.csv.

build-features, build-labels, build-levels and vendor-check take `--open-holdout`: an
`--end` past 2021-12-31, for a pre-registered test that opens the holdout. The builders
then need an explicit, empty or new `--out` (claimed before the database is opened,
`dataset.claim_cache_dir`), and never write into a directory from the other side of
the boundary. build-features and build-labels also take `--forward`: a paper-trading
cache to any date from 2026-11-20 to the last SPY holdings record, its members from
those records after the membership table ends (`forward_universe.py`).
"""

from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

import pandas as pd

from src.foundation.data_processing import db
from src.foundation.market_common.vendor_overrides import PREFER_TIINGO
from src.models import gates

SMOKE_START, SMOKE_CUT, SMOKE_END = "2015-01-02", "2019-06-28", "2021-12-31"


def _level(ci: float) -> str:
    """An interval level as a percent, unrounded: 99.9%, not 100%."""
    return f"{ci * 100:g}%"


def _fmt(result) -> str:
    return f"{result.point_estimate:+.5f}  CI [{result.ci_low:+.5f}, {result.ci_high:+.5f}]  n_dates={result.n_dates}"


def _print_verdict(name: str, verdict: dict[str, bool]) -> bool:
    ok = all(verdict.values())
    print(f"  -> {name}: {'PASS' if ok else 'FAIL'}")
    for check, passed in verdict.items():
        print(f"       {'ok  ' if passed else 'FAIL'} {check}")
    return ok


def _planted_report(r: dict) -> None:
    print(f"Gates 1-2: planted effect and label shuffle "
          f"({r['n_rows']:,} test rows, {r['n_dates']} dates, {_level(gates.GATE_CI)} CIs)")
    print(f"  oracle Brier gain {r['oracle_gain']:+.5f}, one bar late {r['oracle_stale_gain']:+.5f}")
    for name, res in r["brier_vs_b0"].items():
        print(f"  Brier vs B0, {name:8s} {_fmt(res)}")
    for name, res in r["uplift"].items():
        print(f"  uplift, {name:8s} {_fmt(res)}  (expected {r['expected_uplift'][name]:+.4f})")
    for name, res in r["skill"].items():
        print(f"  unshuffled {name:13s} {_fmt(res)}")
    print(f"  shuffled Brier vs B0  {_fmt(r['shuffled_brier_vs_b0'])}")
    for name, res in r["shuffled_skill"].items():
        print(f"  shuffled {name:15s} {_fmt(res)}")


def _leakage_report(title: str, r: dict) -> None:
    print(f"{title}: {r['n_tickers']} tickers, {r['n_rows_checked']:,} rows <= {r['cut'].date()}, "
          f"columns {', '.join(r['columns'])}")
    print(f"  not bar-derived (not covered): {', '.join(r['not_bar_derived']) or '-'}")
    for name, leaks in r["leaks"].items():
        print(f"  {name:16s} leaks: {leaks or 'none'}; canaries caught: {r['canaries_caught'][name]}")


def _smoke_tickers(conn, n_live: int = 16, n_delisted: int = 4) -> list[str]:
    """S&P 500 members on the cut date: `n_live` with yfinance bars and
    `n_delisted` read from Tiingo (delisted members), so the smoke run
    covers both vendors' bars and splits."""
    from src.models import dataset
    members = sorted(dataset.apply_renames(conn, db.read_index_membership(conn, "sp500", as_of=SMOKE_CUT))["ticker"])
    sources = dataset.resolve_sources(conn, members, dataset.LABEL_BASIS, dataset.LABEL_FALLBACK)
    live = [t for t in members if sources.get(t) == db.YFINANCE]
    # Tiingo-read because yfinance can't serve them -- not the PREFER_TIINGO
    # tickers, which are live and read from Tiingo by choice.
    delisted = [t for t in members if sources.get(t) == db.TIINGO and t not in PREFER_TIINGO]
    step = max(len(live) // n_live, 1)
    return live[::step][:n_live] + delisted[:n_delisted]


def run_gates(quick: bool, smoke_db: Path | None, seed: int) -> int:
    warnings.filterwarnings("ignore")
    size = gates.QUICK if quick else gates.FULL
    passed = []

    r = gates.planted_and_shuffle_gates(size, seed=seed)
    _planted_report(r)
    passed.append(_print_verdict("gate 1, planted effect", gates.planted_verdict(r, check_stale_amount=not quick)))
    if quick:
        print("       (stale_matches_expected not checked at the quick size; see gates.planted_verdict)")
    passed.append(_print_verdict("gate 2, label shuffle", gates.shuffle_verdict(r)))

    bars, splits, cut, context = gates.synthetic_leakage_inputs(seed=seed)
    r = gates.leakage_gate(bars, splits, cut, seed=seed, context=context)
    _leakage_report("Gate 3: leakage (synthetic bars)", r)
    passed.append(_print_verdict("gate 3, leakage", gates.leakage_verdict(r)))

    r = gates.purge_gate(seed=seed, test_years=size.test_years, first_train_start=size.first_train_start)
    print(f"Gate 4: purge, horizons {r['horizons']}, checked {r['checked']}")
    print(f"  violations: {r['violations']}")
    passed.append(_print_verdict("gate 4, purge", gates.purge_verdict(r)))

    if smoke_db is not None:
        conn = db.get_connection(f"file:{smoke_db}?mode=ro", uri=True)  # read-only
        try:
            tickers = _smoke_tickers(conn)
            bars, splits, sources, context = gates.real_leakage_inputs(conn, tickers, SMOKE_START, SMOKE_END)
        finally:
            conn.close()
        print(f"Smoke: real bars for {', '.join(tickers)}")
        print(f"  sources: {pd.Series(sources).value_counts().to_dict()}; tickers with splits: {sorted(splits)}")
        r = gates.leakage_gate(bars, splits, SMOKE_CUT, seed=seed, context=context)
        _leakage_report("Gate 3 smoke: leakage (real bars)", r)
        verdict = gates.leakage_verdict(r)
        # Real histories start mid-series and have gaps; the warmup check is for synthetic bars only.
        verdict.pop("warmups_as_declared")
        passed.append(_print_verdict("gate 3 smoke, leakage on real bars", verdict))

    ok = all(passed)
    print(f"\nALL GATES {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def _read_only(db_path: Path):
    return db.get_connection(f"file:{db_path}?mode=ro", uri=True)


LEVELS_OUT = Path("data/models/levels")   # = level_features.DEFAULT_ROOT, not imported here (a test pins them equal)
LABELS_OUT = Path("data/models/labels/sp500")
OPEN_HOLDOUT_HELP = ("build through an --end past 2021-12-31, for a pre-registered test that opens the holdout; "
                     "needs an explicit, empty or new --out (claimed before the database is opened), and is "
                     "recorded in the manifest")


FORWARD_HELP = ("a paper-trading cache (PREREGISTRATION.md HT1, 'Paper trading after the test'): members from the "
                "membership table through 2026-08-18 and from SPY's holdings records from 2026-11-20; --end any "
                "date from 2026-11-20 to the last record. Opens the holdout; needs an explicit, empty or new --out")


def _forward(args) -> Path | None:
    """`--forward`'s holdings directory (`--holdings`, or the recorder's default), else None."""
    if not args.forward:
        if args.holdings is not None:
            raise SystemExit("--holdings is for --forward")
        return None
    from src.foundation.data_processing import etf_holdings
    return args.holdings or etf_holdings.default_out_dir()


def _check_open_end(end: str, open_holdout: bool, forward: Path | None = None) -> None:
    """With --open-holdout, the end must be past the boundary and a
    registered holdout test's data end: a build to any other date would read
    holdout bars no test uses. A forward build (paper trading, `--forward`)
    instead ends on a date from the forward start to the last holdings
    record (normally a week's last date)."""
    from src.models import dataset, forward_universe, trading
    try:
        dataset.check_open_end(end, open_holdout)
    except ValueError as e:
        raise SystemExit(f"--open-holdout with --end {end}: {e}") from None
    if forward is not None:
        last = forward_universe.last_recorded(forward)
        if not forward_universe.FORWARD_START <= pd.Timestamp(end) <= last:
            raise SystemExit(f"--forward with --end {end}: must be from {forward_universe.FORWARD_START.date()} "
                             f"to the last holdings record in {forward} ({last.date()})")
        return
    ends = sorted({sc.data_end for sc in trading.PREREGISTERED.values() if sc.open_holdout and sc.data_end})
    if open_holdout and str(pd.Timestamp(end).date()) not in ends:
        raise SystemExit(f"--open-holdout with --end {end}: not a registered holdout data end ({', '.join(ends)})")


def _build_into(end: str, out: Path | None, open_holdout: bool, default_out: Path | None = None,
                levels_root: Path | None = None, forward: Path | None = None) -> Path:
    """A cache builder's output directory, checked and claimed
    (`dataset.prepare_build`) before the database is opened, so a refused
    build reads nothing. With `--open-holdout` it must be given: a default
    is a dev cache's directory. The builder prepares it again (a no-op here)
    for callers that don't come through the command line. A claim is never
    given back, even by a build that then fails: it may have read holdout
    bars first, so the directory stays the holdout's (use another --out for
    a dev build)."""
    from src.models import dataset
    _check_open_end(end, open_holdout, forward)
    if out is None:
        if open_holdout:
            raise SystemExit("--open-holdout needs an explicit --out: the default is a dev cache's directory")
        out = default_out
    try:
        dataset.prepare_build(out, end, open_holdout, levels_root)
    except dataset.HoldoutError as e:
        raise SystemExit(str(e)) from None
    return out


def restamp_levels(db_path: Path, out: Path, from_code: str, sources: tuple[str, ...]) -> int:
    from src.models import dataset
    from src.models.features import level_cache
    conn = _read_only(db_path)
    try:
        m = level_cache.restamp(conn, out, from_code, sources, progress=lambda s: print(s, flush=True))
    except (level_cache.RestampRefused, dataset.HoldoutError) as e:  # anything else is a real failure: a traceback
        print(f"not re-stamped: {e}")
        return 2
    finally:
        conn.close()
    counts = m["restamped"][-1]["counts"]
    print(f"re-stamped {out}: {counts}")
    return 0


def build_levels(db_path: Path, out: Path | None, start: str, end: str, indices: tuple[str, ...], workers: int,
                 tickers: list[str] | None, smoke: bool, open_holdout: bool = False) -> int:
    from src.models import dataset
    from src.models.features import level_cache
    out = _build_into(end, out, open_holdout, LEVELS_OUT)
    conn = _read_only(db_path)
    try:
        if smoke:
            tickers = _smoke_tickers(conn)
        elif tickers is None:
            universe = dataset.universe_mask(conn, start, end, indices=indices, open_holdout=open_holdout)
            tickers = sorted(universe.loc[universe["eligible"], "ticker"].unique())
        print(f"building level snapshots for {len(tickers)} tickers into {out} ({workers} workers)", flush=True)
        m = level_cache.build_level_cache(conn, tickers, out, end, workers=workers, open_holdout=open_holdout,
                                          progress=lambda s: print(s, flush=True))
    finally:
        conn.close()
    run = m["last_run"]
    print(f"this run: {run['n_tickers']} tickers, {run['cpu_hours']:.2f} CPU hours; cache: {m['n_tickers']} tickers, "
          f"rows {m['rows']}, price sources {pd.Series(m['price_sources']).value_counts().to_dict()}")
    if m["no_bars"]:
        print(f"  no bars: {m['no_bars']}")
    if m["failed"]:
        print(f"  FAILED: {m['failed']}")
    return 1 if run["failed"] else 0


def scorecard_specs(experiment_id: str):
    """The registered specs a pre-registered scorecard's columns (model and
    reference) are read from: a cache of just those, e.g. the holdout's,
    without the level columns' detector runs when it has none."""
    from src.models import trading
    from src.models.features import registry
    if experiment_id not in trading.PREREGISTERED:
        raise SystemExit(f"no pre-registered scorecard {experiment_id!r}; registered: {sorted(trading.PREREGISTERED)}")
    sc = trading.PREREGISTERED[experiment_id]
    wanted = set(sc.model_columns) | set(sc.reference_columns)
    specs = [s for s in registry.model_specs() if registry.model_input(s) in wanted]
    missing = wanted - {registry.model_input(s) for s in specs}
    if missing:
        raise SystemExit(f"{experiment_id}'s columns {sorted(missing)} aren't registered")
    return specs


def group_specs(scorecard: str | None, group: str | None):
    """The specs of `--scorecard` or `--group` (one registry group, e.g. a
    side cache joined to another, `reversal.join_reversal`); None: every
    registered model column."""
    from src.models.features import registry
    if scorecard and group:
        raise SystemExit("--scorecard and --group are exclusive")
    if group:
        specs = registry.model_specs(group)
        if not specs:
            raise SystemExit(f"no registered model columns in group {group!r}")
        return specs
    return scorecard_specs(scorecard) if scorecard else None


def build_features(db_path: Path, out: Path, start: str, end: str, indices: tuple[str, ...],
                   levels: Path | None, workers: int, scorecard: str | None = None, open_holdout: bool = False,
                   group: str | None = None, forward: Path | None = None) -> int:
    from src.models import dataset
    from src.models.features import cache, registry
    open_holdout = open_holdout or forward is not None
    if forward is not None and not scorecard:
        # Only the traded model's columns: no level columns (their snapshot cache stops at a registered
        # end) and no market-wide breadth (its windows would reach across the membership gap).
        raise SystemExit("--forward builds one pre-registered scorecard's columns: pass --scorecard (e.g. HT1)")
    _check_open_end(end, open_holdout, forward)
    specs = group_specs(scorecard, group)
    with_levels = bool(cache.level_specs(specs if specs is not None else registry.model_specs()))
    if levels is None:
        if open_holdout and with_levels:
            raise SystemExit("--open-holdout with level columns needs an explicit --levels (build-levels "
                             "--open-holdout's --out): the default is the dev snapshot cache")
        levels = LEVELS_OUT
    out = _build_into(end, out, open_holdout, levels_root=levels if with_levels else None, forward=forward)
    conn = _read_only(db_path)
    try:
        universe = dataset.universe_mask(conn, start, end, indices=indices, open_holdout=open_holdout,
                                         forward_holdings=forward)
        path = cache.build_feature_cache(conn, universe, out, specs=specs, open_holdout=open_holdout,
                                         levels_root=levels, workers=workers)
    finally:
        conn.close()
    features = cache.read_feature_cache(out, open_holdout=open_holdout)
    m = features.attrs["manifest"]
    print(f"{path}: {m['n_rows']:,} eligible rows, {m['n_tickers']} tickers, {m['start']}..{m['end']}")
    print(f"  price sources: {m['price_sources']}")
    worst = sorted(m["missing_share"].items(), key=lambda kv: -kv[1])[:6]
    print("  most-missing columns: " + ", ".join(f"{c} {v:.1%}" for c, v in worst))
    return 0


def vendor_check(db_path: Path, features_dir: Path | None, start: str, end: str, open_holdout: bool = False,
                 scorecard: str | None = None, group: str | None = None) -> int:
    """With `features_dir`: the delisted-vs-live read-outs on that feature
    cache (descriptive). Always: the same-ticker gate over [start, end] -- the
    exit code is the gate's, with or without `features_dir`. `open_holdout`
    lets [start, end] (and the cache) reach past the boundary. `scorecard`:
    only that pre-registered scorecard's columns, in both (a cache built with
    `build-features --scorecard`)."""
    from src.models import dataset, vendor_check as vc
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    _check_open_end(end, open_holdout)
    dataset.check_holdout(end, open_holdout)
    specs = group_specs(scorecard, group)
    if scorecard:
        from src.models import trading
        sc = trading.PREREGISTERED[scorecard]
        if sc.open_holdout and not (open_holdout and str(pd.Timestamp(end).date()) == sc.data_end):
            raise SystemExit(f"{scorecard}'s gate covers its window: pass --open-holdout --end {sc.data_end}")
    conn = _read_only(db_path)
    try:
        if features_dir is not None:
            features = cache.read_feature_cache(features_dir, open_holdout=open_holdout)
            m = features.attrs["manifest"]
            # The gate checks every ticker; the read-outs compare later-delisted
            # (Tiingo-only) members with live ones, so they leave out a
            # PREFER_TIINGO ticker -- live, and read from Tiingo by choice.
            tickers = sorted(features["ticker"].unique())
            features = features[~features["ticker"].isin(PREFER_TIINGO)]
            readout = sorted(features["ticker"].unique())
            sources = dataset.resolve_sources(conn, readout, dataset.LABEL_BASIS, dataset.LABEL_FALLBACK)
            bars = dataset.read_bars_bulk(conn, readout, dataset.LABEL_BASIS, m["start"], m["end"],
                                          fallback=dataset.LABEL_FALLBACK)
            # Listing metadata, not prices: no holdout bar is read.
            listings = db.read_tiingo_listings(conn).set_index("ticker")["tiingo_end"]
            calendar = pd.DatetimeIndex(sorted(bars["date"].unique()))
            tiingo = [t for t in readout if sources.get(t) in vc.TIINGO_SOURCES]
            delisted = pd.to_datetime(listings.reindex(tiingo))
            if delisted.isna().any():
                raise ValueError(f"no Tiingo listing end for {sorted(delisted[delisted.isna()].index)}")
            r = vc.run(features, bars, sources, calendar, delisted, specs)
            print(f"Vendor check: {r['n_rows']:,} rows, {r['n_tiingo_rows']:,} from Tiingo ({r['n_tiingo_tickers']} tickers), "
                  f"{r['n_tiingo_far_rows']:,} of them >= {vc.FAR_DAYS} days before delisting")
            print("Fingerprints:\n" + r["fingerprints"].to_string(float_format=lambda v: f"{v:.4f}"))
            print("Feature shift (Tiingo far rows vs yfinance, same dates):\n"
                  + r["feature_shift"].to_string(index=False, float_format=lambda v: f"{v:+.3f}"))
            print("Vendor AUC (ticker-grouped CV, within date): " + ", ".join(f"{k} {v:.3f}" for k, v in r["auc"].items()))
        else:
            members = pd.concat([dataset.apply_renames(conn, db.read_index_membership(conn, n)) for n in dataset.INDEX_FLAGS])
            members = members[members["end_date"].isna() | (members["end_date"] >= start)]
            tickers = sorted(members["ticker"].unique())
        same = vc.both_vendor_tickers(conn, tickers)
        if not same:
            print("Same ticker: no tickers stored on both vendors (bulk_tiingo_ingest --store-tickers)")
            return 1
        s = vc.same_ticker(conn, same, start, end, specs=specs)
    finally:
        conn.close()
    print(f"Same ticker ({s['n_tickers']} tickers, {start}..{end}; rows {s['n_rows']}):")
    print(s["gaps"].to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print(f"  vendor AUC (within date, ticker-grouped): {s['auc']:.3f}  [pass: AUC <= {vc.SAME_TICKER_MAX_AUC}; "
          f"per column median gap < {vc.SAME_TICKER_MAX_GAP_SD} SD, <= {vc.SAME_TICKER_MAX_SHARE_OFF:.0%} of rows "
          f"off by > 0.1 SD, <= {vc.SAME_TICKER_MAX_NAN_MISMATCH:.0%} one-vendor NaN]")
    if s["auc_levels"] is not None:
        w = s["level_window"]
        print(f"  level columns: {s['n_level_tickers']} tickers, {w['start'].date()}..{w['end'].date()} (detectors on the "
              f"whole history, snapshots from {w['snapshot_start'].date()}), vendor AUC {s['auc_levels']:.3f}")
    spread = s["gaps"].loc[s["gaps"]["no_spread"], "column"].tolist()
    if spread:
        print(f"  no spread in the window (gap = share of rows that differ): {spread}")
    if s["not_compared"]:
        print(f"  undefined on both vendors throughout, not compared: {s['not_compared']}")
    print("  PASS" if s["passed"] else "  FAIL:\n    " + "\n    ".join(s["failures"]))
    return 0 if s["passed"] else 1


def build_labels(db_path: Path, out: Path | None, start: str, end: str, indices: tuple[str, ...],
                 horizons: tuple[int, ...], open_holdout: bool = False, forward: Path | None = None) -> int:
    from src.models import dataset
    warnings.filterwarnings("ignore")
    open_holdout = open_holdout or forward is not None
    out = _build_into(end, out, open_holdout, LABELS_OUT, forward=forward)
    conn = _read_only(db_path)
    try:
        universe = dataset.universe_mask(conn, start, end, indices=indices, open_holdout=open_holdout,
                                         forward_holdings=forward)
        rows = universe.loc[universe["has_bars"], ["ticker", "date"]]
        for h in horizons:
            path = dataset.build_labels(conn, rows, h, out, open_holdout=open_holdout)
            m = dataset.read_labels(out, h, open_holdout=open_holdout).attrs["manifest"]
            print(f"{path}: {m['n_rows']:,} rows, {m['n_tickers']} tickers, {m['n_disputed_dropped']:,} dropped "
                  f"for disputed days (disputes {m['disputes']})")
    finally:
        conn.close()
    return 0


def run_experiment(experiment_id: str, features_dir: Path, labels_dir: Path, horizons: tuple[int, ...] | None) -> int:
    from src.models import ablation, trial_log
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    if trial_log.git_dirty() is not False:
        # close-experiment voids a trial run from a dirty checkout; fail now, not after hours.
        raise SystemExit("uncommitted or untracked files (git status): commit them, or keep caches under data/models/")
    exp = ablation.PREREGISTERED[experiment_id]
    unknown = set(horizons or ()) - set(exp.horizons)
    if unknown:
        raise SystemExit(f"{experiment_id} has no horizon {sorted(unknown)}; registered: {exp.horizons}")
    features = cache.read_feature_cache(features_dir)
    for h in horizons or exp.horizons:
        for r in ablation.run_horizon(exp, h, features, labels_dir):
            b = r["brier"]
            print(f"{experiment_id} {r['step']} H={h}: Brier {b['point_estimate']:+.6f} "
                  f"[{b['ci_low']:+.6f}, {b['ci_high']:+.6f}], {r['folds_improving']}/{r['n_folds']} years better, "
                  f"band {r['band']:.6f}  ({r['trial_id']})")
    return 0


def run_scorecard(features_dir: Path, labels_dir: Path, horizons: tuple[int, ...], rank: str | None = None,
                  columns: str = "S1", experiment_id: str | None = None, preregistered: str | None = None,
                  seed: int | None = None, open_holdout: bool = False) -> int:
    from dataclasses import replace

    from src.models import trading, trial_log
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    if trial_log.git_dirty() is not False:
        raise SystemExit("uncommitted or untracked files (git status): commit them, or keep caches under data/models/")
    if open_holdout and not preregistered:
        raise SystemExit("--open-holdout is for a pre-registered scorecard that opens the holdout (--preregistered)")
    horizons = tuple(dict.fromkeys(horizons))   # a repeated horizon would run (and look) twice
    if preregistered:
        if columns != "S1" or experiment_id is not None or seed is not None:
            raise SystemExit(f"{preregistered} has its own columns, id and seeds; "
                             "leave --columns, --experiment-id and --seed out")
        sc = _preregistered_scorecard(preregistered)
        unknown = set(horizons) - set(sc.horizons)
        if unknown:
            raise SystemExit(f"{preregistered} has no horizon {sorted(unknown)}; registered: {sc.horizons}")
        if rank is not None and rank != sc.rank:
            raise SystemExit(f"{preregistered} is registered with rank {sc.rank!r}; leave --rank out")
        _check_open_holdout(sc, open_holdout)
        sc = replace(sc, horizons=horizons)
    else:
        if seed is not None and seed < 0:
            raise SystemExit("--seed must be 0 or more")
        # an id holds one seed set (trading.check_run refuses another), so a
        # seeded run defaults to its own id
        experiment_id = experiment_id or (columns if seed in (None, 0) else f"{columns}_seed{seed}")
        sc = trading.Scorecard(experiment_id=experiment_id, model_columns=trading.COLUMN_SETS[columns],
                               horizons=horizons, rank=rank or "ev", seeds=(0 if seed is None else seed,))
    features = cache.read_feature_cache(features_dir, open_holdout=sc.open_holdout)
    results = []
    for h in horizons:
        ran = trading.run_horizon(sc, h, features, labels_dir)
        if sc.open_holdout and not ran:
            print(f"{sc.experiment_id} H{h}: every cell already started on the holdout; it is looked at once, "
                  "so none is refit", flush=True)
        for r in ran:
            print(f"{r['trial_id']}: {trading.outcome(r, r['cell'], trading.headline_k(sc))}", flush=True)
            results.append(r)
    _print_grid(results, sc)
    return 0


def rescore_scorecard(features_dir: Path, labels_dir: Path, horizons: tuple[int, ...], rank: str) -> int:
    from src.models import trading, trial_log
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    if trial_log.git_dirty() is not False:
        raise SystemExit("uncommitted or untracked files (git status): commit them, or keep caches under data/models/")
    sc = trading.Scorecard(horizons=horizons, rank=rank)
    results = trading.rescore(sc, trial_log.read_trials(), cache.read_feature_cache(features_dir), labels_dir)
    for r in results:
        print(f"{r['trial_id']} (from {r['rescored_from']}): {trading.outcome(r, r['cell'])}", flush=True)
    _print_grid(results, sc)
    return 0


def _print_grid(results: list[dict], sc) -> None:
    from src.models import trading
    pd.set_option("display.width", 300)
    for k in sc.ks:
        verdict = "no verdict" if sc.track == trading.TRACK else "per-cell readout; the verdict is close-scorecard's"
        print(f"\nTop-{k}, rank {sc.rank}, net {trading.HEADLINE_COST_BPS} bps per trade (Track {sc.track}, {verdict}; "
              f"exp = expectancy per trade, rr = avg win / avg loss, vs_* = model minus, {_level(sc.ci)} CI; "
              f"random = {trading.RANDOM_DRAWS} draws of k random names, median):")
        print(trading.grid_table(results, k).to_string(index=False, float_format=lambda v: f"{v:+.4f}"))


def _preregistered_scorecard(experiment_id: str):
    """`trading.PREREGISTERED[experiment_id]`, or a usage error naming the
    registered ones (validated here, not as argparse choices, so other
    subcommands don't import `trading`)."""
    from src.models import trading
    if experiment_id not in trading.PREREGISTERED:
        raise SystemExit(f"no pre-registered scorecard {experiment_id!r}; registered: {sorted(trading.PREREGISTERED)}")
    return trading.PREREGISTERED[experiment_id]


def _check_open_holdout(sc, open_holdout: bool) -> None:
    """The holdout opens only when the registration says so *and* the
    operator typed --open-holdout: neither alone is enough."""
    if sc.open_holdout and not open_holdout:
        raise SystemExit(f"{sc.experiment_id} opens the holdout (test years {list(sc.test_years)}); "
                         "pass --open-holdout to confirm, once, per its pre-registration")
    if open_holdout and not sc.open_holdout:
        raise SystemExit(f"{sc.experiment_id} isn't registered to open the holdout; leave --open-holdout out")


def score_forward(experiment_id: str, as_of: str, features_dir: Path, labels_dir: Path, k: int | None,
                  out: Path | None, open_holdout: bool = False) -> int:
    """A pre-registered scorecard's picks on one date (`forward.score_date`),
    printed per cell and written to a CSV."""
    from src.models import dataset, forward
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    sc = _preregistered_scorecard(experiment_id)
    _check_open_holdout(sc, open_holdout)
    try:
        forward.check_can_score(sc, pd.Timestamp(as_of))         # before any cache is read
        features = cache.read_feature_cache(features_dir, open_holdout=open_holdout)
        missing = [c for c in sc.model_columns if c not in features.columns]
        if missing:
            raise SystemExit(f"the feature cache lacks {missing}: pass the cache built for {experiment_id}")
        picks = forward.score_date(sc, features, labels_dir, as_of, k)
    except (dataset.HoldoutError, ValueError) as e:
        raise SystemExit(str(e)) from None
    from src.models.forward_files import FORWARD_DIR, pick_file_name
    out = out or FORWARD_DIR / pick_file_name(experiment_id, as_of)  # from the repo root: the Picks tab lists it
    out.parent.mkdir(parents=True, exist_ok=True)
    picks.to_csv(out, index=False)
    print(f"{experiment_id} picks on {pd.Timestamp(as_of).date()}: top {picks['rank'].max()} per cell, "
          f"ranked by EV in ATRs, seeds {', '.join(map(str, sc.seeds))} averaged; "
          "target / stop at the decision close (the trade enters at the next open)")
    for (h, u, d), g in picks.groupby(["horizon", "upper_atr", "lower_atr"], sort=True):
        print(f"  H{h} target +{u:.2f} ATR / stop -{d:.2f} ATR: " + " ".join(g["ticker"]))
    print(f"-> {out}")
    return 0


def fit_paper_models(year: int, features_dir: Path, labels_dir: Path, store: Path) -> int:
    from src.models import paper_trading as pt
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    from src.models import dataset, forward
    sc = pt.scorecard()
    try:
        forward.check_can_score(sc, pd.Timestamp(year=year, month=1, day=1))   # before any cache is read
    except dataset.HoldoutError as e:
        raise SystemExit(str(e)) from None
    features = cache.read_feature_cache(features_dir, open_holdout=True)
    try:
        out = pt.fit_year(sc, features, labels_dir, year, store)
    except (FileExistsError, ValueError) as e:
        raise SystemExit(str(e)) from None
    m = pt.read_year(sc, year, store)
    print(f"{sc.experiment_id} models for {year}: trained {m['train_start']}..{m['train_end']}, "
          f"{len(m['cells'])} cells x seeds {m['seeds']} -> {out}")
    return 0


def score_paper(features_dir: Path, labels_dir: Path, store: Path, picks_dir: Path) -> int:
    """Every forward decision date in the caches not yet recorded: scored with
    its year's models and recorded (`paper_trading.record`), each file also
    copied where the chart UI's Picks tab lists picks."""
    import shutil

    from src.models import paper_trading as pt
    from src.models.features import cache
    from src.models.forward_files import FORWARD_DIR
    warnings.filterwarnings("ignore")
    sc = pt.scorecard()
    features = cache.read_feature_cache(features_dir, open_holdout=True)
    end = pt.labels_end(sc, labels_dir)
    if end != features.attrs["manifest"]["end"]:
        raise SystemExit(f"the label caches end {end}, the feature cache {features.attrs['manifest']['end']}: "
                         "build both to the same --end")
    done = pt.recorded(picks_dir, sc.experiment_id)
    dates = [d for d in pt.decision_dates(features) if d not in done]
    fitted = {y for y in {d.year for d in dates}
              if (pt.year_dir(store, sc.experiment_id, y) / "manifest.json").exists()}
    waiting = sorted({d.year for d in dates} - fitted)
    if waiting:
        # score what can be scored now; a year without models doesn't hold the others back
        print(f"no models for {waiting} yet (fit-paper-models --year ...): those dates wait")
        dates = [d for d in dates if d.year in fitted]
    if not dates:
        print("nothing to score: every forward date in these caches is recorded or waits for its models")
        return 0
    try:
        from src.models import forward
        forward.check_can_score(sc, dates[0])       # the registered test has run every cell
        picks = pt.score_dates(sc, features, labels_dir, dates, store)
        log = pt.record(picks, sc, picks_dir, store, features, end)
    except (FileExistsError, FileNotFoundError, ValueError) as e:
        raise SystemExit(str(e)) from None
    FORWARD_DIR.mkdir(parents=True, exist_ok=True)
    for name in log["file"]:
        shutil.copy2(picks_dir / sc.experiment_id / name, FORWARD_DIR / name)
    late = log[log["late"]]
    print(f"recorded {len(log)} dates ({log['date'].iloc[0]}..{log['date'].iloc[-1]}), "
          f"{len(late)} late (past the end of the weekend after their week)")
    print(f"-> {picks_dir / sc.experiment_id}: commit it before any of these trades can resolve")
    return 0


def close_scorecard(experiment_id: str, features_dir: Path, labels_dir: Path, exclude_tickers: tuple[str, ...],
                    n_boot: int | None = None, open_holdout: bool = False) -> int:
    from src.models import trading, trial_log
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    sc = _preregistered_scorecard(experiment_id)
    _check_open_holdout(sc, open_holdout)
    r = trading.close_scorecard(sc, trial_log.read_trials(),
                                cache.read_feature_cache(features_dir, open_holdout=sc.open_holdout), labels_dir,
                                exclude_tickers, n_boot=n_boot)
    check = "" if r["n_boot"] == r["registered_n_boot"] else \
        f", {r['n_boot']} draws (a precision check; registered: {r['registered_n_boot']})"
    against = sc.reference if sc.verdict_against == "reference" else sc.verdict_against
    cost = f", each trading side net of {sc.verdict_cost_bps:g} bps" if sc.verdict_cost_bps else ""
    print(f"{experiment_id}: top-{r['k']} model - {against}, pooled over each horizon's cells, "
          f"{_level(r['ci'])} CI, band +/-{r['band']:.2%} per trade" + cost + check
          + (f", without {', '.join(exclude_tickers)}" if exclude_tickers else ""))
    for h, x in r["horizons"].items():
        if "missing_cells" in x:
            print(f"  H{h}: {x['verdict']} (cells not run: {x['missing_cells']})")
            continue
        print(f"  H{h}: {x['point_estimate']:+.4%} [{x['ci_low']:+.4%}, {x['ci_high']:+.4%}], n_dates {x['n_dates']} "
              f"({x['dates_missing_a_cell']} left out for a missing cell), p {x['p']:.5f} -> {x['verdict']}; "
              f"Holm-positive {x['holm_positive']}, entry rule met {x['entry_rule_met']}"
              + ("" if r["n_boot"] == r["registered_n_boot"] else " [precision check]"))
        print("    by era: " + ", ".join(f"{e} {v:+.4%}" for e, v in x["by_era"].items()))
        print("    by year: " + ", ".join(f"{y} {v:+.4%} ({x['by_year_n_dates'][y]} dates)"
                                         for y, v in x["by_year"].items())
              + (f"; positive in {x['years_positive']} years of {trading.MIN_YEAR_DATES}+ dates "
                 f"(needs {sc.min_positive_years})"
                 if sc.min_positive_years else ""))
        for side, c in x["controls"].items():
            name = sc.reference if side == "reference" else side
            print(f"    control, never the verdict: model - {name} {c['point_estimate']:+.4%} "
                  f"[{c['ci_low']:+.4%}, {c['ci_high']:+.4%}]")
        print(f"    by cell ({x['cells_positive']}/{len(x['by_cell'])} positive): "
              + ", ".join(f"{c} {v:+.4%}" for c, v in x["by_cell"].items()))
        d = x["diagnostics"]["mean_over_cells"]
        print(f"    picks (descriptive, mean over cells): overlap {d['overlap']:.1%}; group columns all filled "
              f"model {d['model.all_filled']:.1%} / reference {d['reference.all_filled']:.1%}; expected earnings "
              f"inside H{h} (of picks with one) model {d['model.earnings_inside']:.1%} / reference "
              f"{d['reference.earnings_inside']:.1%}, none model {d['model.earnings_unknown']:.1%} / reference "
              f"{d['reference.earnings_unknown']:.1%}")
    # one seed (F2): its pre-registration's seed rerun decides entry; seeds averaged in the
    # run (HT1): the pre-registration says what entry means, so only the seeds are named
    seeds = ", ".join(map(str, r["seeds"]))
    rerun = (f" (on seed {seeds}; the pre-registered seed rerun decides entry)" if len(r["seeds"]) == 1
             else f" (seeds {seeds} averaged)")
    tag = "" if r["n_boot"] == r["registered_n_boot"] else " [precision check, not the registered verdict]"
    print(f"  group: {r['group_verdict']}; entry rule met: {r['entry_rule_met']}" + (rerun if r["entry_rule_met"] else "")
          + tag)
    return 0


def run_excess_target(features_dir: Path, labels_dir: Path, frozen_artifacts: Path, horizons: tuple[int, ...]) -> int:
    from src.models import excess_target, trial_log
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    if trial_log.git_dirty() is not False:
        raise SystemExit("uncommitted or untracked files (git status): commit them, or keep caches under data/models/")
    features = cache.read_feature_cache(features_dir)
    for h in dict.fromkeys(horizons):
        for r in excess_target.run_horizon(h, features, labels_dir, frozen_artifacts):
            print(f"{r['trial_id']}: {excess_target.outcome(r, r['cell'])}", flush=True)
    return 0


def close_excess_target(features_dir: Path, labels_dir: Path, frozen_artifacts: Path, horizons: tuple[int, ...],
                        out: Path | None) -> int:
    import json

    from src.models import excess_target, trading
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    r = excess_target.close(cache.read_feature_cache(features_dir), labels_dir, frozen_artifacts,
                            tuple(dict.fromkeys(horizons)))
    if out is not None:
        out.write_text(json.dumps(r, indent=1, default=str))
    print(f"{r['experiment_id']} (Track A, no verdict): top-{r['k']}, each trading side net of {r['cost_bps']} bps, "
          f"the market at none, pooled over each horizon's cells, {_level(r['ci'])} CI, {r['n_boot']} draws")
    for h, x in r["horizons"].items():
        if "missing_cells" in x:
            print(f"  H{h}: cells not run: {x['missing_cells']}")
            continue
        print(f"  H{h}:")
        for name, p in x["pairs"].items():
            print(f"    {name.replace('_vs_', ' - ')}: {p['point_estimate']:+.4%} [{p['ci_low']:+.4%}, "
                  f"{p['ci_high']:+.4%}], n_dates {p['n_dates']} ({p['dates_missing_a_cell']} left out), "
                  f"positive in {p['years_positive']} years of {trading.MIN_YEAR_DATES}+ dates, "
                  f"cells positive {p['cells_positive']}/{len(p['by_cell'])}")
            print("      by year: " + ", ".join(f"{y} {v:+.3%}" for y, v in p["by_year"].items()))
            print("      by cell: " + ", ".join(f"{c} {v:+.3%}" for c, v in p["by_cell"].items()))
        print("    sides (mean over cells): " + "; ".join(
            f"{s} ATR/close {v['atr_pct']:.2%} beta {v['beta']:.2f}"
            + (f" trades/yr {v['trades_per_year']:.0f} (x {r['cost_bps']} bps = {v['trades_per_year'] * r['cost_bps'] / 1e4:.1%})"
               if "trades_per_year" in v else "")
            for s, v in x["sides"].items()))
        print(f"    overlap new / frozen picks: {x['overlap_new_frozen']:.1%}")
    cf = r["carry_forward"]
    print(f"  carry forward (rule fixed before the run): {cf['met']}" +
          "".join(f"\n    H{h}: {v}" for h, v in cf.get("by_horizon", {}).items()) + (f" ({cf['why']})" if "why" in cf else ""))
    return 0


def run_reversal(features_dir: Path, reversal_dir: Path, labels_dir: Path, frozen_artifacts: Path,
                 horizons: tuple[int, ...]) -> int:
    from src.models import reversal, trial_log
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    if trial_log.git_dirty() is not False:
        raise SystemExit("uncommitted or untracked files (git status): commit them, or keep caches under data/models/")
    features = reversal.join_reversal(cache.read_feature_cache(features_dir), reversal_dir)
    for h in dict.fromkeys(horizons):
        for r in reversal.run_horizon(h, features, labels_dir, frozen_artifacts):
            print(f"{r['trial_id']}: {reversal.outcome(r, r['cell'])}", flush=True)
    return 0


def close_reversal(features_dir: Path, reversal_dir: Path, labels_dir: Path, frozen_artifacts: Path,
                   horizons: tuple[int, ...], out: Path | None) -> int:
    import json

    from src.models import reversal, trading
    from src.models.features import cache
    warnings.filterwarnings("ignore")
    features = reversal.join_reversal(cache.read_feature_cache(features_dir), reversal_dir)
    r = reversal.close(features, labels_dir, frozen_artifacts, tuple(dict.fromkeys(horizons)))
    if out is not None:
        out.write_text(json.dumps(r, indent=1, default=str))
    print(f"{r['experiment_id']} (Track A, no verdict): top-{r['k']}, each trading side net of {r['cost_bps']} bps, "
          f"the market at none, pooled over each horizon's cells, {_level(r['ci'])} CI, {r['n_boot']} draws")
    for h, x in r["horizons"].items():
        if "missing_cells" in x:
            print(f"  H{h}: cells not run: {x['missing_cells']}")
            continue
        print(f"  H{h}:")
        for name, p in x["pairs"].items():
            print(f"    {name.replace('_vs_', ' - ')}: {p['point_estimate']:+.4%} [{p['ci_low']:+.4%}, "
                  f"{p['ci_high']:+.4%}], n_dates {p['n_dates']} ({p['dates_missing_a_cell']} left out), "
                  f"positive in {p['years_positive']} years of {trading.MIN_YEAR_DATES}+ dates, "
                  f"cells positive {p['cells_positive']}/{len(p['by_cell'])}")
            print("      by year: " + ", ".join(f"{y} {v:+.3%}" for y, v in p["by_year"].items()))
            print("      by cell: " + ", ".join(f"{c} {v:+.3%}" for c, v in p["by_cell"].items()))
        for s, v in x["sides"].items():
            line = f"    {s}: ATR/close {v['atr_pct']:.2%}, beta {v['beta']:.2f}"
            if "trades_per_year" in v:
                line += (f", repeat share {v['repeat_share']:.1%}, trades/yr {v['trades_per_year']:.0f} "
                         f"(x {r['cost_bps']} bps = {v['trades_per_year'] * r['cost_bps'] / 1e4:.1%}), expectancy "
                         + ", ".join(f"{e:+.3%} at {c} bps" for c, e in v["expectancy"].items()))
            print(line)
        print(f"    overlap new / frozen picks: {x['overlap_new_frozen']:.1%}; rule / new: {x['overlap_rule_new']:.1%}")
    cf = r["carry_forward"]
    print(f"  carry forward (rule fixed before the run): {cf['met']}" +
          "".join(f"\n    H{h}: {v}" for h, v in cf.get("by_horizon", {}).items()) + (f" ({cf['why']})" if "why" in cf else ""))
    return 0


def close_experiment(experiment_id: str) -> int:
    from src.models import ablation, trial_log
    exp = ablation.PREREGISTERED[experiment_id]
    table, groups = ablation.close_experiment(exp, trial_log.read_trials())
    print(f"{experiment_id}: BH q={exp.q} over {exp.n_trials} trials, {_level(exp.ci)} CIs, "
          f"pass needs >= {exp.min_folds_improving}/{len(exp.test_years)} years and every era better")
    print(table.to_string(index=False, float_format=lambda v: f"{v:+.6f}"))
    for step, verdict in groups.items():
        print(f"  {step}: {verdict}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.models.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    gates_cmd = sub.add_parser("run-gates", help="run the four harness gates")
    gates_cmd.add_argument("--quick", action="store_true", help="the tests' size (minutes, not tens of minutes)")
    gates_cmd.add_argument("--smoke-db", type=Path, default=None,
                           help="market-data SQLite path: also run the leakage gate on real bars (read-only)")
    gates_cmd.add_argument("--seed", type=int, default=0)
    feat = sub.add_parser("build-features", help="build the model-feature cache")
    feat.add_argument("--db", type=Path, required=True, help="market-data SQLite path (opened read-only)")
    feat.add_argument("--out", type=Path, required=True)
    feat.add_argument("--start", default="2010-01-01")
    feat.add_argument("--end", default="2021-12-31")
    feat.add_argument("--indices", nargs="+", default=["sp500"])
    feat.add_argument("--levels", type=Path, default=None,
                      help=f"the snapshot cache (build-levels' --out, same universe and end); must cover every ticker. "
                           f"Default {LEVELS_OUT}; required with --open-holdout if the build has level columns")
    feat.add_argument("--workers", type=int, default=1, help="processes for the level columns")
    feat.add_argument("--scorecard", default=None,
                      help="only this pre-registered scorecard's columns (trading.PREREGISTERED, e.g. HT1)")
    feat.add_argument("--group", default=None,
                      help="only this registry group's columns (e.g. reversal, joined to another cache)")
    feat.add_argument("--open-holdout", action="store_true", help=OPEN_HOLDOUT_HELP)
    stamp = sub.add_parser("restamp-levels", help="re-key the level cache's files after a code change known not "
                           "to change any snapshot (recompute a sample and compare first)")
    stamp.add_argument("--db", type=Path, required=True, help="market-data SQLite path (opened read-only)")
    stamp.add_argument("--out", type=Path, default=LEVELS_OUT)
    stamp.add_argument("--from-code-hash", required=True, help="the code hash the files were stored under")
    stamp.add_argument("--sources", nargs="+", required=True, help="the sources whose snapshots were checked equal")
    lev = sub.add_parser("build-levels", help="build the point-in-time level-snapshot cache (LRP §4)")
    lev.add_argument("--db", type=Path, required=True, help="market-data SQLite path (opened read-only)")
    lev.add_argument("--out", type=Path, default=None, help=f"default {LEVELS_OUT}; required with --open-holdout")
    lev.add_argument("--start", default="2010-01-01", help="the universe's first date (whose tickers get snapshots)")
    lev.add_argument("--end", default="2021-12-31")
    lev.add_argument("--indices", nargs="+", default=["sp500"])
    lev.add_argument("--workers", type=int, default=4)
    lev.add_argument("--tickers", nargs="+", default=None, help="these tickers instead of the universe's")
    lev.add_argument("--smoke", action="store_true", help="only cli._smoke_tickers' 20 (16 live, 4 delisted)")
    lev.add_argument("--open-holdout", action="store_true", help=OPEN_HOLDOUT_HELP)
    vend = sub.add_parser("vendor-check", help="can a model tell Tiingo rows from yfinance rows?")
    vend.add_argument("--db", type=Path, required=True)
    vend.add_argument("--features", type=Path, default=None,
                      help="a build-features output directory (adds the delisted-vs-live read-outs)")
    vend.add_argument("--start", default="2010-01-01", help="same-ticker window")
    vend.add_argument("--end", default="2021-12-31")
    vend.add_argument("--open-holdout", action="store_true", help="let --end (and --features' cache) reach past "
                      "2021-12-31; needs an --end past it. Reads holdout bars, writes nothing")
    vend.add_argument("--scorecard", default=None,
                      help="only this pre-registered scorecard's columns, in the read-outs and the gate (e.g. HT1, "
                           "for a cache built with build-features --scorecard)")
    vend.add_argument("--group", default=None, help="only this registry group's columns (a build-features --group cache)")
    lab = sub.add_parser("build-labels", help="build the barrier-label cache")
    lab.add_argument("--db", type=Path, required=True, help="market-data SQLite path (opened read-only)")
    lab.add_argument("--out", type=Path, default=None, help=f"default {LABELS_OUT}; required with --open-holdout")
    lab.add_argument("--start", default="2010-01-01")
    lab.add_argument("--end", default="2021-12-31")
    lab.add_argument("--indices", nargs="+", default=["sp500"])
    lab.add_argument("--horizons", nargs="+", type=int, default=[10, 21, 42, 63])
    lab.add_argument("--open-holdout", action="store_true", help=OPEN_HOLDOUT_HELP)
    for p_ in (feat, lab):
        p_.add_argument("--forward", action="store_true", help=FORWARD_HELP)
        p_.add_argument("--holdings", type=Path, default=None,
                        help="the SPY holdings records for --forward (default: data/raw/etf_holdings/spy)")
    run = sub.add_parser("run-experiment", help="run a pre-registered ablation, logging every trial")
    run.add_argument("experiment")
    run.add_argument("--features", type=Path, default=Path("data/models/features/sp500"),
                     help="a build-features output directory")
    run.add_argument("--labels", type=Path, default=Path("data/models/labels/sp500"),
                     help="a build-labels output directory")
    run.add_argument("--horizons", nargs="+", type=int, default=None, help="a subset of the registered horizons")
    score = sub.add_parser("run-scorecard", help="the combined model's trading scorecard (Track A), logging every cell")
    score.add_argument("--features", type=Path, default=Path("data/models/features/sp500"))
    score.add_argument("--labels", type=Path, default=Path("data/models/labels/sp500"))
    score.add_argument("--horizons", nargs="+", type=int, default=[21, 63])
    score.add_argument("--rank", choices=["ev", "ev_atr"], default=None, help="ev unless --preregistered")
    score.add_argument("--preregistered", default=None,
                       help="a pre-registered Track B scorecard (trading.PREREGISTERED, e.g. F2), with its own rank")
    score.add_argument("--columns", choices=["S1", "S2", "S2_no_market", "S3", "S1_vol"], default="S1",
                       help="the model's column set, also the experiment id unless --experiment-id (trading.COLUMN_SETS)")
    score.add_argument("--experiment-id", default=None,
                       help="log under another id than --columns (e.g. a same-environment refit of S1)")
    score.add_argument("--seed", type=int, default=None,
                       help="the fit's seed, both models (default 0); an id is logged on one seed set")
    score.add_argument("--open-holdout", action="store_true",
                       help="confirm a --preregistered scorecard registered to open the holdout; refused otherwise")
    closesc = sub.add_parser("close-scorecard", help="the verdict of a pre-registered scorecard. Read-only")
    closesc.add_argument("--open-holdout", action="store_true",
                         help="confirm closing a scorecard registered to open the holdout; refused otherwise")
    closesc.add_argument("experiment", help="a trading.PREREGISTERED id, e.g. F2")
    closesc.add_argument("--n-boot", type=int, default=None,
                         help="bootstrap draws other than the registered ones: a precision check, not the verdict")
    closesc.add_argument("--features", type=Path, default=Path("data/models/features/sp500"))
    closesc.add_argument("--labels", type=Path, default=Path("data/models/labels/sp500"))
    closesc.add_argument("--exclude-tickers", nargs="+", default=[],
                         help="unpickable on both sides, predictions re-read without a refit")
    fwd = sub.add_parser("score-forward", help="a pre-registered scorecard's picks on one date, for paper trading")
    fwd.add_argument("experiment", help="a trading.PREREGISTERED id, e.g. HT1")
    fwd.add_argument("--as-of", required=True, help="the decision date (its close)")
    fwd.add_argument("--features", type=Path, default=Path("data/models/features/sp500"))
    fwd.add_argument("--labels", type=Path, default=Path("data/models/labels/sp500"))
    fwd.add_argument("--k", type=int, default=None, help="picks per cell (default: the scorecard's verdict k)")
    fwd.add_argument("--out", type=Path, default=None, help="default data/models/forward/<id>_<date>.csv, listed by the chart UI's Picks tab")
    fwd.add_argument("--open-holdout", action="store_true",
                     help="confirm a scorecard registered to open the holdout; refused until its test has run every cell")
    fitp = sub.add_parser("fit-paper-models", help="paper trading: fit and save one year's models, once")
    scp = sub.add_parser("score-paper", help="paper trading: score and record every forward date not yet recorded")
    for p_ in (fitp, scp):
        p_.add_argument("--features", type=Path, required=True, help="a build-features --forward --scorecard HT1 cache")
        p_.add_argument("--labels", type=Path, required=True, help="a build-labels --forward cache, same --end")
        p_.add_argument("--store", type=Path, default=Path("data/models/paper_trading"), help="the fitted models")
    fitp.add_argument("--year", type=int, required=True, help="the picks' year: trained through the year before")
    scp.add_argument("--picks-dir", type=Path, default=Path("docs/modeling/paper_trading"),
                     help="the tracked record (one file per date and a log)")
    resc = sub.add_parser("rescore-scorecard", help="score run-scorecard's archived predictions again, no refit")
    resc.add_argument("--features", type=Path, default=Path("data/models/features/sp500"))
    resc.add_argument("--labels", type=Path, default=Path("data/models/labels/sp500"))
    resc.add_argument("--horizons", nargs="+", type=int, default=[21, 63])
    resc.add_argument("--rank", choices=["ev", "ev_atr"], default="ev_atr")
    exc = sub.add_parser("run-excess-target", help="the market-relative target vs the frozen model (Track A), "
                         "logging every cell")
    clexc = sub.add_parser("close-excess-target", help="the market-relative target's pooled readouts. Read-only")
    for p_ in (exc, clexc):
        p_.add_argument("--features", type=Path, default=Path("data/models/features/sp500_levels"))
        p_.add_argument("--labels", type=Path, default=Path("data/models/labels/sp500"))
        p_.add_argument("--frozen-artifacts", type=Path, default=Path("data/models"),
                        help="where the frozen model's dev-window trial directories are")
        p_.add_argument("--horizons", nargs="+", type=int, default=[21, 63])
    clexc.add_argument("--out", type=Path, default=None, help="also write the readout as JSON here")
    rev = sub.add_parser("run-reversal", help="the short-term reversal columns vs the frozen model (Track A), "
                         "logging every cell")
    clrev = sub.add_parser("close-reversal", help="the short-term reversal round's pooled readouts. Read-only")
    for p_ in (rev, clrev):
        p_.add_argument("--features", type=Path, default=Path("data/models/features/sp500_levels"))
        p_.add_argument("--reversal-features", type=Path, default=Path("data/models/features/sp500_reversal"),
                        help="build-features --group reversal's output, same universe and window")
        p_.add_argument("--labels", type=Path, default=Path("data/models/labels/sp500"))
        p_.add_argument("--frozen-artifacts", type=Path, default=Path("data/models"),
                        help="where the frozen model's dev-window trial directories are")
        p_.add_argument("--horizons", nargs="+", type=int, default=[21, 63])
    clrev.add_argument("--out", type=Path, default=None, help="also write the readout as JSON here")
    close = sub.add_parser("close-experiment", help="BH and verdicts over an experiment's logged trials")
    close.add_argument("experiment")
    args = parser.parse_args(argv)
    if args.command == "build-labels":
        return build_labels(args.db, args.out, args.start, args.end, tuple(args.indices), tuple(args.horizons),
                            args.open_holdout, _forward(args))
    if args.command == "run-experiment":
        return run_experiment(args.experiment, args.features, args.labels,
                              tuple(args.horizons) if args.horizons else None)
    if args.command == "run-scorecard":
        return run_scorecard(args.features, args.labels, tuple(args.horizons), args.rank, args.columns,
                             args.experiment_id, args.preregistered, args.seed, args.open_holdout)
    if args.command == "close-scorecard":
        return close_scorecard(args.experiment, args.features, args.labels, tuple(args.exclude_tickers), args.n_boot,
                               args.open_holdout)
    if args.command == "score-forward":
        return score_forward(args.experiment, args.as_of, args.features, args.labels, args.k, args.out,
                             args.open_holdout)
    if args.command == "fit-paper-models":
        return fit_paper_models(args.year, args.features, args.labels, args.store)
    if args.command == "score-paper":
        return score_paper(args.features, args.labels, args.store, args.picks_dir)
    if args.command == "rescore-scorecard":
        return rescore_scorecard(args.features, args.labels, tuple(args.horizons), args.rank)
    if args.command == "close-experiment":
        return close_experiment(args.experiment)
    if args.command == "run-excess-target":
        return run_excess_target(args.features, args.labels, args.frozen_artifacts, tuple(args.horizons))
    if args.command == "close-excess-target":
        return close_excess_target(args.features, args.labels, args.frozen_artifacts, tuple(args.horizons), args.out)
    if args.command == "run-reversal":
        return run_reversal(args.features, args.reversal_features, args.labels, args.frozen_artifacts,
                            tuple(args.horizons))
    if args.command == "close-reversal":
        return close_reversal(args.features, args.reversal_features, args.labels, args.frozen_artifacts,
                              tuple(args.horizons), args.out)
    if args.command == "run-gates":
        return run_gates(args.quick, args.smoke_db, args.seed)
    if args.command == "restamp-levels":
        return restamp_levels(args.db, args.out, args.from_code_hash, tuple(args.sources))
    if args.command == "build-levels":
        return build_levels(args.db, args.out, args.start, args.end, tuple(args.indices), args.workers,
                            args.tickers, args.smoke, args.open_holdout)
    if args.command == "build-features":
        return build_features(args.db, args.out, args.start, args.end, tuple(args.indices), args.levels,
                              args.workers, args.scorecard, args.open_holdout, args.group, _forward(args))
    if args.command == "vendor-check":
        return vendor_check(args.db, args.features, args.start, args.end, args.open_holdout, args.scorecard,
                            args.group)
    return 2


if __name__ == "__main__":
    sys.exit(main())
