"""Exploration runs for the SMT divergence study (no claims; see
docs/features/smt-divergence/DESIGN.md). Each subcommand writes one
markdown results file under docs/features/smt-divergence/results/.

    python -m src.signals.smt_divergence.explore data-analysis
"""

from __future__ import annotations

import argparse
import itertools
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from src.signals.smt_divergence import data as sd
from src.signals.smt_divergence.compare import matched_delta, pooled_delta
from src.signals.smt_divergence.detect import SmtParams, detect_pairs, true_range_atr
from src.signals.smt_divergence.outcomes import (
    ENTRY_LAG, event_forward_returns, event_relative_returns, trailing_beta, wide_forward_returns,
)

RESULTS = Path("docs/features/smt-divergence/results")
GRID = list(itertools.product([3, 5, 10], [2, 3], [0, 1, 3]))  # L, R, dt
HORIZONS = (5, 10, 20)


@dataclass
class Family:
    name: str
    a_low: pd.DataFrame
    b_low: pd.DataFrame
    a_high: pd.DataFrame
    b_high: pd.DataFrame
    a_close: pd.DataFrame
    a_atr: pd.DataFrame
    member: pd.DataFrame  # wide bool: A counts on this date
    spy_close: pd.Series | None = None  # for excess returns (stock families)
    a_delisted: np.ndarray | None = None  # per column: exits at its last close (outcomes.py)
    b_close: pd.DataFrame | None = None  # stock vs fund: each column's own fund, for fund-relative returns
    beta: pd.DataFrame | None = None  # trailing 252-day beta of A on B (outcomes.trailing_beta)


@dataclass
class Panel:
    bars: dict
    atr: pd.DataFrame
    intervals: dict
    funds: pd.DataFrame
    stocks: list[str]
    context: pd.DataFrame


def load_panel() -> Panel:
    raw, derived = sd.connect(sd.RAW_DB), sd.connect(sd.DERIVED_DB)
    stocks, intervals = sd.universe_tickers(raw)
    etfs = sorted(set(sd.INDEX_FUNDS) | set(sd.SECTOR_FUND.values()) | set(sd.INDUSTRY_FUND.values()))
    bars = sd.load_wide(raw, sorted(set(stocks) | set(etfs)))
    idx = bars["close"].index
    for k in bars:
        bars[k] = bars[k].reindex(idx)
    atr = true_range_atr(bars["high"], bars["low"], bars["close"])
    stocks = [s for s in stocks if s in bars["close"].columns and s not in etfs]
    return Panel(bars, atr, intervals, sd.fund_for_ticker(raw), stocks, sd.context_series(raw, derived))


def _pair_frames(panel: Panel, a_cols: list[str], b_cols: list[str], names: list[str]):
    out = {}
    for side, cols in (("a", a_cols), ("b", b_cols)):
        for f in ("low", "high", "close"):
            fr = panel.bars[f][cols].copy()
            fr.columns = names
            out[f"{side}_{f}"] = fr
    atr = panel.atr[a_cols].copy()
    atr.columns = names
    out["a_atr"] = atr
    return out


def build_families(panel: Panel) -> list[Family]:
    fams = []
    idx = panel.bars["close"].index
    # index pairs, both orders
    pairs = [(a, b) for a in sd.INDEX_FUNDS for b in sd.INDEX_FUNDS if a != b]
    fr = _pair_frames(panel, [a for a, _ in pairs], [b for _, b in pairs], [f"{a}|{b}" for a, b in pairs])
    member = pd.DataFrame(True, index=idx, columns=fr["a_low"].columns)
    fams.append(Family("index", fr["a_low"], fr["b_low"], fr["a_high"], fr["b_high"], fr["a_close"], fr["a_atr"], member))
    smember = sd.member_mask(idx, panel.stocks, panel.intervals)
    delisted = sd.delisted_flags(panel.bars["close"][panel.stocks], panel.intervals)
    # stock vs industry-or-sector fund
    fund = panel.funds["industry_fund"].reindex(panel.stocks)
    have = [s for s in panel.stocks if isinstance(fund.get(s), str) and fund[s] in panel.bars["close"].columns]
    fr = _pair_frames(panel, have, [fund[s] for s in have], have)
    fams.append(Family("stock_vs_fund", fr["a_low"], fr["b_low"], fr["a_high"], fr["b_high"],
                       fr["a_close"], fr["a_atr"], smember[have], panel.bars["close"]["SPY"],
                       delisted[have].to_numpy(), fr["b_close"],
                       trailing_beta(fr["a_close"], fr["b_close"])))
    # stock vs SPY
    fr = _pair_frames(panel, panel.stocks, ["SPY"] * len(panel.stocks), panel.stocks)
    fams.append(Family("stock_vs_spy", fr["a_low"], fr["b_low"], fr["a_high"], fr["b_high"],
                       fr["a_close"], fr["a_atr"], smember, panel.bars["close"]["SPY"],
                       delisted[panel.stocks].to_numpy()))
    return fams


