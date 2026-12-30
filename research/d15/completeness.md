# D15 · Coverage and source limits

**175 topic checks** · 103 done · 71 partial · 1 not done. A partial row identifies lost coverage or a material proxy. Unverified observations remain unknown. Counts cover the individual requests below and exclude the shared checks.

[Scan](stands_out.md) · [Shared receipts](common_sources.csv) · [Definitions and rebuild order](code/README.md) · [Offline checks](code/verify.py)

## Common checks

| Requirement | Status | Evidence or limit |
|---|---|---|
| File, scope and priority | done | [Brief](../../astra_tasks/D15_daily_2026-12-29.md) SHA-256 `c2e1c8c4e0fd895175de45fc13c9cdafaf8ee662086d574dedf2ad6fd8ae56b9`. Priority topics 1–3 comprise the first research commit. Changes confined to this folder. |
| Public sources, dates and observations | done | Dated public receipts and pinned repository inputs only. [Clocks and common sources](code/README.md). Missing data and calendars are listed per study. |
| 29 Dec 2026–29 Jan 2027 horizon | done | [Report](stands_out.md). Observations end by 28 Dec and pending states are provisional. |
| Historical scan only | done | No holdout, fit, multiplicity adjustment, trade direction or performance claim. THIN chance figures are descriptive independent-draw references where shown. |
| Event list integrity | done | The selection rules and coverage checks precede response joins. Limitations of individual rosters appear below. |
| C12 reuse | done | [Common functions](code/common.py). [Replication](code/check_priority.py) matches C12 on 3,755 positioning pairs and 750 Fed pre-event rate changes at both lookbacks. |
| Year-end legs of the pre-event moves | done | [Additional 5- and 21-session changes](pre_turns.csv) split at the last scheduled December close. Incomplete observations are marked. Topic-specific ledgers cover payrolls, Tokyo, growth, MAS and Spain. |
| Source, calendar and quote audit | partial | Each topic records the status of dated observations and surveys. Some current marks and first-release medians cannot be independently established. |
| Ranking, machine-readable results, candidates and figures | done | [Ranked scan](stands_out.md), [JSON](codex_research.json), [frozen questions](confirm_candidates.md), one figure for each section. |

## Individual requests

