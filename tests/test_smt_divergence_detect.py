"""Tests for the SMT divergence detector: swing timing, pairing, the signal
stamp (never before every swing it uses is confirmed), a look-ahead
truncation test, and missing data staying missing."""

import sqlite3

import numpy as np
import pandas as pd
import pytest

from src.signals.smt_divergence import data as sd
from src.signals.smt_divergence.outcomes import event_forward_returns, wide_forward_returns
from src.signals.smt_divergence.detect import (
    SmtParams,
    _nearest_swing_index,
    detect_pairs,
    swing_mask,
    true_range_atr,
)

P = SmtParams(left=3, right=2, match_window=2, max_gap=60, low_window=20)


def _frame(*cols):
    idx = pd.bdate_range("2015-01-01", periods=len(cols[0]))
    return pd.DataFrame({f"c{i}": c for i, c in enumerate(cols)}, index=idx, dtype=float)


# A: two swing lows, the second lower (bars 5 and 12).
A_LOWS = [10, 9, 8, 7, 6, 5, 6, 7, 8, 7, 6, 5.5, 4, 5, 6, 7, 8, 9, 10, 11]
# B holds: second swing low higher (bars 5 and 12).
B_HOLD = [10, 9, 8, 7, 6, 5, 6, 7, 8, 7, 6, 5.8, 5.5, 6, 7, 8, 9, 10, 11, 12]
# B confirms: second swing low lower.
B_BREAK = [10, 9, 8, 7, 6, 5, 6, 7, 8, 7, 6, 5.0, 4.5, 6, 7, 8, 9, 10, 11, 12]


def test_swing_mask_marks_window_minimum():
    m = swing_mask(_frame(A_LOWS), P.left, P.right)["c0"]
    assert list(np.nonzero(m.to_numpy())[0]) == [5, 12]


def test_swing_mask_flat_bottom_marks_only_first_bar():
    lows = [9, 8, 7, 5, 5, 6, 7, 8, 9]
    m = swing_mask(_frame(lows), 3, 2)["c0"].to_numpy()
    assert list(np.nonzero(m)[0]) == [3]


def test_swing_mask_needs_right_bars_after():
    # the final low has only one bar after it: not yet a swing with R=2
    lows = [9, 8, 7, 6, 5, 6]
    assert not swing_mask(_frame(lows), 3, 2)["c0"].any()


def test_swing_mask_is_false_when_window_has_nan():
    lows = list(A_LOWS)
    lows[13] = np.nan  # inside the right window of the bar-12 swing
    m = swing_mask(_frame(lows), P.left, P.right)["c0"].to_numpy()
    assert not m[12]
    assert m[5]


def test_bullish_smt_when_b_holds():
    ev = detect_pairs(_frame(A_LOWS), _frame(B_HOLD), P)
    assert len(ev) == 1
    row = ev.iloc[0]
    assert (row.t1, row.t2, row.tb1, row.tb2) == (5, 12, 5, 12)
    assert bool(row.is_smt)
    assert row.a2 < row.a1 and row.b2 > row.b1


def test_control_when_b_breaks_too():
    ev = detect_pairs(_frame(A_LOWS), _frame(B_BREAK), P)
    assert len(ev) == 1 and not bool(ev.iloc[0].is_smt)


def test_signal_stamped_at_t2_plus_r():
    ev = detect_pairs(_frame(A_LOWS), _frame(B_HOLD), P)
    row = ev.iloc[0]
    assert row.signal == row.t2 + P.right
    assert ev.iloc[0].signal_date == _frame(A_LOWS).index[14]


def test_later_b_swing_pushes_signal_back():
    # B's second swing two bars after A's: the event can't be known until
    # B's swing is confirmed too.
    b = [10, 9, 8, 7, 6, 5, 6, 7, 8, 7, 6.3, 6.2, 6.0, 5.9, 5.7, 6.5, 7, 8, 9, 10]
    ev = detect_pairs(_frame(A_LOWS), _frame(b), P)
    row = ev.iloc[0]
    assert row.tb2 == 14
    assert row.signal == 14 + P.right


def test_unmatched_when_b_has_no_swing_nearby():
    b = list(range(30, 10, -1))  # straight down: no swing lows at all
    ev = detect_pairs(_frame(A_LOWS), _frame([float(x) for x in b]), P)
    assert ev.empty


def test_higher_low_in_a_is_not_an_event():
    a = list(A_LOWS)
    a[12] = 5.2  # second low above the first: no sweep
    a[11] = 5.6
    ev = detect_pairs(_frame(a), _frame(B_HOLD), P)
    assert ev.empty


