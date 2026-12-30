# 03 · Won strength on heavy foreign equity selling

[Scan](../stands_out.md) · [Event rows](t03_events.csv) · [States and neighbours](t03_states.md) · [Screens](t03_comparisons.csv) · [Live marks](t03_live.csv) · [Ranks](t03_ranks.csv) · [Receipts](t03_sources.csv)

## The live trigger

- **Decile.** KRX investor codes 9000 and 9001, net purchases of KOSPI stocks in KRW tn. Sum D−4 through D and compare with the 10th percentile of the previous 1,260 such sums, excluding D. The rolling window spans about five trading years. The turnover comparison below addresses changing market size. Adjacent windows share four sessions. On 15–21 Dec, net was −4.855tn against turnover of 77.87tn. KRX plus NXT gave −4.794tn and ECOS −4.832tn. The KRX streak reached 12 sale days, −12.61tn from 4 to 21 Dec.
- **Tuesday’s hurdle.** The 15 Dec net of −2.803tn drops out, leaving −2.052tn for 16–21 Dec. To remain in the bottom decile on 22 Dec, five-day flow must be at or below −4.102tn. New net selling of at least 2.0501tn would be needed, assuming no revisions. A decile exit alone could be mechanical.
- **Pre-event trend.** From 11 to 18 Dec KOSPI gained 1.70%, and from 19 Nov to 18 Dec it gained 0.25%. It was below both simple averages. Of 17 Fed-noon matches with a positive pre-week, only two started below both means, and neither also had a positive prior month. No such four-way match occurred among the 14 NY-close cases. The 21 Dec KOSPI close of 5,290.34 was still below its current 50/200-day means of 5,337.98 / 6,485.78.
- **Mechanism.** The [FinancialJuice archive](t03_sources.csv) on 22 Jul 2026 at 08:00:02 SGT, ID 9687899, reports that Korea’s vice finance minister urged exporters to repatriate overseas dollars. Conversion could offset dollar demand from equity sellers. Net selling alone says little about immediate FX conversion, settlement timing or hedges. No exporter tickets are observed. From 18 Dec 17:00 NY to 21 Dec 16:00 Seoul, USDKRW changed −0.78%, then +0.03% to 17:00 NY. That timing is compatible with several local flows.

## Keep the clocks separate

Marks from 2 Jan 1998 for Fed H.10 and 2 Jan 2025 for the three indicative Yahoo cuts through 21 Dec 2026. Each daily change is against the prior available mark on that clock. The last full hourly bar ends at the stated local time. The 16:00 Seoul cut is indicative.

| Time | Marks | USDKRW | Latest | One mark % |
| --- | ---: | ---: | ---: | ---: |
| Fed noon NY | 7263 | 1,341.06 | 2026-12-18 | −0.195 |
| 16:00 Seoul | 507 | 1,332.54 | 2026-12-21 | −0.744 |
| Yahoo noon NY | 503 | 1,334.65 | 2026-12-21 | −0.502 |
| 17:00 NY | 499 | 1,332.94 | 2026-12-21 | −0.748 |

Monday qualifies at 17:00 NY and narrowly at Yahoo noon. Mixing Friday’s Fed fix with Monday’s Yahoo noon gives −0.478%, which fails. The Yahoo noon and Fed cuts differ by a median 0.82 bp in 484 overlapping observations. The Fed published only through 18 Dec on Monday. No provisional FX close is appended to the Fed series. Yahoo’s 17:00 series misses 12 of 480 Seoul sessions. Missing FX on D removes a signal, and the next available mark can span multiple calendar days.

## What changes with entry and overlap

D requires USDKRW down at least 0.5% and bottom-decile foreign net. D−6 to D−1 defines the prior KOSPI week. Seoul closes before both NY cuts, and H.10 publishes after its fixing date. The delayed entry uses the next close in each market. The weekly H.10 release can still arrive later. The original +5 and +20 exits stay fixed, leaving four and 19 intervals. Medians in %. “Spaced” accepts the first match in that row then skips through the later of the two +20 dates.

| FX signal | Prior KOSPI | n | USDKRW % | KOSPI % | KOSPI up at +20 | USDKRW down at +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fed noon NY | All | 84 | +0.02 / +0.24 | +0.42 / +1.31 | 49/84 | 38/84 |
| Fed noon NY | Spaced | 41 | +0.01 / +0.20 | +0.38 / +0.93 | 24/41 | 20/41 |
| Fed noon NY | Up week | 17 | +0.68 / +0.61 | +2.20 / +9.10 | 15/17 | 7/17 |
| Fed noon NY | Up week, spaced | 11 | +0.53 / +0.61 | +0.84 / +9.21 | 10/11 | 4/11 |
| Fed noon NY | Down week | 67 | +0.01 / +0.20 | +0.13 / +0.01 | 34/67 | 31/67 |
| 17:00 NY | All | 39 | −0.35 / −1.01 | +0.10 / +2.14 | 22/39 | 23/39 |
| 17:00 NY | Spaced | 13 | −0.35 / −1.59 | −0.05 / +1.91 | 7/13 | 7/13 |
| 17:00 NY | Up week | 14 | −0.15 / −0.49 | +1.90 / +4.53 | 10/14 | 7/14 |
| 17:00 NY | Up week, spaced | 8 | −0.28 / +0.44 | +1.90 / +5.16 | 6/8 | 2/8 |
| 17:00 NY | Down week | 25 | −0.58 / −1.59 | −0.05 / −0.29 | 12/25 | 16/25 |

The two negative KOSPI outcomes from +1 to +20 among the 17 Fed-noon up-week cases were −22.76% and −13.43%. The 17 and 21 Dec NY-close signals overlap and both await +5. The 17 Dec signal had a negative prior KOSPI week. The reference state is from 18 Dec for the 21 Dec trigger.

