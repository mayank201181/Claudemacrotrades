# 1. US payrolls and the first New York close

**The USDJPY distinction is between a partial bounce and a full recovery.** After a miss of at least 50k and an initial fall, USDJPY rose from 09:30 to 17:00 on 26/43 releases. It recovered the full loss by that close only 9/43 times. All first-hour falls give 49/107 and 21/107 respectively, ordinary prints 17/48 and 9/48.

Friday 8 January 2027 at 21:30 Singapore is the next scheduled print in the [26 December calendar](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/us_calendar_tradingview_20261226.csv). The setup uses the 28 December close. The release and the intervening price path are unknown.

## Reading the tables

- **P** is the last completed quote immediately before the 08:30 New York release, **H** the 09:30 endpoint, **C0** that day’s close, **C1** and **C2** the next and second following scheduled closes. C1 is the second close including release day. The separate C1→C2 row isolates day two.
- Closes are 17:00 New York for FX, 13:30 for gold and 15:00 for TU and TY, with earlier session ends or daily proxies flagged [per observation](t01_paths.csv). Results are in direct quote or futures **price** direction.
- **Up count / valid n, then median signed price bp** (10,000 × simple return). Flat observations remain in n. A 50k miss or beat is inclusive. Ordinary means an absolute surprise below 50k. All includes every eligible release in that row. Every subset with 1–9 observations is THIN.
- [All split cells](t01_splits.csv) add the down count and median absolute price move for each window, with ordinary and all-payroll benchmarks under the identical filter. Missing data do not enter either side. The release roster never changes.

## USDJPY when the first hour fell

| Window, New York | Miss ≥50k | Beat ≥50k | Ordinary | All |
|---|---:|---:|---:|---:|
| P→H, first hour | 0/43 −43.7 | 0/16 −21.1 | 0/48 −25.8 | 0/107 −26.6 |
| H→C0, same day | 26/43 +7.1 | 6/16 −23.0 | 17/48 −8.0 | 49/107 −1.9 |
| C0→C1, one session | 24/43 +7.5 | 7/16 −2.0 | 28/48 +6.7 | 59/107 +4.0 |
| C1→C2, day two | 24/43 +9.4 | 6/16 −16.4 | 26/48 +2.4 | 56/107 +1.8 |
| C0→C2, two sessions | 24/43 +1.5 | 7/16 −9.5 | 27/48 +9.9 | 58/107 +3.6 |
| H→C1, next close | 23/43 +11.2 | 6/16 −26.8 | 25/48 +1.0 | 54/107 +0.8 |
| H→C2, second following close | 27/43 +6.0 | 7/16 −38.7 | 24/48 +7.3 | 58/107 +2.7 |

### Recovery to at least P after the first-hour decline

Close at or above P, including exact ties. Each checkpoint stands alone. A prior touch does not count. The second block restricts to losses still outstanding at C0.

| Check from P | Miss ≥50k | Beat ≥50k | Ordinary | All |
|---|---:|---:|---:|---:|
| P→C0, release day | 9/43 | 3/16 | 9/48 | 21/107 |
| P→C1, next close | 13/43 | 4/16 | 12/48 | 29/107 |
| P→C2, second following close | 14/43 | 5/16 | 19/48 | 38/107 |
| P→C1, next close (still down at C0) | 6/34 | 2/13 | 7/39 | 15/86 |
| P→C2, second following close (still down at C0) | 10/34 | 3/13 | 13/39 | 26/86 |

[Recovery counts for all five markets](t01_recovery.csv) include both initial signs and the subset still in the same direction at C0.

## Was the bounce just the 2021–24 dollar drift?

The **same-day** difference survives removing 2021–24. For first-hour falls on Fridays outside those years, 21/32 misses bounced before 17:00, versus 14/38 ordinary, 39/79 all payrolls and 148/294 non-payroll Fridays. After the close the miss frequency converged with the controls. In 2021–24 the C0→C1 median after a miss was +14.3 bp, against +17.5 on ordinary releases, −1.4 for all payrolls and +14.5 on other Fridays. Only nine misses had a first-hour decline then. That overlapping median is consistent with a drift explanation for the overnight leg.

Fridays only, USDJPY lower at H than at P. Same clock on non-payroll Fridays. Each cell shows up count / n, then median signed price bp.

