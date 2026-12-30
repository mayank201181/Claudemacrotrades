# D14 · Five nearest historical setups by topic

**The Treasury matches differ on positioning.** The closest post-Christmas two-year sales with an observed CFTC sign all had net longs. The latest reading is net short, although much less short than usual. Two of the five cases predate the available positioning panel.

## Public positioning before the releases

CFTC leveraged funds, futures only. Net long minus short contracts on 21 Dec 2026, published 23 Dec. Change from the previous weekly observation. The median and percentile use the contract’s own three-year window ending 21 Dec inclusive. Higher rank means a higher signed net. Cross-contract counts are not duration-adjusted.

| Contract | Net contracts | Weekly change | Three-year median | Percentile | n |
|---|---:|---:|---:|---:|---:|
| TU | −1,176,027 | −939 | −1,978,509 | 96.5 | 157 |
| FV | −2,466,638 | −170,963 | −2,824,018 | 63.4 | 157 |
| TY | −2,607,232 | −24,165 | −1,952,737 | 1.0 | 157 |
| EUR | −80,125 | −3,687 | +882 | 1.0 | 157 |
| S&P 500 | −374,616 | −232,373 | −347,577 | 34.1 | 157 |
| Nasdaq 100 | −13,777 | −10,809 | −37,582 | 83.1 | 157 |
| VIX | −15,240 | +2,447 | −26,258 | 71.7 | 157 |

[All tracked contracts](tables/tff_snapshot.csv) · [CFTC release](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf122126.htm) · [Calculation](code/positions.py). Outright contracts include basis and hedge positions. Missing and stale contracts receive no current rank.

## How to read the paths

Each table shows individual cases, closest first. The group is named above the table. Distance uses the [C12 prior-close blocks](code/README.md), with at least three observed. Distances are comparable within each list only. The two figures before the event are changes over five and 21 price marks to the prior close. Returns are percent unless labelled bp. The [coverage index](completeness.md) links every instrument, the full base rates and both ranking conventions.

An arrow within a prior move and a slash **in an outcome cell** separate the move to the last December close from that close to the stated endpoint. A dash is unavailable. Dates are session dates. The current comparison uses 24 Dec 2026 unless noted. These illustrations share shocks and sometimes sessions. Ranks describe resemblance to a prior state, without implying forecast accuracy.

## 01 · TY at the final December claims release

From the completed 08:30 New York mark to 09:00, 09:30 and 15:00 the same day. Initial surprise in thousands versus the survey. Match on TY, without imposing an outage.

[Study and reference rates](topics/01.md) · [Dated comparison file](tables/01_intraday_nearest.csv)

| Rank | Release | Distance | Prior 5 / 21 | Miss, k | +30 min | +60 min | Close |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 2009-12-31 | 0.75 | −0.34 / −4.40 | −28 | −0.365 | −0.351 | −0.324 |
| 2 | 2015-12-31 | 0.94 | −0.45 / −1.11 | +13 | +0.037 | +0.037 | −0.012 |
| 3 | 2017-12-28 | 0.96 | +0.09 / −0.91 | +5 | +0.025 | +0.038 | −0.013 |
| 4 | 2024-12-26 | 0.97 | −1.21 / −0.98 | −4 | −0.043 | −0.014 | +0.332 |
| 5 | 2022-12-29 | 0.99 | −1.12 / −0.65 | 0 | +0.028 | +0.070 | +0.181 |

## 02 · SOX after a US closure

Prior US close through the first reopening, and one and two US closes later. The closest reopening combined several policies. The first leg is zero when the prior close is 31 December.

[Study and reference rates](topics/02.md) · [Dated comparison file](tables/02_prior_nearest.csv)

| Rank | D0 date | Distance | Prior 5 / 21 | D0 | +1 | +2 |
|---:|---|---:|---:|---:|---:|---:|
| 1 | 2025-01-02 | 0.74 | −2.71 / +1.08 | 0 / +0.83 | 0 / +3.69 | 0 / +6.63 |
| 2 | 2020-08-17 | 1.43 | +1.01 / +7.05 | +1.22 | +0.63 | −0.0018 |
| 3 | 2025-11-03 | 1.49 | +3.61 / +9.09 | +0.59 | −3.45 | −0.53 |
| 4 | 2019-06-03 | 1.52 | −2.02 / −16.02 | +0.33 | +4.56 | +3.77 |
| 5 | 2025-05-05 | 1.62 | +3.42 / +1.77 | −0.93 | −1.95 | −0.24 |

