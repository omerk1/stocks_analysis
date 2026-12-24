"""Vectorised SMT divergence detection over wide (date x column) frames.

Every input is a wide DataFrame indexed by date, one column per A asset.
B is given column-aligned with A (column j of `b_low` is the reference asset
of column j of `a_low`), so index pairs, stock-vs-fund and stock-vs-SPY all
run through the same code; the only per-column work is the lookup of each
A swing's previous swing, done with numpy on the whole matrix at once.

Timing (design note, "Definitions"): a fractal swing at bar t is known at the
close of t+R. An SMT event pairs A's swings t1 < t2 with B's swings t'1, t'2
found within +-dt bars of each; it is known once both of the later swings are
confirmed, at `signal = max(t2, t'2) + R`. Callers enter at the next bar's
close (one-bar lag).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SmtParams:
    left: int = 5          # L: bars before the swing that must not be lower
    right: int = 2         # R: bars after it; the swing is known at t + R
    match_window: int = 3  # dt: B's swing must sit within +-dt bars of A's
    max_gap: int = 60      # t2 - t1 at most this many bars
    low_window: int = 20   # the "20-day low" variant's lookback


def swing_mask(series: pd.DataFrame, left: int, right: int, kind: str = "low") -> pd.DataFrame:
    """True at bar t when it is a fractal swing: the extreme of bars
    t-left .. t+right, and strictly beyond every one of the `left` bars before
    it (so a flat bottom marks only its first bar). Uses bars after t, so a
    True at t is only known at t+right. NaN-safe: a bar whose window has any
    NaN is never a swing."""
    x = series if kind == "low" else -series
    win = left + right + 1
    centred_min = x.rolling(win, min_periods=win).min().shift(-right)
    prior_min = x.shift(1).rolling(left, min_periods=left).min()
    out = (x <= centred_min) & (x < prior_min)
    return out & centred_min.notna() & prior_min.notna() & x.notna()


def _nearest_swing_index(mask: np.ndarray, window: int) -> np.ndarray:
    """For each (row k, column j): the row of the nearest swing within
    +-window of k, ties to the earlier one; -1 when none."""
    n_rows = mask.shape[0]
    out = np.full(mask.shape, -1, dtype=np.int64)
    offsets = [0]
    for d in range(1, window + 1):
        offsets += [-d, d]
    rows = np.arange(n_rows)[:, None]
    for d in offsets:
        src = rows + d
        valid = (src >= 0) & (src < n_rows)
        hit = np.zeros(mask.shape, dtype=bool)
        hit[valid[:, 0]] = mask[src[valid[:, 0], 0]]
        take = (out == -1) & hit
        out[take] = np.broadcast_to(src, mask.shape)[take]
    return out


def _previous_swing_index(mask: np.ndarray) -> np.ndarray:
    """For each (row k, column j): the row of the last swing strictly before
    k; -1 when none."""
    n_rows = mask.shape[0]
    idx = np.where(mask, np.arange(n_rows)[:, None], -1)
    running = np.maximum.accumulate(idx, axis=0)
    prev = np.full(mask.shape, -1, dtype=np.int64)
    prev[1:] = running[:-1]
    return prev


def detect_pairs(
    a_low: pd.DataFrame, b_low: pd.DataFrame, params: SmtParams, kind: str = "low"
) -> pd.DataFrame:
    """Every A second swing whose two swings both have a matched B swing,
    classified as `smt` (B diverged: higher low / lower high) or `control`
    (B confirmed). For kind="high" pass highs; the comparisons mirror.

    Returns one row per pair: column, t1, t2, tb1, tb2 (integer rows), the
    four prices, signal row, `is_smt`, `is_low_window` (A's t2 extreme is
    also the extreme of its last `low_window` bars)."""
    assert a_low.shape == b_low.shape and (a_low.columns == b_low.columns).all()
    sign = 1.0 if kind == "low" else -1.0
    a = a_low.to_numpy(dtype=float) * sign
    b = b_low.to_numpy(dtype=float) * sign
    a_sw = swing_mask(pd.DataFrame(a), params.left, params.right).to_numpy()
    b_sw = swing_mask(pd.DataFrame(b), params.left, params.right).to_numpy()

    prev = _previous_swing_index(a_sw)
    b_near = _nearest_swing_index(b_sw, params.match_window)

    t2, col = np.nonzero(a_sw)
    t1 = prev[t2, col]
    ok = t1 >= 0
    t2, col, t1 = t2[ok], col[ok], t1[ok]
    gap = t2 - t1
    ok = (gap > params.left) & (gap <= params.max_gap)
    t2, col, t1 = t2[ok], col[ok], t1[ok]
    tb1 = b_near[t1, col]
    tb2 = b_near[t2, col]
    ok = (tb1 >= 0) & (tb2 >= 0) & (tb2 > tb1)
    t2, col, t1, tb1, tb2 = t2[ok], col[ok], t1[ok], tb1[ok], tb2[ok]

    pa1, pa2 = a[t1, col], a[t2, col]
    pb1, pb2 = b[tb1, col], b[tb2, col]
    sweep = pa2 < pa1  # A took out its prior extreme
    t2, col, t1, tb1, tb2 = t2[sweep], col[sweep], t1[sweep], tb1[sweep], tb2[sweep]
    pa1, pa2, pb1, pb2 = pa1[sweep], pa2[sweep], pb1[sweep], pb2[sweep]

    w = params.low_window
    roll_min = pd.DataFrame(a).rolling(w, min_periods=w).min().to_numpy()
    is_low_window = pa2 <= roll_min[t2, col]

    signal = np.maximum(t2, tb2) + params.right
    keep = signal < a.shape[0]
    out = pd.DataFrame({
        "column": a_low.columns.to_numpy()[col],
        "col": col, "t1": t1, "t2": t2, "tb1": tb1, "tb2": tb2,
        "a1": pa1 * sign, "a2": pa2 * sign, "b1": pb1 * sign, "b2": pb2 * sign,
        "signal": signal,
        "is_smt": pb2 > pb1,
        "is_low_window": is_low_window,
    })[keep].reset_index(drop=True)
    out["signal_date"] = a_low.index.to_numpy()[out["signal"]]
    return out


def true_range_atr(high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    """Trailing ATR (simple mean of true range over n bars)."""
    prev_close = close.shift(1)
    tr = np.maximum(high - low, np.maximum((high - prev_close).abs(), (low - prev_close).abs()))
    tr = tr.where(high.notna() & low.notna() & prev_close.notna())
    return tr.rolling(n, min_periods=n).mean()
