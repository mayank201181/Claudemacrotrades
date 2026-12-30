# Independent replay of the discovery null

**The best observed score was reached or exceeded by the maximum in 350 of 1,000 circular datasets.** The plus-one probability is 351/1,001, or 35.06%. No cell cleared the 5% selection threshold. This bears on the confidence grade. The independent order comparison and the odds histories remain separate.

The replay matched all 3,003 ranked cell IDs across the observed sample and the 1,000 shifted datasets. It also matched the four row-specific simulation counts and the full-search selection probability on every one of 11,350,976 discovery cells. These checks used the same frozen hypotheses, clocks and seeds.

| Check | Independently reconstructed | Disagreements |
|---|---:|---:|
| Rankable observed cells | 4,308,964 | 0 |
| Rankable rotated scores | 4,276,146,204 | 0 |
| Rotations at or above their row's qualifying hurdle | 2,008,765,558 | 0 |
| Rankable scores under state permutations | 2,208,632,928 | 0 |
| State permutations at or above their row's qualifying hurdle | 860,313,563 | 0 |
| Full-search selection exceedance counts | 11,350,976 | 0 |

The disagreements column counts cells with different eligibility or counts. The largest absolute score gaps were below 9.16 × 10⁻¹⁶ across observed cells and 5.56 × 10⁻¹⁶ across the three ranked scores in each dataset. The largest absolute difference in the sum of three scores was below 4.89 × 10⁻¹⁵. The comparison tolerance was 10⁻¹².

More than three cells reached or tied the third score within tolerance in the observed data and in 128 of the 1,000 rotations. All cell IDs agreed even in those cases. On the [195 fixed audit cells](audit_cells.csv), the independently reconstructed score vectors had identical missing masks. All 101,244 defined rotation values agreed within 2.23 × 10⁻¹⁶. All 40,087 defined state-placebo values matched exactly. A separate sample-only run reproduced the same vectors byte for byte.

## What is independent

The [new engine](replay_null.cpp) reuses only the independent [signed-panel parser](replay_full.cpp), the frozen opportunity dates, price directions, macro clocks and state labels in the execution ledger, and the C08 phase changes. No production analysis function is imported. The [runner](replay_null.py) reproduces the prescribed random streams. The [comparator](replay_null_check.py) reads the production maxima and four simulation counts only after the independent output files have been hashed. Repetition uses the same 1,000 datasets. It adds no discovery questions or draws.

The calculation checks how the original inputs are used across the entire search. The [separate source replay](replication.md) checks release and market construction on the prespecified rows. Both analyses share input histories. Neither this comparison nor the release rotation validates a historical vintage or measures out-of-sample performance.

### Reconstructing each draw

* For each source, regenerate the PCG64 stream named `Bshift|series` after the common seed prefix. Map its uniform values to the allowable forward shifts on that clock. Transformations sharing a source receive the same uniforms. Leave the release slots in place and move all signs including neutral ones. The two legs of a pair use their respective streams.
* For a dated event, report availability holds fixed under rotation. The control dates and retained event anchors therefore remain fixed. Give each anchor weight one and each eligible control weight minus the anchor count divided by the pool size in its month and phase. A case in the control pool receives both weights. Sum weights over dates with aligned releases and divide by the episode count plus ten. The implementation compresses dates between successive entries into or exits from a lookback window. Their binary answers are identical on every rotation, even if they have different weights.
* For a forward question, mark the months activated by each shifted sign. Apply assessment coverage, pair and observed state requirements, then reconstruct runs and enforce the calendar cooldown before checking returns. Censored or unmatchable first dates still consume the cooldown. Recompute the conditional mean for the selected calendar. Test rank eligibility by counting anchors with spare dates and a second year in the same stratum. The two market directions share the observation and onset calendars, but a flat move misses both.
* For the state placebo, keep signs fixed, take the original state labels on available months, permute chronological blocks of twelve including a shorter final block, and restore the holes. The prescribed `Bstate|family|year|symbol` stream is shared within each state family. Repeat onset formation and the matched comparison. These draws do not compete for the maximum.
* The shrunken score is the excess hit count over its conditional expectation divided by the episode count plus ten. Rank when at least ten anchors remain, including at least five with multiyear alternatives. Use every eligible score in the joint top three, including negative scores. Retain lower cell IDs first on exact ties. Treat scores within 10⁻¹² of an observed hurdle as reaching it. Count valid draws even when the observed cell cannot rank.

### Reading the files

The [counts comparison](replay_null_counts.csv) gives observed eligible counts, numbers of rankable rotated and state-permuted scores, sums of threshold exceedances, and the number of cells whose counts differed. Unrankable observed rows contribute zero row-specific exceedances and the full 1,000 to the maximum comparison. Every family's maximum comparison uses the greatest score from **all** 16 batches in each draw. The corrected empirical probability is (1 + exceedances) / 1,001.

The [draw comparison](replay_null_draws.csv) separates observed draw zero from the 1,000 circular datasets. The final column counts all independent scores at or within 10⁻¹² below the third score. More than three can qualify. The original [ranking table](null_top3_b.csv) contains the three published cells and scores in every draw.

### Reproducing the comparison

The [full vector comparison](replication.md#every-matching-assignment-and-simulation-score) additionally checks every shifted score and every state-permutation score, including the full pattern of missing values. It uses the common signed panels and the same draws.

Run the following on the completed discovery files. Use a fresh directory for the private binary stream. GNU C++17, zlib, Python and NumPy are required. Add `--sample` to the first command to check only the prespecified IDs. For a sample comparison the output directory in the second command can be omitted.

```sh
python research/c09/replay_null.py --work "$C09_WORK" --private "$DRAWS"
python research/c09/replay_null_check.py --work "$C09_WORK" --private "$DRAWS" \
  --out "$DRAWS/check"
```

The independent engine ran on one thread from 07:55:26 to 08:08:33 UTC on 17 December 2026. The output hashes were recorded before loading the production maxima and unsampled simulation counts for comparison.

| Sealed item | SHA-256 |
|---|---|
| Independent engine | `6eec7cc8b6a7447556b41d5d87b1f6a9f2930bfa8a1ce67067c9975835139355` |
| Independent runner | `18d7674384dcf4e6899909380a6ef19382a778d8dfe91c1761586ee775e41b7d` |
| Private row counts and observed scores | `1fd3ce79616d693c4e0fbb7d0c33422d810263a9415ef61e26ab3abf3a242b3e` |
| Private ranked cells and scores | `8be8d1541712783b846ebfc4c8d33782d1c1f2ecb09a2908535e1fe1e4c50659` |
| Private sampled score vectors | `d45d622743dd9402f402aac87e00434f50a380ce410200e2c50119c7b44619d0` |
