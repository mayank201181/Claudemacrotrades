# Growth clusters and the next Fed hike

**Selection on the last release matters.** Of 622 disjoint windows, 125 have a usable prior-close estimate for the final release. Only 70 have one before the first release. Tightening can be priced out during the cluster. Conditioning on pricing at the end misses those cases.

| Pricing cutoff and window | Mostly priced | None priced | All observable clusters |
|---|---:|---:|---:|
| Before first release → decision, hikes / completed meetings | 3/5 | 0/25 | 9/57 |
| Before first release → last release day close, median Δ bp (n) | +0.78 (7) | 0 (28) | 0 (70) |
| Before last release → decision, hikes / completed meetings | 8/9 | 0/44 | 13/82 |
| Before last release → last release day close, median Δ bp (n) | −0.27 (12) | 0 (61) | 0 (125) |
| Same start → following close before FOMC | −0.15 (11) | 0 (50) | 0 (105) |
| Same start → final close before FOMC, background | −0.34 (10) | 0 (61) | 0 (123) |

“Before” means the preceding NYSE close for the indicated release. Mostly priced means more than 15 and at most 25 bp, assuming only a hold or +25. None means ≤0 bp, including cuts. Rates include risk premia and basis. The final pre-meeting change includes intervening news. Treat that longer window as background, **not caused by the event**. Meetings counted once per group can recur across groups. The two cutoffs change the sample as well as the timing.

- **Earlier cutoff, THIN.** The seven last-release dates were 16 June and 9 September 2008 (both holds), 11 December 2015, 15 March 2018 and 19 July 2023 (hikes), 16 and 23 December 2026 (pending). In the two 2008 windows the expected move went from 22.8 to 7.0 to 9.4 bp and from 16.1 to 6.3 to 13.4 bp at the close before the first release, before the last, and on the last day. Both were below the threshold before that final print.
- **Later cutoff, THIN.** [Chart with all dates](charts/t04_fed.png). Ten resolved observations share nine decisions because March 2018 repeats. The two pending December dates share January. Under the ordinary activity-day frequency of 9 hikes in 12 comparable meetings, at least eight in nine has about a 30% chance under independent equal-probability draws. Overlapping decisions and policy cycles make that an illustration. All similarly priced activity dates gave 12/20. Requiring four distinct timestamps leaves 6/7 versus 8/9 without that condition. Counting every overlapping window instead gives 11/16 versus 12/20 across all activity dates.
- **Two threshold breaks.** On 2 June 2016 the strip went 20.5 → 4.5 → 0.5 bp from prior to release to next close. The 31 May effective rate was 0.29% against 0.37% for the previous four observations and on 1 June. Replacing that month-end projection with the trailing five-fixing median gives **4.5 bp before the release**. On 15 March 2023 the path was 21.03 → 14.14 → 20.17 bp. The Fed hiked. Across all cases using the five-fixing variant when the last effective rate falls in the previous month, 9/10 meetings delivered versus 9/10 ordinary and 12/15 all activity.
- **Allow larger hikes.** Above 15 bp without a cap gives 13/17 decisions, −1.03 bp median that day (23 clusters), versus 17/21 and 0 bp (52 ordinary), 20/34 and 0 bp (133 all activity dates). An expectation above 25 bp cannot be interpreted as a binary probability. With the fixing sensitivity the counts become 13/14, 17/18 and 20/23. The apparent total erasure on 5 July 2016 (+62 → −21 bp) starts at −23 bp under that variant. [Sensitivity](t04_sensitivity.csv) · [all windows](t04_clusters.csv) · [disjoint episodes](t04_episodes.csv).

## Release type

Across all eligible sessions, independently of cluster membership, a full erasure requires pricing ≤0 by the release close. Losing 60% means ≤15 bp. Each row starts at >15 through 25 bp at the prior close.

| Release | Misses / dates | Lost 60% by that close | Erased by that close | Erased by next pre-Fed close |
|---|---:|---:|---:|---:|
| Payrolls | 2/6 | 0/6 | 0/6 | 0/6 |
| CPI m/m | 1/6 | 0/6 | 0/6 | 0/4 |
| Services ISM | 3/10 | 1/10 | 0/10 | 0/10 |
| Manufacturing ISM | unavailable | — | — | — |
| All sessions, including non-release dates | — | 9/110 | 1/110 | 1/97 |

