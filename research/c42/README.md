# C42 · Naming an evening from prices

[Five-line verdict](verdict.md) · [Every follow-through row](by_name.md) · [Card for 24 December](today.json) · [60 cards](day_types.json) · [Protocol](frozen.md) · [Coverage and independent audit](completeness.md)

This is a research snapshot. The only standalone component needed to name an evening is [name_day.py](name_day.py). It imports the Python standard library. No model, event feed, historical quote file or credentials are needed to run the function.

## Label one evening

From the repository root, with a chronological wide table of **one-session moves**. This small example uses artificial numbers.

```python
from research.c42.name_day import name_day

normal = {"US10Y": 3, "SPX": 50, "RUT": 70, "COPPER": 80}
today = {"US10Y": 7, "SPX": 75, "RUT": 60, "COPPER": 65}
result = name_day([normal] * 21 + [today])
assert result["name"] == "growth" and result["polarity"] == 1
```

- Supply rows as records or a DataFrame, prices in basis points of price and yields in basis points of yield. Positive means the displayed instrument rose. Omit unavailable cells or set them to null. Do not insert a zero for a holiday, a stale quote or a missing roll link.
- The caller provides economically valid native-session moves, filters out unpublished quotes and limits history to 93 days. Calls use up to 21 prior valid moves per symbol. For a pre-scaled row use `name_day(z, standardized=True)`. The historical engine applies the 12-market breadth rule separately. The input ticker set and quote direction are in `name_day.CLASS`. REAL10 and SOX never enter a name.
- Polarity +1 is the first orientation in the [rule table](frozen.md), −1 its exact inverse. Zero means no fit. The runner on an unnamed day is the nearest pattern. A qualified pattern ranks above a higher-scoring disqualified one, so a negative margin is possible. Confidence describes rule fit.
- A card’s `prices` lists the observed constituents behind the pattern and the leader. `signed_support` includes the transformed anchors and confirmations. `like_days` counts prior matching states. The horizon-specific denominator can be smaller due to missing links, censoring at the era boundary or publication timing. `continued` is a strict move in the starting direction. `net_z` subtracts one round trip from `mean_z`. The baseline has the same sign in the current leader. It does not apply the tighter primary size match.

## Reproduce

Use Linux with Python 3.12, Git and a C++17 compiler. Keep the work directory outside this repository. The public export tests need no network or raw data after installing the packages. Installing into a separate environment avoids changing the application.

```sh
export C42_WORK="$(mktemp -d /tmp/c42.XXXXXXXX)"
export PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR="$C42_WORK/mpl"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3.12 -m venv "$C42_WORK/venv"
. "$C42_WORK/venv/bin/activate"
python -m pip install -r research/c42/requirements.txt
python -m pytest -q -p no:cacheprovider research/c42
```

A full build needs the following pinned public research commits. The main checkout supplies the C13 New York session check, the technical calendar and the Treasury real-rate reader. The draft readers are extracted into scratch only. Run each script in its own process because the upstream C24 and C42 studies both have a module called `design`.

```sh
for pin in 5ebdd803ee0c5f39d6aea6764f5180e471320acc \
           b4c4555ac7683de6496729f564091696234231bc \
           9565b1ed99593c02856414964d0bfcf63778697b \
           094c4b9e114c2d076da24462e370964c656d7b98 \
           b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba
do
    git cat-file -e "$pin^{commit}" 2>/dev/null || git fetch --no-tags origin "$pin"
done
python research/c42/capture.py --prefetch
python research/c42/capture.py
python research/c42/run.py --workers 3
python research/c42/clocks.py
python research/c42/charts.py
python research/c42/tables.py
python -m pytest -q -p no:cacheprovider research/c42
```

For the original capture, put the two response caches under `$C42_WORK/inputs/md/source/raw` and `$C42_WORK/inputs/auxiliary/raw`. Replace both capture commands with `python research/c42/capture.py --offline`. The build regenerates exports in this directory. Use a clean checkout to inspect differences. A new download can change source hashes, session coverage or hourly history. The exact retrieval times and response digests for this edition are in [receipts.csv](receipts.csv). Compare against the committed manifest before treating another run as a replication. No levels or HTTP bodies are distributed.

[blind.py](blind.py) re-decodes the shared public responses via C33 and performs independent calculations. This can be run in a fresh process from the root.

```sh
python research/c42/blind.py --cache "$C42_WORK/inputs/md/source/raw" --work "$C42_WORK/independent"
diff -u research/c42/blind.json "$C42_WORK/independent/blind.json"
```

