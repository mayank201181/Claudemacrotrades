# US equity seasonality from 14 December

- **SPX** rose into year-end in 72 of 98 years (median +1.01%). Over the latest 20 years the median was +0.98%.
- **NDX** rose into year-end in 29 of 41 years (median +1.25%). Over the latest 20 years the median was +0.56%.

**Matching the size of both declines narrows the sample.** On 2 of 98 SPX dates and 1 of 41 NDX dates, both the five- and twenty-session returns were at least as low as the corresponding current returns. The loss groups below match the signs of the moves and include smaller pullbacks.

[All dated overlays](seasonal.html) · [Year by year](seasonal_years.csv) · [Distributions](seasonal_summary.csv) · [Latest observations](seasonal_current.csv) · [Calendar audit](seasonal_coverage.csv) · [Chart index](seasonal_charts.csv) · [Checks](seasonal_checks.csv)

**Reading the tables.** Each cell shows the median percentage change, then the number of positive years divided by all years in that row. The last column starts at the matched close. The middle column starts at the first month-end. The medians need not add up. Each row links to its first page, with up to five historical paths per page.

## S&P 500 · SPX

Close on **2026-12-14**. Five sessions −3.29%, twenty sessions −7.63%. The comparison spans 1928-12-14 to 2025-12-12.

| Prior moves | To year-end | January alone | Through January end |
|---|---:|---:|---:|
| [All years](seasonal.html#SPX_all_2025_2021) | +1.01% · 72/98 | +1.55% · 62/98 | +2.33% · 67/98 |
| [Latest 20 years](seasonal.html#SPX_recent_2025_2021) | +0.98% · 15/20 | +1.39% · 11/20 | +1.39% · 13/20 |
| [5-session loss](seasonal.html#SPX_down5_2025_2018) | +0.91% · 38/51 | +1.37% · 29/51 | +1.83% · 33/51 |
| [20-session loss](seasonal.html#SPX_down20_2021_2013) | +1.61% · 31/40 | +0.21% · 21/40 | +0.86% · 24/40 |
| [Both negative](seasonal.html#SPX_both_2021_2013) | +1.37% · 17/23 | −1.00% · 10/23 | +0.41% · 14/23 |

Across all years, the middle half of moves through January end ran from −1.19% to +5.55%. The full range was −6.38% to +14.84%. After losses over both trailing periods, the range was −6.38% to +11.45%. January alone rose in 10 of those 23 years (median −1.00%).

![SPX · Both negative](seasonal_charts/SPX_both.png)

[Most recent calendar matches](seasonal_charts/SPX_all.png)

**Dates with both declines at least as large as on 2026-12-14.** Individual outcomes illustrate the small sample.

| Matched close | Prior 5 | Prior 20 | To year-end | Through January end |
|---|---:|---:|---:|---:|
| [1973-12-14](seasonal.html#SPX_all_1975_1971) | −3.34% | −8.92% | +4.57% | +3.52% |
| [1931-12-14](seasonal.html#SPX_all_1935_1931) | −13.78% | −25.28% | +1.37% | −0.87% |

## Nasdaq 100 · NDX

Close on **2026-12-14**. Five sessions −1.90%, twenty sessions −7.13%. The comparison spans 1985-12-13 to 2025-12-12.

| Prior moves | To year-end | January alone | Through January end |
|---|---:|---:|---:|
| [All years](seasonal.html#NDX_all_2025_2021) | +1.25% · 29/41 | +2.22% · 29/41 | +3.62% · 28/41 |
| [Latest 20 years](seasonal.html#NDX_recent_2025_2021) | +0.56% · 15/20 | +1.93% · 13/20 | +2.49% · 12/20 |
| [5-session loss](seasonal.html#NDX_down5_2025_2015) | +1.88% · 19/24 | +1.93% · 15/24 | +3.83% · 16/24 |
| [20-session loss](seasonal.html#NDX_down20_2022_2011) | +1.76% · 11/15 | +1.84% · 10/15 | +3.49% · 9/15 |
| [Both negative](seasonal.html#NDX_both_2021_2002) | +1.76% · 8/11 | +2.71% · 7/11 | +3.49% · 6/11 |

Across all years, the middle half of moves through January end ran from −1.39% to +8.77%. The full range was −11.13% to +31.79%. After losses over both trailing periods, the range was −6.66% to +10.52%. January alone rose in 7 of those 11 years (median +2.71%).

![NDX · Both negative](seasonal_charts/NDX_both.png)

[Most recent calendar matches](seasonal_charts/NDX_all.png)

**Dates with both declines at least as large as on 2026-12-14.** Individual outcomes illustrate the small sample.

| Matched close | Prior 5 | Prior 20 | To year-end | Through January end |
|---|---:|---:|---:|---:|
| [2000-12-14](seasonal.html#NDX_all_2000_1996) | −2.97% | −14.22% | −11.27% | −1.75% |

## Dates and interpretation

- **Cutoff** 2026-12-14 23:53:42 UTC. Each market uses its last available close. A refresh in another month compares that month and the month immediately after it. The current line stops at zero.
- **Calendar match.** Take the same month and day in each earlier year. Use the last calendar day for a shorter month and the last observed close on or before that date for a weekend, holiday or missing observation. Each month ends at its last observed close. The calendar audit records each attempted year, including exclusions.
- **History.** SPX begins 1927-12-30 and 29 matches roll back. NDX begins 1985-10-01 and 13 matches roll back. These files contain weekday closes only. Early US markets sometimes traded on Saturdays. We cannot recover those Saturday closes from these series. The S&P series includes a predecessor index. Changing constituents, exchange schedules and holidays limit comparisons. [Daily sources](../cash_notes.md).
- **Measurements.** Returns use closing price indices and exclude dividends. The prior five and twenty sessions each measure the net return ending at the match. The “Both negative” row requires losses on each horizon. Missing lookbacks fail that condition. The recent group contains the latest twenty eligible years. Groups overlap. SPX and NDX also share exposure to many of the same stocks.
- **Path display.** Each line begins up to twenty sessions before its match. Every value is the percentage difference from that line’s matched close. Historical lines continue through the following month-end. No missing close is filled. The x-axis uses calendar days divided by 365.2425/12. A gap above fourteen days breaks a path. Select a dated line to see the two month-end moves.
- **Coverage.** 139 distinct market-years appear across 72 pages. Repeated years in the subsets are the same episodes. The calendar counts describe the observed sample. They carry no forecasting-skill assessment.
