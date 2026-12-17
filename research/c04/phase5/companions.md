# Cross-market paths by SPX outcome

**The groups use the subsequent SPX close.** The market changes below describe what happened alongside each outcome. They cannot identify that outcome in advance.

At +31 US sessions the wider sample’s VIX medians were [−3.43 pts (40)](companions_index.html#WIDER/Rebound/VIX/final), [+2.06 pts (11)](companions_index.html#WIDER/Continue/VIX/final), [+11.39 pts (3)](companions_index.html#WIDER/Worse/VIX/final) for rebound, continued decline and a much worse decline, respectively. The numbers in parentheses count dates with an eligible VIX close.

US 10-year yields in the same order moved [−4.0 bp (47)](companions_index.html#WIDER/Rebound/US10Y/final), [+12.0 bp (12)](companions_index.html#WIDER/Continue/US10Y/final), [+9.0 bp (4)](companions_index.html#WIDER/Worse/US10Y/final) in the wider sample. Requiring both the raw and scaled loss thresholds gives [−4.0 bp (22)](companions_index.html#BOTH/Rebound/US10Y/final), [−15.5 bp (12)](companions_index.html#BOTH/Continue/US10Y/final), [−11.0 bp (7)](companions_index.html#BOTH/Worse/US10Y/final).

[Browse by date set, SPX outcome, market and horizon](companions_index.html) · [Dated overlays](companions.html) · [All medians](companions_summary.csv) · [Observation dates](companions_dates.csv) · [Coverage](companions_coverage.csv)

In the full release, download the [cross-market book](companions.html) and tap **Compare two dates**. Choose a pair and switch between markets where both have a path. Each date keeps the actual local observation. The indicator panel separates the reference date from the date of availability. The [starting example](two_dates.png) is a retrospective comparison.

The current SPX close is dated **2026-12-14**. The 31-session clock runs to **2027-01-29** on the [current calendar](clock.json). Each historical comparison ends after the same number of observed US sessions. The [source ledger](scenarios.csv) supplies every classification.

## Which dates enter?

| Date set | Rebound | Continue | Worse | Distinct dates | First to last SPX match |
|---|---:|---:|---:|---:|---|
| Core | [16](companions_index.html#CORE/Rebound/SPX) | [5](companions_index.html#CORE/Continue/SPX) | [1](companions_index.html#CORE/Worse/SPX) | 22 | 1937-05-18 to 2025-04-10 |
| Wider | [53](companions_index.html#WIDER/Rebound/SPX) | [16](companions_index.html#WIDER/Continue/SPX) | [6](companions_index.html#WIDER/Worse/SPX) | 75 | 1931-11-20 to 2026-03-30 |
| Both | [42](companions_index.html#BOTH/Rebound/SPX) | [15](companions_index.html#BOTH/Continue/SPX) | [15](companions_index.html#BOTH/Worse/SPX) | 72 | 1928-06-11 to 2026-03-30 |
| Raw | [42](companions_index.html#DROP/Rebound/SPX) | [23](companions_index.html#DROP/Continue/SPX) | [15](companions_index.html#DROP/Worse/SPX) | 80 | 1928-06-11 to 2026-03-30 |

The 249 memberships refer to 170 distinct SPX match dates. Each contributes once per set and market. Nearby episodes and different sets overlap. Changing a market can also change the era and the denominator. Compare matched dates in the browser before attributing a difference to the market.

- **Core** uses the five reference comparisons. **Wider** also includes the supplementary comparisons. Within each set, the scenario study takes matches in rank order across methods, at least sixty SPX sessions apart.
- **Both** requires five- and twenty-session declines at least as large as the current declines in percentage and own-volatility terms. **Raw** uses percentage declines alone. Each screen keeps its own sixty-session spacing. Neither screen operates if one current interval lacks a loss.
- **Rebound** includes an unchanged finish. **Worse** requires a loss of at least one historical horizon standard deviation, using the match’s trailing 60-session daily return deviation times √31. **Continue** means a smaller negative finish. The classification ignores the path to that finish.

**Only [2008-09-02](companions.html#SPX-Worse-1) enters the core Worse group.** Each reported core change there is a single observation.

## Terminal changes

[![Stabilise or rebound, median moves and counts](companions_Rebound.png)](companions_index.html#WIDER/Rebound/SPX)

[![Keep falling, median moves and counts](companions_Continue.png)](companions_index.html#WIDER/Continue/SPX)

[![Much worse, median moves and counts](companions_Worse.png)](companions_index.html#WIDER/Worse/SPX)

## The first five US sessions

Each cell links to the dates behind the wider sample median. Check the count in parentheses before comparing it with the terminal observation. All dates stay grouped by the **terminal** SPX result.

| Market | Rebound | Continue | Worse |
|---|---:|---:|---:|
| SPX | [+0.89% (53)](companions_index.html#WIDER/Rebound/SPX/5) | [+0.27% (16)](companions_index.html#WIDER/Continue/SPX/5) | [−2.85% (6)](companions_index.html#WIDER/Worse/SPX/5) |
| NDX | [+1.76% (41)](companions_index.html#WIDER/Rebound/NDX/5) | [+0.34% (11)](companions_index.html#WIDER/Continue/NDX/5) | [−4.45% (3)](companions_index.html#WIDER/Worse/NDX/5) |
| SOX | [+1.33% (39)](companions_index.html#WIDER/Rebound/SOX/5) | [+3.65% (10)](companions_index.html#WIDER/Continue/SOX/5) | [−1.31% (3)](companions_index.html#WIDER/Worse/SOX/5) |
| BKX | [+1.08% (40)](companions_index.html#WIDER/Rebound/BKX/5) | [+1.80% (10)](companions_index.html#WIDER/Continue/BKX/5) | [+1.24% (3)](companions_index.html#WIDER/Worse/BKX/5) |
| SPXEW | [+1.46% (28)](companions_index.html#WIDER/Rebound/SPXEW/5) | [−0.12% (5)](companions_index.html#WIDER/Continue/SPXEW/5) | [−2.55% (3)](companions_index.html#WIDER/Worse/SPXEW/5) |
| RUT | [+1.53% (40)](companions_index.html#WIDER/Rebound/RUT/5) | [+0.96% (11)](companions_index.html#WIDER/Continue/RUT/5) | [−3.02% (3)](companions_index.html#WIDER/Worse/RUT/5) |
| EEM | [+3.16% (33)](companions_index.html#WIDER/Rebound/EEM/5) | [+0.16% (6)](companions_index.html#WIDER/Continue/EEM/5) | [−1.55% (3)](companions_index.html#WIDER/Worse/EEM/5) |
| Nikkei | [+0.66% (49)](companions_index.html#WIDER/Rebound/N225/5) | [+0.46% (12)](companions_index.html#WIDER/Continue/N225/5) | [−0.19% (4)](companions_index.html#WIDER/Worse/N225/5) |
| KOSPI | [+1.07% (38)](companions_index.html#WIDER/Rebound/KOSPI/5) | [+2.30% (9)](companions_index.html#WIDER/Continue/KOSPI/5) | [+1.01% (3)](companions_index.html#WIDER/Worse/KOSPI/5) |
| TAIEX | [+1.63% (35)](companions_index.html#WIDER/Rebound/TAIEX/5) | [+1.11% (7)](companions_index.html#WIDER/Continue/TAIEX/5) | [−0.33% (3)](companions_index.html#WIDER/Worse/TAIEX/5) |
| HSI | [+1.63% (38)](companions_index.html#WIDER/Rebound/HSI/5) | [+0.84% (11)](companions_index.html#WIDER/Continue/HSI/5) | [−1.26% (3)](companions_index.html#WIDER/Worse/HSI/5) |
| DAX | [+1.22% (39)](companions_index.html#WIDER/Rebound/DAX/5) | [+0.15% (11)](companions_index.html#WIDER/Continue/DAX/5) | [−3.54% (3)](companions_index.html#WIDER/Worse/DAX/5) |
| SX5E | [+1.64% (25)](companions_index.html#WIDER/Rebound/SX5E/5) | [+0.19% (5)](companions_index.html#WIDER/Continue/SX5E/5) | [−3.37% (3)](companions_index.html#WIDER/Worse/SX5E/5) |
| DXY | [−0.31% (46)](companions_index.html#WIDER/Rebound/DXY/5) | [+0.04% (12)](companions_index.html#WIDER/Continue/DXY/5) | [0.00% (3)](companions_index.html#WIDER/Worse/DXY/5) |
| EURUSD | [+0.24% (33)](companions_index.html#WIDER/Rebound/EURUSD/5) | [−0.10% (6)](companions_index.html#WIDER/Continue/EURUSD/5) | [−0.04% (3)](companions_index.html#WIDER/Worse/EURUSD/5) |
| AUDUSD | [+0.70% (33)](companions_index.html#WIDER/Rebound/AUDUSD/5) | [−0.50% (6)](companions_index.html#WIDER/Continue/AUDUSD/5) | [−0.06% (3)](companions_index.html#WIDER/Worse/AUDUSD/5) |
| AUDJPY | [+0.66% (32)](companions_index.html#WIDER/Rebound/AUDJPY/5) | [−0.36% (6)](companions_index.html#WIDER/Continue/AUDJPY/5) | [−0.98% (3)](companions_index.html#WIDER/Worse/AUDJPY/5) |
| GBPUSD | [+0.46% (33)](companions_index.html#WIDER/Rebound/GBPUSD/5) | [+0.59% (6)](companions_index.html#WIDER/Continue/GBPUSD/5) | [−1.31% (3)](companions_index.html#WIDER/Worse/GBPUSD/5) |
| USDJPY | [−0.09% (32)](companions_index.html#WIDER/Rebound/USDJPY/5) | [−0.01% (6)](companions_index.html#WIDER/Continue/USDJPY/5) | [−0.92% (3)](companions_index.html#WIDER/Worse/USDJPY/5) |
| USDCNH | [−0.22% (20)](companions_index.html#WIDER/Rebound/USDCNH/5) | [+0.02% (4)](companions_index.html#WIDER/Continue/USDCNH/5) | [+0.20% (2)](companions_index.html#WIDER/Worse/USDCNH/5) |
| VIX | [−1.93 pts (40)](companions_index.html#WIDER/Rebound/VIX/5) | [+0.02 pts (11)](companions_index.html#WIDER/Continue/VIX/5) | [+2.46 pts (3)](companions_index.html#WIDER/Worse/VIX/5) |
| HYG/LQD | [+0.15% (26)](companions_index.html#WIDER/Rebound/HYG_LQD/5) | [−0.42% (5)](companions_index.html#WIDER/Continue/HYG_LQD/5) | [−0.11% (3)](companions_index.html#WIDER/Worse/HYG_LQD/5) |
| US2Y | [−1.0 bp (42)](companions_index.html#WIDER/Rebound/US2Y/5) | [+4.0 bp (11)](companions_index.html#WIDER/Continue/US2Y/5) | [−3.0 bp (3)](companions_index.html#WIDER/Worse/US2Y/5) |
| US10Y | [−2.0 bp (47)](companions_index.html#WIDER/Rebound/US10Y/5) | [+2.0 bp (12)](companions_index.html#WIDER/Continue/US10Y/5) | [−9.0 bp (4)](companions_index.html#WIDER/Worse/US10Y/5) |
| US 2s10s | [0.0 bp (42)](companions_index.html#WIDER/Rebound/US2Y10Y/5) | [−1.0 bp (11)](companions_index.html#WIDER/Continue/US2Y10Y/5) | [−7.0 bp (3)](companions_index.html#WIDER/Worse/US2Y10Y/5) |
| BRENT | [−0.0030% (26)](companions_index.html#WIDER/Rebound/BRENT/5) | [−3.73% (5)](companions_index.html#WIDER/Continue/BRENT/5) | [−4.49% (3)](companions_index.html#WIDER/Worse/BRENT/5) |
| COPPER | [+1.17% (34)](companions_index.html#WIDER/Rebound/COPPER/5) | [−1.15% (8)](companions_index.html#WIDER/Continue/COPPER/5) | [+2.33% (3)](companions_index.html#WIDER/Worse/COPPER/5) |
| Gold | [+0.69% (34)](companions_index.html#WIDER/Rebound/GOLD_FUT/5) | [−0.80% (8)](companions_index.html#WIDER/Continue/GOLD_FUT/5) | [−0.28% (3)](companions_index.html#WIDER/Worse/GOLD_FUT/5) |

## Dates, units and availability

- The [market ledger](companions.csv) records 4,760 market/date pairs, including unavailable histories. 2,208 have at least one valid continuation. 2,201 have an eligible +31 close. The [chart index](companions_charts.csv) links to every historical line across 473 pages. A repeated current path is the comparator for that page.
- The starting date is the SPX **match** in the scenario ledger. The originating macro or policy date can differ. Use the same or most recent earlier local close, up to three calendar days old, at the start and at +1, +3, +5, +10, +20 and +31 SPX sessions. A horizon needs a fresh print after the local start. A holiday without one stays blank. Two horizons may use the same print. No interpolation.
- A gap exceeding seven calendar days for FX including DXY, or fourteen elsewhere, breaks the history. Early valid horizons remain when a later one fails. A chart can end at the last observed close before a gap or stale endpoint. Only eligible closes enter the medians.
- Each line shows up to sixty local changes before its match, followed by observed local closes through the later of the US endpoint and the 20th close. Months on the axis are elapsed calendar days divided by 365.2425/12 from the local match. The black line stops at the latest local comparison. Tap a historical line for its SPX dates.
- US yields and the 10Y less 2Y slope are in bp. VIX is in index points. Other changes are percentages of the absolute anchor price. A higher FX quote means a stronger first currency. HYG/LQD is the ratio of ETF closing prices on common dates. It includes duration, distribution and fund-price effects. It does not measure option-adjusted spreads.
- This is a market-date alignment. Asian closes generally precede the US close. The 17:00 New York FX roll comes later, and US yield publication can follow the equity close. Earlier H.15 releases have uncertain timestamps. Historical observations can include later backfills and predecessor series. No claim is made about information then available or synchronous execution. DAX includes reinvestment. Commodity futures can contain roll effects.

[Phase 1 coverage](../phase1/wide/coverage.csv) · [Cash and futures](../cash_notes.md) · [FX](../fx_notes.md) · [Treasury fixes](../rates_notes.md) · [SPX scenario book](scenarios.html)