def events(fam: Family, params: SmtParams) -> pd.DataFrame:
    """Bullish (lows) and bearish (highs) pairs, with entry-time fields.
    Kept only where A was a member on the signal date and the signal date
    is inside the development window."""
    parts = []
    for kind, a, b in (("low", fam.a_low, fam.b_low), ("high", fam.a_high, fam.b_high)):
        ev = detect_pairs(a, b, params, kind=kind)
        ev["kind"] = kind
        parts.append(ev)
    ev = pd.concat(parts, ignore_index=True)
    mem = fam.member.to_numpy()
    ev = ev[mem[ev["signal"], ev["col"]]]
    ev = ev[(ev["signal_date"] >= pd.Timestamp(sd.DEV_START)) & (ev["signal_date"] <= pd.Timestamp(sd.DEV_END))]
    close = fam.a_close.to_numpy()
    atr = fam.a_atr.to_numpy()
    n = close.shape[0]
    s, c = ev["signal"].to_numpy(), ev["col"].to_numpy()
    entry = s + ENTRY_LAG
    ok = entry < n
    ev = ev[ok].copy()
    s, c, entry = s[ok], c[ok], entry[ok]
    ev["atr_pct"] = atr[s, c] / close[s, c]
    # how far A has already come back off its swing by the entry close, in ATR
    ev["rebound_at_entry_atr"] = np.where(
        ev["kind"] == "low",
        (close[entry, c] - ev["a2"]) / atr[s, c],
        (ev["a2"] - close[entry, c]) / atr[s, c])
    ev["bars_t2_to_entry"] = entry - ev["t2"].to_numpy()
    ev["year"] = pd.DatetimeIndex(ev["signal_date"]).year
    spy = fam.spy_close.to_numpy() if fam.spy_close is not None else None
    for h in HORIZONS:
        r, ex = event_forward_returns(close, s, c, h, spy, fam.a_delisted)
        ev[f"ret_{h}"] = r
        ev[f"ret_{h}_atr"] = r / ev["atr_pct"].to_numpy()
        if ex is not None:
            ev[f"exret_{h}"] = ex
            ev[f"exret_{h}_atr"] = ex / ev["atr_pct"].to_numpy()
        if fam.b_close is not None:
            rel = event_relative_returns(close, fam.b_close.to_numpy(), fam.beta.to_numpy(), s, c, h,
                                         fam.a_delisted)
            ev[f"relret_{h}"] = rel
            ev[f"relret_{h}_atr"] = rel / ev["atr_pct"].to_numpy()
    return ev.reset_index(drop=True)