def test_max_gap_excludes_far_apart_swings():
    ev = detect_pairs(_frame(A_LOWS), _frame(B_HOLD), SmtParams(left=3, right=2, match_window=2, max_gap=5))
    assert ev.empty


def test_bearish_mirror_on_highs():
    a = [-x for x in A_LOWS]
    b = [-x for x in B_HOLD]
    ev = detect_pairs(_frame(a), _frame(b), P, kind="high")
    assert len(ev) == 1 and bool(ev.iloc[0].is_smt)
    assert ev.iloc[0].a2 > ev.iloc[0].a1  # higher high in A, reported in price terms


def test_low_window_flag():
    ev = detect_pairs(_frame(A_LOWS), _frame(B_HOLD), SmtParams(left=3, right=2, match_window=2, low_window=10))
    assert bool(ev.iloc[0].is_low_window)  # 4 is the lowest of bars 3..12
    a = list(A_LOWS)
    a[1] = 3.0  # an older, deeper low inside the 20-bar window (not a swing: window too short)
    ev = detect_pairs(_frame(a), _frame(B_HOLD), SmtParams(left=3, right=2, match_window=2, low_window=12))
    assert not bool(ev.iloc[0].is_low_window)


def test_nearest_swing_prefers_earlier_on_tie():
    mask = np.zeros((9, 1), dtype=bool)
    mask[2, 0] = mask[6, 0] = True
    near = _nearest_swing_index(mask, 2)
    assert near[4, 0] == 2  # 2 and 6 both 2 bars away: earlier wins
    assert near[0, 0] == 2 and near[8, 0] == 6
    assert near[3, 0] == 2 and near[5, 0] == 6


def test_columns_are_independent():
    a = _frame(A_LOWS, A_LOWS)
    b = _frame(B_HOLD, B_BREAK)
    ev = detect_pairs(a, b, P).set_index("column")
    assert bool(ev.loc["c0", "is_smt"]) and not bool(ev.loc["c1", "is_smt"])


def test_no_lookahead_truncation():
    """Every event known by bar k (signal <= k) must come out identically
    when the data stops at bar k: nothing after the signal can matter."""
    rng = np.random.default_rng(7)
    n, m = 400, 6
    a = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, (n, m)), axis=0))
    b = a * np.exp(np.cumsum(rng.normal(0, 0.005, (n, m)), axis=0))
    idx = pd.bdate_range("2012-01-02", periods=n)
    A = pd.DataFrame(a, index=idx)
    B = pd.DataFrame(b, index=idx)
    params = SmtParams(left=5, right=2, match_window=3)
    full = detect_pairs(A, B, params)
    assert len(full) > 20
    for k in (150, 233, 310, 399):
        cut = detect_pairs(A.iloc[: k + 1], B.iloc[: k + 1], params)
        keys = ["column", "t1", "t2", "tb1", "tb2", "signal", "is_smt", "is_low_window"]
        want = full[full["signal"] <= k][keys].reset_index(drop=True)
        got = cut[keys].reset_index(drop=True)
        pd.testing.assert_frame_equal(got, want)


def test_atr_is_nan_where_inputs_missing():
    h = _frame([11.0] * 30)
    lo = _frame([9.0] * 30)
    c = _frame([10.0] * 30)
    c.iloc[20, 0] = np.nan
    atr = true_range_atr(h, lo, c, n=5)["c0"]
    assert atr.iloc[:5].isna().all()  # warmup
    assert atr.iloc[21:26].isna().all()  # windows touching the missing close
    assert atr.iloc[10] == pytest.approx(2.0)
    assert atr.iloc[27] == pytest.approx(2.0)


def test_load_wide_never_reads_past_dev_end(monkeypatch):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE bars_1d (ticker, timestamp, source, high, low, close)")
    for d in ("2021-12-30", "2021-12-31", "2022-01-03", "2023-06-01"):
        conn.execute("INSERT INTO bars_1d VALUES ('X', ?, 'yfinance', 2, 1, 1.5)", (d + "T00:00:00",))
    monkeypatch.setattr(sd, "resolve_sources", lambda *a, **k: {"X": "yfinance"})
    out = sd.load_wide(conn, ["X"], start="2021-01-01", end="2024-01-01")
    assert out["close"].index.max() == pd.Timestamp(sd.DEV_END)
    assert len(out["close"]) == 2


# --- forward returns: the one-bar lag ---------------------------------------



