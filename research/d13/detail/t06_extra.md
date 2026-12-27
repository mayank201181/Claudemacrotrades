# 6 · Which FX calls actually had a December target?

**The five complete numeric year-end forecasts missed direction 3/5 in both January and the full year.** Three were for higher USDINR. Two forecast gaps were small. The 2008 Reuters USDCNY headline described its call as steady, 0.34% below the eventual December fix. The 2022 BoE median was 0.21% below the GBPUSD fix. Removing those two leaves one January miss among three INR calls, against 11/20 down Januaries for USDINR over the same complete years. At the direction-matched rates of 48/100, 51/100 and 34/100, the chance of at least as many misses as observed is 46.3% for January, 20.0% for Q1 and 22.0% for the full year. **THIN.** [Dated grades](../data/t06_grades.csv) assume independent draws for these simple chance references. Shared dollar exposure and selective coverage limit the comparison.

### What can be scored

**Two legs.** First leg is the last ECB reference rate strictly before the archive or issue day to that December’s last reference rate. The subsequent January, Q1 and full-year columns each restart from that December rate and end at the final ECB fixing of January, March or the following December. Returns are simple percentages of the displayed pair. A higher USDJPY means a weaker yen. A miss has the opposite sign to the target minus the December rate. No forecast direction is assigned inside a target range. Forecasts are not treated as economic announcements.

| Issue | Pair and source | Next December level | First leg % | Dec fixing | Jan % | Q1 % | Full year % |
|---|---|---:|---:|---:|---:|---:|---:|
| 16 Dec 2008 | USDCNY, Reuters | 6.80 | −0.39 | 6.8230 | +0.22 | +0.16 | +0.06 |
| 10 Dec 2015 | USDINR, DBS | 69 | −1.03 | 66.154 | +2.58 | +0.15 | +2.67 |
| 29 Dec 2016 | USDINR, ANZ | 70 | −0.46 | 67.919 | −0.34 | −4.43 | −5.95 |
| 6 Dec 2018 | USDINR, Fitch | 75 | −1.25 | 69.633 | +2.11 | −0.66 | +2.51 |
| 16 Dec 2022 | GBPUSD, BoE | 1.2000 | −2.41 | 1.20258 | +2.28 | +2.86 | +5.73 |
| Dec 2025 | EURUSD, four houses | 1.125–1.145 | multiple | 1.1750 | +1.44 | −2.14 | open |
| 1 Dec 2025 | USDCNY, ANZ | 6.95 | −1.05 | 7.0010 | −0.73 | −1.44 | open |
| 19 Dec 2025 | USDJPY, ANZ | 153 | +0.58 | 156.672 | −1.69 | +1.80 | open |

- **Comparators.** Multiply the quote change by the call sign to measure movement with the forecast. For the same five completed cases, median signed moves from December were −0.22% in January, −0.66% in Q1 and −0.06% for the full year. The same pair and sign replayed from every 2005–24 December gave +0.02%, −0.18% and +2.44% respectively. The 100 comparisons are 60 distinct pair-years, with INR repeated three times. Adding the three 2025 cases for January and Q1 gives +0.26% and −0.41% against +0.10% and +0.10% for 168 comparisons, or 105 distinct pair-years. [All counts, medians and weights](../data/t06_grades.csv).
- **2026 through 24 Dec only.** Since the 31 Dec 2025 ECB rates, EURUSD fell 8.98%, USDCNY fell 4.60% and USDJPY rose 3.37%. These numbers do not enter full-year grades.
- **Coverage.** The forecast for 2009 is the quoted poll level. Its underlying statistic is unknown. The 2016 and 2019 house calls say “by end” and are read as terminal indications. Fitch is a rating agency. The 2025 ANZ yuan report names the renminbi without distinguishing onshore from offshore. The comparison uses onshore CNY. No other complete numeric cases were identified. Empty years in the [full calendar](../data/t06_turns.csv) mean no admissible forecast recovered, not no published call.

### Central-bank survey evidence

The [BoE and RBA ledger](../data/t06_surveys.csv) records publication or vintage, respondents, dispersion, calendar legs, state and file hashes. [Misses and controls](../data/t06_survey_grades.csv) keep the horizons separate and give each price, rate, volatility and positioning split. The same-signed calendar base reuses one pair’s 20 or 21 years per call, so the counts below simplify to one history when all signs agree.

