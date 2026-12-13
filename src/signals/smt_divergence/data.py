"""Loading for the SMT divergence study: total-return daily bars as wide
frames, the point-in-time universe, the stock -> fund mapping and the
context series. Nothing after DEV_END is ever read (repo invariant #1)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from src.foundation.market_common.price_basis import PriceBasis, resolve_sources
from src.signals.divergences.study_universe import DEV_END, DEV_START, membership_intervals

RAW_DB = Path("data/raw/market_data.sqlite")
DERIVED_DB = Path("data/derived/analysis.sqlite")

# Bars load from here so swings, ATR and the 126-day rank are defined by DEV_START.
LOAD_START = "2008-06-01"

INDEX_FUNDS = ["SPY", "DIA", "QQQ", "IWM", "RSP", "MDY", "IJR"]

SECTOR_FUND = {
    "Technology": "XLK", "Financial Services": "XLF", "Healthcare": "XLV",
    "Industrials": "XLI", "Consumer Cyclical": "XLY", "Consumer Defensive": "XLP",
    "Energy": "XLE", "Utilities": "XLU", "Basic Materials": "XLB",
    "Real Estate": "XLRE", "Communication Services": "XLC",
}

# Industries with a fund that tracks them more closely than the sector SPDR.
# Classification is today's, not point-in-time (a known limit, logged).
INDUSTRY_FUND = {
    "Semiconductors": "SMH", "Semiconductor Equipment & Materials": "SMH",
    "SEC SIC: Semiconductors & Related Devices": "SMH",
    "Banks - Regional": "KRE",
    "Biotechnology": "XBI",
    "Software - Application": "IGV", "Software - Infrastructure": "IGV",
    "Residential Construction": "ITB",
    "Building Products & Equipment": "XHB", "Building Materials": "XHB",
    "Specialty Retail": "XRT", "Apparel Retail": "XRT", "Home Improvement Retail": "XRT",
    "Internet Retail": "XRT", "Department Stores": "XRT", "Discount Stores": "XRT",
    "SEC SIC: Retail-Apparel & Accessory Stores": "XRT",
    "SEC SIC: Retail-Family Clothing Stores": "XRT", "SEC SIC: Retail-Variety Stores": "XRT",
    "Steel": "XME", "Aluminum": "XME", "Copper": "XME", "Coking Coal": "XME",
    "Other Industrial Metals & Mining": "XME",
    "SEC SIC: Steel Works, Blast Furnaces & Rolling Mills (Coke Ovens)": "XME",
    "Oil & Gas E&P": "XOP",
    "Railroads": "IYT", "Trucking": "IYT", "Airlines": "IYT",
    "Integrated Freight & Logistics": "IYT", "Marine Shipping": "IYT",
    "SEC SIC: Railroads, Line-Haul Operating": "IYT",
}


def connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def universe_tickers(raw: sqlite3.Connection) -> tuple[list[str], dict[str, list[tuple]]]:
    """Every price symbol that was an S&P 500 / Nasdaq-100 member at any
    time, delisted included, plus its membership intervals."""
    intervals = membership_intervals(raw)
    return sorted(intervals), intervals


def load_wide(raw: sqlite3.Connection, tickers: list[str], fields=("high", "low", "close"),
              start: str = LOAD_START, end: str = DEV_END,
              members: dict[str, set[str]] | None = None) -> dict[str, pd.DataFrame]:
    """Total-return OHLC as wide frames (date x ticker), each ticker from the
    one source `resolve_sources` picks (yfinance, Tiingo fallback for names
    yfinance lacks, whole-history disputes left out). `end` is capped at
    DEV_END. `members` (`price_basis.source_members`) skips the per-ticker
    source probe for callers loading thousands of tickers."""
    end = min(end, DEV_END)
    sources = resolve_sources(raw, tickers, PriceBasis.TOTAL_RETURN, fallback=True, members=members)
    frames = []
    for source in sorted(set(sources.values())):
        names = [t for t, s in sources.items() if s == source]
        for i in range(0, len(names), 400):
            chunk = names[i:i + 400]
            q = (f"SELECT ticker, substr(timestamp,1,10) AS date, {', '.join(fields)} FROM bars_1d "
                 f"WHERE source = ? AND ticker IN ({','.join('?' * len(chunk))}) "
                 "AND timestamp >= ? AND timestamp <= ?")
            frames.append(pd.read_sql_query(q, raw, params=[source, *chunk, start, end + "T23:59:59"]))
    long = pd.concat(frames, ignore_index=True)
    long["date"] = pd.to_datetime(long["date"])
    assert long["date"].max() <= pd.Timestamp(DEV_END), "holdout read"
    out = {}
    for f in fields:
        out[f] = long.pivot_table(index="date", columns="ticker", values=f, aggfunc="first").astype("float32")
    return out


def member_mask(index: pd.DatetimeIndex, columns: list[str], intervals: dict) -> pd.DataFrame:
    """Wide boolean: was the column's ticker an index member on that date."""
    out = pd.DataFrame(False, index=index, columns=columns)
    for t in columns:
        for s, e in intervals.get(t, ()):
            out.loc[(index >= s) & (index <= e), t] = True
    return out


