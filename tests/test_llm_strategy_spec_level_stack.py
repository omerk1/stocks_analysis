"""The level-stack finder: detection on hand-built inputs (levels and divergences given
directly, ATR pinned to 1, price flat at 105 with one touch bar), the near-miss rings, the
control, the spec mapping and its refusals, and the inputs built from real detectors on a
synthetic ticker."""

import numpy as np
import pandas as pd
import pytest

from src.llm.strategy_spec import finders, level_stack
from src.llm.strategy_spec.finders import GroundingError
from src.llm.strategy_spec.level_stack import TickerInputs, find_level_stack, is_level_stack, plan
from src.llm.strategy_spec.schema import (
    Control, Duration, Proximity, Rule, Setting, Signal, Size, StrategySpec, Trigger)

N = 200
TOUCH = 150  # the touch bar's position
DATES = pd.bdate_range("2015-01-02", periods=N)


def spec(**overrides) -> StrategySpec:
    """The level-stack spec as elicited (done.md #185), filters on their defaults."""
    filters = [
        Signal(name="Support line", description="an S/R line", role="filter",
               uses=["detector:sr_line.touch", "detector:sr_line.body_touch"], defaults_ok=True),
        Signal(name="Fibonacci level", description="a retracement", role="filter",
               uses=["detector:fibonacci.retracement"], defaults_ok=True),
        Signal(name="Bullish divergence", description="a divergence", role="filter",
               uses=["detector:divergence.rsi", "detector:divergence.obv"], defaults_ok=True),
        Signal(name="AVWAP", description="an AVWAP", role="filter", uses=["detector:avwap"], defaults_ok=True),
        Signal(name="Gap fill", description="a gap", role="filter",
               uses=["detector:gap.classic", "detector:gap.fvg"], defaults_ok=True),
    ]
    fields = dict(
        name="stack", direction="long", timeframe="daily",
        duration=Duration(description="30 to 400 bars", min_bars=30, max_bars=400),
        size=Size(description="within 1 ATR", normalisation="atr", max=1.0),
        trigger=Trigger(description="the low touches the stack", price_basis="intraday", execution="next_open",
                        proximity=Proximity(normalisation="atr", max=0.3)),
        horizons_bars=[10, 21, 63],
        invalidation=[Rule(description="close below the zone bottom", phase="before_entry"),
                      Rule(description="close below the zone bottom", phase="after_entry")],
        filters_needed=2, supporting_signals=filters,
        control=Control(description="retests of a single level, not stacked"),
        uses=[u for f in filters for u in f.uses])
    return StrategySpec(**{**fields, **overrides})


def inputs(levels: list[tuple], touch_low: float = 100.2, touch_close: float = 101.0,
           divergences: list[int] = (), lows: dict[int, float] | None = None) -> TickerInputs:
    """Price at 105 (low 104.5), one touch bar at TOUCH. `levels`: (kind, lo, hi, formed
    position, first position it stands on); each stands from then to the end."""
    close = np.full(N, 105.0)
    low = np.full(N, 104.5)
    low[TOUCH], close[TOUCH] = touch_low, touch_close
    for p, v in (lows or {}).items():
        low[p] = v
    bars = pd.DataFrame({"open": close, "high": close + 0.5, "low": low, "close": close, "volume": 1e6},
                        index=DATES)
    # A Fibonacci level's swing: from its formation (at 110) to bar `formed` + 20 (at 98).
    rows = [(DATES[p], kind, lo, hi, DATES[formed], f"{kind}{i}", kind,
             *((110.0, DATES[formed + 20], 98.0) if kind == "fib" else (np.nan, pd.NaT, np.nan)))
            for i, (kind, lo, hi, formed, first) in enumerate(levels) for p in range(first, N)]
    lv = pd.DataFrame(rows, columns=["date", "kind", "lo", "hi", "formed", "key", "label",
                                     "swing_origin_price", "swing_end", "swing_end_price"])
    div = pd.DataFrame({"confirmed": [DATES[p] for p in divergences], "invalidated": pd.NaT,
                        "indicator": "rsi", "form": "regular", "p1_date": DATES[0], "p1_price": 100.0,
                        "p2_date": [DATES[p] for p in divergences], "p2_price": 99.0})
    div["invalidated"] = pd.to_datetime(div["invalidated"])
    return TickerInputs(bars, pd.Series(1.0, index=DATES), lv, div)