Core CPI uses the same six dates as CPI. Services ISM on 3 September 2026 beat by 1.2 points while pricing fell 15.54 → 11.79 → 14.46 bp. A hike followed. The single all-session erasure, 3 April 2012, begins at −0.7 bp with the alternative fixing. Even allowing >25 bp, none of 17 payroll, 13 CPI or 18 services dates reached zero on the day, versus 7/210 eligible days. The 2 September 2016 payroll miss of 29k coincided with a fall from 39.17 to 5 bp but the alternative starting point was 5.83 bp. Most manufacturing reports arrive too early in the month for a nearby contract to price the next meeting from the prior close. No inference about that category. [Release dates](t04_news.csv) · [pricing and controls](t04_policy.csv).

## Market response

Cells give median change in bp followed by positive count / n. Yield bp for the Treasury, simple price bp elsewhere. L is just before the last survey-backed release. P is the preceding close. C0 is that date’s close and C1 the next NYSE close. Ordinary means activity days failing the cluster rule with >15 to 25 bp priced. “All” covers clusters with any observable prior quote. The clocks and sample sizes differ.

| Market and window | Mostly priced | None priced | All | Ordinary |
|---|---:|---:|---:|---:|
| US 2y P → C0 | +0.5 · 6/12 | 0 · 23/61 | 0 · 53/125 | 0 · 11/27 |
| US 2y C0 → C1 | +2 · 8/12 | 0 · 27/61 | 0 · 56/125 | 0 · 11/27 |
| US 2y P → C1 | +1.5 · 7/12 | 0 · 21/61 | 0 · 50/125 | 0 · 13/27 |
| TU L → C0 | −0.7 · 3/11 | 0 · 26/58 | 0 · 55/120 | +0.7 · 13/23 |
| TU L → C1 | −4.7 · 1/10 | +0.7 · 30/58 | 0 · 59/119 | +0.7 · 13/23 |
| DXY L → C0 | +5.1 · 4/7 | +1.6 · 12/23 | +1.6 · 22/41 | +11.8 · 6/11 |
| DXY L → C1 | −2.7 · 2/5 | +13.5 · 13/21 | +11.9 · 20/36 | +13.2 · 6/8 |
| DXY P → C0 | +18.3 · 9/12 | 0 · 29/61 | +2.2 · 65/125 | +10.0 · 20/27 |
| DXY C0 → C1 | +2.7 · 7/12 | +2.1 · 31/61 | −1.8 · 59/125 | +12.8 · 17/27 |
| S&P L → C0 | +27.6 · 6/8 | +17.3 · 28/38 | +15.7 · 53/80 | −29.8 · 4/10 |
| S&P L → C1 | +4.8 · 5/8 | +27.7 · 25/38 | +27.7 · 52/80 | −18.9 · 4/10 |
| S&P P → C0 | −2.6 · 6/12 | +23.4 · 36/61 | +4.0 · 67/125 | +8.0 · 16/27 |
| S&P C0 → C1 | −6.6 · 5/12 | +5.3 · 34/61 | +9.3 · 73/125 | +8.0 · 16/27 |

The daily DXY rise looks ordinary once the prior hike price is matched. The intraday samples are THIN. On 15 September 2026 C1 includes the FOMC itself. Meeting pricing stops before the vote. [Paths with timestamps and C1 flags](t04_paths.csv) · [size, direction and state](t04_splits.csv).

## 28 December and reproducibility

