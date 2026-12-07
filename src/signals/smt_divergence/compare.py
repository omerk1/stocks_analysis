"""Event-vs-control comparison for the SMT divergence study.

`matched_delta` is a stratified difference of means: within each stratum
(e.g. one signal date, or date x relative-strength bucket x sector) that
holds at least one event and one control, take mean(event) - mean(control);
average those differences weighted by the stratum's event count. Events in
strata without a control drop out, and the share kept is reported.

The CI is a block bootstrap over dates: strata are grouped by date, the
dates that hold events are cut into fixed, non-overlapping blocks of 40
consecutive event dates (each block spans at least 40 trading days, twice
the longest 20-day horizon, so overlapping forward windows mostly stay in
one block), and blocks are resampled with replacement.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# Fewer blocks than this and the bootstrap has too few pieces to resample:
# the CI collapses toward the point estimate and looks falsely tight. Such
# cells report no CI (NaN) instead (about 200 event dates at 40 per block).
MIN_BLOCKS = 5


@dataclass(frozen=True)
class Delta:
    estimate: float
    lo: float
    hi: float
    n_events: int      # events in strata with a control
    n_dates: int       # distinct dates among those events (effective N)
    coverage: float    # share of all events that found a control


def matched_delta(
    y: np.ndarray, is_event: np.ndarray, stratum: np.ndarray, date: np.ndarray,
    n_boot: int = 2000, block: int = 40, seed: int = 0,
) -> Delta:
    df = pd.DataFrame({"y": y, "e": is_event.astype(bool), "s": stratum, "d": date})
    df = df[df["y"].notna()]
    n_all_events = int(df["e"].sum())
    if n_all_events == 0 or n_all_events == len(df):  # no events, or no controls
        return Delta(np.nan, np.nan, np.nan, 0, 0, 0.0)
    g = df.groupby(["s", "e"])["y"].agg(["sum", "count"]).unstack("e")
    g = g.dropna()
    if g.empty:
        return Delta(np.nan, np.nan, np.nan, 0, 0, 0.0)
    n_ev = g[("count", True)]
    diff = g[("sum", True)] / n_ev - g[("sum", False)] / g[("count", False)]
    # stratum -> its date (every stratum lies within one date)
    s_date = df.drop_duplicates("s").set_index("s")["d"].reindex(g.index)
    per_date = pd.DataFrame({"num": diff * n_ev, "den": n_ev, "d": s_date.to_numpy()}).groupby("d").sum()
    per_date = per_date.sort_index()
    est = per_date["num"].sum() / per_date["den"].sum()

    num, den = per_date["num"].to_numpy(), per_date["den"].to_numpy()
    n = len(num)
    starts = np.arange(0, n, block)
    blk_num = np.add.reduceat(num, starts)
    blk_den = np.add.reduceat(den, starts)
    if len(starts) < MIN_BLOCKS:
        lo = hi = np.nan
    else:
        rng = np.random.default_rng(seed)
        pick = rng.integers(0, len(starts), size=(n_boot, len(starts)))
        boots = blk_num[pick].sum(axis=1) / blk_den[pick].sum(axis=1)
        lo, hi = np.percentile(boots, [2.5, 97.5])
    kept_events = df[df["e"] & df["s"].isin(g.index)]
    return Delta(float(est), float(lo), float(hi), int(n_ev.sum()), int(kept_events["d"].nunique()),
                 float(n_ev.sum() / n_all_events))


def pooled_delta(
    y: np.ndarray, is_event: np.ndarray, date: np.ndarray,
    n_boot: int = 2000, block: int = 40, seed: int = 0,
) -> Delta:
    """mean(event) - mean(control) with no matching, same block bootstrap
    over dates. The first rung before date matching."""
    df = pd.DataFrame({"y": y, "e": is_event.astype(bool), "d": date})
    df = df[df["y"].notna()]
    if not df["e"].any() or df["e"].all():
        return Delta(np.nan, np.nan, np.nan, int(df["e"].sum()), 0, 0.0)
    df["ye"] = df["y"].where(df["e"], 0.0)
    df["yc"] = df["y"].where(~df["e"], 0.0)
    df["ne"] = df["e"].astype(float)
    df["nc"] = (~df["e"]).astype(float)
    per = df.groupby("d")[["ye", "yc", "ne", "nc"]].sum().sort_index().to_numpy()
    est = per[:, 0].sum() / per[:, 2].sum() - per[:, 1].sum() / per[:, 3].sum()
    starts = np.arange(0, len(per), block)
    blk = np.add.reduceat(per, starts, axis=0)
    if len(starts) < MIN_BLOCKS:
        lo = hi = np.nan
    else:
        rng = np.random.default_rng(seed)
        pick = rng.integers(0, len(starts), size=(n_boot, len(starts)))
        s = blk[pick].sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            boots = s[:, 0] / s[:, 2] - s[:, 1] / s[:, 3]
        lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    n_ev = int(df["e"].sum())
    return Delta(float(est), float(lo), float(hi), n_ev, int(df.loc[df["e"], "d"].nunique()), 1.0)