def panel(*tickers: str) -> pd.DataFrame:
    return pd.DataFrame([(t, d) for t in tickers for d in DATES[1:]], columns=["ticker", "date"])


SR = ("sr_line", 99.8, 100.0, 50, 60)    # top 100.0: the touch at 100.2 is 0.2 ATR above it
FIB = ("fib", 99.4, 99.4, 40, 60)        # 0.6 ATR below the top: in a 1-ATR stack
WIDE_FIB = ("fib", 98.8, 98.8, 40, 60)   # 1.2 ATR below: only in a 1.5-ATR stack


def run(levels, **kw):
    spec_kw = kw.pop("spec_kw", {})
    return find_level_stack(spec(**spec_kw), panel("AAA"), {"AAA": inputs(levels, **kw)}, progress=None)


def dates(cands):
    return [(c.ticker, c.date) for c in cands]


def test_two_kinds_within_the_width_touched_from_above_is_a_match():
    r = run([SR, FIB])
    assert dates(r.matches) == [("AAA", DATES[TOUCH])]
    stack = r.matches[0].stack
    assert stack.kinds == ("fib", "sr_line") and stack.zone == (99.4, 100.0)
    assert r.chart_bars["AAA"]["date"].iloc[0] == DATES[0]  # the traded bars the finder detected on


def test_a_touch_bar_closing_below_the_zone_bottom_does_not_fire():
    assert run([SR, FIB], touch_low=99.0, touch_close=99.3).matches == ()


def test_one_kind_is_not_a_stack_but_is_the_control_and_the_count_ring():
    r = run([SR])
    assert r.matches == ()
    assert [c.fails for c in r.near_misses] == ["kinds: only 1 kind, not 2"]
    control = find_level_stack(spec(), panel("AAA"), {"AAA": inputs([SR])}, control=True, progress=None)
    assert dates(control.matches) == [("AAA", DATES[TOUCH])] and control.near_misses == ()
    assert find_level_stack(spec(), panel("AAA"), {"AAA": inputs([SR, FIB])}, control=True,
                            progress=None).matches == ()  # a stack isn't a single-level retest


def test_the_chart_geometry_follows_each_level_and_names_it():
    i = inputs([SR, FIB], divergences=[TOUCH - 10])
    stack = find_level_stack(spec(), panel("AAA"), {"AAA": i}, progress=None).matches[0].stack
    assert stack.divergence_label == "bullish regular divergence (RSI)"
    sr = next(line for line in stack.lines if line.label.startswith("sr_line"))
    # From where it formed (bar 50), then as known at each previous close: the bar after it first stood on.
    assert sr.dates[:2] == (DATES[50], DATES[61]) and sr.dates[-1] == DATES[TOUCH] and set(sr.values) == {100.0}
    assert stack.start == DATES[0]  # the chart opens before the oldest level (the Fibonacci, bar 40) forms


def test_only_the_tickers_panel_dates_can_host_an_instance():
    outside = panel("AAA")
    outside = outside[outside["date"] != DATES[TOUCH]]  # not in the universe that day
    assert find_level_stack(spec(), outside, {"AAA": inputs([SR, FIB])}, progress=None).matches == ()


def test_a_close_basis_is_what_the_label_and_the_marker_say():
    close_trigger = Trigger(description="the close touches the stack", price_basis="close", execution="next_open",
                            proximity=Proximity(normalisation="atr", max=0.3))
    r = run([SR, FIB], touch_low=99.9, touch_close=100.4, spec_kw={"trigger": close_trigger})
    assert r.matches == () and r.near_misses[0].fails.startswith("how close: the close comes within 0.45")
    assert r.near_misses[0].stack.touch_price == "close"


