"""Regenerate the dated follow-up note from the price-free receipts."""
import csv
import json
from pathlib import Path

from releases import summarize

folder = Path(__file__).resolve().parent
r, c = (json.loads((folder / f"{k}.json").read_text()) for k in ("releases", "checks"))
with (folder / "dates.csv").open() as f:
    rows = list(csv.DictReader(f))
from technicals.feeds import FUTURES

for key, value in summarize(rows, FUTURES).items():
    assert value == r[key]
early, late = (r[k]["snapshot_utc"].split("T")[1][:8] for k in ("early", "late"))
a = r["groups"]["All"]
move = ", ".join(r["status_change_without_date_change"])
lost = " and ".join(r["date_regressions"])
control = {row["later"] for row in rows if row["asset"] in r["date_regressions"]}
assert len(control) == 1
t, v = c["totals"], c["calendars"]
table = []
for k, row in r["groups"].items():
    deltas = row["date_changes"]
    table.append(f"| {k} | {row['n']} | {row['fresh_early']} | {row['fresh_late']} | "
                 f"{deltas.get('advanced', 0)} | {deltas.get('regressed', 0)} |")
snap = r["early"]["as_of"]
note = f"""# Later Technicals release and regression tests

[A51 at {early} UTC](https://github.com/mayank201181/Claudemacrotrades/blob/e45a674ba0ea5776791c3fcd9a7f1a564c99bf84/indicators.json) and [A51 at {late} UTC](https://github.com/mayank201181/Claudemacrotrades/blob/6febfd8c92593f47a8dee07c807fedef4a30c249/indicators.json) on {snap} both ran before the C05 changes. **{a['date_changes']['advanced']} dates advanced and {a['date_changes']['regressed']} regressed.** The [paired ledger](dates.csv) and [build hashes](releases.json) preserve this comparison independently of the moving branch.

| A51 group | Rows | Fresh at {early} | Fresh at {late} | Advanced | Regressed |
|---|---:|---:|---:|---:|---:|
{chr(10).join(table)}

Every G10 spot pair advanced. DXY was still behind. All six futures were late even though the two other commodity rows were current. {move} became stale when its deadline passed, with no date change. A51 includes two retained German cards. The [early A49 counts](../freshness/README.md) use the original native universe.

## Cash-index revisions

{lost} moved back from {snap} to {next(iter(control))}. Later public Yahoo downloads had all four ASX200 fields and the SX5E close missing for {snap}. The probes postdate both snapshots. We can reproduce a mechanism but cannot identify the original Yahoo responses.

Applying the same null masks to the most recent complete candles made each date move back by a session with the guard disabled. With [the guard](https://github.com/mayank201181/Claudemacrotrades/pull/502) the entire file remained byte-identical. Each conflicting partial revision was rejected and a complete revised candle was accepted. Recovery requires a same-source, same-date, previously verified candle in the private cache. Cold starts still expose the missing session. [Probe dates and checks](checks.json) contain no quotes.

## Treasury slope ties and Brent venue

- **A49 bandwidth ranks.** Independent pairwise squared differences and rational midranks agree with the patch on all {t['exact_windows']:,} eligible windows. The baseline differs on {t['exact_mismatches_early']}. {t['zero_sum_windows']} windows contain a zero-sum spread and are excluded from that mathematical check. The patch keeps the existing availability behavior in those windows. Across all {t['rows']:,} daily and weekly rows, {t['rank_changes']} ranks change by up to {t['max_pp_change']} percentage points, with {t['cutoff_crossings']} squeeze threshold changes and {t['altered_flag_rows']} affected flag rows. Other indicators and rank availability match throughout.
- The last 60 observations contain {t['recent_rank_changes']} changed ranks using the native CSV directly and {t['recent_rank_changes_reserialized']} after the extra CSV serialization in the [independent replay](../replication/sources.json). CSV reserialization shifts one of the original floating-point comparisons between equal widths.
- **Brent.** Yahoo identifies BZ=F and CL=F as NYMEX. DX-Y.NYB remains on ICE. Across calendar years {v['calendar_years'][0]}–{v['calendar_years'][1]} only {", ".join(v['different_days'])} differs between the package calendars. The recovered Brent history starts on {v['brent_sample_start']}. All {v['weeks']} weekly bars agree after the calendar correction.

## Reproduce

Use Python 3.12 and the [replication inputs](../replication/README.md#reproduce), with absolute paths. B is the pinned baseline checkout, F the audit-fixes checkout, C the acquisition directory, and E and L the earlier and later A51 indicators files. Run in this directory. The final command alone rechecks the stored ledger and regenerates this note. Revisions can erase a missing-field pattern, in which case the corresponding offline test needs the archived public inputs.

```sh
PYTHONPATH="$F" python releases.py "$E" "$L" .
PYTHONPATH="$F" python verify.py "$C/native" "$B" releases.json checks.json
PYTHONPATH="$F" python report.py
```
"""
(folder / "README.md").write_text(note)
