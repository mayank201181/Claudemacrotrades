# C14 • Attention extremes with a catalyst

[Answer first](study.md) · [Two-page PDF](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c14-catalyst-data/research/c14/C14-study.pdf) · [All 29 comparisons](comparisons.md) · [Meeting study](meetings.md) · [Data directory](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c14-catalyst-data/research/c14/results) · [Download the offline reader](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/astra/c14-catalyst-data/research/c14/results/explorer.html)

The offline reader is a single HTML file (48.2 MiB). Save the link as `explorer.html` and open it in a current browser.
Search by C13 cell number, source, metric or signal. Select a condition to see its two-,
five- and ten-session results. Switch to either half, or choose the exact count option.
The lower table compares every condition at a chosen horizon. Save 87 rows as CSV to
extract one complete populated cell, including both halves. No server or account is needed.
For the two reversals in the study, select cell **11303** and condition **2+4** under
Inclusive, or cell **11252** and condition **5** under Exact.

## Reading the grid

The [inclusive files](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c14-catalyst-data/research/c14/results/inclusive)
are the main comparison. Each compressed CSV covers one source. Every cell has 87 records,
including empty cells. The 29 tests are the seven individual indicators, the 21 distinct
two-way intersections and three or more. A single indicator may coexist with others.
A pair means both are present. Its complement requires both assessed and at least one absent.
The pair of a focal turn and a leader-only turn is impossible by construction.

The [exact files](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c14-catalyst-data/research/c14/results/exact)
answer the literal “alone” question. Require all seven indicators assessed. A singleton means
just that one, a pair means exactly those two, and a superset stays out of both arms.
The comparison is still to absence of the named condition. The change-into-event and
run-up indicators require a meeting or a data release and therefore cannot occur in
isolation. The exact 3+ split compares three or more with zero through two on
fully assessed readings. Calendar and directional coverage can make this sample very small.

| Field | Meaning |
| --- | --- |
| `cell` | Original C13 comparison ID, including the former sub-60 ID for eligible non-CFTC changes. Additional CFTC participant series start at 100001. |
| `tab, metric, signal, direction, role, unit, band` | Same grouping as [C13](../c13/README.md). Native bands start at 60, 75, 90, 95 and 99, up to and including 100. The change cohort is separate. |
| `test, h` | Catalyst number(s) and observed sessions after the C13 entry. |
| `with_*` / `without_*` | The positive and negative arms of that comparison. |
| `unknown_n` | Excluded, including missing evidence and excluded supersets in exact mode. Together with both arms this reconciles to all readings. |
| `base_*` | Unconditional daily starts in the same market-years and fixed signed Hybrid contract-years, one contribution per market-year or contract-year in the cell, regardless of the number of alerts. |
| `all_*` | Every eligible reading in the original cell before conditioning. This is the unfiltered extreme or change comparison, including unclassified events. |
| `n, up, down, dates` | Count, rises, falls and distinct entry dates. A flat counts in n. Dates are not independent market episodes. |
| `mean, median, q25, q75, mfe, mae` | Endpoints in the outcome quote and median favourable and adverse excursions in signal direction. All in horizon σ. Blank means no estimate. |
| `first_*, second_*` | Each sample split chronologically at the middle observation. All ties on that date enter the second half. Both halves carry n, up, down, mean, median, MFE and MAE. |
| `start, second_start, end` | First, split and last start dates. Each arm and horizon has its own split. |
| `*_read` | Below 20 is thin. Otherwise a median inside the daily interquartile range reads nothing. A nonzero median outside it is continuation if aligned with the signal and reversal if opposed. Direction-free rows read neutral. |
| `base_matches_c13, missing_contract_years` | Whether counts and quartiles reproduce the original C13 control within rounding tolerance, and any omitted contract-years. A blank match means there was no original daily comparison. |

For 3+ in the inclusive files count observed hits and bound the possible total. At least three
observed hits are sufficient. At most two possible hits are a negative. The rest are unknown.
With neither kind of event, only seasonality and one of the two turns can fire. Missing dates
are not treated as published evidence. A monitored negative means no eligible item in the
covered sources. It cannot establish that every publisher had an empty calendar.

