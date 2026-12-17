# C14 data archive

**Study through 16 December 2026.** This branch holds the output tables outside the two code reviews.
Read the [two-page PDF](C14-study.pdf), [findings](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c14-catalyst-research/research/c14/study.md),
[29 comparisons](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c14-catalyst-research/research/c14/comparisons.md)
and [methods](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c14-catalyst-research/research/c14/README.md)
in [the research draft](https://github.com/mayank201181/Claudemacrotrades/pull/698).

**[Download the offline reader](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/astra/c14-catalyst-data/research/c14/results/explorer.html)**
by saving the link as `explorer.html` (48.2 MiB). Open that file in a current browser. Select a cell, choose a catalyst, compare the three horizons
and switch between the whole sample and the two halves. Save that cell's 87 rows as a smaller CSV.
All calculations use public sources. The reader needs no network connection.

## Tables

- [Inclusive](results/inclusive) and [exact](results/exact) contain the same 21,186 cells.
  Each view has 1,843,182 rows split across eight compressed files. Each of the seven indicators, 21 pairs
  and three-or-more appears at two, five and ten sessions. Inclusive allows coincident indicators.
  Exact isolates singletons and pairs among fully observed records. Excluded records remain in the totals.
- Each wide row places the positive arm beside the negative arm, the unconditional daily comparison
  and all readings in that cell. Each arm includes the two chronological halves. Counts below 20 are thin.
  Direction, overlapping start dates, missing schedules and market composition matter.
- Within each directory, `summary.csv` counts directional results across horizons.
  `coverage.csv` shows exclusions. `directional.csv` retains directional splits with at least 20 positive
  observations at every horizon. `episodes.csv`, where applicable, checks concentration by date.
- [Meeting events](results/meetings.csv), [coverage](results/meetings_coverage.csv) and
  [splits](results/meetings_splits.csv.gz) are a separate 19-bank analysis. The
  [meeting study](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c14-catalyst-research/research/c14/meetings.md)
  documents early gaps and distinguishes advance schedules from historical event dates.
- The remaining [evidence tables](results) link to the published
  [C13 event IDs](https://github.com/mayank201181/Claudemacrotrades/tree/4098b52c62c35eb563b091765a79fe5a522ab437/research/c13).
  Start with `tags.csv.gz`. Codes are 1 present, 0 absent and −1 unknown. No raw publisher tapes are included.

Run `sha256sum -c SHA256SUMS` inside [results](results) after checkout.