def test_an_explicit_level_stack_detector_is_not_called_off_spec(monkeypatch):
    stub = finders.FinderResult((), (), (), overlay_column=None, overlay_name="level stack")
    monkeypatch.setattr(level_stack, "find_level_stack", lambda *a, **k: stub)
    notes = []
    finders.dispatch(spec(), panel("AAA"), detector=level_stack.LEVEL_STACK, note=notes.append)
    assert notes == []
    # ... but it is when the spec would dispatch elsewhere by default.
    elsewhere = spec(uses=["detector:ma.first_touch", *spec().uses])
    finders.dispatch(elsewhere, panel("AAA"), detector=level_stack.LEVEL_STACK, note=notes.append)
    assert len(notes) == 1 and "isn't among the spec's own detectors" in notes[0]


def test_panel_dates_that_match_no_bar_are_refused_not_silently_empty():
    shifted = panel("AAA").assign(date=lambda d: d["date"] + pd.Timedelta(hours=16))
    with pytest.raises(GroundingError, match="time zone or time-of-day"):
        find_level_stack(spec(), shifted, {"AAA": inputs([SR, FIB])}, progress=None)
    # One ticker with no bars on its panel dates is skipped, not the whole run.
    late = pd.DataFrame({"ticker": "BBB", "date": pd.bdate_range("2030-01-01", periods=5)})
    mixed = pd.concat([panel("AAA"), late], ignore_index=True)
    r = find_level_stack(spec(), mixed, {"AAA": inputs([SR, FIB]), "BBB": inputs([SR, FIB])}, progress=None)
    assert dates(r.matches) == [("AAA", DATES[TOUCH])]
    lines = {line.parameter: line.value for line in r.rubric}
    assert lines["universe"] == "1 of the panel's 2 tickers"
    assert lines["left out: no bar that can host a touch on their panel dates"] == "BBB"


def test_a_touched_level_deeper_than_the_width_heads_no_stack():
    deep_gap = ("gap", 98.5, 100.1, 50, 60)  # 1.6 ATR deep: can't fit in a 1-ATR stack
    assert run([deep_gap, FIB]).matches == ()
    assert dates(run([deep_gap, SR, FIB]).matches) == [("AAA", DATES[TOUCH])]  # the S/R heads one instead


def test_two_levels_of_one_kind_count_once():
    assert run([SR, ("sr_line", 99.5, 99.6, 50, 60)]).matches == ()


def test_a_level_too_far_below_the_top_is_a_width_near_miss():
    r = run([SR, WIDE_FIB])
    assert r.matches == () and [c.fails.split(":")[0] for c in r.near_misses] == ["stack width"]


def test_a_touch_short_of_the_proximity_is_a_proximity_near_miss():
    r = run([SR, FIB], touch_low=100.4)  # 0.4 ATR above the top: within 0.45, not 0.3
    assert r.matches == () and [c.fails.split(":")[0] for c in r.near_misses] == ["how close"]


def test_level_age_bounds_apply_to_every_level_and_ring_each_way():
    young = ("fib", 99.4, 99.4, TOUCH - 25, TOUCH - 20)  # 25 bars old: under 30, over 20
    r = run([SR, young])
    assert r.matches == () and [c.fails.split(":")[0] for c in r.near_misses] == ["level age"]
    assert "under your 30" in r.near_misses[0].fails
    old = ("fib", 99.4, 99.4, 0, 60)
    r = run([SR, old], spec_kw={"duration": Duration(min_bars=30, max_bars=120)})  # 150 old: over 120, under 180
    assert r.matches == () and "over your 120" in r.near_misses[0].fails


def test_a_recent_bullish_divergence_counts_as_a_kind():
    assert dates(run([SR], divergences=[TOUCH - 10]).matches) == [("AAA", DATES[TOUCH])]
    r = run([SR], divergences=[TOUCH - 50])  # 50 bars back: within 60, not 40
    assert r.matches == () and r.near_misses[0].fails.startswith("divergence")
    r = run([SR], divergences=[TOUCH + 1])  # confirmed after the touch: not known then
    assert r.matches == ()


def test_an_invalidated_divergence_does_not_count():
    i = inputs([SR], divergences=[TOUCH - 10])
    i.divergences.loc[0, "invalidated"] = DATES[TOUCH - 2]
    assert find_level_stack(spec(), panel("AAA"), {"AAA": i}, progress=None).matches == ()


