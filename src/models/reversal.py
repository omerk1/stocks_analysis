"""Short-term reversal in the combined model (Track A, exploration, the
development window only; `docs/modeling/VALIDATION_HARNESS.md` §9,
"Short-term reversal").

Last week's losers tend to bounce against the market. B4 already holds the
1-month form; `features/reversal.py` adds three 5-day forms (`COLUMNS`). Two
sides use them:

- **new:** the frozen model's 24 columns plus the three, refitted as the
  frozen model was (`ablation.oos_predictions`: the v1 classifier, isotonic
  calibration on inner folds, seeds 0, 1, 2 averaged) and ranked by EV in
  ATRs, top 20.
- **rule:** no fit, each date's 20 lowest `ret_5_atr` (the week's biggest
  losers in their own ATR units) from the same pool. A benchmark, never a
  candidate.

Compared, on the same test dates (2014-2021, expanding, purged), with the
frozen model's archived dev predictions and their B4
(`excess_target.frozen_predictions`), and the market (every pool row). The
three columns live in their own cache (`build-features --group reversal`),
joined to the frozen model's (`join_reversal`), so that cache -- and the
check that the archived fits used it -- stay as they were.

Each fitted cell is a trial under `EXPERIMENT_ID`; `close` pools them per
horizon. No verdict: the "carry forward" rule (`carry_forward`) was fixed
before the run and only decides whether this is worth a registration.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from src.models import trading, trial_log
from src.models.ablation import B4_COLUMNS, cell_frame, check_features, check_labels, oos_predictions, seed_mean
from src.models.excess_target import FROZEN_IDS, SEEDS, beta, frozen_predictions, overlap
from src.models.features import reversal as reversal_features
from src.models.features.cache import read_feature_cache
from src.models.inference import archive_draws, per_date_diff
from src.models.labels.barriers import BarrierCell
from src.models.metrics import top_k
from src.models.splits import walk_forward_folds

EXPERIMENT_ID = "reversal"
COLUMNS = ("mom_5_0_rank", "ret_5_atr", "sector_rel_ret_5")
MODEL_COLUMNS = trading.COLUMN_SETS["S2_no_market"] + COLUMNS
RULE_COLUMN = "ret_5_atr"
K = 20
COST_BPS = 10
COSTS_BPS = (0, 10, 25)
CI = 0.99
BAND = 0.001             # +-10 bps per trade
CELL_N_BOOT = 1_000
POOLED_N_BOOT = 10_000
MIN_YEARS_POSITIVE = 5   # of the 8 dev test years
MAX_BETA_GAP = 0.05      # the new picks' beta at most the frozen picks' + this
MAX_ATR_RATIO = 1.10     # the new picks' ATR / close at most the frozen picks' x this
TRADERS = ("new", "frozen", "b4", "rule")
# (a, b): the pooled readouts, a minus b, net of each side's cost
PAIRS = (("new", "market"), ("new", "frozen"), ("rule", "market"), ("frozen", "market"))


# ---------------------------------------------------------------- the columns

def join_reversal(features: pd.DataFrame, reversal_dir: Path) -> pd.DataFrame:
    """`features` (the frozen model's cache) with the reversal cache's
    columns joined on (ticker, date), keeping `features`' manifest (the
    archived fits are checked against it). Refuses a reversal cache built on
    another universe, window or disputes list, or with other rows."""
    rev = read_feature_cache(reversal_dir)
    m, rm = features.attrs.get("manifest", {}), rev.attrs["manifest"]
    for key in ("universe", "start", "end", "disputes", "open_holdout"):
        if m.get(key) != rm.get(key):
            raise ValueError(f"the reversal cache's {key} ({rm.get(key)}) isn't the feature cache's ({m.get(key)})")
    keys = ["ticker", "date"]
    if already := [c for c in COLUMNS if c in features.columns]:
        raise ValueError(f"the feature cache already holds {already}: join the reversal cache to one without them")
    if not features[keys].reset_index(drop=True).equals(rev[keys].reset_index(drop=True)):
        raise ValueError(f"the reversal cache's rows ({len(rev)}) aren't the feature cache's ({len(features)})")
    out = pd.concat([features.reset_index(drop=True), rev[list(COLUMNS)].reset_index(drop=True)], axis=1)
    out.attrs["manifest"] = m
    out.attrs["reversal_manifest"] = rm
    return out


# ---------------------------------------------------------------- the sides

def rule_picks(every: pd.DataFrame, k: int = K) -> pd.DataFrame:
    """Each date's `k` pool rows (`trading.pickable`, which carries the
    features) with the lowest `RULE_COLUMN` (a row without it is left out)."""
    scored = every.dropna(subset=[RULE_COLUMN])
    return top_k(scored.assign(score=-scored[RULE_COLUMN]), "score", k)[["date", "ticker", "hit", "ret", "atr_pct"]]


def cell_sides(frame: pd.DataFrame, new: pd.DataFrame, frozen: pd.DataFrame, cell: BarrierCell,
               sc: trading.Scorecard, k: int = K) -> tuple[dict[str, pd.DataFrame], dict[str, pd.Series]]:
    """Every side's top-`k` picks for one cell (the market: every pool row)
    and its per-date basket net of its cost (none for the market). `new` is
    the refit's seed-averaged predictions, `frozen` `frozen_predictions`;
    both ranked by EV in ATRs on `sc`'s folds. Refuses a pool that differs
    between the two: they would be judged on different days."""
    every = trading.pickable(frame, new)
    old_every = trading.pickable(frame, frozen[frozen["model"] == "model"])
    keys = ["ticker", "date"]
    if not every[keys].sort_values(keys).reset_index(drop=True).equals(
            old_every[keys].sort_values(keys).reset_index(drop=True)):
        raise ValueError(f"H{cell.horizon} {cell.upper:g}/{cell.lower:g}: the new and the frozen predictions' "
                         f"pools differ ({len(every)} vs {len(old_every)} rows)")
    ranked = replace(sc, rank="ev_atr")
    old = trading.cell_picks(ranked, cell, frozen, frame, k)
    mine = trading.cell_picks(ranked, cell, pd.concat([new.assign(model="model"),
                                                       frozen[frozen["model"] == sc.reference]]), frame, k)
    picked = {"new": mine["model"], "frozen": old["model"], "b4": old["reference"],
              "rule": rule_picks(every, k), "market": every[["date", "ticker", "hit", "ret", "atr_pct"]]}
    return picked, {s: trading.basket(p, 0 if s == "market" else COST_BPS) for s, p in picked.items()}


def repeat_share(picks: pd.DataFrame) -> float:
    """The mean share of a date's picks that were also picked on the date
    before (over the dates the side traded): how much of the basket a held
    portfolio would keep. Low means more trading than the scorecard's
    one-round-trip-per-pick already charges."""
    dates = pd.DatetimeIndex(sorted(picks["date"].unique()))
    prev = dict(zip(dates[1:], dates[:-1]))
    named = set(zip(picks["ticker"], picks["date"]))
    p = picks[picks["date"].isin(prev)]
    kept = [(t, prev[d]) in named for t, d in zip(p["ticker"], p["date"])]
    return float(pd.Series(kept, index=p.index).groupby(p["date"]).mean().mean()) if len(p) else np.nan


def cell_readout(picked: dict[str, pd.DataFrame], baskets: dict[str, pd.Series], horizon: int,
                 n_boot: int = CELL_N_BOOT) -> tuple[dict, dict]:
    """One cell's descriptive readout: each pair's per-date difference (net)
    with its date-block CI, each trading side's trade statistics at
    `COSTS_BPS`, mean ATR / close, beta and repeat share, and the new picks'
    overlap with the frozen ones. Returns the readout and the bootstraps."""
    n_years = baskets["market"].index.nunique() / trading.TRADING_DAYS
    gross_market = baskets["market"]
    boots, out = {}, {"pairs": {}, "sides": {}}
    for a, b in PAIRS:
        boots[f"{a}_vs_{b}"] = r = per_date_diff(baskets[a], baskets[b].reindex(baskets[a].index), horizon, True,
                                                 n_boot, CI)
        out["pairs"][f"{a}_vs_{b}"] = r.summary()
    for s in (*TRADERS, "market"):
        t = picked[s]
        out["sides"][s] = {"costs": {c: trading.trade_stats(t, c, n_years) for c in COSTS_BPS},
                           "atr_pct": float(t["atr_pct"].mean()),
                           "beta": beta(trading.basket(t), gross_market),
                           "repeat_share": repeat_share(t) if s != "market" else np.nan}
    out["overlap_new_frozen"] = overlap(picked["new"], picked["frozen"])
    out["overlap_rule_new"] = overlap(picked["rule"], picked["new"])
    return out, boots


# ---------------------------------------------------------------- trials

def scorecard() -> trading.Scorecard:
    """The run's settings as a `trading.Scorecard`: the dev folds, the new
    column set and B4's, for the trial spec, the checks and the picks' folds."""
    return trading.Scorecard(experiment_id=EXPERIMENT_ID, model_columns=MODEL_COLUMNS, reference="B4",
                             reference_columns=B4_COLUMNS, seeds=SEEDS, ks=(K,), ci=CI, band=BAND, rank="ev_atr")


def trial_spec(sc: trading.Scorecard, cell: BarrierCell, features: pd.DataFrame, labels: pd.DataFrame) -> dict:
    spec = trading.trial_spec(sc, cell, features, labels)
    spec["feature_groups"].update({"new_columns": list(COLUMNS), "rule": f"lowest {RULE_COLUMN}",
                                   "compared_with": list(FROZEN_IDS)})
    spec["fold_scheme"].update({"costs_bps": list(COSTS_BPS)})
    spec["universe"]["reversal_built"] = features.attrs.get("reversal_manifest", {}).get("created")
    return spec


def trial_cells(trials: pd.DataFrame | None, horizon: int) -> dict[tuple[float, float], str]:
    """(upper, lower) -> the first `ok` trial of `EXPERIMENT_ID` at `horizon`."""
    if trials is None:
        return {}
    mine = trials[(trials["experiment_id"] == EXPERIMENT_ID) & (trials["status"] == trial_log.OK)]
    out = {}
    for _, t in mine.sort_values("date").iterrows():
        c = json.loads(t["cells"])[0]
        if c["horizon"] == horizon:
            out.setdefault((c["upper"], c["lower"]), t["trial_id"])
    return out


def run_horizon(horizon: int, features: pd.DataFrame, labels_dir: Path, frozen_root: Path,
                trials_path=trial_log.TRIALS_PATH, artifacts_root=trial_log.ARTIFACTS_ROOT,
                sc: trading.Scorecard | None = None) -> list[dict]:
    """Every cell of one horizon not yet logged `ok`: the new column set
    fitted, every side scored, one trial per cell, predictions and the
    per-cell bootstraps archived. A cell already logged is skipped (a resumed
    run doesn't refit it). `features` is `join_reversal`'s; `sc` (default
    `scorecard()`) is for tests."""
    sc = sc or scorecard()
    check_features(sc, features)
    missing = [c for c in (*sc.model_columns, *sc.reference_columns, RULE_COLUMN) if c not in features.columns]
    if missing:
        raise ValueError(f"the feature cache lacks {missing}")
    trials = trial_log.read_existing(trials_path)
    trial_log.check_environment(trials, EXPERIMENT_ID)
    done = trial_cells(trials, horizon)
    folds = walk_forward_folds(sc.test_years, sc.first_train_start)
    results = []
    for cell in sc.cells(horizon):
        if (cell.upper, cell.lower) in done:
            continue
        labels = trading.read_labels(sc, labels_dir, horizon, cell)
        frame = cell_frame(features, labels)
        unlabelled = check_labels(sc, features, frame)
        frozen = frozen_predictions(trial_log.read_trials(trials_path), cell, frozen_root, features, labels)
        with trial_log.trial(EXPERIMENT_ID, trial_spec(sc, cell, features, labels), trials_path, artifacts_root) as t:
            new = seed_mean(oos_predictions(frame, sc.model_columns, folds, sc.seeds, sc.config))
            picked, baskets = cell_sides(frame, new, frozen, cell, sc)
            metrics, boots = cell_readout(picked, baskets, horizon)
            metrics.update(unlabelled_share=unlabelled)
            for name, b in boots.items():
                archive_draws(b, t.dir, name)
            new.assign(model="new").to_parquet(t.dir / "predictions.parquet", index=False)
            t.record(metrics, n_dates=metrics["pairs"]["new_vs_market"]["n_dates"],
                     outcome=outcome(metrics, cell))
        results.append({"trial_id": t.trial_id, "cell": cell, **metrics})
    return results


def outcome(metrics: dict, cell: BarrierCell) -> str:
    p = metrics["pairs"]
    f = lambda r: f"{r['point_estimate']:+.2%} [{r['ci_low']:+.2%}, {r['ci_high']:+.2%}]"  # noqa: E731
    return (f"Track A, no verdict. H{cell.horizon} {cell.upper:g}/{cell.lower:g}, top-{K} by EV in ATRs, "
            f"net {COST_BPS} bps: new - market {f(p['new_vs_market'])}, new - frozen {f(p['new_vs_frozen'])}, "
            f"rule - market {f(p['rule_vs_market'])} ({CI:.0%} CI).")


# ---------------------------------------------------------------- pooled

def close(features: pd.DataFrame, labels_dir: Path, frozen_root: Path, horizons: tuple[int, ...] = (21, 63),
          trials_path=trial_log.TRIALS_PATH, artifacts_root=trial_log.ARTIFACTS_ROOT,
          n_boot: int = POOLED_N_BOOT, sc: trading.Scorecard | None = None) -> dict:
    """Per horizon, every pair pooled over the cells (`trading.pooled_readout`:
    a date counts once every cell has it), its CI, by year and cell; the
    sides' mean ATR / close, beta, repeat share and trades per year over the
    cells; and `carry_forward`. Read-only. A horizon missing a cell is
    reported as such, not pooled."""
    sc = sc or scorecard()
    check_features(sc, features)
    trials = trial_log.read_trials(trials_path)
    out = {}
    for h in horizons:
        ids = trial_cells(trials, h)
        cells = sc.cells(h)
        missing = [(c.upper, c.lower) for c in cells if (c.upper, c.lower) not in ids]
        if missing:
            out[h] = {"missing_cells": missing}
            continue
        baskets, readouts = {}, {}
        for c in cells:
            labels = trading.read_labels(sc, labels_dir, h, c)
            frame = cell_frame(features, labels)
            preds = pd.read_parquet(Path(artifacts_root) / ids[(c.upper, c.lower)] / "predictions.parquet")
            frozen = frozen_predictions(trials, c, frozen_root, features, labels)
            picked, baskets[(c.upper, c.lower)] = cell_sides(frame, preds.drop(columns="model"), frozen, c, sc)
            readouts[(c.upper, c.lower)], _ = cell_readout(picked, baskets[(c.upper, c.lower)], h, n_boot=1)
        pairs = {}
        for a, b in PAIRS:
            _, r = trading.pooled_readout(baskets, a, b, h, sc, n_boot)
            r = {k: v for k, v in r.items() if k != "verdict"}   # Track A: no verdict
            r["years_positive"] = trading.years_positive(r)
            pairs[f"{a}_vs_{b}"] = r
        mean = lambda f: float(np.mean([f(r) for r in readouts.values()]))  # noqa: E731
        sides = {s: {m: mean(lambda r: r["sides"][s][m]) for m in ("atr_pct", "beta", "repeat_share")}
                 for s in (*TRADERS, "market")}
        for s in TRADERS:
            sides[s]["trades_per_year"] = mean(lambda r: r["sides"][s]["costs"][COST_BPS]["trades_per_year"])
            sides[s]["expectancy"] = {c: mean(lambda r: r["sides"][s]["costs"][c]["expectancy"]) for c in COSTS_BPS}
        out[h] = {"pairs": pairs, "sides": sides,
                  "overlap_new_frozen": mean(lambda r: r["overlap_new_frozen"]),
                  "overlap_rule_new": mean(lambda r: r["overlap_rule_new"]),
                  "trial_ids": {f"{u:g}/{d:g}": t for (u, d), t in ids.items()}}
    return {"experiment_id": EXPERIMENT_ID, "k": K, "cost_bps": COST_BPS, "ci": CI, "n_boot": n_boot,
            "horizons": out, "carry_forward": carry_forward(out)}


def carry_forward(horizons: dict) -> dict:
    """The rule fixed before the run (Track A: it decides only whether the
    reversal columns are worth a registration). At one horizon or more, new -
    frozen is at least +`BAND`, positive in at least `MIN_YEARS_POSITIVE`
    test years, with the new picks' beta at most the frozen picks' +
    `MAX_BETA_GAP` and their ATR / close at most the frozen picks' x
    `MAX_ATR_RATIO` (a gain bought with beta or volatility doesn't count);
    and at no horizon does that CI sit wholly below zero."""
    full = {h: r for h, r in horizons.items() if "pairs" in r}
    if len(full) < len(horizons):
        return {"met": False, "why": "a horizon is missing a cell"}
    per = {}
    for h, r in full.items():
        d, s = r["pairs"]["new_vs_frozen"], r["sides"]
        per[h] = {"at_least_band": d["point_estimate"] >= BAND,
                  "years_positive": d["years_positive"] >= MIN_YEARS_POSITIVE,
                  "beta_not_higher": s["new"]["beta"] <= s["frozen"]["beta"] + MAX_BETA_GAP,
                  "atr_not_higher": s["new"]["atr_pct"] <= s["frozen"]["atr_pct"] * MAX_ATR_RATIO,
                  "ci_wholly_below_zero": d["ci_high"] < 0}
    met = (any(p["at_least_band"] and p["years_positive"] and p["beta_not_higher"] and p["atr_not_higher"]
               for p in per.values())
           and not any(p["ci_wholly_below_zero"] for p in per.values()))
    return {"met": bool(met), "by_horizon": per}
