# Reproduce the consensus comparison

Run from `research/c02/consensus/`. The original run used Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, an English month-name locale and the Europe/London time zone database. The independent verifier uses only the Python standard library. No authentication, data staging or model fitting is required.

## Check the published output offline

```bash
python code/verify.py .
python code/test_score.py
python code/score.py --check
python code/report.py --check
```

[The registration](../manifest.json) fixes the six primary series, [C02 receipt](../../receipt.json), two original ledger hashes, source manifest, event calendar, quote panel, extraction programs and [definitions](../definitions.md). The [comparison receipt](../receipt.json) records scoring times, the program digest and all five output hashes. Source choices were committed in [871fd20](https://github.com/mayank201181/Claudemacrotrades/commit/871fd20d0094efa72b859435e4d8b687b2f6a0e5). [f9586d8](https://github.com/mayank201181/Claudemacrotrades/commit/f9586d8f43bb8ce3274ccdbd9cdb948ee96b940a) committed the scoring program before comparison.

The recorded comparison read `development.csv` and `holdout.csv` directly from the original C02 run. To repeat with those files, append `--ledgers /path/to/saved/run` to the `score.py` and `verify.py` commands. Both check the byte hashes first. The full ledgers stay outside the repository.

For a public replay, the only C02 inputs to scoring are six exact text columns of [monthly.csv](../monthly.csv) in their original row order. These are `month,target,actual,model,model_id,split`. Their joint digest was registered before the forecast and survey data were joined. No saved consensus, loss, hit or timing column is used to reconstruct the forecasts. All comparisons are rebuilt from the frozen [observations](../observations.csv). The program fails on a changed input.

## Check the raw calendars too

```bash
workdir=$(mktemp -d)
python code/score.py --check --cache "$workdir/raw"
python code/verify.py . --cache "$workdir/raw"
python code/score.py --out "$workdir/comparison" --cache "$workdir/raw" --offline
python code/verify.py "$workdir/comparison"
```

The first command after directory creation downloads all 250 [pinned files](../sources.csv) without redirects into the external cache. Supply `--offline` with `--cache` on a populated directory to forbid retrieval. Each file must match SHA-256. The extractor replays field, unit and date matching and requires byte equality to both registered CSVs. To inspect just that step run `python code/extract.py "$workdir/raw" --offline --output "$workdir/quotes.csv" --events "$workdir/events.csv"`. Repository creation and Git commit times are supplied by the pinned metadata. The raw bytes alone cannot attest to upload times.

The independent `verify.py` rebuilds the choices and all numerical summaries with exact fractions, combinatorial binomial tails, a moving-sum representation of the calendar-time Bartlett estimator and numerical integration of the Student distribution. It checks the older Forex Factory archive and, with `--cache`, TradingView services prints against the C02 series. Numeric tolerance is 1e−8. `score.py --check` also requires exact CSV bytes with the stated package versions. `report.py` writes the two marked result tables, the [scorecard](../scorecard.md) and [holdout figure](../holdout.svg). Its `--check` mode reads only. Narrative, source limitations and the [audit log](../checks.csv) describe the fixed run.

## Reading the files

- [monthly.csv](../monthly.csv) contains one row per target and reference month including missing coverage. `gap` is model minus consensus, `surprise` is actual minus consensus and errors use forecast minus actual. `hit` is 1 or 0 on eligible gaps and blank otherwise. Rates are percent and claimant changes are thousands. The model text retains every stored decimal. Fields ending in `_correct` use one decimal. The model-only diagnostic is retained on unmatched rows, which never enter either side of paired summaries.
- `source_url` and `sha256` identify the primary file. Join `file`, `same_lead_file`, `archive_file` or `single_file` to [sources.csv](../sources.csv) for file metadata and to [observations.csv](../observations.csv) with `month,target` for the exact row. `locator` identifies a record, JSON index, event, cell or line. An empty `source_event_utc` means that only a date was usable. The public calendar clock in `release_utc` is separate from collection, publication and Git commit times.
- [scores.csv](../scores.csv) contains the 36 primary rows. [timing_sensitivity.csv](../timing_sensitivity.csv) has 180 alternative-panel rows. `potential_n` counts ledger rows. `n` counts paired months. `pre_release_n` counts selected pre-release quotes in the particular panel. An archive row remains retrospective even on a date that also has a pre-release file. Proportions range from 0 to 1. `gap005`, `gap010` and `gap020` refer to inclusive absolute cutoffs. `nonflat` removes prints at consensus. Adjusted q-values are populated for the two registered primary holdout families only.
- [current_band.csv](../current_band.csv) separates upside and downside calls of at least 0.10 and strictly less than 0.20pp. [claimant_thresholds.csv](../claimant_thresholds.csv) uses additional thresholds of 5k, 10k and 20k. A zero denominator leaves a blank rate, error or test. No live December outcome is included.
