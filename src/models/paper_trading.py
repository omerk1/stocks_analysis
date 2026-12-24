"""Paper trading the frozen model forward (`docs/modeling/PREREGISTRATION.md`
HT1, "Paper trading after the test"): each year's models fitted once, every
new decision date scored with them, and the picks recorded before outcomes.

- **Refits once a year** (`fit_year`). Picks dated in year Y come from the
  models trained on everything through Y - 1 (`walk_forward_folds((Y,))`:
  purged, isotonic-calibrated on inner folds), one per cell and seed, as
  `forward.score_cell` fits them. They are saved under the store with a
  manifest (columns, cells, seeds, training window, the caches they were fit
  on, the git SHA) and never refitted: a later week's cache, rebuilt after a
  bars refresh, scores with the same models.
- **Scoring** (`score_dates`): every eligible row of a date, seeds'
  calibrated probabilities averaged, ranked by EV in ATRs with the training
  window's "neither" return, top `verdict_k` per cell -- `forward.score_cell`
  with the fit taken from the store.
- **Recording** (`record`): one file per decision date under the tracked
  picks folder, plus a row in its log (when it was scored, the deadline, late
  or not, the git SHA, the models' fit, the caches' ends). The first file for
  a date is the record: never written over. A date scored after its deadline
  -- the end of the weekend after its week, the registered "by the end of the
  following weekend" -- is recorded and flagged late, not dropped.

Outcomes are never written here: they are joined later from bars.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import asdict, replace
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.models import dataset, forward_universe
from src.models.ablation import P_COLS, cell_frame
from src.models.forward import PICK_COLUMNS
from src.models.labels.barriers import BarrierCell
from src.models.learners import BoostedModel, fit_calibrated
from src.models.metrics import top_k
from src.models.splits import walk_forward_folds
from src.models.trading import PREREGISTERED, Scorecard, ev_atr_score, neither_atr_returns, read_labels

EXPERIMENT_ID = "HT1"
STORE = Path("data/models/paper_trading")             # fitted models (not tracked: large, rebuildable)
PICKS = Path("docs/modeling/paper_trading")             # the record (tracked, committed weekly)
LOG_COLUMNS = ["date", "scored_at", "deadline", "late", "git_sha", "model_year", "models_fitted_at",
               "features_end", "labels_end", "n_picks", "file"]


def scorecard(experiment_id: str = EXPERIMENT_ID) -> Scorecard:
    """The registered scorecard as paper trading reads it: the same model,
    cells, seeds and ranking, its caches ending at a forward week's end
    instead of the test's data end (checked by `check_cache`, not by the
    test's own `data_end`)."""
    return replace(PREREGISTERED[experiment_id], data_end=None)


def check_cache(sc: Scorecard, features: pd.DataFrame) -> None:
    """A forward feature cache (`build-features --forward`) for `sc`'s
    universe and disputes list, starting by its first training day, with
    every model column."""
    m = features.attrs.get("manifest", {})
    universe = m.get("universe", {})
    problems = []
    if "forward" not in universe:
        problems.append("not built with --forward")
    if list(universe.get("indices", [])) != list(sc.indices):
        problems.append(f"indices {universe.get('indices')} != {list(sc.indices)}")
    if m.get("disputes") != dataset.disputes_fingerprint():
        problems.append("built with another price_disputes list")
    if pd.Timestamp(m.get("start", "2100-01-01")) > pd.Timestamp(sc.first_train_start):
        problems.append(f"starts {m.get('start')}, after the first training day {sc.first_train_start}")
    missing = [c for c in sc.model_columns if c not in features.columns]
    if missing:
        problems.append(f"lacks {missing}")
    if problems:
        raise ValueError("feature cache doesn't fit paper trading: " + "; ".join(problems))


def _git_sha() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _cell_name(cell: BarrierCell) -> str:
    return f"h{cell.horizon}_{cell.upper:g}_{cell.lower:g}"


def year_dir(store: Path, experiment_id: str, year: int) -> Path:
    return Path(store) / experiment_id / str(year)


def _caches(features: pd.DataFrame, labels: pd.DataFrame) -> dict:
    fm, lm = features.attrs.get("manifest", {}), labels.attrs.get("manifest", {})
    return {"features_created": fm.get("created"), "features_end": fm.get("end"),
            "labels_created": lm.get("created"), "labels_end": lm.get("data_end")}


# ---------------------------------------------------------------- fitting

