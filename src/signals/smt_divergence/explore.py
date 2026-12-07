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
from src.signals.smt_divergence.detect import SmtParams, detect_pairs, true_range_atr

RESULTS = Path("docs/features/smt-divergence/results")
GRID = list(itertools.product([3, 5, 10], [2, 3], [0, 1, 3]))  # L, R, dt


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
    # stock vs industry-or-sector fund
    fund = panel.funds["industry_fund"].reindex(panel.stocks)
    have = [s for s in panel.stocks if isinstance(fund.get(s), str) and fund[s] in panel.bars["close"].columns]
    fr = _pair_frames(panel, have, [fund[s] for s in have], have)
    fams.append(Family("stock_vs_fund", fr["a_low"], fr["b_low"], fr["a_high"], fr["b_high"],
                       fr["a_close"], fr["a_atr"], smember[have]))
    # stock vs SPY
    fr = _pair_frames(panel, panel.stocks, ["SPY"] * len(panel.stocks), panel.stocks)
    fams.append(Family("stock_vs_spy", fr["a_low"], fr["b_low"], fr["a_high"], fr["b_high"],
                       fr["a_close"], fr["a_atr"], smember))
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
    entry = s + 1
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
    return ev.reset_index(drop=True)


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
        sub["panic"] = (c["vix_ratio"].to_numpy() > 1)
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["data-analysis"])
    args = ap.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    if args.command == "data-analysis":
        text = data_analysis()
        (RESULTS / "data_analysis.md").write_text(text + "\n")
        print(text)


if __name__ == "__main__":
    main()
