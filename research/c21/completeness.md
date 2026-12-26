# C21 · Coverage against the request

**Five releases tested. No approved lean.** A partial row identifies a missing vintage, incomplete history or limited proxy. A blank in a data file never stands for a zero. The NFIB compensation-plans component is the principal missing series.

## Reports and inputs

| Requested item | Status | Evidence and limit |
|---|---|---|
| Payrolls 70k, prior −6k | Done | [TV row 4382](tables/calendar.csv) and 25 December calendar agree. |
| Unemployment 4.1%, prior 4.0% | Done | [TV row 4385](tables/calendar.csv). |
| AHE m/m 0.3%, prior 0.2% | Done | [TV row 4377](tables/calendar.csv). |
| Friday 8 January BLS time | Done | [UTC, NY and SGT](tables/calendar.csv), 13:30 UTC and 21:30 SGT. |
| ADP 40k, prior 76k | Done | [TV row 4304](tables/calendar.csv), Wednesday 6 January 21:15 SGT. |
| JOLTS 7.75m, prior 7.74m | Done | [TV row 4290](tables/calendar.csv), November period. 7.739m before rounding. Tuesday 5 January 23:00 SGT. |
| Payrolls, initial claims in survey week and surprise | Done | [Weekly tape](tables/weekly_claims.csv) and [component test](tables/components.csv), 203 matched initial observations. |
| Payrolls, continuing claims in survey week and surprise | Partial | 203 earlier values, 172 dated survey-week errors. [ALFRED and calendar comparisons](tables/weekly_claims.csv) retain absent polls. |
| Payrolls, monthly ADP | Done | [201 earlier pairs](tables/adp_pairs.csv), separate frozen rule and news term. Two missing pairs excluded. |
| Payrolls, weekly ADP | Partial | [Weekly first releases](tables/weekly_adp.csv) cover 14 matched payroll dates. No long or legacy history. |
| Payrolls, ISM manufacturing employment | Partial | [143 earlier readings](tables/components.csv), [source clocks](tables/ism_employment.csv). [190 earlier clocks, 47 without verified components, 13 too late](tables/ism_timing.csv). |
| Payrolls, ISM services employment only when earlier | Done | [All 135 earlier clocks](tables/ism_timing.csv) have readings, including [63 original wire headings](data/wire_employment.csv). [Placeholders](tables/ism_placeholders.csv) excluded unless original value recovered. |
| Payrolls, Conference Board jobs differential | Partial | [Fed figure](data/retrospective_surveys.csv) through Feb 2018. Test of level and change over 98/97 months, archived later. No first-vintage operational input. |
| Payrolls, NFIB hiring | Partial | [128 matched SBOIHIRE and 65 uncertain layout observations](tables/retrospective_pairs.csv). Later snapshots, no first-vintage operational input. |
| Payrolls, Challenger | Done | Signed y/y announced cuts, 203 dated earlier observations, [employment inputs](tables/components.csv). |
| Payrolls, regional employment | Partial | First-vintage NY, Philadelphia and Dallas services and manufacturing. Richmond and KC fail first-vintage coverage. [First/revised comparison](tables/vintage_pairs.csv). |
| Payrolls, strikes in survey week | Partial | [71 pre-release Cornell snapshots](data/strike_vintages.csv), including current. Exposure and duration flags, missing end dates and uncertain paid status. |
| Payrolls, weather in survey week | Partial | [202 survey weeks](data/external_events.csv) with dated FEMA declaration coverage. This misses ordinary weather, unreported events and the current week. |
| Payrolls, government layoffs in survey week | Partial | [139 dates with state claims comments](tables/disruption_dates.csv). Public-sector mentions proxy layoffs. [41 survey weeks with later-vintage former federal employee claims](tables/federal_comparison.csv) supply a separate check. No complete headcount or current coverage. Simultaneous government payrolls are outcome only. |
| U3, exact prior and rounding in isolation | Done | [First-vintage ratios and both distances](tables/prior_vintages.csv), [rounding alone](tables/grades.csv), [flat and rising polls](tables/conditional_cases.csv). Inputs rounded to published thousands. |
| U3, continuing claims | Partial | [Levels, changes, errors and revisions](tables/components.csv). Poll gaps remain. |
| U3, Conference Board differential | Partial | [98 later-vintage months vs first-only slack rule](tables/retrospective_pairs.csv). |
| U3, participation | Done | [Same-vintage LFPR change](tables/prior_vintages.csv), prior swing and reversal in slack. |
| U3, January population controls | Partial | [17 January observations](tables/annual_resets.csv) with population, labour force and unemployment steps. No independent historical series of the controls-only effect. |
| U3, December annual seasonal revision | Done | [17 reports](tables/annual_summary.csv), exact prior before and after release, printed tenth shift. Contemporaneous revisions withheld from models. |
| AHE, weekdays between survey weeks | Done | [20 or 25 weekdays](tables/component_dates.csv) between weeks containing the 12th. |
| AHE, 15th in survey week | Done | [Calendar cells](tables/conditional_cases.csv) with [chance comparisons](tables/placebo.csv), poll and month intersections. |
| AHE, hours worked | Done | [196 prior hours observations and 194 changes](tables/components.csv) from available vintages. |
| AHE, prior rounding and surprise | Done | [Same-issue dollar levels](tables/prior_vintages.csv) and previous first less poll. 187 valid prior rounding residuals. |
| AHE, NFIB pay plans | Not done | No validated compensation-plans time series. In the [public SBET layout](tables/sources.csv), the adjacent blocks end in the opening and hiring values, 32 and 11. Neither was relabelled as compensation. |
| AHE, Atlanta Fed wages | Partial | [35 earlier tracker observations](tables/components.csv) via [ALFRED](data/alfred_queries.csv). Verified by the 24th, US day-end bound. Revised sensitivity separate. |
| Every release, last surprise | Done | [Dated events](data/events.csv), [binned counts](tables/context_summary.csv) and repeat controls, with adjacent-month requirement. |
| Every release, last known revision | Done | [Context dates](tables/context_dates.csv). No revision at the target's own clock enters a rule. U3 has no variation in the calendar's previous-release revision field. |
| Every release, season and December vs January | Done | [Each month](tables/by_month.csv) plus [reference-month splits](tables/context_summary.csv). |
| Every release, magnitude of consensus change | Done | [Poll-to-poll and poll vs prior first](tables/context_dates.csv), compared with earlier median absolute change. |
| Dated forecast dispersion | Partial | [Cross-vendor range](tables/poll_range.csv) and [poll sensitivity](tables/poll_sensitivity.csv). No reliable panel of individual forecasts or historical day-26 polls. |
| Philadelphia real-time payroll workbook | Done | [Vintage triangle](tables/payroll_vintages.csv) from the specified file. Calendar carry-forward and 2020 exception documented in [verdict](verdict.md). |

