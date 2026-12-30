# C43 completion and exceptions

The first operation was a fetch. The task on `origin/main` at [9f754c6](https://github.com/mayank201181/Claudemacrotrades/commit/9f754c6833c9bcc7757b4d2305b2474f30efedec) had SHA-256 `ebe4b020dbceadc9435781b562d322330c05241ac0fffd62b88205182c5e1df3`. The local market cutoff is 25 December 2026. The results cover observed index levels and measured outcomes only.

## Questions

| Requested item | Status | Evidence and limits |
|---|---|---|
| Volatility indices and correct underliers | done | [Eleven histories](indices.csv) include all requested names. Korea uses KOSPI 200 for the premium and also broad KOSPI for the warning question. Mainland China uses ETF 510050. No pre-launch backfills as signals. |
| 1 · Premium for the next 21 sessions by year and era | done | [Years](by_year.csv), [periods and nine-market common dates](premium.csv) and [41,381 completed starts](state_dates.csv). Own histories differ in length. |
| 1 · Median, worst month, cost of protection | done | [Monthly medians](by_month.csv) require at least ten starts. Annual and period tables also give worst start, its z, positive share and dispersion. Comparison is in volatility points. |
| 1 · August 2015 | done | [Shock table](shocks.csv) has the previous mark, the first mark and the distribution inside each window. Taiwan and both mainland histories lack a live series in this month. |
| 1 · March 2020 | done | Same coverage for all then-live series. The pre-month and within-month signs differ in Hong Kong and the US. |
| 1 · August 2024 | done | Same coverage plus the Japanese 2 August path in [relative_paths.csv](relative_paths.csv). |
| 1 · 2026 | partial | Full calendar and monthly rows through the cutoff, including pending counts. Only mature starts can be scored. No December start has 21 subsequent closes. |
| 2 · Big falls | done | T2.fall uses a cash move at or below −2 normals. [All test results](tests.csv) and [each era](periods.csv). |
| 2 · Melt-ups | done | T2.melt uses a five-session move of at least two normals measured at the outset and scaled by √5. |
| 2 · Quiet sessions | done | T2.quiet21 requires 21 observed daily z scores strictly inside ±2. |
| 2 · Own-year top and bottom tenth | done | T2.top and T2.bottom, plus all six one-year rank and IV versus recent RV combinations. A missing rank cannot enter a state. |
| 2 · Rising spot and IV | done | T2.co_up tests the premium. T3 separately measures warnings against up-day controls. |
| 2 · Elections | partial | Statutory US federal elections in every market, Japanese lower house, regular Korean national, Taiwan presidential, Australian federal and announced Indian national counts. No unsourced local schedules or Korean special votes. [Dated notices](calendar.csv) and [completed cases](event_outcomes.csv). |
| 2 · Budgets | partial | Ten Indian 1 February dates from 2017, plus four Australian announcements from 2023. [Indian cross-check](india_budget_check.csv) shows earlier and supplementary dates outside the rule. No consistent dated advance lists for the other markets. |
| 2 · Lunar New Year | done | Regional date from the Taiwan lunisolar calendar, one marker per market if a paired day exists in the preceding week. No inferred holiday closure. |
| 2 · Central bank weeks | partial | Pinned C24 notice and withdrawal history. 1,057 markers across the full panel before maturity checks, including just 13 for Korea and three for Taiwan. Fed proxy for HK and LPR for China. No supported iVX observations. |
| 3 · Frequency in KOSPI, TAIEX, Nikkei and S&P | done | [Frequency and subsequent paths](spot_vol.csv) on all paired changes and on up days. Includes a second Korean row on KOSPI 200. |
| 3 · Subsequent spot, implied and large falls | done | One, five and 21 sessions for returns and IV. Downside event at 21, matched comparisons, next-open and delayed-close diagnostics. Observation counts distinguish signals from mature cases. |
| 3 · Warning versus demand for calls | partial | The warning hypothesis was tested. Direction of order flow, strike detail, skew and option quotes cannot be recovered from volatility indices. |
| 4 · Four three-year spreads, both extremes | done | [All eight tails](relative.csv), 839 entries. Strict prior US date. Complete-path counts are separate from endpoint counts. |
| 4 · Leg, speed and adverse move | done | Five-, ten- and 21-session contributions. First halfway and full close, leg split at touch, adverse excursion, day of worst widening and timeout for each [path](relative_paths.csv). No intraday interpolation. |
| 5 · Overnight share per index | done | [Open, day and cross term](overnight.csv) for all cash sessions and IV-paired sessions, by era. Includes sensitivity to prior-close opens. Daily index opens can understate the gap. |
| 5 · Implied cover and daily hedge | done | IV squared against subsequent annualised day, split and close-to-close sums. [Verdict](verdict.md) explains what a close hedge spans. Execution and intraday hedge returns are unobservable. |
| 6 · USDJPY both directions | done | [Five- and 21-session outcomes](currency.csv) and [known and measurement dates](currency_dates.csv). Equity signals precede the FX outcome’s opening cut. |
| 6 · USDKRW and USDTWD both directions | partial | Both tests run. The first acceptable NY17 date in each is 13 March 2024. No earlier-period evidence for these pairs. |
| 7 · US volatility curve | partial | CFE VX simultaneous front two monthly settlements from 2004, price scale corrected. Four historic files returned 403. No replacement across an absent expiry. [Slope outcomes](term.csv) and [switches](vol_rolls.csv). |
| 7 · European volatility curve | partial | FVS adjacent dated months in the public V2X archive from January 2013 to March 2024. The pair need not be the front two. Only prior end-of-day observations enter. |
| 7 · Asian and other volatility curves | not done | No verified historical pairs of simultaneous, identified settlements in the accessible sources. Searches included Nikkei VI, VKOSPI, VHSI, India FUTIVX and A-VIX. Ticker lists, contract specifications and isolated marks cannot establish a slope history. |
| Last levels and historical ranks | done | [vol_state.json](vol_state.json) gives one, three and ten calendar years, IV less recent RV, like count, normal and conditional medians, grade and one sentence per populated record. [today.json](today.json) adds dates, clocks, sources, z and test keys. |
| Stale or short history | done | Both China states are empty. Last dates are 14 February 2018 for the stopped iVX and 18 November 2026 for QVIX50. No carry or splice. |

## Shared rules and delivery

| Requested item | Status | Evidence and limits |
|---|---|---|
| Time, process and access | done | Coordinator and one independent replicator. Within the seven-hour limit. Only public sources and permitted Git histories. No SQL, logins, keys, advice or raw data publication. |
| Prior scan first | done | [14 papers, notes and repositories](prior_research.csv) with sample, findings and links. The freeze commit records the prior scan. The comparison column was completed after calculation. |
| Dated data and reuse | done | [745 receipts](sources.csv) include 741 source or Git responses and four explicit absences. C13 from main, [21 pinned files](pins.csv) from C24, C28 and C31, plus C24 schedules and C31 costs. No private feed. |
| Shared universe, from 2000 or first clean date | done | [60 markets](markets.csv), all 56 requested plus K200, 510050, KOSDAQ and SOX. The 56 have 314,677 accepted bars, 281,125 with complete OHLC. [Source segments](segments.csv) give individual start and end dates. |
| 21 dollar pairs, OHLC | partial | Every pair has at least some fresh NY17 OHLC. Sparse managed currencies lose many dates. USDIDR has 173 accepted closes and USDMYR nine, neither with enough adjacent returns for z. No proxy substitutions. |
| Nine government yields, in bp | partial | 60,987 closes, 34,762 full OHLC. Official close-only segments are retained as such. Only Cboe yield timestamps qualify for lagged matching breadth. |
| 18 equity indices, OHLC | partial | 119,271 closes and 115,198 complete OHLC. Early SX5E, TOPIX and CSI 300 have close-only stretches. Cash prices are unadjusted. Special non-flat Indian weekend sessions are restored for the primary questions. |
| Seven commodities, OHLC | partial | 39,611 closes and 36,551 full OHLC. TTF starts in October 2017. Gold is spot. Six rolling futures chains have documented links. |
| VIX in shared universe | done | 6,789 OHLC rows. Separate post-September-2003 gate for primary Cboe volatility comparisons. |
| FX label and 17:00 New York checks | done | [Prior, same and next](fx_dates.csv), [minute archive timing](fx_clock_checks.csv), [exceptions](fx_exceptions.csv). The [reader notes](README.md) explain the independent H.10, ECB and Dukascopy comparisons. |
| Which close comes first | done | [Market cutoffs](clocks.csv) give local time, zone, seasonal UTC time, date offset and rank, including rejected aliases. Cutoffs are conservative information bounds where venue stamps are uncertain. |
| No facts from the future | done | Strict earlier US and NY dates in Asia, lagged breadth, notice before signal before event, realised control outcomes completed before signal. Later vendor revisions cannot be detected for every historical mark. |
| Futures switches | done | [All 1,604 switches](rolls.csv) include 543 same-date links and 1,061 opening-gap removals. The latter also remove overnight news, with 128 whole close changes removed. Volatility slopes use pairs within a day. |
| Normal, z, big days and floors | done | 1.2533 times the 21 preceding absolute moves, excluding today. Absolute z ≥ 2. [Big days](big_days.csv) and [market floors and binding counts](markets.csv). 54 of 56 shared markets and all four additional markets yield a valid z. |
| Freeze code and design | done | [492b442](https://github.com/mayank201181/Claudemacrotrades/commit/492b44298fef140dff5bb5db127ea120acfbfae6) at 23:58:22 UTC on 26 December, before computing results. [Frozen design](frozen.md) unchanged. Implementation repairs below. |
| No later-period selection and split | done | Explicit pre-2019 and 2019–26 rows for every test with boundary-crossing outcomes purged. No parameter, hypothesis, grade or cutoff changed on seeing results. |
| Calendar clusters and matched dates | done | One vote per date after averaging constituents. Five prior completed controls per eligible event. Paired incidence tests use the actual IV against prior matched RV. Reuse and overlap are disclosed. |
| Shift chance tests and discovery cut | done | [2,000 common draws](placebo_offsets.csv) within eras, plus 2,000 within years, on 283 individual and 33 pooled primary tests. BH at 10% includes all 316, even 11 unsupported rows. |
| Drop best two years | done | Per-test best years by signed contribution. Recompute reference and prior matches without those anchors. Empty remainder stays empty. |
| Drop 2008 and 2020 | done | Separate joint omission with rematching. Year removals act on signal and control start years. They do not splice returns across years. |
| Drop each class | done | [1,580 omission rows](class_drops.csv). FX removal leaves 308 tests. Dropping yields or commodities leaves 316. No question survives literal equity or IV removal. All five narrower leave-one-class-out matches are also shown. |
| Round trips and sources | done | [Per-market cost ledger](costs.csv) for all 60 names. Each outcome row carries the applicable underlying cost. Cash illustrations include cost-adjusted figures. Point-gap buffers are assumptions. Actual option costs cannot be inferred. |
| A, B, C and D | done | [tests.csv](tests.csv) gives signs, effects, q, matched results, support and grade. Every C and D has a premise, numerical failure or zero cases, and any remaining evidence. |
| Three to nine cases | done | [thin.csv](thin.csv) covers all 62 primary market and period slices with 377 date rows, plus 122 rows for 16 ancillary slices. Outcomes, dates, z and chances are shown. Repeated horizons and eras can share dates. No proof claimed. |
| Five-line answer and charts | done | [verdict.md](verdict.md) starts with five lines and is under 200. Three figures cover [premiums](premium.png), [joint rises](spot_vol.png) and [which leg](relative.png). |
| Research card and data policy | done | [codex_research.json](codex_research.json) has the nine requested keys. CSV files contain statistics, dates, cases and metadata. Only JSON snapshot fields contain the requested last IV marks. |
| Code with tests | done | [Rebuild instructions](README.md), [synthetic tests](test_c43.py), [output checks](test_outputs.py), [independent calculation](independent.py). |
| Five-number blind check | done | Results and differences below. The independent calculation uses raw archives. |
| Output boundary | done | Single draft PR on `astra/c43-asian-index-vol-20261227` against `main`. All changes inside `research/c43/`. No ready action, merge or writes to main or a data branch. |

## What changed after the freeze

- **Import repairs.** Some CFE records had one extra empty trailing field. The parser accepts just that exception and converts settlements to float, still rejecting ambiguous rows. CFE Z04, J05, N05 and U05 returned 403. The installed holidays package lacked the optional Philippine exchange annotation. It was removed from the shared loader’s annotation map. NY17 eligibility is independent of this tag.
- **Contested dates.** Both 50 ETF QVIX mirrors contained two different values for 2 November 2026. Both prints were discarded. The two Taiwan 13:45 archives agreed within the existing 0.011 point tolerance on 92 of 99 common dates. Seven differences of 0.02–0.04 were logged and both marks excluded. A mixed archive agreed on all 99, but includes reconstructions. It never supplied a signal. [Comparisons](index_checks.csv) · [Exclusions](index_exclusions.csv).
- **Taiwan reliability.** The [separate TXO reconstruction](taiwan_timing.csv) had same-day change correlation 0.898 across 2,451 observations, below the 0.90 check. It was particularly weak in 2017. No estimated value enters the daily index. 121 raw dates without a matching cash session, including 69 weekends, also stay out. The long Taiwan history is less independently verified than the Japanese or Korean histories.
- **Stale official Chinese archive.** The [suspension record](https://github.com/Zuixi/stock-bot/blob/39d06426df72ff553276a8f40ed7da3c0b7cf8d0/docs/design/data-source.md) identifies 22 February 2018 as the first suspended session. The archive repeats 14 February’s value on all 91 later rows to 5 July. The initial repeated-value screen removed all but the first post-holiday copy. Removing that final copied mark cut iVX from 277 to 276 eligible starts. The counts of T1.positive.iVX, T2.top.iVX and T2.like_high_below.iVX each fell by one. The full rerun changed **zero of 316 grades and zero adjusted p-values**.
- **Reporting.** Added source locators for the separate reader, numerical diagnostics and cost labels, printed the dates of thin ancillary slices using the same draws, completed the literature comparison, refined chart labels and added publication checks. No ancillary calculation enters primary grading.

## Publication checks

The full build from retained source bodies, chart rendering and separate reader reproduced the same SHA-256 hashes across all 45 CSV, JSON and PNG files. The 27 local tests passed. They check family size and q-values, eligibility dates, thin-case completeness, cost labels, path accounting, snapshot links, the blinded figures and the verdict’s numerical tables.

## Independent recomputation

A separate agent received the definitions, source-file inventory and raw captures without the primary implementation, prepared panel or results. It reconstructed the local cash calendars and ranks from the Yahoo charts, Cboe files, BIS workbook, Nikkei and Korean archives. Its [standalone program](independent.py) regenerated [these five figures](verification.csv). Differences below are published CSV minus independent result. Fractions use units of one.

| Quantity | Count or ratio | Published | Independent | Difference |
|---|---:|---:|---:|---:|
| Nikkei high, mean 21-session closure in points | 124 | 2.1562097 | 2.1562096737 | +0.0000000263 |
| VHSI low, mean 21-session closure in points | 99 | 3.1111111 | 3.1111111015 | −0.0000000015 |
| VKOSPI less forward KOSPI 200 RV, median from 2019 | 1,937 | 1.2055536 | 1.2055536214 | −0.0000000214 |
| Broad KOSPI up days with VKOSPI up | 598 / 2,225 | 0.26876404 | 0.2687640449 | −0.0000000049 |
| KOSPI 200 windows where the gap used up day-only cover | 1,014 / 4,114 | 0.24647545 | 0.2464754497 | +0.0000000003 |

All five denominators and both numerators matched exactly. The largest absolute difference is below 0.00000003, explained by eight significant digits in the primary CSVs. The Japanese and Hong Kong leg contributions also matched. This check uses separate code on the same public observations, so it cannot rule out an error shared by the archives.
