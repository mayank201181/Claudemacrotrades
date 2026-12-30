# US jobs • which number led?

The cleaner distinction is by **payroll surprise size**. In the first hour the two-year future moved against payrolls on 12/13 small two-way conflicts and 13/26 larger ones. In the small group only 7/13 cash daily moves went against payrolls. The two markets have different clocks. A Fed-cycle explanation rests on very few cuts.

[Market-by-market matrix](t04_matrix.md) · [18 joint cells plus payroll ties, including Fed regimes](t04_joint.csv) · [All observations and source clocks](t04_paths.csv) · [Conditional comparisons](t04_comparison.csv)

## Rates vs the components

January 2007 – December 2026. A payroll beat with a higher unemployment rate than expected and a pay miss is a double conflict. Reverse all three for a payroll miss. When TU price rises on a payroll beat or falls on a miss it moves against payrolls in yield terms. Numerator is that count. Denominator includes flat returns but excludes exactly inline payrolls. The ordinary group uses the D15 threshold of 0 < absolute payroll surprise < 50k. All intervals start at the last completed quote before 08:30 New York, within the same release clock.

| TU through | Both oppose, ordinary | Both oppose, ≥50k | All ordinary | All nonzero |
|---|---:|---:|---:|---:|
| 09:00, 30 min | 11/13 | 11/26 | 40/112 | 64/231 |
| 09:30, 60 min | 12/13 | 13/26 | 41/112 | 75/231 |
| 15:00, same session | 10/13 | 14/26 | 41/107 | 72/222 |
| 15:00, next full US session | 7/13 | 16/26 | 39/107 | 75/222 |

[All 13 dates](t04_small_dual.csv). **THIN**. The one-sided chance of at least 12 from 13 independent draws at 41/112 is about 0.005%. This arithmetic is a reference only. The cell was noticed in a large descriptive table, the baseline includes the cell, releases cluster and the path often fades. The median absolute first-hour move was only 4.5 units of 1/128 against 6 ordinary and 7 overall.

For the same first hour with no size restriction, when U3 alone opposed payrolls, the future moved against payrolls 14/54 times. For earnings alone it was 19/51 and for both together 25/39, versus 41/112 ordinary and 75/231 overall. “Alone” allows the third number to be inline. On full agreement TU moved against payrolls in just 6/27. For USDJPY, the first hour followed payrolls in 25/39 double conflicts versus 75/112 ordinary and 171/237 overall, falling to 19/39 by 17:00 vs 70/112 and 160/237. The release-day signs are not interchangeable across assets.

| Last scheduled Fed decision before the print • TU 08:30− to 09:30 NY | Against payrolls in double conflicts | Ordinary | All |
|---|---:|---:|---:|
| Hike | 6/8 | 8/11 | 14/27 |
| Hold | 17/28 | 27/89 | 54/181 |
| Cut | 2/3 | 6/12 | 7/23 |

The prior decision is a short regime label. The cut conflicts were 5 Dec 2008, 20 Nov and 16 Dec 2025. See the thin-cell dates and one-sided frequency references in the [comparison file](t04_comparison.csv), with side selected descriptively. Flat prices receive no directional credit. For USDJPY, DXY, DX and the two-year yield, up on a payroll beat counts as following the headline. Gold and TU use down. The ES and supplementary CFD “follow” column simply records up on a beat or down on a miss. Equity growth and discount-rate effects can pull in opposite directions.

## 8 January 2027 calendar check

All four [pre-cutoff calendars](t04_future.csv) give 13:30 UTC. Their releases were still pending. The values are vendor forecast columns, with unknown panel composition and different capture times. The two published payroll estimates differ by 42k, which can change the sign of the surprise and membership in the small-gap group. The earnings split can also change between a tie and a directional surprise. Neither calendar is substituted into the historical ForexFactoryScraper panel. The blank January forecasts in the other two snapshots are not zeros.

| Source and capture time UTC | Payrolls, thousands | Unemployment, % | Earnings m/m, % |
|---|---:|---:|---:|
| TradingView · 29 Dec 18:00 | +67 | 4.1 | +0.3 |
| FXStreet · 29 Dec 14:36 | — | — | — |
| Myfxbook · 28 Dec 01:54 | +25 | 4.1 | +0.2 |
| Forex Factory · 28 Dec 01:53 | — | — | — |

## Negative first prints

