# Scope of the D07 selection replay

**Specification fixed on 21 December 2026, before generating null draws.** The
[D07 assembler](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/assemble.py)
lists ten hand-written leads in an editorial order. The
[original instructions](../../../astra_tasks/D07_daily_2026-12-21.md)
asked for judgment about the coming week. There is no ranking algorithm to
recover. Apply the same explicit substitute to the historical data and to every
null data set. This measures the price of searching the recorded opportunities.
The PM's actual decision probabilities are unknowable.

1. Use D07 data, through its own close, including the years subsequently marked
   held in D07b. Reconstruct every standard split from the archived event
   ledgers, the unsplit and nearest sets, and the additional subject-specific
   tables with dated response histories. Include all 12 topics, using paired
   model versus survey errors for topic 10. Keep the printed ten themes as a
   narrower sensitivity, choosing one representative comparison per bullet.
   Include both the actual D07 headlines and D07b definitions for the three
   leads. Preserve the original setup conditions, calendars, eligibility,
   outcomes and overlapping samples. A market move means the published
   gross move or change, in the original quote direction.
2. For each candidate, total the observations by signal date in July–June
   blocks, keeping the entire turn of the year together. Rank the absolute sum
   across blocks divided by the square root of the sum of squared block totals.
   This permits finding either direction and keeps percentages, bp and
   forecast differences comparable. Require at least three occupied blocks
   and a positive denominator. Log excluded and repeated rows. A copied cell
   cannot change the maximum. A score cannot exceed the square root of the
   number of nonzero blocks. Take the best cell in each topic and the three
   highest distinct topic scores. Break ties by first candidate, then topic.
3. For each of 1,000 null datasets, multiply each block's full vector of
   response totals by one independent fair sign shared across the whole
   scan. Recompute all rankings. The primary percentile of each chosen
   direction is against the best cell in the entire scan. Also report each
   topic's maximum, the chosen trio in descending order against first,
   second and third place, and their sum against the top-three sum. Report
   midranks and upper-tail probabilities with ties counted in full and
   a one-draw correction. Compare rounded scores at 12 decimal places.
4. Sensitivities use the same search. Resample whole July–June vectors with
   replacement after demeaning each cell's responses per observation.
   Recompute block sums, denominators and eligibility in each bootstrapped
   dataset. Separately repeat the wild bootstrap with January–December
   blocks and with each event replaced by the sign of its outcome.
5. This conditional null asks whether responses are unusually directional
   against zero in a scan of this size. It does not regenerate underlying
   price paths, refit D07's signals to synthetic histories or remove a
   positive unconditional drift. A year can contain many correlated events,
   and adjacent years can share outcomes. The wild bootstrap assumes
   independent blocks with sign symmetry about zero. The resampling check
   instead assumes exchangeable centered blocks. These are diagnostics of
   the previously selected screen. Use the separate D07b net-return gates
   for grading and the matched controls for attribution.
