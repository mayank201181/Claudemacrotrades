# Reproduce C02

Run from the repository root with Python 3.12 and [the environment versions](requirements.txt). The source pins and the forecast horizon are intentionally fixed. Use an empty run directory for an independent replication.

```bash
python -m pip install -r research/c02/code/requirements.txt
scratch=$(mktemp -d)
python research/c02/code/evaluate.py --cache "$scratch/cache" --work "$scratch/run"
python research/c02/code/validate.py "$scratch/run" --cache "$scratch/cache"
python research/c02/code/report.py --work "$scratch/run"
python research/c02/code/report.py --work "$scratch/run" --check
```

For a cache prepared from the [manifest](../manifest.json), add `--offline`. The script reads the staging README first and verifies every byte against SHA-256 before parsing. A missing file, changed download, redirected request or changed specification fails closed. Use a separate scratch directory outside the repository. Nothing authenticates, runs a database query or changes a remote.

The five staged files are necessary but insufficient for the payroll and claimant targets. The archive therefore includes the locations, dates and hashes of publicly accessible supplements. All required downloads use fixed public GitHub commit URLs. No original archive or individual forecast-error ledger is committed. [Bank of England citations](boe_private.csv), [tariff and excise schedules](../definitions.md) and the [COICOP map](cpi_map.csv) are fixed inputs. Third-party calendar observations and archived statistical extracts can contain subsequent corrections. Original sources retain their terms. Staged material contains public sector information from ONS and DESNZ licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

The command `validate.py` rechecks input digests, runs five tests on fabricated data, reproduces development predictions with the independent program `verify_development.py` and calls `verify_metric.py` on the saved ledgers. A program error raises an exception. The three `FAIL` entries in `checks.csv` document unresolved source limitations. New runs have their own timestamps and commit references. The recorded pass is identified by [its receipt](../receipt.json).

The report renderer reads saved summaries only. It rebuilds every marked table in [results.md](../results.md) and the contribution figure. The editorial interpretation, calendar quotes and source notes are fixed to the cut in that report. From the repository root, `python research/c02/code/report.py --check` checks the published tables and chart without downloads or recalculation of forecasts.

## Original sequence

1. [Register the definitions and candidates](https://github.com/mayank201181/Claudemacrotrades/commit/75793441b8b5f5502698130b1a942fc4b8de1ff1), including the input hashes. The two files remain immutable.
2. [Commit the programs](https://github.com/mayank201181/Claudemacrotrades/commit/b667df18c50491ed79db51fff9b65f06c24159f3) and run `--stage development`. This stage stops at December 2023. The [development lock](../development_lock.json) records ledger hashes, winners and implementation hashes before the final pass.
3. [Commit the lock](https://github.com/mayank201181/Claudemacrotrades/commit/3fd15a9d1f262a2886da4cebeb996f270cb9f1de) and run `--stage holdout` once in the same work directory. Exclusive stage markers prevent a second pass in that directory. The default `--stage all` does both stages in order in a new replication. Never combine output from different runs.
4. The script saves `development.csv`, `holdout.csv` and `points.csv` before calculating the final tables. To reconstruct tables after a reporting interruption, use `--stage summary --work "$scratch/run"`. This reads the saved ledgers and validates their hashes. It does not call a model. `verify_metric.py` is an independent implementation on those ledgers.
5. Machine precision and environment versions can affect exact byte hashes. Compare numeric values to tolerance when using a different platform. Calendar references here are monthly period ends. The date of each revision is indexed by the incoming flash month in the ledgers and `variants.csv`. `nowcast.json` identifies the revised observation month as `reference_end`, October 2026 for the November flash.

## Output guide

| File | Contents |
|---|---|
| `nowcast.json` | Primary forecast, predictive limits, time and unit, winning comparator, holdout label and test |
| `variants.csv` | Live forecasts of all 86 target and model combinations including benchmarks and diagnostics |
| `scores.csv` | All combinations in development, development excluding the specified pandemic window, full, full excluding that window and holdout |
| `components.csv` | Monthly class forecasts, shares, base effects, contribution bridges and reconciliation for each CPI aggregate |
| `cpi_slices.csv` | Performance on reset and non-reset holdout months and historical Novembers |
| `paye_slices.csv` | Supplemental payroll comparisons, including every adjacent pair and the most recent dated snapshots |
| `wage_slices.csv` | Matched holdout months with archived three-month pay readings, also scored against latest LMS |
| `revisions.json` | Pre-holdout vintage discrepancies, measured independently of model choice |
| `details.json` | Live pay bridge, labour and payroll decomposition, CPI inputs and source agreement |
| `receipt.json` | Original run timestamps, versions and input, output and code digests |

The `hit` column scores down, unchanged or up at published precision. `hit_raw` uses unrounded forecasts. A positive `dm` favours the row over `best`. `locked` uses the development winner, and `locked_p` compares against that fixed selection. `bh_q` spans all 27 non-benchmark holdout rows. `loo_wins` counts individual month deletions that still leave the forecast ahead of the best benchmark. A positive `loo_worst_mse_gap` means every deletion preserved that result. `coverage68` is realised prequential coverage on the `interval_n` eligible dates. Blanks denote unavailable comparisons, including tests against an identical series. `paye_revised_proxy` and the two `_latest` targets are diagnostics. None substitutes for the requested release.
