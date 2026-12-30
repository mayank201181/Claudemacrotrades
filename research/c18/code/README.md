# C18 replication and next-use guide

The [verdict](../verdict.md) is a fixed 24 December 2026 scenario. The [freeze](../frozen.md) and estimation code were committed in `b3bf0f975af10aa4150286fd0ca54822d0b862c8` before computing outcomes. The exact [brief](../../../astra_tasks/C18_layered_dollar_year_turn_2026-12-26.md) was checked by SHA-256 on main first. See [test coverage](../completeness.md) for the limitations of the timestamps and validation.

## Offline quick start

Use Python 3.12, run from the repository root and keep caches under the study directory. The released CSVs include the derived panels needed to replay the analysis without downloading prices. The package list is pinned to the Cloud run.

```bash
cd research/c18
mkdir -p .work
export TMPDIR="$PWD/.work" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=3
export NUMBA_CACHE_DIR="$PWD/.work/jit" MPLCONFIGDIR="$PWD/.work/mpl"
python -m pip install --no-cache-dir --target .work/deps -r code/requirements.txt
export PYTHONPATH="$PWD/.work/deps:$PWD/code"
python code/check.py
python code/run_state.py --target D --window W1b --date 2026-12-24 --draws 0
python code/run_state.py --target USDSGD --window W2 --date 2026-12-24 --csv
```

- The default 2,000 draws give paired year-refit 95% intervals. Zero draws print the same point estimates. Numeric probabilities use 0–1. Multiply `delta` by 100 for points. For the final row it is versus normal. For other rows it is versus the preceding row. `median_pct` is already a percent. Negative means USD down even when the market quotes EUR, GBP, AUD or NZD first.
- Built-in targets are D, DXY and all 17 bilateral codes in [current gaps](../tables/current_gaps.csv). A call reconstructs the pooled fit and selects the target for display. Each clock is its own model. Earlier queries use previous calendar years only and require completed exits. A state date must exist in the driver file. The saved panel stops at 24 December. The script never fills a later close with the last historical quote.
- `--family Y` sets M, Q and Y, `Q` sets M and Q, `M` sets M, and `any` sets none. This changes only the query indicators. Selection uses past annual anchors for each rule. `any` leaves all other query information intact. Level 0 always means the intercept fitted to all non-overlapping windows.

## Other targets and calendars

Supply an ordered, unique `date,close` CSV with ISO dates and completed NY sessions. The standard mode uses positive levels, log risk and signed simple percentage paths. `--invert` reciprocates the custom series first. `--units change` accepts signed levels such as a yield spread. It uses ordinary differences throughout and reports `median_change` in the input units. The standalone target has a common and own term, its own gap versus D in the linked block and close-only touches. It cannot reproduce the cross-sectional shrinkage of a saved bilateral.

```bash
python code/run_state.py --target my_prices.csv --window pre:3 --date 2026-12-24 --family Q
python code/run_state.py --target my_spread.csv --units change --window post:5 --date 2026-12-24
python code/run_state.py --target my_prices.csv --window my_windows.csv --sessions 3 --date 2026-12-24
```

- W1, W1b and W2 apply the study calendar. `pre:N` and `post:N` use N sessions into or out of the boundary for N from 1 through 15. A schedule CSV allows other window rules. Provide `entry,end,family` with one completed, non-overlapping interval per row. Family is exactly one of `any,M,Q,Y`. Entries are unique, a shared endpoint is allowed, there is at most one Y per year, and length is measured in rows of the daily driver calendar. Give the query horizon with `--sessions`.
- For a new date pass `--drivers my_drivers.csv` alongside a custom target. Use [drivers](../tables/drivers.csv.gz) as the schema. Supply the entire session history with `date`, the eight continuous flag distances, ten signed changes (columns in `design.FLAGS` and `design.LINKS`) and `dlog`, the signed one-session D log return in percent. Positive distances activate flags. Align to what was known by each close. Include at least 20 valid changes at the query, a positive risk scale and two completed annual anchors from 2005 onward. With short histories a residual can remain unavailable. Missing controls are neutral. Missing target paths are excluded.
- To extend the **pooled** study, rebuild the entire dated panel on a new cut, including the historical session calendar, broker tail, source switches and the exit purge. This utility does not fetch future quotes. The arbitrary-schedule and signed-level options are for standalone reuse only. They never entered the C18 search.

