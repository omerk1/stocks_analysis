"""Power loop for the SMT divergence study (exploration only, no claims):
reruns of the stock-vs-fund cells aimed at a narrower CI, one subcommand
per look, each writing one markdown file under
docs/features/smt-divergence/results/.

    python -m src.signals.smt_divergence.power fund-relative
    python -m src.signals.smt_divergence.power earnings
    python -m src.signals.smt_divergence.power liquid
    python -m src.signals.smt_divergence.power delisting-gap
    python -m src.signals.smt_divergence.power final
"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from src.foundation.market_common.price_basis import PriceBasis, resolve_sources, source_members
from src.signals.smt_divergence import data as sd
from src.signals.smt_divergence.detect import SmtParams, true_range_atr
from src.signals.smt_divergence.outcomes import trailing_beta
from dataclasses import replace

from src.signals.smt_divergence.explore import (
    GRID, BAND_BPS, COST_BPS, ENTRY_LAG, HORIZONS, RESULTS, Family, _c2r, _md_table, _rs_rank, _variant_rows, build_families,
    events, load_panel, reading, shape,
)

VARIANTS = ("bull_swing", "bear_swing")


def _cell(res) -> str:
    if np.isnan(res.lo):
        return f"{res.estimate:+.1f} (no CI)"
    return f"{res.estimate:+.1f} [{res.lo:+.1f}, {res.hi:+.1f}]"


def _common(vdf: pd.DataFrame, h: int) -> pd.DataFrame:
    """Rows where both outcomes are defined at horizon h, so the ex-SPY and
    fund-relative deltas (and their CI widths) are read on the same events:
    the fund-relative return is NaN during the 126-bar beta warmup and where
    the fund has no bar, the ex-SPY one isn't."""
    return vdf[vdf[f"exret_{h}"].notna() & vdf[f"relret_{h}"].notna()].reset_index(drop=True)


