"""Source and exception register from the exact input ledgers."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

import pandas as pd

from snapshots import CACHE,END,ROOT,sha
from freeze import verify


def document():
    m=verify()
    v=pd.read_csv(CACHE/"classic/first.csv")
    timing=pd.read_csv(CACHE/"cot/timing.csv")
    cot=pd.read_csv(ROOT/"cot_overlap.csv")
    cover=pd.read_csv(ROOT/"lead_coverage.csv")
    iv=pd.read_csv(ROOT/"iv_coverage.csv")
    shifts=pd.read_csv(CACHE/"positions.csv")
    macro=pd.read_csv(ROOT/"macro_map.csv")
    alt=pd.read_csv(ROOT/"alt_map.csv")
    c1=m["inputs"]["astra/c01-regime-signals"]
    c4=m["inputs"]["astra/c04-analogs"]
    ref=m["inputs"]["main"]
    base="https://github.com/mayank201181/Claudemacrotrades"
    timing[["report_date","release_date","quality"]].to_csv(ROOT/"cot_calendar.csv",index=False)
    fx=pd.read_csv(ROOT/"fx_coverage.csv")
    used=fx[fx.instrument.isin(__import__("positioning").FX)]
    headers=Counter(json.loads(p.read_text())["status"] for p in (CACHE/"cot/raw/weekly").glob("*.json"))
    a69=alt.loc[alt.assignment=="A69"]
    alternative=cover[cover.origin=="alt"]
    source=ROOT/"data_notes.md"
    lines=[f"""# C08 · Input coverage and exceptions

**DESCRIPTIVE** · Cut {END.date()}. Observation dates, release dates and the end of usable histories differ. [Definitions](definitions.md) give the exact timing tests. [Release coverage](lead_coverage.csv) reports the first and last observation and release, number of monthly assessments, eligibility and turn counts. [Turning rows](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/turning_point_table.csv) give the event counts after matching.

## Source decisions

