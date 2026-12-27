# C45 · Europe and Asia release research

**As of 27 December 2026 at 00:17 UTC, 08:17 Singapore.** There are seven displayed polls and no active direction. Seven other numbers need a verified poll. Start with the [14-row desk sheet](brief.md) or the [evidence and decision thresholds](verdict.md). All live calculations are relative to the survey for the same release, field and period.

| Question | Files |
|---|---|
| What is due, and which clocks disagree? | [Calendar](tables/calendar.csv), [raw candidates](tables/calendar_checks.csv), [issuer comparisons](tables/schedule_audit.csv) |
| Which calculations were fixed in advance? | [Freeze](frozen.md), [rules](code/design.py), [dated inputs](code/features.py), [C20 engine](code/lean_engine.py), [scoring](code/score.py) |
| Which rules survived? | [Scorecard](scorecard.md), [directional outcomes](tables/reference_sides.csv), [breaks and small cases](exceptions.md), [all tests](tables/placebo.csv) |
| Did the survey or market move? | [Survey changes](tables/survey_days.csv), [European inputs](europe.md), [Asian inputs](asia.md), [market evidence](markets.md), [pricing by release](pricing.md) |
| What is machine readable? | [Decisions](leans.json), [research summaries](codex_research.json), [update template](inputs/update.csv), [scope and missing data](completeness.md) |

## Update from a CSV

Run from this directory with Python 3.12, pandas and NumPy. The updater works offline. The included blank form reproduces the dated sheet. It leaves the saved study unchanged. Use a copy of the form for new measurements. Assumed prints require explicit scenario mode.

```sh
python -B code/run_lean.py inputs/update.csv --explain
python -B code/run_lean.py --scenario --actual es=3.9 fr=3.1 --release ea ec --explain
python -B code/run_lean.py --scenario --actual es=3.9 fr=3.1 de=3.1 --release ea ec --json
```

The first scenario leaves both euro releases pending. It shows 2.9% as the first German tenth for headline upside and 3.0% for core. In the second, headline is above with probability 0.6944 and core above with 0.5294. These numbers use the **original** national polls. The scenario flag and simulated cutoff travel with each JSON record.

- `--template` writes the CSV header and calendar defaults to standard output. `--release` accepts the IDs in the first column. An unchanged row retains its published survey. A blank consensus means unavailable. Keep units and reference periods exactly as printed. Numbers are percent units, index points or thousands, without symbols. `actual` is the first reported figure, never the error.
- For observations since the cutoff, pass `--as-of` with a zoned timestamp and supply `time_utc` for the release, `poll_utc` for the last actual observation of its forecast, and `source` for provenance. Use ISO 8601 with a Z or explicit offset. Give each changed poll its own new timestamp, strictly before that release. Retain the names of both sources if the print and survey differ. Future observations are rejected outside scenario mode. Check a revised schedule before entering a result.
- `es`, `fr` and `de` are national CPI. `ea` and `ec` are headline and core euro HICP. Enter each national print against its own survey. A missing country cannot be treated as a match. The explanation can hold pending countries at their polls to calculate a **threshold only**. A blank edge in the [grid](tables/euro_grid.csv) means the clipped German contribution cannot reach it. `it` requires a verified Italian release time. The December selling-price survey is presently too late.
- For the Länder, fill every published `state_` row with its observed time. The explanation counts triplets within the **supplied** batch only. A partial entry can change which tied states come first. For the Philippines enter the headline poll on `ph` and both `low` and `high` on `ph_mid`, with the range announcement clock. Leave its `actual` field blank. A midpoint alone is rejected. Replace instructional source text with the dated citation on any new input. For China, `nbs` takes the official headline and its own poll. The new orders and EPMI rows take actuals and separate publication clocks. A simultaneous `nfp` cannot determine Canadian jobs.
- The update covers this release cycle. It recomputes the walk to that point from the frozen inputs, without changing grades or selecting another rule. `status` distinguishes pending, printed and overdue without a print. On printed rows `lean` refers to the pre-release calculation. `checks`, previous values, clock-conflict flags and market evidence describe the original packet. `rules` includes mechanical diagnostics. Only a passing reference can set the outer `lean`. `p` is null on abstention. History counts cover both signs when silent and the active sign when called.

## Replay and checks

Tested on Python 3.12.14 with [these dependencies](requirements.txt). Linux supplied the IANA time zones. The offline replay uses the published monthly inputs, observed market changes and dated source extracts. It has no external requests. The default creates a temporary copy under `.cache/`, reruns the walks, tables, price comparisons, figures, brief and JSON, then compares file digests. It does not overwrite the published versions.

```sh
python -B code/replay.py
```

