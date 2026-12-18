# Daily C09 odds

`refresh.py` evaluates the 20 frozen US questions at the latest finished New York
session. It writes `odds_now.csv` (101 columns) and passes those rows and the
frozen map to `compact.py` for `odds_now.md`. It needs no research checkout,
key, position data or model fitting.

## Job steps

1. Run on an Ubuntu runner after 17:00 New York on US weekdays (22:15 UTC
   covers both DST regimes). Serialize publishers. Pin the checkout and
   Python setup actions by commit. Check out the code and the public data
   branch into **separate** directories. Use Python 3.12.
2. From the code checkout, set `DATA` to the absolute path of the data checkout.
   Install the pinned requirements. On a code change, run the offline tests
   below. Use a fresh staging directory for each run.

```bash
set -euo pipefail
python -m pip install -r scripts/c09_odds/requirements.txt
stage="$(mktemp -d)"
mkdir -p "$stage/cache"
if [ -d "$DATA/c09/cache" ]; then
  cp "$DATA/c09/cache/"{markets.json,releases.csv} "$stage/cache/"
fi
python scripts/c09_odds/refresh.py --cache "$stage/cache" --out "$stage/out"
```

3. Publish only on success. Check that the 20 rows share the expected close
   and are at least as recent as the published CSV. Copy both cache files to
   `c09/cache/` and both outputs to `c09/` in the data checkout. Commit those
   four files together if changed. Copy the same Markdown to project file
   `codex/c09/odds_now.md` for bundle section 3m (ten-day age limit).
   Keep the previous publication on failure. Never publish a replay or raw
   download. No scheduling or publishing is performed by this package.

The download budget is seven minutes. The five Yahoo histories and due
releases load concurrently. The EIA archive is read only when a new monthly
observation is due, with up to three simultaneous weekly reports. The cache
stores only dates, directions, booleans, context and evidence labels. Keep both
files across runs so later revisions cannot replace an assessment. A retry
can recover a missing feed without discarding a better cached observation.

## Clocks and gaps

- The cutoff is the last XNYS session through 17:00 New York. Missing SPX
  at that close fails the run. Live bars are excluded, including the current
  New York date on the overnight dollar index. Yahoo supplies unadjusted
  closes. The Treasury 10Y minus 2Y state is available the next calendar day.
- Other unavailable inputs retain their actual dates or remain missing.
  Daily inputs older than the previous session and monthly assessments older
  than 62 days or 125 days from reference end are stale. Missing coverage
  yields `unknown` and a blank switch. A valid false state yields `inactive`.
  The CSV preserves both reversal cautions, including on a missing leg.
- Only completed month-ends advance runs and retained onsets. The current
  partial month is evaluated once. Window bounds are inclusive. Spacing
  from the last retained onset must strictly exceed the frozen interval.
- FRED supplies the Philadelphia Fed surveys, manufacturing hours, spreads,
  Sahm and the upper target bound. The Fed backdrop uses effective dates
  after the cut and may lag an announcement. It never gates a question.
  ALFRED supplies first-issue permits, payroll release dates and the designated
  claims weeks. Fed G.17 supplies the chained initial production changes,
  EIA the first weekly petroleum prints and OECD the US BCI and CLI.
  The C08 Bellwether report archive supplies ISM employment and new orders.
  It currently lacks prices paid. Q06 and Q16 therefore use the C09 prices
  clock through 1 December 2026. Without further explicit prices-paid reports,
  this leg becomes stale on 2 February 2027. Headline PMI cannot fill it.
  Calendar-dated and revised observations retain separate evidence fields.
- The joint legs recompute the original 63-session statistics up to the prior
  month. Grades, hit counts, matches and lifts never update. The daily job
  cannot add a question or use a forward outcome.

## Frozen inputs and replay

The source is [C09 at 7aee7136](https://github.com/mayank201181/Claudemacrotrades/tree/7aee71363163fdebc099ff738489d5c2edd6524a/research/c09)
(draft PR #660). The four files under `frozen/` contain no snapshot answers.

| File | Input projection |
| --- | --- |
| `odds_map.csv` | Map columns used by the evaluator and compact renderer, shortlist signal IDs, October 2026 run and last retained onset from `flag_history.csv.gz` |
| `analogues.csv` | The three historical samples per question from `redteam_b.csv`, with measured run ages and overlap counts from the same history |
| `releases.csv` | 301 dated assessments from `discovery_clocks.csv.gz` starting August 2025, including neutral observations and the original release audits |
| `markets.json` | 30 November and 16 December market flags, observation dates and context from the state review and public histories |

Run the tests and reproduce the original cut without network access after installation.

```bash
python -m pip install pytest==9.2.0
python -m pytest -q scripts/c09_odds/test_compact.py tests/test_c09_*.py
replay="$(mktemp -d)"
python scripts/c09_odds/refresh.py --offline --as-of 2026-12-16 \
  --cache "$replay/cache" --out "$replay/out"
```

The acceptance test compares the required fields by ID against an independent
projection of C09 and checks the full CSV and Markdown byte hashes. The original
CSV SHA-256 is `89bd571e6d70ee32ec1eb27425c21462b962693c6c73228c4c2e48f9c3c317e7`.
For a later offline replay, supply the cache containing that close and any
intervening month-ends. Use the data branch revision from that day to reproduce
its original information set.