- **Prior evidence.** [The register](prior_research.csv) gives public URLs, exact material opened and restrictions. Direct requests to some NBER, OECD, FRED/ALFRED, publisher and central-bank pages failed from this host, including HTTP 403, 429 and 503 responses. Use the public indexed text or paper via Exa where possible. An accessible abstract is labelled as such. Do not infer access to subscriber chronologies or the underlying proprietary models.
- **Prior work.** Use the pinned [main]({base}/tree/{ref}), [A69 notes]({base}/blob/{ref}/docs/altdata.md), [C01]({base}/tree/{c1}/research/c01), [C04]({base}/tree/{c4}/research/c04) and [revision register](revisions.json). A69's no-pass result for unconditional market tests is prior context. Its selected official links have already been screened. That selection carries over. Reuse {len(a69)} published pairings across {a69.series.nunique()} series, with {len(alt)-len(a69)} labelled analogues for the rest. The branch inventory did not contain a complete raw A69 research panel.
- **Alternative data.** [Methods and blocked sources](alt_notes.md) · [A69 and comparator map](alt_map.csv) · [release links](alt_issues.csv) · [source digests](alt_inputs.csv.gz) · [tab reconciliation](alt_crosscheck.csv). Of {len(alternative)} series, {int(alternative.n_usable.gt(0).sum())} have at least one post-launch usable assessment and {int(alternative.n_eligible.gt(0).sum())} have any strict assessments. A zero here is a missing opportunity. Monthly transforms use the same detection window across inputs, independently of the tab's short moving averages.
- **Policy.** [Policy notes](policy_notes.md) and [InterestRateDecision.com](https://interestratedecision.com) cover decision-day sources and substitutions. Keep announcement, matched-calendar, effective-date and retrospective clocks distinct in the [signed history](policy_moves.csv). The [coverage ledger](policy_coverage.csv) shows the end date, C04 overlap and clock counts. A last decision requires future confirmation. A first cut alone does not identify an insurance cycle.
- **Activity.** [Macro notes](macro_notes.md) detail {len(macro)} source histories. See [dates and clocks](macro_dates.csv.gz), [document archive](macro_documents.csv), [source descriptions](macro_sources.csv) and [older NBER history without a usable recognition date](nber_history_only.csv). A first observation of a revised history is not treated as an original release. Calendar windows and regression-free timing checks stop at verified source boundaries.
- **Non-FX markets.** [Market notes](markets_notes.md) specify exact benchmarks, public mirrors and unavailable histories. [Market coverage](markets_coverage.csv) reports publication lags and stale endpoints. Missing curves are never replaced by policy rates. Index composition, the DAX performance convention, asynchronous closes, futures rolls and changing data vendors can affect comparisons.
- **FX.** [FX notes](fx_notes.md) document the public hourly reader, the C04 exchange-index exception and failed sources. [FX coverage](fx_coverage.csv) separates complete and last-hour-only observations. Across the requested quotes, {int(used.close_only_n.sum()):,} supplementary observations have genuine closing-hour evidence. The CNY overlap cannot extend CNH backwards. FX rows with `n_strict` far below n depend on the thin close supplement. Changes to a common archive are flagged in the coverage ledger.

## Classic leads

[Inventory, transforms, orientations, clocks and source URLs](classic_map.csv). Obtain the same CSV exports from FRED/ALFRED through indexed text where the direct gateway returns 503. Release-date calendars use the ALFRED [employment](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=50) and [construction](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=27) histories.

| Archive | First matched month | Last matched month | First-print months | Last release |
|---|---|---|---:|---|"""]
    for sym,g in v.groupby("series"):
        lines.append(f"| {sym} | {g.date.min()[:7]} | {g.date.max()[:7]} | {len(g):,} | {g.available.max()} |")
    lines.append(f"""
Each matched YoY uses both legs of that dated issue. The earlier revised prefix is descriptive only. The [claims and fuel histories](alt_notes.md) supply continuing claims and aggregate petroleum via the same issue-level archives. Do not splice over a missing weekly print. The Sahm series is a retrospective reconstruction. The public ISM gap is restricted to actual archived report extracts, dated no earlier than the archive and the stated lag. Missing reports stay out. Credit-spread endpoints reflect the distributor’s history window. The copper/gold comparison uses jointly observed futures closes. Public freight histories cover different routes and traffic bases. No proprietary Conference Board or ECRI reconstruction is used.

## Positioning and implied volatility

Use [CFTC historical releases](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm) and [TFF futures-only](https://publicreporting.cftc.gov/resource/gpe5-46if.csv), with the pinned cftc-data overlap re-used on agreement. [Overlap](cot_overlap.csv) shows {int(cot.matched.sum()):,} matched weekly net observations and {int(cot.excluded.sum()):,} rejected conflicts. [Coverage](cot_coverage.csv) lists rankable windows. The aggregate is the signed seven-contract basket. It is deliberately distinct from DXY futures and cannot measure individual Asian positions. Apply release and correction clocks separately to each contract, including the public start of TFF history. Across all definitions there are {int(shifts.unwind.ne(0).sum()):,} publicly observable unwind starts.

[Timing ledger](cot_calendar.csv) is the common release calendar before contract-specific corrections and the TFF embargo. The CFTC current schedule no longer covers the entire archive. Use C01's federal-processing-day estimate, notices and backlog schedules. Archive requests initially encountered HTTP 429. Saved headers include {headers[200]:,} successful pages and {headers[404]:,} missing pages. {int(timing.quality.str.contains('archive_match').sum()):,} timestamps corroborate the schedule and {int(timing.quality.str.contains('archive_later').sum()):,} move admission later. File migrations do not establish early release. Estimated Fridays can still differ from historical publication.

The public vol-data branch contains month-end chart marks, not a daily implied-volatility tape. [Coverage](iv_coverage.csv) shows {int(iv.marks.sum()):,} dated 21-day DTCC marks for {len(iv)} quotes, {int(iv.ranked.sum()):,} with a prior twelve-mark reference. Forward application of the last admitted **label** is limited by both age cutoffs. It does not create a daily quote.

## What remains reproducible

In the public tail table, tiny negative Gaussian expected counts from floating-point subtraction display as zero. The corresponding near-zero reference probabilities are excluded from testing.

The Git history seals the [definitions](definitions.md) and [source hashes](manifest.json) before outcome measurement. The release-only ledgers, event dates, summary checks and charts are public in this directory. The original downloads, normalized observation panels and intraday price history are deliberately absent. The [replay guide](README.md) distinguishes clean-checkout verification from replay with the frozen cache. Later public downloads can differ through corrections, expired rolling windows and disappearing archives.
""")
    source.write_text("\n".join(lines),encoding="utf-8")


if __name__=="__main__":
    document()