| Topic | Item | Status | Evidence or limit |
|---|---|---|---|
| 1 | Payroll roster, holes and C33 reconciliation | done | 239 releases with first prints checked. October 2025 absent. Reinstates the observed 3 April 2020 rise outside C33’s matched set. [Roster](t01_events.csv) |
| 1 | Actual less consensus, standardized on its own history | partial | ForexFactoryScraper for jobs, unemployment and pay. Expanding prior sample SD after 12 releases. Poll median and capture times unverified. |
| 1 | USDJPY and EURUSD first hour, hour end to close, first to next and second following close | done | 239 each, exact 08:30–09:30 endpoints and New York 17:00 closes. Separate day two. [Paths](t01_paths.csv) |
| 1 | Full give-back, including ties and losses outstanding at C0 | done | All five assets. Both signs at C0, C1 and C2. [Recovery](t01_recovery.csv) |
| 1 | Gold windows and independent daily check | partial | 207 primary first hours. [Clock diagnostics](t01_gold_clock.csv) and [all-spot sensitivity](t01_gold_alternate.csv) with 228 usable hours. Early clock inferred. Missing sessions retained. [GC check](t01_gold_check.csv) |
| 1 | TU and TY futures price windows | partial | 233 first hours each. May–October 2026 daily fallback. Some following closes missing, continuous-contract rolls possible. |
| 1 | ≥50k beats, ≥50k misses, ordinary and all releases, size and direction | done | Positive and negative counts, signed and absolute medians, n by window and split. [Tables](t01_splits.csv) |
| 1 | Unemployment, hourly pay, joint direction, Friday and other days | done | Simultaneous surprises, tie buckets and weekday in the same comparison tables. |
| 1 | USDJPY vs 200d, Japanese holiday ±3 sessions, Fed direction and hour-one size | done | JP weekdays around market holidays. Last scheduled Fed action. Signed first-hour buckets for USDJPY and each asset. |
| 1 | USDJPY drift in 2021–24 | done | All and other Fridays, with and without those years and matched first-hour sign. [Drift](t01_drift.csv) |
| 1 | Standard pre-event splits | partial | 5, 21, 50, 200, 2y, RV and released leveraged funds. No TFF gold. Cash-session settlement proxies for derivative states. Unknown gaps retained. |
| 1 | Nearest five by state | done | [Five per asset and scenario](t01_nearest.csv) from provisional [28 December states](t01_targets.csv), no future price information in distance. |
| 1 | 22–28 December gaps, FX dating and series ends | done | [Audit](t01_audit.csv). Futures daily blanks on 28 December filled with intraday window marks. FX bar ends in New York. |
| 1 | Year-turn split | done | No post-payroll path crosses 31 December. [Cross-year pre-event price moves](t01_year_turn.csv) split at the final scheduled close. |
| 1 | Chart and dated sources | done | [Chart](charts/t01_payrolls.png), [source ledger](t01_sources.csv) and [methods](t01_payrolls.md). |
| 2 | Calendar coverage and gap audit | done | All 37 turns enumerated from 1990. Exact agreement with Japan JGB dates through Nov 2026. |
| 2 | Last Tokyo close to first open, returns and intraday excursions | partial | 24 complete turns. No 1990–98 Tokyo tape. Three later turns fail a close check. Separate H.10 noon supplement. |
| 2 | 31 Dec split | done | Both legs for each complete turn, last NY session through 31 Dec with four dated early closes. |
| 2 | Reopening through two following sessions | partial | D0, +1, +2 on 24 comparable turns. Separate available legs in t02_cases.csv. |
| 2 | Matched same-length ordinary windows | done | 735 distinct year, weekday and length matches for the complete turns. |
| 2 | Golden Week and September comparison | partial | 39 and 35 observed breaks with intraday paths, same controls and splits. No early tape. |
| 2 | Three-month high | partial | 63 Tokyo closes required. 13 turns have complete lookbacks, previous NY independently reported. |
| 2 | Implied volatility | partial | Two pre-close published monthly indications within five days. Thin, 28 Dec unknown. |
| 2 | Realised volatility | partial | Tokyo RV20 / prior 252 median and NY sensitivity. Missing local closes limit full histories. |
| 2 | JPY CFTC leveraged positions | partial | 15 sample turns with reports available by the prior US date. |
| 2 | Same-year intervention level within 1% | partial | Official execution levels unavailable. Same NY session high proxy, retrospective dates. |
| 2 | Every yen purchase on or within three sessions of holidays | partial | All 45 MoF days and 14 qualifying dates. Apr 1991–Sep 2026 published, later monthly zero through 26 Nov. |
| 2 | January range breaks | partial | 23 paths through month-end. Both, either and furthest side vs matched windows. |
| 2 | C12 pre-state, conditional counts and reactions | partial | 5/21 changes, 50/200 means, local and US 2y, RV and TFF. Missing windows excluded explicitly. |
| 2 | Nearest five and ensuing paths | done | Provisional 28 Dec 17:00 JST. JGB 2y missing on target day, distance uses remaining blocks. |
| 2 | 22–28 Dec data check and timestamps | done | t02_marks.csv distinguishes Tokyo 25 Dec print from NY holiday. US and Tokyo FX through 28 Dec. |
| 2 | Base rates, thin cases and odds | done | Matched windows or all known states alongside conditional figures. Dates and simple counts in t02_thin.csv. |
| 2 | Seasonal mechanism | done | RBA February 2019 on closure liquidity. Other seasonal directions unknown. |
| 2 | Chart and tables | done | t02_tables.md and charts/t02_tokyo.png. Individual dates, outcomes and nearest in CSV. |
| 3 | 28 Dec VIX/MOVE and prior close | partial | VIX 15.43 after 14.82. MOVE 88.688 after 82.73 from Yahoo, with a conflicting instrument name. Historical overlaps support identity. Independent latest ICE quote unavailable. |
| 3 | Eligible dates, missing stretches, one observation per episode | done | 1990–2026 NYSE audit before outcomes. Ten clear sessions per rule. [Inventory](t03_inventory.csv) and [dates](t03_dates.csv). |
| 3 | Separate 1d and 5d MOVE jumps with 63-close VIX low | done | 20 and 46 starts. Prior-session VIX low reported separately. |
| 3 | VIX, MOVE and S&P at D0, +1, +2, +5 and +10 | done | [Summary](t03_summary.csv) and [dates and paths](t03_paths.csv) in index points or equity returns. |
| 3 | Which volatility index reverses | done | [First to reverse](t03_first.csv) and [terminal combinations](t03_joint.csv). |
| 3 | USDJPY realised volatility | done | 20-return annualised RV, NY 17:00 from 1999, all gaps retained. |
| 3 | US high-yield spread | partial | Historical response from 1996. 28 Dec unknown. Two FRED archives end 24 Dec. |
| 3 | Nikkei and KOSPI reactions | done | Native +5 and +10 closes. Asia D0 precedes the US signal. No interpolated anchor. |
| 3 | S&P, DXY, US 10y vs 50-day means | done | Each side in [regimes](t03_regimes.csv), with same-state controls. |
| 3 | 2s10s and 10y above/below 5% | done | Sign of 10y less 2y and threshold of 5%. Zero late simultaneous cases above 5% for quiet +5. |
| 3 | Holiday weeks and year-turn legs | done | Short NYSE weeks apart. [Turns](t03_turns.csv) and [three-session calendar](t03_season.csv). Seasonal story unknown. |
| 3 | Layer comparison and post-2015 counts | done | Full, 1990–2015 and 2016 onward, with layer-specific bases. |
| 3 | C32 13/15 comparison | done | Recounted C32 ledger. Same size statistic at t → +5 and approximate publication delay +2 → +7. |
| 3 | Pre-event week/month, 50/200, US 2y, RV, available leveraged nets | done | [Full splits](t03_pre.csv) through preceding close, including both sides and split counts. |
| 3 | Nearest five | done | [Five for each of seven assets and three joint rules](t03_nearest.csv), with dated +5/+10 changes. |
| 3 | Ordinary rates, sizes and small samples | done | All-date controls and THIN dates with descriptive chance tails in detail tables. |
| 3 | 22–28 Dec gaps, dates, FX dating | done | [Availability](t03_availability.csv). Nikkei and KOSPI filled with dated marks. HY gap retained. No Yahoo FX daily bars. |
| 3 | Chart | done | [S&P movement](charts/t03_volatility.png), signal close to fifth close, year turns separate. |
| 3 | Calendar mechanism | done | Story unknown. [Separate calendar counts](t03_season.csv) avoid attributing December moves to the MOVE signal. |
| 3 | Which market the linked assets followed | done | [Opposite subsequent signs](t03_links.csv) and [common dated windows](t03_link_dates.csv) for USDJPY realised volatility, HY, Nikkei and KOSPI. |
| 4 | Activity universe, missing stretches, ≥4 reports and ≥3 misses in five sessions | partial | [Audit](t04_release_audit.csv) and [roster](t04_clusters.csv). FF from 2007. No 2004–06 panel. One headline per report, 622 disjoint windows. |
| 4 | Consensus and 28 December evidence | partial | [TV snapshots](t04_december.csv) show goods −148B before and −147.2B after. Dallas and inventory surveys absent. Forecast medians unverified. |
| 4 | Six-week calendar, >60% hike, none priced, delivery | partial | C12 and Jan–Feb ZQ. [Episodes](t04_episodes.csv) with two pricing cutoffs. 125/622 prior quotes usable. [Sensitivity](t04_sensitivity.csv) includes month-end distortion and larger moves. |
| 4 | Repricing, release date, following close and last pre-meeting close | partial | [Policy](t04_policy.csv) and [daily strip](t04_pricing.csv). Historical prices are daily. Fixed Jan contracts available for December 2026. |
| 4 | 2y, DXY and S&P to C0 and C1, daily and intraday | partial | [Paths](t04_paths.csv). No cash 2y intraday, TU price separately. DXY intraday history from 2018 with gaps. No cash S&P before open. |
| 4 | Payrolls, CPI, ISM removing a hike | partial | [Dates](t04_news.csv). 6, 6 and 10 mostly priced cases for jobs, CPI and services ISM. Zero manufacturing ISM matches. |
| 4 | Ordinary dates, no hike, all dates and full pre-state splits | done | [Direction, size and n](t04_splits.csv) on observed windows, with missing states separate. |
| 4 | Nearest five | done | [Five by pool and market](t04_nearest.csv) against [28 December states](t04_targets.csv). |
| 4 | Year turn and 22–28 December blanks | done | [Split paths](t04_year_turn.csv), [split releases](t04_year_counts.csv), [audit](t04_audit.csv). January decision pending. |
| 4 | Chart, sources and methods | done | [Chart](charts/t04_fed.png), [receipts](t04_sources.csv) and [notes](t04_growth.md). |
| 4 | Pre-event direction, means, yield, volatility and leveraged positioning | done | [Conditional samples](t04_splits.csv) with [dated state values](t04_paths.csv) and missing cells. |
| 4 | Live hike pricing and December data quality | partial | [December audit](t04_december.csv) separates the earlier forecast from later calendar revisions. The 28 Dec spread implies 21.24 bp under a binary-equivalent convention. |
| 5 | Goods event search, completeness and date freeze | done | [Year audit](t05_audit.csv), frozen date hashes. Missing months and duplicate months identified. |
| 5 | Advance goods surprise vs consensus, prior z | partial | 127 archived forecasts out of 133 goods entries from July 2015. Survey provenance uncertain. 28 Dec separate provisional comparator. |
| 5 | Next GDPNow update and latest dated level | partial | [119 same-target matches](t05_goods.csv). Latest verified 23 Dec +0.776%. No later estimate confirmed. |
| 5 | One-point cuts and close → next | done | [38 cuts](t05_cuts.csv), 2y, 10y and DXY prior → event → following close. Rounded threshold also shown. |
| 5 | Intraday and ordinary releases | partial | [TU/TY proxies, TNX and DXY](t05_intraday.csv) for goods. Hourly brackets start early. Model times unknown, daily fallback. |
| 5 | Official first GDP surprise | done | [All 48 first prints](t05_first_gdp.csv), own prior history. 22 affected completed quarters, Q4 2026 pending. |
| 5 | Same-quarter inventory reversal | done | [Offsets](t05_inventory.csv) at final model and first BEA print. Four completed advance cases with both cuts ≥1 pp. |
| 5 | Pre-event 5/21, 50/200, US2, RV, leveraged positioning | done | [Counts on both sides](t05_pre.csv) for all three assets at both daily horizons. |
| 5 | Nearest five | done | [Dated matches and outcomes](t05_nearest.csv) to 24 Dec state for model cuts, goods misses and z ≤ −1. |
| 5 | Bases and THIN | done | [Ordinary direction, median and small-group chance](t05_summary.csv), inventory table separately. |
| 5 | 22–28 Dec and year turns | done | [Marks](t05_availability.csv), [bar clocks](t05_tape_check.csv), [market](t05_market_turns.csv) and [model](t05_model_turns.csv) legs. |
| 5 | Chart | done | [Goods surprise to model change](charts/t05_gdpnow.png). |
| 6 | Dated Asian and Latin American remarks, 1997–2026 | partial | Two direct reports. BIS annual files and selected national and wire corpora leave large executive and press gaps. |
| 6 | Five local-language searches and construction | done | Indonesian, Korean, Turkish, Spanish and Portuguese. Archive spans, keywords, negatives and frozen ledger in t06_tables.md. |
| 6 | Record or decade low within three sessions | partial | Exact decade with complete grid coverage and ±3 reference dates. Shorter-history records and intraday lows missed. |
| 6 | 28 Dec Indonesia verification | partial | ECB 18,448 and indicative hourly 18,458. Exact 18,457 and speaker unknown. |
| 6 | D0, +1, +2 table and +20 background | done | Prior fix to report and each subsequent horizon, endpoints in t06_cases.csv. |
| 6 | Rate rise in seven days | done | No rise across covered cases. Holidays checked separately. |
| 6 | Reserve sales and either policy action | partial | Mexico auction confirmed. Other outcomes unknown. No verified neither cell. |
| 6 | Heads of state, PM, ministers and governors apart | partial | Both firm attributions are ministers. One conditional governor and one tentative president separate. No qualifying PM. |
| 6 | Pre-event split | done | t06_splits.csv has dates and unknown cells, CFTC MXN where available. |
| 6 | Five nearest setups | partial | Two direct reports. All five broader candidates ranked separately from five IDR settings. |
| 6 | Comparable dates and chance | done | Country and low timing matched, overlapping base dates. See t06_baselines.csv. |
| 6 | Chart | done | Prior reference to D0, +1, +2 and +20 against matched medians. |
| 6 | 22–28 Dec and year-end paths | partial | [Dated fixes](t06_marks.csv) through the 28th. Policy levels stop on the 21st. No retained reaction crosses New Year. |
| 7 | 1995–2026 annual screen and missing periods | partial | All 352 December anchors screened. 301/341 prior years classified. Earlier fixes and VND gaps block 40. Current year provisional. |
| 7 | 15 fresh one-year highs and finish within 1% | done | Daily strict 252-session highs and trailing 12 calendar months. Frozen t07_screen.csv. |
| 7 | PHP 36 record closes in 2026 | partial | 41 on unrounded reference fixes since continuous history starts in 1999, 38 rounded to cents. Press log unavailable. |
| 7 | All eleven pairs individually | done | Each reported separately including MYR and THB zero qualifying years in classified sample. |
| 7 | First 5 and 20 January sessions | done | 21 day-five and 19 day-twenty paths. Jan 1999 had 19 dates. Extra 1 Feb outcomes separately. |
| 7 | Same screen at other month-ends and all-date bases | done | Identical state and horizon, counts, medians and chance in t07_comparison.csv. |
| 7 | Next central bank meeting | partial | 14/21 directions after [checking](t07_policy_check.csv) the original 10/21. Several early meetings and Vietnam unavailable. Effective rate context apart. |
| 7 | Prior state split | done | t07_splits.csv reports counts by country and horizon, with TFF BRL and MXN where covered. |
| 7 | Five nearest settings | done | Five earlier qualifying Decembers and five same-country non-December controls per current pair. |
| 7 | Seasonal mechanism | done | Sato 7 Dec 2015 on regulation and year-end liquidity, causal link uncertain. |
| 7 | Chart and THIN cases | done | Three dated PHP and IDR paths with matched medians, frequency, chance and alternative clock. |
| 7 | End dates, December blanks and dating | done | [Seven-day marks](t07_marks.csv) and [full spans](t07_coverage.csv). December 2026 remains open. |
| 7 | Split paths at year-end | done | December start equals the final December close. [Endpoint ledger](t07_months.csv) separates legs for November controls reaching January. |
| 8 | State issuer event search, date freeze and missing periods | partial | [130-row list](t08_events.csv) and [audit](t08_audit.csv). Broad ownership register ends June 2021. 2022–25 gap. |
| 8 | Baoshang, Yongcheng, Huarong | done | Named [chronology](t08.md). Baoshang was private per RBA, treated separately. Huarong April halt proxy. |
| 8 | 28 Dec Guangdong case | partial | Zhuhai Huafa freeze report 11:23 Beijing from Eastmoney. Nikkei match unconfirmed. |
| 8 | 1y AAA corporate yield and spread | partial | ChinaBond from Jan 2020. [Dated paths](t08_paths.csv). |
| 8 | 1y AA+ | not done | No verified series. AA shown separately. |
| 8 | Government yields 10y and 30y | partial | 10y from 2015, 30y from May 2016 through 28 Dec. |
| 8 | Seven-day repo | partial | FR007 fixing through 22 Dec, subsequent dates unknown. DR007 changes separately. |
| 8 | USDCNH, HSCEI, copper | done | [Marks](t08_availability.csv). NY17 FX, local index and HG=F with roll caveat. |
| 8 | D0, +1, +2 and +20 background | done | [All horizons](t08_summary.csv) except missing, censored or [split turns](t08_turns.csv). |
| 8 | PBoC timing and government bond rally | partial | [Operations](market_liquidity.csv) on 58/130 within 20 calendar days. [Yield timing](t08_timing.csv). Report lags are upper bounds. |
| 8 | July 2025 comparison and state increment | done | Last lower 22 Jul 2025. [17-month lows](t08_low_summary.csv) both standalone and coincident. |
| 8 | Week/month, 50/200, US2, RV, TFF splits | partial | [Counts](t08_pre.csv). Missing copper states. No matching leveraged TFF dates. |
| 8 | Nearest five | partial | [Five per measure](t08_nearest.csv), reduced copper state, stale 22 Dec repo target. |
| 8 | Ordinary controls and small samples | done | Direction, size, state controls, THIN dates and chance tails. |
| 8 | Chart | done | [Initial and repeat events](charts/t08_china.png). |
| 8 | Year-end legs and December audit | partial | [Split paths](t08_turns.csv) and [each market date](t08_availability.csv). FR007 is blank on four sessions. |
| 9 | All MAS statements since 2011, off-cycle and stance checks | done | [41 dates](t09_roster.csv) matched to the local archive. The latest 34 also match C47. Three off-cycle changes included. |
| 9 | Verify two-year high and 22–28 Dec marks | done | [Audit](t09_audit.csv). SGS 2.08% last matched 20 May 2025. Primary prices run through 28 December, historical BIS check ends 21 December. |
| 9 | 20-session SGS, SG minus US and basket signals by decision | done | [Sign counts](t09_direction.csv), [joint cases](t09_joint.csv) and [US clocks](t09_spread_dates.csv), with and without 2022 in [notes](t09_mas.md). Proxy weights differ from confidential MAS basket. |
| 9 | D0, +1, +2 USDSGD, SGD proxy and two-year by policy action | done | [41 complete paths each](t09_events.csv). Both cumulative and separate daily returns, [bases](t09_tables.csv). |
| 9 | Exact statement date from MAS | partial | MAS calendar mirrored on 28 Dec says no later than 29 January, no fixed date or time. [Sources](t09_sources.csv). |
| 9 | Published policy surveys | partial | [Press references](t09_news.csv). Business Times cites hold calls. No January survey median or vote count verified. |
| 9 | Pre-event price, trend, US yield, volatility and positioning | partial | [C12 splits](t09_splits.csv). Two NY 200-day states and four RV states unknown, full separate ECB comparison. No direct Singapore CFTC TFF contract found. |
| 9 | Nearest five with follow-through | done | [Five per asset](t09_nearest.csv) versus [28 December](t09_current.csv), including separate NY and ECB USDSGD. |
| 9 | Base rates | done | [All actions, policy changes and alternative conventions](t09_direction.csv). |
| 9 | Year turn | done | [December and January legs](t09_turn.csv) for each crossing. |
| 9 | Chart | done | [Twenty-session SGS and US yield moves against decisions](charts/t09_mas.png). |
| 10 | Full date search, first, solo and any-news screens | partial | [Audit](t10_roster_audit.csv). No Spanish flash poll in 2007–April 2011. 187 polls through November 2026. French prelims from 2016, state clocks from 2023. |
| 10 | Actual minus consensus, standardization and upcoming clock | partial | [Events](t10_events.csv). Expanding prior SD after 12 surveys. [28 Dec forecasts](t10_upcoming.csv) agree on 3.7%. Panel medians unverified. German import prices flagged. |
| 10 | EURUSD, first 30 and 60 minutes, close and daily follow-up | done | [Prices](t10_paths.csv), 187/187 C0 and first hours. C1 and C2 blank across missing 2 January 2017. |
| 10 | German 2y and 10y futures prices | partial | Across 62 solo dates, 7/14/14 Schatz and 31/38/35 Bund at 30/60/close. [Direct tapes](t10_tapes.csv) with daily fallback where observed, CFD separate. |
| 10 | Surprise size, ordinary direction and size, holidays | done | [Reaction tables](t10_reactions.csv), raw and standardized, inline, holiday vs regular, [matched controls](t10_matched.csv). |
| 10 | Did the first move survive German CPI | partial | [Endpoint tests](t10_survival.csv) require a later clock within two sessions. 24 EURUSD, 10 Schatz and 10 Bund solo one-hour comparisons. Missing dates and later German releases excluded. |
| 10 | Standard pre-event splits | partial | [Tables](t10_splits.csv). Actual futures histories with gaps and separate inverse Bundesbank curve states. EUR TFF. No German contract TFF. |
| 10 | Nearest five | partial | [Five per market and pool](t10_nearest.csv) against [28 December](t10_targets.csv). German futures use curve proxies for distance. |
| 10 | 22–28 December gaps and year-turn split | partial | [Audit](t10_audit.csv). German futures current marks missing. [Split paths](t10_year_turn.csv), [pre-state legs](t10_preturn.csv), [year-end control](t10_turn.csv). |
| 10 | Chart, holiday story and sources | done | [Chart](charts/t10_spain.png), story unknown, [methods](t10_spain.md), [receipts](t10_sources.csv). |
| 10 | Separate holiday dates and unconditional calendar base | done | [Calendar controls](t10_calendar_base.csv) and [dated December, January and missing legs](t10_turn.csv). |
| 10 | Seasonal mechanism | done | Story unknown. The annual comparison has overlapping CPI and calendar observations. |
| 11 | 1975–2026 session list and audit | done | [624 historical months and one scheduled](t11_ny_months.csv), [frozen asset dates](t11_dates.csv), [exclusions](t11_calendar_audit.csv). |
| 11 | S&P 500 and US 10y | done | Full interval on NYSE and Treasury grids. |
| 11 | Nikkei | partial | Early JPX weekday proxy, [gaps](t11_gaps.csv), January first US day THIN. |
| 11 | KOSPI | partial | KRX since May 1995, six unresolved closes. |
| 11 | HSCEI | partial | July 1993 onward, two unresolved closes. |
| 11 | DXY and USDJPY | partial | Early DXY and later USDJPY gaps. US noon FX switched to NY17 in 2006. |
| 11 | Brent and gold | partial | Brent from 1987 and gold from 1979, futures substitutions. |
| 11 | One and five sessions through January end | done | [Scored Jan windows](t11_summary.csv), US and native clocks. |
| 11 | One and five sessions to December end | done | [Complete years](t11_january.csv) through 2025. 2026 partial separately. |
| 11 | All other months, drift, sign and size | done | [Every month](t11_months.csv), [opening direction](t11_sides.csv), [scorecard](t11_scorecard.csv). |
| 11 | Turn split | done | [Two legs](t11_turns.csv) and [statistics](t11_turn_summary.csv) for extended other-month comparison. |
| 11 | TFF and C12 conditional counts | partial | [Splits](t11_pre.csv) include week, month, 50/200, vol, US 2y. Five matching TFF markets, shorter histories. |
| 11 | Five nearest setups | done | [Five per asset, clock and day](t11_nearest.csv) using provisional 28 Dec state. |
| 11 | Base rates and THIN | done | All-month references, drift and illustrative chance with dates. |
| 11 | Seasonal mechanism | partial | Story unknown. |
| 11 | Series end and blank check | done | [22–28 Dec](t11_availability.csv) with 28 Dec marks for all nine. |
| 11 | Chart | done | [Nine assets and four windows](charts/t11_january.png). |
| 12 | 1260H removals and court relief since 2021 | partial | 21 historical names plus CXMT. Five list versions and eleven notices, December cases via press. Missing official timestamps. |
| 12 | Entity List | partial | Five October–December CSL snapshots and two supplementary change archives. Arrow China month only. No verified dated removal in this subset. |
| 12 | Investment ban | partial | Xiaomi and Luokung court reports and a 68-name Treasury snapshot. Incomplete orders and change history. |
| 12 | List every case, search and gaps | partial | [Ledger](t12_ledger.csv) and [unresolved names](t12_unresolved.csv) frozen before reactions. Incomplete for unreported actions and early Commerce history. |
| 12 | Issuers D0, +1, +2 | done | All 14 identifiable primary listings among 23 historical names, two secondary lines and separate affiliate proxies. |
| 12 | CXMT 28 Dec | partial | 688825.SS pre-event and all peers as of 28 Dec. First available report 23:33 UTC. No post-event closes available. |
| 12 | Korean, Japanese, Taiwanese and US rivals D0, +1, +2 | partial | 53 distinct direct rival observations with prices plus 26 adjacent. Vivotek history absent. No close Japanese DRAM equivalent. |
| 12 | HSTECH and KOSPI D0, +1, +2 | done | Both complete for all eight historical announcement groups. |
| 12 | How many returned and how soon | partial | One confirmed same-day return, Hesai. Other cases censored and the programmes differ. |
| 12 | Prior states and matched bases | done | [Splits](t12_splits.csv) include unknowns. No verified security-specific leveraged TFF contract. |
| 12 | Five nearest prior settings | partial | [Five each](t12_nearest.csv) for CXMT, both indexes and covered peers. Both Taiwan targets lack three state blocks. |
| 12 | All-date comparisons, dates and rough chance | done | Same listed lines and separate date baskets with domestic-index controls at each horizon. |
| 12 | 22–28 Dec blanks and series ends | done | [Audit](t12_marks.csv) and [end dates](t12_securities.csv). No return spans a missing quote. |
| 12 | Chart | done | All 14 historical primary issuers with exact first close and cumulative D0 through +2. |
| 12 | Concentration by date and market | done | [Issuer baskets](t12_dates.csv) net of home index, [rival baskets](t12_peer_dates.csv) and [individual paths](t12_reactions.csv). |