| Period • window | Miss | Beat | Ordinary | All payrolls | Other Fridays |
|---|---:|---:|---:|---:|---:|
| 2021–24 • H→C0 | 4/9 −1.9 | 2/7 −22.6 | 3/9 −8.7 | 9/25 −10.3 | 35/65 +1.4 |
| 2021–24 • C0→C1 | 5/9 +14.3 | 2/7 −2.7 | 5/9 +17.5 | 12/25 −1.4 | 41/65 +14.5 |
| 2021–24 • C0→C2 | 4/9 −1.9 | 3/7 −36.3 | 6/9 +69.6 | 13/25 +0.9 | 39/65 +16.0 |
| without 2021–24 • H→C0 | 21/32 +8.1 | 4/9 −23.3 | 14/38 −8.0 | 39/79 −0.9 | 148/294 +0.1 |
| without 2021–24 • C0→C1 | 17/32 +3.5 | 5/9 +2.4 | 23/38 +6.7 | 45/79 +4.0 | 153/294 +2.5 |
| without 2021–24 • C0→C2 | 19/32 +6.9 | 4/9 −1.4 | 21/38 +7.7 | 44/79 +5.6 | 150/294 +2.2 |
| 2007–26 • H→C0 | 25/41 +7.1 | 6/16 −23.0 | 17/47 −8.7 | 48/104 −1.9 | 183/359 +0.4 |
| 2007–26 • C0→C1 | 22/41 +4.0 | 7/16 −2.0 | 28/47 +7.0 | 57/104 +3.7 | 194/359 +3.4 |
| 2007–26 • C0→C2 | 23/41 +1.5 | 7/16 −9.5 | 27/47 +10.7 | 57/104 +4.6 | 189/359 +4.6 |

[Drift checks](t01_drift.csv) also cover all weekdays, unconditional observations and H1 falls of at least 25 bp. Controls run from January 2007 through the last release, 4 December 2026. A control whose C0→C2 crosses year-end is excluded in full. The Friday control changes the distribution of starting shocks. Payroll releases cluster early in a month and other Fridays can contain material news.

## Five markets, all releases

No first-hour direction filter. P→H spans 60 minutes. H→C0 covers the remainder of the release session. Day 1 and day 2 are distinct from their cumulative return.