def test_event_return_starts_one_bar_after_signal():
    close = np.array([[100.0], [110.0], [121.0], [133.1], [146.41]])
    r, _ = event_forward_returns(close, np.array([0]), np.array([0]), 2)
    # entry at bar 1 (110), exit at bar 3 (133.1): never from the signal close
    assert r[0] == pytest.approx(133.1 / 110 - 1)


def test_event_return_nan_past_last_bar():
    close = np.arange(1.0, 11.0).reshape(-1, 1)
    r, ex = event_forward_returns(close, np.array([5, 7]), np.array([0, 0]), 3, bench=np.ones(10))
    assert r[0] == pytest.approx(10 / 7 - 1)  # entry 6 (7.0), exit 9 (10.0)
    assert np.isnan(r[1]) and np.isnan(ex[1])
    assert ex[0] == pytest.approx(r[0])  # flat benchmark


def test_wide_return_matches_event_return_and_keeps_nan():
    rng = np.random.default_rng(3)
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (50, 3)), axis=0)))
    close.iloc[20, 1] = np.nan
    wide, _ = wide_forward_returns(close, 5)
    r, _ = event_forward_returns(close.to_numpy(), np.array([10, 30]), np.array([2, 0]), 5)
    assert wide.iloc[10, 2] == pytest.approx(r[0]) and wide.iloc[30, 0] == pytest.approx(r[1])
    assert np.isnan(wide.iloc[19, 1]) and np.isnan(wide.iloc[14, 1])  # entry / exit on the gap
    assert wide.iloc[-6:].isna().all().all()


# --- matched comparison ------------------------------------------------------

from src.signals.smt_divergence.compare import matched_delta  # noqa: E402


def test_matched_delta_removes_date_effect():
    # each date has its own level; events sit 0.5 above controls on every date,
    # but most events fall on high-level dates -- a pooled mean would be biased
    rows = []
    for d in range(100):
        level = 5.0 if d % 2 else 0.0
        n_ev = 9 if d % 2 else 1
        rows += [(level + 0.5, True, d)] * n_ev + [(level, False, d)] * 5
    y, e, d = map(np.array, zip(*rows))
    res = matched_delta(y.astype(float), e, d, d, n_boot=200, block=10)
    assert res.estimate == pytest.approx(0.5)
    assert res.lo == pytest.approx(0.5) and res.hi == pytest.approx(0.5)
    assert res.coverage == 1.0 and res.n_dates == 100
    pooled = y[e].mean() - y[~e].mean()
    assert pooled > 2  # the confound the matching removes


def test_matched_delta_drops_strata_without_control_and_nan():
    y = np.array([1.0, 0.0, 3.0, np.nan, 0.0])
    e = np.array([True, False, True, True, False])
    s = np.array([0, 0, 1, 2, 2])  # stratum 1 has no control; stratum 2's event is NaN
    res = matched_delta(y, e, s, s, n_boot=50)
    assert res.estimate == pytest.approx(1.0)
    assert res.n_events == 1
    assert res.coverage == pytest.approx(0.5)  # 1 of the 2 non-NaN events matched


def test_matched_delta_null_ci_coverage():
    # no effect: across repeated samples the 95% CI should cover zero ~95% of the time
    rng = np.random.default_rng(1)
    covered = 0
    reps = 60
    for _ in range(reps):
        n = 3000
        d = rng.integers(0, 600, n)
        e = rng.random(n) < 0.3
        y = rng.normal(0, 1, n) + (d % 7) * 0.3
        res = matched_delta(y, e, d, d, n_boot=300, seed=int(rng.integers(1 << 30)))
        covered += res.lo < 0 < res.hi
    assert covered / reps >= 0.85


def test_pooled_delta_is_plain_difference():
    from src.signals.smt_divergence.compare import pooled_delta
    y = np.array([2.0, 4.0, 1.0, 1.0, 1.0])
    e = np.array([True, True, False, False, False])
    d = np.array([0, 1, 0, 1, 2])
    res = pooled_delta(y, e, d, n_boot=50)
    assert res.estimate == pytest.approx(3.0 - 1.0)
    assert res.n_events == 2 and res.n_dates == 2


