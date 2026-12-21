# D07c · Testing the B-grade leads

[Decision table](verdicts.md) · [22 December UK release](uk/tuesday.md) · [Digest](codex_research.json) · [Selection](selection/section.md) · [Prior work](literature/section.md)

This is the first delivery for sterling. The other two leads and the cross-lead correction follow in the same draft. The [task](../../astra_tasks/D07c_deeper_B_leads_2026-12-21.md) at [f8ebf40](https://github.com/mayank201181/Claudemacrotrades/commit/f8ebf403905e9e1d56259a158e1cffec18c4a4ae) was verified before starting. The file and Git object both match SHA-256 `1f702504104a423e71fd6977f763ce756755b3af544f9c74033e3bfa9c5e9bc9`.

## Sterling evidence

[Protocol](uk/protocol.md) · [Calendar audit](uk/calendar_history.csv) · [7,933 directions and controls](uk/variants.csv.gz) · [Monthly controls](controls/section.md) · [G10](g10/section.md) · [Search receipts](sources/checks.csv)

D07b's pinned UK calendar, OECD vintages, release checks, cost convention, placebo generator and split are reused. D07c uses a public [direct EURGBP minute archive](sources/cross.csv.gz). The median absolute gross difference over 78 usable final releases versus [the two legs](sources/uk.csv.gz) is 0.50 bp. All 23 upgrade signs agree. [Indicators](sources/panels.csv) match the original normalized hashes, including the two 17:00 NY legs used in the current snapshot. [Shared receipts](sources/market.csv.gz) · [Pinned sources](sources/lineage.csv).

From this directory, use Python 3.12 with [the pinned dependencies](code/requirements.txt) in a full Git checkout. `bash code/sterling.sh check` runs offline. For a fresh reconstruction set `D07_WORK` to an external directory and run `bash code/sterling.sh replay`. It materializes D07b at its verified commit under the external cache, checks upstream pins, fetches only public inputs and rebuilds the results and charts. It never re-queries blocked discovery probes. Changing source files can prevent later live replays. The logged evidence remains testable offline.
