# SMT divergence on daily bars: design note

**Status: exploration only.** Nothing in this study is a finding until a
pre-registered test backs it (repo `CLAUDE.md`, "What this project is"). The
development window is 2010-01-01 → 2021-12-31 and nothing after 2021 is read.

## Where this comes from

The idea comes from a short intraday design the owner pasted in (kept at the
end of this note). That design compares the S&P cash index with Dow futures
on 5-minute bars. This repo has no intraday data, and the free intraday
sources only go back about two years, which is all inside the locked holdout
(see `LOOP_STATE.md`). So this note moves the idea to daily bars, where the
data covers 2010–2021.

## The idea, on daily bars

Two related assets, A and B. Asset A makes a **lower swing low** while asset B,
around the same days, makes a **higher swing low**. A has taken out its last
low and B hasn't confirmed the weakness. The bullish reading is that the
selling in A is not shared and A is likely to bounce.

The reason it might work is different on daily bars. Intraday, the story is a
stop run at the session low. On daily bars it is **breadth**: the selling has
narrowed. For index pairs (SPY making a lower low while RSP, the
equal-weight S&P, holds) that is the old "the generals fell, the troops
didn't" idea. For a stock against its industry fund it is closer to "the stock
was hit for its own reasons while its group held", which is close to plain
relative weakness, so it has to be compared against a relative-strength-matched
control (below).

## Definitions

**Swing low (fractal).** Bar *t* is a swing low when its low is the lowest of
bars *t−L … t+R*. It is only known at the close of *t+R*. This is the
original design's rule, kept instead of the repo's ATR zigzag pivots
(`market_common.pivots`, used by the divergence study): the zigzag pivot is
confirmed after a price move of uncertain length, so the signal date varies
from event to event, while the fractal is always known exactly *R* bars later.
That makes the one-bar lag easy to apply, and the
L / R grid of the error-analysis step easy to run. Defaults L = 5, R = 2.
Swing highs mirror it.

**Pairing.** When A confirms a swing low at *t₂*, take A's previous swing low
*t₁*. Look for B swing lows within ±Δt bars of *t₁* and of *t₂* (nearest;
ties → the earlier one; default Δt = 3). B's lows at those bars are
*t′₁*, *t′₂*. If either is missing, the pair is **unmatched** and leaves both
the event and the control sets.

**Lookback of t₁.** *t₂ − t₁* must be between L+1 and 60 bars, so two swings
months apart don't count as a pair.

**Event: bullish SMT (`bull_swing`).** Low_A(t₂) < Low_A(t₁) **and**
Low_B(t′₂) > Low_B(t′₁).

**Control: the same sweep, without the hold (`bull_swing_control`).**
Low_A(t₂) < Low_A(t₁) **and** Low_B(t′₂) ≤ Low_B(t′₁). Same A lower low,
same matching, B also broke down. This is the comparison that answers the
question: does B holding add anything to A's lower low? A lower low that
bounces is ordinary short-term reversal, and comparing against all days would
just rediscover it.

**Variant: 20-day low (`bull_20d`).** The event, plus Low_A(t₂) is the lowest
low of A's last 20 bars (stand-in for the original "low of the day" filter).
Its control gets the same extra condition.

**Variant: bearish mirror (`bear_swing`).** Swing highs, A makes a higher
high, B a lower high. Counted and described, not part of the main question.

