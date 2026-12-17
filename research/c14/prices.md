# Reconstructing the price catalysts

Use the dated C13 outcome map for every original and additional reading. The original C13
returns, excursions and volatility scales remain the outcome data. This replay supplies the
historical price context and daily comparison tapes. It never reads a forward return to
choose a catalyst.

## Observation clock

Use the shared public observation cutoff in [sample.py](sample.py). A CFTC position date
or an economic reference month can precede the public signal by weeks. Cut off CFTC and
Countries at release, including the C13 assumed delays, before any later settlement.
For H4 use only dates strictly before the entry session.
Prices come from the pinned unrestricted Analogs books and the C13 public market adapters.
Respect the C13 first and last date in each market. The US Treasury convention uses the
same day's indicative bid. For Japan, the UK, Australia and the ECB use the C13 publication
lags, including RBA batches. For curve signals in Analogs, Technicals and Trend, stop at
the publication date even if a holiday delays settlement. H.10 observations enter on the
first fixing after the weekly release. Use the latest published close within seven calendar
days of the cut, measured from publication. Different markets settle at different local times. These are dated daily
comparisons, with no assumption of simultaneous execution.

## Rules

- **3 • Seasonality.** Recreate the Seasonality calendar on each mapped C13 quote, using
  the previous ten years. For the forward window take the close on or before that calendar
  date in each earlier year and measure five and ten sessions ahead. For the backward
  comparison use the last completed ISO week and the sum of the last two completed weeks,
  matched by ISO week in each earlier year. Cross December and January normally. Missing
  week 53 stays missing. Use the digest's date tolerances and round each move before
  counting signs, to 0.01% or 0.1 bp in the C13 quote. Require at least five valid years
  in each window. A sign needs at least 70% agreement. Weaker patterns are neutral.
  Flag a change of sign or strength, or a strong forward sign against the indicated side.
  A positive on one horizon suffices. A negative requires both horizons assessed.
- **4 • MA5.** On the latest two published closes compare the close with its own trailing
  five-session mean. A high signal requires a move from at or above to below. A low
  signal requires the reverse. A close exactly on the mean cannot qualify.
- **7 • Run-up.** Divide the five-session change by `sd20 × √5`. Use the sample standard
  deviation of the last 20 daily changes through that close. Prices use the C13 percent convention
  and rates use basis points. The signed move must reach 1.5 in the indicated direction.
  The exported `runup` is the price test alone. The conditional scan also requires a known
  approaching event for the same market.

A gap longer than 14 calendar days invalidates a momentum window. A direction-free signal
cannot supply a directional test. For a Hybrid joint row assess each signed leg separately,
using its own quote and calendar. Either leg can qualify. A negative requires both legs
assessed. Columns ending in `_a` or `_b` preserve the two tests. Blank means unavailable.

## Rebuild

Use the [C13 dependencies](../c13/requirements.txt) and its pinned public snapshots.
Supply the [C13 CSV directory](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c13-forward-research/research/c13)
as `C13`. Keep the scratch directory, prices and generated tables outside the checkout.

```sh
python -m research.c14.prices --work "$WORK" --c13 "$C13" --prepare --coverage "$OUT/price_coverage.csv"
# After constructing the additional change observations
python -m research.c14.prices --work "$WORK" --c13 "$C13" \
  --changes "$OUT/changes.csv" --overlay "$OUT/changes_overlay.csv" --out "$OUT/price_features.csv"
# Optional cross-check against the 16 December public digest
python -m research.c14.prices --work "$WORK" --c13 "$C13" --seasonality "$SEASONALITY"
```

For an existing pinned Analogs checkout place its directory at `$WORK/inputs/analogs-data`.
A fresh work directory fetches the C13 editions. The daily replay cache stays local.
`price_coverage.csv` compares source dates, session counts and 60-day risk at non-joint
C13 entries. The same command checks the joint events against their signed strikes and
common-session calendars. The risk tolerance is 10⁻⁷ relative plus 10⁻¹⁰ absolute.

## Tape audit

All 433 mapped daily histories were available. All 855,968 original event dates matched.
The reconstructed 60-day risk agreed with C13 for 684,832 of 685,738 non-joint events and
170,086 of 170,230 joint events. Sixteen Yahoo hourly histories returned one to four more
sessions each within the original date ranges, 39 in total. These revisions can change
the reconstructed flags and all-start baselines. The original event outcomes stay fixed.

The feature file also retains the original sub-60 rows for audit. Across that full file,
including 12,129 incremental changes, 56 of 697,867 individual market observations had
no recent published close at the cutoff. Both dates were available for all 170,230 joint
observations. Only the selected extremes and qualifying changes go into the comparisons.

## Same-day comparison

The 16 December 2026 [Seasonality edition](https://github.com/mayank201181/Claudemacrotrades/tree/bb4d64fc001c1d4c00ad823c5d66509a40646a9c)
and the historical replay have all four strength estimates for 90 markets with exactly
matching names in the C13 map. Of 360 comparisons, 344 agree. By window, the counts are
88/90 for the previous week, 86/90 for the next five sessions, 88/90 for the previous two
weeks and 82/90 for the next ten sessions. This single-day comparison checks how well
the public price reconstruction approximates the digest. It says nothing about subsequent
market direction.

## Sources wanted

Original dated vendor snapshots and archived Seasonality editions would permit exact
as-published replays. Public histories can be revised, rebased or restricted to rolling
windows. The C13 market proxy and the History series used in the digest can differ on
fixing times, quote conventions, holidays and vendor coverage. For two optional hourly FX
cross-checks, Yahoo returned 404 for NZDSEK and a mismatched symbol for CNH. C13 uses
Dukascopy for both markets. The SET and FTSE China A50 daily charts still lack verified
closes. The CSI 300 and Hang Seng Tech use complete hourly grids, as in C13.