def forward_wide(fam: Family, h: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Unconditional baseline: for every (date t, column) with A a member at
    t, the h-bar return after the entry lag, in ATR(t) units; and in excess
    of SPY."""
    r, ex = wide_forward_returns(fam.a_close, h, fam.spy_close, fam.a_delisted)
    atr_pct = fam.a_atr / fam.a_close
    out_atr = r.where(fam.member) / atr_pct
    if ex is not None:
        return out_atr, ex.where(fam.member) / atr_pct
    return out_atr, None


def shape(x: pd.Series, dates: pd.Series) -> dict:
    """Mean with a date-clustered SE (per-date means, then across dates),
    plus the descriptive distribution shape (hit rate, win/loss magnitude
    ratio, skew -- invariant #10: description only)."""
    x = pd.Series(np.asarray(x, dtype=float))
    dates = pd.Series(np.asarray(dates))
    ok = x.notna()
    x, dates = x[ok], dates[ok]
    if len(x) == 0:
        return {"rows": 0, "dates": 0}
    per_date = x.groupby(dates.to_numpy()).mean()
    se = per_date.std(ddof=1) / np.sqrt(len(per_date)) if len(per_date) > 1 else np.nan
    pos, neg = x[x > 0], x[x < 0]
    return {
        "rows": f"{len(x):,}", "dates": f"{len(per_date):,}",
        "mean": f"{x.mean():+.3f}", "date-SE": f"{se:.3f}", "median": f"{x.median():+.3f}",
        "hit": f"{(x > 0).mean():.1%}",
        "win/loss": f"{pos.mean() / -neg.mean():.2f}" if len(neg) and len(pos) else "",
        "skew": f"{x.skew():+.2f}",
    }


def _variant_rows(ev: pd.DataFrame) -> dict[str, pd.DataFrame]:
    low, high = ev[ev["kind"] == "low"], ev[ev["kind"] == "high"]
    return {
        "bull_swing": low,
        "bull_20d": low[low["is_low_window"]],
        "bear_swing": high,
    }


def _count_line(df: pd.DataFrame) -> str:
    n, d = len(df), df["signal_date"].nunique()
    yrs = 12.0
    return f"{n:,} | {d:,} | {n / yrs:,.0f}"


def _md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def data_analysis() -> str:
    panel = load_panel()
    fams = build_families(panel)
    default = SmtParams()
    out = ["# Data analysis (exploration step 2)", "",
           "Exploration only; nothing here is a finding. Signal dates 2010-01-01 → 2021-12-31, "
           f"default settings L={default.left}, R={default.right}, Δt={default.match_window}. "
           "`smt` = B diverged (held a higher low / lower high); `control` = B confirmed. "
           "Rows = events; dates = distinct signal dates (the real sample size, events bunch).", ""]

    # coverage
    idx = panel.bars["close"].index
    dev = (idx >= sd.DEV_START)
    smem = fams[2].member[dev]
    ever = smem.any()
    fund_fam = fams[1]
    out += ["## Coverage", "",
            f"- Point-in-time S&P 500 / Nasdaq-100 members with total-return bars in the window: "
            f"{int(ever.sum()):,} tickers.",
            f"- Of those, with an industry or sector fund mapped: "
            f"{int(fund_fam.member[dev].any().sum()):,}. Industry fund used for "
            f"{int(panel.funds['industry'].map(sd.INDUSTRY_FUND).reindex(fund_fam.a_low.columns).notna().sum()):,}, "
            "sector SPDR for the rest. Unmapped = blank sector in `ticker_sector`.",
            f"- Average members per day: {smem.sum(axis=1).mean():,.0f}.", ""]

    all_ev = {}
    rows = []
    for fam in fams:
        ev = events(fam, default)
        all_ev[fam.name] = ev
        for vname, vdf in _variant_rows(ev).items():
            for label, sub in (("smt", vdf[vdf["is_smt"]]), ("control", vdf[~vdf["is_smt"]])):
                n, d = len(sub), sub["signal_date"].nunique()
                rows.append({"family": fam.name, "variant": vname, "side": label, "rows": f"{n:,}",
                             "dates": f"{d:,}", "rows/yr": f"{n / 12:,.0f}",
                             "smt share": "" if label == "control" else f"{n / max(len(vdf), 1):.0%}"})
    out += ["## Event counts (default settings)", "", _md_table(pd.DataFrame(rows)), ""]

    # clustering
    rows = []
    for name, ev in all_ev.items():
        sub = ev[(ev["kind"] == "low") & ev["is_smt"]]
        per_date = sub.groupby("signal_date").size().sort_values(ascending=False)
        top = per_date.head(max(1, len(per_date) // 20)).sum() / max(len(sub), 1)
        rows.append({"family": name, "dates": len(per_date), "median rows/date": f"{per_date.median():.0f}",
                     "max rows/date": int(per_date.max()) if len(per_date) else 0,
                     "share of rows on busiest 5% of dates": f"{top:.0%}"})
    out += ["## How events bunch (bull_swing, smt)", "", _md_table(pd.DataFrame(rows)), ""]

    # era and regime
    ctx = panel.context
    rows = []
    for name, ev in all_ev.items():
        sub = ev[ev["kind"] == "low"].copy()
        c = ctx.reindex(pd.DatetimeIndex(sub["signal_date"]))
        vr = c["vix_ratio"].to_numpy()
        sub["panic"] = np.where(np.isnan(vr), None, vr > 1)  # missing stays missing (dropped by groupby)
        sub["breadth"] = pd.cut(c["pct_above_sma50"].to_numpy(), [-1, 1 / 3, 2 / 3, 2],
                                labels=["low", "mid", "high"])
        sub["era"] = pd.cut(sub["year"], [2009, 2013, 2017, 2021], labels=["2010-13", "2014-17", "2018-21"])
        for col in ("era", "panic", "breadth"):
            for val, g in sub.groupby(col, observed=True):
                sm = g[g["is_smt"]]
                rows.append({"family": name, "split": col, "value": val,
                             "smt rows": f"{len(sm):,}", "smt dates": f"{sm['signal_date'].nunique():,}",
                             "smt share": f"{len(sm) / max(len(g), 1):.0%}"})
    out += ["## Splits (bull_swing): era, panic (VIX/VIX3M > 1), S&P breadth (% above 50-day MA, thirds)", "",
            "Breadth here is the stored `breadth` table, which is built from current-bar names only "
            "(see design note); used as context, not as a matching variable.", "",
            _md_table(pd.DataFrame(rows)), ""]

    # residual move
    rows = []
    for name, ev in all_ev.items():
        for vname, vdf in _variant_rows(ev).items():
            for label, sub in (("smt", vdf[vdf["is_smt"]]), ("control", vdf[~vdf["is_smt"]])):
                r = sub["rebound_at_entry_atr"]
                rows.append({"family": name, "variant": vname, "side": label,
                             "median bars swing→entry": f"{sub['bars_t2_to_entry'].median():.0f}",
                             "median move off swing by entry (ATR)": f"{r.median():.2f}",
                             "p75": f"{r.quantile(.75):.2f}"})
    out += ["## How much has already happened by the entry close", "",
            "Move of A's close at entry away from its swing extreme, in ATR (positive = in the "
            "signal's direction). The swing needs R bars to confirm and the entry is one bar later.", "",
            _md_table(pd.DataFrame(rows)), ""]

    # index-pair correlation
    rets = panel.bars["close"][sd.INDEX_FUNDS].pct_change()
    rows = []
    for a, b in itertools.combinations(sd.INDEX_FUNDS, 2):
        corr = rets[a].rolling(20).corr(rets[b])[dev]
        rows.append({"pair": f"{a}/{b}", "median 20d corr": f"{corr.median():.2f}",
                     "days below 0.75": f"{(corr < 0.75).mean():.1%}"})
    out += ["## Index pairs: 20-day return correlation (the original design's 0.75 switch)", "",
            _md_table(pd.DataFrame(rows)), ""]

    # grid counts
    rows = []
    for L, R, dt in GRID:
        p = replace(default, left=L, right=R, match_window=dt)
        line = {"L": L, "R": R, "Δt": dt}
        for fam in fams:
            ev = events(fam, p)
            sub = ev[(ev["kind"] == "low") & ev["is_smt"]]
            line[f"{fam.name} rows"] = f"{len(sub):,}"
            line[f"{fam.name} dates"] = f"{sub['signal_date'].nunique():,}"
        rows.append(line)
    out += ["## Counts over the settings grid (bull_swing, smt)", "", _md_table(pd.DataFrame(rows)), ""]
    return "\n".join(out)



def baseline() -> str:
    panel = load_panel()
    fams = build_families(panel)
    default = SmtParams()
    out = ["# Baseline (exploration step 3)", "",
           "Exploration only; nothing here is a finding. Forward returns from the close one bar "
           "after the signal (or after day t for the unconditional rows), over 5/10/20 bars, divided "
           "by ATR14 as a fraction of price at the signal date: 1.0 = one average daily range. "
           "`ex` = in excess of SPY over the same window. Mean with a date-clustered SE (per-date "
           "means, then across dates); hit rate, win/loss and skew are description only. "
           "Signal dates 2010-01-01 → 2021-12-31; windows that run past 2021-12-31 are dropped, "
           f"not filled. Default settings L={default.left}, R={default.right}, Δt={default.match_window}.", ""]
    dev_start = pd.Timestamp(sd.DEV_START)
    uncond_rows, ctrl_rows, rel_rows = [], [], []
    for fam in fams:
        ev = events(fam, default)
        ctrl = {"bull_swing control": ev[(ev["kind"] == "low") & ~ev["is_smt"]],
                "bear_swing control": ev[(ev["kind"] == "high") & ~ev["is_smt"]]}
        for h in HORIZONS:
            r_atr, ex_atr = forward_wide(fam, h)
            r_atr = r_atr[r_atr.index >= dev_start]
            cols = r_atr.columns
            if fam.name == "index":  # each fund appears once per partner: keep one copy
                firsts = ~pd.Index([c.split("|")[0] for c in cols]).duplicated()
                r_atr = r_atr.loc[:, firsts]
            stacked = r_atr.stack()
            uncond_rows.append({"family": fam.name, "h": h, "measure": "raw",
                                **shape(stacked, pd.Series(stacked.index.get_level_values(0)))})
            if ex_atr is not None:
                ex_atr = ex_atr[ex_atr.index >= dev_start]
                st = ex_atr.stack()
                uncond_rows.append({"family": fam.name, "h": h, "measure": "ex",
                                    **shape(st, pd.Series(st.index.get_level_values(0)))})
                same_date_mean = ex_atr.mean(axis=1)
            for name, sub in ctrl.items():
                d = sub["signal_date"].reset_index(drop=True)
                ctrl_rows.append({"family": fam.name, "set": name, "h": h, "measure": "raw",
                                  **shape(sub[f"ret_{h}_atr"].reset_index(drop=True), d)})
                if ex_atr is not None:
                    x = sub[f"exret_{h}_atr"].reset_index(drop=True)
                    ctrl_rows.append({"family": fam.name, "set": name, "h": h, "measure": "ex",
                                      **shape(x, d)})
                    rel = x - same_date_mean.reindex(pd.DatetimeIndex(d)).to_numpy()
                    rel_rows.append({"family": fam.name, "set": name, "h": h, **shape(rel, d)})
    out += ["## Unconditional: every member-day", "",
            "Index family: each of the 7 funds once (not once per partner).", "",
            _md_table(pd.DataFrame(uncond_rows)), "",
            "## Control events: A made the lower low (higher high) and B confirmed", "",
            "These are the comparison set for step 5. Bear rows are long returns: a bearish "
            "signal 'works' if these are negative.", "",
            _md_table(pd.DataFrame(ctrl_rows)), "",
            "## Control events minus the same-date average of all members (stock families, ex, ATR)", "",
            "How a confirmed lower low compares with an ordinary stock on the same day: the "
            "short-term-reversal baseline the SMT events must beat in step 5.", "",
            _md_table(pd.DataFrame(rel_rows)), ""]
    return "\n".join(out)



COST_BPS = 10  # round trip, large caps (moving-averages DESIGN §6.10 tiers)
BAND_BPS = 20  # draft kill band (DESIGN.md, "Hypothesis and draft kill criterion")


def reading(d, bear: bool) -> tuple[str, float, float]:
    """Three-verdict reading of a bps Delta, in the signal's own direction (a
    bear signal is a short, so its gain is -delta), with the CI ends in that
    direction. Dead first: a CI wholly inside the band rules out an effect
    big enough to matter (CLAUDE.md three-verdict rule), even if it also
    clears the cost."""
    sgn = -1.0 if bear else 1.0
    lo_dir, hi_dir = sorted((sgn * d.lo, sgn * d.hi))
    verdict = ("no CI (too few dates)" if np.isnan(d.lo) else
               "dead" if (-BAND_BPS < lo_dir and hi_dir < BAND_BPS) else
               "alive" if lo_dir > COST_BPS else
               "works against the signal" if hi_dir < 0 else
               "excludes 0, below cost" if lo_dir > 0 else "inconclusive")
    return verdict, lo_dir, hi_dir


def _rs_rank(panel: Panel) -> pd.DataFrame:
    """Cross-sectional percentile of the trailing 126-bar total return among
    members on each date (known at that date's close)."""
    close = panel.bars["close"][panel.stocks]
    mom = close / close.shift(126) - 1
    mem = sd.member_mask(close.index, panel.stocks, panel.intervals)
    return mom.where(mem).rank(axis=1, pct=True)


def _fmt(d) -> dict:
    return {"delta": f"{d.estimate:+.3f}", "95% CI": f"[{d.lo:+.3f}, {d.hi:+.3f}]",
            "events": f"{d.n_events:,}", "dates": f"{d.n_dates:,}", "matched": f"{d.coverage:.0%}"}


def measure(params: SmtParams | None = None, families=("index", "stock_vs_fund", "stock_vs_spy"),
            horizons=HORIZONS, context: bool = True) -> tuple[str, list[dict]]:
    params = params or SmtParams()
    panel = load_panel()
    fams = [f for f in build_families(panel) if f.name in families]
    rs = _rs_rank(panel)
    rs_pos = {c: i for i, c in enumerate(rs.columns)}
    rs_np = rs.to_numpy()
    sector = panel.funds["sector"]
    rows, raw_rows, shape_rows, cost_rows, ctx_rows, index_rows = [], [], [], [], [], []
    for fam in fams:
        ev = events(fam, params)
        if fam.name != "index":
            cpos = np.array([rs_pos.get(c, -1) for c in ev["column"]])
            r = np.where(cpos >= 0, rs_np[ev["signal"].to_numpy(), np.maximum(cpos, 0)], np.nan)
            ev["rs_bucket"] = np.floor(np.clip(r, 0, 0.9999) * 3)
            ev["sector"] = sector.reindex(ev["column"]).fillna("?").to_numpy()
        for vname, vdf in _variant_rows(ev).items():
            vdf = vdf.reset_index(drop=True)
            e = vdf["is_smt"].to_numpy()
            d = vdf["signal_date"].to_numpy()
            for h in horizons:
                if fam.name == "index":
                    y = vdf[f"ret_{h}_atr"].to_numpy()
                    p = pooled_delta(y, e, d)
                    index_rows.append({"variant": vname, "h": h, **_fmt(p)})
                    continue
                y = vdf[f"exret_{h}_atr"].to_numpy()
                yb = vdf[f"exret_{h}"].to_numpy() * 1e4
                p = pooled_delta(y, e, d)
                c1 = matched_delta(y, e, d.astype("datetime64[D]").astype(np.int64), d)
                key2 = (pd.Series(d).astype(str) + "|" + vdf["rs_bucket"].astype(str) + "|" + vdf["sector"]).to_numpy()
                ok = ~np.isnan(vdf["rs_bucket"].to_numpy())
                c2 = matched_delta(np.where(ok, y, np.nan), e, key2, d)
                c2b = matched_delta(np.where(ok, yb, np.nan), e, key2, d)
                key3 = (pd.Series(d).astype(str) + "|" + vdf["rs_bucket"].astype(str)).to_numpy()
                c3 = matched_delta(np.where(ok, y, np.nan), e, key3, d)
                c3b = matched_delta(np.where(ok, yb, np.nan), e, key3, d)
                line = {"family": fam.name, "variant": vname, "h": h,
                        "pooled": f"{p.estimate:+.3f}", "C1 date": f"{c1.estimate:+.3f} [{c1.lo:+.3f}, {c1.hi:+.3f}]",
                        "C2 date×rs×sector": f"{c2.estimate:+.3f} [{c2.lo:+.3f}, {c2.hi:+.3f}]",
                        "C2 events": f"{c2.n_events:,}", "C2 dates": f"{c2.n_dates:,}", "C2 matched": f"{c2.coverage:.0%}",
                        "C2r date×rs": f"{c3.estimate:+.3f} [{c3.lo:+.3f}, {c3.hi:+.3f}]",
                        "C2r dates": f"{c3.n_dates:,}", "C2r matched": f"{c3.coverage:.0%}"}
                rows.append(line)
                n_smt = int(e.sum())
                # verdict on the headline control (C2r), see reading()
                verdict, lo_dir, hi_dir = reading(c3b, vname.startswith("bear"))
                raw_rows.append({"family": fam.name, "variant": vname, "h": h,
                                 "C2 delta (bps)": f"{c2b.estimate:+.1f}",
                                 "C2 95% CI (bps)": f"[{c2b.lo:+.1f}, {c2b.hi:+.1f}]",
                                 "C2r delta (bps)": f"{c3b.estimate:+.1f}",
                                 "C2r 95% CI (bps)": f"[{c3b.lo:+.1f}, {c3b.hi:+.1f}]",
                                 "C2r reading vs ±20 bps band": verdict})
                if h == 10:
                    cost_rows.append({"family": fam.name, "variant": vname, "signals/yr": f"{n_smt / 12:,.0f}",
                                      "cost/trade (bps)": COST_BPS,
                                      "net at CI low (bps)": f"{lo_dir - COST_BPS:+.1f}",
                                      "net at CI high (bps)": f"{hi_dir - COST_BPS:+.1f}"})
                    sm = vdf[e]
                    shape_rows.append({"family": fam.name, "variant": vname, "set": "smt",
                                       **shape(sm["exret_10_atr"], sm["signal_date"])})
                    cm = vdf[~e]
                    shape_rows.append({"family": fam.name, "variant": vname, "set": "control",
                                       **shape(cm["exret_10_atr"], cm["signal_date"])})
                if context and h == 10 and vname == "bull_swing":
                    cx = panel.context.reindex(pd.DatetimeIndex(d))
                    splits = {
                        "panic (VIX/VIX3M>1)": np.where(np.isnan(cx["vix_ratio"].to_numpy()), "nan",
                                                        np.where(cx["vix_ratio"].to_numpy() > 1, "yes", "no")),
                        "breadth third": pd.cut(cx["pct_above_sma50"].to_numpy(), [-1, 1/3, 2/3, 2],
                                                labels=["low", "mid", "high"]).astype(str),
                        "era": pd.cut(vdf["year"], [2009, 2013, 2017, 2021],
                                      labels=["2010-13", "2014-17", "2018-21"]).astype(str).to_numpy(),
                    }
                    for sname, lab in splits.items():
                        for val in sorted(set(lab) - {"nan"}):  # missing context is left out, not "no"
                            m = lab == val
                            res = matched_delta(y[m], e[m], d[m].astype("datetime64[D]").astype(np.int64), d[m])
                            ctx_rows.append({"family": fam.name, "split": sname, "value": val, **_fmt(res)})
    text = ["# Measurement: SMT events against the control (exploration step 5)", "",
            "Exploration only; nothing here is a finding. Outcome: forward return in excess of SPY, in "
            "ATR units (1.0 = one average daily range), from the close one bar after the signal. Delta = "
            "SMT events minus control events (A's same lower low, B also broke down). "
            "**Pooled** = no matching (regimes differ, see data analysis); **C1** = within the same "
            "signal date; **C2** = within date × relative-strength third × sector (the headline). "
            "95% CIs: bootstrap over dates in blocks of 40 consecutive event dates, 2,000 draws. Dates = distinct signal dates of "
            "the matched events (effective N). "
            f"Settings L={params.left}, R={params.right}, Δt={params.match_window}. 2010–2021 only.", "",
            "**C2r** (date × relative-strength third, no sector) was added after the first run, for a "
            "structural reason, not a result: matching on sector puts most stocks against the *same* "
            "fund, whose swing is either a higher low or a lower low for all of them, so an SMT event "
            "and a control rarely share a stratum (C2 keeps ~20% of events). The same holds harder for "
            "stock vs SPY: on any date SPY's verdict is shared by every stock, so that family can't be "
            "date-matched at all (8–25% kept) and is description only, like the index pairs.", "",
            "## Stock families", "", _md_table(pd.DataFrame(rows)), "",
            "## The delta in basis points, against the draft kill band", "",
            "The reading uses C2r (the headline match), in the signal's own direction (bear rows "
            f"as a short). Checked in this order: dead = whole CI inside ±{BAND_BPS} bps; alive = "
            f"whole CI beyond the {COST_BPS} bps round-trip cost; works against the signal = whole "
            "CI on the wrong side of 0; excludes 0 but below cost; else inconclusive. No CI when "
            "the cell has too few dates for the bootstrap. Raw deltas: a working bearish signal is "
            "negative.", "",
            _md_table(pd.DataFrame(raw_rows)), "",
            "## Costs (10-day horizon)", "",
            f"Annual drag if every SMT signal were traded = signals/yr × {COST_BPS} bps. Net = the C2r "
            "(date × relative strength) delta's CI ends in the signal's own direction (bear rows as a short, so −delta) minus "
            "the cost per trade.", "",
            _md_table(pd.DataFrame(cost_rows)), "",
            "## Distribution shape, 10-day excess return in ATR (description only)", "",
            _md_table(pd.DataFrame(shape_rows)), ""]
    if index_rows:
        text += ["## Index pairs: pooled delta only (raw return in ATR; cannot be date-matched)", "",
                 _md_table(pd.DataFrame(index_rows)), ""]
    if ctx_rows:
        text += ["## Context splits: C1 delta, bull_swing, 10 days (description only)", "",
                 _md_table(pd.DataFrame(ctx_rows)), ""]
    return "\n".join(text), raw_rows



def _c2r(ev: pd.DataFrame, rs_np: np.ndarray, rs_pos: dict, h: int, bps: bool = False,
         outcome: str = "exret"):
    """C2r matched delta (date x relative-strength third). `outcome` picks
    the return: "exret" (in excess of SPY) or "relret" (minus beta x the
    stock's own fund)."""
    cpos = np.array([rs_pos.get(c, -1) for c in ev["column"]])
    r = np.where(cpos >= 0, rs_np[ev["signal"].to_numpy(), np.maximum(cpos, 0)], np.nan)
    bucket = np.floor(np.clip(r, 0, 0.9999) * 3)
    d = ev["signal_date"].to_numpy()
    y = ev[f"{outcome}_{h}"].to_numpy() * 1e4 if bps else ev[f"{outcome}_{h}_atr"].to_numpy()
    y = np.where(np.isnan(bucket), np.nan, y)
    key = (pd.Series(d).astype(str) + "|" + pd.Series(bucket).astype(str)).to_numpy()
    return matched_delta(y, ev["is_smt"].to_numpy(), key, d)


def grid() -> str:
    """Plateau check over the fixed L/R/dt grid, then an error-analysis cut
    of the default setting. Stock vs fund only (the one family that can be
    date-matched), C2r (date x relative-strength third)."""
    panel = load_panel()
    fam = [f for f in build_families(panel) if f.name == "stock_vs_fund"][0]
    rs = _rs_rank(panel)
    rs_pos = {c: i for i, c in enumerate(rs.columns)}
    rs_np = rs.to_numpy()
    rows = []
    default_ev = None
    for L, R, dt in GRID:
        p = replace(SmtParams(), left=L, right=R, match_window=dt)
        ev = events(fam, p)
        if (L, R, dt) == (5, 2, 3):
            default_ev = ev
        line = {"L": L, "R": R, "Δt": dt}
        for vname, kind in (("bull", "low"), ("bear", "high")):
            sub = ev[ev["kind"] == kind].reset_index(drop=True)
            for h in (5, 10):
                res = _c2r(sub, rs_np, rs_pos, h, bps=True)
                line[f"{vname} {h}d bps"] = f"{res.estimate:+.0f} [{res.lo:+.0f}, {res.hi:+.0f}]"
            line[f"{vname} dates"] = f"{res.n_dates:,}"
        rows.append(line)
    out = ["# Settings grid and error analysis (exploration step 6)", "",
           "Exploration only; nothing here is a finding. Stock vs industry/sector fund, delta = SMT "
           "events minus control in **bps** of 5- and 10-day return in excess of SPY, matched within "
           "date × relative-strength third (C2r, see measurement.md for why not sector), 95% CI by "
           "bootstrap over dates in blocks of 40 consecutive event dates. Bear: a working signal is negative. The grid was fixed "
           "before any result (DESIGN.md); the question is whether neighbouring settings agree, not "
           "which one is best. Dates = distinct signal dates of matched events at 10 days.", "",
           _md_table(pd.DataFrame(rows)), ""]

    # error analysis at the default setting: where do SMT events sit, and does
    # any slice behave differently? Description only.
    ev = default_ev[default_ev["kind"] == "low"].reset_index(drop=True)
    ind = panel.funds["industry"].map(sd.INDUSTRY_FUND).reindex(ev["column"]).notna().to_numpy()
    ev["fund_type"] = np.where(ind, "industry fund", "sector SPDR")
    ev["sweep_depth_atr"] = (ev["a1"] - ev["a2"]) / (ev["atr_pct"] * fam.a_close.to_numpy()[ev["signal"], ev["col"]])
    ev["depth third"] = pd.qcut(ev["sweep_depth_atr"], 3, labels=["shallow", "mid", "deep"]).astype(str)
    ev["gap"] = pd.cut(ev["t2"] - ev["t1"], [0, 10, 20, 60], labels=["≤10 bars", "11-20", "21-60"]).astype(str)
    ev["rebound third"] = pd.qcut(ev["rebound_at_entry_atr"], 3, labels=["small", "mid", "large"]).astype(str)
    cut_rows = []
    for col in ("fund_type", "depth third", "gap", "rebound third"):
        for val in sorted(ev[col].dropna().unique(), key=str):
            sub = ev[ev[col] == val].reset_index(drop=True)
            res = _c2r(sub, rs_np, rs_pos, 10, bps=True)
            cut_rows.append({"cut": col, "value": val, "smt rows": f"{int(sub['is_smt'].sum()):,}",
                             "delta 10d (bps)": f"{res.estimate:+.0f}", "95% CI": f"[{res.lo:+.0f}, {res.hi:+.0f}]",
                             "dates": f"{res.n_dates:,}", "matched": f"{res.coverage:.0%}"})
    out += ["## Error analysis: bull swing, default setting (L=5, R=2, Δt=3), 10 days", "",
            "Each slice compares SMT events with controls in the same slice. Sweep depth = how far A's "
            "second low went below the first, in ATR. Rebound = how far A had already come off the low "
            "by the entry close. Description only: these are 11 more looks.", "",
            _md_table(pd.DataFrame(cut_rows)), ""]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["data-analysis", "baseline", "measure", "grid"])
    args = ap.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if args.command == "data-analysis":
        text = data_analysis()
        (RESULTS / "data_analysis.md").write_text(text + "\n")
        print(text)
    elif args.command == "baseline":
        text = baseline()
        (RESULTS / "baseline.md").write_text(text + "\n")
        print(text)
    elif args.command == "measure":
        text, _ = measure()
        (RESULTS / "measurement.md").write_text(text + "\n")
        print(text)
    elif args.command == "grid":
        text = grid()
        (RESULTS / "grid.md").write_text(text + "\n")
        print(text)


if __name__ == "__main__":
    main()