**Signal date** = *t₂ + R* (the close at which the swing low is confirmed).
**Entry** = the close of the next bar (one-bar lag, repo invariant #2).
Forward returns run from that close.

**Extra fields kept per event** (from the original design, adapted):
- `sweep_depth_atr`: (Low_A(t₁) − Low_A(t₂)) / ATR14_A at the signal date.
  The original design measured this in basis points. ATR makes it comparable
  across tickers.
- `divergence_spread`: B's percent change between its two lows minus A's.
- `mss_confirmed`: A closed above its highest high between *t₁* and *t₂* within
  the 5 bars after the signal (the original design's "market structure
  shift"). This is a later event, so it is only used as a description, never
  as a condition at signal time.

## Pairs

| family | A | B | why |
|---|---|---|---|
| index | SPY, DIA, QQQ, IWM, RSP, MDY, IJR | each of the others | closest to the original design; few events |
| stock vs industry | point-in-time S&P 500 / Nasdaq-100 members | their industry fund where one fits (SMH, KRE, XBI, IGV, XHB/ITB, XRT, XME, XOP, IYT), else their sector SPDR | most events |
| stock vs market | same members | SPY | simplest stock version |

Index pairs are run in both orders (A = SPY, B = RSP and A = RSP, B = SPY):
the asset that made the lower low is the one traded.

Universe: point-in-time members through `divergences.study_universe`
(rename-aware, delisted members kept, invariant #4), so stocks that later
left the index are kept. The stored `relative_strength` table only covers
names with current bars (339 of 497 S&P members on 2012-06-01, against 413
with any bars), so the relative-strength rank for matching is computed in
this study from total-return bars over the point-in-time universe:
cross-sectional percentile of the trailing 126-day return, known at the
signal date.

## Outcomes

- Forward 5, 10, 20-day return of A from the entry close, divided by A's
  ATR14 at the signal date (as a fraction of price), so a "1" is one
  average daily range.
- For stocks also the return in excess of SPY over the same window.
- Hit rate, win/loss magnitude ratio and skew alongside every mean
  (invariant #10, descriptive only).

## Comparison and counting

- **Stocks:** event minus control, the control taken **on the same signal
  date** (C1), then also matched on relative-strength decile and sector (C2).
  The C2 delta is the headline.
- **Index pairs:** too few names to match on date. Event against control of
  the same pair, pooled over time, as a description only.
- Every table gives rows **and distinct signal dates** (invariant #6).
  Confidence intervals by block bootstrap over dates.
- Costs: 10 bps per round trip for these large caps (DESIGN of the moving
  averages study, §6.10 tiers), shown as signals per year × cost next to
  every gross number.

## Context (described, not tested here)

- **VIX / VIX3M above 1** at the signal date: short-term fear above three-month
  fear, the usual sign of a panic. Is the bullish SMT more useful in a panic?
- **Breadth:** `breadth.pct_above_sma50` (S&P 500, equal weight) at the signal
  date, in thirds.
- **Era:** 2010–13, 2014–17, 2018–21.

## Hypothesis and draft kill criterion (for a later pre-registered test)

**Hypothesis.** For stocks against their industry or sector fund, the 10-day
forward excess return after a bullish SMT is higher than after the same lower
low where the fund also broke down (C2-matched).

**Draft kill criterion.** Using the three-verdict rule from
`docs/features/divergence-context/PREREGISTRATION.md` ("Verdicts and kill
criteria"):
- **dead** if the whole 95% CI of the C2 delta sits inside ±20 bps;
- **inconclusive** if the CI includes 0 but reaches past ±20 bps;
- **alive** only if the CI excludes 0 **and** the effect is above the cost per
  trade.

The exploration steps say whether this is even testable: the divergence study
found that a CI as narrow as ±20 bps was out of reach at its sample size, and
the same may hold here.

## What the exploration does (one step per loop iteration)

1. This note.
2. A minimal detector; how many events each pair and setting gives, how they
   bunch on dates, splits by era and regime, and how much of the move is gone
   after the R-bar confirmation plus the one-bar entry lag.
3. Baseline: forward returns for the control and for all days.
4. The detector as a module (`src/signals/smt_divergence/`) with tests.
5. Event against control, with all of the above.
6. One pass over L ∈ {3, 5, 10}, R ∈ {2, 3}, Δt ∈ {0, 1, 3}: do neighbouring
   settings agree? A lone good setting is noise. No tuning toward the best one.

## The original intraday design (summary)

Cross-asset divergence family: primary asset A (SPX/SPY/ES), reference B
(YM/DIA/NQ). Variants: bullish SMT at the session low, at any intraday swing
low, and the bearish mirror at the session high. 5- or 15-minute bars,
aligned on exact timestamps, regular hours only. Fractal swing lows with
L = 5, R = 2; B's swings matched within ±3 bars; signal stamped at *t₂ + R*.
Output fields: sweep depth, divergence spread, session window, market
structure shift. Guardrails: suppress the 12:00–13:30 lunch window; switch
the family off when the 20-day correlation of A and B drops below 0.75. On
daily bars the session fields don't apply, and the correlation switch would
almost never fire for these pairs, so it is reported as a description
instead of used as a filter.