The top-level summaries in [blind.json](blind.json) are the auditor’s first reading of the timing rule. The `previous_spx_evening` section reproduces the locked program’s stricter choice of control. The [audit](completeness.md) explains which controls differ.

## Reading the evidence

| File | What to use |
|:--|:--|
| [markets.csv](markets.csv) · [native clocks](native_clocks.csv.gz) | First and last usable dates, timed OHLC counts, last public marks, typical winter and summer order, fees and floors. The native ledger has each accepted local date, measurement and publication UTC, z, source segment and range flag. Equal times tie. Actual half-days and historical daylight saving take precedence over the typical order. |
| [Segments](market_segments.csv) · [cross-checks](market_checks.csv) · [other yield ranges](yield_ranges.csv) | Shared-reader inputs before the stricter evening filter. Range counts for alternative vendors overlap. Do not add them together. |
| [FX return dates](fx_dates.csv) · [level alignment](fx_clock.csv) · [futures switches](roll_days.csv) · [roll checks](roll_checks.csv) | Independent comparisons, exact switch dates and which bridges were omitted. An old unpaired contract never supplies a return into the new one. |
| [Dated sources](receipts.csv) · [reading log](paper_receipts.csv) · [earlier research](prior_research.csv) | Public HTTP digests, UTC cache times for earlier papers, replication code and cost references, plus direct Git commit links. |
| [z](z.csv.gz) · [days](days.csv) · [frequency](frequency.csv) | One US-session row, with blank z for delayed markets. The extra real-yield column is for the split only. Warm-up is distinct from an unnamed evening. Positive and negative counts refer to the canonical rule orientation. |
| [Cluster parameters](centroids.json) · [method totals](methods.csv) | Saved early centres, margin threshold, feature order and label agreement. The cluster column in days is a zero-based index into the states. |
| [Events](events.csv) · [scored dates](event_days.csv) · [agreement](agreement.csv) | Public-time bounds, event kinds and exclusions. `agreement` conditions on the event, `hit_per_forecast` on an emitted name, `precision_on_calendar` on a name emitted during the broader calendar. `random_share` uses the event’s era. `unstratified_share` pools the label frequencies in the requested window. |
| [Runs](runs.csv) · [trigger dates](run_dates.csv) · [durations](run_lengths.csv) · [splits](splits.csv) | Dates, flips, mechanical endings, next events and joint five-session outcomes. A missing path is separate from an unresolved split. |
| [tests.csv](tests.csv) · [all measured cases](cases.csv.gz) · [thin.csv](thin.csv) | Six numbered families. The compressed ledger includes raw-eligible, matched and unmatched cases. An empty control means no eligible earlier comparison. Each row is a leg. Average legs by test and date before averaging dates. The same event can be in a pooled row and its component row. |
| [Rotations](shifts.csv) · [year omissions](year_drops.csv.gz) · [asset omissions](class_drops.csv.gz) | One shared early and later offset per draw. The year tests keep surviving pairs. Class omissions rebuild names, clusters, controls, placebos and all grades. They cannot add an original discovery. |

### Column conventions

- `early_`, `late_`, `all_` are reporting windows. `raw_n` counts measurable dates before matching, `n` matched treatment dates, `legs` constituent pairs, `n_controls` distinct control dates. `observed_by` is the first US evening by which the primary outcome was known. Control outcomes had to be known by an earlier US evening. A match uses no outcome magnitude.
- `value` and `match` are on the same paired dates. `edge` subtracts the latter. `unit` distinguishes fractions, share differences and net normal days. `h` is the horizon, or the run age for question 4. `p` is the two-sided rotation tail. `q` is adjusted across all 930 rows, including unsupported rows with p = 1. The 5th and 95th placebo percentiles describe the null distribution.
- `gross`, `cost`, `net`, `twice` mean signed path, one charge, result after one and result after two charges. `ctrl_` is the comparison. `hit` means strictly positive signed gross. Window totals sum simple daily moves using the starting denominator. The German case, for instance, uses a yield change in bp divided by its initial scale.
- In the leg ledger, `z` is the matching shock, `target_z` the last admissible receiver move. `delayed` and `opened` are signed gross. Their `_net` fields deduct costs. Summary columns ending in `mark_same_dates` give the original net using only dates and legs present on both sides of the alternate clock. `opened` exists only for KOSPI and TAIEX.
- Thin populations use all measured dates if that count is 3–9, otherwise just the matched subset if that count is 3–9. `paired_p` tests the matched gap. `chance_p` uses that gap for paired rows and the rotated level around its own random mean for measured rows. A thin row never establishes a discovery.
