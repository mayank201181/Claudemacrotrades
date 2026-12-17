# USDJPY | All runs and BoJ decisions

[Back to the daily scan](../stands_out.md)

## Snapshot

| Fixing or sample | Spot | SMA200 | Above mean | Last 20 | RV20 | US 2y | JP 2y | Gap bp |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| 14 Dec 2026 ECB | 161.87 | 159.18 | +1.69% | +1.42% | 6.09% | 4.720% | 1.791% | +292.90 |
| 11 Dec 2026 H.10 | 161.33 | 159.10 | +1.40% | +1.08% | 4.54% | 4.740% | 1.796% | +294.40 |
| Median at 54 crossings | 122.97 | 113.64 | +8.39% | +2.76% | 9.30% | 5.215% | 0.466% | +468.15 |

The 14 December ECB EURJPY/EURUSD reference cross at 14:15 CET uses its own fixing history for the moving average, run and volatility. H.10 uses New York noon throughout. Its 11 December observation is stale by 3 days. Calendar and observation times differ. All yields are same-date observations or the last available one, so US and Tokyo marks are asynchronous. The 14 December JGB close was released on 15 December at 09:30 Tokyo.

Myfxbook via QuarkFX, captured 2026-12-14T10:55:01Z, lists 2026-12-18 consensus 1.5% versus 1.25% previously. This is a calendar forecast. CME yen non-commercial net contracts (legacy futures only) were +139,718 on 2026-11-24, +90,615 on 2026-12-01, +40,557 on 2026-12-08.

## All 9 BoJ hikes since 2000

Decision dates come from BoJ statement identifiers in the BIS metadata. D0 is the first New York noon fixing on the announcement date, after the announcement. D1 to D20 show cumulative USDJPY changes from D0. The BIS rate is the effective target or midpoint. August 2000 resumes the numeric target after a gap. March 2024 uses the 0–0.10% midpoint. The two yield changes cover the same calendar endpoints, with US Treasury marks later in the day than FX. These are joint moves observed after the fact. ECB uses identical endpoints and changes the sign in July 2006. [All 20 daily marks after each decision](t1_boj_paths.csv).

| Decision | Effective | New | D0 | D1 | D5 | D10 | D15 | D20 | D20 spot | D20 date | Δ US 2y bp | Δ US−JP bp | ECB D20 |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|:--|--:|--:|--:|
| 2000-08-11 | 2000-08-11 | 0.25% | 108.68 | +0.77% | -0.23% | -1.39% | -2.67% | -2.49% | 105.97 | 2000-09-11 | -13 | -22.9 | -2.43% |
| 2006-07-14 | 2006-07-14 | 0.25% | 116.33 | +0.64% | +0.01% | -1.37% | -1.82% | -0.13% | 116.18 | 2006-08-11 | -12 | -12.9 | +0.08% |
| 2007-02-21 | 2007-02-21 | 0.50% | 120.99 | +0.26% | -2.20% | -3.79% | -3.85% | -2.61% | 117.83 | 2007-03-21 | -31 | -29.8 | -2.53% |
| 2024-03-19 | 2024-03-21 | 0.05% | 150.73 | +0.62% | +0.56% | +0.54% | +0.66% | +2.55% | 154.57 | 2024-04-16 | +29 | +18.7 | +2.77% |
| 2024-07-31 | 2024-08-01 | 0.25% | 150.38 | -0.21% | -1.97% | -2.34% | -3.45% | -3.93% | 144.47 | 2024-08-28 | -46 | -39.0 | -3.91% |
| 2025-01-24 | 2025-01-27 | 0.50% | 155.58 | -0.87% | -0.43% | -2.75% | -2.14% | -3.86% | 149.57 | 2025-02-24 | -14 | -24.0 | -4.27% |
| 2025-12-19 | 2025-12-22 | 0.75% | 157.43 | -0.32% | -0.84% | -0.46% | +1.04% | +0.46% | 158.16 | 2026-01-21 | +12 | -1.4 | +0.36% |
| 2026-06-16 | 2026-06-17 | 1.00% | 160.39 | -0.11% | +0.85% | +1.26% | +1.18% | +1.27% | 162.42 | 2026-07-16 | +11 | +8.4 | +1.13% |
| 2026-09-18 | 2026-09-24 | 1.25% | 156.87 | +0.38% | +0.20% | +0.60% | +0.94% | +1.03% | 158.49 | 2026-10-19 | +1 | -4.5 | +0.23% |

