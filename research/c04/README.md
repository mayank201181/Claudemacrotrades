# C04 · Historical analog atlas

Start with [the daily atlas](phase1/analogs_now.md), [six markets on the same dates](phase1/basket_now.md) or [equities against sterling and the euro](phase1/divergence_now.md). For a different asset or window, download [the interactive atlas](phase1/atlas.html) and open the file locally. It works offline.

For every daily length from five sessions to three years, use the [expanded universe and chart books](phase1/wide/analogs_now.md). The [window lookup](code/read_windows.py) reads the compact selections locally.

The [long-history release](phase2/history.md) adds the Shiller, Dow, BoE, NBER and gold comparisons. The [annual JST book](phase2/jst_world.md) uses separate total-return and rate conventions. The [macro comparisons](phase3/macro_state.md) overlay the state variables as well as subsequent market paths. The [event clock book](phase4/event_time.md) includes the interrupted presidency.

Each overlay compares the path up to the black endpoint with earlier paths and shows what actually followed them. No similarity calculation uses the subsequent move. The five histories can be correlated, and the closest match can still be distant. No predictive performance or trade recommendation is implied.

- [Observation starts, latest closes and gaps](phase1/coverage.csv) · [Window availability](phase1/search_coverage.csv)
- [Selection rules, units and column guide](phase1/method.md) · [Verification](phase1/checks.csv)
- [All historical matches](phase1/analogs_now.csv) · [Medians, ranges and counts](phase1/analogs_spread.csv)
- [Prior research](study.md) · [Alternative approaches](methods_catalogue.md) · [Source gaps and staged files](sources_wanted.md)

## Refresh

Use Python 3.12 in the repository checkout. The package versions in [requirements.txt](requirements.txt) are the versions used for this release. The runner imports repository feed code and verifies the pinned C01 source dependencies by SHA-256. When a dependency is absent from the local Git object store, an online run requests it from its public commit. No account or key is needed.

```bash
cd research/c04
python -m pip install -r requirements.txt
work=$(mktemp -d)
python code/run_current.py --work "$work"
```

Add `--wide` for the broader daily scan. Its public files live in the `wide` subdirectory. It also reads the [public staging folder](sources_wanted.md) for optional historical inputs. The core release and the expanded tables carry separate manifests.

Add `--verify-wide` to `--wide` to rerun the [independent ranking and outcome checks](phase1/wide_checks.csv). The [source flags](phase1/wide_flags.csv) identify the historical shape matches whose volatility scales include two isolated AU 5Y yield observations as printed in RBA F2. Those observations are outside the match paths and subsequent returns. The comparison keeps the official observations.

The default starts at the current UTC second. An explicit `--as-of` can be a UTC date or an ISO timestamp. A date without a time uses the end of that UTC date, limited to the time the command runs. The last observation on each completed market clock is shown. This is a snapshot of the public sources at retrieval. Revisions, publication delays and vendor truncation can change the data available on another run.

Use an empty work folder for every new cutoff. All raw responses, cleaned panels and working copies stay there. Override `--output` to keep the checked-in release unchanged. Preserve that work folder for exact replay. To rebuild from the same downloads, compare files and verify the historical search independently, run the following after a successful refresh.

```bash
python code/run_current.py --work "$work" --replay --build-name twin --output "$work/second"
python code/audit_atlas.py "$work/core" phase1 --twin "$work/second"
```

The audit checks distances with an independent forward-time recursion. It verifies episode selection, spacing, separation, dates, moves and excursions. It never treats any observation as a live trade. The [release manifest](phase1/manifest.json) hashes the rendered files before the independent audit, which writes the separate checks table.
