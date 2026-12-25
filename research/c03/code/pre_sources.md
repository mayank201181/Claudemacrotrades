# Pre-release survey evidence

[`pre_pins.csv`](pre_pins.csv) fixes each public file by repository, commit, path and SHA-256. The clock columns come from the GitHub repository creation date and the revision's Git committer date. The optional `c02_file` reuses [C02](https://github.com/mayank201181/Claudemacrotrades/tree/bf10242f71adf091f915c10e1e787cf5e51f063e/research/c02/consensus) bytes. Four FF JSON revisions also have a separately hashed `meta/econ-calendar.json` sidecar under the same parent directory. Calendar data only are read from these repositories.

The pinned inventory contains 850 calendar files, including 175 from C02, plus the four sidecars. These yielded 3,993 observations on 1,177 distinct combinations of event and source UTC time before matching. The 834 revisions across 20 repositories were checked against Git committer metadata and repository creation timestamps. The replay uses the frozen metadata and requires no live history search.

The file inventory combines C02 snapshots with dated revisions of publicly archived calendars. It includes sampled workbooks from January–July 2025, with EST and IST editions near 15:00 UTC and additional revisions close to release times. It also includes dated weekly, monthly, daily and rolling calendars where found. Files were retained for calendar coverage and quote recency. A revision may cover several events. Counts of files, quotes and releases are distinct.

| Source family | Release time in source | Capture evidence |
|---|---|---|
| Forex Factory JSON, XML and iCalendar | ISO offset, UTC weekly XML or iCalendar, New York for the monthly XML and one January 2026 JSON, Unix UTC for rvbugs0 | Hashed sidecar `checkedAt` where provided, otherwise committer time. Require rvbugs0 `leaked=false` |
| Merged FF and TradingView JSON, one TradingView Fed calendar | ISO with offset | Committer time. Only FF and named TradingView rows with a numeric forecast |
| Myfxbook and FF, QuarkFX | Explicit UTC | Embedded `updated_at` and matching source name |
| Investing.com annual snapshots | UTC+8 | Committer time |
| Trading Economics, workbook | Fixed UTC−5 or UTC+5:30 by file, including US summer | Workbook modification metadata |
| Trading Economics, jpesmale-one | UTC | Philippine time in the snapshot filename |
| Trading Economics, India | UTC | Row `updated_at` bounded by file capture and commit |
| Wallstreetcn and FX678 | UTC+8 | Wallstreetcn event `DTSTAMP`, FX678 committer time |

[`pre_titles.csv`](pre_titles.csv) enumerates target aliases. The readers use the consensus column when the vendor also publishes its own forecast. They preserve the raw value, blank or absent actual, file locator, capture basis and available period tag. Where a period is present the reader checks it against the target's local publication month or quarter. It rejects ranges, unsupported units and conflicting same-file values. Jobs arrive in thousands or units of ten thousand, China trade in USD billions or USD 100m. The normalized fields use the [registered units](../definitions.md). A quoted zero and a missing field are distinct.

[`prerelease.py`](prerelease.py) enforces the repository and seven-day tests before it emits candidates. [`ledger.py`](ledger.py) independently rechecks them, matches exact canonical UTC timestamps, excludes unscheduled meetings and selects the latest capture. A mistimed release, rounded central-bank decision time or adjacent-day duplicate in an upstream workbook does not qualify for that release. The ledger preserves the number of alternatives and distinct values. Do not treat a post-event archive, its download time, or a house forecast as pre-release survey evidence.

A Git commit time records a file revision. It cannot establish when a repository first became public, the survey deadline, or the age of every field copied forward. A daily snapshot that republishes a forecast is evidence of the displayed quote then. Capture precision does not imply a tradeable consensus freeze. In early years verified quotes are scarce. The separate `pre_only` sensitivity uses its own trailing scale and therefore has fewer usable standardized observations.

## Replay

Run from `research/c03` after the C02 input bootstrap. Use a cache outside the checkout.

```sh
python code/prerelease.py --cache "$CACHE" --out "$CACHE/prerelease.csv"
python code/pre_check.py --cache "$CACHE" --input "$CACHE/prerelease.csv"
```

Add `--offline` to the first command to replay verified bytes. Raw downloads and their retrieval log stay in `$CACHE/pre`. The checks verify timestamps, provenance, boundary cases, units, uniqueness and exact reproduction of all 228 overlapping C02 UK pre-release observations.

After assembling the event ledger, run `python code/pre_audit.py --cache "$CACHE" --input "$CACHE/inputs/events.csv"`. This independent offline check verifies embedded snapshot clocks, source hashes and archival quote fields. It reconstructs the latest-quote rule, exact event matching, published surprise and both three-year scales using decimal arithmetic. It reads only calendars and the event ledger.

## Sources wanted

Older contemporaneous calendars with archived survey vintages, exact BoJ announcement clocks in the forecast file, UK services CPI poll archives and regional Asian surveys would materially improve the strict subset. No blocked endpoint is required by this reader. All replay inputs use pinned public GitHub files.