## What the closest setups imply

The five-session screen permits purchases on D. The second column counts outright sale days among all matches. The last two columns show median KOSPI returns from D+1 to D+20 in % (up / n). One requires a sale on D and a rising prior week. The other takes the seven closest pre-event KOSPI setups including the local two-year yield, without either extra restriction. The [state table](t03_states.md) identifies the individual dates.

| FX signal | Selling on D | Selling on D and up week | Nearest seven |
| --- | ---: | ---: | ---: |
| Fed noon NY | 60/84 | +10.07 (11/12) | +1.95 (7/7) |
| 17:00 NY | 30/39 | +6.45 (8/11) | +0.03 (4/7) |

## Comparing the same won move with lighter sales

Keep USDKRW down at least 0.5% and KOSPI up from D−6 to D−1. Compare the same 1,260-window bottom decile with every other value of KRX flow. Each cell is median % from D+1 to D+20 and the count of KOSPI rises or USDKRW declines over n. The 2025–26 rows start in January 2025. These overlap the longer sample and can select different dates across FX feeds.

| FX signal | KOSPI · heavy | KOSPI · other | USDKRW · heavy | USDKRW · other |
| --- | ---: | ---: | ---: | ---: |
| Fed noon NY · 2010–26 | +9.10 (15/17) | +0.91 (179/299) | +0.61 (7/17) | +0.02 (148/299) |
| Fed noon NY · 2025–26 | +6.45 (11/13) | +8.74 (28/32) | +0.61 (5/13) | +0.25 (13/32) |
| Yahoo noon NY · 2025–26 | +7.78 (10/12) | +8.09 (29/34) | +0.56 (6/12) | +0.36 (13/34) |
| 17:00 NY · 2025–26 | +4.53 (10/14) | +8.74 (28/36) | −0.49 (7/14) | +0.03 (18/36) |
| 16:00 Seoul · 2025–26 | +2.02 (6/8) | +8.74 (31/36) | +0.13 (4/8) | +0.28 (15/36) |

## Rank horizon and market size

Fed noon observations through 18 Dec and Seoul closes through 21 Dec. Same FX and sales conditions, varying only the flow history and scale. USDKRW and KOSPI columns give median % from D to the fifth / twentieth subsequent observed mark. The last column uses just the positive prior-week subset and the delayed entry. The live percentile is the share of reference windows at or below 21 Dec. No future day enters a rolling rank.

| Definition | 21 Dec p (n) | Decile cut | History from | Matches | USDKRW % | KOSPI % | Up week · KOSPI +1→+20 % (up) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| KRX 1260 | 9.0 (1260) | −4.079 | 2010-02-02 | 84 | −0.01 / +0.01 | +0.64 / +2.04 | +9.10 (15/17) |
| KRX 756 | 14.9 (756) | −7.177 | 2008-01-28 | 88 | +0.04 / +0.10 | +0.56 / +2.19 | +10.13 (13/14) |
| KRX 252 | 41.7 (252) | −13.562 | 2006-01-11 | 78 | +0.06 / +0.60 | +0.61 / +2.10 | +2.94 (5/7) |
| KRX prior | 2.3 (5415) | −1.514 | 2006-01-11 | 98 | 0.00 / −0.22 | +0.73 / +1.58 | +7.78 (15/18) |
| KRX pooled | 2.3 (5416) | −1.514 | 2005-01-07 | 81 | 0.00 / −0.36 | +0.65 / +2.03 | +6.45 (13/15) |
| Share 1260 | 5.6 (1260) | −4.584 | 2020-02-26 | 40 | −0.10 / −0.92 | +0.83 / +2.55 | +11.04 (5/5) |
| Share 756 | 9.4 (756) | −6.108 | 2018-02-02 | 40 | −0.02 / −0.87 | +0.30 / +2.09 | +2.94 (3/3) |
| Share 252 | 23.0 (252) | −8.301 | 2016-01-14 | 39 | −0.01 / −0.09 | +0.65 / +1.15 | +1.25 (2/2) |
| Earlier 1260 | 9.0 (1260) | −4.079 | 2005-06-28 | 107 | +0.05 / +0.09 | +0.45 / +2.00 | +4.85 (19/23) |
| ECOS 1260 | 9.0 (1260) | −4.099 | 2025-02-24 | 36 | −0.17 / −1.44 | +2.02 / +3.98 | +7.78 (10/12) |

- **KRX.** The number is the preceding count of rolling five-day sums. “Prior” uses all previous sums after 252 become available. “Pooled” uses the entire period through 21 Dec 2026 including the current value. This last comparison is retrospective. Nominal cutoffs are KRW tn.
- **Share.** Five-day KRX net / same five days’ KOSPI turnover in percent. Turnover begins 2 Jan 2015. This comparison changes both scale and history.
- **Earlier.** Separate sensitivity adds a workbook from 4 May 2000 to the first KRX record on 3 Jan 2005. Its foreign-investor category may differ. In 5,139 overlapping sessions the index matches exactly, and the 99th percentile absolute net-flow difference is under KRW 1bn. **ECOS** uses BoK’s foreign KOSPI series from 2 Jan 2020.
- **Coverage.** The [source list](t03_sources.csv) identifies public archive revisions, definitions and feed clocks. The [shared list](market_sources.csv) covers the broader KOSPI index, H.10 and CFTC. The KRX investor file has one row for every KOSPI session from 3 Jan 2005. Revisions and first-publication times for individual daily flows are unavailable. KTB 2y starts 10 Mar 2021, so earlier event rows have no Korean two-year change. The Fed-noon panel also reports separate US 2y conditioning, lagged to avoid using the same-day US yield. No direct KRW or KOSPI leveraged-fund contract appears in the TFF inventory.
