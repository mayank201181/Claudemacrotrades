# Independent replay of the original selection

**The reconstructed top three had a combined score of 0.432625. Of 1,000 shifted searches, 871 reached or exceeded it.** The joint p-value is 0.8711. The original three leads reproduce in order, but their scores are common when the same selection rules operate on displaced publication histories. This check concerns selection and leaves the episode estimates and confidence grades separate.

| Original order | Lead and event | Events | Score | Rank exceedances | Rank p | Maximum p |
|---|---|---:|---:|---:|---:|---:|
| 1 | PMI_USA before IP_USA trough | 27 | 0.151568 | 885 | 0.8851 | 0.8851 |
| 2 | curve2 before SPX 10% stabilisation | 42 | 0.148135 | 713 | 0.7133 | 0.9191 |
| 3 | IP_USA before DXY peak | 29 | 0.132923 | 845 | 0.8452 | 0.9920 |

Each p-value uses (1 + exceedances) / 1,001. Rank comparisons use the same rank across searches. Maximum comparisons use the highest score in each search. For the top rank the two comparisons coincide. No observed threshold tied within 10⁻¹². The [audit table](replay_selection.csv) retains the unrounded results.

## Independent checks

* The replay took the 3,710 keys and four periods from the pinned C08 archive. It reconstructed the opportunity and alarm calendars from dated source records and the pinned close histories. All 2,584 mask fingerprints agreed with the separately generated support export. The export served only as a comparison.
* All 25 checked fields on all 14,840 archived rows agreed at C08 publication precision. Those 371,000 comparisons include direction, exposure and match counts, hits, placebo means and tails, lead times, alarms and reasons for missing estimates. Pooled C08 BH adjustments span other tests and are outside this replay. All 15 observed shortlist IDs matched in order.
* The replay matched 31,886 all-history events, 13,055 in 2000–17, 9,056 from 2018 and 15,923 under strict eligibility, counting each series and target combination separately. The all-history coverage conditions admitted 945 keys. Requiring three events in each split left 697. Of 154 sources, 63 had under 48 slots and lacked a two-sided 24-slot roll. None of their 1,584 keys met the full and split coverage conditions.
* Of the 37 observed qualifiers, 25 remained after keeping the first per economy and series. Shifted searches had 24–78 qualifiers and 17–39 distinct pairs. Fourteen draws contained an exact score tie before duplicate removal. Larger samples precede smaller samples at equal score, followed by ascending series, instrument, event, economy and family. No published top-three pair tied.
* Across all 1,000 shifted rows, the 3,000 ordered IDs and 2,000 qualifier and distinct counts agreed exactly. The 3,000 scores and 1,000 sums agreed at 15 significant digits. The largest difference before display rounding was 5.55 × 10⁻¹⁶. Recounting exceedances from [the production shifts](null_top3.csv) gave identical results. The [observed keys, scores, counts and p-values](selection.json) agreed at full precision. The 12 selection fields in [the primary table](primary.csv) agreed at publication precision.

## Approach and provenance

The independent code uses the original signed assessments, target event dates, eligibility and prior-day phase histories. These are shared source observations. This is an implementation check of the search in [the frozen definitions](definitions.md), with no new sample and no new hypothesis.

For each key and period, the replay draws C08's 1,000 matched sets once. To reconstruct sampling without replacement, it reverses the sequence of slot deletions within each stratum. For each source it rolls all signed assessments together, including zeroes, with eligibility fixed to the original slots. It counts event hits from the union of shifted 30–270 day windows using daily cumulative counts. In the reverse direction it counts how many matched sets cover each possible alarm, preserving unmatched dates in all draws and censoring incomplete windows. Explicit date comparisons and a direct shrinking-pool sampler check these operations on synthetic cases.

The independent rankings were sealed on 17 December 2026 at 08:21:03 UTC before opening the production shift file. The [receipt](replay_selection_seal.json) records SHA-256 digests of the ranking code, reconstructed routes, aggregate shift inputs, archived-row checks and independent results. The two passes below require the pinned C08 directory and the private input snapshots under the work root. Choose an empty private directory outside the repository.

~~~sh
python research/c09/replay_selection.py --work "$C09_WORK" --private "$PRIVATE_AUDIT"
python research/c09/replay_selection_compare.py --private "$PRIVATE_AUDIT"
~~~

## Every shifted comparison

The public [pairwise check](audit_rotations.py) compares both programs even when a result cannot enter the ranking. It uses the exact calendar masks verified in the earlier source reconstruction, so it needs only this draft and the pinned C08 directory. It reads integer arrays at function return, leaving the frozen programs unchanged.

* **14,840,000 shifted period rows** and 14,840 identity rows agreed on the eligible opportunities, cases, complete alarm windows and direction. For every roll, we compared the actual and total matched hit counts, alarm and miss counts, total matched misses and false-alarm decision. The matching calendar does not depend on the roll. All 69,920,000 individual dates across the 1,000 matched sets agreed, including their order within a set.
* The [period table](rotation_check.csv) counts shifted rows only in the five fields from draws_with_events onward. A row with positive lift can fail other filters. A false-filter pass requires an alarm and a false-alarm rate no higher than the matched mean within tolerance. The screen applies this restriction to the full-period row. The sets reuse dates across phases and questions.
* The [receipt](rotation_check.json) matches both original independent digests for the hit shares, matched means and false-alarm decisions, and for the ordered leaders. Its additional integer digest processes each key and period in the same order. It covers matched dates as unsigned little-endian 16-bit days since 1900-01-01, then the five count vectors listed above, each including the identity first, as unsigned little-endian 32-bit integers.

With the full C08 archive extracted as in the [test instructions](README.md#test-suite), use a new output directory. A short check can append `--sample`.

~~~sh
python research/c09/audit_rotations.py --private "$C09_WORK/rotation-check"
~~~
