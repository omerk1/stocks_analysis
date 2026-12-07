"""Forward returns for the SMT divergence study, with the one-bar lag
applied here and nowhere else (repo invariant #2): a signal known at the
close of bar s is entered at the close of s+1, and an h-bar return runs to
the close of s+1+h. A window that runs past the last loaded bar is NaN,
never filled."""

from __future__ import annotations

import numpy as np
import pandas as pd

ENTRY_LAG = 1


def event_forward_returns(
    close: np.ndarray, signal: np.ndarray, col: np.ndarray, h: int, bench: np.ndarray | None = None
) -> tuple[np.ndarray, np.ndarray | None]:
    """h-bar return of close[:, col] from the entry close after each signal
    row, and (with `bench`, a 1-D close series on the same rows) the same
    return in excess of the benchmark's."""
    n = close.shape[0]
    entry = signal + ENTRY_LAG
    end = entry + h
    inside = end < n
    e = np.where(inside, entry, 0)
    x = np.where(inside, end, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where(inside, close[x, col] / close[e, col] - 1, np.nan)
        if bench is None:
            return r, None
        rb = np.where(inside, bench[x] / bench[e] - 1, np.nan)
    return r, r - rb


def wide_forward_returns(
    close: pd.DataFrame, h: int, bench: pd.Series | None = None
) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """The same for every (date t, column), t treated as the signal date."""
    r = close.shift(-ENTRY_LAG - h) / close.shift(-ENTRY_LAG) - 1
    if bench is None:
        return r, None
    rb = bench.shift(-ENTRY_LAG - h) / bench.shift(-ENTRY_LAG) - 1
    return r, r.sub(rb, axis=0)