def fit_year(sc: Scorecard, features: pd.DataFrame, labels_dir: Path, year: int, store: Path = STORE) -> Path:
    """Fit and save every cell's model and calibrator per seed for picks
    dated in `year`, and each cell's training-window "neither" return in
    ATRs. Refuses a year already fitted (once a year), and a cache that
    doesn't hold the whole training window."""
    out = year_dir(store, sc.experiment_id, year)
    if (out / "manifest.json").exists():
        raise FileExistsError(f"{out} is already fitted: the models are refitted once a year, never again")
    check_cache(sc, features)
    [fold] = walk_forward_folds((year,), sc.first_train_start)
    end = features.attrs["manifest"]["end"]
    if pd.Timestamp(end) < fold.test_start:
        raise ValueError(f"the feature cache ends {end}, before {year}: its training "
                         f"window (to {fold.train_end.date()}) isn't complete")
    if labels_end(sc, labels_dir) != end:
        # a stale label cache would leave the training window's last labels unresolved, for good
        raise ValueError(f"the label caches end {labels_end(sc, labels_dir)}, the feature cache {end}: "
                         "build both to the same --end")
    out.mkdir(parents=True, exist_ok=True)
    cells, caches = {}, None
    for h in sc.horizons:
        for cell in sc.cells(h):
            labels = read_labels(sc, labels_dir, h, cell)
            caches = caches or _caches(features, labels)
            frame = cell_frame(features, labels)
            neither_atr = neither_atr_returns(frame, [fold])[year]
            if not np.isfinite(neither_atr):
                raise ValueError(f"{_cell_name(cell)}: the training window's 'neither' return isn't finite")
            fits = []
            for seed in sc.seeds:
                fits.append(fit_calibrated(frame, fold, lambda: BoostedModel(list(sc.model_columns), sc.config, seed)))
            joblib.dump({"fits": fits, "neither_atr": neither_atr}, out / f"{_cell_name(cell)}.joblib")
            cells[_cell_name(cell)] = {"horizon": h, "upper": cell.upper, "lower": cell.lower,
                                       "neither_atr": neither_atr}
            print(f"  fitted {sc.experiment_id} {year} {_cell_name(cell)}", flush=True)
    manifest = {"experiment_id": sc.experiment_id, "year": year, "train_start": str(fold.train_start.date()),
                "train_end": str(fold.train_end.date()), "model_columns": list(sc.model_columns),
                "seeds": list(sc.seeds), "config": asdict(sc.config), "rank": sc.rank, "cells": cells,
                **(caches or {}),
                "git_sha": _git_sha(), "fitted_at": pd.Timestamp.now("UTC").isoformat()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))     # last: marks the year fitted
    return out


def read_year(sc: Scorecard, year: int, store: Path = STORE) -> dict:
    """The year's manifest, refused unless it was fitted for this scorecard's
    columns, seeds and cells."""
    path = year_dir(store, sc.experiment_id, year) / "manifest.json"
    if not path.exists():
        raise FileNotFoundError(f"no {sc.experiment_id} models for {year} under {store}: run fit-paper-models first")
    m = json.loads(path.read_text())
    want = {_cell_name(c) for h in sc.horizons for c in sc.cells(h)}
    [fold] = walk_forward_folds((year,), sc.first_train_start)
    if (m["model_columns"] != list(sc.model_columns) or m["seeds"] != list(sc.seeds) or set(m["cells"]) != want
            or m.get("config") != asdict(sc.config) or m.get("rank") != sc.rank
            or m["train_start"] != str(fold.train_start.date())):
        raise ValueError(f"{path} was fitted for other columns, seeds, cells or settings than {sc.experiment_id}'s")
    return m


# ---------------------------------------------------------------- scoring

def score_cell(sc: Scorecard, frame: pd.DataFrame, cell: BarrierCell, as_of: pd.Timestamp, fitted: dict,
               k: int | None = None) -> pd.DataFrame:
    """`forward.score_cell` with the fit from the store (`fitted`: the
    cell's saved fits and "neither" return)."""
    if sc.rank != "ev_atr":
        raise ValueError(f"forward scoring ranks by EV in ATR units, the registered tests' rank; got {sc.rank!r}")
    k = sc.verdict_k if k is None else k
    rows = frame[frame["date"] == as_of].dropna(subset=["atr", "close_t"])
    if rows.empty:
        raise ValueError(f"no row with a decision-time ATR and close on {as_of.date()}")
    p = sum(cal.transform(model.predict_proba(rows)) for model, cal in fitted["fits"]) / len(fitted["fits"])
    g = rows[["ticker", "date", "close_t", "atr"]].join(p[P_COLS])
    g["score"] = ev_atr_score(g, cell, fitted["neither_atr"])
    top = top_k(g, "score", k).reset_index(drop=True)
    return top.assign(horizon=cell.horizon, upper_atr=cell.upper_atr, lower_atr=cell.lower_atr,
                      rank=range(1, len(top) + 1), target_px=top["close_t"] + cell.upper_atr * top["atr"],
                      stop_px=top["close_t"] - cell.lower_atr * top["atr"])[PICK_COLUMNS]


