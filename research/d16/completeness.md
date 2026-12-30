# D16 • coverage by request

**203 checks** · 122 done · 76 partial · 5 not done. A completed calculation can have few cases. A missing source, proxy, shortened interval or incomplete list is marked where it affects the request. See the [common method](code/README.md) and [findings](stands_out.md).

| Topic | Requested item | Status | Evidence or reason |
|---:|---|---|---|
| 1 | Monthly roster, ordering and missing stretches | done | [203/203 reference months](details/t01_coverage.csv) Jan 2010–Nov 2026 checked before scoring. Private flash excluded, six surveyed private-first months removed. |
| 1 | Forecast verification, NBS and private actual less own forecast | partial | [Pre-close calendar](details/t01_future.csv) confirms 49.5 and 51.1, competing NBS forecasts 49.3 and 49.4. [ForexFactoryScraper](details/t01_events.csv) lacks 33 early private forecasts. Survey medians and cutoffs unknown. |
| 1 | Standardize by own past errors, hit rate by size, modal comparison | done | [Errors and SD](details/t01_events.csv) use prior 36 months, minimum 12. [Sign hits](details/t01_hit.csv) compare sample mode, local mode and all comparable pairs. |
| 1 | New orders | partial | [116/136 initial](details/t01_hit.csv), [127/136 after archive reconciliation](details/t01_components.md). Level vs 50. No component survey. Retrospective and issue-day sources distinguished. |
| 1 | New export orders | partial | [105/136 initial](details/t01_hit.csv), [127/136 reconciled](details/t01_component_hits.csv). Nine months still missing, including Dec 2020–Mar 2021. No component survey. |
| 1 | Weekend, pre-holiday and year-turn months | done | [Calendar splits](details/t01_hit.csv) use Shanghai sessions. [Seven turn pairs](details/t01.md#year-end-pairs) with dates, fixed-margin chance and [split returns](details/t01_turn.csv). |
| 1 | Both releases, agreement and disagreement, +30, +60 and close, AUDUSD and USDCNH | partial | [Minute results](details/t01.md#intraday-reactions) use exact available marks. Missing minutes, closed venues and late CNH start are explicit. NBS overlaps flagged. |
| 1 | Both releases, agreement and disagreement, +30, +60 and close, copper and HSCEI | partial | [CFD reactions](details/t01_reactions.csv) with H-shares only from Nov 2020. [Short direct Yahoo checks](details/t01_yahoo_check.csv) include cash HSCEI and HG futures. |
| 1 | Daily fallback and close audit | done | [D0, next and reopen](details/t01_marks.csv) separate. [Dec 22–29](details/t01_closes.csv) all expected marks, [earlier gaps](details/t01_blanks.csv) retained. Yahoo hourly FX dated by 17:00 New York close. |
| 1 | C12 pre-state and positioning | done | [Counts and reactions](details/t01_splits.csv) for 5d, 21d, 50/200 means, 2y moves and RV. TFF leveraged funds available for AUD, no direct CNH, HSCEI or copper TFF series identified. |
| 1 | Nearest five | done | [Five per release and asset](details/t01_nearest.csv) against 29 Dec state, within 136 price-independent sign pairs. Missing reactions retained. |
| 1 | Ordinary release and all-date direction and magnitude | done | [Tables](details/t01_reactions.csv) show raw up, signed and absolute median, aligned frequency and median. Ordinary below 0.5σ, separate all-date baseline. |
| 1 | Chart | done | [NBS vs majority](charts/t01.svg) with denominators and time rule. |
| 2 | Release list and missing stretches before outcomes | done | [240 monthly pairs](details/t02_events.csv) across Jan 2007–Dec 2026. Separate June 2014 correction and August 2015 early release leave 238 comparable days. |
| 2 | Headline and prices paid against consensus, own historical scale | done | ForexFactoryScraper from Jan 2007. Actual minus forecast divided by own prior expanding SD after 12 prints. Publisher survey composition unverified. |
| 2 | Employment surprise and coverage | partial | [113 forecasts](details/t02_calendar.csv) from Dec 2013 via C58, Investing and TradingView. Missing forecasts stay unknown. Same scaling rule. |
| 2 | Jan release time and forecast cross-check | done | [Four dated calendars](details/t02_future.csv), 5 Jan 23:00 Singapore. Duplicate 4 Jan TradingView slot and model risk documented. |
| 2 | Both opposing pairs, TU and TY 30 / 60 minutes | partial | [232 / 238](details/t02_moves.csv) for each. Six hourly-only events in May–Oct 2026. |
| 2 | TU and TY to same and next closes | done | All 238 both horizons. 15:00 NY except the 3 Jul 2007 14:00 short session, checked against SIFMA. |
| 2 | DXY 30 / 60 minutes, same and next closes | partial | 14 / 33 / 33 / 33 actual index marks, 238 daily pairs. [DX proxy](details/t02.md) separate. |
| 2 | USDJPY 30 / 60 minutes, same and next closes | done | 238 at each horizon using OANDA M1, verified C58 M5 and 17:00 NY closes. |
| 2 | ES 30 / 60 minutes, same and next closes | partial | 27 / 108 / 108 / 108 intraday, 238 daily pairs. [Clock checks](details/t02_es_clock.csv) on unrelated dates. |
| 2 | Gold 30 / 60 minutes, same and next closes | partial | 113 / 115 / 115 / 115, spot from May 2017 then GC. GC daily 238 pairs. Early M1 unavailable. |
| 2 | Which part bonds followed and raising-year contrasts | done | [Votes](details/t02_bond_votes.csv) for both tenors, both directions, employment agreement, larger standardised part and specified raising years. |
| 2 | How much remained after 30 minutes | done | [Same-tape 10:30 to close](details/t02_remaining.csv) for each observed pair. No interpolation on hourly-only days. |
| 2 | Pre-event week, month, 50d, 200d, 2y, RV and leveraged funds | done | [C12 state splits](details/t02_state.csv), n and missing buckets per observed horizon. No gold leveraged-funds TFF series. |
| 2 | Five nearest past setups | done | [Five per market](details/t02_nearest.csv) per direction and combined using 29 Dec provisional state. Future eve is unknown. |
| 2 | Ordinary and all-release base rates, size and direction | done | [Tables](details/t02.md) include all, ordinary and same-side comparators. Flat marks stay in direction denominators. |
| 2 | Last-week closes, dates, FX alignment and year splits | done | [Audit](details/t02_audit.csv) and [turns](details/t02_turn.csv). Prior-close anchors and momentum split at final Dec close. Dated Yahoo 16:00 NY hour ends at 17:00. |
| 2 | Chart | done | [Futures and gold](charts/t02_ism.png) from 10:00− to 30m, 60m, same and following close. |
| 3 | Calendar completeness before reactions | done | [168/168 headline release months](details/t03_events.csv), Jan 2013–Dec 2026. Frozen before matching prices. First eight lack a paired core forecast. |
| 3 | Euro headline and core actual less consensus | partial | C45 ForexFactoryScraper and nine XAU archive supplements give 160 joint forecasts. Original survey panel and poll cutoff uncertain. |
| 3 | Standardization | done | Own expanding prior SD, minimum 12. Headline 168 scaled, core 148. Early signs retained separately. |
| 3 | Both disagreements, both same-way and in-lines | done | [All combinations](details/t03_reactions.csv) with direction, signed median and median absolute move. Four headline misses/core beats, three reverse. |
| 3 | Prior DE, FR and ES surprises using C45 | partial | [130 timely triples](details/t03_tables.md) including 64 French monthly substitutes. Annual-only results separate. 30/160 unknown. |
| 3 | Spain 30 Dec at INE and January calendar | partial | [Pre/post FXStreet](details/t03_calendar.csv) distinguishes national 3.5 vs 3.7 from HICP 3.4 vs 3.9. INE outside allowlist. Excluded post-cutoff data from scan. |
| 3 | Schatz futures +30, +60, close, next | partial | [26, 53, 53, 48](details/t03_tables.md) exact intraday starts. Separate Carver daily marks. |
| 3 | Bund futures +30, +60, close, next | partial | [33, 60, 57, 46](details/t03_tables.md) exact intraday starts. Daily and CFD rows separate. |
| 3 | Euribor futures +30, +60, close, next | partial | [Deferred contract](details/t03_windows.csv) gives 0, 125, 119, 104. Dec 2026 outright quoted minutes give 6, 6, 6, 5 separately. |
| 3 | EUR/USD +30, +60, close, next | done | OANDA 160/160 paired observations in each window. New York 17:00. |
| 3 | BTP−Bund +30 and +60 | partial | No cash intraday tape. [Relative-price proxy](details/t03_tables.md) from 12 and 38 common futures windows, without yield conversion. |
| 3 | BTP−Bund close and next | partial | TWEB bid yield spread, 57 and 55 observations through Apr 2026. |
| 3 | Ordinary and all comparable releases | done | [All windows](details/t03_tables.md) show ordinary double in-lines and unconditional paired observations. Counts include flat prices. |
| 3 | C12 returns, trends, 2y yield and RV splits | partial | [Counts and missing buckets](details/t03_splits.csv) for each covered horizon. Incomplete futures history and rate clocks. |
| 3 | Leveraged funds | done | C12 release-gated CME EUR 099741. No direct matching TFF series identified for European rates. |
| 3 | Five nearest | partial | [Four sets of five](details/t03_nearest.csv), 29 Dec New York close and ECB fix against each clock’s own history. European rates marks stale, actual 5 Jan state unknown. |
| 3 | 22–29 Dec blank closes, dates and year turn | done | [Audit](details/t03_endpoints.csv) retains blanks. FX via dated NY bars and separate ECB fix. No release reaction spans 31 Dec. |
| 3 | Chart and thin-case audit | done | [Seven dates](charts/t03.png), [exact random draws](details/t03_joint.csv) and later US events. |
| 4 | Monthly release list, gaps and dates | done | [239 reports](details/t04_roster.csv) with three simultaneous fields, October 2025 absent. Both intervals above 38 days checked against C21 before joining outcomes. |
| 4 | First-release actuals, forecasts and past standardisation | done | Three series of actual less ForexFactoryScraper forecast, expanding SD with 12 prior observations. C21 first vintage fixes 8 May 2020. Forecast panel median status unverified. |
| 4 | 8 Jan release time and forecast check | partial | [Four dated calendars](details/t04_future.csv) agree on 13:30 UTC. Two blank, two 42k apart on payrolls. No verified median. |
| 4 | Payrolls × unemployment × earnings table | done | [All 18 non-tie payroll cells](details/t04_matrix.md), two exact payroll ties separate in [joint counts](details/t04_joint.csv). |
| 4 | Two-year cash yield at 30 and 60 minutes | not done | No reliable public cash intraday history. TU reported separately in price units. |
| 4 | Two-year yield through release and next close | done | [239 dated par yield paths](details/t04_paths.csv) from prior mark, including next-day increments. |
| 4 | DXY, USDJPY, ES and gold at 30 and 60 minutes | partial | DXY 13/12, USDJPY 239/239, ES 26/26, gold 110/207 observed. DX and S&P CFD separately labelled. |
| 4 | DXY, USDJPY, ES and gold at release close and next close | partial | [Separate daily and intraday columns](details/t04_matrix.md). Holidays and missing closes reduce coverage. Subsequent prices never replace a missing intermediate close. |
| 4 | Which number wins by last Fed hike, hold or cut | done | [Component conflicts](details/t04_comparison.csv) and [Fed cells](details/t04_joint.csv). Decision strictly before release. ES sign is descriptive. |
| 4 | Print after a negative month, first revision, November verification | done | [37 dated cases](details/t04_negative.csv) and [237 adjacent-month controls](details/t04_revision_summary.csv). November −6k confirmed by C21 and FF. January unknown. |
| 4 | Pre-event moves, averages, rates, volatility and positioning | done | [C12 state tables](details/t04_state.csv) include same-state benchmarks, missing states, native leveraged-fund signs and rates. Gold has no TFF contract. |
| 4 | Nearest five with outcomes | done | [Five per asset and scenario](details/t04_nearest.csv) relative to [29 Dec](details/t04_targets.csv). Separate exact-hour neighbours where possible. |
| 4 | Ordinary direction, size, all-release bases and thin cases | done | Joint and comparison files report ups, downs, medians, absolute medians and base counts. Dated thin cells and arithmetic chance references included. |
| 4 | Close audit and year-turn split | done | [22–29 Dec](details/t04_audit.csv) for state series. [Prior windows](details/t04_year_turn.csv) split at the last December session. No event return crosses New Year. |
| 4 | Chart | done | [TU from pre-print to four endpoints](charts/t04_jobs.png). |
| 5 | 29 Dec HY, trailing rank and VIX | done | [Daily levels](details/t05_recent.csv) and [dated inputs](details/t05_sources.csv). HY 3.51% on 29 Dec from the following day's observation file. 3.52% belongs to 28 Dec. |
| 5 | One case per 1997–2026 episode and pre-test gaps | partial | [Annual audit](details/t05_years.csv), [missing dates](details/t05_missing.csv) and [frozen starts](details/t05_cases.csv). 1997–99 supply the history. Twenty clear sessions required. Two blank HY days, three additional indeterminate ranks. Both bounded and complete-window results. |
| 5 | Spread and VIX at +5, +10 and +20 | done | [Signal-close changes](details/t05_tables.md#all-years) include n and all-date bases at each horizon. [D0, +1 and +2](details/t05_tables.md#at-the-signal) separate. |
| 5 | Which side closes the gap | done | [Paired direction and threshold exits](details/t05_gap.csv) vs all eligible closes and all joint dates. |
| 5 | Small caps and banks vs credit or shares | done | [Russell 2000 and KBW Bank votes](details/t05_linked.csv). One +20 BKX window unavailable because of the 9 Nov 2015 blank. |
| 5 | USDJPY and AUDJPY vs credit or shares | done | [Linked votes](details/t05_linked.csv) and [FX clocks](details/t05.md#clocks-and-controls). AUDJPY constructed from matched USD legs before Oct 2026. |
| 5 | Treasury 10y vs credit or shares | done | [Votes](details/t05_linked.csv) and [yield changes](details/t05_layers.csv). Exact NYSE horizons with a Treasury quote required. |
| 5 | S&P, DXY and 10y above or below 50-day means | done | [Both regime signs and five-way intersections](details/t05_tables.md#regime-on-the-joint-closing-date). |
| 5 | 2s10s and Fed raising or not | done | [Regime cuts](details/t05_layers.csv) and [decisions](details/t05_policy.csv). Last decision and last nonzero change shown separately. |
| 5 | 28 Dec VVIX low and separate one-year-low layer | partial | [Check and dates](details/t05.md#what-changed-this-december) confirm the low since 9 Jul 2024. [Standalone and joint layers](details/t05_tables.md). VVIX begins 2007 and lacks nine historical closes. |
| 5 | Layer-by-layer odds and after 2015 | done | [Same windows and comparisons from 2016](details/t05_tables.md#after-2015). Two joint starts, no mature joint plus VVIX start since 2015. |
| 5 | Pre-event weekly and monthly move, 50/200, realised vol, 2y and CFTC | done | [Prior marks](details/t05_pre.csv), [counts and outcomes](details/t05_state.csv). TFF from 2010 where available. AUD proxy, no direct HY OAS, BKX or VVIX series. |
| 5 | Nearest five past setups | done | [Per-market C12 neighbours and outcomes](details/t05_nearest.csv). Five for each core market. Only one earlier joint plus VVIX case, [dated path](details/t05_paths.csv). |
| 5 | All-date direction and size bases, thin cases | done | [Base rates, medians and illustrative binomial tails](details/t05_layers.csv) and [dated outcomes](details/t05_paths.csv). |
| 5 | Year-end splits | done | [Legs and matched offsets](details/t05_turn.csv) at final December close. Future legs blank. |
| 5 | 22–29 Dec blanks and series endpoints | done | [Daily audit](details/t05_audit.csv) covers all marks and release-gated weekly observations. |
| 5 | Chart | done | [Five-session frequencies and dated Russell results](charts/t05_credit.png). |
| 6 | Annual calendar and missing stretches, 2010–27 | done | [36 rows](details/t06_calendar.csv). D12 first ten index sessions checked against XNYS, all historical years present. |
| 6 | 2027 dates and roll sources | partial | [BD5–9 vs BD6–10](details/t06_notes.md). Two public rule sets disagree for Bloomberg. Issuer notices unavailable. |
| 6 | BCOM annual drift and targets by constituent | partial | [Annual inventory](details/t06_annual.csv), 2025–27 targets. 2026 nearby approximation, 2027 delivery repricing, earlier annual pairs missing. |
| 6 | GSCI annual drift and production weights | partial | 2025–27 quantities, 2026–27 references, only 2026–27 reset pairs. No reference-to-reference flow shortcut. |
| 6 | Forced size / OI each January | partial | [20 US futures OIs each year](details/t06_oi.csv). [Farm counterfactual and observed CIT changes](details/t06_farms.csv) fill context only. No old mandate series. |
| 6 | January 2027 buys, sells and uncertainty | partial | [27 lots, 20 OI ranks](details/t06_rank.csv). Activity, asset mix, pure weights and earlier snapshot. Unknown actual tracker capital and seven overseas OIs. |
| 6 | Lead 10, roll 5, lag 10 and year-end split | partial | [20 nearby markets, 17 years, both clocks](details/t06_windows.csv). Two missing historical leads per clock in the nearby panel. 2027 pending. |
| 6 | Relative to sector | partial | Equal weight of other covered members, require every price. Incomplete basket and historical membership. |
| 6 | Relative to next contract | partial | [12 paired curves](details/t06_coverage.csv) from the carry archive. Eight other nearby markets lack second prices. |
| 6 | Does flow precede the roll? | partial | [Lead-start farm proxy and retrospective CIT](details/t06_comparisons.csv). Actual old mandated quantities unavailable. |
| 6 | Standard pre-event split | done | [Price, trend, early US 2y and volatility](details/t06_splits.csv). Commodity CIT and managed money are separate from TFF leveraged funds. |
| 6 | Five nearest states and outcomes | done | [200 matches](details/t06_nearest.csv) for 20 nearby markets × two clocks. Provisional 29 Dec states. |
| 6 | Comparable base rates | done | All eligible markets and same-asset January comparisons by clock and horizon. |
| 6 | 22–29 Dec blanks and final dates | done | [Day-level checks](details/t06_audit.csv), weekly reports and LME closure in [notes](details/t06_notes.md). |
| 6 | Seasonal mechanism | done | Linked schedules and change in tracked lots in notes. |
| 6 | Chart | done | [Ten selected OI ranks and scenarios](charts/t06.png), with both clocks. |
| 7 | January 1998–2027 and gaps before testing | done | [349 monthly starts and 29 Labor Day starts](details/t07_calendar.csv). Every Treasury session from 1997 checked against H.15. January 2027 pending. |
| 7 | 10y Treasury, final December close to January sessions 5 and 10 | done | [All 29 observed years](details/t07_tables.md#january-by-year). Next endpoints 8 and 15 Jan 2027. |
| 7 | 30y Treasury, same windows | partial | [Observed and proxy estimates](details/t07_tables.md#direction-and-size). Official 20y plus extrapolation factor for Jan 2003–06, also H.15 backfill and observed-only. |
| 7 | 5s30s, same windows | partial | [30y less 5y](details/t07_paths.csv), including separate H.15 sensitivity for the suspended 30y period. |
| 7 | 10y and 30y swap spreads, sessions 5 and 10 | partial | [26 January pairs each](details/t07_comparison.csv). Public 10y/30y swaps begin July 2000. LIBOR and SOFR also shown separately. Closing times differ. |
| 7 | US investment-grade spreads, sessions 5 and 10 | partial | [Eight ICE IG OAS Januaries and 28 each for Moody’s Aaa and Baa less 10y](details/t07_tables.md#direction-and-size). No bridging the 2019–23 OAS gap or blank 31 Dec 2021 Moody’s marks. |
| 7 | Other months and September after Labor Day | done | [Matched Treasury sessions 5 and 10](details/t07_tables.md#direction-and-size) and [exact dates](details/t07_calendar.csv). The two September clocks can overlap. |
| 7 | First full January week heaviest for US IG supply | partial | [Dated wire evidence](details/t07_press.csv) includes $88bn week to date in January 2026. No consistent weekly primary tape to verify the general ranking. |
| 7 | Record forecast years and public estimates separately | not done | [Archive search](details/t07.md#supply-search) found no eligible like-for-like pre-January forecast. All forecast labels unknown. Realised records excluded. |
| 7 | January 2027 dated public forecasts | partial | [15 Dec outlook](details/t07.md#january-2027) expects a busy first fortnight. Only full-year dollar estimates found. No verified January aggregate. |
| 7 | 10y above vs below 50-session mean | done | [Sign and joint cuts](details/t07_tables.md#payrolls-and-starting-trend) and [29 Dec provisional state](details/t07_current.csv). |
| 7 | US jobs during the week | done | [Actual release dates](details/t07_calendar.csv). Both by fifth session and first fully open Monday–Friday. 8 Jan 2027 scheduled. |
| 7 | Pre-state week, month, moving averages, volatility, 2y and CFTC | done | [Prior states](details/t07_pre.csv) and [S5/S10 cells](details/t07_state.csv). Rate-leg positioning proxies and limited legacy swap reports identified. |
| 7 | Nearest five setups | partial | [Provisional 29 Dec Treasury matches and all legs](details/t07_nearest.csv). Current credit and swap marks incomplete. [Last observable same-market entries](details/t07_last_complete_peers.csv) separate. |
| 7 | All-date hit and median bases | done | [Counts, flats, sizes and illustrative tails](details/t07_comparison.csv). Comparable all-month benchmarks within each filter. |
| 7 | Year-end split and pending horizons | done | [Turn ledger](details/t07_turn.csv). Zero sessions to the turn, then the fifth and tenth bond closes. |
| 7 | 22–29 Dec blanks and each end date | done | [All dates and endpoints](details/t07_audit.csv), [missing stretches](details/t07_gaps.csv). Current spread gaps remain unknown. |
| 7 | Mechanism and chart | done | [BIS on issuer hedging](https://www.bis.org/publications/uneasy-calm-awaiting-lift-off) and [benchmark chart](charts/t07_swaps.png). |
| 8 | Complete turn roster from April 2018 | done | [105 dates](details/t08_calendar.csv), 104 complete through November, December pending. Reconciled SOFR, Treasury bill and SIFMA clocks before matching. |
| 8 | Verify 28 Dec SOFR less IORB | done | [4.22% vs 4.15%](details/t08_daily.csv), 28 Dec effective, published 29 Dec. 29 Dec fixing withheld. |
| 8 | Last-day spread and peak by month, quarter, year | done | [D0 and final five](details/t08_turns.csv), separate December and quarter ex December plus pooled quarters. IOER before 29 Jul 2021. |
| 8 | Sessions to D−10 level | done | [First at or below, first exact and within 1bp](details/t08_turns.csv), zero if attained on D0. Two unresolved at-or-below waits explicitly censored. |
| 8 | Standing facility | partial | All 65 closing dates since launch, total overnight repo awards as proxy. Exact operational breakdown absent. |
| 8 | Bill yields | done | Direct 4- and 13-week Treasury coupon-equivalent quotes, D−10, D−1, D0 and next two. |
| 8 | 1m JPY and EUR basis | not done | No reliable one-month daily series on allowed hosts. |
| 8 | 3m JPY and EUR basis | partial | [DTCC Public Price Dissemination monthly aggregates](details/t08_basis.csv), Oct 2024–Nov 2026. No daily turn comparison. |
| 8 | EURUSD and USDJPY spot | partial | [New York D0, +1 and +2](details/t08_tables.md) for all completed turns. One lead in each NY series is missing in Dec 2022. Both 29 Dec 2026 closes available. ECB fixing separate. |
| 8 | Above +5bp a week before | done | [Calendar week, five sessions, published alternatives, D−3](details/t08_compare.csv). No prior December on either week definition. |
| 8 | Did reserves rise within a month? | done | Wednesday balances, Reserve Bank credit, TGA and securities. November 2026 endpoint not yet observed. Distinguish stock movements from policy intent. |
| 8 | Current reserves and bill stock | done | [H.4.1](details/t08_weekly.csv) through 23 Dec and [MSPD Table 1](details/t08_outstanding.csv) through 30 Nov, independently corroborated vintage. |
| 8 | Standard pre-event setup | done | [State and year-end legs](details/t08_state.csv). Published gap, rate and spot splits, SR1 futures as context and FX TFF by release. |
| 8 | Five nearest | done | [All-turn and December matches](details/t08_nearest.csv). Five on each of seven series for both samples, including separate 29 Dec NY and ECB euro marks. |
| 8 | Base comparisons, exact horizons and year split | done | [Each turn and each market](details/t08_tables.md). D0 and post legs meet at December close. Multi-year waits apportioned by year. |
| 8 | 22–29 Dec audit | done | [20+ series and publication checks](details/t08_audit.csv). Unavailable marks retained. |
| 8 | Seasonal mechanism | done | [BIS reporting-date and collateral discussion](details/t08_notes.md). |
| 8 | Chart | done | [December vs qualifying turns](charts/t08.png), D−10 to D0, +1, +2, recovery. |
| 9 | Check 2010–26 roster before returns | done | [119 country-years](details/t09_grid.csv), [search and frozen hash](details/t09_notes.md#scope-and-source-trail). Missing programmes are explicit. |
| 9 | Korea 29 Dec 2026 date, gross, net and long share | done | [Two ministry documents and reconciliation](details/t09_notes.md#what-the-two-korean-releases-actually-say). Prior-plan net comparator differs by ₩1tn. |
| 9 | Korean historical announcements | partial | [Two dated plans](details/t09_korea.csv) and one earlier budget only. |
| 9 | Japanese announcements | done | [17 initial MOF plans](details/t09_japan.csv) for FY2011–27 with FY2010 lag. Two delayed to January. |
| 9 | Indian announcements | partial | [17 budget speeches](details/t09_india.csv). Eleven programme figures, incomplete interim coverage. |
| 9 | Indonesian announcements | partial | [One annual proposal and eight contextual reports](details/t09_roster.csv). No verified 2027 announcement date. |
| 9 | German announcements | partial | [Eight annual reports](details/t09_roster.csv) plus two component or uncertain records. |
| 9 | Italian announcements | partial | [Two components](details/t09_roster.csv). No complete annual plan verified. |
| 9 | UK announcements | partial | [Six annual reports](details/t09_roster.csv) plus four contextual dates. |
| 9 | Net supply vs prior year | partial | [Original plans](details/t09_roster.csv) for Korea, Japan and parts of India. Japanese proxy excludes refunding bonds. |
| 9 | Long-end share vs prior year | partial | [Matched definitions](details/t09_notes.md) for Japan and the latest Korea pair. Other annual denominators or tenor allocations missing. |
| 9 | Net and long share vs survey consensus | not done | [Search notes](details/t09_notes.md#scope-and-source-trail). No identified survey median. Gross dealer estimates kept separate. |
| 9 | 3y and 10y D0, +1 and +2 | partial | [39, 38, 38 annual marks per tenor](details/t09_windows.csv). Indonesia missing, India partial, Korean 2027 plan after close. |
| 9 | 30y and 10s30s D0, +1 and +2 | partial | [36, 35, 35 annual marks each](details/t09_windows.csv). UK 30y starts in 2016. |
| 9 | January background and turn legs | partial | [Tables](details/t09_tables.md) and [turn splits](details/t09_turns.csv). Current January endpoints unavailable, other missing marks excluded. |
| 9 | Ten-session run-up, flattening on a share cut and persistence to January | partial | [All five matched Japanese cuts](details/t09_notes.md#japanese-plans) plus Korea run-up only. No other matched share cuts. |
| 9 | C12 pre-event splits including local 2y | partial | [Split counts](details/t09_summary.csv). Local coverage varies. No matching CFTC leveraged-funds series identified. |
| 9 | Five nearest prior states and outcomes | partial | [Domestic and pooled](details/t09_nearest.csv). One domestic Korean precedent. No annual anchor with prices for Italy or Indonesia. |
| 9 | Matched ordinary bases | done | [Same country, tenor and window](details/t09_summary.csv) for every estimable split. |
| 9 | Series ends, 22–29 Dec blanks and sources | done | [Audit](details/t09_audit.csv), [coverage](details/t09_coverage.csv), [receipts](details/t09_sources.csv). No bridging gaps. |
| 9 | Chart | done | [Five share cuts](charts/t09.png) with dated legs. |
| 10 | Every official share-buying notice and request since 2015 | partial | [51 records](details/t10_dates.csv), including 32 national statements. Issuer and local coverage incomplete, especially 2016–18. No inference from turnover or ownership changes. |
| 10 | 2015 rescue, Huijin October 2023, February 2024, China Reform and Chengtong, April 2025 | done | [Actor, date, evidence and time quality](details/t10_dates.csv). Date-only reports use conservative anchors with separate same-day sensitivity. |
| 10 | SASAC 29 December 2026 and timing | partial | [Two post-close reports](details/t10.md) show a conditional mechanism. No independent original full Q&A or unconditional amount. |
| 10 | Search and gaps before outcomes | done | [CCTV and press inventory](details/t10_coverage.csv), [2,716 CLS daily files](details/t10_wire_coverage.csv), D13 and targeted Reuters. |
| 10 | CSI 300, SSE 50 and CSI 1000 at D0, +1 and +2 | done | [21 historical D0s](details/t10_windows.csv) from last close to first eligible close and next two. Current D0 pending. |
| 10 | HSCEI and USDCNH at D0, +1 and +2 | done | [Venue windows](details/t10_tables.md), HK cash close and NY 17. CNH has a current D0. |
| 10 | 10y CGB at D0, +1 and +2 | partial | [MOF daily 10y curve](details/t10.md#prices-windows-and-checks) through all historical windows. Actual fixing clock unavailable, assumed 17:00 Beijing. |
| 10 | +20 background and year-turn legs | done | [Not caused by the event](details/t10_tables.md). [Two legs](details/t10_turn.csv) on event and comparison windows crossing 31 December. |
| 10 | ≥10% falls, near a high, current status | done | [Two price histories](details/t10_peak.csv) show −22.68%. [17 prior falls, 4 middle, zero within 2% of high](details/t10_tables.md). |
| 10 | Large state firms versus small caps | done | [ETF ratios](details/t10_tables.md) for 510270 and 510060 vs CSI 1000, plus SSE 50 size proxy. Tracking and sector mix remain. |
| 10 | C12 pre-event state and n per split | done | [All splits](details/t10_stats.csv), [target](details/t10_target.csv). No direct TFF leveraged-funds contracts identified. |
| 10 | Five nearest setups | done | [Five by market and overlay](details/t10_nearest.csv), with subsequent paths. |
| 10 | All-day bases, thin dates and chance | done | [Per-horizon and state bases](details/t10_stats.csv) with counts, medians, THIN dates and indicative binomial tails. |
| 10 | 22–29 December audit and end dates | done | [No scheduled blank](details/t10_audit.csv). [End dates and gaps](details/t10_histories.csv). [18 December ETF hourly fills](details/t10_verification.csv). |
| 10 | Chart | done | [CSI 300 direction by volatility](charts/t10.png). |
| 11 | Check the complete 2005–26 auction list before returns | done | [264-month grid](details/t11_calendar.csv), [478 sales](details/t11_auctions.csv) frozen by hash. January 2005 and 2010 have no regular 30y in the early sparse MOF history. |
| 11 | January 2027 MOF dates | done | [MOF calendar and both 28 Dec notices](details/t11_notes.md). 5 Jan 10y and 7 Jan 30y. Future outcomes pending. |
| 11 | Cover | done | Competitive bids over competitive accepted, all 264 ten-year and 214 thirty-year auctions. |
| 11 | Tail | partial | Price and yield tails on 264/264 and 205/214. MOF omits the average on nine early 30y sales, including January 2006 and 2007. [All precede the April 2007 switch](details/t11_notes.md#roster-frozen-before-price-matching). |
| 11 | Own-tenor yields in five pre-sale sessions, D0, +1, +2 | done | [D−6→D−1, three daily increments and two cumulative changes](details/t11_windows.csv). All 478 auctions, Tokyo closes. |
| 11 | JGB futures over the same windows | partial | All January windows use dated 10y JGB futures around both tenors. Vendor clock unverified. Some other-month rolls, 98 missing dates and no marks after 1 May 2026. |
| 11 | USD/JPY same five pre-sale sessions | partial | [FX ledger](details/t11_windows.csv). NY 17:00. At least one pre-sale leg unknown on 6 Jan 2005 and 5 Jan 2017. |
| 11 | USD/JPY D0, +1, +2 | done | All 478. OANDA next-close dates and Yahoo 16:00 NY hourly starts. FX grid differs from Tokyo. |
| 11 | Year-end split | done | [Matched December and January legs](details/t11_turn_comps.csv) and [state changes](details/t11_state_turns.csv), using last local close on or before 31 Dec. No cross-year total. |
| 11 | Other months and base rates | done | [January, February–December, all same-tenor sales](details/t11_tables.md). Every summary includes all-sample values and observed counts. |
| 11 | High-yield split | done | [D−1 at 756-session high and any such high in last five](details/t11_summary.csv). December through 25th below October peaks. |
| 11 | BoJ rise within two months | done | [Decision dates and BIS effective-date cross-check](details/t11_boj.csv). All post-hike cases listed. One qualifying January per tenor. |
| 11 | Pre-event price, trend, 2y, volatility and positioning | done | [C12 splits](details/t11_summary.csv). Separate unknown groups, local 2y, CFTC JPY only where public at the time. No corresponding JGB TFF used. |
| 11 | Nearest five setups and outcomes | partial | [January and all months](details/t11_nearest.csv) from 25 Dec yields and 29 Dec FX. Futures responses shown on matched dates, current futures state missing. |
| 11 | 22–29 Dec audit and latest state | partial | [Day-by-day grid](details/t11_audit.csv). FX through 29 Dec. MOF 28–29 Dec and late-December futures missing. [Independent quotes](details/t11_crosscheck.csv) on both dates have a material level difference on overlap. No splice. |
| 11 | January mechanism | done | Story unknown. [Cover and tails](details/t11_notes.md) describe bidding conditions without identifying flows. |
| 11 | Chart | done | [Every post-hike auction](charts/t11.png), D−1 to D0 and D−1 to D+2, both tenors and bases. |
| 12 | Verify the December date, amount and record at HKMA | partial | [29 December reports](details/t12_reports.csv) support HK$35.3bn overnight on 28 December. [HKMA balance](details/t12_snapshot.csv) rose and reversed by HK$35.308bn. Direct gross loan and record unavailable. |
| 12 | Every day above HK$5bn from 2005 | partial | [Four actual daily entries](details/t12_hk.csv) through 26 November 2025, two more by report. [268 scheduled days outside the daily file](details/t12_hk_coverage.csv). |
| 12 | Cause for each draw | partial | [Case notes](details/t12.md) distinguish reported bank delay from calendar and IPO coincidences. No identified peg operation. Two unresolved. |
| 12 | Pre-test roster, gaps and every selected date | done | [Monthly news audit](details/t12_wire_coverage.csv), event register hashes, [all 6 HK and 13 foreign cases](details/t12_tables.md). |
| 12 | Overnight HIBOR D0, +1 and +2 | partial | [Five complete](details/t12_paths.csv), isolated 28 December fixing. [HKMA daily quote](details/t12_snapshot.csv) kept separate. |
| 12 | One-month HIBOR D0, +1 and +2 | done | [Dated levels and changes](details/t12_tables.md). 1m through 29 December, latest +2 pending. |
| 12 | Three-month HIBOR D0, +1 and +2 | partial | [Through 30 November](details/t12_histories.csv), five completed cases. December unavailable. |
| 12 | HIBOR minus SOFR at D0, +1 and +2 | partial | [Known and matched SOFR dates](details/t12_sofr.csv) for all tenors, gaps for holidays, late fixings and as yet unpublished observations. |
| 12 | USDHKD D0, +1 and +2 | done | [NY 17 dates and levels](details/t12_paths.csv). Latest +2 outside cutoff. |
| 12 | USDHKD 1y forward points | not done | [Sources wanted](details/t12.md#sources-wanted). No dated observed outright or points series recovered. |
| 12 | Five-session background and year split | partial | [Available markets](details/t12_tables.md) label +5 not caused by the event. [Both legs](details/t12_turn.csv) for 31 December crossings. Same missing series as above. |
| 12 | Bank of New York 1985 and DBS 2023 | done | [Fed and Singapore parliamentary records](details/t12.md#other-payment-interruptions) distinguish wholesale clearing from retail outage. Timing caveats stated. |
| 12 | Other failures, prices and persistence past one day | partial | [All 13 comparisons](details/t12_tables.md#operational-comparisons), including four report-date anchors. Unknown first-failure times and Japan 2y proxy. |
| 12 | C12 pre-event state, n per split | partial | [Splits and controls](details/t12_stats.csv), [state fields](details/t12_paths.csv). Prior overnight and 3m marks missing in December. TFF only for covered currencies. |
| 12 | Nearest five setups and subsequent changes | partial | [Five for 1m, its spreads and spot](details/t12_ranking.csv). No reliable 3m or overnight target. Fewer than five comparable foreign cases per market. |
| 12 | Base rates, THIN dates and chance | done | [Eligible all-day direction and median, continuation variants, dates and binomial tails](details/t12_stats.csv). |
| 12 | December 22–29 blanks and latest dates | done | [Daily audit](details/t12_audit.csv), [snapshot checks](details/t12_snapshot.csv), [series ends](details/t12_histories.csv). |
| 12 | Chart | done | [Initial and subsequent 1m fixing changes](charts/t12.png). |

## Sources wanted

- **China PMI** · Named survey medians before each release, complete dated order components and polls, longer direct HG and HSCEI minute histories. [Source notes](details/t01.md#sources-wanted).
- **US ISM** · Employment surveys before December 2013 and missing subsequent months, survey composition, exchange-verified clocks and longer direct cash DXY, ES and metal tapes. [Details](details/t02.md).
- **Euro inflation** · Spain’s INE is outside the permitted hosts. Named historic polls, complete early core and country data, current Eurex and Euribor contracts, and matched intraday cash BTP and Bund yields. [Details](details/t03_notes.md#sources-wanted).
- **US jobs** · Two-year cash ticks and longer cash DXY, ES and gold histories. Four early gold source archives returned 404. [Clocks and source limitations](details/t04_notes.md#sources-wanted).
- **Credit and volatility** · FRED and ALFRED returned 503, Cboe 403. Point-in-time HY vintages, missing spread and VVIX closes and early cross histories remain open. [Alternatives and gaps](details/t05.md#sources-wanted).
- **Commodities** · Issuer calendars, annual pre-2025 target and production files, ICE Europe and LME OI, full historical delivery curves and tracker capital. [Source gaps and expired Yahoo contracts](details/t06_notes.md#sources-wanted).
- **January corporate issuance** · Comparable pre-January US IG syndicate estimates and weekly primary prints, full OAS vintages and early swap marks. SIFMA and BLS returned 403, direct FRED 503. [Forecast search](details/t07.md#sources-wanted).
- **Dollar funding** · Daily 1m and 3m JPY and EUR cross-currency basis, facility-specific repo totals and missing 26 Dec 2022 spot closes. NY Fed and Fiscal Data original hosts excluded. [Evidence and publication clocks](details/t08_notes.md#sources-wanted).
- **Sovereign plans** · Dated historical funding remits, original timestamps and surveys, especially Korea, Italy, Indonesia, India, Germany and the UK. BoE ZIP downloads returned 403. [Other gaps](details/t09_notes.md#sources-wanted).
- **China equity purchases** · Complete timestamped agency, issuer and local disclosures, particularly 2015–18. Dated mainland bond fix times and a matched SOE portfolio. [Gaps](details/t10.md#sources-wanted).
- **JGBs** · Pre-April 2007 competitive bid distributions, official 28–29 Dec cash marks and continuous current OSE settlements. [Specific sources](details/t11_notes.md).
- **Hong Kong** · Direct HKMA gross drawings after 26 Nov 2025 and the incident statement, current HKAB overnight and three-month fixings, and observed USDHKD one-year forward points. [Search and missing cases](details/t12.md#sources-wanted).
