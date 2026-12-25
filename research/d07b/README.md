# D07b · Six confirmation tests

[Read the verdicts](verdicts.md) · [Tuesday UK note](i01/note.md) · [Quote-ready digest](codex_research.json) · [Joint test ledger](variants.csv) · [Grades](grades.csv)

Prices are the latest completed marks available at **03:00 UTC / 11:00 SGT, 21 Dec 2026**. The digest uses the common 18 Dec market date. Its n is the number of completed primary holdouts, including overlapping signals. Each article links the observations used in its discussion. The digest does not contain portfolio data.

## Provenance

1. The [task file](../../astra_tasks/D07b_confirm_2026-12-21.md) at [59425d4](https://github.com/mayank201181/Claudemacrotrades/commit/59425d4720aa91c9181aea97653483c23a5b48f5) matched SHA-256 `9d07e79f286265c5e8ed5ea7f9fad69a53d8efe74d276f3210156e74a666f665` before work began.
2. [37 prior papers and public implementations](prior_research.csv) came first in [691bd4d](https://github.com/mayank201181/Claudemacrotrades/commit/691bd4dbd444fb7e4833b619bf65597050b76711). Each item’s rules say what had already been studied.
3. [Rules](rules.md) were committed and pushed in [f89fbb9](https://github.com/mayank201181/Claudemacrotrades/commit/f89fbb95081369caed3101b9466c378390c80861) before opening the return panels. [Git identifiers](freeze.csv) include each file’s blob and the common commit. The prior D07 scan already covered the later period. The split therefore measures stability conditional on selection. Fresh events are needed for a prospective test.
4. [The UK delivery](https://github.com/mayank201181/Claudemacrotrades/blob/0ced939ace1b267a34d632c693bea68099b6aabf/research/d07b/i01/note.md) was verified on the draft branch on Mon 21 Dec at 03:25:58 UTC.
5. The [shared reconstruction](code/inputs_d07.py) reads pinned [D07](https://github.com/mayank201181/Claudemacrotrades/tree/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code) and [C12](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code) functions directly from Git. It verifies [15 normalized series](code/panels.csv) and the publication-dated CFTC panel against the D07 SHA-256 values. Of [125 source payloads](code/market_sources.csv), eight Yahoo wrappers and the Japanese yield update differ from the D07 raw bytes. The 18 Dec Japanese observation is kept separately. All 15 original price and yield histories reproduce exactly through their own end dates.

## Where to look

| Item · appendix | Tests | Prior review | Inputs and timing | Limitation that matters |
|---|---:|---|---|---|
| [1 · UK GDP](i01/section.md) | 63 | [UK](i01/prior_research.csv) | [Calendar](i01/calendar.csv) · [Minute audit](i01/minute_checks.csv) · [Receipts](i01/sources.csv) | No isolated upgrade and no intraday gilt |
| [2 · Dollar](i02/section.md) | 20 | [FX](i02/prior_research.csv) | [17:00 inputs](i02/execution_sources.csv) · [Coverage](i02/coverage.csv) | Overlapping runs and limited direct index hours |
| [3 · Gold](i03/section.md) | 6 | [Gold](i03/prior_research.csv) | [Inputs](i03/sources.csv) · [Real-yield proxy](i03/proxy_audit.csv) | Inflation proxy changes the signal |
| [4 · Korea](i04/section.md) | 12 | [Korea](i04/prior_research.csv) | [KRX](i04/sources.csv) · [Derivatives](i04/derivative_sources.csv) | Flow timing and a missing crisis-date FX fix |
| [5 · Oil](i05/section.md) | 7 | [WTI](i05/prior_research.csv) | [EIA](i05/sources.csv) · [Earlier years](i05/presample_bounds.csv) | Three matched Wednesdays and partial older coverage |
| [6 · Taiwan](i06/section.md) | 6 | [Taiwan](i06/prior_research.csv) | [Closes](i06/sources.csv) · [Action clocks](i06/chip_clocks.csv) | News inside the holding period is known only later |

Every item contains the same four outputs.

- **events.csv** lists each completed variant-date. Gross is the change in the quoted instrument. Net equals direction × gross less one positive cost allowance. Units are percentage points of return except for the UK yield diagnostic in bp. Dates denote the relevant market session. The same observation may contribute to several tests.
- **summary.csv** reports training, holdout, main and earlier samples separately. Dates refer to signal or entry anchors as defined by the item, not necessarily the start of exposure. The split is within each eligible series. Means, medians, wins, SEs, t statistics and p values use net outcomes. The maximum number of disjoint windows counts shared endpoints as overlap. Inference uses a calendar-day Bartlett kernel with the longer of the specified lag or realized holding span.
- **cells.csv** gives event counts, eligible non-events and replacement by clock or horizon stratum. Weekdays are Monday = 0. For matched draws the pool is non-events only. Shuffles include the events and reassign the labels. The complete rule for each comparison is [here](rules.md). Of 114 registered cells, 15 have no held event. Of the other 99, three lack a complete matched pool, the two short-history 17:00 index +10 cells and other EIA days. All six primaries have both nulls.
- **robustness.csv** reports the return statistics after best-event deletion and within decade, five-mark sign and the prior 50/200 average states. The requested descriptive cuts do not redefine the trade. For calendar entries, information through the entry close can be contemporaneous with the fill.

## Inference and verification

- [Estimation](code/inference.py) fixes the random seed by variant, sample and null. The rank is the percentile of the actual mean, with ties receiving half weight. A p-value counts ties in the upper tail and adds one to numerator and denominator. Grading uses the requested 1,000 draws per feasible null. Tiny cells may have few distinct outcomes even with 1,000 draws.
- [Joint adjustment](code/family.py) uses each registered direction’s one-sided holdout HAC t against zero, with a Student reference and n−1 degrees of freedom. The [114-row ledger](variants.csv) includes 42 rows with fewer than three holdouts, charged p = 1. All controls, coincident samples and alternate clocks remain in the denominator. The Benjamini–Hochberg correction covers this family only. It cannot correct the preceding search, thin cells or a poor reference distribution. Moving a control into the primary slot after the test is excluded.
- [Finite-pool audit](code/null_audit.py) checks sampling error on exactly the same two nulls for all six primaries. It counts every combination for five matched tests, including the 243 ordered draws with replacement for oil. For the other seven, round each payoff down and up on a 0.001 percentage-point grid and convolve the distributions of the sums. Subset counts preserve sampling without replacement within each cell. The two tail probabilities bracket the original finite-pool tail up to floating-point error. [All 12 checks](null_audit.csv) agree with the simulated decisions at 5%. A zero count means the comparison set contained no equally favourable draw. It provides no guarantee about future returns.
- [Offline checks](code/check.py) independently reconstruct the chronological splits, signed costs, hits, medians, means, disjoint counts, HAC pair sums and tails, all 3,329 robustness rows and null arithmetic. SciPy separately checks BH. The six item checkers cover session timing, pricing, exclusions and route-specific diagnostics. [Primary tables](code/scorecard.py) must match the report. Local links, charts and digest fields are checked as well.

## Replay

Use a full clone of this branch with Git history, Linux, Bash and Python 3.12. Run from `research/d07b`. These commands keep downloaded public inputs and the virtual environment outside the repository. The first check runs offline once the [dependencies](code/requirements.txt) are available.

```bash
export D07_WORK="$(mktemp -d)"
python3.12 -m venv "$D07_WORK/venv"
source "$D07_WORK/venv/bin/activate"
python -m pip install -r code/requirements.txt
bash code/rebuild.sh check
```

To regenerate the numerical evidence and charts from public sources, use `bash code/rebuild.sh replay` in the same environment. This also runs the offline checks and the additional cache checks. [The driver](code/rebuild.sh) sets import paths, verifies the brief and rules before acquisition and uses the original task dates. It fetches missing pinned Git objects for D07, C12 and [codex-inputs](https://github.com/mayank201181/Claudemacrotrades/tree/129a27a53f0e26708a1ac8dec02e5ee4936073f6). Its other inputs are the successful dated receipts, including the stored D07 contract checks where individual WTI requests were unavailable. Failed providers are excluded from the replay.

Replays preserve original receipt times. Live public endpoints can revise a series, remove a file or age out an hourly window. A differing normalized panel stops the shared rebuild. Existing original payloads under the external cache can be reused. Published event evidence remains independently verifiable without fetching prices. Raw inputs, full price histories, caches and credentials are excluded from the branch.

## Sources wanted

See the [decision report](verdicts.md#sources-wanted) and each appendix for failures, references and the limits of each proxy. No login or key was used. The unavailable intraday instruments and missing pre-sample observations remain unverified.