## 03 · Soybeans on adverse purchase news

Previous settlement proxy through first eligible US futures close D0, then cumulatively to +1 and +2. Pledges have a separate ranking in the same file.

[Study and reference rates](topics/03.md) · [Dated comparison file](tables/03_prior_nearest.csv)

| Rank | D0 date | Distance | Prior 5 / 21 | D0 | +1 | +2 |
|---:|---|---:|---:|---:|---:|---:|
| 1 | 2018-02-09 | 0.81 | +0.28 / +3.35 | −0.48 | +1.42 | +2.43 |
| 2 | 2018-03-09 | 1.00 | −0.35 / +6.84 | −2.33 | −1.95 | −1.26 |
| 3 | 2018-04-25 | 1.07 | −2.27 / −0.58 | +0.51 | +0.56 | +2.23 |
| 4 | 2022-01-18 | 1.26 | −3.19 / +5.25 → +2.11 | +0.33 | +2.54 | +5.09 |
| 5 | 2018-05-18 | 1.29 | −1.80 / −4.49 | +0.35 | +3.04 | +3.57 |

## 04 · SOX relative to the S&P

SOX state at 23 Dec. Fixed screen. Chip-to-index ratio change from the qualifying close to +5 and +20 US closes. Reset is the first close back to the ratio from five sessions before the signal, through +20.

[Study and reference rates](topics/04.md) · [Dated comparison file](tables/04_gap_nearest.csv)

| Rank | Signal | Distance | Prior 5 / 21 | Relative +5 | Relative +20 | Reset day |
|---:|---|---:|---:|---:|---:|---:|
| 1 | 2001-03-29 | 0.71 | +3.76 / +1.72 | −8.58 | +3.28 | No |
| 2 | 2021-03-10 | 1.05 | −4.52 / −1.77 | +5.89 | +9.10 | 5 |
| 3 | 1998-03-20 | 1.06 | −0.47 / −5.32 | +4.64 | +6.59 | 8 |
| 4 | 2006-07-24 | 1.12 | −5.90 / −15.48 | +4.02 | +8.29 | 16 |
| 5 | 1997-04-18 | 1.14 | −4.41 / −0.27 | +0.08 | +7.59 | 10 |

## 05 · Two or more volatility conditions

No prior strict triple. Compare S&P state on 22 Dec, before the 23 Dec triple, with the broader screen. From each qualifying close to +10 US closes. VIX in points and model 30-day 95 put P&L in bp of entry spot. The five rows cover only two clusters in 2013.

[Study and reference rates](topics/05.md) · [Dated comparison file](tables/05_risk_nearest.csv)

| Rank | Signal | Distance | Prior 5 / 21 | End | S&P | VIX change | Put, bp |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 2013-01-04 | 3.15 | +0.45 → +2.33 / +1.19 → +2.33 | 2013-01-18 | +1.33 | −1.37 | −13.13 |
| 2 | 2013-01-03 | 3.19 | −0.03 → +2.54 / +0.71 → +2.54 | 2013-01-17 | +1.48 | −0.99 | −15.87 |
| 3 | 2013-12-23 | 3.31 | +2.42 / +2.07 | 2014-01-08 | +1.11 / −0.59 | +0.68 / −0.85 | −5.44 / −5.45 |
| 4 | 2013-12-26 | 3.31 | +2.94 / +1.58 | 2014-01-10 | +0.34 / −0.32 | +1.39 / −1.58 | −0.65 / −8.72 |
| 5 | 2013-12-24 | 3.32 | +2.32 / +1.79 | 2014-01-09 | +0.82 / −0.55 | +1.24 / −0.83 | −3.10 / −5.85 |

## 06 · MYR in the weak third

MYR was last in December through the 24th, even though the month did not meet the dispersion cutoff. These are wide completed months with MYR in the weak third. USDMYR from month-end fix to the fifth and twentieth following reference marks. A rise is MYR weakness.

[Study and reference rates](topics/06.md) · [Dated comparison file](tables/06_prior_nearest.csv)