| Asset • window | Miss ≥50k | Beat ≥50k | Ordinary | All |
|---|---:|---:|---:|---:|
| USDJPY • P→H | 13/56 −24.0 | 53/69 +26.9 | 66/114 +6.6 | 132/239 +5.9 |
| USDJPY • H→C0 | 34/56 +7.1 | 33/69 −2.3 | 48/114 −1.7 | 115/239 −0.4 |
| USDJPY • C0→C1 | 32/56 +7.6 | 30/69 −3.0 | 65/114 +3.0 | 127/239 +2.3 |
| USDJPY • C1→C2 | 30/56 +6.3 | 37/69 +1.5 | 49/114 −8.5 | 116/239 −1.1 |
| USDJPY • C0→C2 | 33/56 +13.0 | 39/69 +6.1 | 54/114 −2.8 | 126/239 +2.6 |
| USDJPY • prior close→C0 | 16/56 −21.1 | 49/69 +35.6 | 66/114 +6.7 | 131/239 +5.6 |
| EURUSD • P→H | 41/56 +18.1 | 17/69 −21.8 | 55/114 −2.7 | 113/239 −2.8 |
| EURUSD • H→C0 | 29/56 +2.8 | 37/69 +5.4 | 58/114 +1.7 | 124/239 +1.8 |
| EURUSD • C0→C1 | 26/56 −7.4 | 33/69 −0.2 | 52/114 −3.2 | 111/239 −1.7 |
| EURUSD • C1→C2 | 29/56 +0.4 | 40/69 +4.2 | 55/114 −1.4 | 124/239 +0.8 |
| EURUSD • C0→C2 | 26/56 −6.8 | 35/69 +5.2 | 55/114 −3.2 | 116/239 −2.7 |
| EURUSD • prior close→C0 | 36/56 +12.9 | 23/69 −27.4 | 58/114 +2.2 | 117/239 −0.7 |
| Gold • P→H | 39/50 +26.7 | 27/62 −17.5 | 52/95 +3.8 | 118/207 +6.8 |
| Gold • H→C0 | 21/50 −3.3 | 33/62 +6.6 | 48/95 +0.5 | 102/207 −1.7 |
| Gold • C0→C1 | 30/50 +30.9 | 35/64 +11.9 | 49/103 −2.5 | 114/217 +5.8 |
| Gold • C1→C2 | 30/50 +24.0 | 41/63 +30.4 | 47/103 −3.0 | 118/216 +11.4 |
| Gold • C0→C2 | 37/50 +34.9 | 36/63 +14.9 | 49/103 −5.3 | 122/216 +14.6 |
| Gold • prior close→C0 | 35/53 +41.5 | 29/66 −30.3 | 58/110 +3.7 | 122/229 +8.9 |
| TU • P→H | 35/53 +5.0 | 17/66 −5.1 | 59/114 +0.5 | 111/233 −0.4 |
| TU • H→C0 | 25/53 +0.0 | 32/66 −0.4 | 57/114 +0.2 | 114/233 +0.0 |
| TU • C0→C1 | 21/55 −0.7 | 31/68 −0.5 | 54/113 +0.0 | 106/236 +0.0 |
| TU • C1→C2 | 24/55 −1.4 | 31/68 +0.0 | 48/113 −0.7 | 103/236 −0.7 |
| TU • C0→C2 | 19/55 −2.2 | 29/68 −2.0 | 50/113 +0.0 | 98/236 −1.3 |
| TU • prior close→C0 | 42/56 +4.6 | 18/69 −5.7 | 52/114 −0.7 | 112/239 −0.7 |
| TY • P→H | 36/53 +23.6 | 17/66 −25.3 | 55/114 −2.1 | 108/233 −3.6 |
| TY • H→C0 | 26/53 +0.0 | 29/66 −2.5 | 59/114 +1.4 | 114/233 +0.0 |
| TY • C0→C1 | 23/55 −1.4 | 30/68 −2.5 | 58/113 +1.3 | 111/236 −1.3 |
| TY • C1→C2 | 28/55 +1.3 | 37/68 +3.3 | 56/113 +0.0 | 121/236 +1.4 |
| TY • C0→C2 | 25/55 −3.6 | 30/68 −2.5 | 58/113 +1.3 | 113/236 −1.3 |
| TY • prior close→C0 | 39/56 +22.8 | 19/69 −26.9 | 54/114 −2.5 | 112/239 −3.5 |

### Gold check

Gold rose from C0 to C2 after 37/50 misses, against 49/103 ordinary and 122/216 all releases. Since 2019 the corresponding counts are 17/20, 13/28 and 49/86. The spot clock is inferred and some holidays and early sessions are missing. The comparison below uses a second gold series on the same session grid. A daily contract roll can distort that series.

| C0→C2 over two sessions | Miss | Beat | Ordinary | All |
|---|---:|---:|---:|---:|
| Yahoo GC daily | 38/50 +42.2 | 38/63 +23.0 | 46/99 -9.1 | 122/212 +18.7 |
| Spot only, shared dates | 34/44 +37.5 | 32/57 +9.4 | 39/83 -5.3 | 105/184 +14.6 |
| Yahoo GC daily, shared dates | 34/44 +41.3 | 33/57 +10.3 | 38/83 -9.6 | 105/184 +13.9 |

[Separate spot and GC tapes](t01_gold_check.csv) agreed on direction in 44/44 common misses and 182/184 common payrolls. That comparison checks the close-to-close sign only. The number of independent payroll dates does not increase.

#### Independent clock checks

On non-payroll dates the median monthly correlation of XAU and EURUSD five-minute moves from 08:30 to 13:30 New York is 0.415 across 239 months, based on 267,788 common intervals. Shifting gold one hour in either direction gives −0.001. On 3,818 consecutive non-payroll sessions with all clock alternatives observed, the median monthly median absolute log-return difference from daily GC was 2.22 price bp at 13:30, versus 16.53 at 12:30 and 14.61 at 14:30. These checks support the chosen hour. They cannot certify the source clock on every date. [Month by month](t01_gold_clock.csv) · [Code](code/t01_gold_clock.py).

