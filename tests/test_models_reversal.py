import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from src.models import reversal, trading, trial_log
from src.models.features import registry
from src.models.features import reversal as F
from src.models.features.market import PanelContext
from tests.test_models_excess_target import FAST, SMALL, _frozen_runs, _synthetic


# ---------------------------------------------------------------- the columns

def _bars(closes: dict[str, list[float]]) -> pd.DataFrame:
    dates = pd.bdate_range("2020-01-01", periods=len(next(iter(closes.values()))))
    return pd.concat([pd.DataFrame({"ticker": t, "date": dates, "close": c, "high": np.array(c) * 1.01,
                                    "low": np.array(c) * 0.99}) for t, c in closes.items()], ignore_index=True)


def test_five_day_return_its_atr_units_and_the_sector_mean():
    n = 30
    bars = _bars({"A": list(np.linspace(100, 129, n)), "B": [50.0] * n, "C": list(np.linspace(80, 51, n)),
                  "SPY": [300.0] * n})
    sectors = pd.Series({"A": "Tech", "B": "Tech", "C": "Energy"})
    f = F.panel_features(bars, PanelContext(sectors=sectors)).set_index(["ticker", "date"])
    last = bars["date"].max()
    a = bars[bars["ticker"] == "A"].set_index("date")["close"]
    assert f.loc[("A", last), "mom_5_0"] == pytest.approx(a.iloc[-1] / a.iloc[-6] - 1, rel=1e-6)
    from src.foundation.market_common import indicators
    atr_pct = indicators.atr(bars[bars["ticker"] == "A"].set_index("date"), 14).iloc[-1] / a.iloc[-1]
    assert f.loc[("A", last), "ret_5_atr"] == pytest.approx(f.loc[("A", last), "mom_5_0"] / atr_pct, rel=1e-5)
    # A and B share a sector: each against their equal-weight mean; C is alone in its own
    mean = (f.loc[("A", last), "mom_5_0"] + 0.0) / 2
    assert f.loc[("A", last), "sector_rel_ret_5"] == pytest.approx(f.loc[("A", last), "mom_5_0"] - mean, rel=1e-5)
    assert f.loc[("C", last), "sector_rel_ret_5"] == pytest.approx(0.0, abs=1e-7)
    # the benchmark isn't a stock
    assert f.loc["SPY"][list(F.COLUMNS)].isna().all().all()


def test_one_ticker_alone_gets_the_same_values_as_in_a_panel():
    n = 30
    bars = _bars({"A": list(np.linspace(100, 129, n)), "B": list(np.linspace(60, 70, n))})
    both = F.panel_features(bars, PanelContext()).query("ticker == 'A'").reset_index(drop=True)
    alone = F.panel_features(bars[bars["ticker"] == "A"], PanelContext()).reset_index(drop=True)
    pd.testing.assert_series_equal(alone["ret_5_atr"], both["ret_5_atr"])


def test_undefined_during_warmup_and_off_membership():
    n = 30
    bars = _bars({"A": list(np.linspace(100, 129, n)), "B": list(np.linspace(60, 70, n))})
    dates = sorted(bars["date"].unique())
    membership = bars.loc[(bars["ticker"] == "A") | (bars["date"] >= dates[20]), ["ticker", "date"]]
    f = F.panel_features(bars, PanelContext(membership=membership, sectors=pd.Series({"A": "X", "B": "X"})))
    a = f[f["ticker"] == "A"].reset_index(drop=True)
    assert a["mom_5_0"].iloc[:5].isna().all() and a["mom_5_0"].iloc[5:].notna().all()
    assert a["ret_5_atr"].iloc[:14].isna().all() and a["ret_5_atr"].iloc[14:].notna().all()
    b = f[f["ticker"] == "B"].reset_index(drop=True)
    # B before it joins: its own columns, no sector-relative value, and not in A's sector mean
    assert b["sector_rel_ret_5"].iloc[:20].isna().all() and b["mom_5_0"].iloc[5:20].notna().all()
    assert a["sector_rel_ret_5"].iloc[5:20].tolist() == pytest.approx([0.0] * 15, abs=1e-7)


