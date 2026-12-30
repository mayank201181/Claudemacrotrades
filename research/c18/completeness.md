# C18 completion register

The 24 December 2026 NY state is a scenario for both remaining entries. Counts below follow W1 / W1b / W2 order and refer to distinct December anchor years unless labelled otherwise. A **partial** row names the unavailable observation or timing. All grades follow the [freeze](frozen.md).

| Test or deliverable | Status | Evidence and limits |
| --- | --- | --- |
| Brief identity before reading | done | Main `2531fb363c23cb1f3a065b4fd9743ac3efb089df`, SHA-256 `e2e274e6b6fb4238eb86d6d6e2a76fbfe5c3eb556046709566fad757983376c3`. Verified again against the fetched main. |
| Freeze before outcomes | done | `b3bf0f975af10aa4150286fd0ca54822d0b862c8` contains code, thresholds, shrinkage, distance, placebo and grades. [Correction log](code/README.md#verification-and-correction-log) records the writer and tie fixes and subsequent full rerun. |
| D10, D10b and C12 reuse | done | [Pins and acquisition](code/acquire.py), [readers](code/feeds.py) and [checks](tables/reconciliation.csv) cover predecessor sources, clocks, directions, ranking, matching events and rate definitions. |
| Dated public inputs | done | [Receipts](tables/sources.csv) contain URLs, bytes, times and hashes. All 121 successful responses verified. The Cboe redirect was unused. [Current quote ledger](tables/state_inputs.csv) gives actual print dates and clocks. |
| D and nine bilateral G10 targets | done | [Basket](tables/basket.csv) uses inverse 20-day volatility and unit gross, signed USD strength and full covariance. All ten targets have 21/21/21 NY turns. [Raw turn audit](tables/turn_audit.csv) independently checks all 63 D observations. |
| DXY | partial | 19/19/21 on the reported index clock. Early 13:00 NY print on 24 Dec. Available ranges for 17/19/18. |
| CNH | partial | 15/15/15 broker turns from 2011. No earlier observations or CNY substitution. |
| KRW | partial | ECB reference and earlier Fed H.10. 21/7/21. W1b loses holiday endpoints. |
| INR | partial | ECB reference and earlier Fed H.10. 21/7/21. W1b loses holiday endpoints. |
| IDR | partial | ECB reference from 1999. 21/7/21. W1b loses holiday endpoints. |
| THB | done | 21/21/21 broker turns. One W1 path uses closes for missing valid ranges. |
| SGD | done | 21/21/21 NY broker turns with ranges. |
| TWD | partial | Fed H.10 noon gives 17/16/19. December 2026 uses the eligible NY tail through 16:48. |
| MYR | partial | ECB reference and earlier Fed H.10. 21/7/21. W1b loses holiday endpoints. |
| W1 • 24–31 Dec | done | 21 NY D turns. Four scheduled return sessions in 2026. Starting state already observed. |
| W1b • first full broker close after Christmas to 31 Dec | done | 21 NY D turns. The 2026 scenario runs 28–31 Dec over three sessions. |
| W2 • 31 Dec to 8 Jan | done | 21 NY D turns. The 2026 scenario runs 31 Dec–8 Jan 2027 over five sessions. No stitched legs. |
| 1990–2004 check | partial | [Separate clocks](tables/early_clocks.csv) and [calendar](tables/calendar.csv). D has 6/6/6 from 1999–2004 at Fed noon. The euro was unavailable earlier. Other original G10 currencies have 15/14/15 on available clocks. |
| 2005–25 main sample and halves | done | [Turns](tables/turns.csv) and [calendar](tables/calendar.csv). D10b exposed these dates and the cut at 31 Dec was identified retrospectively. No independent holdout claim. |
| USD down, mean and median in % and EM | done | [Calendar](tables/calendar.csv) separates observed and scheduled counts. A zero return is never a decline. |
| First 1 EM lower / higher, ties, neither | done | [Calendar](tables/calendar.csv) reports hits, first hits, ties, neither, range and incomplete counts, plus close-only measures. D uses actual basket closes. Intraday ordering within a bar is unknown. |
| Adverse paths on both sides | done | Median and maximum against either holder, entry of the worst path, and close comparisons in [calendar](tables/calendar.csv). No simultaneous intraday G10 extremes assumed. |
| Level 0 • normal weeks | done | Non-overlapping [W1](tables/grid_W1.csv.gz), [W1b](tables/grid_W1b.csv.gz) and [W2](tables/grid_W2.csv.gz) grids. D has 1,200 / 1,621 / 1,011 valid windows. Dated holes are excluded. |
| Level 1 • year vs normal | done | Separate raw lifts, annual fitted increments and underlying denominators in [calendar](tables/calendar.csv), [contributions](tables/contributions.csv) and [support](tables/support.csv). |
| Level 1 • quarters | done | 84 D turns per rule and 63 non-December quarters. Family results are nested. |
| Level 1 • months | done | 249 / 250 / 251 of 252 D boundaries, plus months excluding quarters. December 2004 and July 2008 data gaps affect entries or risk histories. |
| Rebalancing or reporting-date mechanism | done | The [verdict](verdict.md) distinguishes the two fetched BIS studies from the unestablished cause of a directional G10 move. |
| Level 2a • S&P direction, 5 and 21 sessions | done | [Prior signs](tables/directions.csv) for all windows and year-ends. Native observations. |
| Level 2a • US vs foreign two-year spread, 5 and 21 sessions | partial | [Front inputs](tables/state_inputs.csv) lag foreign observations. German series switches to ECB AAA in 2005. UK 2y stale by seven days. Unavailable histories and switch changes stay missing. |
| Level 2a • US 10y direction, 5 and 21 sessions | done | [Prior signs](tables/directions.csv). H.15 and Treasury changes in bp, both signs and both samples. |
| Level 2a • Brent direction, 5 and 21 sessions | done | [Current levels](tables/partners_today.csv) and [prior signs](tables/directions.csv). Nearby chain includes rolls. February contract for the 24 Dec tail. |
| Level 2a • gold direction, 5 and 21 sessions | done | [Prior signs](tables/directions.csv). Nearby COMEX history starts August 2000. No backfill of earlier missing controls. |
| Level 2b • D gap vs partners | done | [Today](tables/current_gaps.csv) and [dated drivers](tables/drivers.csv.gz). Fixed entry weights, 250 complete daily beta observations before the 21-session move, preceding 504 values for z with at least 420 valid. |
| Level 2b • pair gaps vs D | done | All 18 others on their own clock. Earlier fixings take the latest completed D. ±1.5 cutoff, no recentering after entry. |
| Level 2b • prior catch-up claim, calendar and regime | done | [Gap-conditioned moves](tables/gap_calendar.csv), [closure rates](tables/gap_closure.csv) and [spaced episodes by flag](tables/gap_regime.csv). The brief’s +0.13 SD / 55% is context. The new EM scale differs. |
| Level 2c • weak and strong contributions, timing and failures | done | [Gap ledger](tables/gap_events.csv.gz) holds target, hedge, weak and strong contributions or shares at half/full closure and net moves. Conditional times, censored observations and 21-day non-closures are separated. [Independent OLS](code/audit_gaps.py) reproduced 1,132 complete D and USD/CHF paths. |
| Level 2d • equities up and USD down | done | [Joint results](tables/joint.csv) compare product, current-correlation Gaussian copula and driftless quadrant. Conditional odds and lift are ex post only. |
| Level 3a • S&P above mean | done | [Flags](tables/flags.csv) and [state](tables/state.csv). Strictly above 50 closes. |
| Level 3a • DXY above mean | done | Same strict cut on available index closes. |
| Level 3a • US 10y above mean | done | Same strict cut on 50 Treasury observations. |
| Level 3a • curve flat | done | Strictly below 50 bp. Exact equality is off. |
| Level 3a • curve flatter | done | 2s10s lower than 63 sessions earlier, distinct from level. |
| Level 3a • low VIX | done | Strictly below the previous 252-observation median. |
| Level 3a • low bond volatility | done | MOVE against its previous 252 observations, with realized US 10y risk before usable MOVE history. |
| Level 3a • low FX volatility | done | D 20-day daily risk against its previous 252 observations. Unusable early risk histories omitted from splits. |
| Original four flags at year-end | done | [Count only](tables/owner_count.csv). One / one / zero. No four-way estimate in the model. |
| Level 3b • 100 neighbours | done | [Matches](tables/nearest_cases.csv) and [weighted estimates](tables/neighbours.csv). Eight expanding standardized distances, newest tie-break, ten sessions apart, past only. [Earlier folds](tables/neighbour_walk.csv) with fewer than 100 eligible cases receive no score. |
| Level 3c • one-flag interactions | done | [Partial pooling](tables/interactions.csv) uses each month-end once. Q and Y enter as deviations with one flag. Separate interval and coefficient tests. |
| Common and target-specific logits and ridge | done | [Model](code/engine.py) and [independent check](tables/model_audit.csv). Date-weighted common loss, local offsets, linked and regime blocks, separately fitted touch sides and explicit median approximation. |
| Date and year dependence | done | Shared rows and shifts, common year multipliers across assets and stages. Pair outcomes never multiply the number of year-end cases. |
| Past-only refits from 2005 | done | [Forecast history](tables/forecast_history.csv.gz) and [annual masks](tables/rolling_gates.csv). No training exit on or beyond 1 January in annual fits. The current scenario includes realized prior-year outcomes. |
| Brier, log loss, payoff and ridge scores | done | [Scores](tables/walk.csv) include raw and incremental levels, paired intervals from 2,000 whole-year draws, halves and equal-date pool. |
| Retention and rechecks | done | [Scores](tables/walk.csv) and [ladder](tables/ladder.csv). Masks 3 / 15 / 1. The online gate uses only earlier realized scores. The final gate is retrospective. |
| Placebos, repeated search | done | [Model tests](tables/placebo.csv), [per-seed gains](tables/null_draws.csv.gz) and [mask frequencies](tables/null_gates.csv). 2,000 shifted and independently shuffled searches per rule, full annual refits. |
| 10% false discovery rate | done | 300 model and 3,249 [marginal](tables/marginal_null.csv) contrasts jointly adjusted. Minimum q 0.1267. No discovery. No use of within-family q for grades. |
| Means 40 and 100 | done | [Sensitivity](tables/sensitivity.csv) and [flags](tables/flags.csv). Frozen retention mask unchanged. |
| Vol cuts 40th and 60th | done | [Sensitivity](tables/sensitivity.csv). Descriptive only. |
| Neighbours 50 and 200 | done | [Neighbours](tables/neighbours.csv). Same distance and spacing. |
| Two strongest years removed | done | [By target](tables/drop_two.csv) and [current refits](tables/sensitivity.csv) with both D years removed jointly. |
| Current ladder for D and three pairs | done | [Verdict](verdict.md) and [ladder](tables/ladder.csv). W1b and W2 odds, changes, intervals, first hits, median, dates, year counts, gap context and symmetric benchmark. |
| Grades and rejection rationale | done | [Grades](tables/grades.csv) and [statements](tables/statements.csv) cover every target, rule and incremental block. [JSON](codex_research.json) includes the calendar set, D layers and six descriptive diagnostics. |
| Owner addition • all exact combinations | done | [Thin but interesting](verdict.md#thin-but-interesting) and [one CSV](tables/thin_cases.csv) contain ten pairs, ten triples and all five, inclusive and strict readings, Y/Q/M, both entry anchors, zero groups, standalone text and both chance measures. No selection input. |
| Owner addition • every observed case and price clock | partial | 3,488 dated group memberships. Missing NY cells at Jan 2005 and Jul 2008 have separate Fed noon returns. All known NY returns remain visible. The two clocks are excluded from one another’s counts. |
| Reusable script and tests | done | [CLI](code/run_state.py) takes saved assets, external prices, signed levels, date, rules and schedules. Supplied W1b schedule replicated the named rule. [Offline checks](code/check.py) and [search audit](code/audit_search.py) run without live data. |
| Three charts and release files | done | [Paths](charts/turns.png), [annual scores](charts/walk.png) and [ladder](charts/ladder.png). Markdown, CSV, JSON and code are confined to this directory. No raw download cache, live changes, SQL, login or trade recommendation. |
