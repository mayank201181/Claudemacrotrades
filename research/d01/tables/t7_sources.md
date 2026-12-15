# US curve | Speaker guidance, futures and the published policy path

[Daily scan](../stands_out.md) · [Calculation](../code/t7_curve.py) · [Dated event outcomes](t7_curve.csv) · [Chart](../charts/t7_curve.png)

From January 2006 through 14 December 2026, I screened [Board speeches](https://www.federalreserve.gov/json/ne-speeches.json) and [Chair press conferences](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm). The S&P 500 had to close more than 5% below its running high on both the prior session and the communication date (last close on holidays). The [price index](https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?period1=915148800&period2=1797292800&interval=1d) starts in January 1999. Out of 1,362 entries in the Board file, 634 met the drawdown condition and 290 also matched the broad title filter in the code. I checked those texts for changes in the planned timing, size or persistence of tightening against earlier guidance from the same person, including press conferences for the Chair. The 34 drawdown press conferences since April 2011 are separate from the speech file.

This is a manual selection. Ambiguous changes, inflation concern alone and simple repetitions of a vote are excluded. The date marks a change within this material. Regional bank speeches, interviews, testimony or other remarks may have delivered the message earlier. The first qualifying date starts an episode. Another can start at or after the first Treasury mark one calendar month later. Shifts within that window remain visible below. The three-month windows overlap.

## Speaker evidence

| Speaker | Earlier guidance | New guidance | What changed |
|:--|:--|:--|:--|
| Brainard | [05 Sep 2017](https://www.federalreserve.gov/newsevents/speech/brainard20170905a.htm) “cautious about tightening policy further” | [06 Mar 2018](https://www.federalreserve.gov/newsevents/speech/brainard20180306a.htm) “continued gradual increases in the federal funds rate” | Caution gives way to backing gradual hikes |
| Powell | [15 Dec 2021](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20211215.pdf) “until labor market conditions have reached” | [26 Jan 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20220126.pdf) “raise the federal funds rate at the March meeting” | Names March for conditional liftoff |
| Waller | [17 Dec 2021](https://www.federalreserve.gov/newsevents/speech/waller20211217a.htm) “shortly after our asset purchases end” | [24 Feb 2022](https://www.federalreserve.gov/newsevents/speech/waller20220224a.htm) “100 basis points by the middle of this year” | Liftoff becomes 100bp by midyear |
| Powell | [26 Jan 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20220126.pdf) “raise the federal funds rate at the March meeting” | [16 Mar 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20220316.pdf) “ongoing increases in the target range” | Liftoff becomes a series |
| Powell | [16 Mar 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20220316.pdf) “move more quickly to remove accommodation” | [21 Mar 2022](https://www.federalreserve.gov/newsevents/speech/powell20220321a.htm) “more than 25 basis points at a meeting or meetings” | Specifies increments over 25bp as an option |
| Powell | [21 Mar 2022](https://www.federalreserve.gov/newsevents/speech/powell20220321a.htm) “more than 25 basis points at a meeting or meetings” | [04 May 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20220504.pdf) “additional 50-basis-point increases should be on the table” | Several 50s in play, but rules out an active 75bp debate |
| Waller | [24 Feb 2022](https://www.federalreserve.gov/newsevents/speech/waller20220224a.htm) “100 basis points by the middle of this year” | [30 May 2022](https://www.federalreserve.gov/newsevents/speech/waller20220530a.htm) “another 50 basis points for several meetings” | Repeated 50s and above neutral by year-end |
| Powell | [04 May 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20220504.pdf) “a 75-basis-point increase is not something the Committee is actively considering” | [15 Jun 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20220615.pdf) “either a 50 basis point or a 75 basis point increase” | 75bp becomes a live next move |
| Waller | [30 May 2022](https://www.federalreserve.gov/newsevents/speech/waller20220530a.htm) “another 50 basis points for several meetings” | [18 Jun 2022](https://www.federalreserve.gov/newsevents/speech/waller20220618a.htm) “support a similar-sized move at our July meeting” | Would repeat June’s 75bp in July if data hold |
| Bowman | [21 Feb 2022](https://www.federalreserve.gov/newsevents/speech/bowman20220221a.htm) “additional rate increases will be appropriate” | [23 Jun 2022](https://www.federalreserve.gov/newsevents/speech/bowman20220623a.htm) “an additional rate increase of 75 basis points” | 75bp next, then at least 50bp several times |
| Powell | [27 Jul 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20220727.pdf) “appropriate to slow the pace of increases” | [26 Aug 2022](https://www.federalreserve.gov/newsevents/speech/powell20220826a.htm) “maintaining a restrictive policy stance for some time” | Emphasis shifts to duration and premature easing |
| Brainard | [05 Apr 2022](https://www.federalreserve.gov/newsevents/speech/brainard20220405a.htm) “more neutral position later this year” | [07 Sep 2022](https://www.federalreserve.gov/newsevents/speech/brainard20220907a.htm) “restrictive for some time” | Neutral gives way to sustained restraint |
| Waller | [14 Jul 2022](https://www.federalreserve.gov/newsevents/speech/waller20220714a.htm) “a pace that is dependent on the incoming data” | [09 Sep 2022](https://www.federalreserve.gov/newsevents/speech/waller20220909a.htm) “until at least early next year” | Extends guidance for hikes into 2023 |
| Powell | [21 Sep 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20220921.pdf) “4.6 percent at the end of next year” | [02 Nov 2022](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20221102.pdf) “ultimate level of interest rates will be higher than previously expected” | Higher terminal despite scope to slow |
| Powell | [03 May 2023](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20230503.pdf) “no longer saying that we anticipate” | [14 Jun 2023](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20230614.pdf) “nearly all Committee participants view it as likely” | Further hikes likely despite the pause |
| Waller | [24 May 2023](https://www.federalreserve.gov/newsevents/speech/waller20230524a.htm) “whether we should hike or skip” | [13 Jul 2023](https://www.federalreserve.gov/newsevents/speech/waller20230713a.htm) “two more 25-basis-point hikes” | Reveals a 50bp higher year-end path |

## Market response

[Treasury par yields](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv) use the first daily observation on or after the speech, moving to the next session for remarks at or after 15:30 ET. Forward observations are the first available on or after one or three calendar months from that mark. Slope is 10y less 2y. Columns marked Δ are in basis points. Positive Δ slope means steepening.

[30-day Fed funds futures](https://raw.githubusercontent.com/pst-group/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/FED.csv) ([contract reference](https://raw.githubusercontent.com/pst-group/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/csvconfig/instrumentconfig.csv)) use 100 less price for the calendar month six months ahead. Δ FF is the change from the prior Treasury session for that same expiry, matching the latest common whole hour among 22, 21 and 20 in the archive. Its time zone is unspecified. I omitted the 23 tag because it sometimes appears to represent a different session. The expiry is matched across carry, price and forward columns even on roll dates. These are rounded market marks for monthly average effective rates. They include risk premia. Neither the futures nor yield move isolates the speech or removes other news.

| Speech | First | Mark | SPX drawdown | FF expiry @ hour | FF % | Δ FF | 2y % | Δ 2y day | Slope bp | Δ 2y 1m / 3m | Δ slope 1m / 3m |
|:--|:--|:--|--:|:--|--:|--:|--:|--:|--:|--:|--:|
| 2018-03-06 Brainard | Yes | 07 Mar | -5.04% | 2018-09 @ 21 | 1.895 | 0 | 2.25 | 0 | +64 | +4 / +25 | −15 / −21 |
| 2022-01-26 Powell | Yes | 26 Jan | -9.31% | 2022-07 @ 21 | 0.750 | +8.5 | 1.13 | +11 | +72 | +31 / +141 | −33 / −49 |
| 2022-02-24 Waller | · | 25 Feb | -10.59% | 2022-08 @ 21 | 1.110 | −1.5 | 1.55 | +1 | +42 | +75 / +93 | −24 / −15 |
| 2022-03-16 Powell | Yes | 16 Mar | -9.15% | 2022-09 @ 20 | 1.350 | +1.5 | 1.95 | +10 | +24 | +51 / +119 | +15 / −10 |
| 2022-03-21 Powell | · | 21 Mar | -6.99% | 2022-09 @ 20 | 1.560 | +14 | 2.14 | +17 | +18 | +54 / +107 | +4 / −8 |
| 2022-05-04 Powell | Yes | 04 May | -10.35% | 2022-11 @ 22 | 2.510 | −11.5 | 2.66 | −12 | +27 | +7 / +37 | +4 / −62 |
| 2022-05-30 Waller | · | 31 May | -13.31% | 2022-11 @ 20 | 2.480 | +9 | 2.53 | +6 | +32 | +39 / +92 | −26 / −62 |
| 2022-06-15 Powell | Yes | 15 Jun | -20.99% | 2022-12 @ 22 | 3.390 | −14.5 | 3.20 | −25 | +13 | −7 / +67 | −33 / −55 |
| 2022-06-18 Waller | · | 21 Jun | -23.39% | 2022-12 @ 20 | 3.505 | +5 | 3.21 | +4 | +10 | −11 / +81 | −29 / −61 |
| 2022-06-23 Bowman | · | 23 Jun | -20.87% | 2022-12 @ 20 | 3.375 | −5.5 | 3.01 | −5 | +8 | −1 / +119 | −27 / −59 |
| 2022-08-26 Powell | Yes | 26 Aug | -15.40% | 2023-02 @ 20 | 3.740 | +1 | 3.37 | +2 | −33 | +90 / +109 | −6 / −44 |
| 2022-09-07 Brainard | · | 07 Sep | -17.03% | 2023-03 @ 22 | 3.880 | −5 | 3.45 | −5 | −18 | +85 / +81 | −23 / −66 |
| 2022-09-09 Waller | · | 09 Sep | -15.20% | 2023-03 @ 20 | 3.990 | +7 | 3.56 | +8 | −23 | +74 / +77 | −14 / −53 |
| 2022-11-02 Powell | Yes | 02 Nov | -21.62% | 2023-05 @ 20 | 5.075 | +3 | 4.61 | +7 | −51 | −33 / −52 | −26 / −18 |
| 2023-06-14 Powell | Yes | 14 Jun | -8.84% | 2023-12 @ 21 | 5.210 | +4.5 | 4.74 | +7 | −91 | 0 / +26 | 0 / +20 |
| 2023-07-13 Waller | Yes | 14 Jul | -5.97% | 2024-01 @ 21 | 5.350 | +5.5 | 4.74 | +15 | −91 | +22 / +35 | +14 / +53 |

## Fed funds futures by delivery month

Each cell gives the implied monthly average effective rate in % and the change in bp from the previous Treasury session. Month offsets start from the Treasury mark. The public file carries only three contracts at a time. A dash means no matched pair at the hour used above.

| Speech | +5 months | +6 months | +7 months | +8 months |
|:--|--:|--:|--:|--:|
| 2018-03-06 Brainard | 1.885 / −0.5 | 1.895 / 0 | 2.030 / 0 | — |
| 2022-01-26 Powell | — | 0.750 / +8.5 | 0.845 / +10.5 | 0.900 / +12 |
| 2022-02-24 Waller | — | 1.110 / −1.5 | 1.170 / −1 | 1.315 / −1.5 |
| 2022-03-16 Powell | 1.275 / 0 | 1.350 / +1.5 | 1.530 / +4.5 | — |
| 2022-03-21 Powell | — | 1.560 / +14 | 1.755 / +16.5 | — |
| 2022-05-04 Powell | 2.245 / −11 | 2.510 / −11.5 | — | — |
| 2022-05-30 Waller | — | 2.480 / +9 | 2.630 / +9.5 | 2.735 / +9 |
| 2022-06-15 Powell | 3.205 / −12.5 | 3.390 / −14.5 | 3.520 / −16 | — |
| 2022-06-18 Waller | — | 3.505 / +5 | 3.620 / +5.5 | — |
| 2022-06-23 Bowman | — | 3.375 / −5.5 | 3.450 / −6.5 | 3.510 / −8 |
| 2022-08-26 Powell | — | 3.740 / +1 | 3.755 / 0 | 3.790 / +0.5 |
| 2022-09-07 Brainard | 3.865 / −4.5 | 3.880 / −5 | — | — |
| 2022-09-09 Waller | 3.980 / +7 | 3.990 / +7 | 4.010 / +7 | — |
| 2022-11-02 Powell | 4.995 / +1 | 5.075 / +3 | 5.075 / +4 | — |
| 2023-06-14 Powell | 5.255 / +3.5 | 5.210 / +4.5 | 5.185 / +6 | — |
| 2023-07-13 Waller | — | 5.350 / +5.5 | — | — |

## When the projected policy path rose

The December comparison is a separate screen. From September 2015, use Table 1 of the Summary of Economic Projections (SEP) for every publication meeting both drawdown conditions. Compare the median for the end of the following calendar year with the same year's median in the previous published projection. All qualifying dates appear here, including flat and lower revisions. The summary uses only higher revisions with mature outcomes. Some dates also feature in the speaker list. Do not add the samples.

| SEP | SPX drawdown | Target year | Prior → new median % | Higher | Δ FF | Δ 2y day | Δ 2y 1m / 3m | Δ slope 1m / 3m |
|:--|--:|--:|--:|:--|--:|--:|--:|--:|
| [2015-09-17](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20150917.htm) | -6.60% | 2016 | 1.6 → 1.4 | · | −10 | −12 | −9 / +30 | −8 / −27 |
| [2018-03-21](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20180321.htm) | -5.60% | 2019 | 2.7 → 2.9 | Yes | −1.5 | −3 | +18 / +25 | −9 / −24 |
| [2018-12-19](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20181219.htm) | -14.46% | 2019 | 3.1 → 2.9 | · | +3 | −2 | −5 / −17 | +2 / +1 |
| [2020-06-10](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20200610.htm) | -5.79% | 2021 | 1.9 → 0.1 | · | −1 | −3 | −1 / −3 | −9 / −4 |
| [2020-09-16](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20200916.htm) | -5.46% | 2021 | 0.1 → 0.1 | · | +0.5 | 0 | 0 / −1 | +7 / +24 |
| [2022-03-16](https://www.federalreserve.gov/monetarypolicy/fomcprojtable20220316.htm) | -9.15% | 2023 | 1.6 → 2.8 | Yes | +1.5 | +10 | +51 / +119 | +15 / −10 |
| [2022-06-15](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20220615.htm) | -20.99% | 2023 | 2.8 → 3.8 | Yes | −14.5 | −25 | −7 / +67 | −33 / −55 |
| [2022-09-21](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20220921.htm) | -20.99% | 2023 | 3.8 → 4.6 | Yes | +9.5 | +6 | +47 / +19 | +23 / −2 |
| [2022-12-14](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20221214.htm) | -16.70% | 2023 | 4.6 → 5.1 | Yes | +1 | +1 | −5 / −3 | +9 / +18 |
| [2023-03-22](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20230322.htm) | -17.92% | 2024 | 4.1 → 4.3 | Yes | −9.5 | −21 | +16 / +81 | −12 / −49 |
| [2023-06-14](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20230614.htm) | -8.84% | 2024 | 4.3 → 4.6 | Yes | +4.5 | +7 | 0 / +26 | 0 / +20 |
| [2023-09-20](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20230920.htm) | -8.22% | 2024 | 4.6 → 5.1 | Yes | +4 | +4 | −5 / −78 | +63 / +29 |
| [2025-03-19](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20250319.htm) | -7.63% | 2026 | 3.4 → 3.4 | · | — | −5 | −24 / −9 | +41 / +22 |
| [2026-12-09](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20261209.htm) | -7.17% | 2027 | 4.1 → 4.6 | Yes | — | −5 | — / — | — / — |

## December context

[Waller, 10 November](https://www.federalreserve.gov/newsevents/speech/waller20261110a.htm) put a conditional 50bp hike on the table before the drawdown reached 5%. [Cook, 20 November](https://www.federalreserve.gov/newsevents/speech/cook20261120a.htm) explained the case for her [28 October dissent](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm). [Warsh, 9 December](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20261209.pdf) reported the higher 2027 path but had not submitted a dot himself (p. 1). He kept January open (pp. 9–10) and the distinction between 'tighter' and 'tight' was already in his [28 October remarks](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20261028.pdf) (p. 2). The [9 December decision](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm) raised the target range by 25bp to 4–4.25%.

At the 14 December close the S&P stood at 6,984.58, down 10.67% from the 6 October high close of 7,818.93. The 2y and 10y were 4.72% and 4.86%. On 8 December, before the decision, they had been 4.83% and 5.01%.

[Public CME FedWatch mirror](https://raw.githubusercontent.com/zuowood1234/cme-fedwatch-tracker/1d1e9beb175e4e048ce1ae50f2b9376d40c2def5/data/fedwatch_history.csv), [scheduled at 08:50 SGT](https://raw.githubusercontent.com/zuowood1234/cme-fedwatch-tracker/1d1e9beb175e4e048ce1ae50f2b9376d40c2def5/README.md). These snapshots precede the corresponding New York closes. The 9 December row predates the decision, 10 December follows it. The 14 December row is an earlier observation than the Monday close. The futures columns are 100 less contract mid for monthly effective rates. Post-meeting midpoints use the weighted midpoint of each published target range, normalising rounded probabilities. The malformed current-target field is ignored.

| Date, SGT | Jan / Mar / Jun 2027 futures % | Jan / Mar / Jun post-meeting % | Jan target ≥4.25–4.50% |
|:--|--:|--:|--:|
| 2026-12-09 | 4.1675 / 4.4050 / 4.6800 | 4.3125 / 4.4940 / 4.6902 | 71.5% |
| 2026-12-10 | 4.1675 / 4.4100 / 4.6675 | 4.3115 / 4.4935 / 4.6750 | 74.6% |
| 2026-12-14 | 4.1625 / 4.4225 / 4.6525 | 4.3318 / 4.5012 / 4.6650 | 82.7% |

Sources retrieved 15 December 2026. Trading dates after March 2024 are absent from the historical contract file. The December 2026 strip above uses a separate archive.