The break-time audit corrected two follow-ups on the same roster, 6 May 2011 and 4 April 2025, both beats. It did not change any hit count above. A separate all-spot reading also admits the uncertain 2012–13 clock. From P to H gold rose after 41/52 misses (+26.7 bp median) versus 60/109 ordinary (+4.6) and 129/228 all (+7.3). From C0 to C2 it rose after 35/48 misses (+31.1) versus 49/102 ordinary (−4.8) and 120/213 all (+14.3). [Complete XAU paths](t01_gold_sensitivity.csv) · [Ordinary, beat and miss comparisons](t01_gold_alternate.csv).

## USDJPY splits

From H at 09:30 to C0 at 17:00 New York on the release date. All releases enter unless a row specifies an H1 fall. Cells show up count / n and median price bp. The two surprise components use the direction of the payroll surprise, with a higher unemployment rate interpreted as weaker. The price and volatility filters use only previous closes.

| Filter • H→C0 | Miss ≥50k | Beat ≥50k | Ordinary | All |
|---|---:|---:|---:|---:|
| Unemployment • same | 6/13 −7.8 | 12/30 −2.4 | 15/39 −6.5 | 33/82 −3.3 |
| Unemployment • opposite | 19/32 +5.1 | 13/24 +2.5 | 15/39 −1.9 | 47/95 −0.1 |
| Unemployment • tie | 9/11 +9.1 | 8/15 +9.6 | 18/36 +1.3 | 35/62 +6.9 |
| Hourly pay • same | 14/23 +3.0 | 12/20 +5.2 | 15/40 −3.0 | 41/83 −0.3 |
| Hourly pay • opposite | 13/20 +16.0 | 12/31 −4.9 | 19/40 −0.6 | 44/91 −0.9 |
| Hourly pay • tie | 7/13 +0.2 | 9/18 +3.0 | 14/34 −3.6 | 30/65 −1.9 |
| Both • both same | 2/6 −12.2 | 7/10 +5.6 | 4/12 −3.3 | 13/28 −0.3 |
| Both • both opposite | 7/11 +20.1 | 8/15 +2.4 | 6/13 −3.6 | 21/39 +2.4 |
| Both • mixed or tie | 25/39 +7.1 | 18/44 −4.2 | 38/89 −1.4 | 81/172 −1.0 |
| Weekday • Fri | 33/54 +7.2 | 33/65 +2.4 | 47/109 −1.0 | 113/228 −0.1 |
| Weekday • other | 1/2 −9.4 | 0/4 −10.3 | 1/5 −4.9 | 2/11 −9.5 |
| Japan holiday • near | 9/17 +7.1 | 9/24 −3.5 | 15/31 −0.2 | 33/72 −1.2 |
| Japan holiday • away | 25/39 +7.1 | 24/45 +5.7 | 33/83 −4.5 | 82/167 −0.4 |
| Last scheduled Fed move • hike | 2/5 −7.5 | 6/12 +1.1 | 6/11 +0.5 | 14/28 −1.0 |
| Last scheduled Fed move • hold | 27/46 +5.0 | 26/51 +2.4 | 38/90 −1.7 | 91/187 −0.4 |
| Last scheduled Fed move • cut | 5/5 +44.1 | 1/6 −15.8 | 4/13 −4.5 | 10/24 −2.0 |
| USDJPY vs 200d • high | 12/25 −1.9 | 16/38 −3.1 | 23/52 −0.3 | 51/115 −2.3 |
| USDJPY vs 200d • low | 21/29 +12.6 | 15/26 +5.1 | 19/50 −4.9 | 55/105 +2.9 |
| USDJPY vs 200d • unknown | 1/2 −20.1 | 2/5 −2.4 | 6/12 +0.2 | 9/19 −2.4 |
| P→H price bp • ≤−50 | 11/18 +10.9 | 0/2 −27.5 | 2/14 −11.3 | 13/34 −4.9 |
| P→H price bp • (−50,−25] | 6/10 +3.7 | 0/4 −28.3 | 4/11 −8.8 | 10/25 −8.8 |
| P→H price bp • (−25,0] | 9/15 +2.0 | 6/10 +3.5 | 11/23 −3.6 | 26/48 +1.7 |
| P→H price bp • (0,25] | 5/8 +5.2 | 9/15 +8.9 | 18/35 +2.9 | 32/58 +3.1 |
| P→H price bp • (25,50] | 3/5 +18.8 | 7/20 −2.4 | 2/14 −14.2 | 12/39 −3.3 |
| P→H price bp • >50 | — | 11/18 +11.8 | 11/17 +16.4 | 22/35 +16.4 |
| H1 down • 5-session change high | 11/22 −3.6 | 3/7 −11.4 | 12/34 −8.8 | 26/63 −7.8 |
| H1 down • 5-session change low | 15/21 +15.6 | 3/9 −23.3 | 5/14 −6.1 | 23/44 +3.3 |
| H1 down • 21-session change high | 13/23 +1.5 | 3/9 −22.6 | 7/26 −9.0 | 23/58 −5.5 |
| H1 down • 21-session change low | 13/20 +17.9 | 3/7 −23.3 | 10/21 −4.9 | 26/48 +10.3 |
| H1 down • 50d mean high | 12/22 +0.9 | 4/11 −22.6 | 9/28 −6.8 | 25/61 −7.5 |
| H1 down • 50d mean low | 14/21 +15.6 | 2/4 −10.0 | 8/18 −4.1 | 24/43 +11.3 |
| H1 down • 200d mean high | 11/21 +0.2 | 5/10 −4.5 | 7/22 −6.1 | 23/53 −3.6 |
| H1 down • 200d mean low | 15/22 +12.5 | 1/4 −30.4 | 8/19 −1.4 | 24/45 +7.1 |
| H1 down • 20d RV vs trailing median high | 11/18 +14.1 | 4/9 −11.4 | 7/14 −2.2 | 22/41 +2.4 |
| H1 down • 20d RV vs trailing median low | 14/24 +1.7 | 2/5 −28.5 | 7/23 −7.3 | 23/52 −1.9 |
| H1 down • US 2y 5-day move high | 8/17 −7.5 | 3/7 −22.6 | 9/27 −13.8 | 20/51 −8.3 |
| H1 down • US 2y 5-day move low | 18/26 +12.4 | 3/9 −23.3 | 8/21 −1.4 | 29/56 +3.3 |
| H1 down • US 2y 21-day move high | 11/21 +0.2 | 5/13 −22.6 | 9/28 −11.5 | 25/62 −8.0 |
| H1 down • US 2y 21-day move low | 15/22 +12.5 | 1/3 −23.3 | 8/20 −1.1 | 24/45 +2.4 |
| H1 down • CFTC yen net high | 8/13 +12.6 | 1/1 +8.4 | 6/10 +12.2 | 15/24 +11.0 |
| H1 down • CFTC yen net low | 13/22 +4.2 | 5/13 −22.6 | 10/32 −8.8 | 28/67 −7.3 |
| H1 down • CFTC yen percentile high | 10/14 +9.7 | 2/5 −22.6 | 10/21 −3.6 | 22/40 +1.7 |
| H1 down • CFTC yen percentile low | 9/18 −0.8 | 4/9 −11.4 | 6/21 −7.3 | 19/48 −6.1 |

