# BoJ purchases and the next two daily marks

**The three previous ¥200bn steps do not establish a sell-off.** Ten-year yields fell 5.1 bp on April 1 and 4.2 bp on June 17. They rose 3.5 bp on October 1, following the only schedule that matched both the exact nominal reduction and the 17:00 publication clock. Even that case crossed quarter-end. The December outcome is still unknown.

The two smaller nominal reductions involved different complications. The first March wire found was at 17:05:28 Tokyo, which gives an upper bound on publication time. In June a policy decision preceded the 15:00 schedule. Restricting the comparison to the two schedules with verified times leaves opposite signs and a −0.35 bp median in tens. Excluding the June meeting instead gives −0.8 bp across March and September.

## The three observations

Changes in yields and in 30y minus 10y are in basis points. USDJPY changes are in percent. D0 ends on the publication date, D1 ends at the next local close and D01 spans both changes. **Tokyo's D0 can precede the information.** Both New York marks on September 30 came after the schedule. Each median uses that column's observations, including the slope measured on each date.

| Announcement in 2026 | Window | 5y | 10y | 20y | 30y | 10s30s | USDJPY NY17 | USDJPY H.10 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Mar 31, time unknown | D0 | 0.0 | −0.2 | −2.3 | −5.8 | −5.6 | −0.637 | −0.257 |
| | D1 to Apr 1 | −4.9 | −5.1 | −7.1 | −7.6 | −2.5 | +0.042 | −0.283 |
| Jun 16, at fix | D0 | +4.4 | +6.6 | +5.9 | +2.2 | −4.4 | +0.069 | +0.119 |
| | D1 to Jun 17 | −4.8 | −4.2 | −3.0 | −3.8 | +0.4 | +0.136 | −0.106 |
| Sep 30, 17:00 JST | D0 cash before news | −2.6 | −2.5 | −1.0 | −2.8 | −0.3 | +0.079 | −0.159 |
| | D1 to Oct 1 | +0.8 | +3.5 | +3.3 | +2.4 | −1.1 | +0.430 | +0.242 |
| Median of 3 | D0 | 0.0 | −0.2 | −1.0 | −2.8 | −4.4 | +0.069 | −0.159 |
| Median of 3 | D1 | −4.8 | −4.2 | −3.0 | −3.8 | −1.1 | +0.136 | −0.106 |
| Median of 3 | D01 | −1.8 | +1.0 | +2.3 | −1.6 | −4.0 | +0.205 | +0.012 |
| Ordinary quarter ends, 35 | D0 | +0.2 | +0.5 | +0.5 | +0.6 | +0.1 | +0.062 | −0.018 |
| Ordinary quarter ends, 35 | D1 | +0.5 | +0.5 | +0.6 | +0.8 | +0.2 | −0.018 | −0.116 |
| Ordinary quarter ends, 35 | D01 | +0.2 | +0.9 | +1.0 | +1.4 | +0.5 | −0.073 | −0.127 |

- **Window choice changes the sign.** On D1 every yield rose once and fell twice. Over both dates the median 10y move turns positive. All three curves flattened over D01, but each had already flattened on D0. USDJPY rose on all three next New York closes and on just one of three next H.10 fixes.
- **The calendar matters.** Moving the June date alone to June 30 for the [implementation check](tables/jgb_implementation.csv) replaces −4.2 bp with +2.1 bp. The three-case 10y D1 median becomes +2.1 bp against +0.5 bp at the 32 ordinary boundaries without a known cut or guided step. The announcement and implementation samples share two dates.
- **The baseline is thin in the current regime.** In 35 ordinary quarters, 10y rose 22 times on D1. The 30 observations preceding the March 2024 exit from yield curve control have a +0.5 bp median. The five later controls have a +2.1 bp median and four increases. Those dates were March 29 and June 28, 2024, June 30 and December 30, 2025, and June 30, 2026. Using all 43 quarter ends gives +0.5 bp. Excluding every documented release leaves 18 and +0.35 bp.
- **The larger cuts behaved differently on the curve.** All six ¥400bn schedules saw 10s30s steepen on D1, median +0.5 bp, versus one of three ¥200bn cuts and 20 of 35 ordinary quarter ends. The six dates were September 30 and December 27, 2024, then March 31, June 17, September 30 and December 26, 2025. Size and time period move together here. These comparisons cannot isolate the effect of the purchase amount.

## What changes in January

The Bank of Japan published the January–March schedule on December 25. Monthly buying falls from about ¥2.3tn to ¥2.1tn. **¥180bn of the ¥200bn reduction comes out of the one-to-ten-year buckets.** The Bank takes ¥20bn out of 10–25 years and leaves purchases beyond 25 years at ¥150bn. That distinction matters for any claim about 30-year yields.

