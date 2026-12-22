# 17 · Fed hike pricing and the last month

[Scan](../stands_out.md) · [Meeting ledger](t17_meetings.csv) · [C12 states and neighbours](t17_states.md) · [Daily changes](t17_moves.csv) · [Sources](t17_sources.csv)

**The 20–25 bp group is the closer match to January.** At 17:00 NY on 21 Dec 2026 ZQF27 closed at 95.835 and ZQG27 at 95.650. Their rate spread of 18.5 bp × 31/27 gave **21.24 bp** for 27 Jan. No February meeting. Under hold/+25 only, paying the step has 3.76 bp left on a hike and 21.24 bp at risk on a hold. The [closing-hour calculation](t17_live.csv) uses traded 16:00–17:00 NY bars. The calendar cutoff is Sunday 27 Dec. Use the last available close by then. Monday's 21 Dec reading is provisional.

## Delivery

264 scheduled slots from 4 Feb 1994 through 9 Dec 2026. The 18 Mar 2020 cancellation stays in the ledger with a blank outcome. Of 263 completed decisions, 52 raised the target or upper bound. Each observation starts at the last available quote on or before the same day one calendar month earlier, with a month-end fallback. The endpoint is the scheduled FOMC announcement, even if there was an intermeeting move. The final price is the last eligible pre-decision reading within four days. Rows below overlap.

| Screen at one calendar month | Any hike / n | Nearest size / n | Mean step bp | Mean decision bp |
| --- | ---: | ---: | ---: | ---: |
| Any hike ≥80% | 35/38 | 30/38 | +32.96 | +33.55 |
| 20–25 bp | 14/17 | 14/17 | +22.51 | +20.59 |
| Over 25 bp | 21/21 | 16/21 | +41.43 | +44.05 |
| At least 70%, below 80% | 7/10 | 7/10 | +18.33 | +17.50 |
| Any hike below 80% | 17/225 | 199/225 | −1.75 | −3.22 |
| Specific hike increment ≥80% | 27/30 | 24/30 | +29.88 | +30.83 |
| Any hike ≥80%, positive volume on all legs in the sample contract archive | 26/26 | 24/26 | +32.60 | +34.62 |
| 20–25 bp with positive volume on all legs | 12/12 | 12/12 | +22.67 | +25.00 |
| Any hike ≥80%, all except intermeeting actions after the screen | 34/37 | 30/37 | +32.87 | +33.11 |
| Still at least 20 bp at final pre-decision quote | 33/34 | 28/34 | +34.22 | +36.03 |
| Below 20 bp at final pre-decision quote | 2/4 | 2/4 | +22.34 | +12.50 |

The 20–25 bp sample embeds 90.0% on average and delivered 82.4%. All 3 holds came from 20 Dec 1994, 20 Aug 1996 and 28 Jun 2000. The archive shows zero volume throughout the early history. It cannot establish tradeability. Its price rows are retained for coverage. The two later misses had lost most of the priced step before the decision. The 1994 year-end spread still priced 37.2 bp. A year-end basis or risk premium could inflate it. One setup, May 1994, had an intervening April hike.

| Alternative selection | Any hike / n | Observations differing from primary |
| --- | ---: | ---: |
| Last quote at least 30 calendar days before vote | 35/38 | 0 |
| Move the calendar cutoff one day earlier | 35/38 | 2 |
| Use published overnight or old target instead of nearby spread | 39/47 | 9 |

The alternative base calculation uses the known policy target before 2008 and the latest effective funds rate dated strictly before each quote thereafter. Read the meeting contract against this rate, scaled by calendar days over days left after the vote. With fewer than four days left take the next clean month directly. Retain direct FedWatch probabilities. It admits 9 additional meetings, including October and December 2008 when the Fed cut. It can magnify overnight basis distortions. Small changes in the entry day can also switch membership. Moving the cutoff back one day replaces December 2026 with December 2018.

## What shifted during the final month

From the initial quote to the last quote strictly before the scheduled FOMC. Each row pools adjacent observed closes within those paths. Units are bp of the priced step. Days count intervals and votes count distinct meetings. A larger average move can still account for a smaller share of the total absolute change. The last block is a subset.

