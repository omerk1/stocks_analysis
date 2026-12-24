import numpy as np
import pandas as pd
import pytest

from src.foundation.data_processing import db
from src.models import cli, dataset, forward_universe as fu

DAYS = pd.bdate_range("2025-01-02", "2026-12-11")


def _store(conn, ticker):
    close = 100 * np.exp(np.cumsum(np.random.default_rng(len(ticker)).normal(0, 0.01, len(DAYS))))
    for source in (db.YFINANCE_SPLIT_ONLY, db.YFINANCE):
        frame = pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close,
                              "volume": 1_000_000, "is_partial": 0}, index=DAYS)
        db.upsert_bars(conn, "bars_1d", ticker, source, frame)


@pytest.fixture
def conn():
    c = db.get_connection(":memory:")
    db.create_tables(c)
    for t in ("AAA", "OLD", "NEW"):
        _store(c, t)
    # The table's intervals stay open past its last reliable day: OLD left the index after it.
    db.replace_index_membership(c, "sp500", pd.DataFrame(
        [("AAA", "2019-01-01", None), ("OLD", "2019-01-01", None)], columns=["ticker", "start_date", "end_date"]))
    yield c
    c.close()


@pytest.fixture
def holdings(tmp_path):
    d = tmp_path / "spy"
    d.mkdir()
    pd.DataFrame({"ticker": ["AAA", "NEW"]}).to_csv(d / "2026-11-20.csv", index=False)
    pd.DataFrame({"ticker": ["AAA", "NEW"]}).to_csv(d / "2026-11-25.csv", index=False)
    pd.DataFrame({"ticker": ["AAA"]}).to_csv(d / "2026-12-01.csv", index=False)
    # a later, different file for a date: kept for the log, never the record
    pd.DataFrame({"ticker": ["AAA", "OLD"]}).to_csv(d / "2026-12-01.16562e0785ca.csv", index=False)
    (d / "fetch_log.csv").write_text("fetched_at\n")
    return d


def _members(u, ticker):
    return set(u.loc[u["ticker"] == ticker, "date"])


def test_members_from_the_table_then_the_records_and_none_in_between(conn, holdings):
    u = dataset.universe_mask(conn, "2026-01-02", "2026-12-01", open_holdout=True, forward_holdings=holdings)
    dates = pd.DatetimeIndex(sorted(u["date"].unique()))
    assert not ((dates > fu.MEMBERSHIP_END) & (dates < fu.FORWARD_START)).any()
    old = _members(u, "OLD")
    assert old and max(old) == fu.MEMBERSHIP_END            # not carried past the table's last day
    new = _members(u, "NEW")
    # the 11-20 record covers the days without one; NEW is gone from the 12-01 record
    assert min(new) == fu.FORWARD_START and max(new) == pd.Timestamp("2026-11-30")
    assert pd.Timestamp("2026-11-24") in new
    assert max(_members(u, "AAA")) == pd.Timestamp("2026-12-01")
    assert u["in_sp500"].all() and u.attrs["spec"]["forward"]["last_record"] == "2026-12-01"


def test_a_build_past_the_last_record_or_without_the_holdout_open_is_refused(conn, holdings):
    with pytest.raises(ValueError, match="after the last holdings record"):
        dataset.universe_mask(conn, "2026-01-02", "2026-12-11", open_holdout=True, forward_holdings=holdings)
    with pytest.raises(ValueError, match="holdout open"):
        dataset.universe_mask(conn, "2020-01-02", "2021-12-31", forward_holdings=holdings)


def test_a_date_long_past_its_record_is_refused(holdings):
    pd.DataFrame({"ticker": ["AAA"]}).to_csv(holdings / "2026-12-15.csv", index=False)
    with pytest.raises(ValueError, match="more than 7 days past"):
        fu.holdings_membership(holdings, pd.bdate_range("2026-12-01", "2026-12-15"))
    assert len(fu.holdings_membership(holdings, pd.bdate_range("2026-12-01", "2026-12-08"))) == 6


def test_panel_members_are_cut_at_the_table_end_too(holdings):
    rows = pd.DataFrame({"ticker": "OLD", "date": pd.to_datetime(["2026-08-18", "2026-08-19", "2026-11-23"])})
    out = fu.membership_after(rows, holdings, pd.DatetimeIndex(["2026-08-18", "2026-11-23"]))
    assert set(map(tuple, out[["ticker", "date"]].astype({"date": str}).to_numpy())) == {
        ("OLD", "2026-08-18"), ("AAA", "2026-11-23"), ("NEW", "2026-11-23")}


def test_the_command_line_end_is_a_forward_date_up_to_the_last_record(holdings):
    cli._check_open_end("2026-12-01", True, holdings)
    for end in ("2026-11-19", "2026-12-02"):
        with pytest.raises(SystemExit, match="--forward"):
            cli._check_open_end(end, True, holdings)
    with pytest.raises(SystemExit, match="registered holdout data end"):
        cli._check_open_end("2026-12-01", True)
