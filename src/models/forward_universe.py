"""The point-in-time universe for paper trading's new dates
(`docs/modeling/PREREGISTRATION.md` HT1, "Paper trading after the test" and
"Universe for new dates: SPY instead of IVV").

The S&P 500 membership table stops at `MEMBERSHIP_END` (HT1's data end), so a
forward cache takes its members from two places, never both on one date:

- through `MEMBERSHIP_END`: the membership table (`dataset.membership_rows`),
  as every earlier cache -- the training years;
- from `FORWARD_START`: SPY's recorded holdings files
  (`etf_holdings.py`), the members on date d being the equity lines of the
  file dated d, or of the latest file before d when d has none.

Dates between the two are in neither: membership is unreliable there and they
are not decision dates ("Dates"). Only the first file recorded for a date is
the record (`<as_of>.csv`); a later different one (`<as_of>.<hash>.csv`) is
kept beside it for the log, never read here. A forward cache can't end after
the last recorded file: past it there is no record of who was a member.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

MEMBERSHIP_END = pd.Timestamp("2026-08-18")    # HT1's data end: the membership table's last reliable day
FORWARD_START = pd.Timestamp("2026-11-20")     # the first trading day after HT1's result was committed (2026-11-19)
# "A day with no file uses the previous day's" covers a holiday or a missed day, not a stopped recorder.
MAX_RECORD_AGE = pd.Timedelta(days=7)
FLAG = "in_sp500"                             # dataset.INDEX_FLAGS["sp500"]: SPY holds the S&P 500
_RECORD = re.compile(r"^(\d{4}-\d{2}-\d{2})\.csv$")


def holdings_files(holdings_dir: Path) -> pd.Series:
    """as-of date -> its record (`<as_of>.csv`), sorted by date."""
    found = {pd.Timestamp(m.group(1)): p for p in Path(holdings_dir).iterdir() if (m := _RECORD.match(p.name))}
    if not found:
        raise ValueError(f"no holdings records (<YYYY-MM-DD>.csv) under {holdings_dir}")
    return pd.Series(found).sort_index()


def last_recorded(holdings_dir: Path) -> pd.Timestamp:
    return holdings_files(holdings_dir).index[-1]


def holdings_membership(holdings_dir: Path, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """(ticker, date, `FLAG`) rows for the dates of `calendar` from
    `FORWARD_START` on, each from the latest record dated on or before it.
    Refuses a date before the first record or after the last one."""
    files = holdings_files(holdings_dir)
    dates = pd.DatetimeIndex(calendar)
    dates = dates[dates >= FORWARD_START].sort_values().unique()
    if dates.empty:
        return pd.DataFrame({"ticker": pd.Series(dtype=object), "date": pd.Series(dtype="datetime64[ns]"),
                             FLAG: pd.Series(dtype=bool)})
    if dates[0] < files.index[0]:
        raise ValueError(f"{dates[0].date()} has no holdings record on or before it (first: {files.index[0].date()})")
    if dates[-1] > files.index[-1]:
        raise ValueError(f"{dates[-1].date()} is after the last holdings record ({files.index[-1].date()}): "
                         "end the build on or before it")
    which = files.index[files.index.searchsorted(dates, side="right") - 1]
    stale = dates[(dates - which) > MAX_RECORD_AGE]
    if len(stale):
        raise ValueError(f"{len(stale)} dates (first {stale[0].date()}) are more than {MAX_RECORD_AGE.days} days past "
                         "their latest holdings record: the recorder missed them, so their members aren't known")
    members = {d: pd.read_csv(files[d], usecols=["ticker"])["ticker"] for d in pd.unique(which)}
    parts = [pd.DataFrame({"ticker": members[w].to_numpy(), "date": d}) for d, w in zip(dates, which)]
    out = pd.concat(parts, ignore_index=True).assign(**{FLAG: True})
    out["date"] = out["date"].astype("datetime64[ns]")
    return out.sort_values(["ticker", "date"], ignore_index=True)


def membership(conn, holdings_dir: Path, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """`dataset.membership_rows`' frame for a forward cache: the table's rows
    through `MEMBERSHIP_END`, the holdings records' from `FORWARD_START`."""
    from src.models.dataset import membership_rows
    calendar = pd.DatetimeIndex(calendar)
    table = membership_rows(conn, ("sp500",), calendar[calendar <= MEMBERSHIP_END])
    out = pd.concat([table, holdings_membership(holdings_dir, calendar)], ignore_index=True)
    return out.sort_values(["ticker", "date"], ignore_index=True)


def membership_after(rows: pd.DataFrame, holdings_dir: Path, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """(ticker, date) member rows (e.g. a panel source's, from the table's
    intervals) cut at `MEMBERSHIP_END`, with the holdings records' rows for
    `calendar`'s dates from `FORWARD_START` added: so a still-open interval in
    the table doesn't carry its August 2026 members forward."""
    kept = rows.loc[rows["date"] <= MEMBERSHIP_END, ["ticker", "date"]]
    new = holdings_membership(holdings_dir, calendar)[["ticker", "date"]]
    return pd.concat([kept, new], ignore_index=True).drop_duplicates(ignore_index=True)


def spec(holdings_dir: Path) -> dict:
    """What a forward cache's manifest records about its universe."""
    files = holdings_files(holdings_dir)
    return {"holdings_dir": str(holdings_dir), "membership_end": str(MEMBERSHIP_END.date()),
            "forward_start": str(FORWARD_START.date()), "first_record": str(files.index[0].date()),
            "last_record": str(files.index[-1].date()), "n_records": len(files)}


def holdings_tickers(holdings_dir: Path, start: pd.Timestamp, end: pd.Timestamp) -> list[str]:
    """Every ticker in a record that could apply to a date in [start, end]
    (the latest record on or before `start` included)."""
    files = holdings_files(holdings_dir)
    first = files.index[files.index <= start]
    lo = first[-1] if len(first) else files.index[0]
    use = files[(files.index >= lo) & (files.index <= end)]
    return sorted(set().union(*(pd.read_csv(p, usecols=["ticker"])["ticker"] for p in use)))
