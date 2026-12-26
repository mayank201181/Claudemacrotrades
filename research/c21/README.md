# C21 · US labour releases

The [release sheet](brief.md) gives the five decisions. The [verdict](verdict.md) covers what moved, what broke and which small samples deserve caution. [Completeness](completeness.md) records coverage by request. The [freeze](frozen.md) and [design](code/design.py) were committed together at `407ff05aa323c94b16fb4bcc27f48414e710acc5` before scoring. This directory is self-contained for the historical replay and the CSV update.

## Update one release cycle

Run from `research/c21/` with Python 3.12, NumPy 2.3.5, pandas 2.2.3 and requests 2.32.3. No external connection is required. The first command reproduces the snapshot. The second example shows the final update time, after services ISM. With unedited inputs it deliberately leaves future observations missing.

```bash
python code/run_lean.py inputs.csv --as-of 2026-12-26T03:45:00Z
mkdir -p .cache
cp inputs.csv .cache/updates.csv
python code/run_lean.py .cache/updates.csv --as-of 2027-01-07T15:05:00Z --output .cache/update.json
```

- Enter **first actuals** in the copy of [inputs.csv](inputs.csv). Keep ID, units, reference month and source attribution. Use the actual publication time if the schedule changes. Both release and poll clocks require a time zone. Polls must be known at the evaluation time and strictly earlier than the print. For a changed poll update both `consensus` and `poll_utc`. Do not fill unknown polls with zeros.
- IC, continuing claims, ADP and payrolls are in thousands. JOLTS is in millions. All rates are percent values, so enter 4.1 for U3 and 0.3 for earnings. Enter ISM **employment** and Dallas employment as index levels, Challenger cuts as y/y percent. Update each row as new information arrives. Empty actuals, later data and relative inputs without their own polls are excluded. The latest eligible post-survey claims replace earlier readings of the same type. The two survey-week observations remain fixed.
- The result has `updates` for the clock and poll audit and `forecasts` for all 15 rules at both information points. Filter on `reference: true`, the returned reference point, and `closed: false`. A mechanical direction needs strict passage of the gate. Only an A-rated reference may populate `approved`. The grade, historical hits and calibration stay fixed throughout this cycle. An already released target is closed. It can still supply news to a subsequent target. A later poll applied to the day-26 panel is a sensitivity holding inputs fixed.
- [leans.json](leans.json) stores the dated desk snapshot. Its `lean` and `p` are the accepted call and its probability, so all five have null probability. Underlying rule directions and conditional counts are separate. [codex_research.json](codex_research.json) has the evidence cards. The updater writes a separate JSON only if requested.

## Replay and audit

```bash
bash code/rebuild.sh
python code/check.py
```

The [replay](code/rebuild.sh) starts from the committed first-print, feature, vintage and event-window extracts. It rebuilds the walks, joint false-discovery adjustment, conditional counts, market summaries, scenarios, JSON and figures. The captured [joint events](tables/joint_dates.csv) feed the simultaneous revision diagnostic and are also regenerated from the event windows. No full market tape is committed. The [checks](code/check.py) validate the C20 engine digest, selected ALFRED data hashes, order of publication, signal thresholds, prior-only odds, empirical hits, pooled q values, first-hour returns, overlap clocks, revision sums, CSV update paths, JSON fields and document links.

| Question | Starting points |
|---|---|
| Which survey and what time? | [Calendar](tables/calendar.csv), [latest ISM dates](tables/ism_dates.csv), [history with archive rows](data/events.csv), [calendar cross-check](tables/crosscheck.csv), [exceptions](tables/exceptions.csv) |
| What was known? | [Signed observations](data/features.csv), [used clocks](tables/input_clocks.csv), [exclusions](tables/timing_exclusions.csv), [current values and scales](tables/current_inputs.csv), [prior BLS vintages](tables/prior_vintages.csv) |
| What did the rules do? | [Every decision](tables/walk.csv), [scores](tables/scores.csv), [grades](tables/grades.csv), [directions](tables/directions.csv), [probability calibration](tables/calibration.csv), [baselines](tables/comparisons.csv), [current rules](tables/today.csv) |
| Where did a result change? | [Breaks](tables/breaks.csv), [direction and dates](tables/direction_breaks.csv), [each year](tables/by_year.csv), [month](tables/by_month.csv), [large misses](tables/large_calls.csv), [scale](tables/scale_by_era.csv), [vintage comparisons](tables/vintage_pairs.csv) |
| How unusual? | [One test family](tables/placebo.csv), [thin samples with dates](tables/thin_cases.csv), [perfect samples](tables/perfect_cells.csv), [joint reports](tables/joint_dates.csv), [negative first prints](tables/negative_all.csv) |
| Was the market moving? | [Event clocks](tables/market_times.csv), [window endpoints](tables/market_windows.csv), [drift](tables/drift.csv), [release-level calls](tables/market_reference_events.csv), [directional outcomes](tables/market_calls.csv), [ordinary events](tables/market_ordinary.csv), [aligned versus contrary](tables/pricing_outcomes.csv) |
| What changes next week? | [Analytical thresholds](tables/thresholds.csv), [one update at a time](tables/single_updates.csv), [combined updates](tables/scenarios.csv), [updater](code/run_lean.py) |

## Optional public source reconstruction

The [source register](tables/sources.csv) pins the FF archive, public mirrors, official sources and git objects. C19 contributes dated regional data and price source references. C20 supplies the unmodified engine, selected first releases and price source references. The two supplied survey files come from `codex-inputs` at `7347b50e9ea982b251341c058608c93cbc1b2d0a`. No data branch is modified.

For the raw-data path the pinned git objects must exist locally. It also uses openpyxl 3.1.5 and pyarrow 20.0.0. First run `python code/sources.py`. The [ALFRED manifest](data/alfred_queries.csv) contains every query, vintage, selection count and digest for [the normalized cells](data/alfred.csv). The normal replay verifies these offline. To repeat that extraction, `python code/alfred.py --queries` emits the URL map. Put each public CSV or its table rendering in `.cache/alfred/<query>.txt` and use `python code/alfred.py --snapshot`. This step requires all responses. No key is needed.

```bash
python code/events.py
python code/wires.py
python code/features.py
python code/strikes.py
python code/context_inputs.py
python code/federal.py --extract
python code/market_download.py
python code/market_windows.py
bash code/rebuild.sh
```

These optional steps depend on external availability. [ISM headings](data/wire_employment.csv) and [strike snapshots](data/strike_vintages.csv) record their own URLs and checksums. The [federal claims extract](data/ucfe_proxy.csv) carries its own 29 November 2026 commit stamp, URL and raw chart digest. Only plotted points that exactly recover a Saturday and an integer count are included. The [market register](tables/market_sources.csv) records raw file hashes including explicitly empty responses. Rolling vendor windows can expire. The saved [coverage](tables/market_coverage.csv) and [clock comparisons](tables/market_clocks.csv) document which price series were actually used.