## Additional questions and tests

| Requested item | Status | Evidence and limit |
|---|---|---|
| Next surprise after a negative first, dates and counts | Done | [39 recent cases](tables/negative_all.csv), 37 usable pairs, one simultaneous and one pending. [112 older cases](tables/negative_pre_archive.csv) with no archived polls. |
| Revision of negative print, outside recessions separately | Done | [Counts](tables/negative_summary.csv), [reconciliation](tables/negative_coverage.csv) and [chance tests](tables/placebo.csv). NBER classification is retrospective. |
| Joint and opposing surprises | Done | [203 dated packets](tables/joint_dates.csv), [patterns](tables/joint_patterns.csv), [pairwise signs](tables/joint_pairs.csv). |
| Which number yields follow | Done | [Pairs by horizon](tables/yield_disagreements.csv), [wage controls](tables/conflict_splits.csv), [one and two revisions](tables/packet_sensitivity.csv). Descriptive attribution. |
| ADP method change in 2022 | Done | [Legacy, pandemic and new regimes](tables/adp_link.csv), ungated and gated. |
| Leans today | Done | [Five rows](brief.md), [all rules and both clocks](tables/today.csv). No grade A. |
| Claims 31 Dec and 7 Jan | Done | [Thresholds](tables/thresholds.csv) with and without a continuing poll. January claims excluded from ADP. |
| ISM 5 and 7 Jan | Done | [Calendar resolution](tables/ism_dates.csv) and [employment levels](tables/single_updates.csv). Same-clock exclusion for openings. |
| JOLTS 5 Jan | Done | [News contribution and crossings](tables/thresholds.csv) against 7.75m. |
| ADP 6 Jan | Done | [Reference and standalone crossings](tables/thresholds.csv) against 40k. |
| Joint update scenarios | Done | [Nine paths](tables/scenarios.csv). Numerical replay against the CSV updater. |
| Read C19/C20 prompts and branch verdicts | Done | C19 at `eba8be1`, C20 at `0f2aefc`. [Source pins](code/sources.py). |
| Reuse C20 lean engine | Done | [Byte-identical engine](code/lean_engine.py), checked by digest in [tests](code/check.py). |
| Public sources, approved environment and codex-inputs | Done | [Source register](tables/sources.csv), [ALFRED](data/alfred_queries.csv), [strike deployments](data/strike_vintages.csv), [market sources](tables/market_sources.csv). |
| Surprise as target | Done | [First minus consensus](data/events.csv). Revised targets and change forecasts excluded. |
| FF archive from 2007 and later TradingView data | Done | [FF and TV row IDs](data/events.csv), [cross-checks](tables/crosscheck.csv). All currently missing polls excluded from scoring. |
| Information clock strictly earlier | Done | [Used clocks](tables/input_clocks.csv) and [excluded inputs](tables/timing_exclusions.csv). Conservative day-end bounds where exact timestamps were unavailable. No time assigned to historical changes in the poll itself. |
| Revised history beside first prints | Done | [Paired revised replays](tables/vintage_pairs.csv) and [first-only benchmarks beside retrospective series](tables/retrospective_pairs.csv). No fabricated first vintage where missing. |
| Freeze signs and code before scores | Done | Commit `407ff05` contains [freeze](frozen.md), [design](code/design.py) and engine. Three rules per release. Later exploratory diagnostics explicitly labelled. |
| Half prior model SD gate | Done | [All walks](tables/walk.csv) and [assertions](code/check.py). Six prior valid corrections, strict inequality. |
| Walk from 2010, 2010–18 and 2019–26 | Done | [Scores](tables/scores.csv), [annual ledger](tables/by_year.csv). |
| 2020–21 with and without | Done | [Pandemic-only and full](tables/scores.csv), separate `ex2020_21` walk rebuilt without those publication years. |
| Right / total above and below separately | Done | [Directional scores](tables/directions.csv) with wrong signs and ties. |
| Unbiased, always above/below and repeat | Done | [MAE](tables/grades.csv) and [aligned comparisons](tables/comparisons.csv). |
| Big surprises right and wrong | Done | [Event ledger](tables/large_calls.csv), directional and total counts. |
| Shuffled placebo and one 10% FDR cut | Done | [776 pooled tests](tables/placebo.csv), 10,000 permutations each. Includes all 220 additional exploratory checks in the final family. |
| Every break with dates | Done | [Half-sample crossings](tables/breaks.csv), [side-specific dates](tables/direction_breaks.csv), [underlying dates](tables/walk.csv). |
| Thin cases including 3/3, dates and chance | Done | [Dated cells](tables/thin_cases.csv) and [perfect subsets](tables/perfect_cells.csv). Frozen screens unchanged. |
| Grades A–D | Done | [Rule grades, q and reason](tables/grades.csv) and [rejections](verdict.md). |
| Unexpected findings, no trade advice | Done | [Brief](brief.md) identifies conditional patterns and where they fail. |

