# C19 reproduction and update guide

All commands below run from `research/c19/`. The tested environment is Python 3.12, pandas 2.2.3, NumPy 2.3.5 and openpyxl 3.1.5. The offline update, numerical checks and chart renderer use pandas and NumPy plus the standard library. The original Excel readers also use openpyxl. No database, account or credentials are used.

## Update the December survey month

The [input file](../inputs.csv) is a fixed calendar, in UTC. The [full current table](../tables/current.csv) is the human-readable version with Singapore clocks, previous values, changes, poll differences, ISM equivalents and the separate context series. Only the input file drives the update.

```sh
python -B code/run_lean.py inputs.csv --as-of 2026-12-26T03:45Z
python -B code/run_lean.py inputs.csv --as-of 2026-12-26T03:45Z --own-sd --all
```

- For updates, copy the template to `updated.csv` here. Enter the new `actual` on the corresponding row. Set `consensus` to the dated pre-print poll if available, including the current ISM polls. Keep input keys, sector and UTC clocks intact. Leave unknowns empty. Zero is an observation.
- Dallas manufacturing is the general business activity index. Its five components are optional. Dallas services is **revenue**, with employment a separate input. Chicago is one shared row. The M ISM actual becomes the manufacturing surprise for S. The service activity proxies reuse the corresponding revenue or activity values once. Richmond components identified as revised in the template only reach the revised run.
- `vendor_reference` is for scenario arithmetic and does not become a poll. The program uses the entered poll column. No scheduled print is imputed. The primary output is the first-print ridge. `--all` includes the component rules and revised-data sensitivity. `--own-sd` uses the frozen alternative interpretation of the gate.
- Run `python -B code/run_lean.py updated.csv` at the desired time, or use an explicit offset-aware `--as-of`. A future actual is an error unless `--scenario` is specified for a hypothetical path. After a release time a missing headline prompts a warning. A published target no longer receives a pre-release forecast. Keep the completed manufacturing row in the file for services.
- The first actual from that sector’s pending headlines switches the probability lookup from the day-26 calibration to the last-pre-ISM calibration. Intermediate releases have no independently estimated conditional probabilities. The raw linear correction still uses exactly the inputs provided. A changed schedule requires a new calendar build. There is no live price or calendar feed.

## Verify a checkout offline

```sh
python -B code/check.py
python -B code/regional_vintages.py
python -B code/regional_wires.py
```

`check.py` reconstructs the input cutoff, means, sample SDs and signals from the dated CSVs. It solves each annual pooled regression independently with an augmented least-squares system, checks both sets of forecasts, probabilities, scores, multiplicity corrections and date ledgers, then exercises the CSV update and market signs. It needs neither a Git history nor the raw downloads. `--numbers-only` skips document checks. `regional_vintages.py` reconstructs the selected observations from the compact query ledger. `regional_wires.py` checks the estimate selection and timing rules.

## Rebuild the tables and charts

