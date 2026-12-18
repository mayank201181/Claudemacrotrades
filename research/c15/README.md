# C15 comparison data

The [research branch](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c15-regimes/research/c15) contains the study, definitions, tests and [offline reader](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c15-regimes/research/c15/query.md). Use the **results** directory on this branch as input. It holds derived public research tables through 16 December 2026. No vendor tape is needed to inspect a result.

Start with `results/cells.csv` and `results/cuts.csv`. Choose the series number, its partition and a cut. Each partition has indices, arm statistics, daily control summaries, a convenience review and the 500-draw results. XZ shards each have a header. A given arm can serve several catalyst labels. Exact and inclusive comparisons can overlap, as can fixed and rolling periods.

In the results directory, run `sha256sum -c SHA256SUMS` to check the complete archive. Use the matching C15 code for the additional cross-file audit and the read-through from C13 and C14.