def decision_dates(features: pd.DataFrame, after: pd.Timestamp | None = None) -> list[pd.Timestamp]:
    """The cache's forward decision dates: from `FORWARD_START`, after `after`."""
    d = pd.DatetimeIndex(features["date"].unique()).sort_values()
    d = d[d >= forward_universe.FORWARD_START]
    return list(d if after is None else d[d > after])


def score_dates(sc: Scorecard, features: pd.DataFrame, labels_dir: Path, dates: list[pd.Timestamp],
                store: Path = STORE) -> dict[pd.Timestamp, pd.DataFrame]:
    """Every cell's picks on each of `dates`, with the models fitted for its
    year. Each cell's labels are read once for all the dates."""
    check_cache(sc, features)
    out: dict[pd.Timestamp, list[pd.DataFrame]] = {d: [] for d in dates}
    for year in sorted({d.year for d in dates}):
        read_year(sc, year, store)
        days = [d for d in dates if d.year == year]
        for h in sc.horizons:
            for cell in sc.cells(h):
                frame = cell_frame(features, read_labels(sc, labels_dir, h, cell))
                fitted = joblib.load(year_dir(store, sc.experiment_id, year) / f"{_cell_name(cell)}.joblib")
                for d in days:
                    out[d].append(score_cell(sc, frame, cell, d, fitted))
    return {d: pd.concat(parts, ignore_index=True) for d, parts in out.items()}


# ---------------------------------------------------------------- recording

def deadline(day: pd.Timestamp) -> pd.Timestamp:
    """The end (UTC) of the Sunday after `day`'s week: the registered "by the
    end of the following weekend"."""
    sunday = pd.Timestamp(day).normalize() + pd.Timedelta(days=6 - pd.Timestamp(day).dayofweek)
    return (sunday + pd.Timedelta(days=1)).tz_localize("UTC") - pd.Timedelta(seconds=1)


def recorded(picks_dir: Path, experiment_id: str = EXPERIMENT_ID) -> set[pd.Timestamp]:
    log = Path(picks_dir) / experiment_id / "log.csv"
    return set(pd.to_datetime(pd.read_csv(log)["date"])) if log.exists() else set()


def record(picks: dict[pd.Timestamp, pd.DataFrame], sc: Scorecard, picks_dir: Path, store: Path,
           features: pd.DataFrame, labels_end: str | None, now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Write each date's picks file and log row; refuses a date already
    recorded (the first record stands). Returns the new log rows."""
    now = now or pd.Timestamp.now("UTC")
    base = Path(picks_dir) / sc.experiment_id
    base.mkdir(parents=True, exist_ok=True)
    done = recorded(picks_dir, sc.experiment_id)
    again = sorted(d.date() for d in picks if d in done)
    if again:
        raise FileExistsError(f"already recorded, never rewritten: {again}")
    rows, sha = [], _git_sha()
    for d in sorted(picks):
        name = f"{sc.experiment_id}_{d.date()}.csv"
        if (base / name).exists():
            raise FileExistsError(f"{base / name} exists without a log row: check it by hand")
        m = read_year(sc, d.year, store)
        # the registered picks file carries the git SHA and the fit's dates itself
        picks[d].assign(git_sha=sha, trained_from=m["train_start"], trained_through=m["train_end"]).to_csv(
            base / name, index=False)
        row = {"date": str(d.date()), "scored_at": now.isoformat(), "deadline": deadline(d).isoformat(),
               "late": bool(now > deadline(d)), "git_sha": sha, "model_year": d.year,
               "models_fitted_at": m["fitted_at"], "features_end": features.attrs["manifest"]["end"],
               "labels_end": labels_end, "n_picks": len(picks[d]), "file": name}
        # each date's log row right after its file: a failure on a later date leaves no orphan file
        log = base / "log.csv"
        pd.DataFrame([row], columns=LOG_COLUMNS).to_csv(log, mode="a", header=not log.exists(), index=False)
        rows.append(row)
    return pd.DataFrame(rows, columns=LOG_COLUMNS)


def labels_end(sc: Scorecard, labels_dir: Path) -> str | None:
    """The label caches' common bar end (refused if the horizons differ)."""
    ends = {json.loads(dataset.label_path(labels_dir, h).with_suffix(".json").read_text()).get("data_end")
            for h in sc.horizons}
    if len(ends) != 1:
        raise ValueError(f"the label caches end on different dates: {sorted(map(str, ends))}")
    return ends.pop()