## All 54 runs at least 8% above the 200-fixing mean

Each uninterrupted run contributes its first qualifying observation. Length counts published H.10 fixes, including the first. SMA200 includes the day itself. Speed is the trailing 20-fixing return. RV20 is the sample standard deviation of 20 log changes annualised by √252. Forward spot and returns use 5, 20 and 40 later fixes. Peak distance is descriptive only. Japan 2y carries the prior local print on 2 Jan 1998 and 31 Dec 2012.

MoF columns refer to yen purchases or sales against any currency, by reported date, inclusive of entry. One column covers the full run and the other the first 40 subsequent fixings, so neither is a subset of the other. Unknown precedes MoF coverage in April 1991. The same operation can appear in overlapping windows.

| First | Last | Days | Spot | Above mean | Peak | Speed | RV20 | Gap bp | MoF in run | MoF to D40 | 1w | 4w | 8w |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|:--|:--|--:|--:|--:|
| 1990-03-26 | 1990-04-18 | 18 | 156.50 | 8.50% | 10.08% | +5.14% | 8.49% | 125.5 | Unknown | Unknown | 158.90 (+1.53%) | 157.70 (+0.77%) | 153.53 (-1.90%) |
| 1990-04-20 | 1990-05-04 | 11 | 157.85 | 8.41% | 8.87% | +2.57% | 12.16% | 163.2 | Unknown | Unknown | 158.90 (+0.67%) | 152.85 (-3.17%) | 153.70 (-2.63%) |
| 1995-09-08 | 1995-09-21 | 10 | 99.75 | 8.61% | 13.31% | +7.45% | 15.63% | 499.2 | sell 1995-09-08 | sell 1995-09-08, sell 1995-09-22 | 103.52 (+3.78%) | 100.85 (+1.10%) | 103.20 (+3.46%) |
| 1995-09-25 | 1995-09-28 | 4 | 99.88 | 8.61% | 9.64% | +3.35% | 18.76% | 515.4 | None | None | 100.72 (+0.84%) | 100.17 (+0.29%) | 101.63 (+1.75%) |
| 1995-10-02 | 1996-02-23 | 99 | 100.72 | 9.52% | 14.02% | +3.31% | 18.79% | 526.2 | sell 1996-02-20, sell 1996-02-21, sell 1996-02-22, sell 1996-02-23 | None | 100.64 (-0.08%) | 102.26 (+1.53%) | 101.46 (+0.73%) |
| 1996-02-29 | 1996-03-01 | 2 | 105.12 | 8.02% | 8.51% | -1.71% | 9.35% | 412.7 | None | None | 105.25 (+0.12%) | 106.34 (+1.16%) | 106.47 (+1.28%) |
| 1996-03-08 | 1996-03-08 | 1 | 105.94 | 8.24% | 8.24% | -0.90% | 7.44% | 474.8 | None | None | 105.87 (-0.07%) | 107.67 (+1.63%) | 104.83 (-1.05%) |
| 1996-03-21 | 1996-03-21 | 1 | 106.72 | 8.00% | 8.00% | +1.69% | 5.61% | 466.7 | None | None | 106.34 (-0.36%) | 107.10 (+0.36%) | 106.67 (-0.05%) |
| 1996-04-10 | 1996-04-10 | 1 | 108.56 | 8.13% | 8.13% | +3.11% | 5.45% | 491.5 | None | None | 108.27 (-0.27%) | 105.15 (-3.14%) | 109.26 (+0.64%) |
| 1997-01-23 | 1997-01-23 | 1 | 119.65 | 8.45% | 8.45% | +4.85% | 7.34% | 545.2 | None | None | 121.55 (+1.59%) | 123.28 (+3.03%) | 122.82 (+2.65%) |
| 1997-01-27 | 1997-02-26 | 22 | 119.45 | 8.15% | 12.10% | +3.94% | 7.76% | 555.8 | None | None | 121.68 (+1.87%) | 121.93 (+2.08%) | 123.90 (+3.73%) |
| 1997-03-04 | 1997-03-04 | 1 | 121.95 | 8.41% | 8.41% | +0.22% | 10.53% | 552.7 | None | None | 121.77 (-0.15%) | 122.70 (+0.62%) | 126.81 (+3.99%) |
| 1997-03-07 | 1997-03-07 | 1 | 121.88 | 8.13% | 8.13% | -1.57% | 9.83% | 555.4 | None | None | 123.46 (+1.30%) | 124.27 (+1.96%) | 126.57 (+3.85%) |
| 1997-03-12 | 1997-03-31 | 14 | 122.68 | 8.63% | 9.28% | -0.40% | 8.47% | 556.5 | None | None | 122.80 (+0.10%) | 126.86 (+3.41%) | 125.09 (+1.96%) |
| 1997-04-04 | 1997-05-06 | 23 | 124.27 | 8.83% | 10.84% | +1.96% | 8.60% | 578.4 | None | None | 126.04 (+1.42%) | 126.57 (+1.85%) | 116.74 (-6.06%) |
| 1997-12-05 | 1997-12-08 | 2 | 130.20 | 8.07% | 8.28% | +6.23% | 9.75% | 524.8 | None | buy 1997-12-17, buy 1997-12-18, buy 1997-12-19 | 130.73 (+0.41%) | 133.88 (+2.83%) | 123.78 (-4.93%) |
| 1997-12-12 | 1997-12-16 | 3 | 130.73 | 8.33% | 8.57% | +3.81% | 9.35% | 505.1 | None | buy 1997-12-17, buy 1997-12-18, buy 1997-12-19 | 129.10 (-1.25%) | 131.72 (+0.76%) | 123.53 (-5.51%) |
| 1998-01-02 | 1998-01-14 | 9 | 132.40 | 9.25% | 10.51% | +2.86% | 14.51% | 493.8 | None | None | 131.52 (-0.66%) | 126.65 (-4.34%) | 126.05 (-4.80%) |
| 1998-03-31 | 1998-04-07 | 6 | 133.29 | 8.22% | 9.38% | +5.74% | 10.94% | 497.2 | None | buy 1998-04-09, buy 1998-04-10 | 133.68 (+0.29%) | 132.19 (-0.83%) | 137.36 (+3.05%) |
| 1998-05-26 | 1998-06-16 | 16 | 137.38 | 8.52% | 14.21% | +4.00% | 7.98% | 519.3 | None | buy 1998-06-17 | 138.97 (+1.16%) | 139.13 (+1.27%) | 140.39 (+2.19%) |
| 1998-06-23 | 1998-06-29 | 5 | 139.13 | 8.06% | 10.60% | +1.27% | 24.72% | 497.3 | None | None | 138.29 (-0.60%) | 140.39 (+0.91%) | 145.02 (+4.23%) |
| 1998-07-02 | 1998-07-02 | 1 | 141.44 | 9.24% | 9.24% | +2.20% | 27.50% | 487.4 | None | None | 141.30 (-0.10%) | 142.51 (+0.76%) | 142.20 (+0.54%) |
| 1998-07-06 | 1998-07-06 | 1 | 140.18 | 8.11% | 8.11% | -0.28% | 27.87% | 488.9 | None | None | 140.98 (+0.57%) | 145.80 (+4.01%) | 140.90 (+0.51%) |
| 1998-07-09 | 1998-07-13 | 3 | 141.30 | 8.75% | 8.75% | -1.36% | 27.96% | 485.8 | None | None | 140.25 (-0.74%) | 144.60 (+2.34%) | 134.82 (-4.59%) |
| 1998-07-23 | 1998-07-23 | 1 | 141.54 | 8.14% | 8.14% | -0.09% | 16.39% | 485.4 | None | None | 142.51 (+0.69%) | 142.60 (+0.75%) | 132.63 (-6.30%) |
| 1998-07-27 | 1998-08-19 | 18 | 142.24 | 8.51% | 11.14% | +0.23% | 16.44% | 488.0 | None | None | 145.80 (+2.50%) | 143.96 (+1.21%) | 135.20 (-4.95%) |
| 1998-08-21 | 1998-08-21 | 1 | 144.94 | 8.70% | 8.70% | +2.85% | 12.69% | 474.7 | None | None | 142.55 (-1.65%) | 133.40 (-7.96%) | 118.09 (-18.52%) |
| 1998-08-25 | 1998-08-26 | 2 | 144.94 | 8.53% | 8.53% | +2.25% | 12.74% | 469.6 | None | None | 136.23 (-6.01%) | 136.45 (-5.86%) | 117.88 (-18.67%) |
| 2001-01-11 | 2001-01-18 | 5 | 117.56 | 8.51% | 9.04% | +5.43% | 7.77% | 432.3 | None | None | 117.23 (-0.28%) | 117.57 (+0.01%) | 120.63 (+2.61%) |
| 2001-01-24 | 2001-01-24 | 1 | 118.18 | 8.57% | 8.57% | +4.82% | 9.17% | 442.3 | None | None | 116.39 (-1.51%) | 116.53 (-1.40%) | 123.84 (+4.79%) |
| 2001-03-02 | 2001-03-05 | 2 | 119.06 | 8.18% | 8.18% | +3.23% | 10.01% | 430.1 | None | None | 119.71 (+0.55%) | 125.54 (+5.44%) | 123.76 (+3.95%) |
| 2001-03-07 | 2001-04-20 | 33 | 119.86 | 8.76% | 13.56% | +4.33% | 9.95% | 425.5 | None | None | 120.97 (+0.93%) | 125.38 (+4.61%) | 121.72 (+1.55%) |
| 2001-04-25 | 2001-04-30 | 4 | 122.21 | 8.04% | 9.26% | -0.33% | 12.08% | 409.9 | None | None | 121.72 (-0.40%) | 120.39 (-1.49%) | 124.40 (+1.79%) |
| 2001-05-15 | 2001-05-16 | 2 | 123.26 | 8.04% | 8.27% | -0.33% | 8.82% | 421.1 | None | None | 122.79 (-0.38%) | 121.89 (-1.11%) | 124.10 (+0.68%) |
| 2001-05-18 | 2001-05-18 | 1 | 123.67 | 8.20% | 8.20% | +0.94% | 8.54% | 432.5 | None | None | 120.75 (-2.36%) | 123.20 (-0.38%) | 124.89 (+0.99%) |
| 2002-01-22 | 2002-01-29 | 6 | 133.98 | 8.67% | 9.12% | +4.22% | 8.04% | 288.9 | None | None | 133.51 (-0.35%) | 133.76 (-0.16%) | 131.60 (-1.78%) |
| 2002-01-31 | 2002-02-01 | 2 | 134.06 | 8.45% | 8.45% | +1.55% | 8.52% | 309.5 | None | None | 133.49 (-0.43%) | 133.35 (-0.53%) | 132.70 (-1.01%) |
| 2002-02-05 | 2002-02-06 | 2 | 133.90 | 8.20% | 8.20% | +2.27% | 9.25% | 293.0 | None | None | 132.82 (-0.81%) | 130.85 (-2.28%) | 132.65 (-0.93%) |
| 2002-02-08 | 2002-02-08 | 1 | 134.77 | 8.75% | 8.75% | +1.63% | 8.96% | 289.3 | None | None | 132.76 (-1.49%) | 128.08 (-4.96%) | 131.27 (-2.60%) |
| 2002-02-27 | 2002-02-27 | 1 | 134.63 | 8.03% | 8.03% | +0.84% | 8.98% | 300.4 | None | None | 130.85 (-2.81%) | 132.61 (-1.50%) | 129.76 (-3.62%) |
| 2005-11-04 | 2005-11-04 | 1 | 118.20 | 8.43% | 8.43% | +4.10% | 8.01% | 414.7 | None | None | 118.88 (+0.58%) | 120.82 (+2.22%) | 115.96 (-1.90%) |
| 2005-11-10 | 2005-12-13 | 22 | 118.05 | 8.01% | 9.47% | +2.68% | 8.62% | 414.2 | None | None | 119.21 (+0.98%) | 119.90 (+1.57%) | 113.96 (-3.46%) |
| 2012-12-31 | 2013-06-11 | 113 | 86.64 | 8.14% | 18.41% | +4.97% | 6.54% | 15.2 | None | None | 87.31 (+0.77%) | 91.05 (+5.09%) | 92.36 (+6.60%) |
| 2013-06-20 | 2013-07-25 | 25 | 98.18 | 9.86% | 11.66% | -5.16% | 20.81% | 20.1 | None | None | 98.40 (+0.22%) | 100.30 (+2.16%) | 97.60 (-0.59%) |
| 2014-10-31 | 2015-03-20 | 94 | 112.09 | 8.36% | 15.48% | +3.69% | 13.80% | 47.0 | None | None | 114.73 (+2.36%) | 119.10 (+6.25%) | 120.20 (+7.24%) |
| 2015-06-05 | 2015-06-05 | 1 | 125.58 | 8.23% | 8.23% | +4.88% | 7.13% | 73.5 | None | None | 123.23 (-1.87%) | 122.53 (-2.43%) | 123.98 (-1.27%) |
| 2016-12-09 | 2016-12-13 | 3 | 115.17 | 8.02% | 8.17% | +9.85% | 10.86% | 133.9 | None | None | 117.74 (+2.23%) | 115.74 (+0.49%) | 113.24 (-1.68%) |
| 2016-12-15 | 2017-01-04 | 13 | 118.32 | 10.92% | 10.92% | +8.39% | 12.75% | 148.9 | None | None | 117.48 (-0.71%) | 112.96 (-4.53%) | 114.17 (-3.51%) |
| 2017-01-06 | 2017-01-11 | 4 | 116.85 | 9.24% | 9.24% | +2.95% | 15.18% | 143.3 | None | None | 115.03 (-1.56%) | 112.14 (-4.03%) | 114.58 (-1.94%) |
| 2022-03-24 | 2022-03-29 | 4 | 122.08 | 8.21% | 9.12% | +5.74% | 7.90% | 215.3 | None | None | 121.44 (-0.52%) | 128.62 (+5.36%) | 127.62 (+4.54%) |
| 2022-04-01 | 2022-11-09 | 154 | 122.60 | 8.31% | 15.72% | +6.93% | 8.38% | 248.0 | buy 2022-09-22, buy 2022-10-21, buy 2022-10-24 | None | 124.31 (+1.39%) | 129.84 (+5.91%) | 127.14 (+3.70%) |
| 2023-09-25 | 2023-10-03 | 7 | 148.74 | 8.07% | 8.58% | +1.61% | 6.34% | 505.7 | None | None | 149.80 (+0.71%) | 149.84 (+0.74%) | 149.67 (+0.63%) |
| 2023-10-12 | 2023-10-12 | 1 | 149.71 | 8.11% | 8.11% | +1.53% | 4.77% | 501.3 | None | None | 149.92 (+0.14%) | 151.04 (+0.89%) | 146.41 (-2.20%) |
| 2023-10-31 | 2023-11-01 | 2 | 151.46 | 8.46% | 8.46% | +1.11% | 7.30% | 492.1 | None | None | 150.47 (-0.65%) | 147.87 (-2.37%) | 140.92 (-6.96%) |