def test_delisted_stock_exits_at_last_close():
    # bars end at row 6 (delisted); a 5-bar window from entry row 4 must use
    # the last close, not turn NaN and drop out
    close = np.array([[10.0], [10.0], [10.0], [10.0], [8.0], [6.0], [4.0], [np.nan], [np.nan], [np.nan], [np.nan], [np.nan]])
    dl = np.array([True])
    r, ex = event_forward_returns(close, np.array([3]), np.array([0]), 5, bench=np.ones(12), delisted=dl)
    assert r[0] == pytest.approx(4.0 / 8.0 - 1)
    assert ex[0] == pytest.approx(r[0])  # flat benchmark: excess = raw
    wide, _ = wide_forward_returns(pd.DataFrame(close), 5, delisted=dl)
    assert wide.iloc[3, 0] == pytest.approx(4.0 / 8.0 - 1)
    # no entry after the last bar: a stock already gone can't be bought
    r, _ = event_forward_returns(close, np.array([6]), np.array([0]), 3, delisted=dl)
    assert np.isnan(r[0])


def test_only_flagged_columns_get_a_terminal_exit():
    # col 0: delisted; col 1: data stops (vendor gap, not flagged); col 2: a
    # gap before later bars, flagged -- the inner gap must stay NaN
    nan = np.nan
    close = np.array([
        [10, 10, 10], [10, 10, nan], [8, 8, nan], [6, 6, 10], [nan, nan, 10], [nan, nan, 10], [nan, nan, 10],
    ], dtype=float)
    dl = np.array([True, False, True])
    r, _ = event_forward_returns(close, np.array([1, 1]), np.array([0, 1]), 4, delisted=dl)
    assert r[0] == pytest.approx(6.0 / 8.0 - 1)
    assert np.isnan(r[1])
    wide, _ = wide_forward_returns(pd.DataFrame(close), 1, delisted=dl)
    assert np.isnan(wide.iloc[0, 2])  # exit on the inner gap (row 2): not filled


def test_matched_delta_events_without_controls_is_empty_not_error():
    from src.signals.smt_divergence.compare import matched_delta
    res = matched_delta(np.array([1.0, 2.0]), np.array([True, True]), np.array([0, 1]), np.array([0, 1]))
    assert np.isnan(res.estimate) and res.n_events == 0


def test_too_few_blocks_gives_no_ci():
    from src.signals.smt_divergence.compare import pooled_delta
    rng = np.random.default_rng(0)
    d = np.repeat(np.arange(60), 4)  # 60 dates -> 2 blocks of 40
    e = np.tile([True, False, False, False], 60)
    y = rng.normal(0, 1, len(d))
    for res in (matched_delta(y, e, d, d), pooled_delta(y, e, d)):
        assert not np.isnan(res.estimate)
        assert np.isnan(res.lo) and np.isnan(res.hi)


def test_delisted_flags_need_membership_to_end_near_last_bar():
    idx = pd.bdate_range("2019-01-01", "2021-12-31")
    close = pd.DataFrame({"GONE": 1.0, "GAP": 1.0, "LIVE": 1.0}, index=idx)
    close.loc["2020-06-01":, "GONE"] = np.nan
    close.loc["2020-06-01":, "GAP"] = np.nan
    intervals = {
        "GONE": [(pd.Timestamp("2015-01-01"), pd.Timestamp("2020-06-03"))],
        "GAP": [(pd.Timestamp("2015-01-01"), pd.Timestamp.max)],  # still a member
        "LIVE": [(pd.Timestamp("2015-01-01"), pd.Timestamp.max)],
    }
    flags = sd.delisted_flags(close, intervals)
    assert flags.to_dict() == {"GONE": True, "GAP": False, "LIVE": False}


from src.signals.smt_divergence.outcomes import event_relative_returns, trailing_beta  # noqa: E402


def test_trailing_beta_recovers_known_beta_and_is_trailing():
    rng = np.random.default_rng(1)
    n = 400
    rb = rng.normal(0, 0.01, n)
    ra = 1.5 * rb + rng.normal(0, 0.002, n)
    b = pd.DataFrame({"x": 100 * np.cumprod(1 + rb)})
    a = pd.DataFrame({"x": 100 * np.cumprod(1 + ra)})
    beta = trailing_beta(a, b, window=252, min_periods=126)
    assert beta["x"].iloc[:126].isna().all()  # warmup stays NaN
    assert abs(beta["x"].iloc[-1] - 1.5) < 0.05
    # changing the future does not move today's beta
    a2 = a.copy()
    a2.iloc[300:] *= 3
    beta2 = trailing_beta(a2, b, window=252, min_periods=126)
    pd.testing.assert_series_equal(beta["x"].iloc[:300], beta2["x"].iloc[:300])