- `python -B code/check.py` checks the task and freeze digests, 14 target clocks, historical strict inequalities, survey snapshots, raw scales, direction probabilities, both rewalks, all score rows, pooled q values, every small and broken case count, the 242-row euro grid, tied states, missing and late observations, BSP range scenarios, document links and JSON parity. `python -B code/market_checks.py --report` also exercises rolls, gaps, sessions and the displayed coverage table. Assertions must be enabled.
- The [post-country comparison](tables/post_country_summary.csv) holds all national calculations fixed and evaluates the resulting correction against each target’s latest observed pre-flash poll and its primary archive on identical dates. The 24-date sample needs only a late poll, the paired subsets also need an earlier poll from the same provider. Leave-one-out savings omit one observation from that MAE calculation without refitting. This descriptive check was added after scoring and has no effect on the selection or the pooled tests.
- The [original freeze commit](https://github.com/mayank201181/Claudemacrotrades/commit/f330826d128f86c602e19477be4f71461cebd083) preceded scoring. The task passed its supplied SHA-256 on fetched main `9c165acd67e6403f3b6f64e9d5028fac84828e91`. The target panel, scoring file, rules, feature construction, method and copied C20 engine are unchanged from that commit. Subsequent work added public history and vintage checks, the discontinued private flash PMI diagnostic, market coverage, output scripts and tests. The [published scores](tables/scores.csv) use the expanded, fixed input set.
- The [input change log](tables/input_changes.csv) reconciles the initial and final panels. A Chinese source switched from new orders to output in July 2024. Nineteen values were replaced from independent evidence and five unverifiable rows removed. Rice coverage changed 11 already present retrospective Korean food observations. Three December policy clocks were tightened and two additional BSP reports were recovered. European additions preserved every previously observed value and time. With the freeze commit available, [input_diff.py](code/input_diff.py) verifies the unchanged files and regenerates this audit without reading scores.
- `panel.csv` has one row per release, month, model and run. `run=ex2020_21` drops those years before recomputing the walk. `clocks.csv` gives each available input used in the full run with its source, vintage, actual, component and target time. An unscaled component without enough history never supplies a market start. A direct input there is in its original units. `triggers.csv` converts current gates back into required values. All thresholds operate on full precision.
- In [scores](tables/scores.csv), `side=both` includes every eligible abstention in MAE. Above and below use only their own calls. `always_above` and `always_below` use those same call dates. `repeat_n` counts the gated previous-error calls on them, `raw_repeat_n` the nonzero lagged signs without the gate. `raw_repeat_mae_paired` includes available zero lags. A first print exactly on consensus is neither a hit nor an opposite sign. [Annual rows](tables/annual.csv), [calibration](tables/calibration.csv), [concentration](tables/concentration.csv) and [vintage pairs](tables/paired_vintages.csv) are separate. No diagnostic can promote a call.

## Sources and optional raw rebuild

[Calendar receipts](inputs/sources.csv) include file IDs, dated observations or bounds, precise locations and SHA-256 hashes. The [raw observations](inputs/events.csv), [other indicators](inputs/indicators.csv), [states](inputs/states.csv), [survey snapshots](inputs/poll_vintages.csv) and [other euro snapshots](inputs/euro_poll_vintages.csv) preserve the series definitions. The project calendar is pinned to the nextdays-data snapshot at 22:23:11 UTC on 26 Dec. The staged calendar and Philadelphia Fed workbook are from codex-inputs `7347b50e9ea982b251341c058608c93cbc1b2d0a`. The [issuer calendar](../../countries/calendar.csv) is the main-branch file at the task commit. A retrieval timestamp can be later than the analysis cutoff when verifying an already published record.

| ID | Use and limitation |
|---|---|
| FF | [Pinned ForexFactory](https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv), headerless UTC. French and German FF fields are monthly. An annual target requires its own poll. A German end-of-day sentinel remains a bound unless independently timed. |
| XAU, INV | Calendar mirrors with displayed actual and forecast, Asia/Singapore and fixed UTC−04 respectively. Match the monthly tag and, for European flashes, the FF release date. First-issue status is less secure than in a contemporary capture. |
| TV, FXS, ND, MFB | TradingView, FXStreet, project calendar and Myfxbook. A dated release-week first print can supersede a later revised actual. The TV forecast can remain paired with that first print. MFB identifies currency rather than country, requiring an independent Spanish event match. |
| Obeya, Trading Economics | Same-provider survey pairs only. An event after a leader needs an actual snapshot before the target, with no populated actual. The separate Trading Economics forecast field is excluded. Provider overlap is retained. |
| EIA and ECB | [Local Brent](inputs/oil.csv) averages common quote days 1–17 over the prior month's matching window. The fixed availability bound is day 25 at 23:59:59 UTC. Historical prices are a market proxy without a complete first-vintage archive. |
| Public supplements | [European prices](inputs/euro_sources.csv), [euro survey files](inputs/euro_poll_sources.csv), [Asian data](inputs/asia_sources.csv), [markets](tables/market_sources.csv). Source-specific corrections, clock bounds and backfills are in the regional notes. |

The raw rebuild is optional and needs the named Git objects plus the exact archived receipts. Mutable source URLs can change. Work from a fresh copy if rebuilding. A checksum failure is reason to retain the published inputs. The offline calculation has no dependency on today's upstream values.

```sh
python -B code/fetch.py
python -B code/calendars.py
python -B code/schedule_audit.py
python -B code/prices.py
python -B code/base_data.py
python -B code/payrolls.py
```

For the other feeds follow [Asian rebuilding](asia.md), [European rebuilding](europe.md) and [raw market bars](markets.md). Use `code/score.py` to rebuild the panel before extracting bar windows. Use `python -B code/replay.py --in-place` to regenerate the derived reports when intentionally rebuilding the packet. `openpyxl`, `xlrd`, `holidays` and `pyarrow` are needed only for raw or supplemental rebuilds, with versions in those notes.

[Issuer and archive conflicts](tables/exceptions.csv) include duplicate events, reference-month mismatches, unsupported clocks and divergent prints. In particular the 8 Aug 2014 Canadian first release was +0.2k, superseded by a +41.7k correction on 15 Aug. The code keeps the initial observation. The independent [US payroll vintage check](tables/nfp_first_check.csv) agrees on 237 of 238 paired changes. April 2020 differs by 37k, with the same surprise sign. India was named in the source-search instruction only. [Dated India surveys](inputs/india_surveys.csv) cover 162 distinct CPI months and have no C45 decision.
