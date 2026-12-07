# SMT divergence study: exploration log

One line per look, whether or not it went anywhere. Exploration only: no line
here is a finding.

## 2026-12-07

- Data analysis (default L=5, R=2, Δt=3; `results/data_analysis.md`): bullish SMT events 2010–21 — index pairs 365 rows / 77 dates (too few to say anything alone), stock vs fund 5,255 / 1,055 dates, stock vs SPY 6,067 / 403 dates (bunched on SPY's own swing dates). SMT is rare in sell-offs (VIX/VIX3M > 1: 7–8% of lower lows vs ~25% otherwise; low breadth 9–10% vs 36–62% high), so event and control sit in different market regimes — only same-date matching compares like with like; index pairs can't be date-matched. By the entry close A is already ~1.4 ATR off its low (control ~1.6). The 20-day-low variant keeps ~90% of swing events, so it is barely a separate variant. The 0.75 correlation switch would fire on 0–40% of days depending on the pair (SPY/RSP 1.6%, QQQ/IJR 40%).
- Baseline (`results/baseline.md`): a lower low where the fund (or SPY) also broke down does about the same as an average member on the same day — +0.02/+0.02/+0.06 ATR at 5/10/20 days excess of SPY, date-SE 0.03/0.05/0.07 (stock vs fund, 1,170 dates). So there is no short-term-reversal edge in the control to subtract out; the SMT events in step 5 have a near-zero bar to beat. Bear controls run slightly negative at 20 days (−0.09 ± 0.04 ATR). Date-SEs of 0.03–0.07 ATR put a ±20 bps kill band (≈ ±0.1 ATR for a ~2% ATR stock) within reach at 5–10 days only if SMT dates are as many as the control's.
