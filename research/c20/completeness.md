# Coverage and limitations

All eleven releases have a result. “Partial” indicates a missing vintage, forecast or market window that affects interpretation. An abstention after testing is a completed result.

## Releases

| Item | Status | Evidence and boundary |
|---|---|---|
| Japan preliminary IP | partial | [Plans, exports and PMI](asia_notes.md) tested. All 239 historic target prints have surveys. There are 132 dated raw plans. A later revised file cannot fill the gap. Honda output and registrations are available, national November vehicle production is unverified. |
| Japan retail sales | partial | [First issues](tables/asia_first_prints.csv) and two household rules tested. Chain sales have seven reliable input observations and no eligible forecast. The reference rule abstains. |
| China official manufacturing PMI | partial | [Activity, freight, ports, Korea shipments and recurring errors](verdict.md#china) tested. [Steel, furnaces, coal, cars](tables/asia_context.csv) and [holiday timing](tables/asia_holidays.csv) checked separately. Earlier private surveys are available. No verified December EPMI or long first-release history for the physical subsets. |
| China official non-manufacturing PMI | done | Three rules, history against surveys and separate seasonal results. [Two alternative calendars](tables/calendar_checks.csv) agree at 49.7. Every usable AUD hour overlaps manufacturing. |
| Chicago PMI | partial | [All five Fed surveys and US flash](tables/regional_inputs.csv) represented. Dallas is still pending for December. [Thresholds](tables/chicago_scenarios.csv) cover both survey levels. November Boeing gross orders are secondary and unverified, with no confirmed net series or completed December figure at cutoff. |
| US initial claims | partial | [Same final Saturday](tables/same_calendar.csv), state and weekly ADP rules scored. [Dated non-estimated state reports](tables/state_clocks.csv) stop at 10 Dec, too early to supply the live week. Initial releases and revisions are distinguished. |
| Korea exports | partial | [Dated 10- and 20-day issues](tables/krin_customs.csv), workdays, semiconductor contribution and prices. Survey and seasonal histories separate. No verified current survey. First-vintage day-20 calls span one scored year. The longer revised audit cannot set a view. |
| Korea CPI | partial | [Base effects, fuel, farm quotes and won](krin_notes.md) covered. Historical first prints [checked against vintage editions](tables/krin_cpi_vintages.csv). No verified current survey. Calendar features and a seasonal baseline are separate. |
| India IIP | done | [Dated core and IIP issues](tables/krin_india_releases.csv), power, freight and holiday shift checked. Three rules scored. Two basket changes and missing older survey months limit transferability. |
| Dallas Fed manufacturing | done | [Pre- and post-release archive](tables/regional_clocks.csv) extends the sparse survey. Myfxbook is the sole live forecast source. All three clocks agree at **23:30 SGT**, one hour after the task's indicative time. |
| US advance goods balance | done | Three rules, two live forecast levels and [omitted joint full-trade publications](tables/exceptions.csv). Numerically below means a larger deficit. |

## Design and sources

| Item | Status | Evidence and boundary |
|---|---|---|
| Task identity and C19 method | done | Main at 651d719. [C20](../../astra_tasks/C20_week_ahead_leans_2026-12-26.md) matched the supplied SHA-256 before use. [C19](../../astra_tasks/C19_ism_surprise_lean_2026-12-26.md) supplied the parent design. No ISM forecast included. |
| Scope, time and public data | done | Four agents including the coordinator. Public sources and the permitted calendar branch only. No private inputs, credentials or database queries. Work confined to this directory and one draft branch. |
| Dated forecast and last checks | partial | [Calendar](tables/calendar.csv) and [cross-checks](tables/calendar_checks.csv) cover eleven clocks, nine usable forecasts and prior readings. Two Korean forecasts are missing. Archive times bound availability. Historical Saturday-by-Saturday panel snapshots are unavailable. |
| First-issue target histories since 2007 | partial | [Coverage](tables/events_coverage.csv) starts in 2007 where supported. Dallas, goods, Korea and India start in 2015. Some older releases rely on calendar first-print proxies. [Cross-checks](tables/crosscheck.csv) and [exceptions](tables/exceptions.csv) record discrepancies. |
| Earlier inputs only | done | [Source inventory](tables/features_coverage.csv) and [timing checks](tables/input_clocks.csv). All 12,440 selected uses precede the event and respect cutoff, 96-hour Chicago and 120-hour ADP rules. Dated values are held out when late. |
| Dated Korean and Indian official data | partial | [Official source audit](krin_notes.md) covers 74 Indian first issues, Korean trade and price releases, and point-in-time calendar checks. Complete official release files and survey histories are unavailable for some early months. |
| Treatment of revisions | done | Staged regional component histories were excluded. [Korean customs sensitivity](tables/krin_vintage.csv) is labelled, separately scored and barred from setting a view. [Later METI plans](tables/asia_plan_vintages.csv) remain outside the models. |
| Freeze before scoring | done | [Commit 0ce586b](https://github.com/mayank201181/Claudemacrotrades/commit/0ce586bdd63dadc3c7b35af7f1b759f38b37656c) contains the plan, engine and signs. Exactly three rules per release plus zero and repeat. [Source changes](README.md#provenance-and-changes) repaired coverage without changing those rules. |
| Gate, walk, halves and 2020–21 | done | [Walk](tables/walk.csv) and [scores](tables/scores.csv). Every rule has two replays, each with full and split-year rows. Empty halves stay empty and cannot qualify. Repeated year-ago input comparisons retain their published values. |
| Hit counts, MAE, large misses and controls | done | [One-row summaries](tables/scorecard.csv), [matched controls](tables/comparisons.csv) and [side-specific magnitudes](tables/directions.csv). Explicit ties, errors on all eligible dates and on calls. |
| Probability and calibration | done | [Historical calibration](tables/calibration.csv) includes side-specific forecasts, Brier scores and probability buckets. Null probability for abstentions or a missing live benchmark. |
| Placebo and joint 10% cut | done | [215 pooled comparisons](tables/placebo.csv), 10,000 within-year shuffles per test, one family including benchmark variants, repeats, vintage checks and small subsets. Diagnostics outside that family are labelled descriptive. |
| Thin but striking cases | done | [869 dated rows](tables/thin_cases.csv), including every qualifying 3–10 side subset and short whole rules, with sign, outcome, chance p and adjusted q. No threshold chosen on those cases. |

## Markets and outputs

| Item | Status | Evidence and boundary |
|---|---|---|
| Surprise buckets alongside ordinary days | done | [Market summary](tables/market_summary.csv) gives above, below, near and unclassified medians with counts. Earlier same-clock controls within seven days. Daily endpoints capped at the next calendar day. |
| JPY and JGB futures | done | 239 exact first-hour JPY windows per release. Daily JGB future changes through March 2024, excluding roll switches. [Co-release screen](tables/market_isolation.csv). |
| CNH, AUD, HSCEI and copper | done | FX and copper CFD first hours, HSCEI and copper futures closes. A single qualifying exchange copper hour is kept separate. Missing weekends and suspect quotes are excluded. |
| US ten-year and dollar index | done | [Futures hours and cash closes](market_notes.md), separate short recent cash windows, [US overlap audit](tables/market_us_overlap.csv) and [Chicago timing](tables/market_chicago_clock.csv). Futures histories end April 2026. |
| KRW and KOSPI | partial | KRW exact hours are sparse. NY closes and noon fixes remain separate. KOSPI first eligible closes where open. [KRX closures](krin_notes.md) preclude a cash response within the window this week. |
| INR and Nifty | partial | Nifty first valid close. No qualifying INR survey hour or paired NY close. [15:30 India marks](tables/market_summary.csv) and NY noon references reported separately with small samples. |
| Right / wrong, prior drift and already priced | partial | [Conditional medians](tables/market_leans.csv) and [US by side](tables/market_us_directions.csv) use the prespecified signs. Matched US comparisons subtract each ordinary hour before taking medians. Some full pre-hours are missing. Historical drift cannot identify current positioning. |
| Holiday response | done | [All releases](tables/market_holiday.csv), including [unquoted dates](tables/market_without_survey.csv), and survey-only cuts. Small or zero samples explicitly retained. No inference of market depth from a return. |
| Brief, evidence, plan and coverage | done | [Brief](brief.md), [verdict](verdict.md), [freeze](frozen.md) and this checklist. [Source and replay instructions](README.md). |
| Machine-readable deliverables | done | [Eleven releases](leans.json), [fifteen research entries](codex_research.json) and [CSV tables](tables/). The entries distinguish the preselected rule from secondary results. |
| Reusable engine and tests | done | [Standalone engine](code/lean_engine.py), [scenario tool](code/update_week.py), [synthetic tests](code/test_engine.py), [data checks](code/check.py) and [market checks](code/markets_check.py). |
| Delivery | done | Branch **astra/c20-week-ahead-20261226** targets main as a draft. No change to main or inputs, no merge and no ready transition. |