| Rank | Month-end | Distance | Prior 5 / 21 | +5 | +20 | Final mark |
|---:|---|---:|---:|---:|---:|---:|
| 1 | 2018-11-30 | 0.63 | −0.33 / −0.15 | −0.44 | −1.24 / +0.21 | 2019-01-02 |
| 2 | 2009-01-30 | 0.63 | −0.26 / −0.75 → +4.24 | −0.24 | +2.72 | 2009-02-27 |
| 3 | 2011-09-30 | 1.16 | +0.03 / +7.04 | −1.03 | −3.96 | 2011-10-28 |
| 4 | 2009-03-31 | 1.20 | +1.06 / −0.67 | −1.45 | −2.34 | 2009-04-30 |
| 5 | 2013-01-31 | 1.25 | +1.32 / 0 → +0.84 | −0.17 | −0.40 | 2013-02-28 |

## 07 · USDCNH after repeat basket highs

From 17:00 New York on the reference date to the next close, then through the second and third closes. Five and twenty sessions are background, not caused by the event. The verified 18 Dec reading was a repeat.

[Study and reference rates](topics/07.md) · [Dated comparison file](tables/07_prior_nearest.csv)

| Rank | Reference date | Distance | Prior 5 / 21 | D0 | +1 | +2 | 5 closes | 20 closes |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2018-05-11 | 0.34 | −0.31 / +0.91 | +0.029 | +0.481 | +0.241 | +0.433 | +1.009 |
| 2 | 2021-08-13 | 0.66 | −0.05 / +0.24 | +0.003 | +0.225 | +0.121 | +0.352 | −0.511 |
| 3 | 2021-07-16 | 0.81 | −0.08 / +0.30 | +0.258 | +0.177 | −0.194 | −0.019 | +0.002 |
| 4 | 2026-07-03 | 0.83 | −0.28 / +0.13 | +0.128 | +0.265 | +0.305 | −0.056 | −0.482 |
| 5 | 2021-07-23 | 0.90 | −0.02 / +0.07 | +0.128 | +0.821 | +0.161 | −0.194 | +0.373 |

## 08 · TU at December-hike minutes

From 14:00 New York to 14:30, 15:00 and the next 15:00 within two calendar days. The first hour ends at the same mark as the same-day futures close proxy. Publication was in January for every listed case.

[Study and reference rates](topics/08.md) · [Dated comparison file](tables/08_intraday_nearest.csv)

| Rank | Release | Distance | Prior 5 / 21 | +30 min | +60 min | Next close |
|---:|---|---:|---:|---:|---:|---:|
| 1 | 2019-01-09 | 2.06 | 0 → −0.10 / +0.49 → −0.10 | +0.044 | +0.015 | +0.007 |
| 2 | 2016-01-06 | 2.30 | −0.03 → −0.17 / −0.13 → −0.17 | +0.007 | +0.050 | +0.108 |
| 3 | 2017-01-04 | 2.33 | +0.12 → −0.37 / +0.06 → −0.37 | +0.007 | +0.007 | +0.115 |
| 4 | 2018-01-03 | 2.53 | +0.07 → −0.28 / −0.09 → −0.28 | −0.022 | −0.029 | −0.066 |
| 5 | 2023-01-04 | 2.62 | −0.19 → +0.05 / −0.13 → +0.05 | −0.023 | −0.053 | −0.190 |

## 09 · Two-year auctions on 26–31 December

Prior 5 / 21 and outcomes in yield bp. Tail is stop less estimated yield five minutes before cutoff. D0 and +1 run from the prior Treasury close. The TU net column gives the latest disclosed TU net contracts before each auction.

[Study and reference rates](topics/09.md) · [Dated comparison file](tables/09_auction_nearest.csv)

| Rank | Sale | Distance | Prior 5 / 21 | TU net | Proxy tail | D0 | +1 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 2004-12-29 | 0.63 | +2 / +5 | — | — | +4.00 | +2.00 |
| 2 | 2015-12-28 | 0.75 | +3 / +10 | +51,387 | +2.39 | +2.00 | +6.00 |
| 3 | 2017-12-26 | 0.78 | +7 / +17 | +20,213 | +1.42 | +1.00 | −2.00 |
| 4 | 2010-12-27 | 0.80 | +1 / +22 | +44,557 | +3.28 | +4.00 | +8.00 |
| 5 | 2005-12-29 | 0.96 | −5 / +4 | — | −0.38 | +1.00 | +4.00 |

## 10 · Domestic rates after tightening guidance disappears

Korean three-year state versus hold decisions dropping guidance after a hike. Two-year yields elsewhere. Prior moves and outcomes in bp. Last prior yield to the first responsive mark D0, then cumulatively through +1 and +2. No annual plan matches.

[Study and reference rates](topics/10.md) · [Dated comparison file](tables/10_korea_nearest.csv)