def fund_relative() -> str:
    """Stock vs fund, default settings: C2r delta with the outcome in excess
    of SPY (as in measurement.md) next to the outcome net of beta x the
    stock's own fund, with CI widths."""
    panel = load_panel()
    fam = [f for f in build_families(panel) if f.name == "stock_vs_fund"][0]
    rs = _rs_rank(panel)
    rs_pos = {c: i for i, c in enumerate(rs.columns)}
    rs_np = rs.to_numpy()
    ev = events(fam, SmtParams())
    rows, atr_rows, spread_rows, shape_rows = [], [], [], []
    for vname, vdf in _variant_rows(ev).items():
        if vname not in VARIANTS:
            continue
        vdf = vdf.reset_index(drop=True)
        bear = vname.startswith("bear")
        for h in HORIZONS:
            both_ev = _common(vdf, h)
            spy = _c2r(both_ev, rs_np, rs_pos, h, bps=True, outcome="exret")
            rel = _c2r(both_ev, rs_np, rs_pos, h, bps=True, outcome="relret")
            _, lo_dir, hi_dir = reading(rel, bear)
            rows.append({
                "variant": vname, "h": h,
                "ex-SPY delta (bps)": _cell(spy), "ex-SPY width": f"{spy.hi - spy.lo:.0f}",
                "ex-SPY reading": reading(spy, bear)[0],
                "fund-relative delta (bps)": _cell(rel), "fund-rel width": f"{rel.hi - rel.lo:.0f}",
                "fund-rel reading": reading(rel, bear)[0],
                "dates": f"{rel.n_dates:,}", "matched": f"{rel.coverage:.0%}",
                "signals/yr": f"{rel.n_events / 12:,.0f}",
                f"fund-rel net at CI ends, {COST_BPS} bps": f"[{lo_dir - COST_BPS:+.0f}, {hi_dir - COST_BPS:+.0f}]",
            })
            spy_a = _c2r(both_ev, rs_np, rs_pos, h, outcome="exret")
            rel_a = _c2r(both_ev, rs_np, rs_pos, h, outcome="relret")
            atr_rows.append({"variant": vname, "h": h,
                             "ex-SPY (ATR)": f"{spy_a.estimate:+.3f} [{spy_a.lo:+.3f}, {spy_a.hi:+.3f}]",
                             "fund-relative (ATR)": f"{rel_a.estimate:+.3f} [{rel_a.lo:+.3f}, {rel_a.hi:+.3f}]"})
            both = vdf[[f"exret_{h}", f"relret_{h}"]].dropna() * 1e4
            spread_rows.append({"variant": vname, "h": h, "rows": f"{len(both):,}",
                                "sd ex-SPY (bps)": f"{both[f'exret_{h}'].std():.0f}",
                                "sd fund-relative (bps)": f"{both[f'relret_{h}'].std():.0f}",
                                "ratio": f"{both[f'relret_{h}'].std() / both[f'exret_{h}'].std():.2f}"})
            if h == 10:
                e = vdf["is_smt"].to_numpy()
                for label, sub in (("smt", vdf[e]), ("control", vdf[~e])):
                    shape_rows.append({"variant": vname, "set": label,
                                       **shape(sub["relret_10_atr"], sub["signal_date"])})
    beta = fam.beta.where(fam.member).stack()
    beta = beta[beta.index.get_level_values(0) >= pd.Timestamp("2010-01-01")]
    out = [
        "# Fund-relative outcome (power loop step 1)", "",
        "Exploration only; nothing here is a finding. Stock vs industry/sector fund, default settings "
        "(L=5, R=2, Δt=3), C2r match (date × relative-strength third), 95% CI by block bootstrap over "
        "dates (blocks of 40 event dates, 2,000 draws). Two outcomes for the same events:", "",
        "- **ex-SPY**: the stock's forward return minus SPY's (as in `measurement.md`).",
        "- **fund-relative**: the stock's forward return minus beta × its own fund's, beta = OLS "
        "beta of daily returns over the trailing 252 bars ending at the signal date (at least 126). "
        "Removes the sector move the SPY-excess outcome leaves in, which is noise for a "
        "stock-vs-fund question. It also changes the question slightly: 'does the stock beat its "
        "own fund', not 'does it beat the market'.", "",
        f"Reading: dead = whole CI inside ±{BAND_BPS} bps; alive = whole CI beyond the {COST_BPS} bps "
        "cost in the signal's direction (bear as a short); otherwise as in `measurement.md`. Width = "
        "CI high − low in bps. Dates = distinct signal dates of matched events (effective N).", "",
        f"Beta over member-days 2010–2021: median {beta.median():.2f}, "
        f"10–90% {beta.quantile(.1):.2f}–{beta.quantile(.9):.2f}.", "",
        "## C2r delta in bps", "", _md_table(pd.DataFrame(rows)), "",
        "## The same in ATR units", "", _md_table(pd.DataFrame(atr_rows)), "",
        "## Event-level spread of the two outcomes (all events, smt and control)", "",
        _md_table(pd.DataFrame(spread_rows)), "",
        "## Distribution shape, 10-day fund-relative return in ATR (description only)", "",
        _md_table(pd.DataFrame(shape_rows)), "",
    ]
    return "\n".join(out)


EARN_LOW_PAD = 2  # bars either side of A's swing low that count as "the low came from earnings"


def earnings_index(index: pd.DatetimeIndex, columns: list[str]) -> pd.DataFrame:
    """Wide bool (date x column): an earnings reaction day for that ticker,
    from raw `earnings_announcements.reaction_date` (read through DEV_END
    only). A reaction date off the trading calendar moves to the next
    trading day. Columns without any earnings rows are all False and are
    reported as uncovered by the caller."""
    raw = sd.connect(sd.RAW_DB)
    df = pd.read_sql_query(
        "SELECT ticker, reaction_date FROM earnings_announcements "
        "WHERE reaction_date IS NOT NULL AND reaction_date <= ?", raw, params=[sd.DEV_END])
    df = df[df["ticker"].isin(columns)]
    pos = index.searchsorted(pd.to_datetime(df["reaction_date"]))
    ok = pos < len(index)
    out = np.zeros((len(index), len(columns)), dtype=bool)
    cpos = pd.Index(columns).get_indexer(df["ticker"])
    out[pos[ok], cpos[ok]] = True
    return pd.DataFrame(out, index=index, columns=columns)