The next report is eligible only for adjacent reference months. The first month in the sample and the missing October 2025 link are excluded. The [37 dated follow-ups](t04_negative.csv) have the first revision of the negative month from the [C21 ALFRED / Philadelphia vintage ledger](https://github.com/mayank201181/Claudemacrotrades/blob/7c2d526b037382f7bd6031206dfe3449eb6b4f6c/research/c21/tables/payroll_vintages.csv). A negative first print counts even if subsequently revised positive. The revision is second vintage less first. November 2026, released 4 December at −6k, has no next observation by the cutoff.

| Monthly reports • release years | Next missed / n, median gap k | All eligible | First revision lower / n, median k | All eligible |
|---|---:|---:|---:|---:|
| 2007–26 | 21/37 · −4 | 111/237 · +7 | 21/37 · −5 | 104/237 · +5 |
| 2007–10 | 19/31 · −4 | 29/47 · −11 | 17/31 · −3 | 22/47 · 0 |
| 2011–26 | 2/6 · +110 | 82/190 · +12 | 4/6 · −64 | 82/190 · +5.5 |

**THIN** after 2010. The six release dates are 3 Nov 2017, 8 May and 5 Jun 2020, 5 Feb 2021, 3 Apr and 4 Sep 2026. Two are pandemic months. [Underlying summary](t04_revision_summary.csv).

## Sources, freeze and clock checks

- [Calendar check](../code/t04_roster.py) searched every USD row for Non-Farm Employment Change, Unemployment Rate and Average Hourly Earnings m/m in the [pinned ForexFactoryScraper archive](https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv). Before the outcome join, all three fields had actual and forecast at 239 identical 08:30 New York stamps from 5 Jan 2007 through 4 Dec 2026. No duplicate. October 2025 is missing from the 240 monthly slots. September 2025 was reported on 20 November and October has no standalone release. The only gaps over 38 days end 22 Oct 2013 and 20 Nov 2025. No subsequent date was appended. [Next date](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/us_calendar_tradingview_20261226.csv) is 8 Jan 2027.
- Each [surprise](t04_roster.csv) is actual less its own archived forecast in thousands or percentage points, divided for scale by the expanding sample SD of strictly earlier surprises, minimum 12. Exact zero remains inline. The forecast panel and timestamped median cannot be verified. December’s archive expectation is +92k vs +90k in TradingView. C21 confirms 239 payroll first prints apart from one correction to the raw calendar, −20,500k rather than −20,537k on 8 May 2020. No prior-month substitute. The same 239 triples and Fed labels reconcile to [D15](https://github.com/mayank201181/Claudemacrotrades/tree/6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac/research/d15). This scan counts disagreement and revision outcomes instead of re-running its bounce test.
- [Data receipts shared with ISM](t02_sources.csv) and [common market sources](../common_sources.csv). The [C58 clock table](https://github.com/mayank201181/Claudemacrotrades/blob/c3ae427be5ee379b78ad69f7af66540829126ee5/research/c58/tables/windows.csv.gz) supplies DXY, ES and supplementary S&P CFD dates joined exactly on UTC. C58 requires an observed anchor and terminal mark, the full number of bars through the intraday endpoint and a next weekday quote. No spanning a blank close. The CFD and DX results are separate proxies. Daily proxies use US cash equity sessions for GC, ES, DXY and ZT. Vendor continuous prices can include a roll. Where the holiday calendars diverge, “next” on that grid is the next full US session.
- OANDA USDJPY start-stamped minutes use their bar end. Every first hour matches D15 to under 0.00001 price bp. Intraday paths require both endpoints and at least three quarters of minute observations or every five-minute bar. USDJPY daily FX timestamps and CFTC gates follow the [shared method](../code/README.md). US two-year daily marks come from Treasury and H.15. TU intraday quotes use Chicago end stamps converted to New York, DX uses New York end stamps. Blank exact hours remain unknown. No conversion of futures prices to cash yield changes.
- Gold spot uses the shared one-minute archive from 28 Apr 2017 through 18 Aug 2026. The first two Friday terminals and 2 Feb 2018 fall an hour behind the normal clock, with early-May 2017 reopening at 19:00 New York. Shift these labels an hour earlier through 5 May 2017 and on 2 Feb 2018. In [108 overlapping hours](t04_gold_clock.csv) the largest absolute return discrepancy with D15 is 8.1 price bp after correction. Older 60-minute and close paths use pinned D15 observations, whose original four raw archive URLs now return 404. Early gold timestamps are less certain. GC supplies the recent five-minute tail and the separate daily comparison. No spot–futures return splice.
- [Pre-event splits](t04_state.csv) compare with both the same state and the full sample. The date is the last scheduled close strictly before release. TU, gold and DX use conservative prior-day lags for US rates and positions. JPY leveraged money is long yen in the CFTC direction, TU positions stand for cash rates, DX uses DXY for trend, and the S&P CFD uses ES. [Year-turn legs](t04_year_turn.csv) cover 5- and 21-session prior moves. No post-release interval crossed 31 December. The [29 Dec state](t04_targets.csv) is provisional for 8 Jan. [Nearest five](t04_nearest.csv) require a measured outcome. The “observed 60m” groups specifically require that hour.

| Market • end of reaction sample | 30 min | 60 min | To session close | To next close | Close, NY |
|---|---:|---:|---:|---:|---|
| US two-year par yield • 4 Dec 2026 | — | — | 239 daily | 239 daily | Treasury mark |
| TU • 4 Dec 2026 | 233 | 233 | 224 | 224 | 15:00 |
| DXY • 4 Dec 2026, intraday starts Oct 2024 | 13 | 12 | 13 | 13 | 17:00 |
| DX future • 3 Apr 2026, closes to 6 Mar | 226 | 222 | 221 | 219 | 15:00 |
| USDJPY • 4 Dec 2026 | 239 | 239 | 239 | 239 | 17:00 |
| ES • 4 Dec 2026, intraday starts Mar 2024 | 26 | 26 | 25 | 25 | 16:00 |
| S&P CFD • 4 Dec 2026, starts Jan 2010 | 203 | 197 | 195 | 180 | 16:00 |
| Gold • 4 Dec 2026, 30 min starts May 2017 | 110 | 207 | 207 | 199 | 13:30 |

[Daily marks and 22–29 December check](t04_audit.csv). Each state series ends 29 December. Christmas and weekend dates are closed. DX and CFD audit rows refer to their state proxies. [C12 Fed dates](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/events.csv) run through 9 Dec 2026.

## Sources wanted

Contemporaneous named poll panels and medians, two-year cash yield ticks, a complete DXY and ES intraday history, original early gold one-minute files (four HTTP 404s), and independently verified settlements through every contract roll. The hourly Carver S&P history lacks a consistent 08:30 anchor and is excluded.