def test_registered_as_one_weak_group():
    specs = registry.model_specs("reversal")
    assert [s.name for s in specs] == list(F.COLUMNS) and all(s.prior == "weak" for s in specs)
    assert tuple(registry.model_input(s) for s in specs) == reversal.COLUMNS
    registry.check_columns(list(reversal.MODEL_COLUMNS))


# ---------------------------------------------------------------- the round

def _with_reversal(features):
    rng = np.random.default_rng(5)
    out = features.copy()
    for c in reversal.COLUMNS:
        out[c] = rng.normal(size=len(out)).astype("float32")
    out.attrs = features.attrs
    return out


SC = replace(reversal.scorecard(), model_columns=trading.FULL_COLUMNS + reversal.COLUMNS, horizons=(21,),
             grid=SMALL.grid, test_years=SMALL.test_years, first_train_start=SMALL.first_train_start,
             eras=SMALL.eras, config=FAST)


def test_it_finds_a_planted_edge_against_the_frozen_runs_and_logs_one_trial_a_cell(tmp_path, monkeypatch):
    features, labels = _synthetic()
    trials, art = _frozen_runs(features, labels, tmp_path, monkeypatch)
    features = _with_reversal(features)

    [r] = reversal.run_horizon(21, features, tmp_path, art, trials, art, sc=SC)
    assert reversal.run_horizon(21, features, tmp_path, art, trials, art, sc=SC) == []

    logged = trial_log.read_trials(trials)
    mine = logged[logged["experiment_id"] == reversal.EXPERIMENT_ID]
    assert list(mine["status"]) == ["ok"] and mine.iloc[0]["outcome"].startswith("Track A, no verdict")
    assert json.loads(mine.iloc[0]["feature_groups"])["new_columns"] == list(reversal.COLUMNS)
    assert r["pairs"]["new_vs_market"]["ci_low"] > 0
    # the rule ranks on noise here: nothing to find
    rule = r["pairs"]["rule_vs_market"]
    assert abs(rule["point_estimate"] + reversal.COST_BPS / 1e4) < 2.6 * rule["boot_std"]

    out = reversal.close(features, tmp_path, art, (21,), trials, art, n_boot=200, sc=SC)
    pooled = out["horizons"][21]["pairs"]
    assert pooled["new_vs_market"]["point_estimate"] == pytest.approx(r["pairs"]["new_vs_market"]["point_estimate"])
    assert "verdict" not in pooled["new_vs_market"]
    sides = out["horizons"][21]["sides"]
    assert set(sides) == {*reversal.TRADERS, "market"} and sides["market"]["beta"] == pytest.approx(1.0)
    assert 0 <= sides["new"]["repeat_share"] <= 1
    assert isinstance(out["carry_forward"]["met"], bool)


def test_the_rule_buys_the_lowest_and_the_sides_refuse_pools_that_differ(tmp_path, monkeypatch):
    features, labels = _synthetic()
    trials, art = _frozen_runs(features, labels, tmp_path, monkeypatch)
    features = _with_reversal(features)
    cell = SMALL.cells(21)[0]
    frozen = reversal.frozen_predictions(trial_log.read_trials(trials), cell, art, features, labels)
    frame = reversal.cell_frame(features, labels)
    new = frozen[frozen["model"] == "model"].drop(columns="model")
    picked, _ = reversal.cell_sides(frame, new, frozen, cell, SC)
    # the same predictions as the frozen ones pick the same names
    assert reversal.overlap(picked["new"], picked["frozen"]) == pytest.approx(1.0)
    day = picked["rule"]["date"].iloc[0]
    pool = frame[frame["date"] == day].dropna(subset=["ret", "atr", "close_t"])
    assert set(picked["rule"].loc[picked["rule"]["date"] == day, "ticker"]) == set(
        pool.nsmallest(reversal.K, reversal.RULE_COLUMN)["ticker"])
    with pytest.raises(ValueError, match="pools differ"):
        reversal.cell_sides(frame, new.iloc[1:], frozen, cell, SC)