## MoF yen purchases since 2022

A burst begins with a yen purchase after more than 14 calendar days without one. Each prior fixing precedes the reported date. Actual execution levels are unknown. MoF daily dates end in September 2026. The two subsequent monthly notices show zero through 26 November. Later dates remain unknown.

| First purchase | H.10 date | Spot | Above mean | Speed | RV20 | Gap bp | ECB date | ECB ratio | ECB above mean | ECB speed |
|:--|:--|--:|--:|--:|--:|--:|:--|--:|--:|--:|
| 2022-09-22 | 2022-09-21 | 144.14 | +14.01% | +5.71% | 11.92% | +407.5 | 2022-09-21 | 144.01 | +13.64% | +5.40% |
| 2022-10-21 | 2022-10-20 | 149.82 | +15.60% | +3.94% | 8.03% | +464.1 | 2022-10-20 | 149.82 | +15.27% | +6.40% |
| 2024-04-29 | 2024-04-26 | 157.62 | +6.70% | +4.23% | 5.68% | +466.2 | 2024-04-26 | 156.83 | +6.08% | +3.74% |
| 2024-07-11 | 2024-07-10 | 161.73 | +7.07% | +3.06% | 5.82% | +427.7 | 2024-07-10 | 161.47 | +6.82% | +2.64% |
| 2026-04-30 | 2026-04-29 | 160.23 | +4.24% | +1.01% | 5.82% | +253.1 | 2026-04-29 | 159.79 | +3.92% | +0.21% |
| 2026-07-30 | 2026-07-29 | 163.86 | +3.97% | +0.77% | 6.32% | +273.2 | 2026-07-29 | 163.68 | +3.81% | +0.60% |

