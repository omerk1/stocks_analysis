"""Short-term reversal columns (`VALIDATION_HARNESS.md` §9, "Short-term
reversal"): last week's losers tend to bounce against the market. B4 already
holds the 1-month form (`mom_1_0`); these are the 5-day forms. Row t = close
of t; prior weak (a known effect in the literature, untested here).

- `mom_5_0`: the 5-day return, close_t / close_{t-5} - 1 (ranked per date
  in the cache, so the model reads `mom_5_0_rank`).
- `ret_5_atr`: the same return in the name's own ATR units, mom_5_0 /
  (ATR(14) / close_t): how unusual the week's move was *for this name*, so
  the column doesn't just pick volatile names (the market-relative target's
  lesson, §9).
- `sector_rel_ret_5`: mom_5_0 minus the equal-weight mean of that date's
  same-sector members. `sector` is current-state (the baseline's documented
  leak, `registry.py`), so it inherits that.

A panel source (`registry.PanelSource`), because the sector column needs
every member's return on the date; the per-name two are computed per ticker
within it. Every value is a ratio of prices up to t, so a later split or
dividend doesn't move it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.foundation.market_common import indicators
from src.models.features.indicators import PCTILE_DECIMALS
from src.models.features.market import PanelContext, _is_member
from src.models.labels.barriers import ATR_PERIOD

WINDOW = 5
COLUMNS = ("mom_5_0", "ret_5_atr", "sector_rel_ret_5")


def panel_features(bars: pd.DataFrame, ctx: PanelContext) -> pd.DataFrame:
    """The three columns for every (ticker, date) row of `bars` (one basis,
    long). The benchmark's rows get NaN: it isn't a stock. The sector mean is
    over members with a defined return and a sector; a non-member row keeps
    its per-name columns but gets no sector-relative value."""
    bars = bars.sort_values(["ticker", "date"], ignore_index=True)
    stock = (bars["ticker"] != ctx.benchmark).to_numpy()
    # Rounded: two members' returns can tie exactly on cent prices, and float
    # noise from a later split or dividend would otherwise break the tie in the rank.
    mom = bars.groupby("ticker", sort=False)["close"].transform(
        lambda s: s / s.shift(WINDOW) - 1).round(PCTILE_DECIMALS)
    # concat, not groupby.apply: with one ticker, apply returns a frame, not a series
    atr = pd.concat([indicators.atr(g, ATR_PERIOD) for _, g in bars.groupby("ticker", sort=False)])
    atr_pct = (atr.reindex(bars.index) / bars["close"]).where(lambda a: a > 0)
    mom = mom.where(stock)
    ret_atr = mom / atr_pct

    member = pd.Series(False, index=bars.index)
    member[stock] = _is_member(bars[stock].reset_index(drop=True), ctx).to_numpy()
    sector = (bars["ticker"].map(ctx.sectors) if ctx.sectors is not None
              else pd.Series(np.nan, index=bars.index, dtype=object)).replace("", np.nan)
    peer = member & mom.notna() & sector.notna()
    mean = mom[peer].groupby([bars.loc[peer, "date"], sector[peer]]).mean()
    idx = pd.MultiIndex.from_arrays([bars["date"], sector])
    rel = (mom - mean.reindex(idx).to_numpy()).where(member)

    out = bars[["ticker", "date"]].assign(mom_5_0=mom, ret_5_atr=ret_atr, sector_rel_ret_5=rel)
    out[list(COLUMNS)] = out[list(COLUMNS)].astype("float32")
    return out