## Reproduce the analysis

The following sequence rewrites derived tables under this directory. The source panels and receipt manifest remain unchanged. On a cold run, the last inference step runs all 6,000 searches, each with every annual refit. Cached blocks are accepted only for an identical engine, features, outcomes, folds, boundaries and seed.

```bash
python code/scoring.py walk
python code/scoring.py current
python code/analysis.py
python code/support.py
python code/analog.py
python code/marginal.py
python code/scoring.py inference
python code/grades.py
python code/audit_model.py
python code/audit_search.py
python code/statements.py
python code/thin.py
python code/charts.py
python code/report.py
python code/check.py
```

The `marginal.py` output initially has a within-family q. Run it **before** inference. Only the joint `q` written by inference determines grades. `scoring.py nulls` may precompute the same searches. Inference still checks the count and assembles all three rules. Check outputs with ordinary Python assertions enabled.

### Verify inputs from raw sources

[Acquisition](acquire.py) takes predecessor source manifests from three immutable Git objects. In a shallow clone, fetch any absent pins from this repository without changing the checked-out branch. The separate codex-inputs tree at `129a27a53f0e26708a1ac8dec02e5ee4936073f6` contained history and UK macro files, with no additional NY FX panel.

```bash
git fetch --no-tags --depth=1 origin b02281d02cef6b4d55212afa5a958dc34f024bd7
git fetch --no-tags --depth=1 origin 81507be946392a27b3a2b0eb5dfbc2ec8766ed33
git fetch --no-tags --depth=1 origin ba4d863e9534369c48c5da76053eee7df9c95d18
python code/acquire.py
python code/design.py
python code/analysis.py
python code/audit_inputs.py
python code/audit_gaps.py
```

The [manifest](../tables/sources.csv) gives URL, retrieval time in UTC, byte count, HTTP status and SHA-256. There were 121 successful downloads. The unused Cboe file redirected and was not followed. VIX uses the dated Yahoo series. Vendor minute feeds expire and daily histories can change. The acquisition script stops if a fresh response differs from the manifest and saves the attempted receipts in `.work/replay_sources.csv`. Raw archives, credentials and caches are absent from the PR. Use the committed panels for a fixed-vintage replay. After a verified raw rebuild follow the analysis sequence above.

- The D10 NY session rule and Brent chain, D10b early decoders, signs, ranking and event tables, and C12 domestic rate rules and lag convention are carried into [feeds.py](feeds.py) and [design.py](design.py). The checks use matching D10b Dec24 and Jan windows, not a combined December–January return. Matched return errors are below 0.000000001 percentage points. The largest discrepancy against the prior rounded quote levels is 0.00000121%, in DXY.
- US CMT uses Treasury and H.15. Front spread is US 2y less the equal average of BoE nominal spot, Japan MoF 2y and Bundesbank WT3401 through 2004 or ECB AAA spot thereafter. The switch is excluded from changes. See [actual prints used](../tables/state_inputs.csv), including the one-day lag for foreign yields. [Coverage](../tables/coverage.csv) gives the last available print, which can be later than the one used. Current vintages are not real-time publication archives.
- Historical OANDA bars are stamped at the prior 17:00 NY open. Local date plus one supplies the close date. Timestamps are converted before adding the day. The December 2026 tail uses the eligible final NY hour and the last qualifying minute on the cut. AUD and NZD finish at 16:58 and TWD at 16:48. DXY ends at 13:00. Four Asia targets use dated ECB reference crosses and TWD uses H.10 historically. Earlier marks receive lagged controls. Reference paths can miss intermediate holidays. Only observed prints count toward their touches.
- The pre-2005 comparison preserves complete H.10 noon paths separately from NY paths. No synthetic pre-euro D. A missing required NY observation suppresses the basket, including the affected 20-return risk history. Late December 2004 CAD/NZD and 18 and 28 July 2008 SEK gaps explain the missing main-sample month-end rows. No fixing was spliced into a NY path.

