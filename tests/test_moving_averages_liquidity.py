"""Tests for `features/liquidity.py` -- M12's relative-volume and
dollar-volume primitives (DESIGN.md line ~971; PREREGISTRATION.md, 2026-09-23).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.signals.moving_averages.features import liquidity


def test_relative_volume_nan_during_warmup():
    volume = pd.Series(np.arange(1, 21, dtype=float))
    result = liquidity.relative_volume(volume, window=5)
    assert result.iloc[:4].isna().all()
    assert result.iloc[4:].notna().all()


def test_relative_volume_one_when_volume_constant():
    volume = pd.Series([100.0] * 20)
    result = liquidity.relative_volume(volume, window=5)
    assert np.allclose(result.iloc[4:], 1.0)


def test_relative_volume_above_one_on_a_spike():
    volume = pd.Series([100.0] * 10 + [500.0])
    result = liquidity.relative_volume(volume, window=5)
    # trailing 5-day average including the spike itself: (100*4+500)/5 = 180
    assert result.iloc[-1] == 500.0 / 180.0


def test_dollar_volume_is_elementwise_product():
    close = pd.Series([10.0, 20.0, 30.0])
    volume = pd.Series([100.0, 200.0, 300.0])
    result = liquidity.dollar_volume(close, volume)
    assert list(result) == [1000.0, 4000.0, 9000.0]