| Calendar | Tag | Days | Votes | Mean abs | Median abs | Signed mean | Share of abs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1994–95 · payrolls only | Other | 95 | 5 | 3.14 | 2.07 | +0.04 | 93.0% |
| 1994–95 · payrolls only | Surprise | 5 | 5 | 4.49 | 3.10 | +3.69 | 7.0% |
| 1996–2006 · payrolls and Board | Both | 8 | 8 | 0.84 | 0.65 | −0.01 | 3.1% |
| 1996–2006 · payrolls and Board | Other | 253 | 19 | 0.52 | 0.00 | −0.02 | 60.5% |
| 1996–2006 · payrolls and Board | Speaker | 107 | 19 | 0.58 | 0.00 | −0.08 | 28.7% |
| 1996–2006 · payrolls and Board | Surprise | 10 | 10 | 1.68 | 0.72 | −0.82 | 7.8% |
| 2017–26 · six releases and Fed | Both | 25 | 14 | 1.49 | 1.00 | +0.19 | 10.9% |
| 2017–26 · six releases and Fed | In line | 6 | 6 | 0.46 | 0.26 | −0.07 | 0.8% |
| 2017–26 · six releases and Fed | Minutes, incl. overlaps | 9 | 9 | 0.90 | 0.29 | −0.16 | 2.4% |
| 2017–26 · six releases and Fed | Other | 128 | 14 | 1.03 | 0.53 | +0.12 | 38.6% |
| 2017–26 · six releases and Fed | Speaker | 86 | 14 | 1.21 | 0.76 | +0.15 | 30.3% |
| 2017–26 · six releases and Fed | Surprise | 24 | 13 | 2.43 | 1.10 | +0.68 | 17.0% |
| ↳ 20–25 bp only | Both | 8 | 5 | 1.14 | 0.43 | +0.79 | 16.2% |
| ↳ 20–25 bp only | In line | 2 | 2 | 0.00 | 0.00 | 0.00 | 0.0% |
| ↳ 20–25 bp only | Minutes, incl. overlaps | 3 | 3 | 1.69 | 1.61 | −0.62 | 9.0% |
| ↳ 20–25 bp only | Other | 48 | 5 | 0.40 | 0.09 | +0.09 | 34.3% |
| ↳ 20–25 bp only | Speaker | 30 | 5 | 0.63 | 0.33 | −0.02 | 33.3% |
| ↳ 20–25 bp only | Surprise | 9 | 5 | 0.45 | 0.29 | +0.10 | 7.2% |

From 2017 to 2026, 24 surprise intervals had no scheduled Fed speakers or minutes. When releases beat survey, the implied step rose on 8/16 intervals, with median change +0.14 bp. When releases missed, the step fell on 4/8, with median change −0.26 bp. All nonzero surprises within the same interval shared the same sign.

Two CPI days (13 Jul and 13 Sep 2022) account for 48% of absolute surprise-only repricing. The July move was +17.51 bp. The other 22 surprise intervals averaged 1.38 bp in absolute terms against 1.21 bp across 86 speaker intervals. The greater frequency of speeches lifts their share of all absolute moves to 30.3%.