## Interpret the files

| File | Reading |
| --- | --- |
| [Frozen rules](../frozen.md) and [current weights](../tables/basket.csv) | Signed simple percentage changes with fixed entry weights. EM uses 20 daily log changes, full covariance and square root of scheduled sessions. D's predictor history uses previous-close weights. |
| [Calendar](../tables/calendar.csv), [turns](../tables/turns.csv), [early clocks](../tables/early_clocks.csv) and [support](../tables/support.csv) | `planned` includes blanks. `n` counts observed windows. `Y ⊂ Q ⊂ M`. `ordinary` excludes M. The pre, main, early and late samples are 1990–2004, 2005–25, 2005–14 and 2015–25. The three grid CSVs are the non-overlapping inputs. Reuse of a boundary close does not reuse its return. |
| [Ladder](../tables/ladder.csv) and [contributions](../tables/contributions.csv) | Probabilities for lower close and first side are separate offset logits. Normalize first-side probabilities only if their sum exceeds one. The ridge mean shifts the baseline empirical EM median. Each feature’s point contribution is its logit contribution times the integrated logistic slope across that block. These sum to the actual block change and have no causal interpretation. |
| [Walk](../tables/walk.csv), [forecasts](../tables/forecast_history.csv.gz) and [masks](../tables/rolling_gates.csv) | Each January train up to 21 prior years with exits strictly before 1 January. `selected` uses the final retrospective mask. `online` learns from completed earlier test folds only. Mask bits 1/2/4/8/16 mean intercept, calendar, links, regime, interaction. The last two estimates compare to normal. The individual block comparisons always use the previous full rung. |
| [Walk scores](../tables/walk.csv) | Level Brier and natural log loss are lower-is-better. Positive gains denote improvement for all metrics. Payoff is (1−2p) × signed EM, without costs. Ridge payoff uses the signed predicted mean clipped to ±1 times actual EM. The common fit weights a date once, with half on D when available alongside other targets. The pool score averages targets within each date. All intervals sample whole years, preserving date dependence. |
| [Gaps](../tables/gap_events.csv.gz), [closures](../tables/gap_closure.csv) and [regimes](../tables/gap_regime.csv) | The 250 complete daily changes end before the 21-session measurement. Risk-scaled residuals use the preceding 504 values, minimum 420. A rich USD makes the hedge the weak leg. On cheap USD the target is weak. Positive net compression reduces the initial gap. Target and hedge shares are signed, conditional on first crossing. Half and full days are conditional medians. Censored paths stay blank. Spacing is applied before sign or single-flag splits. |
| [Directions](../tables/directions.csv), [flags](../tables/flags.csv), [interactions](../tables/interactions.csv) and [joint](../tables/joint.csv) | Sign zero is excluded from up/down comparisons. A flag exactly at its cut is off. The separate single-flag model pools unique month-ends with Q and Y increments. `increment` is the change in the on/off probability spread over the parent family. `increment_logit` is the coefficient tested. The joint copula uses observed marginals and current 63-session correlation. Equity direction during the outcome is unavailable at entry. |
| [Neighbours](../tables/neighbours.csv) and [matched dates](../tables/nearest_cases.csv) | Use expanding past means and SDs, eight complete values, and the closest 100 entries at least ten sessions apart. The 50 and 200 variants use the same ordering. Daily D inputs retain all candidates. Other assets retain the 200 selected dates and are never used to choose them. Missing returns reduce target counts. |
| [Marginal tests](../tables/marginal_null.csv), [model tests](../tables/placebo.csv) and [draws](../tables/null_draws.csv.gz) | Seeds 261226 through 263225. Shift the three nested calendar labels jointly by a nonzero offset within year. Independently permute intact linked and regime rows, keeping clocks and targets together. Refit interactions and gates. Model tests use one-sided Brier gains. Raw lift, sign, gap and single interaction contrasts are two-sided. Unsupported draws count against the claim. Plus-one p values. `search_p` uses the maximum over 300 model gains. Only joint BH over 3,549 measures survival. |
| [Grades](../tables/grades.csv), [claims](../tables/statements.csv) and [research JSON](../codex_research.json) | 228 target × window × layer statements, including path risk, evidence for and against, and a cancellation test. Calendar halves use the expected directional lift. Other halves use Brier gains. The JSON carries all 57 calendar claims, nine additional D layer claims and six explicitly descriptive diagnostics. Retention is global for each rule. A per-target grade cannot override it. |