## Markets and output

| Requested item | Status | Evidence and limit |
|---|---|---|
| US 2y and 10y futures | Done | [TU/TY and alternate contract tapes](tables/market_coverage.csv) with [overlap checks](tables/market_clocks.csv). No interpolated event bars. |
| Cash 2y and 10y where dated | Partial | Daily Treasury CMT2/CMT10, limited intraday 10y. No usable intraday cash two-year tape. [Window panel](tables/market_windows.csv). |
| DXY | Partial | [Index, daily, ICE futures and CFD](tables/market_coverage.csv) separately. Sparse index intraday coverage. |
| USDJPY | Done | Dated bars, earlier short-interval archive and later Dukascopy. [Event windows](tables/market_windows.csv). |
| S&P 500 | Partial | SPX at open-market clocks and daily closes. Short ES history and separate CFD for early releases. [Coverage](tables/market_coverage.csv). |
| Drift from last input to just before release | Partial | [Origins](tables/market_origins.csv), [returns](tables/drift.csv) and [longer windows](tables/pricing_reference.csv). No fabricated clock for static calendars or stale/imprecise inputs. |
| First 30 and 60 minutes, same close and next session only | Done | [Intervals and sources](tables/market_windows.csv). Daily marks start at the prior close. Missing windows omitted. |
| Right, wrong and ordinary releases | Done | [Call outcomes](tables/market_calls.csv), [ordinary](tables/market_ordinary.csv), [matched controls](tables/market_baseline.csv), [print sides](tables/market_by_print.csv). |
| Was it priced? | Done | [Pre-move classification](tables/pricing_reference.csv), [subsequent outcomes](tables/pricing_outcomes.csv). No direct positioning inference. |
| Holiday comparison from C20 | Partial | [No releases](tables/market_overlaps.csv) in 24 December–2 January window. |
| Brief with one row per release | Done | [Brief](brief.md), [numeric source](tables/front_page.csv). |
| Verdict and pre-score record | Done | [Verdict](verdict.md), [frozen](frozen.md). |
| Machine-readable release records | Done | [leans.json](leans.json) with both decisions and diagnostics. |
| Machine-readable research records | Done | [codex_research.json](codex_research.json) with reasons and caveats. |
| Completeness register | Done | This file. |
| CSV tables and reproducible code | Done | [Index and commands](README.md), [offline replay](code/rebuild.sh), [checks](code/check.py). |
| Update from dated CSV | Done | [Script](code/run_lean.py) and [template](inputs.csv), including blank polls, closed targets and same-clock tests. |
| Scope and restrictions | Done | Single working agent. Only `research/c21/` on `astra/c21-jobs-lean-20261226`. Draft only. No SQL, credentials, data-branch push, main push, ready action or merge. |
