"""Forward returns for the SMT divergence study, with the one-bar lag
applied here and nowhere else (repo invariant #2): a signal known at the
close of bar s is entered at the close of s+1, and an h-bar return runs to
the close of s+1+h.

A delisted stock (invariant #4) whose bars end inside the window exits at
its last close: the return is carried to the window's end instead of turning
NaN and dropping the weakest names out of the sample. Only columns the
caller marks as delisted are filled; a ticker whose data stops for another
reason (a vendor gap) stays NaN. The last close understates a delisting
loss when the final value is lower still (a bankruptcy cancelled near
zero); no delisting-return assumption is added. Entry needs a real bar, and
a window that runs past the panel's last bar (2021-12-31) is NaN."""

from __future__ import annotations

import numpy as np
import pandas as pd

ENTRY_LAG = 1


def terminal_filled(close: pd.DataFrame, delisted: np.ndarray | None) -> pd.DataFrame:
    """For the columns flagged in `delisted`, the last valid close carried
    forward over the trailing NaNs only (after the final bar); earlier gaps
    and every other column untouched."""
    if delisted is None or not np.any(delisted):
        return close
    alive = close.notna().iloc[::-1].cummax().iloc[::-1]  # True up to the last valid bar
    keep = alive | ~pd.DataFrame(np.broadcast_to(np.asarray(delisted, bool), close.shape),
                                 index=close.index, columns=close.columns)
    return close.where(keep, close.ffill())


def event_forward_returns(
    close: np.ndarray, signal: np.ndarray, col: np.ndarray, h: int,
    bench: np.ndarray | None = None, delisted: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray | None]:
    """h-bar return of close[:, col] from the entry close after each signal
    row, and (with `bench`, a 1-D close series on the same rows) the same
    return in excess of the benchmark's."""
    n = close.shape[0]
    exit_close = terminal_filled(pd.DataFrame(close), delisted).to_numpy()
    entry = signal + ENTRY_LAG
    end = entry + h
    inside = end < n
    e = np.where(inside, entry, 0)
    x = np.where(inside, end, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where(inside, exit_close[x, col] / close[e, col] - 1, np.nan)
        if bench is None:
            return r, None
        rb = np.where(inside, bench[x] / bench[e] - 1, np.nan)
    return r, r - rb


def wide_forward_returns(
    close: pd.DataFrame, h: int, bench: pd.Series | None = None, delisted: np.ndarray | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """The same for every (date t, column), t treated as the signal date."""
    exit_close = terminal_filled(close, delisted)
    r = exit_close.shift(-ENTRY_LAG - h) / close.shift(-ENTRY_LAG) - 1
    if bench is None:
        return r, None
    rb = bench.shift(-ENTRY_LAG - h) / bench.shift(-ENTRY_LAG) - 1
    return r, r.sub(rb, axis=0)


def trailing_beta(a_close: pd.DataFrame, b_close: pd.DataFrame, window: int = 252,
                  min_periods: int = 126) -> pd.DataFrame:
    """Per column, the OLS beta of A's daily returns on B's over the trailing
    `window` bars ending at (and including) each date: known at that close,
    so it can be used at a signal on that date. NaN until `min_periods`
    paired returns exist."""
    ra = a_close.pct_change(fill_method=None)
    rb = b_close.pct_change(fill_method=None)
    both = ra.notna() & rb.notna()
    ra, rb = ra.where(both), rb.where(both)
    cov = ra.rolling(window, min_periods=min_periods).cov(rb)
    var = rb.rolling(window, min_periods=min_periods).var()
    return cov / var.where(var > 0)


def event_relative_returns(
    close: np.ndarray, bench: np.ndarray, beta: np.ndarray, signal: np.ndarray, col: np.ndarray,
    h: int, delisted: np.ndarray | None = None,
) -> np.ndarray:
    """h-bar return of close[:, col] from the entry close, minus beta x the
    same-window return of bench[:, col] (a 2-D close frame aligned
    column-by-column with `close`: each stock's own fund), beta taken at the
    signal row. The stock side gets the delisting exit, and the fund leg
    ends on the same bar: a stock that delists inside the window is compared
    with its fund up to its last close only, not over bars it never held."""
    r, _ = event_forward_returns(close, signal, col, h, delisted=delisted)
    n = close.shape[0]
    entry = signal + ENTRY_LAG
    end = entry + h
    inside = end < n
    valid = ~np.isnan(close)
    last = n - 1 - np.argmax(valid[::-1], axis=0)  # last valid row per column
    last = np.where(valid.any(axis=0), last, -1)
    flagged = np.zeros(close.shape[1], bool) if delisted is None else np.asarray(delisted, bool)
    stop = np.where(flagged[col] & (last[col] < end), np.maximum(last[col], entry), end)
    e = np.where(inside, entry, 0)
    x = np.where(inside, stop, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        rb = np.where(inside, bench[x, col] / bench[e, col] - 1, np.nan)
    return r - beta[signal, col] * rb
