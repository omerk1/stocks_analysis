# Delisting gap (power loop step 4)

Exploration only. Which S&P 500 / Nasdaq-100 members of 2010–2021 have no total-return bars (yfinance, or the Tiingo fallback), and whether the existing Tiingo ingest (`bulk_tiingo_ingest`) could still fill them. Membership and listing tables only; no prices read.

- Members at any time 2010–2021: 794; without bars: 98.
- Member-days without bars: 7.2% of all member-days.
- Tiingo ingest targets: 233, every one already decided (0 unchecked).

## Missing members per day, by year

| year | missing members/day |
|---|---|
| 2010 | 71 |
| 2011 | 64 |
| 2012 | 56 |
| 2013 | 47 |
| 2014 | 42 |
| 2015 | 45 |
| 2016 | 37 |
| 2017 | 26 |
| 2018 | 21 |
| 2019 | 16 |
| 2020 | 10 |
| 2021 | 9 |

## Why each one has no bars

| Tiingo ingest decision | members | examples |
|---|---|---|
| not_in_tiingo | 41 | APOL, BBBY, BDK, BIG, BMC, BNI, CBE, CBS |
| symbol_reused | 20 | ALTR, CA, CSRA, DNB, DO, EMC, FTR, GENZ |
| no_reference_name | 17 | AABA, ANDV, ANRZQ, ARNC, ATGE, BHGE, BTUUQ, CMCSK |
| low_coverage | 6 | ACS, BRCM, CVC, HAR, LLTC, PCP |
| not a Tiingo target | 6 | BBT, DD, EP, KG, SII, VIP |
| name_mismatch | 6 | CAM, CPWR, LSI, MIL, PCL, WRK |
| no_prices | 2 | MDP, NYX |

'not a Tiingo target' = the ingest never considered the name (it selects members with no yfinance bars that `ticker_renames` couldn't map); why these six have no usable bars wasn't checked here (DD is a whole-history yfinance dispute, done.md #196).

**Can the existing tools fill them?** No. Every ingest target is already decided, and each rejection is a rule that guards against storing another company's prices (reused symbols, names that don't match, too few bars). Filling more would need new matching rules or hand-entered names — a data decision for the owner, not part of this loop. The gap is recorded as a limit: it is largest in 2010–13 and is mostly acquired or failed companies, so both universes lean to survivors early on; events and controls are matched on the same date, so it biases both sides, not the delta directly.