| Schedule date | Effective quarter | ≤1y | 1–3y | 3–5y | 5–10y | 10–25y | >25y | Total nominal |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 31 Mar 2026 | 2026 Q2 | 0 | −45 | −45 | −60 | −45 | 0 | −195 |
| 16 Jun 2026 | 2026 Q3 | 0 | −55 | −50 | −50 | −40 | 0 | −195 |
| 30 Sep 2026 | 2026 Q4 | 0 | −50 | −60 | −60 | −30 | 0 | −200 |
| 25 Dec 2026 | 2027 Q1 | 0 | −70 | −50 | −60 | −20 | 0 | −200 |

These are changes in ¥bn per month from the preceding schedule. In January, ¥2.07tn nominal plus ¥30bn of linkers gives ¥2.10tn. The [maturity ledger](inputs/jp_maturities.csv) separates both components. Sources BUCKET and JAN27 in the [document register](inputs/jp_documents.csv) are public transcriptions. The [matched observations](tables/jgb_buckets.csv) preserve the difference between nominal changes and rounded targets. All three completed steps qualify on rounded targets. Only September matches ¥200bn exactly in nominal amounts. The cuts to 10–25 years have diminished each time. The same aggregate reduction therefore need not put the same pressure on the long end.

The December release was at 17:00 JST. The [Ministry of Finance](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm) measures its curve at 15:00 JST and publishes it the next business day at 09:30. Both the [English](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv) and [Japanese](https://www.mof.go.jp/jgbs/reference/interest_rate/jgbcm.csv) files ended on December 24 at the Saturday cutoff. The first cash response needs the December 25 and December 28 marks. December 24 appears in the uncompleted D1 row as the last available mark. The end date and changes are blank. No return starting on December 24 enters the estimates for that release.

## Guidance and expectations

The [June 2025 plan, chart 15](https://www.bis.org/speeches/20250701-economic-activity-prices-and-monetary-policy-japan.pdf) laid out the slower quarterly reduction. [Chart 18 of the June 2026 update](https://www.bis.org/speeches/20260625-economic-activity-prices-and-monetary-policy-japan.pdf) reaffirmed it. The amounts were foreseeable. Whether the press had anticipated a particular maturity split is a separate question.

- The June 9 and 14 previews covered the possible slowing or stopping of the taper from fiscal 2027. Neither established a consensus on the July–September 2026 allocation. A research note dated September 15 expected ¥2.3tn for Q4. It supplies one forecast outside the press classification. See NIK26, GEO26 and SEPPRE in the [source list](inputs/jp_documents.csv).
- Unknown means the available prior coverage did not establish the direction for that announcement. Treating unknown as a surprise would mechanically inflate the surprise count. A correctly anticipated direction alone says little about whether the bucket sizes were priced.

Across all 14 completed schedule cuts, the next 10y change was flat at the median with five increases, three unchanged and six declines. Only **two** cuts had a supporting press preview. On April 28, 2017, ForexLive cited Nomura ahead of a May range reduction. On March 28, 2025, the press reported investors bracing for a super-long cut ahead of the March 31 schedule. Their D1 ten-year moves were 0.0 and +1.4 bp. No advance press item established an expectation of no cut ahead of a realized schedule reduction.

| Median by advance press classification | Window | n | 5y | 10y | 20y | 30y | 10s30s | USDJPY NY17 | OSE points (n) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Expected | D0 | 2 | −3.40 | −2.95 | −2.05 | −1.15 | +1.80 | +0.152 | +0.335 (2) |
| Expected | D1 | 2 | +0.40 | +0.70 | +0.65 | +1.35 | +0.65 | +0.028 | −0.065 (2) |
| Unknown | D0 | 12 | +0.15 | +0.25 | +0.10 | −0.25 | −0.45 | −0.091 | −0.030 (10) |
| Unknown | D1 | 12 | −0.50 | −0.15 | +0.25 | +0.10 | +0.25 | −0.049 | +0.065 (10) |
| Contrary preview | D0 or D1 | 0 | — | — | — | — | — | — | — |
| All completed schedules with cuts | D0 | 14 | 0.00 | −0.05 | −0.15 | −0.55 | −0.45 | +0.0004 | −0.015 (12) |
| All completed schedules with cuts | D1 | 14 | −0.25 | 0.00 | +0.45 | +0.35 | +0.35 | −0.049 | +0.040 (12) |

Ahead of July 31, 2024, Reuters anticipated the taper plan. Ten-year yields rose 5.8 bp on D0 and fell 2.4 bp on D1. The coincident policy decision makes it a poor comparison for an ordinary schedule. The 26 individual purchase reductions had median 10y moves of +0.15 and +0.05 bp on the two days. Both categories stay outside the schedule table.

## What the archive covers

The BoJ site was inaccessible. The [release ledger](inputs/jp_events.csv) uses dated news reports, archived release indexes and policy documents. Its 103 publication dates include 54 schedules, 19 interim updates, three policy announcements and 27 individual operations. The [target calendar](inputs/jp_coverage.csv) recovers 31 of 60 monthly periods through 2020 and 22 of 25 quarterly periods from 2021 to 2027 Q1. It lacks 2021 Q4, 2022 Q1 and 2022 Q3. Early 2021 has individual monthly releases grouped in one quarter.

Of the 54 schedule dates, 15 have evidence of a cut to an amount, range or frequency. One date counts once, even when there was also an offer cut, as on August 30, 2019. None of the 19 interim updates meets the cut criterion on the evidence recovered. The [exclusions](inputs/jp_exclusions.csv) include intermeeting reductions reported in late 2023 and early 2024 whose dates could not be isolated. Absence from the ledger does not establish that no cut occurred.

## How to read the evidence

- The ¥200bn comparison uses one monthly target per effective period, on a rounded decline between ¥150bn and ¥250bn inclusive. All eligible declines were exactly ¥200bn on rounded targets. The ¥400bn comparison uses the same rule at its own exact target. Individual offers cannot enter either sample.
- In the [event windows](tables/jgb_windows.csv), D0 runs from the previous close to the announcement-date close. D1 runs from that close to the next local session. D01 combines both. The June 16 schedule reached the [BoJ feed](https://raw.githubusercontent.com/josmuniz/fx-bot-mt5/1a85b0e5d19436d1a7a8fd7bbe84170f3a5fab85/ops/news/evidence/newsfeed.jsonl) at the fixing time, 15:00 JST. The earlier policy decision also falls in D0. D1 is the first unambiguous post-schedule mark. The [first cash table](tables/jgb_first_cash.csv) leaves out unknown clocks. A missing observation stays blank.
- The [control sample](tables/jgb_quarter_ends.csv) starts from every completed quarter's final MOF cash session. The principal comparison removes any pair of days overlapping a documented cut. A missed notice could still contaminate it. The [summary table](tables/jgb_stats.csv) gives all quarter ends, a stricter exclusion of every verified release, and a split at the March 19, 2024 exit from yield curve control. The earlier group also includes the months before the policy began. The table lists the dates behind each estimate.
- A positive 10s30s change means steepening. USDJPY changes are simple percentages on New York 17:00 dates, measured separately at the Fed's H.10 noon fixing. Their next dates can differ from Tokyo's. Both New York marks follow a 17:00 Tokyo release on the same calendar date when available.
- The [implementation check](tables/jgb_implementation.csv) uses the last cash session before the [guided](inputs/jp_guidance.csv) quarter begins and the next cash session. The comparator additionally excludes those boundaries. A boundary can be weeks after the schedule. These rows cannot increase the announcement sample.

## What the futures can establish

The primary measure uses the standard 10-year JGB future in **price points**, with the delivery month shown on each usable window. The [PST configuration](https://github.com/pst-group/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/sysbrokers/IB/config/ib_config_futures.csv) and the [fork configuration](https://github.com/BorderCollieLover/pysystemtrade/blob/22342a773e310abd63d8281b1b7bee4c0de3f92e/sysbrokers/IB/config/ib_config_futures.csv) identify OSE.JPN and ¥1,000,000 per point. PST's 23:00 tag identifies its daily record. It gives no verified exchange fixing time. Each window requires every observation to use the same source and expiry.

The [original series](inputs/jgb_sources.csv) stops on March 28, 2024. A [pinned fork](inputs/jgb_extension_audit.csv) reproduces all 5,434 overlapping daily prices and expiry codes and adds 511 MOF-session marks through May 1, 2026. A later archive of price and contract reports failed the pre-scoring validation. Of 95 paired observations, 81 had equal expiries and only 9 of those agreed within 0.01 point. **None of those snapshots enters the study.**

The [SGX mini cross-check](tables/jgb_sgx.csv) uses a separate venue. [Instrument and contract records](inputs/jgb_sgx_sources.csv) identify SGX’s SGB at ¥100,000 per point. Only derived changes, dates and contract IDs are included. The same quarterly contract must trade on all three dates, including the base date. Its expiry month must strictly follow the month containing D1. The last available vendor record is September 18, 2026. Neither series can measure the September 30 announcement.

| Release or comparator | Venue and delivery | D0 points | D1 points | D01 points |
|---|---|---:|---:|---:|
| March 31, 2026 | OSE June 2026 | −0.03 | +0.25 | +0.22 |
| March 31, 2026 | SGX mini June 2026 | +0.22 | +0.36 | +0.58 |
| June 16, 2026 | SGX mini September 2026 | −0.33 | +0.25 | −0.08 |
| Ordinary quarter ends | OSE median | −0.070 (31) | −0.055 (32) | −0.100 (31) |

The March D0 signs disagree despite both files using June delivery on every date. The OSE minus SGX price difference went from +0.11 to −0.14 to −0.25 points over March 30, March 31 and April 1. The [fork's 23:00 tag](https://github.com/BorderCollieLover/pysystemtrade/blob/22342a773e310abd63d8281b1b7bee4c0de3f92e/syscore/dateutils.py#L597-L627) and the SGX date-only FINAL field cannot establish synchronous closes. The reason for the gap is unverified. Both futures rose on April 1. Across all 103 publication dates the OSE series covers 93 D1 moves. SGX supplies 97 complete three-mark sets.