## Sources wanted

- **Common history.** Direct FRED DGS2 and DGS10 CSV requests returned HTTP 503. The Treasury par archive and the Fed’s H.15 package supply independent dated observations. An initial JPY=X 729-day request returned HTTP 429. See the [hourly source receipt](common_sources.csv) and the independently archived daily and minute bars. No Yahoo FX daily date was used in the shared series.
- **1 · Payrolls.** Direct Dukascopy gold minutes returned HTTP 429. Verified contemporaneous survey medians, documented early gold timestamps, complete Treasury futures minutes and daily roll histories are missing. [Sources](t01_payrolls.md).
- **2 · Tokyo.** A continuous, verified USDJPY implied volatility series and 1990–98 Tokyo intraday bars are missing. Cboe JYVIX returned HTTP 403, Yahoo HTTP 404, and FRED IV queries and a Dukascopy hourly probe HTTP 503. [Coverage](t02_tables.md).
- **3 · VIX and MOVE.** Direct HY history and one 7 Dec MOVE snapshot returned HTTP 503. Cboe VIX returned a redirect. Independent ICE confirmation of 28 Dec MOVE and the 28 Dec HY spread are still missing. [Source checks](t03.md).
- **4 · Growth and hike pricing.** The daily BIS WS_CBPOL and FRED DFEDTAR requests returned HTTP 503. The independent BIS bulk file is usable for policy levels. Deferred ZQ strips to cover the full six weeks, cash 2y intraday, and first-published surveys before 2007 or for Dallas and inventories are missing. [Pricing limits](t04_growth.md).
- **5 · GDPNow.** FRED GDPNOW and a second mirror returned HTTP 503. The Atlanta Fed domain was outside the available sources. One early TradingView request failed. We need timed updates after 23 Dec, survey medians and longer intraday coverage. [Release evidence](t05.md).
- **6 · Officials.** The Indonesian speaker and statement, daily reserve sales and full executive and press archives remain unverified. Seven supplementary Mexican transcripts returned HTTP 503. [Failed URLs](t06_sources.csv) and [search](t06_tables.md).
- **7 · Year-end highs.** We lack the Philippine domestic record log, full early spot and VND history, some Taiwan outcomes, the Vietnam calendar, and other early and recent meeting records. The 2023 supplementary Investing calendar was unavailable. Four archived CBRT summaries failed with HTTP 503 in August 2008, May 2015, March 2016 and October 2021. [Calendar and pricing limits](t07_tables.md).
- **8 · Chinese credit.** We lack the Nikkei Asia text, a complete state borrower register after June 2021, AA+ yields, a full daily OMO file and FR007 after 22 Dec. Nikkei Asia, GDELT, ChinaMoney and GitHub searches for OMO and AA+ data returned HTTP 403, an 18 Oct archive and one OANDA USDCNH request HTTP 503. [Issuer and quote audit](t08.md).
- **9 · Singapore.** Direct MAS advance-release calendar, policy statements and Survey of Professional Forecasters were outside the available sources. The dated schedule mirror gives a deadline only. The precise January announcement date and a verified policy poll are outstanding. [Calendar and press coverage](t09_mas.md).
- **10 · Spain.** Eurex product 34678 returned HTTP 403. Still needed are 2007–early 2011 Spanish survey history, full French and German release calendars and directly time-stamped German contracts with consistent roll and settlement fields. [Sources and clocks](t10_spain.md).
- **11 · First sessions.** FRED GOLDAMGBD228NLBM and GOLDPMGBD228NLBM returned HTTP 503, an RBA G11 history request HTTP 404. Stooq returned a challenge instead of XAUUSD prices. Direct LBMA PM returned HTTP 403. Earlier gold and Brent histories and pre-launch coverage for Asian indices are absent. [Source dates](t11_availability.csv).
- **12 · US lists.** Complete Commerce, Treasury, Pentagon and court change histories were unavailable from the permitted hosts. Exact signed notices and timestamps for CXMT and Novogene, resolution of the Arrow China case and Luokung trading after 18 Dec remain outstanding. Vivotek 3454.TW returned HTTP 404 at Yahoo and the [Taiwan exchange](https://www.twse.com.tw/exchangeReport/STOCK_DAY?response=json&date=20250101&stockNo=3454) returned HTTP 403. [Search scope and unresolved records](t12_tables.md).
