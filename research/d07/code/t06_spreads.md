# Dollar highs and two-year spreads

[All 52-week highs](t06_highs.csv) · [Week of 14 Dec](t06_clock.csv) · [Fit checks](t06_variants.csv) · [Conditional returns](t06_profiles.csv) · [Pre-event states](t06_states.md) · [Sources](t06_sources.csv)

**A short dollar position depends on where it starts.** Friday was the second close after the 16 Dec high. From the 17:00 NY indication, the 14 Dec high was 0.525 points below and the 16 Dec high just 0.151 above. The daily series put those distances at 0.37 and 0.33. A close-based exit can overshoot these index levels.

## New York clocks

Both 14 and 16 Dec qualify using the daily close or the last price in the 16:00–17:00 NY bar. Friday 18 Dec closed below Wednesday on both. Compare the same endpoints, 21 daily DXY observations apart. Hold the daily slope fixed and change only the two price marks in the denominator. Friday’s rates combine 18 Dec US, 17 Dec EA, Japan and UK **stale by 1 day**, and 16 Dec Canada **stale by 2 days**. All five 16 Nov and 16 Dec valuations are exact.

| Dec 2026 | Start | Daily | 17 NY | Move % daily / 17 NY | Spread bp | Share % daily / 17 NY |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 14 • high | 12 Nov | 105.92 | 105.916 | +2.67 / +2.66 | +0.58 | 1.5 / 1.5 |
| 15 | 13 Nov | 105.72 | 105.814 | +2.23 / +2.32 | −3.38 | −10.1 / −9.7 |
| 16 • high | 16 Nov | 106.62 | 106.592 | +2.96 / +2.91 | +8.07 | 18.1 / 18.5 |
| 17 | 17 Nov | 106.05 | 106.067 | +2.47 / +2.42 | +16.23 | 43.7 / 44.6 |
| 18 | 18 Nov | 106.29 | 106.441 | +2.34 / +2.55 | +14.11 | 40.2 / 36.8 |

- The [daily and hourly Yahoo receipts](t06_sources.csv) cover DX-Y.NYB. Across 300 dates with all four hours and a daily close from 1 Oct 2025 through 18 Dec 2026, median absolute differences to bars ending at 14:00, 15:00, 16:00 and 17:00 NY were **3.42, 0.30, 2.24 and 2.34bp**. The daily series looks closest to 15:00. Its timestamp alone cannot establish a settlement rule.
- Friday's completed 16:00–17:00 bar opened at 106.474, ranged from 106.409 to 106.474 and closed at 106.441, **14.2bp** above the daily mark. The next bar was empty. The prior 52 weeks to 16 Dec include 244 exact 17:00 indications and six missing on daily index dates. The highest daily high on those six dates was 104.06. Missing hours stay missing. The 27 Nov gap inside this month is why the endpoint check uses the daily calendar.
- Selling the 18 Dec mark toward 14 Dec with invalidation at 16 Dec gives **3.5×** gross reward/risk at 17:00 NY and **1.1×** on the daily proxy. The distance to a fresh high at 17:00 NY was only 14.2bp. No intraday execution or stop sequence is inferred.

## What rates explain

Canadian 2y history starts 2 Jan 2001. The first full fit permits a screen on 2 Mar 2004. A high T equals or exceeds the maximum close from T minus 364 calendar days through T minus one day. There were **215 highs** through 18 Dec 2026, all up over 21 DXY marks. The first was 1 Jul 2005. One tied its prior peak, on 3 Nov 2005. The spread is US 2y less the equal-weight mean of EA, Japan, UK and Canada 2y rates. The [reference series](reference_coverage.csv) mix sovereign par, zero and reference yields. The euro proxy changes from German WT3401 to ECB AAA in 2005.

For each T, fit **21-mark DXY return in % = α + β × change in spread in bp** by OLS. Use all valid daily endpoints in the trailing three calendar years ending at T−21, excluding the left boundary. The fitted changes overlap one another but share no increments with T−21 to T. On each date take the latest valuation on or before the date, within five calendar days, independently for each series. Keep all five legs. Official files can appear later. This is a valuation-date comparison.

- Require **100 × β × spread change / positive DXY return < 25**. The intercept absorbs drift. A negative contribution counts as rates working against the dollar, observed at 39/126 qualifying highs. Absolute contributions and full fitted values appear below.
- **16 Nov → 16 Dec 2026**. DXY 103.55 → 106.62 (+2.965%). US −12.0bp, EA −24.2bp, Japan −5.6bp, UK −33.5bp and Canada −17.0bp. The foreign average fell 20.07bp and the spread rose from 156.54 to 164.61bp.
- **Fit endpoints 17 Nov 2023 through 16 Nov 2026**. n=753, α=+0.004pp, β=+0.06649pp per bp and R²=0.327. Rates account for +0.537pp, or 18.10% of the gain. Another 3.08bp of widening at the same slope and dollar gain would reach the 25% cutoff. R² describes historical co-movement, a separate quantity.