**THIN.** Following a scheduled Fed cut, all five ≥50k misses saw USDJPY rise from H to C0, versus 4/13 ordinary and 10/24 all releases in that regime. Dates were 2008-01-04, 2008-02-01, 2008-03-07, 2008-12-05, 2024-11-01. At 10/24 odds a five-for-five run has probability 1.3% under independent draws. Four observations are from 2008. The repeated regime and the many splits make that simple illustration optimistic. One of the five had already risen in the first hour.

## Nearest setups at the 28 December close

C12 distance uses only pre-release state. The list restricts eligibility to available C0→C1 and C0→C2 outcomes. The prospective scenario is unknown. For each scenario below P→H is the first hour and C0 is 17:00 New York. Returns are price bp.

| Scenario | Date | Distance | P→H | H→C0 | C0→C1 | C0→C2 |
|---|---|---:|---:|---:|---:|---:|
| all | 2015-11-06 | 0.35 | +77.7 | +22.0 | +1.3 | +0.6 |
| all | 2018-07-06 | 0.42 | -14.9 | -3.6 | +34.2 | +47.8 |
| all | 2018-05-04 | 0.43 | +2.4 | +11.4 | -0.6 | +2.6 |
| all | 2014-08-01 | 0.48 | -26.1 | -8.8 | -3.1 | -1.4 |
| all | 2007-06-01 | 0.49 | +10.1 | +7.0 | -27.5 | -58.6 |
| miss | 2019-03-08 | 0.49 | -13.1 | +19.4 | +4.0 | +15.8 |
| miss | 2011-07-08 | 0.50 | -91.2 | -7.8 | -45.5 | -172.0 |
| miss | 2022-01-07 | 0.50 | -14.2 | -15.2 | -30.3 | -21.6 |
| miss | 2018-10-05 | 0.50 | -5.4 | -7.5 | -43.3 | -67.6 |
| miss | 2026-12-04 | 0.54 | -21.5 | +1.5 | -23.0 | +1.2 |

