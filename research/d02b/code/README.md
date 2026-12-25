# D02b reproduction

The [report](../results.md) and [full record](../results.json) are the deliverables. The [protocol](../definitions.md) is the only file in the first branch commit. The five files listed under `run.seal.code` were fixed at [2c52a56](https://github.com/mayank201181/Claudemacrotrades/commit/2c52a56e23ae140f9fdd138afeab36db479598c6) before the holdout was opened.

## Offline checks

Run from `research/d02b`. The first command uses only the Python standard library. It verifies protocol, code and full-score digests, reconciles the saved event ledger with the tables, checks the cooldown, intervals and counts, and checks local links. It never rebuilds price paths. Python 3.12 and the versions in [requirements.txt](requirements.txt) support the synthetic tests and charts.

```sh
python code/verify.py
export D02B_ROOT="$(mktemp -d)"
python -m pytest -p no:cacheprovider -q code/test_study.py
python code/tables.py
python code/charts.py
```

The tests use artificial data, including a complete two-stage run in a temporary directory. The last two commands render from the published JSON alone.

## Price-based replication

The original execution used a dedicated scratch directory. All received files, timestamps and SHA-256 digests are named in `sources`. The repository contains derived observations only. Yahoo revises its daily history and rolls the hourly window. A later download may no longer reproduce the original sample. The effective panel and hourly fingerprints guard against silently changing it. Use the archived observations to audit the published estimates if the live window changes.

```sh
export D02B_ROOT="$(mktemp -d)"
python code/sources.py
python code/run.py development
python code/run.py holdout
python code/crosscheck.py
```

- `sources.py` requests Yahoo and pinned public Korean archives, caching responses and receipts. It does not retry the original blocked Dukascopy request. The manifest of the original run also records that failure and source documentation consulted separately.
- `panel.py` reconciles the exchange calendar, bars and dated fallbacks. `experiment.py` builds triggers, paths and the fixed sample cuts. `inference.py` computes the control distribution, joint HAC errors, Wilson intervals and BH q.
- `run.py` records development scores and code fingerprints. Before accessing the held-out panel it checks those hashes and creates an exclusive marker. It rejects a second opening. Each forward path is evaluated in its own half. Pooled tables combine the resulting observations.
- `crosscheck.py` reads D02 mirrors only after scoring and writes a separate comparison file. It never updates the price panel. The original report was assembled with `python code/assemble.py` from the sealed scores, comparisons and original receipts. This command writes `results.json`, so it is unnecessary for offline checks.

## Reading the JSON

- `samples.<sample>.cells.15_20_10` is the primary. Pair codes are positive magnitudes in tenths of one percent. Returns are USDKRW percentage changes, hits are negative returns, and excess is signal minus matched in percentage points. `strata` gives event and control counts by sample half and RV decile.
- `samples.<sample>.races.15_20` contains the monitored and daily-only races, exact control probabilities, the random control dates and Wilson intervals. Counts of extra hourly observations include repeat use of a timestamp in overlapping windows.
- `observations.rows` follows the column names in `observations.columns`. Returns and races are null where the start or horizon is ineligible. Race codes are +1 up, −1 down and 0 neither. A horizon qualifies for the ex-crisis table if it does not exceed `max_ex_crisis_h`.
- `events` lists each retained date once with every qualifying pair. For a given pair, the raw trigger set is the union of its retained dates and `signals.<half>.<pair>.skipped`. Controls exclude that union. A control in stratum g has weight (events in g / all matched events) / controls in g. Date weights are never interpreted as independent repeated observations.