def test_repeat_share():
    d = pd.bdate_range("2020-01-01", periods=3)
    picks = pd.DataFrame({"date": [d[0], d[0], d[1], d[1], d[2], d[2]], "ticker": list("ABACDE")})
    assert reversal.repeat_share(picks) == pytest.approx((0.5 + 0.0) / 2)


def test_join_refuses_another_cache(tmp_path):
    keys = pd.DataFrame({"ticker": ["A", "A"], "date": pd.to_datetime(["2020-01-02", "2020-01-03"])})
    manifest = {"universe": {"indices": ["sp500"]}, "start": "2020-01-02", "end": "2020-01-03",
                "disputes": "d", "open_holdout": False, "created": "base"}
    base = keys.assign(x=1.0)
    base.attrs["manifest"] = manifest
    rev = keys.assign(**{c: 0.5 for c in ("mom_5_0", "mom_5_0_rank", "ret_5_atr", "sector_rel_ret_5")})
    rev.to_parquet(tmp_path / "model_features.parquet", index=False)
    (tmp_path / "model_features.json").write_text(json.dumps({**manifest, "created": "rev"}))
    out = reversal.join_reversal(base, tmp_path)
    assert list(out.columns) == ["ticker", "date", "x", *reversal.COLUMNS]
    assert out.attrs["manifest"]["created"] == "base" and out.attrs["reversal_manifest"]["created"] == "rev"
    with pytest.raises(ValueError, match="already holds"):
        reversal.join_reversal(out, tmp_path)
    with pytest.raises(ValueError, match="rows"):
        reversal.join_reversal(base.iloc[:1].copy().__finalize__(base), tmp_path)
    (tmp_path / "model_features.json").write_text(json.dumps({**manifest, "end": "2021-12-31"}))
    with pytest.raises(ValueError, match="end"):
        reversal.join_reversal(base, tmp_path)


def _pooled(new_frozen, beta_new, beta_frozen, atr_new=0.02, atr_frozen=0.02, years=5, ci_high=0.01):
    pair = {"point_estimate": new_frozen, "years_positive": years, "ci_high": ci_high}
    return {"pairs": {"new_vs_frozen": pair},
            "sides": {"new": {"beta": beta_new, "atr_pct": atr_new}, "frozen": {"beta": beta_frozen, "atr_pct": atr_frozen}}}


def test_carry_forward_needs_the_gain_the_years_and_no_more_beta_or_volatility():
    ok = _pooled(0.0012, 0.94, 0.90, 0.0215, 0.02)   # within the beta gap and the ATR ratio
    assert reversal.carry_forward({21: ok, 63: _pooled(-0.0005, 1.0, 1.0)})["met"]
    assert not reversal.carry_forward({21: _pooled(0.0009, 0.9, 0.9)})["met"]            # under the band
    assert not reversal.carry_forward({21: _pooled(0.0012, 0.9, 0.9, years=4)})["met"]   # too few years
    assert not reversal.carry_forward({21: _pooled(0.0012, 0.96, 0.90)})["met"]          # more beta
    assert not reversal.carry_forward({21: _pooled(0.0012, 0.9, 0.9, 0.0225, 0.02)})["met"]  # more volatile
    assert not reversal.carry_forward({21: ok, 63: _pooled(-0.004, 1.0, 1.0, ci_high=-0.001)})["met"]
    assert not reversal.carry_forward({21: ok, 63: {"missing_cells": [(2.0, 1.0)]}})["met"]


def test_the_default_run_is_the_frozen_columns_plus_three_on_the_dev_window():
    sc = reversal.scorecard()
    assert sc.model_columns == trading.PREREGISTERED["HT1"].model_columns + reversal.COLUMNS
    assert sc.seeds == (0, 1, 2) and sc.rank == "ev_atr" and max(sc.test_years) == 2021 and not sc.open_holdout