## Overlap and the Friday entry

The **126 qualifying highs** from 4 Jul 2005 through 16 Dec 2026 form **27 runs**. A new run starts after at least 20 DXY sessions without a qualifying high. Returns start at each high date's daily DXY close or 17:00 NY EURUSD close and end at that asset's own +10 or +20 observed close through 18 Dec. The [ledger](t06_highs.csv) includes every high from 1 Jul 2005, its rates and fitted share, plus the three other dates in the latest week. Return blanks mean the horizon is incomplete.

| From high · median % | n +10 / +20 | DXY +10 / +20 | EURUSD +10 / +20 |
| --- | ---: | ---: | ---: |
| All qualifying highs | 123 / 122 | −0.39 / −0.28 | +0.65 / +0.54 |
| First per run | 27 / 27 | −0.49 / +0.01 | +0.76 / +0.05 |
| Later in run | 96 / 95 | −0.37 / −0.45 | +0.61 / +0.81 |
| Other highs, share ≥25% | 89 / 85 | +0.30 / +1.02 | −0.21 / −0.59 |
| Run from 11 Nov 2026 | 7 / 6 | +0.95 / +2.28 | −1.03 / −2.23 |
| Tenth hit | 2 / 2 | +0.01 / −1.35 | +0.47 / +2.95 |
| Tenth and later | 11 / 11 | −1.17 / −1.83 | +1.96 / +3.02 |

- After the first high in a run the median DXY move was −0.49% by +10 and +0.01% by +20 (n=27). **The current run went the other way.** DXY rose in 7/7 complete +10 windows and 6/6 complete +20 windows. The 16 Dec signal is the tenth since 11 Nov. Its predecessors at exactly ten were 27 Oct 2008 and 28 Apr 2022. All 11 completed +20 returns from hits ten onward were negative. They come from those two runs.
- The +10 and +20 exit dates differ across instruments on 37/123 and 72/122 completed hits. Using DXY exit dates for EURUSD gives +0.57% (n=123) and +0.44% (n=122). The daily index can also precede the FX close on the same date.

**Separate delayed-entry check.** Keep highs with DXY lower two daily closes later, as on 18 Dec. Enter at +2 and retain the original +10 and +20 exits. The first-hit rows require T itself to be first in the run. Reclaimed T counts any daily close strictly above T from +3 through that exit. [Dates and counts](t06_delayed.csv)

| Lower at +2 | DXY window | n / runs | Down | Median % | Middle 50% | Reclaimed T |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | +2 → +10 | 64 / 26 | 37/64 | −0.36 | −1.37 to +0.76 | 25/64 |
| First per run | +2 → +10 | 15 / 15 | 10/15 | −0.80 | −1.20 to +0.12 | 7/15 |
| All | +2 → +20 | 63 / 26 | 31/63 | 0.00 | −1.68 to +1.03 | 35/63 |
| First per run | +2 → +20 | 15 / 15 | 6/15 | +0.09 | −1.07 to +1.18 | 10/15 |

## What was public

[The dated CFTC schedule and bulletins](t04_sources.csv) show when leveraged-fund nets became available. DX is ICE dollar index futures, EUR is CME euro futures. Each rank compares the net with the last three years, 157 observations for each row. The Wednesday report replaced Monday within the week for the latest rank.

| Available by 17 NY | Position date | Published | DX net | Rank % | EUR net | Rank % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 15 Dec | 08 Dec | 11 Dec | -3,780 | 44.90 | -81,580 | 0.32 |
| 16 Dec | 14 Dec | 16 Dec | +2,465 | 72.93 | -76,438 | 2.23 |
| 18 Dec | 16 Dec | 18 Dec | +1,386 | 67.20 | -79,224 | 0.96 |

For both assets the primary USD split uses the last DX report available **before the date** of the preceding DXY close, guarding against the 15:30 release falling after the daily mark. The DXY state uses the same cutoff for US 2y. The prior NY 17 check admits releases on that prior date, changing 6 net signs across 91 covered highs. The EURUSD state uses the latest EUR release and US 2y mark by its preceding 17:00 NY close. The two pre-close dates differ on seven highs. All returns are median % from T to each asset's +10 and +20 close.

| From high · median % | n +10 / +20 | DXY +10 / +20 | EURUSD +10 / +20 |
| --- | ---: | ---: | ---: |
| DX net short | 37 / 37 | −0.14 / −0.55 | +0.26 / +0.64 |
| DX net long | 51 / 50 | −0.49 / −0.19 | +0.77 / +0.50 |
| DX unavailable | 35 / 35 | −0.42 / −0.26 | +0.75 / −0.14 |
| DX rank ≤50 | 39 / 39 | −0.27 / −0.43 | +0.42 / +0.64 |
| DX rank >50 | 49 / 48 | −0.43 / −0.22 | +0.65 / +0.50 |
| DX short by prior NY 17 | 39 / 38 | −0.14 / −0.49 | +0.26 / +0.73 |
| DX long by prior NY 17 | 49 / 49 | −0.49 / −0.14 | +0.77 / +0.45 |
| EUR rank ≤5 | 24 / 23 | +0.13 / +0.12 | +0.30 / +0.52 |
| EUR rank >5 | 64 / 64 | −0.50 / −0.47 | +0.66 / +0.83 |
| DX short and EUR rank ≤5 | 10 / 10 | −0.27 / +0.46 | +0.30 / +0.57 |
| DX long and EUR rank ≤5 | 14 / 13 | +0.45 / +0.12 | +0.36 / +0.01 |

