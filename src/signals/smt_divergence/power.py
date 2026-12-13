"""Power loop for the SMT divergence study (exploration only, no claims):
reruns of the stock-vs-fund cells aimed at a narrower CI, one subcommand
per look, each writing one markdown file under
docs/features/smt-divergence/results/.

    python -m src.signals.smt_divergence.power fund-relative
"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from src.signals.smt_divergence.detect import SmtParams
from src.signals.smt_divergence.explore import (
    BAND_BPS, COST_BPS, HORIZONS, RESULTS, _c2r, _md_table, _rs_rank, _variant_rows, build_families,
    events, load_panel, reading, shape,
)

VARIANTS = ("bull_swing", "bear_swing")


def _cell(res) -> str:
    if np.isnan(res.lo):
        return f"{res.estimate:+.1f} (no CI)"
    return f"{res.estimate:+.1f} [{res.lo:+.1f}, {res.hi:+.1f}]"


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
            spy = _c2r(vdf, rs_np, rs_pos, h, bps=True, outcome="exret")
            rel = _c2r(vdf, rs_np, rs_pos, h, bps=True, outcome="relret")
            rows.append({
                "variant": vname, "h": h,
                "ex-SPY delta (bps)": _cell(spy), "ex-SPY width": f"{spy.hi - spy.lo:.0f}",
                "ex-SPY reading": reading(spy, bear)[0],
                "fund-relative delta (bps)": _cell(rel), "fund-rel width": f"{rel.hi - rel.lo:.0f}",
                "fund-rel reading": reading(rel, bear)[0],
                "dates": f"{rel.n_dates:,}", "matched": f"{rel.coverage:.0%}",
            })
            spy_a = _c2r(vdf, rs_np, rs_pos, h, outcome="exret")
            rel_a = _c2r(vdf, rs_np, rs_pos, h, outcome="relret")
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


COMMANDS = {"fund-relative": ("fund_relative.md", fund_relative)}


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