The research replay uses read-only Git objects. Fetch the relevant branches in the same clone if they are missing. Pinned objects are the [task commit](https://github.com/mayank201181/Claudemacrotrades/commit/a28803bcdddeea3c71127f76d978b07bfe0467f2), [survey input commit](https://github.com/mayank201181/Claudemacrotrades/commit/7792980b2258142f7fba1bf44e82f86581b2423a), [D12](https://github.com/mayank201181/Claudemacrotrades/commit/4cda3f50f4bffda443337e70f429acc256d8f292) and [D12b](https://github.com/mayank201181/Claudemacrotrades/commit/5d029abea1c24619fb5ced2683fc6d3b383eecb8). The supplied task SHA-256 is checked before the archive reader proceeds. The standard rebuild uses the supplied dated regional evidence and market event ledgers. Public mirrors and GitHub archives are downloaded as needed into the ignored `.cache/`. The experiment regenerates the original `inputs.csv`, so keep live edits in a separate file.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B code/regional_vintages.py
python -B code/regional_wires.py
python -B code/regional.py
python -B code/regional_checks.py
python -B code/experiment.py
python -B code/robustness.py
python -B code/markets.py --saved
python -B code/details.py
python -B code/paired.py
python -B code/overlap.py
python -B code/poll_risk.py
python -B code/charts.py
python -B code/check.py
```

For the independent wire and calendar audits run `python -B code/evidence.py`, `python -B code/evidence_clocks.py` and `python -B code/evidence_polls.py` before the rebuild. The wire reader parses string tokens without loading executable pickle objects. To recheck every dated excerpt against its public source use `python -B code/regional_wires.py --refresh` and `python -B code/regional_vintages.py --refresh` where those hosts are accessible. Use the supplied ledger if the archive cannot serve the exact vintage. Modern observations cannot replace it.

For full market replay substitute `python -B code/markets.py` for the saved command. This rebuilds bars, checks independent market clocks and reconciles D12/D12b. Daily and intraday Yahoo archives can expire. The saved command checks that release clocks and anchors still agree with the predictions, then recomputes every market aggregation and the tables in [markets.md](../markets.md). It never fetches prices. For a standalone refresh of the figures run `python -B code/charts.py`. The SVG files contain no remote assets.

## What is frozen and what changed

[Commit e49e300](https://github.com/mayank201181/Claudemacrotrades/commit/e49e300c05c1efacdf13d5c10135d0fc1b261d00) records [the specification](../frozen.md), original estimation, scoring, randomisation, market and update code **before scoring**. The later changes are visible in the next commit. No predictor was added to the ridge, no penalty or band was selected from the scores and no outcome determined which calendar or vintage to keep.

| Area | Subsequent work |
|---|---|
| Timing and actuals | Corrected the October 2019 Empire holiday and the initial June 2022 Richmond reading. Flagged September 2020 Chicago as a bound. Applied the earlier 09:25 ET manufacturing cutoff on 3 August 2015 and a later 10:00 ET bound when it enters services. The separate June 2014 archived-value replay retains the other corrections. |
| Coverage | Added dated first-vintage district observations, field-specific component clocks and first-release estimates to blank cells. Separated calendar polls, explicit release estimates and automated vendor fallbacks. The service district own-poll rule still lacks an estimable history. Filled December NFIB and flash blanks and added paired source checks. |
| Implementation | The alternative forecast scale requires nonzero dispersion as frozen. The initial implementation allowed a zero denominator after twelve identical 2009 services forecasts. January 2010 now leaves the poll unchanged under that gate. The primary target-surprise gate was unaffected. The update reader distinguishes vendor references, first and revised fields, and blocks stale target forecasts. |
| Attribution and markets | Refit the same omissions and repeated descriptive tables under the second gate. Checked clocks against cash and futures data, excluded holiday gaps and tested contract rolls and the influence of individual dates. An uncertain time for the latest release leaves drift missing. |
| Additional diagnostics | Applied the existing unanimity definitions at day 26. Added same-cell revision comparisons, other polls, calendar-only and vendor checks, year-block uncertainty, exact sign nulls, decomposition of errors by sign, component scenarios, a paired comparison with the districts omitted, poll sensitivity and checks for overlapping USD announcements. These are labelled diagnostics and do not change the live rule. |

## Table guide

All tables are under [tables/](../tables). `month` is the **survey month**. `year` is the **release year**. M and S mean manufacturing and services. Unless a file explicitly concerns both, `first` excludes the district history workbooks and `revised` uses the dated revised histories where available. A revised feature can affect either sector through the common pooled fit. Input availability and the first announcement are distinct. Time bounds protect against look-ahead but cannot turn revised data into first prints.

| Purpose | CSV stems |
|---|---|
| Calendar, timestamps, primary data and exceptions | `calendar_sources`, `crosscheck`, `exceptions`, `evidence_*`, `regional_*`, `target_history`, `timing` |
| Forecast audit | `features`, `annual_fits`, `warmup`, `predictions`. The forecast field contains the raw estimate before gating. The pending December row is excluded from scoring. |
| Accuracy and reliability | `scores`, `calibration`, `breadth`, `ablation`, `paired`, `paired_dates`, `directions`, `grades`, `placebo`, `uncertainty` |
| Secondary threshold | `own_sd` is its scorecard. Companion tables use `own_` prefixes, market tables use `_forecast`. Predictions hold both versions. The two thresholds share the same raw estimates. |
| Prior calendar and vintage checks | `as_archived`, `vintages`, `matched_scores`, `matched_changes`, `matched_predictions`, `today_poll_checks`, `poll_sensitivity`, `poll_sensitivity_dates` |
| Exploratory patterns and other releases | `combinations`, `combination_dates`, their `snapshot_` counterparts, `combination_breadth` and `context_*`. Each ancillary release is a separate one-input diagnostic. |
| Current and scenarios | `current`, `today`, `today_inputs`, `today_contributions`, `early_history`, `early_polls`, `flip`, `flip_joint`, `scenarios`, `live_targets`, `live_state`, `live_bands` |
| Market moves | `ridge_dates` joins first-print calls to signed moves. `market_events` holds raw moves. `market_payoff`, `market_pricing`, `market_splits`, `market_uncertainty` and `market_influence` provide conditional summaries. `market_overlap` and `market_overlap_events` identify contemporaneous USD news. Other `market_*` files document time and source checks. |

- `gain` is consensus MAE less adjusted MAE, in ISM points per release. Positive is better. `*_on` restricts to calls. `available` counts raw estimates. A valid forecast needs a usable scale to trigger. Signs count a tie as a non-hit. `stated` and `brier` are for the called side. `p_above` and `brier_above` use all dates with that probability. Band −2 is at or below −1 SD, −1 is between −1 and −½, 0 spans both half-SD endpoints, and +1 and +2 are the mirror cases.
- `out` counts published headlines, `used` counts standardisable levels. `poll`, `move` and `equiv` classify disagreement against the district poll, the previous print and the ISM poll after level conversion. `cost_of_removal` is full gain less gain after annual refits excluding that input. Dropping a manufacturing-only input can affect services via the common slopes.
- `first`, `matched_revised` and `revised` in the matched files separate changing usable values from changing coverage. `*_poll` changes the ISM target poll on its overlap, keeps FF elsewhere and recomputes all histories. `calendar_only` deletes additional wire estimates, `vendor_proxy` fills missing polls only with identified vendor figures and `richmond_ff` restores the disputed Richmond print. The same-month manufacturing surprise for services changes when its poll changes.
- `paired.py` replays the omission of all four district terms with first prints. The final fits reconcile to the two ablation files. The early replay applies the same coefficients to day-26 data. `added` and `removed` describe calls as districts enter the fit. `same_call` excludes simultaneous no-calls. `increment` is the improvement from districts per row in the indicated subset. `contribution` divides that subset’s total improvement by all releases in the period. `raw_increment` omits both gates. Paired percentiles resample 10,000 whole-year blocks of the same differences. TY moves are signed for each fit on its own call dates. These conditional comparisons are descriptive.
- `poll_risk.py` perturbs one early ISM poll at a time by up to 0.2 or 0.5 points. The ridge is linear in that poll conditional on the available basket. The endpoints therefore bound the issued sign, including neutrality. The past fit, past gates and other months stay fixed. `outcome_can_change` includes movement to or from a tie. This sensitivity does not measure historical poll drift or reconstruct missing vintages.
- The 56 primary p-values cover both sectors, both statistics, both vintages and the four baselines. `q_all` covers 1,056 tests with both thresholds, both stages and all splits. Each sector shares the same 10,000 within-year permutations. The primary gate uses `q_primary`, the alternative uses `q_all`. Comparators, dates and the search space never change between shuffles. Unanimity and context results use separate exploratory families.
- The uncertainty tables draw 10,000 samples of **whole release years** with replacement. They keep issued forecasts fixed and report 5th and 95th percentiles. Market bounds require at least three observed years. These are descriptive sensitivity intervals, without a multiplicity adjustment. The exact hit-count check instead convolves the within-year null distributions under draws without replacement.

## Reuse

`engine.py` isolates prior moments, pooled annual refitting, standardisation, gates, calibration, period masks and loss functions. `chance.py` separates randomisation and false-discovery adjustment from the calendar. For a new release family, provide a regular monthly target series and a new dated predictor adapter, replace the ISM-specific weighting and feature definitions, and set the release window explicitly. Preserve vintages, missingness and native units. `markets.py` accepts a signed event side separately from its bar readers. No ISM coefficients or forecast probabilities carry over automatically.
