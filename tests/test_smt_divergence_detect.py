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