- **December evidence.** In five NYSE sessions from 21 through 28 December, confidence, durable goods, new home sales and goods trade missed. Spending and claims beat. The 28th overlaps the 23rd window. The [TradingView archive](t04_december.csv) at 06:31 UTC on 28 December showed −$148B for trade, matching the 26 December input. It showed −$147.2B after the −$162.7B print. Use the earlier forecast. No survey appeared for wholesale inventories (+0.2%), retail ex autos (−0.3%) or Dallas (−1.9). Neither 6.5 nor 5.0 cited in the brief is accepted as a verified Dallas survey. From 08:30 NY to 17:00 the DXY proxy gained 4.8 price bp. From prior close to C0 it gained 34.1 bp, the S&P lost 16.1 bp and the 2y yield was unchanged. C1 is pending.
- **Universe frozen before prices.** [25 activity headlines](code/t04_calendar.py) spanning employment, consumption, housing, output, surveys, inventories and trade. One vote per report even when clocks coincide. CPI enters only the separate news screen. Actual minus forecast, inverted for claims only to flag weakness. Each [raw gap](t04_releases.csv) divided by its own expanding prior sample SD after 12 prints. No gap for missing forecasts. ForexFactoryScraper via [topic 1](t01_sources.csv) from January 2007 to 4 December 2026, then selected US TradingView events to 28 December. Archive forecasts lack verified survey medians and historical capture times. December tail through the 23rd is retrospective. Payrolls use topic 1’s first prints. [Coverage audit](t04_release_audit.csv) includes holidays, blank fields and intervals over 13 days weekly, 42 monthly or 110 quarterly. No 2004–06 forecast panel. Gaps include the 2022 ADP break and 2025 claims hiatus. Goods begins July 2015, advance wholesale August 2016.
- **Endpoint.** For each session with a qualifying report, count releases since the latest policy decision over five NYSE sessions ending that day. Require four forecasts and three misses. End 1–42 calendar days before the next scheduled decision, excluding policy days. First qualifying day then lock out four sessions. This gives 1,884 flags, 622 disjoint clusters. C12 lists 183 scheduled decisions from 2004 to 2026, seven in 2020. Four emergency actions reset the count and interrupt affected outcome paths. [The Fed’s 12 November notice](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261112a.htm) places the January decision on 27 January 2027.
- **Strip.** [C12](https://github.com/mayank201181/Claudemacrotrades/pull/676) method on Yahoo ZQ daily marks since January 2004. Multiply the contract rate by days in the month, subtract effective rates from Fed H.15 known through the prior day and the projected base through decision day. Divide by remaining days and subtract the base. Base is target through 2007, then last fixing. Require same month and ≥4 days left after the decision. [127 archive checks](t04_strip_check.csv). No deferred strip for most earlier windows. [Daily calculations](t04_pricing.csv) leave these unknown. For January use February less January implied rates times 31/27. At 15:00 NY on 28 December, January and February were 95.835 and 95.650, implying +21.24 bp or 85% under the binary assumption, unchanged from the 24th. The nearby contract had rolled. December 31 and the January decision remain ahead.
- **Clocks.** [Daily DXY and S&P](t03_sources.csv) use Yahoo exchange-date labels. [US 2y](common_sources.csv) is Treasury daily only. [TU](t01_sources.csv) is separate futures price evidence, five-minute CT end stamps to 15:00 NY with Yahoo tail, subject to rolls. Cash S&P minute NY end stamps from 4 January 2010 to 18 September 2026 and daily close at 16:00 or early close. No cash mark before the open. DXY five-minute proxy from 2 January 2018 to 17 July 2026 uses UTC starts converted to NY ends and matched 17:00 closes. December adds Yahoo five-minute bars. Exact endpoints only. [22–28 December audit](t04_audit.csv) has complete daily market closes for 22–24 and 28. No 15:00 ZQ mark on the shortened 24th. H.15 effective rate ends 24 December and the pre-2008 target history ends 11 December 2007. [Year-turn release counts](t04_year_counts.csv) and [split paths](t04_year_turn.csv) use the final open close by 31 December.
- **Pre-state.** Prior session close, C12 definitions from [common](code/common.py). Moves over 5 and 21 sessions, distance to 50 and 200, RV ratio versus one, yield changes and net leveraged funds versus zero, rank versus 50. For S&P, TU and US 2y use the previous calendar day for public macro inputs, with the yield’s own moves through its close. CFTC futures through 21 December published on 23 December. [Targets](t04_targets.csv) at 28 December and [nearest five](t04_nearest.csv) by market and pricing pool with complete daily returns. Missing data remain separate.
- **Run** common and topics 1 and 3 first, then the Python files in code in order t04_inputs, t04_calendar, t04_rates, t04_scan and t04_chart. [Receipts and hashes](t04_sources.csv). Sources wanted include BIS WS_CBPOL and FRED DFEDTAR API requests that returned HTTP 503, earlier forecast vintages, cash 2y intraday and historical deferred ZQ marks.
