# The first new CFTC report

**The first Monday release reconciled for 36 of the 37 monitored contracts.** The CFTC’s [futures-only downloads](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm) and the named API fields matched on all 432 current entries. That comprises 360 long and short entries across 180 participant groups and 72 open-interest entries across two reports per contract. The USD Nikkei code was absent in both TFF and Legacy. Its history stayed dated 8 December. Both Trend and CFTC identified it as late in a local rebuild.

The [pinned build](../refs.csv) came before the 16 December release. [The API replay](actual.json) ran against the corrected code. It passed 3,441 comparisons including the retained Nikkei history. The seven-day and last-report changes use the same baseline on this transition, six days before Monday. The 16 December positions are due on Friday 18 December. Only the [simulated second report](transition.json) exercises that replacement in this review.

## The mixed release was observable

Each [time](availability.csv) is the start of a probe in UTC. Queries run concurrently and have separate response times. The observations bound the order seen by this reader. They do not establish the first public access time. The latest three direct files were captured at 20:32:17 UTC. The API had all three families in the 20:32:56 probe.

| Families with 14 December data | Current primary rows | Missing Legacy groups on current rows | Old comparisons on pin | Old comparisons on draft |
|---|---:|---:|---:|---:|
| TFF only | 26 | 52 | 364 | 0 |
| TFF and Disaggregated | 36 | 72 | 504 | 0 |
| All three | 36 | 0 | 0 | 0 |

For each missing group the original producer populated three net ranks, three net z-scores and one net/OI rank. The two rows of counts describe successive states. Do not add them. [Pinned code](files_main.json) and [draft code](files_fix.json) used the same publisher observations. Each reconstruction includes earlier official history and adds only the families present at that stage. All current direct-file long, short and OI fields were separately checked against the API once complete.

**Scope.** This is evidence of a mixed input state and a reproducible defect. The scheduled [dashboard job](https://github.com/mayank201181/Claudemacrotrades/blob/6ca027b/.github/workflows/cftc.yml#L7-L10) starts at 20:45 UTC on Wednesday. No evidence here places that job inside the partial interval. No job was run or changed for this review.

## Reproduce

From each application checkout use the paths to this research checkout. First run [transition.py](transition.py) with `--actual` for the publisher API history. Then run [release_files.py](release_files.py) for the independent file comparison and partial states. The direct files rotate. The script requires the original 14 December downloads in `$C06_CACHE/first-release` once they roll. It refuses to silently substitute later data. The receipts give their SHA-256 values. The API-only replay remains available independently, subject to publisher revisions.

[Sample.py](sample.py) takes saved JSON outputs as arguments and writes the reduced availability table to standard output. It collapses identical observations at the same second. The historical publication order cannot be re-observed from a later API snapshot. No raw positions, prices or source files are included.
