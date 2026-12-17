# G2 and G5 independent challenge

Reviewed [G2](../../g2/findings.csv) and [G5](../../g5/findings.csv) against the pinned public tables, code and staged fixes. Dates below refer to the frozen inputs. No private History shard or raw DTCC tape was available.

## Seasonality and digest

| ID | Decision and limit |
|---|---|
| G2-01 | Upheld. Changing only the representation of rates affected 536 of 2,560 rules. [Replay](../../g2/replay_fixed.json) restores invariance with realised outcomes unchanged. |
| G2-02 | Upheld. Re-entry and mixed-edition recovery pass. Hash validation starts with the first manifest that carries hashes. |
| G2-03 | Upheld. HSTECH has four prior paths. The chart now collapses duplicate samples and labels the available span. |
| G2-04 | Upheld. An absent W53 prevented an October-only scan. [Revised view](../../g2/view_fixed.json) renders the row. |
| G2-05 | Upheld as disclosure. Of 95 older rows, 82 have no positive session-overdue flag. Keep those gaps distinct from 27 source mismatches. |
| G2-06 | Upheld. The sign-only expectation uses 339 eligible rows. The magnitude and nonzero conditions narrow the sample to 246. Overlapping entries are dependent. |
| G2-07 | Upheld. A complete five-year sample exists for 339 of 353. Five of nine qualifying rows have earlier dates. The digest applies another eligibility test. |
| G2-08 | Upheld in [fault injection](../../g2/edges_base.jsonl). Two names were advertised for a single replay. No such failure was observed in the snapshot. |
| G2-09 | Upheld. Fourteen complete samples were flat. The 0/20 control should yield unit probability for a zero directional threshold. |
| G2-10 | Upheld. TW30Y has four matches. [Independent checks](../../g2/calendar.json) support 33 Treasury paths and 99 forward moves. The remaining 87 paths precede the sample. |
| G2-11 | Supported upgrade. [Reader replay](readers_fixed.json) uses a local hash of the public file to model the new manifest. The cut qualifies 4/227, the next weekday 9/227 with six printed. Later copies withhold the list. Section 2g appears once. |
| G2-12 | Proposal. [Joint annual sign flips](../../g2/stress.json) preserve common shocks. The 32 possible flips cannot establish independence or calibrated significance. |
| G2-13 | Proposal. Seven of nine qualifying rows have a full earlier block. Only four have a same-sign majority there. |
| G2-14 | Proposal. The 2,006 monthly and 8,738 weekly Treasury observations reconcile. Holiday sensitivity is a separate question. |
| G2-15 | Upheld. [Before](periods_base.json) and [after](periods_fixed.json) compare terminal dates with scheduled closes for all 353 public series. Removing partial weeks shifts 8/16 complete Australian medians and 3/12 archive medians. TW2Y keeps its latest print. The test replays timestamps with synthetic values and preserves earlier lookup tolerances. |
| G2-16 | Upheld. [Before](units_base.json) and [after](units_fixed.json) show one and sixteen point rows in the two scans with All selected. Every cut button fits at 390 px. The pip unit also has four series in the eligible universe. |

## Hybrid and Vol

| ID | Decision and limit |
|---|---|
| G5-01 | Upheld. Strict terminal and inclusive touch tests differ at equality. [Before](../../g5/before.json) and [after](../../g5/after.json) remove six count errors and 17 rank errors at unchanged thresholds. |
| G5-02 | Upheld. Brent and FXI supplied 116 and 40 rows whose ranges ended before the posted date. A close can arrive without the corresponding high and low. |
| G5-03 | Upheld in cache replay. A later complete Yahoo bar supports a retry. Its availability at the original build time is unknown. |
| G5-04 | Upheld on synthetic prints. Correcting eight inverse aliases takes routed pairs from 92 to 100. Historical lost prints remain unquantified. |
| G5-05 | Upheld in screening. The standalone Extreme qualifies with score 52.5, below the published 76.9 cutoff. No demonstrated change to that capped shortlist. |
| G5-06 | Upheld. The pinned renderer finds 36 matching flags among 141 eligible rows despite zero Extreme headlines. |
| G5-07 | Upheld as a count error. All 24 spot probabilities reconcile. No matched-forward cell qualifies. Manual scenarios are separate. |
| G5-08 | Upheld as a label error. Of 952 cells, 841 have no eligible IV. A fixed move threshold does not establish a priced option cost. |
| G5-09 | Upheld as disclosure. Two-hour spot tolerance and nearby prior forward points are proxies. The 700 current-date slopes reconcile. Fifteen older common-date slopes support date checks only. |
| G5-10 | Proposal. Distinguish changes in expiry composition from changes in the fitted ATM curve. The public aggregate cannot recover the underlying prints. |
| G5-11 | Proposal. Nominal flags share legs and overlapping estimation windows. Family-adjusted significance needs the eligible population. |
| G5-12 | Proposal. A spread can contain its partner yield. Changing that exclusion would change the universe. |
| G5-13 | Proposal. Six spot routes remain unsupported after alias correction. Their absence cannot establish zero trading. |
| G5-14 | Upheld. [Fixed-strike replay](thresholds_fixed.json) corrects all 105 discrepancies in 396 comparisons, including 31 joint counts. A separate regime control corrects two of 35 boundary cases. Recalibration effects are unmeasured. |
| G5-15 | Upheld. The [phone check](../../ui/coverage.csv) covers 50 rankings, 20 attention and 15 directional rows. Dates previously outside the visible width or behind expansion now fit. |
| G5-16 | Upheld. [All 15 missing ranks](../../ui/vol_check.csv) among 312 populated default cells had zero eligible history. Cross-asset cells retained all 82 comparisons. |
| G5-17 | Upheld. [Base](readers_base.json) and [combined readers](readers_fixed.json) isolate each row. Both sides of all 28 ranges now have units. The desk pack dates all 24 rows and the bundle all 60. Caps remain four and ten per category. Older IV marks in 2/8 and 7/20 ratios now carry separate stale warnings beside the current RV date. Two bundle marks lag by seven calendar days. |
| G5-18 | Upheld. The 607 nominal unrelated flags and 5,671 tests measure different populations. The public shortlist cannot supply the denominator after related-pair exclusions. |

## Reproduction

Run from the research checkout with Python, Node and Playwright Chromium. Point `C06_CACHE` at the frozen [public cache](../../snapshot.py) used by the G2 and G5 checks. Include all seasonal calendars, six evolving Treasury anchor files listed in [thresholds.py](thresholds.py), public Treasury annual CSVs and both briefs. The scripts use local inputs only. Set `BASE` to the pinned checkout, and `G2`, `G5` and `DIGEST` to the three fix checkouts.

```sh
here=research/c06/challenge/g2g5
python "$here/periods.py" "$BASE"
python "$here/periods.py" "$G2"
node "$here/units.cjs" "$BASE"
node "$here/units.cjs" "$G2"
python "$here/thresholds.py" "$BASE"
python "$here/thresholds.py" "$G5"
python "$here/readers.py" "$BASE"
python "$here/readers.py" "$BASE" "$G5" "$DIGEST"
```

The last command combines reader edits in memory. It checks the existing eligibility gates and caps, the fresh and delayed windows, ordering and duplicate suppression. The real publisher has to supply the manifest before a digest can consume the new edition.

The Vol replay uses legacy ratio readings with the two dates in the text. The G5 branch's `research/c06/test_g5_pack.py` covers the new optional `iv_date`, its precedence over prose, legacy validation and rejection of malformed dates. Including existing publication and output guard tests, 41 Python checks passed. The original and extended brief both fit the unchanged size limit.