## Public sources fetched 15 December 2026 SGT

- [Fed H.10 through 1989, warm-up](https://www.federalreserve.gov/releases/h10/hist/dat89_ja.htm)
- [Fed H.10 for 1990–99](https://www.federalreserve.gov/releases/h10/hist/dat96_ja.htm)
- [Fed H.10 since 2000, released 14 Dec](https://www.federalreserve.gov/releases/h10/hist/dat00_ja.htm)
- [Fed noon buying rate convention](https://www.federalreserve.gov/releases/h10/hist/)
- [ECB reference rates to 14 Dec](https://data-api.ecb.europa.eu/service/data/EXR/D.USD+JPY.EUR.SP00.A?format=csvdata&startPeriod=2000-08-01&endPeriod=2026-12-14)
- [MoF quarterly intervention dates to Sep 2026](https://www.mof.go.jp/english/policy/international_policy/reference/feio/foreign_exchange_intervention_operations.csv)
- [MoF 30 Oct notice](https://www.mof.go.jp/english/policy/international_policy/reference/feio/monthly/20261030e.html)
- [MoF 30 Nov notice](https://www.mof.go.jp/english/policy/international_policy/reference/feio/monthly/20261130e.html)
- [MoF JGB close and next-day release time](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm)
- [MoF historical JGB curve](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv)
- [MoF current JGB curve](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv)
- [BIS D.JP through 10 Dec, Bank of Japan source and decision references](https://stats.bis.org/api/v1/data/WS_CBPOL/D.JP?format=csv)
- [Myfxbook calendar, public 14 Dec QuarkFX snapshot](https://raw.githubusercontent.com/QuarkFX/forex-economic-calendar/f78160bc8e8d25888dbe542bd02d068f16a1eb7c/output/myfxbook_thisweek.json)
- [CFTC Legacy futures-only 2026, code 097741, positions through 8 Dec](https://www.cftc.gov/files/dea/history/deacot2026.zip)
- [US Treasury par yields 1990-2023](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-1990-2023.csv)
- [US Treasury par yields 2024](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-2024.csv)
- [US Treasury par yields 2025](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-2025.csv)
- [US Treasury par yields 2026](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-2026.csv)