def earnings_flags(ev: pd.DataFrame, earn: np.ndarray, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Per event: (an earnings day within EARN_LOW_PAD bars of A's swing low
    t2, an earnings day inside the forward window entry+1 .. entry+h)."""
    n = earn.shape[0]
    cum = np.vstack([np.zeros((1, earn.shape[1]), dtype=np.int32), np.cumsum(earn, axis=0, dtype=np.int32)])
    c = ev["col"].to_numpy()
    t2 = ev["t2"].to_numpy()
    lo, hi = np.clip(t2 - EARN_LOW_PAD, 0, n), np.clip(t2 + EARN_LOW_PAD + 1, 0, n)
    at_low = (cum[hi, c] - cum[lo, c]) > 0
    entry = ev["signal"].to_numpy() + ENTRY_LAG
    lo, hi = np.clip(entry + 1, 0, n), np.clip(entry + h + 1, 0, n)
    in_fwd = (cum[hi, c] - cum[lo, c]) > 0
    return at_low, in_fwd


def earnings() -> str:
    """Stock vs fund, default settings: do lower lows made on earnings news,
    or earnings inside the holding window, change the delta? Restricted to
    tickers with earnings rows; compares all covered events with the
    earnings-free ones."""
    panel = load_panel()
    fam = [f for f in build_families(panel) if f.name == "stock_vs_fund"][0]
    rs = _rs_rank(panel)
    rs_pos = {c: i for i, c in enumerate(rs.columns)}
    rs_np = rs.to_numpy()
    cols = list(fam.a_close.columns)
    earn = earnings_index(fam.a_close.index, cols)
    earn_np = earn.to_numpy()
    has = earn_np.any(axis=0)
    first = np.where(has, np.argmax(earn_np, axis=0), earn_np.shape[0])
    last = np.where(has, earn_np.shape[0] - 1 - np.argmax(earn_np[::-1], axis=0), -1)
    ev = events(fam, SmtParams())
    cov_rows, rows = [], []
    for vname, vdf in _variant_rows(ev).items():
        if vname not in VARIANTS:
            continue
        vdf = vdf.reset_index(drop=True)
        # an event is covered only inside its ticker's span of earnings rows:
        # before the first or after the last one, "no earnings" is unknown
        c = vdf["col"].to_numpy()
        cov = (first[c] <= vdf["t2"].to_numpy() - EARN_LOW_PAD) & (last[c] >= vdf["signal"].to_numpy())
        e = vdf["is_smt"].to_numpy()
        cov_rows.append({"variant": vname, "smt events": f"{int(e.sum()):,}",
                         "smt covered": f"{cov[e].mean():.0%}", "control covered": f"{cov[~e].mean():.0%}"})
        vdf = vdf[cov].reset_index(drop=True)
        e = vdf["is_smt"].to_numpy()
        bear = vname.startswith("bear")
        for h in HORIZONS:
            at_low, in_fwd = earnings_flags(vdf, earn_np, h)
            if h == HORIZONS[0]:
                cov_rows[-1].update({"smt low on earnings": f"{at_low[e].mean():.0%}",
                                     "control low on earnings": f"{at_low[~e].mean():.0%}"})
            sets = {"all covered": np.ones(len(vdf), bool), "low not on earnings": ~at_low,
                    "no earnings at low or in window": ~at_low & ~in_fwd}
            for sname, m in sets.items():
                sub = _common(vdf[m], h)
                line = {"variant": vname, "h": h, "set": sname,
                        "smt share kept": f"{m[e].mean():.0%}"}
                for outcome, label in (("exret", "ex-SPY"), ("relret", "fund-rel")):
                    res = _c2r(sub, rs_np, rs_pos, h, bps=True, outcome=outcome)
                    line[f"{label} (bps)"] = _cell(res)
                    line[f"{label} reading"] = reading(res, bear)[0]
                line["dates"] = f"{res.n_dates:,}"
                rows.append(line)
    out = [
        "# Earnings check (power loop step 2)", "",
        "Exploration only; nothing here is a finding. Stock vs industry/sector fund, default settings, "
        "C2r match (date × relative-strength third), bps, 95% CI by block bootstrap over dates. "
        "Earnings days = raw `earnings_announcements.reaction_date` (the first session that can react "
        "to the report), read through 2021-12-31 only. An event's low counts as 'on earnings' if an "
        f"earnings day falls within {EARN_LOW_PAD} bars of A's second swing low; 'in window' = an "
        "earnings day between the bar after entry and the window's end. Both events and controls are "
        "filtered the same way, then re-matched. Only events inside their ticker's span of earnings "
        "rows count as covered (from the first reaction date before the low to the last one on or "
        "after the signal): outside it, 'no earnings' would just mean no data. Removing events by what "
        "happens *inside* the window is not tradeable as is (earnings dates are known ahead, but the "
        "filter is an analysis cut, not a rule) and shrinks the 20-day sets the most.", "",
        "## Coverage and how often the low came on earnings", "", _md_table(pd.DataFrame(cov_rows)), "",
        "## Delta with earnings-touched events removed", "", _md_table(pd.DataFrame(rows)), "",
    ]
    return "\n".join(out)


LIQUID_TOP = 1000


def liquid_family() -> tuple[Family, pd.DataFrame, dict]:
    """Stock vs industry/sector fund over the point-in-time liquid universe
    (top LIQUID_TOP common stocks by trailing dollar volume, monthly), with
    its own relative-strength rank and listing-based delisting exits.
    Returns the family, the RS rank frame and a few coverage counts."""
    raw = sd.connect(sd.RAW_DB)
    members = source_members(raw, PriceBasis.TOTAL_RETURN, fallback=True)
    listing = sd.common_stocks(raw)
    have_bars = set().union(*members.values())
    stocks = sorted(set(listing.index) & have_bars)
    etfs = sorted(set(sd.INDEX_FUNDS) | set(sd.SECTOR_FUND.values()) | set(sd.INDUSTRY_FUND.values()))
    bars = sd.load_wide(raw, stocks + etfs, fields=("high", "low", "close", "volume"), members=members)
    idx = bars["close"].index
    for k in bars:
        bars[k] = bars[k].reindex(idx)
    stocks = [t for t in stocks if t in bars["close"].columns and t not in etfs]
    liquid = sd.liquid_member_mask(bars["close"][stocks], bars["volume"][stocks], top=LIQUID_TOP)
    funds = sd.fund_for_ticker(raw)
    fund = funds["industry_fund"].reindex(stocks)
    have = [t for t in stocks if isinstance(fund.get(t), str) and fund[t] in bars["close"].columns
            and liquid[t].any()]
    b = [fund[t] for t in have]
    close = bars["close"][have]
    atr = true_range_atr(bars["high"][have], bars["low"][have], close)
    b_close = bars["close"][b].set_axis(have, axis=1)
    delisted = sd.delisted_flags_listing(close, listing)
    member = liquid[have]
    fam = Family("stock_vs_fund_liquid", bars["low"][have], bars["low"][b].set_axis(have, axis=1),
                 bars["high"][have], bars["high"][b].set_axis(have, axis=1), close, atr, member,
                 bars["close"]["SPY"], delisted.to_numpy(), b_close, trailing_beta(close, b_close))
    mom = close / close.shift(126) - 1
    rs = mom.where(member).rank(axis=1, pct=True)
    dev = idx >= pd.Timestamp(sd.DEV_START)
    unmapped = [t for t in stocks if liquid[t][dev].any() and t not in have]
    index_members = set(sd.universe_tickers(raw)[0])
    ever = member[dev].any()
    counts = {
        "common stocks with bars": len(stocks),
        "ever in the liquid top 1,000 (2010–21), fund mapped": int(ever.sum()),
        "ever liquid but no sector/fund (left out)": len(unmapped),
        "members per day with a fund (mean)": f"{member[dev].sum(axis=1).mean():,.0f}",
        "of the ever-liquid, flagged delisted (exit at last close)": int(delisted[ever[ever].index].sum()),
        "of the ever-liquid, ever an S&P 500 / Nasdaq-100 member": len(set(ever[ever].index) & index_members),
    }
    return fam, rs, counts


def liquid() -> str:
    """The main cells rerun over the liquid universe, both outcomes."""
    fam, rs, counts = liquid_family()
    rs_pos = {c: i for i, c in enumerate(rs.columns)}
    rs_np = rs.to_numpy()
    ev = events(fam, SmtParams())
    rows, cnt_rows = [], []
    for vname, vdf in _variant_rows(ev).items():
        if vname not in VARIANTS:
            continue
        vdf = vdf.reset_index(drop=True)
        e = vdf["is_smt"].to_numpy()
        cnt_rows.append({"variant": vname, "smt events": f"{int(e.sum()):,}",
                         "smt dates": f"{vdf.loc[e, 'signal_date'].nunique():,}",
                         "control events": f"{int((~e).sum()):,}",
                         })
        bear = vname.startswith("bear")
        for h in HORIZONS:
            line = {"variant": vname, "h": h}
            both_ev = _common(vdf, h)
            for outcome, label in (("exret", "ex-SPY"), ("relret", "fund-rel")):
                res = _c2r(both_ev, rs_np, rs_pos, h, bps=True, outcome=outcome)
                line[f"{label} (bps)"] = _cell(res)
                line[f"{label} width"] = f"{res.hi - res.lo:.0f}"
                line[f"{label} reading"] = reading(res, bear)[0]
            line["dates"] = f"{res.n_dates:,}"
            line["matched"] = f"{res.coverage:.0%}"
            if h == 10:
                verdict, lo_dir, hi_dir = reading(res, bear)
                cnt_rows[-1]["matched smt signals/yr (10d)"] = f"{res.n_events / 12:,.0f}"
                cnt_rows[-1]["net at fund-rel 10d CI (bps)"] = f"[{lo_dir - COST_BPS:+.0f}, {hi_dir - COST_BPS:+.0f}]"
            rows.append(line)
    out = [
        "# Bigger universe: point-in-time liquid top 1,000 (power loop step 3)", "",
        "Exploration only; nothing here is a finding. Universe: every common stock in `tickers` "
        "(listed and delisted) with total-return bars; on the first trading day of each month, the "
        "1,000 with the highest median dollar volume over the 60 bars ending the day before, held for "
        "the month (trailing data only). Stock vs its industry/sector fund as before (today's "
        "classification, names without a sector left out). Delisted names exit at their last close "
        "when the listing table records a delisting within a month of the last bar. Relative "
        "strength = 126-bar return percentile within this universe. Default settings, C2r match "
        "(date × relative-strength third), bps, 95% CI by block bootstrap over dates (blocks of 40). "
        f"Index-universe numbers for comparison: `fund_relative.md`. Cost {COST_BPS} bps a trade; "
        f"band ±{BAND_BPS} bps. Names outside the S&P 500 are smaller and costlier to trade than "
        "the 10 bps large-cap tier assumes.", "",
        "**Survivorship caveat:** `bars_1d` holds total-return bars for 4,145 of the 11,930 common stocks in `tickers`; most of the missing ones are delisted. Only 70 of the 1,841 ever-liquid names are flagged delisted, far fewer than 12 years of turnover in a top-1,000 list implies, so this universe leans to names that survived to be fetched. Events and controls are matched on the same date, so the bias hits both sides, but it is not the point-in-time universe the index study uses.", "",
        "## Coverage", "", *[f"- {k}: {v:,}" if isinstance(v, int) else f"- {k}: {v}" for k, v in counts.items()], "",
        "## Events", "", _md_table(pd.DataFrame(cnt_rows)), "",
        "## C2r delta in bps", "", _md_table(pd.DataFrame(rows)), "",
    ]
    return "\n".join(out)


def final() -> str:
    """The best-powered combination (liquid universe, fund-relative outcome,
    chosen in steps 1-3 by CI width): the main cells with costs and shape,
    then the fixed 18-setting grid as the plateau check."""
    fam, rs, counts = liquid_family()
    rs_pos = {c: i for i, c in enumerate(rs.columns)}
    rs_np = rs.to_numpy()
    ev = events(fam, SmtParams())
    rows, cost_rows, shape_rows = [], [], []
    for vname, vdf in _variant_rows(ev).items():
        vdf = vdf.reset_index(drop=True)
        e = vdf["is_smt"].to_numpy()
        bear = vname.startswith("bear")
        for h in HORIZONS:
            res = _c2r(vdf, rs_np, rs_pos, h, bps=True, outcome="relret")
            atr = _c2r(vdf, rs_np, rs_pos, h, outcome="relret")
            verdict, lo_dir, hi_dir = reading(res, bear)
            rows.append({"variant": vname, "h": h, "delta (bps)": _cell(res),
                         "delta (ATR)": f"{atr.estimate:+.3f} [{atr.lo:+.3f}, {atr.hi:+.3f}]",
                         "events": f"{res.n_events:,}", "dates": f"{res.n_dates:,}",
                         "matched": f"{res.coverage:.0%}", "reading": verdict})
            if h == 10:
                for cost in (COST_BPS, 2 * COST_BPS):
                    cost_rows.append({"variant": vname, "matched signals/yr": f"{res.n_events / 12:,.0f}",
                                      "cost/trade (bps)": cost,
                                      "net at CI low (bps)": f"{lo_dir - cost:+.0f}",
                                      "net at CI high (bps)": f"{hi_dir - cost:+.0f}"})
                for label, sub in (("smt", vdf[e]), ("control", vdf[~e])):
                    shape_rows.append({"variant": vname, "set": label,
                                       **shape(sub["relret_10_atr"], sub["signal_date"])})
    grid_rows, bear10 = [], []
    for L, R, dt in GRID:
        gev = events(fam, replace(SmtParams(), left=L, right=R, match_window=dt))
        line = {"L": L, "R": R, "Δt": dt}
        for vname, kind in (("bull", "low"), ("bear", "high")):
            sub = gev[gev["kind"] == kind].reset_index(drop=True)
            for h in (5, 10):
                res = _c2r(sub, rs_np, rs_pos, h, bps=True, outcome="relret")
                line[f"{vname} {h}d"] = _cell(res)
                if vname == "bear" and h == 10:
                    bear10.append(res)
                line[f"{vname} {h}d reading"] = reading(res, vname == "bear")[0]
            line[f"{vname} dates"] = f"{res.n_dates:,}"
        grid_rows.append(line)
    out = [
        "# Final measurement: liquid universe, fund-relative outcome (power loop step 5)", "",
        "Exploration only; nothing here is a finding. Chosen by CI width in steps 1–3, not by the "
        "estimate: the point-in-time liquid top-1,000 universe (`liquid_universe.md`, survivorship "
        "caveat there) and the outcome net of beta × the stock's own fund (`fund_relative.md`). "
        "Stock vs industry/sector fund, C2r match (date × relative-strength third), 95% CI by block "
        "bootstrap over dates (blocks of 40 event dates). Reading as before: dead = whole CI inside "
        f"±{BAND_BPS} bps; alive = whole CI beyond the {COST_BPS} bps cost in the signal's direction "
        "(bear as a short).", "",
        "## Main cells (default L=5, R=2, Δt=3)", "", _md_table(pd.DataFrame(rows)), "",
        "## Costs (10-day horizon)", "",
        f"CI ends in the signal's own direction minus the cost per trade. {COST_BPS} bps is the "
        f"large-cap tier; this universe reaches into mid caps, so {2 * COST_BPS} bps is shown too.", "",
        _md_table(pd.DataFrame(cost_rows)), "",
        "## Distribution shape, 10-day fund-relative return in ATR (description only)", "",
        _md_table(pd.DataFrame(shape_rows)), "",
        "## Plateau check: the fixed 18-setting grid", "",
        "Bps, fund-relative, C2r. Bear: a working signal is negative; its reading is as a short. "
        "Bear 10d: negative in {neg} of {n} settings, CI wholly below 0 in {below}. The question is whether neighbours agree, not which cell is best. Dates = "
        "matched dates at 10 days.", "",
        _md_table(pd.DataFrame(grid_rows)), "",
    ]
    text = "\n".join(out)
    return text.replace("{neg}", str(sum(r.estimate < 0 for r in bear10))).replace(
        "{n}", str(len(bear10))).replace("{below}", str(sum(r.hi < 0 for r in bear10)))


def delisting_gap() -> str:
    """Index members 2010-2021 with no total-return bars, how many member-days
    they are, and what the existing Tiingo ingest decided about each
    (`tiingo_listings`). Reads membership and listing tables only."""
    from src.foundation.data_processing import bulk_tiingo_ingest as bti

    raw = sd.connect(sd.RAW_DB)
    tick, iv = sd.universe_tickers(raw)
    src = resolve_sources(raw, tick, PriceBasis.TOTAL_RETURN, fallback=True)
    idx = pd.bdate_range(sd.DEV_START, sd.DEV_END)
    mm = sd.member_mask(idx, tick, iv)
    ever = mm.any()
    members = ever[ever].index
    nobars = [t for t in members if t not in src]
    missing = mm[nobars].sum(axis=1)
    listing = pd.read_sql_query("SELECT ticker, status FROM tiingo_listings", raw).set_index("ticker")["status"]
    status = pd.Series({t: listing.get(t, "not a Tiingo target") for t in nobars}, dtype=object)
    targets = bti.targets(raw, "2009-01-01")
    unchecked = sorted(set(targets["ticker"]) - set(listing.index))
    by_year = missing.groupby(idx.year).mean()
    st_rows = [{"Tiingo ingest decision": k, "members": v,
                "examples": ", ".join(sorted(status[status == k].index)[:8])}
               for k, v in status.value_counts().items()]
    out = [
        "# Delisting gap (power loop step 4)", "",
        "Exploration only. Which S&P 500 / Nasdaq-100 members of 2010–2021 have no total-return "
        "bars (yfinance, or the Tiingo fallback), and whether the existing Tiingo ingest "
        "(`bulk_tiingo_ingest`) could still fill them. Membership and listing tables only; no prices read.", "",
        f"- Members at any time 2010–2021: {len(members):,}; without bars: {len(nobars):,}.",
        f"- Member-days without bars: {missing.sum() / mm.sum().sum():.1%} of all member-days.",
        f"- Tiingo ingest targets: {len(targets):,}, every one already decided "
        f"({len(unchecked)} unchecked).", "",
        "## Missing members per day, by year", "",
        _md_table(pd.DataFrame({"year": by_year.index, "missing members/day": by_year.round(0).astype(int)})), "",
        "## Why each one has no bars", "", _md_table(pd.DataFrame(st_rows)), "",
        "'not a Tiingo target' = the ingest never considered the name (it selects members with no "
        "yfinance bars that `ticker_renames` couldn't map); why these six have no usable bars wasn't "
        "checked here (DD is a whole-history yfinance dispute, done.md #196).", "",
        "**Can the existing tools fill them?** No. Every ingest target is already decided, and each "
        "rejection is a rule that guards against storing another company's prices (reused symbols, "
        "names that don't match, too few bars). Filling more would need new matching rules or hand-"
        "entered names — a data decision for the owner, not part of this loop. The gap is recorded "
        "as a limit: it is largest in 2010–13 and is mostly acquired or failed companies, so both "
        "universes lean to survivors early on; events and controls are matched on the same date, "
        "so it biases both sides, not the delta directly.", "",
    ]
    return "\n".join(out)


COMMANDS = {"fund-relative": ("fund_relative.md", fund_relative),
            "earnings": ("earnings.md", earnings),
            "liquid": ("liquid_universe.md", liquid),
            "delisting-gap": ("delisting_gap.md", delisting_gap),
            "final": ("final.md", final)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=sorted(COMMANDS))
    args = ap.parse_args()
    fname, fn = COMMANDS[args.command]
    RESULTS.mkdir(parents=True, exist_ok=True)
    text = fn()
    (RESULTS / fname).write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