[Powell’s 7 Mar 2023 testimony](https://www.federalreserve.gov/newsevents/testimony/powell20230307a.htm) coincided with +9.16 bp. On 13 Mar, after the [bank funding announcement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20230312a.htm), the step fell 17.97 bp from 10 Mar. The latter move sits in Other. Co-occurrence cannot establish what caused a move.

- The 1994–2006 payroll surprise is Bauer and Swanson’s latest NFP surprise at each FOMC, matched to the latest ALFRED first-vintage release date by that decision. Use it only if the date lies inside the pricing window. Board speeches and testimony start in 1996. [Dates and links](t17_board.csv) use day-only publication labels and include non-policy topics. The first five qualifying meetings have payroll tags alone. There are no qualifying meetings in 2007–16.
- For the 14 qualifying meetings in 2017–26, data means any nonzero C03 actual minus survey for payrolls, ISM manufacturing, retail sales, headline or core CPI, or core PCE. Of 24 surprise intervals without speakers or minutes, 23 rely on a retrospectively collected survey. The speaker flag covers Forex Factory scheduled FOMC-member or Fed-chair appearances and testimony. It misses unscheduled interviews. Minutes take priority. Both denotes a speaker and surprise, Speaker allows in-line data. Other can contain market stress and releases outside this basket. The assumed closing hour is 15:00 NY for historical daily futures and 17:00 for the December 2026 archive. Assign timed events strictly after the prior cutoff through the current cutoff. Early closes and actual speaking times can differ.
- The [daily ledger](t17_moves.csv) retains all 772 consecutive intervals. Total bp reconciles to final minus starting price. Market bp uses changes of the same contracts and day-count scaling, holding the overnight basis fixed to avoid jumps from a new realized fixing. Drop 16 method changes from attribution. The [breakdown](t17_attribution.csv) also reports mean absolute raw changes. No weights for the number of speakers or the size of a surprise.

## Price and position before the event

For the first two panels, state ends at the last 2y or ZQ close strictly before the screen quote. The median is the change in implied step from that screen through the last pre-FOMC quote. For the other panels, state ends at the last close before the vote. The median is the D0 change from that close to the announcement-day close in 2y yield bp or ZQ price change × 100. A higher ZQ price indicates a lower rate. High means positive change, above the MA, RV above its prior-year median, or fund rank above 50. Low includes equality. The [full tables](t17_states.md) separate flats and move sizes, include the two-year control and show seven earlier paths per comparison.

| State | Threshold | High hikes / n | Median bp | Low hikes / n | Median bp |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2y before pricing | 5-mark change | 20/21 | +1.29 | 15/17 | +0.50 |
| 2y before pricing | 21-mark change | 27/29 | +0.34 | 8/9 | +1.00 |
| 2y before pricing | 50-day MA | 29/31 | +1.29 | 6/7 | +0.50 |
| 2y before pricing | 200-day MA | 35/38 | +0.75 | 0/0 | — |
| 2y before pricing | RV ratio | 19/20 | +3.43 | 16/18 | −1.97 |
| 2y before pricing | Fund rank | 8/8 | +7.18 | 6/6 | −1.14 |
| ZQ before pricing | 5-mark change | 14/14 | −0.03 | 21/24 | +1.15 |
| ZQ before pricing | 21-mark change | 2/2 | +0.69 | 33/36 | +0.75 |
| ZQ before pricing | 50-day MA | 1/1 | −3.76 | 34/37 | +1.00 |
| ZQ before pricing | 200-day MA | 0/1 | −16.41 | 35/37 | +1.00 |
| ZQ before pricing | RV ratio | 27/30 | −0.11 | 8/8 | +1.51 |
| ZQ before pricing | Fund rank | 9/9 | +5.14 | 5/5 | +1.48 |
| 2y before FOMC | 5-mark change | 23/25 | +2.00 | 12/13 | −2.00 |
| 2y before FOMC | 21-mark change | 23/24 | +1.00 | 12/14 | +0.50 |
| 2y before FOMC | 50-day MA | 27/28 | +1.00 | 8/10 | +0.50 |
| 2y before FOMC | 200-day MA | 35/38 | +1.00 | 0/0 | — |
| 2y before FOMC | RV ratio | 20/22 | −1.00 | 15/16 | +1.50 |
| 2y before FOMC | Fund rank | 6/6 | −5.50 | 8/8 | −1.50 |
| ZQ before FOMC | 5-mark change | 8/10 | +0.25 | 27/28 | 0.00 |
| ZQ before FOMC | 21-mark change | 1/2 | −23.75 | 34/36 | 0.00 |
| ZQ before FOMC | 50-day MA | 1/2 | −23.75 | 34/36 | 0.00 |
| ZQ before FOMC | 200-day MA | 0/1 | +1.50 | 35/37 | 0.00 |
| ZQ before FOMC | RV ratio | 26/28 | 0.00 | 9/10 | 0.00 |
| ZQ before FOMC | Fund rank | 9/9 | +0.25 | 5/5 | 0.00 |

CFTC TFF futures-only leveraged funds cover 2y notes (042601) and Fed funds (045601), each in futures orientation. Use publications through the day before the market mark to exclude same-day 15:30 NY releases. Nearby ZQ uses the calendar delivery month through 15 Sep 2023, Yahoo's nearby thereafter through 18 Dec 2026 and the December contract’s 16:00–17:00 NY hour on 21 Dec. The unadjusted continuation can jump on rolls, particularly at month-end. It is used for states and descriptive price changes only.

## Reconstruction

- [Board calendars and rate tables](t17_sources.csv) supply the scheduled inventory and target changes. USMPD independently checks regular announcements through July 2026. The 15 Sep 2003 preliminary meeting has its decision on 16 Sep. Use the target point then the range upper bound. From 2015 subtract one day from effective dates. Nine intermeeting changes appear in the Board history since 1994. The scheduled decision is the delivery criterion.
- Follow [D06 pricing](https://github.com/mayank201181/Claudemacrotrades/blob/c1de7ecf3bbf1a9045e678c2fc3b257077ca85c9/research/d06/code/t04_pricing.py) and [C12 accruals](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/rates.py). Let D be calendar days in the meeting month and d the decision day. Keep the old rate through d. For an adjacent clean month after the meeting, take next less meeting-month implied rate times D/d. With a clean preceding month, take meeting less prior times D/(D−d). Prefer lower leverage where possible and require at least four days in the denominator. Otherwise use the old target through 2007 or prior published effective funds thereafter, stripping elapsed days using H.15. A term premium or a shift in the effective-rate basis is observationally indistinguishable from a policy repricing.
- Historical named ZQ prices come from the public pyfedwatch sample through 15 Sep 2023. The ZQ.c chain uses completed UTC day bars eligible one calendar day later until 23 Aug 2024. Named aistatcharts contracts run through July 2026. For the final three votes sum the FedWatch archive’s mass on higher targets. The 28 Sep 2026 snapshot still identifies the old target. Measure against the Board's already announced 375–400 range, giving 70.3% for October. Ignore legacy intraday snapshots. The September final close is therefore missing.
- Outside that direct archive, any-hike probability assumes adjacent 25 bp steps and equals the signed step divided by 25, bounded to zero and one. A mean of more than 25 bp enters the high group automatically. This is a proxy. Futures means do not identify a general distribution. The specific-size alternative requires at least 80% on a positive 25 bp grid point, equivalent to being within 5 bp of it. Delivery in that row is also shown for the exact nearest size. No realized hike size enters the screen.

Run `python code/t17.py` after the shared market build. [Topic receipts](t17_sources.csv) identify dated inputs. [Shared receipts](market_sources.csv) cover H.15, 2y CMT, DXY and TFF. Historical quotes and survey snapshots can be revised.