EURUSD rose in 13/24 +10 windows with EUR in its bottom 5%. The crowded short gave little directional guidance. The profile file separates same-day 17:00 NY releases from all pre-event splits.

**Nearest states point to a short-term fade.** DXY fell in 7/7 of the [closest setups](t06_states.md) to its 15 Dec state, median −1.90% from the high to +10. Those observations span six runs. Keeping only the [closest setup per older run](t06_distinct.csv) and excluding the current run gives 6/7 declines. The second ranking also shows 18 Dec reference states for comparison.

## Alternative definitions

Hold the main window fixed except for the five-year fit, which can start on 2 Mar 2006. Entries and exits are as above. Each row changes one rule. The 16 Dec column covers rates’ share of the monthly gain ending at that high. The [calculations](t06_variants.csv) also give the 14 and 18 Dec shares, exact month and fit dates, slopes, mean returns, quartiles and run counts.

| One change | 16 Dec share | Hits / highs | n +10 / +20 | DXY +10 / +20 | EURUSD +10 / +20 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Main | 18.1% | 126 / 215 | 123 / 122 | −0.39 / −0.28 | +0.65 / +0.54 |
| EA, JP, UK | 17.5% | 129 / 215 | 126 / 125 | −0.30 / −0.18 | +0.49 / +0.24 |
| EA alone | 18.7% | 133 / 215 | 130 / 128 | −0.17 / −0.02 | +0.49 / +0.04 |
| 1-year fit | 16.5% | 119 / 215 | 116 / 115 | −0.34 / −0.43 | +0.55 / +0.64 |
| 5-year fit | 14.8% | 123 / 204 | 120 / 119 | −0.43 / −0.27 | +0.61 / +0.56 |
| Every 21st return | 20.4% | 122 / 215 | 119 / 118 | −0.28 / −0.13 | +0.48 / +0.17 |
| Fit to T−1 | 18.3% | 124 / 215 | 121 / 120 | −0.34 / −0.26 | +0.57 / +0.48 |
| Rates lag 1 | −7.4% | 128 / 215 | 127 / 126 | −0.32 / −0.25 | +0.52 / +0.31 |
| Rates lag 2 | 1.3% | 135 / 215 | 133 / 131 | −0.27 / −0.24 | +0.48 / +0.24 |
| 20 sessions | 24.0% | 123 / 215 | 121 / 120 | −0.32 / −0.26 | +0.57 / +0.48 |
| Calendar month | 17.9% | 122 / 215 | 119 / 118 | −0.32 / −0.34 | +0.52 / +0.59 |
| Strict new high | 18.1% | 125 / 214 | 122 / 121 | −0.41 / −0.30 | +0.66 / +0.56 |
| Prior 252 closes | 18.1% | 125 / 214 | 122 / 121 | −0.41 / −0.30 | +0.66 / +0.56 |
| Exact rate dates | 18.1% | 101 / 176 | 98 / 98 | −0.43 / −0.08 | +0.76 / +0.45 |
| Positive slope | 18.1% | 123 / 212 | 120 / 119 | −0.37 / −0.26 | +0.66 / +0.52 |
| Absolute share | 18.1% | 117 / 215 | 114 / 113 | −0.41 / −0.32 | +0.66 / +0.64 |
| Include intercept | 18.2% | 127 / 215 | 124 / 123 | −0.41 / −0.36 | +0.65 / +0.56 |

- **Calendar**. The prior 252 closes exclude the 5 May 2010 hit. The calendar-month variant starts at the last DXY close on or before the same day one month earlier. The 20-session variant starts on 17 Nov for 16 Dec. The sample sizes for each fit appear in the file.
- **Fit**. The EA, JP, UK variant drops Canada. Adding the US to that three-country average rescales spread changes and the slope inversely, leaving the attribution unchanged. The 21st-return check steps back by 21 DXY sessions from T−21, giving 36 observations for 16 Dec. Fitting through T−1 admits part of the run-up. The absolute-share version compares the magnitude of the contribution with the gain. The intercept version includes drift in the explained share.
- **Clocks**. Rates lagged by one or two DXY observations move both spread endpoints back in every fit and screen. Exact rate dates retain only highs with all five valuation dates matching each price endpoint. Local observation hours still differ. No historical first-release timestamps were established for all five curves.