def test_levels_count_as_they_stood_at_the_previous_close():
    late = ("fib", 99.4, 99.4, 40, TOUCH)  # first stands at the touch bar's own close
    assert run([SR, late]).matches == ()


def test_only_the_first_bar_of_a_touch_run_fires():
    r = run([SR, FIB], lows={TOUCH - 1: 100.1})  # the bar before already touched
    assert DATES[TOUCH] not in [c.date for c in r.matches]


def test_one_approach_into_a_stack_fires_once_not_again_on_the_next_level_down():
    # Bar TOUCH-1 touches the S/R (a stack with the Fibonacci level); bar TOUCH goes on to the
    # Fibonacci level, which with a gap under it is a stack of its own: the same approach.
    gap = ("gap", 99.0, 99.2, 50, 60)
    r = run([SR, FIB, gap], lows={TOUCH - 1: 100.1}, touch_low=99.5)
    assert dates(r.matches) == [("AAA", DATES[TOUCH - 1])]


def test_a_level_above_the_previous_close_is_not_support():
    above = ("fib", 105.2, 105.2, 40, 60)
    assert run([("sr_line", 99.8, 100.0, 50, 60), above]).matches == ()


def test_the_rubric_says_where_each_rule_came_from():
    lines = {r.parameter: r for r in run([SR, FIB]).rubric}
    assert lines["stack width"].source == "spec" and "1 ATR" in lines["stack width"].value
    assert lines["how close price must come"].source == "spec" and "0.3 ATR" in lines["how close price must come"].value
    assert lines["kinds needed"].source == "spec" and lines["level age"].source == "spec"
    assert lines["zone bottom"].source == "default"
    assert lines["invalidation (after entry): close below the zone bottom"].value == "NOT APPLIED"
    assert lines["universe"].value == "1 of the panel's 1 tickers"


def test_the_spec_mapping():
    p = plan(spec())
    assert set(p.kinds) == {"sr_line", "fib", "divergence", "avwap", "gap"}
    assert p.gap_kinds == ("classic", "fvg") and p.divergence_indicators == ("obv", "rsi")
    assert (p.params.width, p.params.proximity, p.params.age_min, p.params.age_max, p.params.count) == \
        (1.0, 0.3, 30, 400, 2)


@pytest.mark.parametrize("change, reason", [
    ({"timeframe": "weekly"}, "weekly"),
    ({"direction": "short"}, "long side"),
    ({"size": Size(normalisation="pct", max=2.0)}, "ATR"),
    ({"filters_needed": None}, "isn't complete"),
])
def test_refusals(change, reason):
    with pytest.raises(GroundingError, match=reason):
        plan(spec(**change))


def test_a_filter_with_its_own_settings_is_refused():
    s = spec()
    s.supporting_signals[0].settings = [Setting(name="window_years", value="8")]
    with pytest.raises(GroundingError, match="settings"):
        plan(s)


# ---------------------------------------------------------------- inputs from the detectors


def _walk(n=600, seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2015-01-01", periods=n)
    close = 40 * np.exp(np.cumsum(rng.normal(0.0003, 0.02, n)))
    open_ = close * np.exp(rng.normal(0, 0.015, n))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.008, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.008, n)))
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close,
                         "volume": rng.integers(10_000, 50_000, n).astype(float)}, index=idx)


@pytest.fixture(scope="module")
def walk():
    return _walk()


@pytest.fixture(scope="module")
def built(walk):
    return level_stack.ticker_inputs("RW", walk, None, walk.index[200], root=None,
                                     divergence_indicators=("rsi", "macd_hist", "obv"))