### Owner's case book

[Thin cases](../tables/thin_cases.csv) is generated downstream. `anchor` identifies when the flags were observed. `family` is M, Q or Y, inclusive. `required` lets unlisted flags vary. `only` sets every other requested flag off. All five require one definition. There are 246 groups, including 37 empty groups, and 3,488 dated group memberships. They overlap. Blank dates denote zero groups.

- `n` counts matches. `D_n` counts observed D outcomes on the anchor leg. `D_down`, `D_coin`, `D_year_shuffle`, `D_draws` describe that sample. Replace D with any of the three pairs. Prefix `other_` for the other leg on the **same** matched months. The W1b and W2 percentage and direction columns always retain their chronological meaning. A W2 match conditions on information later than W1b. Read `takeaway` for the group and `case_takeaway` for the date.
- `coin` sums the exact fair binomial probabilities for counts at least as distant from half in either direction. `year_shuffle` preserves month, leg and cross-asset dependence, permuting 21 whole outcome years 2,000 times. It compares equally complete draws with a plus-one correction. A small fair-coin probability can coexist with a high year-shuffle probability if the calendar already favours that sign. Neither diagnostic adjusts for screening combinations.
- Separate `*_noon_pct` columns show all four H.10 returns at the two incompletely observed boundaries, January 2005 and July 2008. Those values never enter the NY counts. An offline rerun reads only these reference cells from the existing CSV when H.10 is unavailable. No regression, selection, nearest-date calculation or grade consumes the book.

## Verification and correction log

- [Source audit](audit_inputs.py) checks raw hashes and independently rebuilds the 63 NY D turns from broker timestamps, explicit covariance and unaggregated prices. [Gap audit](audit_gaps.py) solves the 250-observation least-squares problems directly. It checks 19 current sets of coefficients and z scores, 1,136 trigger dates and 1,132 complete D and USD/CHF closure paths. [Model audit](audit_model.py) uses a stacked SciPy fit for D and the three displayed pairs in 2005, 2015, 2025 and the current scenario. [Search audit](audit_search.py) reconciles all 3,249 marginal statistics and reconstructs 900 model gains on the first, middle and last draws of each rule with a separate shuffler, scorer and gate.
- [Offline checks](check.py) verify thresholds, chronology, path accounting, score levels, layer contributions, BH, grades, charts and links. They independently enumerate match membership and both chance measures for all eight target/leg combinations. The [63-turn audit](../tables/turn_audit.csv) and [fit audit](../tables/model_audit.csv) are retained.
- After the freeze, a duplicate S&P field stopped the snapshot writer. It was resolved without changing the inputs. Rounding noise at equal bp values was then removed and exact ties coded off, reserving neutral values for missing data. Preliminary results were discarded and the complete analysis rerun. The null cache is keyed by the actual design. The standalone series now uses its own residual against D and no arbitrary sample-size floor beyond the data needed to score prior turns.
- Later changes added independent checks, source and support details, signed-series and schedule input for standalone use, presentation and the isolated owner appendix. The additional noon columns do not repair the primary panel. No cut, penalty, rank, scoring rule or selection criterion was changed.
