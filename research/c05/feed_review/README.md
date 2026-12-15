# Later Technicals release and regression tests

[A51 at 22:10:34 UTC](https://github.com/mayank201181/Claudemacrotrades/blob/e45a674ba0ea5776791c3fcd9a7f1a564c99bf84/indicators.json) and [A51 at 23:51:10 UTC](https://github.com/mayank201181/Claudemacrotrades/blob/6febfd8c92593f47a8dee07c807fedef4a30c249/indicators.json) on 2026-12-14 both ran before the C05 changes. **60 dates advanced and 2 regressed.** The [paired ledger](dates.csv) and [build hashes](releases.json) preserve this comparison independently of the moving branch.

| A51 group | Rows | Fresh at 22:10:34 | Fresh at 23:51:10 | Advanced | Regressed |
|---|---:|---:|---:|---:|---:|
| Commodities | 8 | 2 | 2 | 0 | 0 |
| FX Asia/EM | 30 | 0 | 15 | 15 | 0 |
| FX G10 | 46 | 0 | 45 | 45 | 0 |
| Indices | 24 | 22 | 19 | 0 | 2 |
| Metals | 3 | 3 | 3 | 0 | 0 |
| Rates | 31 | 22 | 22 | 0 | 0 |
| All | 142 | 49 | 106 | 60 | 2 |
| Subset · front futures | 6 | 0 | 0 | 0 | 0 |

Every G10 spot pair advanced. DXY was still behind. All six futures were late even though the two other commodity rows were current. MOVE became stale when its deadline passed, with no date change. A51 includes two retained German cards. The [early A49 counts](../freshness/README.md) use the original native universe.

## Cash-index revisions

ASX200 and SX5E moved back from 2026-12-14 to 2026-12-11. Later public Yahoo downloads had all four ASX200 fields and the SX5E close missing for 2026-12-14. The probes postdate both snapshots. We can reproduce a mechanism but cannot identify the original Yahoo responses.

Applying the same null masks to the most recent complete candles made each date move back by a session with the guard disabled. With [the guard](https://github.com/mayank201181/Claudemacrotrades/pull/502) the entire file remained byte-identical. Each conflicting partial revision was rejected and a complete revised candle was accepted. Recovery requires a same-source, same-date, previously verified candle in the private cache. Cold starts still expose the missing session. [Probe dates and checks](checks.json) contain no quotes.

## Treasury slope ties and Brent venue

- **A49 bandwidth ranks.** Independent pairwise squared differences and rational midranks agree with the patch on all 20,555 eligible windows. The baseline differs on 148. 354 windows contain a zero-sum spread and are excluded from that mathematical check. The patch keeps the existing availability behavior in those windows. Across all 21,923 daily and weekly rows, 150 ranks change by up to 0.96154 percentage points, with 0 squeeze threshold changes and 0 affected flag rows. Other indicators and rank availability match throughout.
- The last 60 observations contain 5 changed ranks using the native CSV directly and 4 after the extra CSV serialization in the [independent replay](../replication/sources.json). CSV reserialization shifts one of the original floating-point comparisons between equal widths.
- **Brent.** Yahoo identifies BZ=F and CL=F as NYMEX. DX-Y.NYB remains on ICE. Across calendar years 2000–2026 only 2012-10-29 differs between the package calendars. The recovered Brent history starts on 2021-03-15. All 263 weekly bars agree after the calendar correction.

## Reproduce

Use Python 3.12 and the [replication inputs](../replication/README.md#reproduce), with absolute paths. B is the pinned baseline checkout, F the audit-fixes checkout, C the acquisition directory, and E and L the earlier and later A51 indicators files. Run in this directory. The final command alone rechecks the stored ledger and regenerates this note. Revisions can erase a missing-field pattern, in which case the corresponding offline test needs the archived public inputs.

```sh
PYTHONPATH="$F" python releases.py "$E" "$L" .
PYTHONPATH="$F" python verify.py "$C/native" "$B" releases.json checks.json
PYTHONPATH="$F" python report.py
```