**GBPUSD.** The [16 Dec 2022 BoE question 5a](https://www.bankofengland.co.uk/markets/market-intelligence/survey-results/market-participants-survey-results-december-2022) asked for end-December 2023. The [later questions](https://www.bankofengland.co.uk/markets/market-intelligence/survey-results/2026/market-participants-survey-results-december-2026) ask for the most likely level one year ahead. The table gives the median of those individual answers. Respondent counts refer to GBPUSD, not attendance across all questions. Only the first year appears in the terminal sample above.

| Publication | 25th–75th percentile | Median | Replies | Prior fix to Dec % | Dec fix | Jan % | Q1 % | Full year % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 Dec 2022 | 1.1418–1.2500 | 1.2000 | 42 | −2.41 | 1.20258 | +2.28 | +2.86 | +5.73 |
| 15 Dec 2023 | 1.2475–1.3000 | 1.2700 | 60 | +0.09 | 1.27150 | −0.24 | −0.57 | −1.46 |
| 20 Dec 2024 | 1.2300–1.2800 | 1.2500 | 69 | −0.63 | 1.25292 | −0.79 | +3.33 | +7.47 |
| 19 Dec 2025 | 1.3000–1.3500 | 1.3300 | 71 | +0.49 | 1.34655 | +2.19 | −1.66 | open |
| 18 Dec 2026 | 1.3000–1.3500 | 1.3200 | 67 | +0.01 to 24 Dec | 1.27750 provisional | open | open | open |

Here the interquartile range describes the middle half of responses, not the number on each side. The 2026 median was 3.33% above the 24 Dec fix, with even the lower quartile above it. The four preceding medians were all below the December close. Their January misses were 2/4 against 9/21 up Januaries, Q1 misses 2/4 against 10/21 up quarters, full-year misses 2/3 against 10/20 up years. Restricting the question to one year ahead gives January and Q1 misses of 1/3 each against those same bases. The turn-to-anniversary changes for the 2023, 2024 and 2025 waves were −0.17%, +6.50% and −3.84% through 29 Nov 2024, 5 Dec 2025 and 4 Dec 2026 respectively, using the last ECB fix by the anniversary of the survey close.

**AUDUSD, separate November comparator.** The [RBA market economists’ survey J1](https://www.rba.gov.au/statistics/tables/xls/j01hist.xlsx), Exchange Rate tab, reports a level for the following December quarter. It gives neither a December survey nor an explicit last-day target. The workbook dated 6 Nov 2026 has 21 eligible November surveys since 2005. The RBA notes that November 2009 is missing. Its historical data can be revised. To show the first leg, use the last November reference rate to the last December one, or to 24 Dec in 2026. The second leg uses the same January, Q1 and December endpoints as the primary table.

- November 2026 median 0.72, range 0.67–0.78 across 29 responses. Spot fell 1.43% from the last November fix to 0.65166 on 24 Dec. Even the reported low exceeded that price. The median gap was +10.49%. Agreement here is inferred against the later spot, not a question about the direction at survey time.
- **THIN.** Only the 2024 range of 0.64–0.77, n=31, also lay entirely above the last fix on or before 24 Dec in the previous 20 panels. AUDUSD rose 0.46% in January, 0.82% in Q1 and 7.90% for the year from that December close. A single positive January happens in 10/21 comparable AUDUSD turns. The 2010 range was entirely below spot. Other years straddled the mark.
- Matched on 19 complete years, the median’s direction missed 10/19 in January, 11/19 by March and 8/19 by December. Replaying those directions against every complete December gives 185/380, 205/380 and 180/380. The 380 comparisons come from just 20 unique turns. The crowd’s forecast did not identify a consistently worse January.

### Four-house agreement

The December 2025 EURUSD sources are a public transcription of four outlooks. This is a convenience sample. The 31 Dec reference was 1.1750, leaving three of four below spot and one above. Those shares are calculated here. No comparable historic house panels establish a normal agreement rate.

| Report issue | Page | End-2026 EURUSD | Last pre-issue ECB fix → 31 Dec 2025 |
|---|---:|---:|---:|
| Deutsche Bank, 10 Dec | 27 | 1.15 | +0.97% |
| DBS, 15 Dec | 7 | 1.20 | +0.16% |
| Crédit Agricole, 19 Dec | 43 | 1.10 | +0.27% |
| Wells Fargo, Dec issue | 5 | 1.10–1.14 | Publication day unknown |

The four-house median is bounded by the two medians using the low and high of the Wells Fargo range. The three point estimates alone have a 1.15 median. Both versions imply a lower euro. Deutsche Bank’s table dates to 20 November, DBS uses late-November observations and the supplied DBS file was produced 29 December. Wells Fargo’s table is dated 9 December. Selection uses the December issue. See the [source register](https://raw.githubusercontent.com/thatisarrty/outlook-driven-portfolio-optimization/53494e403ac5677907701f3a3eb294ef5a63b9fd/research/source_register.csv) and [page references](../data/t06_sources.csv).

### 2027 outlook as observed by 24 December

**First leg to date.** USDJPY rose 0.17% from the 22 Dec ECB cross to 24 Dec. USDKRW rose 1.13% from 4 Dec to 24 Dec. Neither 31 Dec mark has printed. The second leg will start at the final 2026 fix and end on the last January, March or December 2027 fixing. Current gaps use 24 Dec solely for scale.

- **USDJPY.** On 23 Dec at 17:44 Singapore time, a Wallstreetcn bulletin reported a Bloomberg end-2027 median of 153 and a range of 145–165 across more than 40 forecasts since mid-November. The median is 5.53% below 161.954. The publication gives no exact share on either side. Citi at 145 and BofA at 147 are individually cited views, potentially already included. Fukuoka’s 170 within 12 months is a different horizon. A year earlier ANZ also said 153, for end-2026. That call initially worked in January before reversing by March.
- **USDKRW.** A 7 Dec archive snapshot quotes Barclays at 1,230 for end-2027, 7.85% below the ECB cross of 1,334.75. This is one house. From 2005–24 December fixes to the next December, USDKRW fell in 8/20, with a +2.66% median change. USDJPY fell in 10/20, with a +0.23% median change. Those are unconditional spot histories. No prior comparable KRW poll was recovered.
- **EURUSD.** A 15 Dec report described Goldman’s rebound scenario. Citi’s 4 Dec H1 level of 1.07 and ING’s 16 Dec Q1 estimate of 1.09 are shorter horizons. The 24 Dec ECB fix was 1.0695. None is a terminal numeric call.

### Why the broader poll comparison differs

The six poll observations combine the December 2008 USDCNY level, December 2012 EUR weakness, December 2014 INR weakness and CNY strength in one survey, the December 2019 INR-decline poll and the December 2022 BoE target. They missed 5/6 in January versus 55/120 comparable turns, 3/6 at Q1 versus 54/120 and 4/6 for the year versus 47/120. Five or more misses in six independent fair tosses occur 10.94% of the time. Two pairs share a poll and several dates lack an explicit terminal value. The 2019 INR poll was directionally right in January by only 0.02%. No mechanical sign was assigned to “stay weak” or “stabilise”.

The [source ledger](../data/t06_sources.csv) separates these from individual forecasters, thresholds and shorter horizons. Examples illustrate why the distinction matters.

- **GBPUSD.** On 10 Dec 2025 the two Deutsche Bank year-end levels, EURUSD 1.15 and EURGBP 0.85, imply 1.3529. GBPUSD rose 1.08% from the prior fix to 1.34655 at 31 Dec, gained 2.19% in January, fell 1.66% through March and fell 5.13% through 24 Dec 2026. This is an implied cross, not a published GBP target.
- **AUDUSD.** A 31 Dec 2013 ABC headline put 0.80 in play during 2014. The pair rose 0.69% to 0.8942 on 31 Dec, then fell 2.58% in January, rose 3.20% by March and fell 8.44% by December. Neither the forecaster nor a closing target is identified.
- **USDINR.** HSBC’s 14 Dec 2014 range of 62.5–63 for 2015 was above 62.464 at the prior fix. The pair rose 1.16% to 63.190 by 31 Dec, putting the entire range below the start of the scoring window. Returns were −1.85%, −1.05% and +4.69%. The 4 Dec 2025 Reuters snapshot specified end-November 2026 at 89.65. USDINR fell 0.33% from the prior fixing to 89.869 at December close, then rose to 92.307 on 30 Nov. Neither is an end-December forecast.

### Data and state

- [ECB marks](../data/t06_dates.csv) use published euro reference rates crossed on the same date. These are consistent fixing proxies for local closes. No Yahoo daily FX bars were used. Independent TARGET weekdays remove New Year, Good Friday, Easter Monday, May Day and 25–26 December. No missing leg remains from 2005. All pairs printed 22–24 Dec 2026. The 25th was closed.
- [C12 splits](../data/t06_pre.csv) use the final December observation before the January window. Five and 21 fixing returns, 50/200 averages, US two-year 5/21 changes in bp known by the prior date, 20-day log-return volatility against the previous 252 readings’ median, and public leveraged-fund net, change and three-year rank. Euro, yen, sterling and Australian dollar futures use underlying-currency net. The position as of 21 Dec was public on 23 Dec. Offshore CNH contracts cannot supply onshore CNY positioning. No INR or KRW TFF match.
- [Five nearest per pair](../data/t06_nearest.csv) compare 24 Dec with past December closes on the same C12 distance. They are calendar matches, including years without forecast data. Results and actual endpoint dates are attached. For USDJPY, the closest December vintages in order were 2006, 2021, 2016, 2009 and 2024. January changes were +1.89%, +0.29%, −3.15%, −2.28% and −1.31% against a median −1.115% across 21 Januaries.
- [Auditable records](../data/t06_sources.csv) include date, locator, archive URL, byte hash and source reference where exposed. Article links in that file are attribution only. The data came from the pinned public archives. The Craftrade [description](https://raw.githubusercontent.com/Abiggj/Craftrade/60ea4d90cdbbe9a802b6de64e9384e7ec9bc304c/README.md) identifies its newspaper source. News timestamps reflect archived observations and may be later than first dissemination. Run `python research/d13/code/t06.py` for the tables and chart.

### Sources wanted

Original dated Reuters poll tables, December bank forecast tables for the uncovered vintages and respondents’ individual forecasts or side counts. The original publishers are outside the available host list. The public RBI survey extract located here contains GDP and CPI. ECB professional forecasters’ quarterly average FX assumptions cannot stand in for December terminal levels. Coverage remains selective. The seasonal mechanism is unknown.
