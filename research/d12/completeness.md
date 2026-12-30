# D12 coverage · 26 December 2026

Historical coverage and the latest available close are separate checks. A completed calculation can use a partial event inventory. An unobserved release or market close stays blank. The main gaps are the Chinese intervention ledger, the BoJ’s quarterly schedules, the Thai import breakdown, four early NSDL months, issuer roll notices and US 2y intraday yields.

## Shared requirements

| Item | Status | Evidence or limit |
|---|---|---|
| Brief and scope | done | Fetched main at [4b9265c](https://github.com/mayank201181/Claudemacrotrades/blob/4b9265c924528f8ca93d074049b0198f4e36c7c7/astra_tasks/D12_daily_2026-12-26.md). SHA-256 `a283db3283d3bbbcf9f9cbb7eca1a94162acf15d4072ed34babedc3d37d75f88`. One researcher per topic. |
| Public sources | done | [Retrieval dates and hashes](tables/market_sources.csv), [source map](code/README.md) and [sources wanted](stands_out.md#sources-wanted). Secondary reports and primary records are distinguished. |
| 22–25 Dec check | done | [37 series](tables/market_checks.csv). US index closes on 22 Dec were present. [ISM](tables/t7_check.csv) and [minutes](tables/t8_check.csv) include intraday counts. No return is calculated by treating a blank as a close. |
| Latest close | partial | 25 Dec mainland, 24 Dec US, HK, India and Europe. Tokyo 25 Dec pending publication. USDTHB frozen at the NY close on 25 Dec. CNH has a 16:00 HKT mark but no 17:00 NY mark that day. |
| FX dates | done | OANDA close assigned to the day after the NY open. December uses timestamped Yahoo intraday data. ECB paired references for INR. [Clocks](code/README.md). |
| Window, n and comparison group | done | Dated starts and endpoints in each event ledger. Release tables distinguish ordinary observations and all usable dates by clock. |
| 31 Dec rule | done | [Cross-year pre-event moves](tables/turn_states.csv) for 1, 3 and 8. [JGB](tables/t2_turn.csv), [HK](tables/t4_turn.csv), [commodity](tables/t6_turn.csv) and [ISM](tables/t7_turn.csv) lookbacks. India starts at year-end. Actual reaction legs appear in the topic tables. |
| C12 price, trend and volatility | done | [Common implementation](code/common.py) uses 5/21 closes, 50/200 means, realised vol against a lagged 252-observation median and n per side. Uncomputable cells stay unknown. |
| 2y yield conditioning | partial | China and Japan use local 2y. Other topics use US 2y, a proxy for local rates in Thailand, Hong Kong and India. Clock lags are explicit in [methods](code/README.md). |
| Leveraged funds | done | [CFTC release dates](code/positions.py) gate futures-only positions, rank and change. [Latest reports](tables/tff_latest.csv). Stale CNH excluded. No substitution across positioning categories. |
| Scan, charts and digest | done | [Eight ranked observations, eight short sections and charts](stands_out.md), [eight digest records](codex_research.json) and [three frozen rules](confirm_candidates.md). Descriptive only. |

## 1. China’s bond rally

| Item | Status | Evidence or limit |
|---|---|---|
| 1 · 2020–26 warning and action inventory | partial | [Dated ledger](code/t1_calendar.csv) finds two verbal warnings and four operational or supervisory responses. Reporting coverage is uneven. No inference of zero in missing years. |
| 1 · Policy committee texts | partial | [Q3 and Q4 Chinese wording](tables/t1_notes.md) checked in dated reports, with meeting and publication dates separated. Direct PBoC pages and earlier full run unavailable. |
| 1 · Window guidance and investigations | partial | Includes the reported regional-bank survey. No reliable full ledger of window guidance or case-specific investigations. The current NAFMII intermediary case is excluded. |
| 1 · Borrowing, sales and suspension | partial | 1 July 2024 borrowing notice, 22 July seller collateral relief and 10 Jan 2025 suspension verified. Individual sale dates unknown. |
| 1 · Four assets, D0 | done | [Dated outcomes](tables/t1_reactions.csv) use pre-close to report-date close for all six cases. Some date-only clocks. The 25 Dec statement is pending. |
| 1 · Four assets, +1 and +2 | done | [Cumulative reactions](tables/t1_summary.csv) by words and actions, 24 complete asset-event paths, 72 marks. |
| 1 · 60-close low and year turn | done | [Both tenors](tables/t1_lows.csv), strict break of the pre-event 21-close low, D0 to +59. [Base counts](tables/t1_low_summary.csv). October 2024 straddle split at 31 Dec. Background only, not caused by the event. |
| 1 · Pre-event split | done | [C12 splits](tables/t1_pre.csv) include the 5/21-close move, 50/200 averages, China 2y changes and relative volatility. No released, current TFF observations matched these events. |
| 1 · Nearest five | done | [Twenty matches](tables/t1_nearest.csv), five per asset from only six episodes. Small-sample distances. |
| 1 · Comparable base | done | [All complete own-date windows](tables/t1_summary.csv) and split denominators, medians, positive frequencies. |
| 1 · Latest closes and gaps | done | [22–25 Dec](tables/t1_tail.csv) checked. CGB and CSI to 25 Dec, USDCNH to 24 Dec. No 17:00 New York mark on 25 Dec. |
| 1 · Chart | done | [10y and 30y observations and matching medians](charts/t1.png), with n for both event types and every comparator. |

## 2. JGBs and funding

| Item | Status | Evidence or limit |
|---|---|---|
| 2 · Cabinet dates, 2005–26 | partial | [All 22 fiscal plans](tables/t2_calendar.csv). Nine direct Cabinet dates including 25 Dec 2026. Eleven earlier December dates and two deferred January dates use MoF initial-plan announcements. |
| 2 · 10y, 30y and 10s30s to D0, +1, +2 | done | [Dated paths](tables/t2_events.csv) for 19 completed Decembers plus two deferred plans. The 2024 +2 is split at year-end. Current outcomes remain unknown. |
| 2 · Pre-close to 31 Dec | done | [19 paths](tables/t2_events.csv) to final Tokyo close by 31 Dec, with 147 comparable windows. |
| 2 · 31 Dec to 15 and 31 Jan | done | [Both January legs](tables/t2_summary.csv) versus all 21 turns, using the last Tokyo close on or before each cutoff. |
| 2 · Issuance up / down | done | [Initial vs prior initial](tables/t2_summary.csv) for all three assets at each horizon. Six higher, 13 lower and no unchanged completed December event. |
| 2 · Prior-month yield up / down | done | [21-session changes](tables/t2_summary.csv) ending at pre, ties separate. |
| 2 · FY2027 MoF issuance | done | [Gross, calendar base and all auction buckets](tables/t2_fy27.csv), including both FY2026 comparisons. MoF allocates maturities for scheduled issuance. |
| 2 · BoJ quarterly schedule cuts since 2016, D0 / +1 / +2 | not done | The BoJ site is outside the allowlist. Three dated policy decisions are [separate context](tables/t2_method.md), never counted as schedule releases. |
| 2 · Q1 2027 BoJ purchases | partial | [Published BoJ path](tables/t2_boj_path.csv) via BIS, approximately ¥2.1tn a month. A [25 Dec 17:01 Tokyo dispatch](tables/t2_current.csv) reports the Q1 reduction. Its 25 Dec pre-close and 28–30 Dec outcomes are unknown. Exact monthly and maturity amounts unavailable. |
| 2 · Pre-event conditioning | partial | [All budget splits](tables/t2_splits.csv) for 5/21 moves, 50/200 trends, Japanese 2y changes and relative vol. No JGB TFF contract. Quarterly BoJ event calendar missing. |
| 2 · Nearest five | partial | [Five prior plans per asset](tables/t2_nearest.csv) against the 24 Dec state with outcomes. No confirmed quarterly BoJ release target. |
| 2 · Base rates and medians | done | [All events and comparable closes](tables/t2_summary.csv) alongside the reported groups. |
| 2 · 22–25 Dec and turn checks | done | [MoF through 24 Dec](tables/t2_marks.csv), 25 Dec unknown with next-business-day publication. 2024 +2 and [deferred lookbacks](tables/t2_turn.csv) split at year-end. |
| 2 · Seasonal story | done | January mechanism unknown. |
| 2 · Chart | done | [30y by issuance sign](charts/t2.png), short and January legs with controls. |

## 3. Thai customs

| Item | Status | Evidence or limit |
|---|---|---|
| 3 · Dated customs surveys and ±1 SD buckets | done | [132 dated actuals and surveys](tables/t3_events.csv), 130 scored using prior errors only. Earlier Investing vintages retrospective. TradingView forecast verified before 25 Dec. |
| 3 · USDTHB first 30–60 minutes | partial | [131 windows](tables/t3_events.csv) at 49–60 min after release. No USDTHB D0 on 26 Dec 2016. |
| 3 · Same and next FX close | partial | [130 windows each](tables/t3_summary.csv) through 17:00 NY. 25 Dec 2026 quote frozen, next close pending. No release window spans year-end. |
| 3 · DXY subtraction | partial | [21 intraday, 20 same and next close](tables/t3_summary.csv). [Daily fallback](tables/t3_method.md) 104 same, 100 next. Missing US marks left blank. |
| 3 · Ordinary prints, direction, size and bases | done | [Up counts, signed and absolute medians](tables/t3_summary.csv) alongside all usable prints by clock. Smaller deficit group has only two releases. |
| 3 · Price, trend, yield, volatility and positioning | partial | [Prior FX close](tables/t3_pre.csv), [split counts and bases](tables/t3_splits.csv). US 2y proxy, no baht CFTC TFF contract. |
| 3 · Nearest five pre-release states | done | [Five past releases](tables/t3_nearest.csv) ranked against 24 Dec with subsequent USDTHB and available net moves. |
| 3 · 22–25 Dec checks and FX dating | done | [USDTHB, DXY and US 2y](tables/t3_tail.csv). December FX uses 16:00–17:00 NY hourly bars. |
| 3 · November gold contribution | not done | [Public MOC extract](tables/t3_method.md) ends in October, November product values unavailable. |
| 3 · November energy contribution | partial | [Ministry via Sina and Jin10](tables/t3_method.md) reports fuel +104% YoY. Base value and share unavailable. |
| 3 · November electronics contribution | not done | [Available reports](tables/t3_method.md) give capital goods growth only. Electronics cannot be isolated. |
| 3 · Last ten records → next month | done | [8/9 observed narrowed](tables/t3_records.csv), vs [133/204](tables/t3_deficits.csv). November is record ten, next month pending. |
| 3 · Chart | done | [Direction and absolute size](charts/t3.png) against ordinary and all prints at three horizons. |

## 4. Hong Kong reopening

| Item | Status | Evidence or limit |
|---|---|---|
| 4 · Hong Kong closures, 2005–26 | done | [All 65](tables/t4_events.csv) with ≥2 closed weekdays and US or mainland trading. 50 with two weekdays off and 15 with three. |
| 4 · FXI, KWEB and SOX during closure | done | [Dated US marks](tables/t4_marks.csv) from first US open after HK closed to last US close before reopening, with subsequent gaps. FXI/SOX 65 each. KWEB 40 since launch, one flat. |
| 4 · CSI 300 during closure | done | [39 moves](tables/t4_marks.csv) from last mainland close on or before the final HK date. Two breaks predate the index and 24 had no mainland session. |
| 4 · USD/CNH during closure | partial | [44 pairs](tables/t4_marks.csv), 17 before history and four missing intraday starts. Timestamped bar closes in HKT. |
| 4 · HSCEI gap, first and next close, +2 | done | [All 65 paths](tables/t4_events.csv) from last HK close with dates. No reaction crosses 31 Dec. |
| 4 · Implied gap and retention | done | [One-for-one FXI comparison](tables/t4_method.md) separates direction and full retention. [All five markets](tables/t4_signals.csv) by sign and horizon. |
| 4 · Late December and current closure | done | [16 historical cases](tables/t4_events.csv) separate. [Monday 28 Dec](tables/t4_calendar.csv) follows one closed weekday. [Current readings](tables/t4_method.md) distinguish 24 Dec US cash from 25 Dec mainland. Reopening pending. |
| 4 · Pre-event splits | partial | [HSCEI splits](tables/t4_splits.csv) for all 65 and late December, with 5/21 moves, 50/200 trend, US 2y proxy before HK close and relative vol. No direct CFTC TFF contract. |
| 4 · Five nearest | done | [Pre-closure matches](tables/t4_nearest.csv) to 24 Dec and all four subsequent prints. Current break is shorter. |
| 4 · Base rates | done | [All available comparable HK intervals](tables/t4_responses.csv) and holiday rates beside each group. One unknown ordinary open excluded. |
| 4 · 22–25 Dec and year-turn checks | done | [Current marks](tables/t4_tail.csv) and [19 lookbacks](tables/t4_turn.csv) divided at the final close by 31 Dec. |
| 4 · Seasonal mechanism | done | Story unknown. |
| 4 · Chart | done | [All 16 late-December openings](charts/t4.png) and closes with FXI and retention controls. |

## 5. India in January

| Item | Status | Evidence or limit |
|---|---|---|
| 5 · December net foreign equity flows | partial | [December 2005–25](tables/t5_flows.csv) covers 21 of 25 turns. Missing December 2001–04. Monthly mirror through 2016 has weaker verification. Daily and second exports resolve 2021 and 2024 discrepancies. |
| 5 · Current December through 24 Dec | done | [18 report dates](tables/t5_notes.md) including primary issuance and other trades. The provisional cash series is separate. December is unfinished. |
| 5 · Nifty 5 / 10 / 20 sessions | done | [All 25 January starts, 2002–26](tables/t5_windows.csv). True session count includes weekend trading and two 20th closes on 1 Feb. |
| 5 · USDINR beside Nifty | done | [75 same-date endpoints](tables/t5_windows.csv) using ECB reference crosses. Each series starts at its own final December mark. |
| 5 · December flow sign | partial | [Six selling, 15 buying, four unknown](tables/t5_summary.csv). Only known reports enter sign splits. |
| 5 · Above or below 200-day mean | done | [19 above and six below](tables/t5_summary.csv), 200 observed closes through year-end, no ties. |
| 5 · December Brent ±5% | done | [Ten up, seven down, eight inside](tables/t5_summary.csv) using last November → last December nearby marks. Includes contract switches. |
| 5 · Pre-event conditioning | partial | [5/21, 50/200 and relative vol](tables/t5_states.csv) through each December mark. [Splits](tables/t5_splits.csv) use US 2y as proxy. A full domestic 2y history was unavailable. No applicable TFF contract. |
| 5 · Five closest past setups | done | [Five per asset](tables/t5_nearest.csv) and all three outcomes. Target uses 24 Dec, pending year-end. |
| 5 · Base rates | done | [All 25 plus all 21 known-flow Januaries](tables/t5_summary.csv) next to conditional counts, frequencies and medians. |
| 5 · Year turn and 22–25 Dec | done | [Latest marks](tables/t5_tail.csv) through 24 Dec, no 25 Dec session or report. [NSE vs Yahoo audit](tables/t5_sessions.csv). January legs begin at year-end, with no combined November–January return. |
| 5 · Seasonal story | done | Story unknown. |
| 5 · Chart | done | [Nifty and USDINR](charts/t5.png) by January start after December Brent fell at least 5%, both bases shown. |

## 6. Commodity rolls

| Item | Status | Evidence or limit |
|---|---|---|
| 6 · January 2008–26 calendars | partial | [38 windows](tables/t6_calendar.csv) checked against ten observed index dates and XNYS each January. Standard rules applied. Annual provider exceptions unverified. |
| 6 · December close → last pre-roll close | done | [266 dated legs](tables/t6_windows.csv), seven nearby futures × two calendars × 19 years, prices and session counts included. |
| 6 · Last pre-roll close → last roll close | done | [266 dated returns](tables/t6_windows.csv) on the stated calendars. Nearby futures differ from index contracts, particularly GSCI copper. |
| 6 · Prior-year price sign and size | done | [Individual December-to-December changes](tables/t6_windows.csv), [both legs by sign with ranges](tables/t6_splits.csv). |
| 6 · Target-weight change sign and size | partial | Consecutive [targets](tables/t6_weights.csv) for Jan 2026 BCOM only. No paired historical GSCI references. No imputation. |
| 6 · Published 2027 BCOM weights | partial | [All 25 constituents](tables/t6_weights.csv) total 100% within rounding in a dated public transcription. Bloomberg original outside allowlist. |
| 6 · Exact 2027 dates | partial | GSCI 8, 11–14 and BCOM 11–15 Jan projected from standard rules. No issuer calendar confirmation. |
| 6 · Pre-roll conditioning | done | [5/21-close moves, 50/200-day trends, 5/21-print 2y changes and relative realised vol](tables/t6_pre.csv) by contract and index. Jan 2021 WTI log vol unavailable. No CFTC TFF leveraged-fund category for these commodities. |
| 6 · Five nearest setups | done | [70 ranked rows](tables/t6_nearest.csv) with returns. Targets provisional through 24 Dec. |
| 6 · Comparable rates and medians | done | [All 19 Januaries beside every split](tables/t6_splits.csv) and [all same monthly dates](tables/t6_bases.csv). September 2014 BCOM clock incomplete. |
| 6 · Year turn and data check | done | [Year-turn components](tables/t6_turn.csv), [22–25 Dec check](tables/t6_tail.csv) including three named contract matches. |
| 6 · Seasonal mechanism | done | [Staged reset and rule source](tables/t6_notes.md). |
| 6 · Chart | done | [19 paired WTI windows](charts/t6.png). |

## 7. ISM manufacturing

| Item | Status | Evidence or limit |
|---|---|---|
| 7 · Actuals and consensus, 2007–26 | done | [240 monthly observations](tables/t7_calendar.csv), all with actuals and forecasts from ForexFactoryScraper. Historical edits cannot be ruled out. |
| 7 · Surprise groups | done | Actual minus consensus over prior expanding sample SD. 25 misses and 37 beats of at least one SD, 176 ordinary, first two unscored. [Group comparisons](tables/t7_groups.csv). |
| 7 · Early January | done | All [20 January dates](tables/t7_calendar.csv) fall on 2–5 Jan, inside 1–8 Jan. Five misses, one beat, 13 ordinary, one unscored. Story unknown. |
| 7 · Next release | done | [5 Jan 2027 at 10:00 NY](tables/t7_windows.md) via the dated ISM calendar quotation and a matching calendar entry. The original ISM page was outside the allowed set. The mirror also carries a 4 Jan duplicate. |
| 7 · First hour | partial | [10:00− → 11:00 NY](tables/t7_reactions.csv). US 10y 95, SPX 80, DXY 32 and no US 2y intraday tape. Only two January misses have 10y marks. |
| 7 · Just before release → same close | partial | [Matched paths](tables/t7_reactions.csv) for 10y 92, SPX 80 and DXY 32. No 2y. Missing 17:00 NY quotes remain blank. |
| 7 · Just before release → next close | partial | [Matched paths](tables/t7_reactions.csv) for 10y 89, SPX 80 and DXY 32. No 2y. Incomplete intervening closes invalidate the path. |
| 7 · Prior close → release and next close | done | [240 daily paths per market](tables/t7_reactions.csv). Daily and timed windows remain separate. |
| 7 · Ordinary releases and base rates | done | [Direction, signed median, median absolute move and n](tables/t7_windows.md) for each measured horizon, with ordinary and all releases within each scope. |
| 7 · Pre-event splits | done | [All four markets](tables/t7_splits.csv), 5/21 moves, 50/200 trends, 2y, relative vol and CFTC leveraged funds when published. [State values](tables/t7_states.csv). |
| 7 · Nearest five | done | [Five per asset](tables/t7_nearest.csv) in January and all months, with reactions. Provisional comparison to 24 Dec. |
| 7 · Year turn and 22–25 Dec | done | [Zero December leg for first-session releases](tables/t7_reactions.csv), [split lookbacks](tables/t7_turn.csv), [daily and intraday checks](tables/t7_check.csv). Last US close 24 Dec. |
| 7 · Chart | done | [10y moves on timed misses and all January dates](charts/t7.png) with ordinary and full-sample comparisons. |

## 8. FOMC minutes

| Item | Status | Evidence or limit |
|---|---|---|
| 8 · Every release, 2004–26 | done | [184 published dates](code/t8_calendar.csv) through 24 Dec. Bundled calls count once. No consensus or surprise score. |
| 8 · December 2026 release date | done | [Board calendar](https://www.federalreserve.gov/newsevents/2026-december.htm) confirms 30 Dec 14:00 NY. Scheduled row excluded from reactions. |
| 8 · Pre-14:00 → 15:00 NY | partial | [Exactly timed bars](tables/t8_releases.csv) for 10y 62, SPX 53, DXY 21. No 2y tape. No hourly bars straddling 14:00. |
| 8 · Pre-14:00 → same and next closes | partial | [Both horizons](tables/t8_windows.md) for SPX 53 and DXY 21. US10y has 62 to close and 56 to next close. Six next 17:00 marks missing. No 2y tape. |
| 8 · Prior close → release close | partial | [US 2y/10y each 182 and DXY/SPX each 183](tables/t8_groups.csv). Veterans Day 2004 for yields, 3 July 2024 shortened session for all. |
| 8 · Prior close → next close | partial | [US 2y/10y each 183 and DXY/SPX each 184](tables/t8_releases.csv). Bond holiday retained as missing. SPX starts at 13:00 on 3 July 2024. |
| 8 · Hiking cycles | done | [77 of 184 releases](code/t8_calendar.csv), last nonzero move through the underlying meeting positive, includes pauses. |
| 8 · 26 Dec–8 Jan and seasonal story | done | [21 releases](tables/t8_windows.md), one in December. Story unknown. |
| 8 · Dissenting meetings | done | [76 meetings with dissents](code/t8_calendar.csv). Meeting minutes for each, with separate statement check for May 2022. |
| 8 · Ordinary days and base rates | done | [Direction, signed and absolute medians, n](tables/t8_groups.csv) for all comparable minutes and other dates at each measured horizon. |
| 8 · Pre-event splits | done | [All four markets](tables/t8_splits.csv), 5/21 moves, 50/200 means, 2y, RV and CFTC leveraged funds since July 2010. Missing outcomes excluded per horizon. |
| 8 · Five closest prior setups | done | [20 dated matches](tables/t8_nearest.csv) with outcomes. Reference is 24 Dec, provisional for 30 Dec. |
| 8 · Year turn and 22–25 Dec | done | [Separate December and January legs](tables/t8_releases.csv). [Daily and intraday audit](tables/t8_check.csv), 24 Dec last US close. |
| 8 · Chart | done | [10y to D0 and +1](charts/t8.png), 21 year-turn releases with both base samples. |