def test_relative_return_nets_beta_times_fund_from_entry():
    close = np.array([[10.0], [10.0], [11.0], [12.1]])
    fund = np.array([[100.0], [100.0], [105.0], [110.25]])
    beta = np.full((4, 1), 2.0)
    r = event_relative_returns(close, fund, beta, np.array([0]), np.array([0]), 2)
    # entry at bar 1: stock +21%, fund +10.25%, beta 2 -> 0.21 - 0.205
    assert np.isclose(r[0], 0.21 - 2 * 0.1025)
    r_late = event_relative_returns(close, fund, beta, np.array([2]), np.array([0]), 2)
    assert np.isnan(r_late[0])


def test_earnings_flags_low_pad_and_forward_window():
    from src.signals.smt_divergence.power import EARN_LOW_PAD, earnings_flags
    earn = np.zeros((30, 2), dtype=bool)
    earn[10 + EARN_LOW_PAD, 0] = True   # at the edge of the low pad
    earn[18, 1] = True                  # inside col 1's forward window
    ev = pd.DataFrame({"col": [0, 1, 1], "t2": [10, 10, 10], "signal": [12, 12, 20]})
    at_low, in_fwd = earnings_flags(ev, earn, h=5)
    # entry = 13; window = bars 14..18
    assert at_low.tolist() == [True, False, False]
    assert in_fwd.tolist() == [False, True, False]


def test_liquid_member_mask_is_monthly_trailing_top_n():
    idx = pd.bdate_range("2020-01-01", "2020-04-30")
    close = pd.DataFrame(10.0, index=idx, columns=["a", "b", "c"])
    vol = pd.DataFrame({"a": 100.0, "b": 200.0, "c": 300.0}, index=idx)
    # c dries up from mid-February: its trailing median falls below a's by April
    vol.loc[idx >= "2020-02-14", "c"] = 1.0
    m = sd.liquid_member_mask(close, vol, top=2, window=20, min_periods=10)
    jan = m.loc["2020-01"]
    assert not jan.any().any()                       # no trailing window yet on Jan 1
    assert m.loc["2020-02"].all().tolist() == [False, True, True]
    assert m.loc["2020-04"].all().tolist() == [True, True, False]
    # constant within a month
    assert (m.loc["2020-03"].nunique() == 1).all()
    # changing April's volume doesn't move March membership (trailing only)
    vol2 = vol.copy()
    vol2.loc[idx >= "2020-04-01", "a"] = 0.0
    m2 = sd.liquid_member_mask(close, vol2, top=2, window=20, min_periods=10)
    pd.testing.assert_frame_equal(m.loc[:"2020-03"], m2.loc[:"2020-03"])


def test_delisted_flags_listing_needs_recorded_delisting_near_last_bar():
    idx = pd.bdate_range("2020-01-01", "2021-12-31")
    close = pd.DataFrame(1.0, index=idx, columns=["gone", "gap", "alive"])
    close.loc["2020-06-01":, ["gone", "gap"]] = np.nan
    listing = pd.DataFrame({"delisted_utc": [pd.Timestamp("2020-06-03"), pd.NaT, pd.NaT]},
                           index=["gone", "gap", "alive"])
    f = sd.delisted_flags_listing(close, listing)
    assert f.tolist() == [True, False, False]


def test_relative_return_fund_leg_stops_at_delisting():
    # stock trades bars 0-2 then delists; fund keeps rising after
    close = np.array([[10.0], [10.0], [11.0], [np.nan], [np.nan]])
    fund = np.array([[100.0], [100.0], [101.0], [110.0], [120.0]])
    beta = np.ones((5, 1))
    r = event_relative_returns(close, fund, beta, np.array([0]), np.array([0]), 3,
                               delisted=np.array([True]))
    # entry bar 1; stock exits at bar 2 (+10%); fund leg also ends at bar 2 (+1%)
    assert np.isclose(r[0], 0.10 - 0.01)
    # not flagged: the stock leg stays NaN, nothing is filled
    r2 = event_relative_returns(close, fund, beta, np.array([0]), np.array([0]), 3)
    assert np.isnan(r2[0])


def test_liquid_mask_skips_ticker_without_a_bar_before_month_start():
    idx = pd.bdate_range("2020-01-01", "2020-04-30")
    close = pd.DataFrame(10.0, index=idx, columns=["big", "small"])
    vol = pd.DataFrame({"big": 1000.0, "small": 1.0}, index=idx)
    close.loc[idx >= "2020-03-09", "big"] = np.nan  # delists early March
    m = sd.liquid_member_mask(close, vol, top=1, window=60, min_periods=10)
    assert m.loc["2020-03", "big"].all()        # still traded on Feb 28
    assert not m.loc["2020-04", "big"].any()    # gone by March 31: no April slot
    assert m.loc["2020-04", "small"].all()
