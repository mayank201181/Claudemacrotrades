# 7 · Serial highs at the year-end

**Turkey changes the pooled result.** The USD pair finished above the December fix by January session 20 on 15/19 dates, against 209/311 matching non-December anchors. Without Turkey it was 7/11 versus 134/228. Median USD gains outside TRY were actually smaller in January (+0.15% versus +0.25%). Every counted TRY January was positive at day 20, 8/8, but so were 75/83 comparable other months. A run of eight has roughly 44% probability at that frequency under independent draws.

## What counts

* Local units per USD. A new one-year high must strictly exceed all 252 preceding reference marks. Ties do not count. At each end of month since Jan 1995, count these dates in the 12 calendar months just completed and require ≥15 highs plus a finish ≥99% of that window's highest mark. In December this is the calendar year. No missing reference mark is skipped in a state or return window.
* Audited the series and annual meeting coverage, then froze [the 4,224 month-end observations](t07_screen.csv) before measuring any reactions. [All individual highs](t07_highs.csv) identify the prior maximum. The comparison counts country-months. Adjacent windows overlap and countries share USD shocks. The exercise does not impose independence.
* **Window.** From the last reference fix of the anchor month to the fifth or twentieth reference fix in the following calendar month. At year-end the first leg through the final December fix is 0%. The second leg is the January return shown. A weekend or market closure uses the last grid day of December. Where fewer than 20 reference sessions fit in the following month the primary day-20 cell is unavailable. A supplemental 20-session count below can run beyond that month. [All dates and endpoints](t07_months.csv) include separate December and January legs for November controls reaching the new year.
* 28 Dec 2026 is provisional. No reaction is counted and no forecast is substituted. Final 2026 qualification requires the remaining December fixes. A pressure release as year-end liquidity normalises is plausible. [Sato, 7 Dec 2015, BIS speech r151229g](https://www.bis.org/pages/download-central-bankers-speeches/speeches-2015.zip) describes thinner liquidity under regulatory constraints around reporting dates. Whether that causes these spot paths is unknown.

## As of the 28 Dec 2026 reference date

Gap to the calendar high, 5/21-session changes and distances from the 50/200 means in %. RV is 20-session volatility divided by its prior 252-session median. US two-year changes at the previous US data cutoff were +4 and +22 bp over 5 and 21 observations. Last available leveraged net contracts and percentile are shown where covered. Dates, policy and pre-state at every anchor are in [the month-end ledger](t07_months.csv).

|Pair suffix|Mark|Highs|Gap|Pass|5 / 21|50 / 200|RV|Lev net / percentile|
|---|---:|---:|---:|---|---:|---:|---:|---:|
| PHP | 64.4516 | 41 | 0.00 | yes | +0.48 / +1.14 | +1.05 / +3.87 | 0.61 | — |
| IDR | 18,448.0004 | 36 | 0.00 | yes | +0.15 / +0.30 | +0.98 / +3.49 | 0.47 | — |
| INR | 93.4958 | 26 | -3.44 | no | +1.28 / +1.13 | +0.00 / -1.29 | 1.03 | — |
| KRW | 1,339.4025 | 13 | -14.04 | no | -0.42 / -0.39 | +0.36 / -5.88 | 0.85 | — |
| TWD | 33.0570 | 13 | -0.25 | no | -0.25 / +0.36 | +0.55 / +3.02 | 0.59 | — |
| MYR | 4.1675 | 3 | -0.49 | no | -0.44 / +1.21 | +1.21 / +2.72 | 1.07 | — |
| THB | 34.0405 | 13 | -0.47 | no | -0.47 / -0.07 | +0.54 / +2.57 | 0.94 | — |
| VND | 25,970.0000 | 0 | -1.46 | no | -0.29 / +0.56 | +0.40 / -0.58 | 3.00 | — |
| BRL | 5.6777 | 9 | -5.34 | no | +0.04 / -1.52 | +1.63 / +8.73 | 1.17 | +13,332 / 84 |
| MXN | 19.9578 | 16 | -0.44 | yes | -0.15 / +1.46 | +3.85 / +11.65 | 0.90 | +4,853 / 28 |
| TRY | 51.6480 | 219 | 0.00 | yes | +0.45 / +1.92 | +2.14 / +8.20 | 0.93 | — |

**PHP press count.** The unrounded reference series made 41 fresh 252-session highs through 28 Dec. All 41 also exceeded every earlier fix in the continuous run beginning 4 Jan 1999. Rounding the series to two decimals gives 38. [Dated counts](t07_php.csv) do not reproduce 36 on this clock. A domestic close and different precision can change that count. We have no underlying press log.

## Matched outcomes

Cells show **USD higher / n · median %**. Higher is strict, so ties are in n. All-date columns cover every eligible anchor with a known screen and complete path in that horizon. The last column is the simple probability of at least the observed number of USD gains using the other matching month-end frequency and independent draws. Thin results are descriptive. [Full counts, ties, both tails, medians and years](t07_comparison.csv).

### Last December fix to January session 5, against other month-end to next session 5

|Group|Qualifying Dec|Same state elsewhere|All Dec|All other ends|Chance ≥ gains|
|---|---:|---:|---:|---:|---:|
| All | 15/21 · +0.15 | 206/341 · +0.17 | 159/300 · +0.06 | 1659/3396 · -0.00 | 21.1% |
| ex TRY | 7/12 · +0.07 | 130/249 · +0.07 | 142/271 · +0.04 | 1464/3074 · -0.02 | 44.8% |
| PHP | 0/2 · -0.60 | 21/44 · -0.02 | 13/25 · +0.03 | 120/286 · -0.10 | 100.0% |
| IDR | 0/1 · -0.93 | 15/25 · +0.21 | 15/26 · +0.28 | 153/298 · +0.03 | 100.0% |
| INR | 3/3 · +0.13 | 25/51 · -0.02 | 18/31 · +0.06 | 165/352 · -0.02 | 11.8% |
| KRW | 0/2 · -0.50 | 14/26 · +0.21 | 21/31 · +0.35 | 165/348 · -0.05 | 100.0% |
| TWD | 1/1 · +1.07 | 6/14 · -0.44 | 15/30 · +0.01 | 171/340 · +0.01 | 42.9% |
| MYR | 0 dates | 12/15 · +0.32 | 14/31 · -0.02 | 179/352 · +0.00 | — |
| THB | 0 dates | 7/22 · -0.25 | 15/30 · +0.00 | 161/333 · -0.01 | — |
| VND | 1/1 · +0.15 | 10/19 · +0.05 | 5/9 · +0.15 | 53/111 · +0.00 | 52.6% |
| BRL | 1/1 · +0.08 | 15/24 · +0.13 | 16/28 · +0.17 | 143/317 · -0.18 | 62.5% |
| MXN | 1/1 · +2.40 | 5/9 · +1.02 | 10/30 · -0.41 | 154/337 · -0.17 | 55.6% |
| TRY | 8/9 · +1.16 | 76/92 · +0.40 | 17/29 · +0.19 | 195/322 · +0.25 | 51.9% |

### Last December fix to January session 20, against other month-end to next session 20 within that month

|Group|Qualifying Dec|Same state elsewhere|All Dec|All other ends|Chance ≥ gains|
|---|---:|---:|---:|---:|---:|
| All | 15/19 · +1.07 | 209/311 · +0.60 | 138/292 · -0.04 | 1680/3124 · +0.11 | 20.1% |
| ex TRY | 7/11 · +0.15 | 134/228 · +0.25 | 119/264 · -0.14 | 1477/2826 · +0.07 | 49.9% |
| PHP | 2/2 · +0.68 | 22/42 · +0.07 | 14/25 · +0.08 | 140/269 · +0.06 | 27.4% |
| IDR | 1/1 · +0.04 | 15/22 · +0.71 | 11/26 · -0.67 | 157/277 · +0.20 | 68.2% |
| INR | 1/3 · -0.46 | 34/49 · +0.23 | 14/30 · -0.08 | 182/321 · +0.15 | 97.1% |
| KRW | 1/2 · +0.20 | 13/21 · +0.45 | 16/30 · +0.25 | 154/319 · -0.10 | 85.5% |
| TWD | 0/1 · -0.36 | 6/13 · -0.44 | 13/29 · -0.22 | 166/312 · +0.10 | 100.0% |
| MYR | 0 dates | 10/15 · +1.03 | 10/30 · -0.15 | 167/321 · +0.02 | — |
| THB | 0 dates | 7/20 · -0.45 | 10/29 · -0.99 | 148/305 · -0.04 | — |
| VND | 1/1 · +0.15 | 8/16 · +0.01 | 3/9 · -0.35 | 56/98 · +0.12 | 50.0% |
| BRL | 0 dates | 14/21 · +0.58 | 13/27 · -0.00 | 158/295 · +0.25 | — |
| MXN | 1/1 · +5.45 | 5/9 · +0.74 | 15/29 · +0.38 | 149/309 · -0.15 | 55.6% |
| TRY | 8/8 · +2.61 | 75/83 · +1.71 | 19/28 · +0.97 | 203/298 · +1.48 | 44.4% |

**January 1999 is short on this publication grid.** Session 19 on 29 Jan was +71.29% in USDBRL and +5.90% in USDTRY, both from 31 Dec. Session 20 was 1 Feb. Allowing 20 sessions even into February gives 17/21 USD gains, median +1.12%, against 225/332 and +0.69% after matching other month-ends. This second comparison excludes non-December controls crossing the year boundary. All qualifying year-ends below have a five-session mark. MYR and THB have no qualifying December in observed history.

## Every qualifying completed December

From the dated last fix to sessions 5 and 20 **in January**. Two Feb figures appear only as supplemental endpoints. Gap and changes in %. Policy is the next covered decision strictly after the stated month-end, regardless of which month it occurs in.

|Anchor|Count / gap|5 date · %|20 %|Next meeting|
|---|---:|---:|---:|---|
| PHP 2003-12-31 | 25 / -0.31 | 08 Jan · -0.73 | +0.87 |  unknown |
| PHP 2016-12-30 | 24 / -0.93 | 06 Jan · -0.47 | +0.49 | 2017-02-09 hold |
| IDR 2013-12-31 | 44 / -0.50 | 08 Jan · -0.93 | +0.04 | 2014-01-09 hold |
| INR 2000-12-29 | 39 / -0.52 | 08 Jan · +0.06 | -0.46 |  unknown |
| INR 2022-12-30 | 26 / -0.45 | 06 Jan · +0.13 | -1.27 | 2023-02-08 raise |
| INR 2024-12-31 | 25 / 0.00 | 08 Jan · +0.34 | +1.12 | 2025-02-07 cut |
| KRW 1996-12-31 | 24 / -0.18 | 08 Jan · -0.12 | +2.30 |  unknown |
| KRW 2024-12-31 | 20 / 0.00 | 08 Jan · -0.89 | -1.90 | 2025-01-16 hold |
| TWD 2014-12-31 | 27 / -0.42 | 08 Jan · +1.07 | -0.36 | 2015-03-26 hold |
| VND 2018-12-31 | 25 / -0.69 | 08 Jan · +0.15 | +0.15 |  unknown |
| BRL 1998-12-31 | 113 / -0.04 | 08 Jan · +0.08 | — · +63.01 on 1 Feb | 1999-01-18 cut |
| MXN 2015-12-31 | 30 / -0.21 | 08 Jan · +2.40 | +5.45 | 2016-02-04 hold |
| TRY 1997-12-31 | 174 / 0.00 | 08 Jan · +2.33 | +4.61 |  unknown |
| TRY 1998-12-31 | 143 / -0.04 | 08 Jan · +1.73 | — · +6.80 on 1 Feb |  unknown |
| TRY 1999-12-30 | 162 / 0.00 | 07 Jan · -0.45 | +2.50 |  unknown |
| TRY 2013-12-31 | 18 / -0.69 | 08 Jan · +1.37 | +4.22 | 2014-01-21 hold |
| TRY 2016-12-30 | 21 / -0.85 | 06 Jan · +2.86 | +10.25 | 2017-01-24 hold |
| TRY 2022-12-30 | 74 / -0.00 | 06 Jan · +0.27 | +0.49 | 2023-01-19 hold |
| TRY 2023-12-29 | 186 / 0.00 | 08 Jan · +1.16 | +2.72 | 2024-01-25 raise |
| TRY 2024-12-31 | 123 / 0.00 | 08 Jan · +0.06 | +1.17 | 2025-01-23 cut |
| TRY 2025-12-31 | 162 / 0.00 | 08 Jan · +0.19 | +1.07 | 2026-01-22 cut |

## Next decision

Raise / hold / cut / unknown, in numbers of anchors. Shares across countries can be distorted by calendar coverage. More than one anchor can precede the same meeting.

|Group|Qualifying Dec|Qualifying other|All Dec|All other|
|---|---|---|---|---|
| All | 2 / 8 / 4 / 7 | 68 / 92 / 29 / 152 | 22 / 102 / 34 / 143 | 288 / 1146 / 347 / 1615 |
| ex TRY | 1 / 5 / 2 / 4 | 57 / 70 / 13 / 109 | 21 / 92 / 29 / 130 | 271 / 1035 / 313 / 1455 |
| PHP | 0 / 1 / 0 / 1 | 18 / 17 / 3 / 6 | 1 / 11 / 2 / 11 | 32 / 100 / 32 / 122 |
| IDR | 0 / 1 / 0 / 0 | 10 / 12 / 0 / 3 | 1 / 11 / 2 / 13 | 20 / 116 / 24 / 138 |
| INR | 1 / 0 / 1 / 1 | 6 / 14 / 5 / 26 | 2 / 8 / 4 / 17 | 20 / 109 / 33 / 190 |
| KRW | 0 / 1 / 0 / 1 | 4 / 4 / 1 / 17 | 2 / 13 / 0 / 16 | 21 / 134 / 19 / 174 |
| TWD | 0 / 1 / 0 / 0 | 4 / 2 / 0 / 8 | 1 / 7 / 2 / 20 | 8 / 95 / 13 / 224 |
| MYR | 0 / 0 / 0 / 0 | 6 / 4 / 0 / 5 | 1 / 10 / 1 / 19 | 11 / 112 / 13 / 216 |
| THB | 0 / 0 / 0 / 0 | 2 / 7 / 1 / 12 | 1 / 10 / 4 / 15 | 22 / 124 / 28 / 159 |
| VND | 0 / 0 / 0 / 1 | 0 / 0 / 0 / 19 | 0 / 0 / 0 / 9 | 0 / 0 / 0 / 111 |
| BRL | 0 / 0 / 1 / 0 | 5 / 6 / 2 / 11 | 7 / 9 / 9 / 3 | 83 / 95 / 94 / 45 |
| MXN | 0 / 1 / 0 / 0 | 2 / 4 / 1 / 2 | 5 / 13 / 5 / 7 | 54 / 150 / 57 / 76 |
| TRY | 1 / 3 / 2 / 3 | 11 / 22 / 16 / 43 | 1 / 10 / 5 / 13 | 17 / 111 / 34 / 160 |

Use [published decision dates and directions](market_meetings.csv) from C47, Copom minutes, Banxico releases and CBRT summaries. Where the rate direction uses BIS effective data it refers to the tracked policy instrument around the meeting. Other corridor rates or liquidity tools can move separately. For example, the 21 Jan 2014 Turkish meeting is a hold on that definition, before a separate 28 Jan hike. Require a prior meeting and no more than 90 days between dates (110 for Taiwan). Exclude Turkish intervals ending Sep 2008, Jun 2015, Apr 2016 or Nov 2021 because those stretches skip meetings. The [calendar audit](market_meeting_audit.csv) gives sources' years and gaps. The core file has dates only for Taiwan. Vietnam has no verified calendar.

**Decision cross-check.** The [original table](t07_policy.csv) captured directions for 10 of the 21 frozen December anchors. [Independent records](t07_policy_check.csv) supply four additional outcomes without changing any FX date, test or return. The [table above](t07_policy_reviewed.csv) applies the checks to all classified anchors. For Taiwan, the Investing calendar matches the C47 date and prior published rate on 26 Mar 2015, 1.875% unchanged. For Brazil, consecutive minutes 31–32 and the BIS print confirm 29% to 25% on 18 Jan 1999, an earlier policy regime. For Turkey, adjacent one-week repo decisions and the following BIS prints agree on two cuts, to 45% on 23 Jan 2025 and 37% on 22 Jan 2026. The 2023 supplementary calendar was unavailable. [Sources and exact record numbers](code/t07_policy_check.py).

**When the next decision is unknown**, these BIS effective-rate observations supply context only. We show the first changed observed rate within 60 days after the anchor, or the final observation in that period if unchanged. Meeting dates cannot be inferred from this. No reliable rate series spans the remaining unknown cases.

|Anchor|Prior %|Effective observation %|
|---|---:|---:|
| PHP 2003 | 2003-12-30 · 6.75 | 2004-02-27 · 6.75 |
| INR 2000 | 2000-12-29 · 8.00 | 2001-02-17 · 7.50 |

## The Asian names currently qualifying

**THIN and selected after inspection.** Both PHP cases and the IDR case saw a negative USD return through session 5 and a positive USD return through session 20, each measured from the year-end fix. Two USDPHP paths started 31 Dec 2003 and 30 Dec 2016, and one USDIDR path started 31 Dec 2013. That sequence appeared in 13/64 qualifying other ends, 7/51 all Decembers and 98/546 other ends overall for these two pairs. The crude chance of all three is (13/64)³, about 0.84%, before allowing for selection or dependent months. The individual references are 9/42 for PHP and 4/22 for IDR.

* Requiring both legs to clear 0.10% from the starting mark reduces the count to 2/3 against 8/64. On shifted Yahoo daily bars at the same frozen dates, the unbuffered count is 2/3 versus 10/56. The buffered result is 0/3 versus 5/56. IDR at +20 was +0.04% on the primary reference clock and −0.11% on the alternative. [All clock and size comparisons](t07_path_test.csv), [case-level checks](t07_clock_cases.csv) and [indexed returns by day](t07_paths.csv).
* Both current USD pairs rose into the anchor over 5 and 21 sessions. None of the three historical pairs did both. In each previous case US 2y had risen over five observations. There is no covered leveraged-funds series for either pair.

## Previous state and five nearest settings

The [full split](t07_splits.csv) gives country, pooled and ex-TRY cells with n, dates, USD gains and medians for both horizons. Each row compares with the same split on other qualifying month-ends and with the unsplit counts. A non-positive move includes unchanged. An unknown stays separate. State is at the anchor, with US yields and TFF data lagged one calendar day. Only BRL and MXN have verified leveraged contracts here.

At +20, a rising USD pair over the preceding week gave 12/14 higher versus 166/233 elsewhere. After a flat or down week it was 3/5 versus 43/78. Above-median RV produced 8/9 versus 119/175, and lower or equal RV 7/10 versus 90/136. All 19 were above their 200-day mean, as were all 311 matched starts, so that split has no contrast.

Below are the nearest five previous qualifying Decembers by shared C12 state distance for each passing 28 Dec anchor. [All 11 current anchors](t07_nearest.csv) also have five nearest same-pair qualifying non-December controls with available 20-session paths. Distances use pre-state alone. Returns below use the same final December mark to January session 5 or 20 rule.

|Target|Rank|Historical anchor|Distance|5 %|20 %|Next action|
|---|---:|---|---:|---:|---:|---|
| PHP | 1 | TRY 2025-12-31 | 0.47 | +0.19 | +1.07 | cut |
| PHP | 2 | BRL 1998-12-31 | 0.55 | +0.08 | — | cut |
| PHP | 3 | TRY 2024-12-31 | 0.65 | +0.06 | +1.17 | cut |
| PHP | 4 | PHP 2016-12-30 | 0.67 | -0.47 | +0.49 | hold |
| PHP | 5 | KRW 1996-12-31 | 0.72 | -0.12 | +2.30 | unknown |
| IDR | 1 | TRY 2025-12-31 | 0.57 | +0.19 | +1.07 | cut |
| IDR | 2 | PHP 2016-12-30 | 0.58 | -0.47 | +0.49 | hold |
| IDR | 3 | BRL 1998-12-31 | 0.59 | +0.08 | — | cut |
| IDR | 4 | TRY 2024-12-31 | 0.74 | +0.06 | +1.17 | cut |
| IDR | 5 | TRY 2022-12-30 | 0.88 | +0.27 | +0.49 | hold |
| MXN | 1 | IDR 2013-12-31 | 0.50 | -0.93 | +0.04 | hold |
| MXN | 2 | TRY 2025-12-31 | 0.68 | +0.19 | +1.07 | cut |
| MXN | 3 | TWD 2014-12-31 | 0.69 | +1.07 | -0.36 | hold |
| MXN | 4 | KRW 1996-12-31 | 0.71 | -0.12 | +2.30 | unknown |
| MXN | 5 | TRY 1998-12-31 | 0.79 | +1.73 | — | unknown |
| TRY | 1 | TRY 2025-12-31 | 0.50 | +0.19 | +1.07 | cut |
| TRY | 2 | KRW 1996-12-31 | 0.50 | -0.12 | +2.30 | unknown |
| TRY | 3 | TWD 2014-12-31 | 0.54 | +1.07 | -0.36 | hold |
| TRY | 4 | BRL 1998-12-31 | 0.66 | +0.08 | — | cut |
| TRY | 5 | TRY 2024-12-31 | 0.68 | +0.06 | +1.17 | cut |

## Publication grid and missing observations

BIS reference dates with at least four of seven major series published, weekdays excluding 1 Jan and 25 Dec. Before 2000 also require a joint H.10 publication date, since INR and BRL omit US holidays in 1999. Use BIS, then ECB cross, Fed H.10, or same-session Yahoo hourly quote by 17:00 New York. These are international reference marks, not simultaneous domestic closes.

* [22–28 Dec 2026 checks](t07_marks.csv) price every required date (22, 23, 24, 28). The 25th and weekend are outside the grid. For the final date nine ECB crosses and two hourly marks (TWD at 17:00, VND at 16:00 New York) are used.
* Yahoo D1 FX records use the previous business weekday relative to the provider's local date. For VND, dated intraday and daily overlap from 2025 through the cutoff was within 1 bp in 441/497 comparisons after shifting, against 58/502 on raw dates. That supports six dated daily replacements on 19 Jun, 4 Jul, 19 Aug and 31 Oct 2025 and 13–14 Jul 2026. Earlier VND uses shifted daily prices with suspect transients removed. Its earliest run starts 28 Nov 2003. PHP and IDR Yahoo daily clocks are only a sensitivity, with weaker agreement and no domestic-close interpretation.
* [Inspection of large transients](t07_quality.csv) flags one-day moves above 7.5% that returned within 2.5% of the prior level. Replacing the two flagged BRL prices with Fed noon marks changes [one non-December classification](t07_brl_check.csv), Mar 2001, and no qualifying Decembers. The primary series retains the published fixes.
* [Annual source gaps](t07_coverage.csv) propagate into the prior 252-day test as well as the count window. A missing reaction removes only that horizon. The unqualified Dec 1995 IDR control has no day-five result. No prices were carried through blanks.

|Code|Classified Decembers, 1995–2025|Passed|Unresolved years|
|---|---:|---:|---|
| PHP | 25/31 | 2 | 1995, 1996, 1997, 1998, 1999, 2000 |
| IDR | 27/31 | 1 | 1996, 1997, 1998, 1999 |
| INR | 31/31 | 3 | none |
| KRW | 31/31 | 2 | none |
| TWD | 30/31 | 1 | 1995 |
| MYR | 31/31 | 0 | none |
| THB | 30/31 | 0 | 1995 |
| VND | 9/31 | 1 | 1995, 1996, 1997, 1998, 1999, 2000, 2001, 2002, 2003, 2004, 2005, 2009, 2010, 2011, 2012, 2013, 2014, 2015, 2019, 2020, 2024, 2025 |
| BRL | 28/31 | 1 | 1995, 1996, 1997 |
| MXN | 30/31 | 1 | 1995 |
| TRY | 29/31 | 9 | 1995, 1996 |

## Sources wanted

Domestic PHP record log including exact rounding and fixing time, early Asian and Latin American fixes, a continuous VND series, missing older decision records, remaining Taiwan rate directions, Vietnam policy notices and late 2026 Turkey decisions. Rebuild the shared market and meeting datasets, then run t07_freeze.py, t07_scan.py, t07_paths.py, t07_policy_check.py and t07_report.py in order.
