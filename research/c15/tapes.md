# Daily controls and the C13 observation clocks

The [C13 export](https://github.com/mayank201181/Claudemacrotrades/tree/4098b52c62c35eb563b091765a79fe5a522ab437/research/c13)
fixes each observed entry, endpoint, 60-session risk scale and excursion.
The [C14 archive](https://github.com/mayank201181/Claudemacrotrades/tree/9aedca0b07e1fb37041e1c35e96edfbd033e9969/research/c14/results)
adds publication dates, changes and catalyst flags. The event sample stays fixed if a vendor
later adds or withdraws a settlement.

Daily comparison dates come from [C14's replay](../c14/prices.md) through 16 December 2026.
It decodes the public Analogs books pinned in [C13](../c13/editions.json), then reads the
same public exchange, spot, fixing and curve histories as C13. In particular, a technical FX
series at the New York roll and a reference fixing on the same pair retain separate clocks.
C13's source, unit, first date and last date limit each replay. The controls use completed
daily closes even for comparisons with four-hour signals. The archived intraday entry is
retained for the signal. Joint calendars intersect the two mapped markets and use the
original signed strikes.

## Reproduction

From the repository root with the [C13 requirements](../c13/requirements.txt) and
`pyarrow==22.0.0`, set `ROOT` to scratch space outside git. The extracted C13 CSVs and C14
results belong in `$ROOT/c13` and `$ROOT/c14`. Start with a fresh `$ROOT/tapes`.
Only the Analogs public snapshot is needed to prepare the price cache.

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1
TAPES="$ROOT/tapes"
REV=d3aa0e5fc6706b0b4983e108c33c1473b0c7eefd
mkdir -p "$TAPES/inputs/analogs-data"
git init --bare --quiet "$TAPES/editions.git"
git -C "$TAPES/editions.git" fetch --depth=1 --no-tags https://github.com/mayank201181/Claudemacrotrades.git "$REV"
git -C "$TAPES/editions.git" archive "$REV" -- index.json assets | tar -xf - -C "$TAPES/inputs/analogs-data"
python -m research.c14.prices --work "$TAPES" --c13 "$ROOT/c13" --prepare
python -m research.c15.controls "$ROOT"
python -m research.c15.tapes "$ROOT/c13" "$ROOT/c14" "$TAPES" --controls "$ROOT/scratch"
```

The final command checks the cache offline. `coverage.csv` reports the session boundaries,
session count, individual event dates recovered and matches to C13's 60-session risk. The
comparison uses C14's tolerance of 10⁻⁷ relative plus 10⁻¹⁰ absolute. Four-hour risk ends
on the preceding day. `joints.json` gives the aggregate counts for two-leg observations.
`same_audit_as_c14` compares the five summary fields with C14. Identical counts can still
hide quote revisions. For subsequent replays, `tape_sha256` hashes the calendar as consecutive
little-endian int64 days since 1970 followed by the little-endian float64 closes, in order.
The public receipts contain no daily price histories.

The optional `--controls` check reconstructs each populated C13 and C14 baseline from
`daily.bin` **before** filtering on year, regime or catalyst. It checks that controls
are in order and verifies their number at each horizon. Each contract-year gets a
single set of starts even when several signals refer to it. Only contracts represented
by a measurable event at the given horizon enter the pool. The C13 calculation
includes the entire sub-60 sample. C14 uses its own tagged subset there and its
additional CFTC readings. Events before 2005 enter this reconciliation.

`control_check.csv.gz` reports the edition, cell, horizon, number of contract-years,
and both sets of counts and daily quartiles. The suffix `_archive` identifies the
original comparison. `matches` requires equal n, rises and falls, with quartiles
including the median agreeing to 10⁻⁶ relative plus 10⁻⁹ absolute. C13 publishes
rounded control statistics. Distinct contracts, years and dates overlap across cells.

## Coverage on 18 December 2026

All **433** mapped daily histories were available. The replay covered 82,719 distinct
market-years including fixed joint contracts. They supplied 20,306,833 / 20,293,255 /
20,270,508 usable daily starts at 2 / 5 / 10 sessions. The same underlying can enter many
of these counts through different strikes.

| C13 observations | Events | Entry dates recovered | 60-session risk matches |
| --- | ---: | ---: | ---: |
| Single market, including legs | 685,738 | 685,733 | 685,452 |
| Joint | 170,230 | 170,226 | 170,114 |
| All | 855,968 | 855,959 | 855,566 |

Sixteen rolling Yahoo hourly histories differed from earlier receipts. Across these series
the net session count rose by 26 from C13 and fell by 13 from C14. The 17 July 2026
hourly feeds for CSI 300 and Hang Seng Tech each lacked two valid bars in the new replay.
That one date accounts for all nine unrecovered entries. These observations keep their
original event paths, while the daily comparison omits incomplete sessions.

| Published daily reference | Cell-horizons checked | Match on all six fields | Largest absolute daily median change |
| --- | ---: | ---: | ---: |
| C13 | 39,373 | 38,459 | 0.0143σ |
| C14 | 33,879 | 33,178 | 0.0138σ |

**No original directional classification changed** when the replayed daily quartiles
replaced the archived ones. The offline check first reproduces the published labels,
then changes only the daily comparison. C13 checks 7,323 directional cell-horizons with
at least 20 observations. C14 checks the positive arm's three-horizon label in all
8,016 inclusive and 829 exact directional rows with at least 20 positive observations
per horizon, including reading changes and thin negative arms. These are the original
studies' samples and thresholds. A newly sliced C15 cell can still be sensitive to a
few revised sessions.

## Sources wanted

Dated vendor snapshots would remove the remaining uncertainty around rolling hourly
histories. Yahoo's daily endpoints for SET and FTSE China A50 supplied no usable closes.
For CSI 300 and Hang Seng Tech the empty daily histories leave the C13 full hourly grid
as the cash-close source. An optional NZD/SEK hourly cross-check returned HTTP 404.
That pair uses the original Dukascopy BID series.
