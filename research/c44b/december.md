# January–June 2027 at the last completed settlement

**The five nearest quiet dates are all December 2022.** That makes one winter the entire local benchmark. Its five overlapping windows gave a median 119.5¢ of gross narrowing at 7.2¢ cost. Treating that as five independent observations would give a very misleading impression of confidence.

## From the signal to 24 December

Henry Hub first less sixth, ¢/MMBtu. The [CME holiday schedule](https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/christmas-holiday-settlement-times-2026.pdf) puts the last settlement at **13:30 New York on 24 December 2026**, 02:30 Singapore on 25 December. The normal US window ends at [14:30 ET](https://www.cmegroup.com/trading/energy/files/NYMEX_Energy_Futures_Daily_Settlement_Procedure.pdf). [Snapshot](today.json) · [Dated paths](december_paths.csv) · [Report vintages](december_context.csv) · [Public sources](sources.md).

| NY date | What was known at that close | Gross from entry | Cost to close | Net |
|---|---|---:|---:|---:|
| Dec 16 | January premium 129.8¢ | — | — | — |
| Dec 17 | −29.3¢ against 11.48¢ scale, z −2.55. Premium 100.5¢, 90th seasonal percentile | — | — | — |
| Dec 18 | Next settlement at 102.9¢, after a 2.4¢ bounce | 0.0 | 3.6 | −3.6 |
| Dec 21 | Session 1 | +4.6 | 3.6 | +1.0 |
| Dec 22 | Session 2 | +2.9 | 3.6 | −0.7 |
| Dec 23 | Session 3 | +7.7 | 3.6 | +4.1 |
| Dec 24 | Session 4, premium 87.8¢, 91st seasonal percentile | +15.1 | 3.6 | +11.5 |

- January fell 12.7¢ since entry and June rose 2.4¢. No roll yet. The original January expires on 29 December per the [expiry calendar](sources.md). The fixed test stops before that date. The rolling measure carries expiration-day risk into a new pair and charges another 3.6¢ for a full switch.
- The December 17 fall itself earns nothing in the test. The 15.1¢ since entry amounts to **70.2%** of the historical 21.5¢ gross median. Median gross at four closes was 5.8¢ across all 49 completed falls and 4.1¢ across the nine completed December cases. A lower premium can still rank higher because the five-year comparison moves with the date.
- December's terminal median is **−5.2¢** gross, so the mechanical fraction of −2.90 in [today.json](today.json) has no completion interpretation. Compute changes within each historical path from close four to close 20. Six of nine narrowed further, median **+1.5¢ gross**, range **−45.4 to +108.6¢**, before any remaining roll cost. The median of paired changes differs from subtracting two medians.
- The five [quiet controls](donors.csv.gz) in distance order are 5, 12, 15, 2 and 13 December 2022. Their prior premiums differed by −0.8, −2.5, −5.7, +16.4 and +16.8¢. They meet the frozen proximity test. They do not offer five winters of evidence.

## Physical balance and the crowd

| Public at NY settlement | EIA stock and change, Bcf | Versus seasonal history | Managed money, futures only | Legacy noncommercial |
|---|---|---|---|---|
| Dec 17 and Dec 18 | Week to Dec 11, released Dec 17 at 10:30. 3,756, down 55 | +219 vs published mean, +239 vs study median | Dec 14, public Dec 16. −244,942, −16.10% of OI, percentile 0.6 | −246,458, −16.20% |
| Dec 24 | Week to Dec 18, released Dec 23 at noon. 3,655, down 101 | +227 vs published mean, +240 vs study median | Dec 21, public Dec 23. −211,586, −14.16% of OI, percentile 3.2 | −233,186, −15.61% |

- **A tighter print and abundant stock coexisted.** On the 17th the draw exceeded the archived 43 Bcf expectation by 12. The [EIA comparison](https://www.eia.gov/naturalgas/weekly/supplement/content/bullets_storage_1.html) was a 105 Bcf seasonal draw. [Contemporaneous reporting](https://www.pgjonline.com/news/2026/december/368mmbtu-us-natural-gas-futures-fall-6-on-near-record-output-milder-weather) cited milder forecasts and near-record supply. The [EIA weekly commentary](https://www.eia.gov/naturalgas/weekly/supplement/content/bullets_prices_1.html) described higher demand in the preceding week. Forecasts and observations cover different dates.
- The [23 December release](https://www.tipranks.com/news/the-fly-commod/midwest-leads-weekly-drawdown-from-u-s-natural-gas-stockpiles) was close to consensus. A 101 draw was 1 smaller than the Reuters poll of 102 and 5 larger than the [prior day's WSJ survey of 96](https://www.marketwatch.com/story/analysts-expect-96-billion-cubic-foot-withdrawal-in-u-s-natural-gas-inventories-3440468c). [Newsquawk](https://www.newsquawk.com/headlines/us-eia-natural-gas-stocks-change-dec18--101bbcf-vs-exp--102bbcf-prev--55bbcf) also recorded 102. The frozen [calendar feed](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/us_calendar_tradingview_20261226.csv) has no survey for this release. Its JSON forecast remains null. These are separate press checks. A [23 December market note](https://www.energybuyersguide.com/p/natural-gas-market-note-12232026) still described a mild northern outlook.
- The [CFTC file](https://www.cftc.gov/files/dea/history/fut_disagg_txt_2026.zip) shows 25,220 fewer gross shorts and 8,136 more longs between the two displayed observations, reducing the net short by 33,356. That spans **two** releases under the [changed publication schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm). The 16 December observation published on the 18th at 15:30 ET missed entry. The 21 December observation also arrived after the 23 December settlement. Position percentiles use the previous 156 weeks.
- The net remains unusually short. The report cannot locate a short in January–June or identify a dealer's offset. Colder revisions that put production and heating demand under pressure together are the adverse surprise. [Two historical squeezes](tail_cases.md) illustrate the possible magnitude without assigning a probability to that outcome.

## Every December trigger

The [chart](03_december.png) and [path ledger](december_paths.csv) show every available close. All spreads were January–June at the trigger. In 2019 and 2024 the next close was already February–July. Day four and last gross are cumulative ¢/MMBtu from the next settlement. The final three numeric columns use that row's last verified close. A partial row has no 20-day payoff.

| Signal | z | Entry | Day 4 | Last date | Day | Gross | Cost | Net | Status |
|---|---:|---|---:|---|---:|---:|---:|---:|---|
| 2000-12-12 | −3.63 | Dec 13 | −130.2 | 2001-01-12 | 20 | −49.4 | 7.2 | −56.6 | Complete |
| 2002-12-19 | −2.79 | Dec 20 | +31.4 | 2003-01-09 | 12 | +36.4 | 7.2 | +29.2 | Break Jan 10 |
| 2003-12-22 | −2.18 | Dec 23 | — | 2003-12-23 | 0 | 0.0 | 3.6 | −3.6 | Break Dec 24 |
| 2005-12-22 | −2.84 | Dec 23 | +119.4 | 2006-01-10 | 10 | +219.5 | 7.2 | +212.3 | Break Jan 11 |
| 2006-12-01 | −2.27 | Dec 4 | +20.9 | 2006-12-29 | 18 | +89.5 | 7.2 | +82.3 | Break Jan 2 |
| 2006-12-04 | −2.09 | Dec 5 | +23.6 | 2006-12-29 | 17 | +84.1 | 7.2 | +76.9 | Break Jan 2 |
| 2013-12-06 | −2.03 | Dec 9 | −12.6 | 2014-01-08 | 20 | −11.1 | 7.2 | −18.3 | Complete |
| 2013-12-16 | −2.81 | Dec 17 | −16.6 | 2014-01-16 | 20 | −18.2 | 7.2 | −25.4 | Complete |
| 2016-12-12 | −3.36 | Dec 13 | +8.7 | 2017-01-13 | 20 | +10.2 | 7.2 | +3.0 | Complete |
| 2019-12-27 | −2.62 | Dec 30 | +4.1 | 2020-01-29 | 20 | +11.4 | 3.6 | +7.8 | Complete |
| 2022-12-19 | −2.09 | Dec 20 | −35.0 | 2023-01-20 | 20 | +73.6 | 7.2 | +66.4 | Complete |
| 2024-12-27 | −2.75 | Dec 30 | +17.3 | 2025-01-29 | 20 | +47.7 | 3.6 | +44.1 | Complete |
| 2025-12-09 | −2.24 | Dec 10 | +37.3 | 2026-01-09 | 20 | −5.2 | 7.2 | −12.4 | Complete |
| 2025-12-11 | −2.75 | Dec 12 | +5.4 | 2026-01-13 | 20 | −40.0 | 7.2 | −47.2 | Complete |
| 2026-12-17 | −2.55 | Dec 18 | +15.1 | 2026-12-24 | 4 | +15.1 | 3.6 | +11.5 | Open window |

**Selection matters.** Four of the five broken histories were well ahead of cost at their last verifiable close. The fifth has only its entry. Their missing outcomes may bias the nine complete cases downward. Crossing a broken link would change the rule. Nine complete dates represent just seven episodes. Four beat cost versus 40.3% on ordinary December days. The [exact hit test and circular test](thin.csv) give p = 1.000 and 0.963. The four earlier dates had median −14.65¢ gross and the five later dates +11.4¢, both at 7.2¢ median cost.

## Reports actually available

Shares are net as a percentage of NYMEX NG futures-only open interest at the **signal**. The two CFTC series overlap and cannot be added. The archive's estimated publication calendar applies to the December rows through 2016. Actual release timestamps are used thereafter. [Every dated vintage](december_context.csv) gives contracts, open interest, release clocks and inventories at signal, entry, session four and complete exit. The final column below gives the session-four stock even when the spread path broke before then.

| Signal | CFTC observation | Legacy % | Managed % | Stock week | Bcf | Weekly change | Day 4 Bcf |
|---|---|---:|---:|---|---:|---:|---:|
| 2000-12-12 | Dec 5 | +1.88 | — | Dec 1 | 2,429* | −73 | 2,271* |
| 2002-12-19 | Dec 10 | +2.96 | — | Dec 13 | 2,635 | −159 | 2,635 |
| 2003-12-22 | Dec 16 | −4.15 | — | Dec 12 | 2,850 | −134 | 2,699 |
| 2005-12-22 | Dec 13 | −5.21 | — | Dec 16 | 2,802 | −162 | 2,802 |
| 2006-12-01 | Nov 21 | +4.79 | — | Nov 24 | 3,417 | −32 | 3,406 |
| 2006-12-04 | Nov 28 | +5.82 | — | Nov 24 | 3,417 | −32 | 3,406 |
| 2013-12-06 | Nov 26 | −13.07 | −1.43 | Nov 29 | 3,614 | −162 | 3,533 |
| 2013-12-16 | Dec 10 | −11.17 | +4.16 | Dec 6 | 3,533 | −81 | 3,248 |
| 2016-12-12 | Dec 6 | −5.63 | +8.42 | Dec 2 | 3,953 | −42 | 3,806 |
| 2019-12-27 | Dec 17 | −15.30 | −18.26 | Dec 20 | 3,250 | −161 | 3,192 |
| 2022-12-19 | Dec 13 | −15.42 | −4.82 | Dec 9 | 3,412 | −50 | 3,325 |
| 2024-12-27 | Dec 17 | −8.22 | −4.25 | Dec 20 | 3,529 | −93 | 3,413 |
| 2025-12-09 | Oct 28 | −8.92 | −2.56 | Nov 28 | 3,923 | −12 | 3,746 |
| 2025-12-11 | Nov 10 | −9.12 | −3.44 | Dec 5 | 3,746 | −177 | 3,579 |
| 2026-12-17 | Dec 14 | −16.20 | −16.10 | Dec 11 | 3,756 | −55 | 3,655 |

The two December 2025 position observations were already stale when released on 5 and 10 December after publication delays. The observation dates shown are intentional. The 2019 trigger had still heavier managed shorts than today's but a 71.5 Bcf **deficit** to the study median. The 2025 cases had high inventories but much smaller reported net shorts. No direct read on calendar-spread positioning follows from these reports.

### Before the EIA weekly series

Asterisks mark AGA working gas. The pre-May 2002 EIA weekly field in the machine ledger stays empty. The following figures use the **contemporaneous AGA basis throughout**, reconstructed separately. The [Wednesday release window](https://naturalgasintel.com/news/early-aga-release-lifts-futures-late/) moved to 14:00–14:15 ET in March 2000. The entry-day figure assumes that regular release window. No precise print timestamp was verified.

| NY close | Latest evidence | AGA working gas | Change |
|---|---|---:|---:|
| Dec 12 signal | [Week ended Dec 1](https://www.ogj.com/general-interest/economics-markets/article/17253399/storage-numbers-pump-gas-prices) | 2,429 | −73 |
| Dec 13 entry and Dec 19 fourth close | [Week ended Dec 8](https://www.ogj.com/general-interest/economics-markets/article/17253322/aga-reports-gas-supplies-declined-158-bcf) | 2,271 | −158 |
| Dec 20 publication | [Week ended Dec 15](https://www.ogj.com/general-interest/economics-markets/article/17253403/gas-supplies-down-158-bcf-for-week-aga-reports) | 2,113 | −158 |
| Dec 29 worst mark | [Week ended Dec 22](https://naturalgasintel.com/news/storage-levels-continue-down-precarious-path/) | 1,938 | −175 |
| Jan 12 exit | [Week ended Jan 5](https://naturalgasintel.com/news/storage-and-weather-deliver-market-a-one-two-combo/) | 1,562 | −167 |

The contemporaneous [EIA bulletin](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2000/12_11/pdf/ngweek.pdf) estimated **2,414** for 1 December versus AGA's **2,429**. It applied the same draws to a different starting stock. The [2 January bulletin](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2001/01_02/pdf/ngweek.pdf) showed **1,923** for 22 December. Keep the two stock levels separate. The same EIA archive later records a [Michigan reclassification](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2001/01_16/pdf/ngweek.pdf). Revised history would misstate what was public then.