[Five nearest for each asset](t01_nearest.csv) show all, misses, beats and ordinary separately, with the state fields and dated paths. [28 December targets](t01_targets.csv) use information available at the relevant close. The data required to describe the true 7 January state do not exist yet.

## Sources, gaps and definitions

- **Roster before prices.** [Calendar code](code/t01_calendar.py) searches all USD rows in [ForexFactoryScraper](https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) for Non-Farm Employment Change, Unemployment Rate and Average Hourly Earnings m/m. Each of the 239 release stamps has all three actuals and forecasts at 08:30 New York from 5 January 2007 to 4 December 2026. One of 240 release months lacks a print, October 2025. The only gaps over 38 days end 22 October 2013 and 20 November 2025. The September 2025 reference month appeared on the latter date and the October reference month has no standalone print. The [first-release ledger](https://github.com/mayank201181/Claudemacrotrades/blob/7c2d526b037382f7bd6031206dfe3449eb6b4f6c/research/c21/tables/payroll_vintages.csv) agrees on those 239 dates. No revision gets another event. Payroll surprises split into 56 misses, 69 beats and 114 ordinary. No event was added after loading returns.
- **Survey uncertainty.** [Events](t01_events.csv) use first release less archived Forex Factory forecast in thousands for payrolls and percentage points for unemployment and pay. The historical forecast is the requested proxy. Its poll composition and whether it is a timestamped median are unverified. The period’s previous observation never substitutes for a forecast. The C21 ALFRED ledger verifies all 239 payroll actuals and Philadelphia first vintages agree where available (237). On 8 May 2020 the archived jobs actual is −20,537k and the first vintage −20,500k. Use the latter against −22,000k, unchanged classification. The TradingView calendar has revisions and small survey differences in the 2026 overlap. For example, on 4 December 2026 it gives +90k expected versus +92k in Forex Factory. Each z is that series’ surprise divided by the expanding sample SD of strictly earlier surprises, minimum 12. Warm-up retains the absolute classifications. Crisis prints inflate subsequent SDs.
- **Replication.** [C33](https://github.com/mayank201181/Claudemacrotrades/tree/b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba/research/c33) has 56 weak payroll dates. Its matched sample excludes 3 April 2020, when the comparison hour is missing. All 56 observed hour signs agree with C33. The paired count is 43 falls in 55 versus 43 in 56 with the extra observed rise. Across the 239 releases USDJPY fell in 107 first hours, including 48/114 ordinary. The release horizon ends at C2.
- **FX.** [Receipts and hashes](t01_sources.csv) identify pinned OANDA USDJPY and EURUSD minute and daily archives. The minute bars carry UTC start timestamps. Require observed endpoints with at least 45 of the intervening 60 minute closes. Daily marks start at 17:00 New York and are assigned to the following local date. Remove weekends, 1 January and 25 December. Retain missing expected closes on 26 December 2016, 2 January 2017 and 26 December 2022. OANDA minute data end 11 December 2026 in both pairs. Last complete daily marks are 11 December for USDJPY and 10 December for EURUSD. The tail uses only the Yahoo 16:00–17:00 New York bar on the local end date. No Yahoo daily FX labels enter. The 95th percentile of absolute proportional differences on more than 100 overlap dates is under 0.2% in each pair.
- **Notes.** TU and TY are 2y and 10y CBOT futures prices. [C33’s five-minute source](https://github.com/nl2992/MATH5360_Final_Project/tree/51afcb113e2139577df1b1408463231b2e1e0eaf/data) ends 10 April 2026. Chicago end stamps 07:30 and 08:30 give P and H. Require the full twelve bars. The standard final mark is 14:00 Chicago, with earlier session ends respected. Yahoo ZT and ZN five-minute bars resume the precise release clock in November. The six May–October releases lack exact 08:30 intervals and retain prior-close to same-close moves, using the hourly 15:00 New York endpoint when available. No hourly bar straddling the announcement enters the first hour. Continuous prices can include contract switches and vendor differences.
- **Gold.** The [spot archive](https://github.com/parshant65-lang/Gold-XAUUSD-1m-2020-2025-Historical-Data/tree/b2cfdc571ffac9eff9f2132ea6946da559d29af2) and three earlier volumes in the receipts run through 10 November 2026. Labels say UTC but Friday terminal clocks and release activity shift by whole hours. The [file clock](code/t01_marks.py) reads Berlin wall time through 6 May 2011, then Helsinki. On 9 May the raw terminal minute moved from 22:59 to 23:54. In spring 2025, UTC files open at 00:00 and break at 21:00. They cover 24–31 March, 7–30 April, 20 and 26–27 May and from 16 June onward. The intervening files keep the Helsinki clock. Clock confidence is lower in the early volumes. For 2012–13 the release-hour activity was ambiguous, so use GC daily only. The December 2026 payroll uses GC five-minute bars. XAU and GC quotes never form opposite ends of a return. Good Fridays without a metal session have no dated close. An unknown interim quote voids the two-session path. The C0→C2 GC check also requires all three dated quotes.
- **Sessions and latest audit.** [Check by date](t01_audit.csv) covers 22–28 December 2026. Both FX and the three derivatives have usable closes on 22, 23, 24 and 28 December, with Christmas and the weekend closed. Yahoo futures daily bars ended 24 December. The dated 28 December cells were blank. The close-window five-minute bars at 13:30 New York for GC and 15:00 for ZT and ZN fill them. The evening live quote was excluded. These are intraday close proxies. CME calendars in pandas_market_calendars govern derivative event paths, with dated daily observations added. A missing scheduled mark remains unknown. Year-end pre-event return windows are [split at 31 December or the last scheduled close](t01_year_turn.csv). No post-payroll path crosses 31 December.
- **State.** [C12](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/definitions.md) adapted in [common.py](code/common.py), in direct quote orientation. The pre close strictly precedes the event. Derivative state uses Yahoo GC, ZT and ZN daily proxies on US equity sessions to avoid treating partial holiday trading as a full settlement. Thus the pre-state can differ from a same-day intraday result. High means positive 5- or 21-close price change, above the 50- or 200-close arithmetic mean, a positive 5- or 21-print US two-year yield change, or 20-return log volatility above the preceding 252-value median. Low includes equality. Unknown is separate. For early closes the rates and CFTC inputs are lagged one calendar day for caution. US two-year yields end 28 December. CFTC TFF futures-only leveraged money uses the report public at pre, ending 21 December, released 23 December. High means net long or above the trailing three-year 50th percentile. The yen contract is in yen direction. The other contracts are EUR, 2y and 10y. There is no corresponding gold TFF category. TFF values before their first availability stay blank. C12 distance averages standardized squared differences within state blocks and then across blocks, penalizing absent candidate fields and requiring at least three overlapping blocks. It never uses the return to rank.
- **Other splits.** Same means lower pay or higher unemployment on a miss, with signs reversed for beats. Each compares the actual with that indicator’s own consensus. A zero on either side is a tie. Japanese holidays use holidays.JP weekdays plus 31 December and 2–3 January. Near means that date or three weekdays either side. Fed state is the most recent prior scheduled target-rate decision in C12, through 9 December 2026. The last decision can be a hold within a broader hiking cycle. Size buckets refer to signed price bp. The USDJPY move and trend are also carried as separate splits for each other market.
- **Sources wanted.** Verified contemporaneous poll medians and constituent counts, an independently documented clock for early gold, full note-future minutes through October 2026, and exchange-level roll and settlement histories. The direct Dukascopy XAUUSD minute request returned HTTP 429. No data from it were used.
- **Reproduction.** Run [t01_inputs.py](code/t01_inputs.py), [t01_marks.py](code/t01_marks.py), [t01_gold_clock.py](code/t01_gold_clock.py), [t01_scan.py](code/t01_scan.py) and [t01_report.py](code/t01_report.py) with the common inputs and the pinned C12, C33 and codex-inputs Git objects available. The calendar is built and checked before joining prices. The dated Yahoo responses can age out or change. The event list, complete derived paths and summaries remain in this folder.
