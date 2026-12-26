# C22 · Task audit

**Seven decisions, all withheld.** A blank poll is a research result. No figure is substituted for a missing consensus. Partial rows identify specific public-data limits. [Original task](../../astra_tasks/C22_cpi_gdp_lean_2026-12-26.md) · [Run instructions and source conventions](README.md)

## Numbers and inputs

| Requested item | Status | Result and evidence |
|---|---|---|
| December CPI headline m/m | done | [Brief](brief.md), 13 Jan 2027 21:30 SGT. November −0.1%. |
| December CPI core m/m | done | Same [BLS clock](tables/calendar.csv). November +0.2%, reconstructed +0.24478%. |
| December CPI headline y/y | done | Own annual survey, annual first print, current estimate and thresholds in the [brief](brief.md). |
| December CPI core y/y | done | Separate annual survey, NSA outcome, calendar and thresholds in [verdict](verdict.md). |
| December core PCE m/m | done | [BEA schedule](tables/calendar.csv), 28 Jan 2027 21:30 SGT. |
| December core PCE y/y | done | Same release. Separate survey with [five historical actuals corrected](tables/release_precision.csv). |
| Advance Q4 GDP | done | [BEA schedule](tables/calendar.csv), 28 Jan 2027 21:30 SGT, q/q annualised. First Q3 print separated from the latest estimate. |
| Current poll and timestamp per number | partial | [Rechecked TV](tables/poll_checks.csv) at 17:58:21 SGT on 26 Dec. Four blank rows and three absent. Other checked calendars end too soon. No observed number or live sign probability. |
| Cleveland daily minus own poll for all six inflation labels | done | [Vintage ledger](tables/dated_nowcasts.csv) and [literal previous-day subset](tables/cleveland_winners.csv). Same-period, strictly earlier NY dates only. |
| Lagged wholesale used cars | partial | [Manheim snapshots](tables/wholesale_snapshots.csv) give twelve usable historical raw inputs and one prospective input. Six historical z-scores. Longer revised history shown separately. |
| New rents with long lag | partial | Twelve months, [national ZORI](tables/rent_snapshots.csv) in five dated files. Seventeen standardised historical core m/m observations. Longer current-file comparison. |
| Both ISM prices indices | done | [Contributions and omissions](tables/pressure_components.csv) include manufacturing and services separately. Services starts later. |
| Regional prices paid and received | done | Both sides for NY and Philadelphia, with [issue and retrospective versions](tables/features.csv). |
| NFIB plans | partial | [Two contemporary SA reports](tables/nfib.csv) cannot establish a scale. Later NSA net plan history tested separately. No optimism proxy. |
| Import prices | done | [First calendar values](tables/calendar_selected.csv), one-month lag with actual release clocks. |
| Air fares | done | [Issue-day index changes](tables/features.csv), one-month lag and later vintage comparison. |
| Last core surprise | done | [Repeating the preceding error](scorecard.md#core-cpi-mm) with chronological adjacency and same-date comparisons. |
| Unrounded prior core | done | [Issue levels](tables/release_precision.csv), monthly unrounded change less its poll, with [later comparison](tables/matched_vintages.csv). |
| Retail gasoline | done | [892 dated weekly prices](tables/weekly_gas.csv), raw and seasonally adjusted results, incomplete December held out. |
| Gasoline seasonal factor | done | [Prior same-month issue growth ratio](tables/gasoline.csv), [final-week triggers](tables/component_thresholds.csv) and [revision check](tables/gas_revisions.csv). |
| Food prices | done | Prior first food CPI monthly change with [matched later vintage](tables/matched_vintages.csv). |
| Headline Cleveland minus poll | done | [Both frequencies](annual.md) on each vintage and survey. |
| January, Q1 and other months | done | [All months](tables/seasonality.csv) by reference month, both directions in the [joint family](tables/placebo.csv). |
| Annual seasonal-factor reset | done | [January/February vintage pairs](tables/seasonal_revision_events.csv) and [changes of sign](tables/seasonal_revisions.csv). Original outcomes preserved. |
| Core PCE after CPI and PPI | done | [Event clocks](tables/pce_news_events.csv), surprise against each own poll, both required in the joint rule and CPI-only comparison. |
| Atlanta last estimate minus survey | done | [Dated final and early quarterly estimates](tables/gdp_events.csv), public updates since July 2014. [Clock audit](tables/gdp_clock_audit.csv). |
| NY Fed last estimate minus survey | partial | [Relaunched public model](tables/gdp_events.csv) on 13 quarters. No verified public archive of earlier forecasts in the supplied history. Corrected and pseudo-real-time estimates excluded. |
| Bias for both by year | done | [Annual comparisons](annual.md), signed errors, absolute errors, full histories and [common sample](tables/gdp_bias.csv). |
| Do markets follow the GDP forecasts? | partial | [Both raw forecasts](tables/gdp_follow.csv), [input-to-release windows](tables/gdp_from_input.csv) and [co-releases](tables/gdp_packet_split.csv). Intraday Fed issue clocks unavailable on most dates. |
| Rounding frequency | done | [Strict, near-boundary, other and hidden cases](tables/rounding_counts.csv) versus displayed surveys. Unobserved poll precision cannot be inferred. GDP fine precision available for 50 quarters. |
| Do yields fade rounding cases? | partial | [Paired +30/+60 to close](tables/yield_fade.csv) for TU and TY, including the companion release. Short TNX history and daily par yields cannot give a long intraday cash test. |
| Who wins on gaps ≥0.05, by year and since 2021? | done | [Annual and through/since table](annual.md), [alternatives](tables/cleveland_winners.csv) including rounded forecasts and unrounded outcomes. |
| Does core CPI news predict the sign of core PCE? | done | [Joint counts](tables/pce_transfer.csv), pooled, by CPI side and by PCE frequency. Own polls and exact prints retained. |
| Today’s reading and flip inputs | done | [Brief](brief.md), [poll scenarios](tables/scenarios.csv), [needed upstream inputs](tables/pending_inputs.csv) and [CSV updater](code/run_lean.py). Hypotheticals never treated as polls. |

## Research rules and outputs

| Requested item | Status | Result and evidence |
|---|---|---|
| Fetch main, check specified digest before reading | done | Base and SHA-256 recorded in [README](README.md#what-is-fixed), checked again in the tests. |
| Read C19 and C20 prompts and respective branch verdicts | done | [Reference commits and links](frozen.md). |
| Reuse C20 lean engine | done | [Local copy](code/lean_engine.py) and [C22 wrapper](code/design.py) committed with the freeze. |
| At most eight agents and 90 minutes | done | Single agent. Original cutoff 15:52:51 UTC, hard stop 17:22:51 UTC. |
| Public dated sources only, no trade advice | done | [Source manifest](tables/sources.csv), [vintages](tables/vintage_sources.csv), [weekly](tables/weekly_sources.csv) and [market pages](tables/intraday_sources.csv). |
| Predict first print minus consensus | done | [Survey walk](tables/walk.csv) with seasonal exercise kept separate. No level or change substituted for surprise. |
| FF since 2007 and later TV | partial | [1,357 historical targets](tables/targets.csv), 1,344 surveyed. Annual core CPI poll availability starts May 2012 and annual core PCE November 2014 after calendar supplements. |
| Timing and vintage safety | done | [Clock exceptions](tables/calendar_exceptions.csv), [input timestamps](tables/features.csv), [selected observations](tables/last_inputs.csv) and strict clock injection tests. Date-only records use upper bounds. |
| Revised results beside first releases | done | [Paired sensitivities](tables/matched_vintages.csv), [components](tables/pressure_components.csv), [fuel coverage](tables/gas_coverage.csv). Changed coverage is disclosed. |
| Freeze hypotheses, signs, reasons and code before scoring | done | Commit [7f0edff](https://github.com/mayank201181/Claudemacrotrades/commit/7f0edff402116a96854f3fac4f4a5719bc464f6c), [frozen.md](frozen.md). |
| Three or fewer rules per number, strict half-own-SD gate | done | Two for GDP, three otherwise. [Rule definitions](code/design.py) and [gate test](code/test_c22.py). |
| Walk forward from 2010, 2010–18 versus 2019–26 | done | [Full and split scores](tables/scores.csv) and [yearly counts](tables/by_year.csv). Later series initialise only from available evidence. |
| With and without 2020–21 | done | Training and scoring rerun, including re-estimation of the [Atlanta barrier](tables/atlanta_gate.csv). |
| Right over total separately above and below | done | [Scorecard](scorecard.md), [detailed direction rows](tables/directions.csv) and [calibration](tables/calibration.csv). |
| Unbiased, always above, always below and last-surprise controls | done | [Controls on identical dates](scorecard.md#controls-on-identical-dates) include admissible repeat dates and MAEs. |
| Big surprises right and wrong | done | [Scores](tables/scores.csv) and [sides](tables/directions.csv) use one past error SD. |
| Shuffled placebo and one 10% false-discovery cut | done | [475 tests](tables/placebo.csv), 10,000 within-year draws each, joint adjustment independently checked. |
| Every deterioration with dates | done | [Losses by side](scorecard.md#every-lost-edge), [all comparisons](tables/breaks.csv) and [dates](tables/break_dates.csv). |
| Thin cases, even 3/3, dated with chance | done | [Small slices](tables/thin_summary.csv), [dates](tables/thin_cases.csv) and [additional fixed split paths](tables/split_paths.csv). No fitting to outcomes. |
| US two- and ten-year futures | done | [TU and TY](markets.md) with 452 +30 windows each. No fabricated quotes. |
| Cash where dated | partial | [Daily 2y and 10y yields](tables/daily_events.csv) on 465 events each. Five intraday 10y index windows, no comparable 2y intraday cash history. |
| DXY | partial | [Quoted index](tables/market_events.csv) on 35 +30 windows, daily index on 464 dates. DX futures and a dollar CFD separately identified. |
| USDJPY | done | [Spot](tables/market_events.csv), 462 +30 windows. |
| S&P 500 | done | [Cash close](tables/daily_events.csv) and separately identified S&P CFD and E-mini windows including pre-open. |
| Last input to release, pricing | partial | [Input anchors](tables/input_drift.csv), [alignment and outcomes](tables/pricing.csv). Timed data where available, bound and prior-close proxies for daily files. No position or poll-change identification. |
| +30, +60, same close and no later than next session | done | [Endpoint ledger](tables/market_events.csv) and [EST/EDT checks](tables/clock_checks.csv). All post-release windows end that session. |
| Right versus wrong beside ordinary releases | done | [Market tables](markets.md), [all models](tables/market_calls.csv), [ordinary and quiet controls](tables/market_magnitude.csv). |
| Findings beyond prior intuition | done | [Brief](brief.md) leads with the annual January effect, the size of PCE poll dominance and the GDP/rates split. |
| Brief with one row per number | done | [Seven rows](brief.md) including SGT, source clock, last, grade, record, movement, alignment and thresholds. Missing probability explicitly withheld. |
| Verdict and rejection evidence | done | [Verdict](verdict.md), [rule-level reasons](scorecard.md), [annual history](annual.md) and [markets](markets.md). |
| C20 grades A–D | done | [Grade and reason](tables/grades.csv) and coverage rules in [freeze](frozen.md). |
| Machine-readable decisions and cards | done | [leans.json](leans.json) and [codex_research.json](codex_research.json) with C20 fields. |
| CSV evidence, code and CSV-driven update | done | [Tables](tables/), [build](code/build.py), [template](inputs.csv), [updater](code/run_lean.py) and [tests](code/test_c22.py). |
| One row per request with status | done | This audit separates data gaps from completed measurements. |
| Scope and draft-only delivery | done | Only `research/c22/` on `astra/c22-cpi-gdp-lean-20261226` for one draft against main. No ready action, merge, main or data-branch push, SQL, login or key request. |
