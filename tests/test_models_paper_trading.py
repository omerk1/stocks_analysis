"""src/models/paper_trading.py: the stored fit scores as forward scoring
would; a year is fitted once; a date is recorded once, late ones flagged."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from src.models import dataset, forward, paper_trading as pt, trading
from src.models.ablation import LABEL_COLS
from src.models.learners import BoostedModel, fit_calibrated
from src.models.splits import walk_forward_folds
from tests.test_models_forward import SC, _frame


def _caches():
    frame = _frame()
    features = frame.drop(columns=LABEL_COLS)
    features.attrs["manifest"] = {"universe": {"indices": ["sp500"], "forward": {}}, "start": "2015-01-02",
                                  "end": str(frame["date"].max().date()), "created": "f",
                                  "disputes": dataset.disputes_fingerprint()}
    labels = frame[["ticker", "date", *LABEL_COLS]].copy()
    labels.attrs["manifest"] = {"created": "l", "data_end": str(frame["date"].max().date())}
    return frame, features, labels


def _sc():
    return replace(SC, experiment_id="PT", first_train_start="2015-01-02")


def _stub_labels(monkeypatch, labels, end=None):
    monkeypatch.setattr(pt, "read_labels", lambda sc, d, h, cell: labels)
    monkeypatch.setattr(pt, "labels_end", lambda sc, d: end or labels.attrs["manifest"]["data_end"])


def test_a_year_isnt_fitted_on_labels_ending_before_the_features(tmp_path, monkeypatch):
    _, features, labels = _caches()
    _stub_labels(monkeypatch, labels, end="2020-06-30")
    with pytest.raises(ValueError, match="same --end"):
        pt.fit_year(_sc(), features, tmp_path, 2020, tmp_path)
    assert not (pt.year_dir(tmp_path, "PT", 2020) / "manifest.json").exists()


def test_the_stored_fit_scores_as_forward_scoring_does():
    frame = _frame()
    [cell] = SC.cells(21)
    [fold] = walk_forward_folds((2020,), SC.first_train_start)
    fitted = {"fits": [fit_calibrated(frame, fold, lambda: BoostedModel(list(SC.model_columns), SC.config, s))
                       for s in SC.seeds],
              "neither_atr": trading.neither_atr_returns(frame, [fold])[2020]}
    day = pd.Timestamp(sorted(frame.loc[frame["date"].dt.year == 2020, "date"].unique())[50])
    pd.testing.assert_frame_equal(pt.score_cell(SC, frame, cell, day, fitted), forward.score_cell(SC, frame, cell, day))


def test_fit_once_score_and_record_once(tmp_path, monkeypatch):
    frame, features, labels = _caches()
    _stub_labels(monkeypatch, labels)
    sc, store, picks_dir = _sc(), tmp_path / "store", tmp_path / "picks"
    pt.fit_year(sc, features, tmp_path, 2020, store)
    with pytest.raises(FileExistsError, match="once a year"):
        pt.fit_year(sc, features, tmp_path, 2020, store)

    days = [pd.Timestamp(d) for d in sorted(frame.loc[frame["date"].dt.year == 2020, "date"].unique())[:3]]
    picks = pt.score_dates(sc, features, tmp_path, days, store)
    assert set(picks) == set(days) and all(len(p) == sc.verdict_k for p in picks.values())

    # scored a week after the third day's weekend: that one (and every other) is late
    now = pt.deadline(days[-1]) + pd.Timedelta(days=7)
    log = pt.record(picks, sc, picks_dir, store, features, "2021-12-31", now=now)
    assert list(log["late"]) == [True] * 3 and pt.recorded(picks_dir, "PT") == set(days)
    saved = pd.read_csv(picks_dir / "PT" / log["file"].iloc[0])
    assert list(saved["ticker"]) == list(picks[days[0]]["ticker"])
    with pytest.raises(FileExistsError, match="never rewritten"):
        pt.record({days[0]: picks[days[0]]}, sc, picks_dir, store, features, "2021-12-31")


def test_a_year_fitted_for_other_columns_is_refused(tmp_path, monkeypatch):
    frame, features, labels = _caches()
    _stub_labels(monkeypatch, labels)
    pt.fit_year(_sc(), features, tmp_path, 2020, tmp_path)
    other = replace(_sc(), model_columns=_sc().model_columns[:-1])
    with pytest.raises(ValueError, match="other columns"):
        pt.read_year(other, 2020, tmp_path)
    with pytest.raises(FileNotFoundError):
        pt.read_year(_sc(), 2021, tmp_path)


def test_the_deadline_is_the_end_of_the_weekend_after_the_week():
    assert pt.deadline(pd.Timestamp("2026-11-20")) == pd.Timestamp("2026-11-22 23:59:59", tz="UTC")   # a Friday
    assert pt.deadline(pd.Timestamp("2026-11-23")) == pd.Timestamp("2026-11-29 23:59:59", tz="UTC")   # a Monday


def test_only_a_forward_cache_with_every_column():
    _, features, _ = _caches()
    pt.check_cache(_sc(), features)
    dev = features.copy()
    dev.attrs["manifest"] = {**features.attrs["manifest"], "universe": {"indices": ["sp500"]}}
    with pytest.raises(ValueError, match="--forward"):
        pt.check_cache(_sc(), dev)
    with pytest.raises(ValueError, match="lacks"):
        pt.check_cache(_sc(), features.drop(columns=[_sc().model_columns[0]]))


def test_paper_trading_is_the_registered_model():
    sc = pt.scorecard()
    ht1 = trading.PREREGISTERED["HT1"]
    assert sc.data_end is None and (sc.model_columns, sc.seeds, sc.rank, sc.verdict_k, sc.config) == (
        ht1.model_columns, ht1.seeds, ht1.rank, ht1.verdict_k, ht1.config)
    assert np.isclose(sc.verdict_cost_bps, 10)
