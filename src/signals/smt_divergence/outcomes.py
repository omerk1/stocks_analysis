"""Forward returns for the SMT divergence study, with the one-bar lag
applied here and nowhere else (repo invariant #2): a signal known at the
close of bar s is entered at the close of s+1, and an h-bar return runs to
the close of s+1+h.

A stock whose bars end inside the window (delisted, invariant #4) exits at
its last close: the return is carried to the window's end instead of turning
NaN and dropping the weakest names out of the sample. Entry needs a real bar
(a stock already gone can't be bought), and gaps before a ticker's last bar
stay NaN. A window that runs past the last loaded bar of the whole panel
(2021-12-31) is NaN, never filled."""

from __future__ import annotations

import numpy as np
import pandas as pd

ENTRY_LAG = 1


def terminal_filled(close: pd.DataFrame) -> pd.DataFrame:
    """Each column's last valid close carried forward over its trailing
    NaNs only (after the ticker's final bar); earlier gaps untouched."""
    alive = close.notna().iloc[::-1].cummax().iloc[::-1]  # True up to the last valid bar
    return close.where(alive, close.ffill())


def event_forward_returns(
    close: np.ndarray, signal: np.ndarray, col: np.ndarray, h: int, bench: np.ndarray | None = None
) -> tuple[np.ndarray, np.ndarray | None]:
    """h-bar return of close[:, col] from the entry close after each signal
    row, and (with `bench`, a 1-D close series on the same rows) the same
    return in excess of the benchmark's."""
    n = close.shape[0]
    exit_close = terminal_filled(pd.DataFrame(close)).to_numpy()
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
    close: pd.DataFrame, h: int, bench: pd.Series | None = None
) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """The same for every (date t, column), t treated as the signal date."""
    exit_close = terminal_filled(close)
    r = exit_close.shift(-ENTRY_LAG - h) / close.shift(-ENTRY_LAG) - 1
    if bench is None:
        return r, None
    rb = bench.shift(-ENTRY_LAG - h) / bench.shift(-ENTRY_LAG) - 1
    return r, r.sub(rb, axis=0)