| Rank | Decision | Distance | Prior 5 / 21 | D0 | +1 | +2 |
|---:|---|---:|---:|---:|---:|---:|
| 1 | BoK 2024-01-11 | 0.42 | −0.9 / −30.70 → +11.50 | −4.2 | −6.5 | −7.8 |
| 2 | BoC 2019-04-24 | 0.61 | −3.0 / +3.0 | −6.0 | −2.0 | −2.0 |
| 3 | BoC 2011-09-07 | 0.75 | −20.0 / −22.0 | +5.0 | +3.0 | −8.0 |
| 4 | Fed 2024-01-31 | 0.80 | +5.0 / −3.00 → +13.00 | −9.0 | −16.0 | 0 |
| 5 | Fed 2007-03-21 | 0.84 | +8.0 / −23.0 | −9.0 | −2.0 | 0 |

## 11 · JPY versus peers at takeover announcements

Prior moves in percent. From the last prior ECB fix to announcement fix D0, then cumulatively through one and two more fixes in log bp. Positive means JPY outperformed the peer basket. Exact conversion dates are unknown.

[Study and reference rates](topics/11.md) · [Dated comparison file](tables/11_peer_nearest.csv)

| Rank | D0 · deal | Distance | Prior 5 / 21 | D0, bp | +1, bp | +2, bp |
|---:|---|---:|---:|---:|---:|---:|
| 1 | 2019-04-16 · dulux | 0.59 | −1.21 / −0.98 | +12.1 | −3.2 | +37.7 |
| 2 | 2024-02-15 · altium | 0.61 | −1.02 / −1.86 | +9.1 | −11.1 | +8.6 |
| 3 | 2012-10-15 · sprint | 0.62 | −0.07 / −1.10 | −40.1 | −85.3 | −93.6 |
| 4 | 2006-12-15 · gallaher | 0.64 | −1.57 / −1.50 | −39.3 | +14.2 | −1.1 |
| 5 | 2017-02-14 · fortress | 0.71 | −0.66 / −0.98 | −32.3 | −93.1 | −46.5 |

## 12 · Gold at December lows

Bottom tenth of the one-year range. From the final December close through the next five and twenty local closes. The first leg to the last December mark is zero. Only four gold starts qualify.

[Study and reference rates](topics/12.md) · [Dated comparison file](tables/12_closest.csv)

| Rank | December close | Distance | Prior 5 / 21 | +5 end | Dec / +5 | +20 end | Dec / +20 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 2015-12-31 | 0.66 | −1.37 / −0.53 | 2016-01-08 | 0 / +3.54 | 2016-02-01 | 0 / +6.38 |
| 2 | 2013-12-31 | 0.85 | −0.17 / −2.80 | 2014-01-08 | 0 / +1.95 | 2014-01-30 | 0 / +3.35 |
| 3 | 1996-12-31 | 0.86 | +0.19 / −0.93 | 1997-01-08 | 0 / −3.36 | 1997-01-29 | 0 / −4.71 |
| 4 | 1997-12-31 | 1.13 | −0.38 / −1.79 | 1998-01-08 | 0 / −2.79 | 1998-01-30 | 0 / +5.07 |

## 12 · Silver at December lows

Bottom tenth of the one-year range. From the final December close through the next five and twenty local closes. The first leg to the last December mark is zero. Archived and recent futures are pooled by instrument.

[Study and reference rates](topics/12.md) · [Dated comparison file](tables/12_closest.csv)

| Rank | December close | Distance | Prior 5 / 21 | +5 end | Dec / +5 | +20 end | Dec / +20 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 2015-12-31 | 0.39 | −3.41 / −1.68 | 2016-01-08 | 0 / +0.97 | 2016-02-01 | 0 / +4.02 |
| 2 | 2013-12-31 | 0.68 | +0.84 / −0.26 | 2014-01-08 | 0 / +0.93 | 2014-01-30 | 0 / −1.18 |
| 3 | 1996-12-31 | 0.68 | −0.89 / +2.14 | 1997-01-08 | 0 / −2.71 | 1997-01-29 | 0 / +3.13 |
| 4 | 1992-12-31 | 0.90 | −0.57 / −1.18 | 1993-01-08 | 0 / −0.08 | 1993-01-29 | 0 / −0.81 |
| 5 | 2011-12-30 | 0.98 | −6.59 / −14.38 | 2012-01-09 | 0 / +3.14 | 2012-01-31 | 0 / +19.22 |