def test_inputs_divergences_equal_the_detectors_as_of_run(walk, built):
    from src.foundation.data_processing import db as raw_db
    from src.foundation.market_common.models import Timeframe
    from src.signals.divergences import detect as div_detect
    from src.signals.divergences.config import DivergenceConfig
    conn = raw_db.get_connection(":memory:")
    raw_db.create_tables(conn)
    raw_db.upsert_bars(conn, "bars_1d", "RW", raw_db.YFINANCE_SPLIT_ONLY, built.bars.assign(is_partial=0))
    config = DivergenceConfig(indicators=["rsi", "macd_hist", "obv"])
    seen = 0
    for t in built.bars.index[300::60]:
        found, _, _ = div_detect.detect(conn, "RW", Timeframe.DAILY, config, as_of=t)
        expected = sorted((pd.Timestamp(d.confirmed_at), d.indicator.value, round(d.p2_price, 9))
                          for d in found if d.direction.value == "bullish")
        mine = built.divergences[built.divergences["confirmed"] <= t]
        assert sorted(zip(mine["confirmed"], mine["indicator"], mine["p2_price"].round(9))) == expected, t
        seen += bool(expected)
    conn.close()
    assert seen, "fixture should have bullish divergences"


def test_inputs_gaps_are_the_unfilled_part_of_bullish_gaps(walk, built):
    from src.models.features import levels
    from src.signals.gaps.detect import detect_on_bars
    from src.signals.gaps.relevance import gap_states
    config = levels.default_configs()["gaps"]
    gaps, _ = detect_on_bars(built.bars, "RW", levels.DAILY, config)
    states = gap_states(built.bars, gaps, built.bars.index[199:], config)
    bullish = states[states["direction"] == "bullish"]
    mine = built.levels[built.levels["kind"] == "gap"]
    assert len(mine) == len(bullish) and len(states) > len(bullish)  # bearish gaps left out
    row = bullish.iloc[len(bullish) // 2]
    got = mine[(mine["date"] == row["date"]) & (mine["lo"] == row["zone_bottom"])]
    height = row["zone_top"] - row["zone_bottom"]
    assert np.isclose(got["hi"].iloc[0], row["zone_top"] - height * row["max_fill_pct"] / 100)


def test_inputs_keep_one_key_per_sr_line_across_weekly_snapshots(built):
    sr = built.levels[built.levels["kind"] == "sr_line"]
    assert not sr.duplicated(["date", "key"]).any()  # two lines on one day never share a key
    spans = sr.groupby("key")["date"].agg(lambda d: (d.max() - d.min()).days)
    assert (spans > 30).any()  # a line's key survives its zone's weekly drift


def test_the_chart_draws_a_band_whole_and_labels_levels_apart():
    from src.llm.strategy_spec import charts
    bars = inputs([SR]).bars.rename_axis("date").reset_index()
    window = charts.chart_window(bars, DATES[TOUCH], chart_from=DATES[40])
    span = tuple(DATES[50:TOUCH + 1])
    geometry = level_stack.StackGeometry(DATES[40], (99.8, 100.0), (
        level_stack.StackLine("band", span, (100.0,) * len(span), "band", 99.8, 100.0, DATES[50], 100, 0.2,
                              bottoms=(99.8,) * len(span)),
        level_stack.StackLine("line", span, (99.95,) * len(span), "line", 99.95, 99.95, DATES[50], 100, 0.25)),
        kinds=("fib", "sr_line"), atr=1.0)
    figure = charts.stack_chart(window, geometry, DATES[TOUCH], "t")
    band = next(t for t in figure.data if t.name == "band")
    assert band.fill == "toself" and min(band.y) == 99.8 and max(band.y) == 100.0  # its depth, not just its top
    labels = {t.text[0].strip(): t.y[0] for t in figure.data if getattr(t, "mode", None) == "text"}
    assert set(labels) == {"band · 100 bars old", "line · 100 bars old"}
    # 0.05 apart in price, nudged apart on the chart so neither hides the other.
    assert labels["band · 100 bars old"] - labels["line · 100 bars old"] > 0.05
    assert not figure.layout.showlegend


def test_the_chart_tables_the_finders_numbers_and_panes_the_divergence():
    from src.llm.strategy_spec import charts
    i = inputs([SR, FIB], divergences=[TOUCH - 10])
    r = find_level_stack(spec(), panel("AAA"), {"AAA": i}, progress=None)
    stack = r.matches[0].stack
    window = charts.chart_window(r.chart_bars["AAA"], DATES[TOUCH], chart_from=stack.start)
    figure = charts.stack_chart(window, stack, DATES[TOUCH], "t")
    table = next(t for t in figure.data if t.type == "table")
    rows = list(zip(*table.cells.values))
    by_name = {row[0]: row for row in rows}
    # Age from formation, the level top's depth below the zone top, how far the low stayed above it.
    assert by_name["sr_line"][2:] == ("100 bars (2015-03-13)", "0.00", "+0.20")
    assert by_name["fib"][2:] == ("110 bars (2015-02-27)", "0.60", "+0.80")
    assert by_name["bullish regular divergence (RSI)"][2] == f"confirmed 10 bars before ({DATES[TOUCH - 10].date()})"
    assert ("3 kinds stacked at 99.40–100.00 (0.60 ATR deep) · the touch bar's low stayed 0.20 ATR above its top"
            in figure.layout.title.text)
    assert "RSI" in [t.name for t in figure.data]  # the divergence's indicator in its own pane
    # The Fibonacci level's swing, start to end, and its 0% (the end) and 100% (the start) to the touch.
    traces = {t.name: t for t in figure.data}
    swing = traces["Fibonacci swing"]
    assert [pd.Timestamp(d) for d in swing.x] == [DATES[40], DATES[60]] and list(swing.y) == [110.0, 98.0]
    assert list(traces["Fibonacci 0%"].y) == [98.0, 98.0] and list(traces["Fibonacci 100%"].y) == [110.0, 110.0]
    assert pd.Timestamp(traces["Fibonacci 0%"].x[-1]) == DATES[TOUCH]


def test_two_levels_sharing_a_key_on_a_day_are_refused_naming_the_ticker(built):
    assert not built.levels.duplicated(["date", "key"]).any()  # the real detectors' keys
    i = inputs([SR, FIB])
    twin = i.levels.iloc[:1].assign(lo=95.0, hi=95.5)  # another level under the same key that day
    clashing = TickerInputs(i.bars, i.atr, pd.concat([i.levels, twin], ignore_index=True), i.divergences)
    with pytest.raises(GroundingError, match="AAA: two levels share a key"):
        find_level_stack(spec(), panel("AAA", "BBB"), {"AAA": clashing, "BBB": inputs([SR, FIB])}, progress=None)
    # A clash in a kind the spec doesn't stack never reaches a chart: not a refusal.
    no_sr = spec(supporting_signals=spec().supporting_signals[1:], filters_needed=2)
    find_level_stack(no_sr, panel("AAA"), {"AAA": clashing}, progress=None)


def test_inputs_for_a_ticker_too_young_for_some_detectors():
    young = _walk(n=120, seed=3)  # under the Fibonacci and divergence modules' 150 bars
    built = level_stack.ticker_inputs("YNG", young, None, young.index[20], root=None)
    assert not (built.levels["kind"] == "fib").any() and built.divergences.empty


def test_inputs_avwap_is_its_line_and_fib_only_retracements(built):
    from src.signals.avwap.compute import anchored_vwap
    avwap = built.levels[built.levels["kind"] == "avwap"]
    assert len(avwap) and (avwap["lo"] == avwap["hi"]).all()
    # The chart draws an AVWAP's path from its anchor (`level_stack._geometry`): the same line.
    for _, row in avwap.iloc[::max(len(avwap) // 50, 1)].iterrows():
        assert anchored_vwap(built.bars, row["formed"]).loc[row["date"]] == pytest.approx(row["lo"], rel=1e-9)
    assert set(built.levels["kind"]) <= {"sr_line", "fib", "avwap", "gap"}
    assert built.levels["key"].str.startswith("fib@").sum() and \
        built.levels.loc[built.levels["kind"] == "fib", "key"].str.contains("retracement_").all()


def test_dispatch_sends_a_stack_shaped_spec_here_and_nothing_else():
    assert is_level_stack(spec())
    assert finders.pick_finder(spec()) == level_stack.LEVEL_STACK
    ma = spec(uses=["detector:ma.first_touch"], supporting_signals=[])
    assert not is_level_stack(ma) and finders.pick_finder(ma) == "detector:ma.first_touch"
    no_price = spec(supporting_signals=[spec().supporting_signals[2]], filters_needed=1)
    assert not is_level_stack(no_price)  # a divergence alone has no level to touch