The signal-side 5d columns in `summary.csv` are medians across comparable directional cells,
one vote per cell. `shift_5` takes the paired difference within each cell first. The other
columns count comparisons and use C13's descriptive labels. `directional.csv` lists every
directional comparison with at least 20 positive observations at all horizons.
`enough_without` identifies the ones with at least 20 observations in both arms at all horizons.
`coverage.csv` retains counts by source, band, test and horizon, including missing evidence.
`episodes.csv`, when present, inspects any consistent direction in the positive arm at all
three horizons, including cases with a thin negative arm. It repeats the classification
against the published C13 daily quartiles where available. The equal-date median gives
one vote to each start date. The shared median uses only quoted markets and years
represented in both arms. Take the median within each date there, then the median
within each market-year, then the median across market-years. This can leave very few
common observations. For joints this diagnostic holds the quoted pair constant,
allowing different strikes.

## When and what is observed

The [C13 export](https://github.com/mayank201181/Claudemacrotrades/tree/4098b52c62c35eb563b091765a79fe5a522ab437/research/c13)
fixes the original winner, ten-session spacing, entry, return, risk and path. Divide endpoints
and excursions by each event's own sd60 × √h before taking summaries. Favourable means
the maximum of zero and all signed daily changes from entry through h. Adverse means the
minimum. Positive movements are favourable by convention when direction is zero.
An individual leg is in its own quote. A Hybrid joint is the lower of the two signed moves
as percentages of the fixed strikes. It can have a negative median even without a signal.
Use its own daily comparison. Repeated legs, countries and overlapping horizons can count
the same market movement many times.

`tags.csv.gz` is the join key. Use `event` to look up original C13 events, excursions and joint
terms, or `changes.csv` for extra CFTC readings from 1000001. `known_date` is the observation
clock. The public release date replaces the position date for CFTC. Countries uses the
C13 indicator-specific availability assumption. Delayed rate fixings use the publishers’
clocks. These stop at the release day even if entry rolls later. Elsewhere the eligible
C13 session represents the published observation.
An H4 price comparison stops before that session. An event must still lie ahead of entry.

Each tag is 1 for present, 0 for absent or −1 for unknown. A pair needs both statuses.
The change and run-up splits also require measurement of the associated feature and an
event status. A positive meeting or release is sufficient, but declaring no event requires
both calendars assessed. Either Hybrid leg can trigger a positive, and the run-up must be
on a leg with an upcoming event. Different catalysts on a joint can refer to different legs.

1. **Meeting or speech** within ten weekdays, using a dated schedule already public by
   the observation. Both currencies count on FX. See [calendar evidence](calendar.md).
2. **Data release** on the same clock, restricted to policy-relevant series for the mapped
   issuer. Coverage varies by vintage, notably for early US employment-only periods.
3. **Seasonal shift** on the prior-year windows or an opposing strong seasonal direction.
   See [price sources, validation and methods](prices.md).
4. **Turn** across the five-session average against the reading at the latest available close.
5. **Leader** from a same-tab C13 extreme, or a relevant equity index for FX or rates.
   Look for a same-direction reading scoring at least 60 observed in the last five weekdays
   including today. Require the leader's latest MA5 crossing in its last five sessions to
   oppose that direction. The focus must still be on its original side of MA5 with no
   outstanding opposing cross in the same five sessions, on both legs for a joint. Require +0.5 or higher
   sample correlation on the last 60 common one-day return dates available by then.
   The two windows may overlap in either order. The peer may have crossed before the
   extreme reading. The ordering claim concerns the two price turns only.
   Report the highest qualifying correlation. Both legs can supply a peer. An H4 observation
   cannot use another signal from that day. Archived Drivers editions are unavailable.
   The public live check uses current published strips, including supplemental leaders.
6. **Change into an event**, including the [additional reading changes](changes.md).
7. **Run-up** of at least 1.5 × 20-day daily sample volatility × √5 over the last five
   sessions, aligned with the reading before a known event. This differs from the
   [meeting study](meetings.md), which anchors on the final pre-announcement close.

The audit files `changes_overlay.csv.gz`, `price_features.csv.gz` and `peers.csv.gz`
also cover original rows outside the study bands. The last two include incremental events.
`schedule.csv.gz` gives the next qualifying dated item for each kind and each applicable leg.
`baseline.csv.gz` includes the original published C13 counts and quartiles beside the daily
reconstruction. Revisions are flagged, and event returns always use the original C13 paths.
`price_coverage.csv` counts matched dates and risk estimates by price series.

## Reproduce

Use Python 3.12 with `python -m pip install -r research/c13/requirements.txt`. Run in
the repository root with scratch space outside the checkout. Keep the archive and fresh
work directories separate. The first route checks the frozen tables without refetching
prices. The commands assume a new directory for `ROOT`.

```sh
export ROOT="$HOME/c14-work"
export C13="$ROOT/c13" OUT="$ROOT/results" TAPES="$ROOT/tapes"
mkdir -p "$C13" "$OUT"
git fetch --depth=1 origin astra/c13-forward-research
git archive 4098b52c62c35eb563b091765a79fe5a522ab437:research/c13 | tar -x -C "$C13"
python -m research.c13.verify "$C13"
git fetch --depth=1 origin astra/c14-catalyst-data
git archive FETCH_HEAD:research/c14/results | tar -x -C "$OUT"
(cd "$OUT" && sha256sum -c SHA256SUMS)
python -m research.c14.verify "$C13" "$OUT"
python -m research.c14.report "$C13" "$OUT"
python -m research.c14.report "$C13" "$OUT" --exact
```

To rebuild the two matrices and the live lookup **from the archived tags, paths and
controls**, copy `changes.csv`, `changes_overlay.csv.gz`, `tags.csv.gz` and `baseline.csv.gz`
to a new empty output directory. Set `OUT` to that directory and run the final block below.
The same reader supports plain CSVs and their gzip archives.

For a full publisher replay, set `OUT` to a fresh empty directory. The pinned calendar
is included here. [Calendar notes](calendar.md) cover its separate reconstruction.
A rolling Yahoo window or a revised official series can change results. See
[Sources wanted](study.md#sources-wanted) before comparing a new vintage.

```sh
python -m pip install pyarrow==22.0.0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
python -m research.c14.prices --c13 "$C13" --work "$TAPES" --prepare --coverage "$OUT/price_coverage.csv"
python -m research.c14.changes_weekly --c13 "$C13" --work "$TAPES"
python -m research.c14.changes --c13 "$C13" --work "$TAPES" --out "$OUT"
python -m research.c14.prices --c13 "$C13" --work "$TAPES" --changes "$OUT/changes.csv" \
  --overlay "$OUT/changes_overlay.csv" --out "$OUT/price_features.csv"
python -m research.c14.baseline "$C13" "$OUT" "$TAPES"
python -m research.c14.conditions "$C13" "$OUT" "$TAPES"
python -m research.c14.meetings --work "$ROOT/meetings" --out "$OUT" --fetch
```

```sh
for mode in "" "--exact"; do
  python -m research.c14.matrix "$C13" "$OUT" $mode
  python -m research.c14.report "$C13" "$OUT" $mode
done
python -m research.c14.rollup "$C13" "$OUT" "$ROOT/comparisons.md"
python -m research.c14.explorer "$OUT" "$OUT/explorer.html"
python -m pytest --import-mode=importlib tests/test_c14_*.py
```

`catalyst_history.json` contains only the five-day inclusive single-catalyst primary
outcomes, keyed by C13 type and band. [The separate live change](https://github.com/mayank201181/Claudemacrotrades/pull/699)
carries that dated snapshot. To prepare a fresh **full** results directory for the
data branch, run `python -m research.c14.package "$OUT" "$ROOT/archive"`. This step
copies only named derived outputs and adds integrity hashes. Raw price tapes stay local.