def fund_for_ticker(raw: sqlite3.Connection) -> pd.DataFrame:
    """ticker -> sector, industry, sector fund, industry-or-sector fund."""
    df = pd.read_sql_query("SELECT ticker, sector, industry FROM ticker_sector", raw)
    df["sector_fund"] = df["sector"].map(SECTOR_FUND)
    df["industry_fund"] = df["industry"].map(INDUSTRY_FUND).fillna(df["sector_fund"])
    return df.set_index("ticker")


def context_series(raw: sqlite3.Connection, derived: sqlite3.Connection) -> pd.DataFrame:
    """Daily VIX / VIX3M ratio and S&P 500 equal-weight % above 50-day MA,
    through DEV_END."""
    macro = pd.read_sql_query(
        "SELECT series_id, date, value FROM macro_series WHERE series_id IN ('VIXCLS','VXVCLS') "
        "AND date <= ?", raw, params=[DEV_END])
    macro = macro.pivot_table(index="date", columns="series_id", values="value")
    macro.index = pd.to_datetime(macro.index)
    breadth = pd.read_sql_query(
        "SELECT date, pct_above_sma50 FROM breadth WHERE index_name='sp500' AND weighting='equal' "
        "AND date <= ?", derived, params=[DEV_END])
    breadth.index = pd.to_datetime(breadth.pop("date"))
    out = macro.join(breadth, how="outer")
    out["vix_ratio"] = out["VIXCLS"] / out["VXVCLS"]
    return out




def delisted_flags(close: pd.DataFrame, intervals: dict, end: str = DEV_END) -> pd.Series:
    """True for a ticker whose bars stop before `end` and whose index
    membership ended within a month of its last bar: it left the index
    because it stopped trading (delisted, acquired), so its last close is its
    exit. A ticker whose data just stops while it is still a member (a
    vendor gap) is not flagged and its later windows stay NaN."""
    last = close.apply(lambda s: s.last_valid_index())
    stop = pd.Timestamp(end) - pd.Timedelta(days=10)
    out = pd.Series(False, index=close.columns)
    for t, lb in last.items():
        if lb is None or pd.isna(lb) or lb >= stop:
            continue
        ends = [e for _, e in intervals.get(t, ()) if e != pd.Timestamp.max]
        out[t] = any(lb - pd.Timedelta(days=7) <= e <= lb + pd.Timedelta(days=31) for e in ends)
    return out


def liquid_member_mask(close: pd.DataFrame, volume: pd.DataFrame, top: int = 1000,
                       window: int = 60, min_periods: int = 40) -> pd.DataFrame:
    """Point-in-time liquid universe: on the first trading day of each month,
    the `top` tickers by median dollar volume (close x volume) over the
    `window` bars ending the day before, among tickers with a bar that day;
    membership holds for that month.
    Uses trailing data only, so a ticker that later delists is in while it
    traded. Close is total-return adjusted, so dollar volume is slightly off
    in level for dividend payers; it only ranks names against each other."""
    dv = (close.astype("float64") * volume.astype("float64")).where(close.notna() & (volume > 0))
    # a ticker must still be trading on the day before the month starts: the
    # rolling median stays defined for ~20 bars after a last bar, and a name
    # that just delisted must not take a slot for a month with no prices
    med = dv.rolling(window, min_periods=min_periods).median().where(dv.notna()).shift(1)
    idx = close.index
    first = pd.Series(idx.to_period("M"), index=idx).ne(pd.Series(idx.to_period("M"), index=idx).shift())
    rank = med[first.to_numpy()].rank(axis=1, ascending=False, method="first")
    pick = (rank <= top) & med[first.to_numpy()].notna()
    return pick.reindex(idx).ffill().fillna(False).astype(bool)


def common_stocks(raw: sqlite3.Connection) -> pd.DataFrame:
    """Every common-stock ticker in `tickers` (listed and delisted), with
    its delisting time where known."""
    df = pd.read_sql_query("SELECT ticker, active, delisted_utc FROM tickers WHERE type = 'CS'", raw)
    df["delisted_utc"] = pd.to_datetime(df["delisted_utc"], utc=True).dt.tz_localize(None).dt.normalize()
    return df.set_index("ticker")


def delisted_flags_listing(close: pd.DataFrame, listing: pd.DataFrame, end: str = DEV_END) -> pd.Series:
    """Like `delisted_flags`, but from the listing table instead of index
    membership: the bars stop before `end` and the ticker's recorded
    delisting falls within a month of its last bar."""
    last = close.apply(lambda s: s.last_valid_index())
    stop = pd.Timestamp(end) - pd.Timedelta(days=10)
    dl = listing["delisted_utc"].reindex(close.columns)
    ok = last.notna() & (last < stop) & dl.notna()
    near = (dl >= last - pd.Timedelta(days=7)) & (dl <= last + pd.Timedelta(days=31))
    return (ok & near).fillna(False).astype(bool)
