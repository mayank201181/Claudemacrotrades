# C05 reproduction and review

[Audit](../audit.md) · [Findings](../audit_findings.csv) · [Field differences](../replication/max_diffs.csv) · [Reconciliation](../reconciliation/later/README.md) · [Source dispositions](../freshness/README.md) · [Prior art](../prior_art.md)

## Review order

The research PR is independent. It holds the scripts, full denominators, receipts and the [pre-outcome freeze](https://github.com/mayank201181/Claudemacrotrades/commit/4788040b08608ee6187631c68efc57702e19b11f). Runtime PRs use parent branches to isolate each change. New fixes in an earlier parent can postdate a child branch point. To reproduce the complete candidate, apply **each three-dot diff** in order. Checking out the last branch on its own omits later parent fixes and the parallel UI.

| Work | Draft | Parent |
|---|---|---|
| Audit and frozen definitions | #497 | main |
| Freshness and correctness | #502 | main |
| Summary and jobs | #506 | #502 |
| Model distances | #507 | #506 |
| Breadth and currencies | #510 | #507 |
| Ratios | #511 | #510 |
| Driver residuals | #513 | #511 |
| State context | #514 | #513 |
| Change list | #515 | #514 |
| UI | #509 | #507, consumes later sections when present |

[assemble.py](../assemble.py) checks and applies the diffs in a new detached worktree without committing or updating a branch. The [suite receipt](receipt.json) records the tested main revision under `base`. In a clone with the draft refs fetched, run from the research checkout with `OUT` set to a new directory outside Git.

```sh
BASE=$(python -c 'import json; print(json.load(open("research/c05/verification/receipt.json"))["base"])')
python research/c05/assemble.py "$BASE" "$OUT" --prefix origin/astra/c05-
```

The [job check](jobs.json) validates YAML, shell syntax, inline Python syntax, main-only conditions, cache identity and file lists. The existing A51 `retained` marker is conditional. It is absent on the two German cards in the cold replay, which lacks their retained source history. The code retains proof validation and a synthetic regression test for that path. The [existing consumer smoke test](consumers.json) feeds the two releases into the relevant functions of `scripts/bundle/bundle.py` and `scripts/deskpack/deskpack.py` offline. Neither existing reader currently requests the new summary. Their configuration and downstream jobs are outside this change.

## Evidence and input boundaries

- Run `python research/c05/context_freeze.py` and `python research/c05/assemble_audit.py` from the research checkout to verify the digest and rebuild the Markdown and CSV. The report uses only committed observations. No outside requests are necessary. The [original acquisition](../reconciliation/README.md#reproduce), [incident and post-cut replay](../freshness/reproduce.md) and [second unpatched comparison](../reconciliation/later/README.md) each retain their own cutoffs.
- Use Python 3.12 with the Technicals and Hybrid requirements, pytest and PyYAML. The independent indicator checker uses the TA-Lib Python distribution 0.8.4. Use Node 24, the locked test and site dependencies, Playwright and Chromium for display checks. The pre-existing standalone options tests also require FinancePy 1.1.2 and its dependencies. Keep private working directories, native market histories, generated charts and raw console logs outside the repository.
- `D` contains the pinned branch checkouts. [Original and later SHA values](../reconciliation/later/receipt.json) cover main, Technicals and TL1. The replay used [Drivers](https://github.com/mayank201181/Claudemacrotrades/tree/b8663823440cdc0f3cd15d455ba5b3ccb50330b9) and [CFTC](https://github.com/mayank201181/Claudemacrotrades/tree/d5822896965eaa81a8d2dbdbeacfc741ed1df1d5). `C` is a private cache from acquisition. `P` is a new private scratch path for the assembled replay. Use absolute paths. Public feeds can change vintages or stop serving a file. A timestamp alone is insufficient to recreate an unavailable response.
- For new public observations, run `python research/c05/verification/ratio_inputs.py "$C" --live` on a fresh cache for the four permitted [E4 inputs](ratio_inputs.json). The divergence checker with `--fetch-sox` captures its extra index. A coincident current cutoff and a complete response are necessary for a current comparison. See [source check](ratios_live.json) and [cached check](ratios.json). Germany failed on the source call. A cached run has no body for it. Stop on a source refusal. Do not substitute a desk quote from another clock. The later Japanese check uses `python research/c05/freshness/mof_followup.py "$C"` after capturing the current MOF response separately with `--live`.
- [Source and precision checks](../replication/README.md) cover identical histories and direct comparisons separately. [TM1 parity](../reconciliation/README.md#detailed-tm1-replay) uses the public calculation offline. No live symbol settings, private output, SQL, credentials or source overrides are required. Re-acquisition after a different date does not reproduce a historical publication.

## Local release check

Run these from the assembled checkout. Each program writes only to its stated scratch output or stdout. The first command expects the pinned TL1 and Technicals cache from the source replay. The expected missing-comparison warning on the first join reflects the earlier public release. The script then inserts the newly audited same-build comparisons before it writes the summary.

```sh
export PYTHONPATH=.
R=research/c05
python "$R/verify_pipeline.py" "$C" "$D" "$P" --fixed
python -m technicals.audit "$P/technicals-data"
python "$R/verification/jobs.py" "$P" "$D"
python "$R/verification/consumers.py" "$P" "$D"
python "$R/verification/study_ranks.py" "$P"
python "$R/verification/band_ties.py" "$P"
python "$R/redteam/lineage/wire.py" "$C/tl1-fixed-v2" "$P" "$D"
python "$R/redteam/lineage/ties.py" "$C/tl1-fixed-v2" "$P"
python tests/technicals/c05_breadth_replay.py --cache "$C" --data "$D" --fixed "$P"
python -m scripts.trendlabels.check_ratio_rows "$C" "$D/trend-data/labels.json" --replay
python tests/c05_divergence_spot.py "$C" "$D"
python "$R/redteam/driver/recompute.py" "$C" "$P" "$D"
python tests/technicals/c05_context_replay.py --cache "$C/tl1" --labels "$D/trend-data/labels.json"
python "$R/redteam/context.py" "$C" "$P"
python "$R/redteam/context_ties.py" "$C" "$P"
python tests/c05_changes_spot.py "$C" "$D"
```

The first [floating comparison](study_ranks_floating.json) found a disagreement on one Bollinger rank. Both implementations could separate identical standardized distances. The [rational check before](band_ties_before.json) also identifies a second affected endpoint. The [final study comparison](study_ranks.json) uses exact signed square order on whole-bp Treasury windows. [All historical endpoints](band_ties.json) agree on those windows. The same test independently rebuilds all family nets, latest flags and one- and five-observation changes on histories past warm-up. The four short histories have no eligible percentile.

Use [the E2 commands](../replication/e2/README.md), [mobile and desktop checks](../ui/README.md) and [additional Node tests](../ancillary/README.md) for the rest. The display-clock comparison runs as `node research/c05/ui/ny_release_check.cjs ORIGINAL ASSEMBLED`. Existing chart access is simulated with offline fixtures.

## Suites

[suites.py](suites.py) accepts a scratch log directory and tag and runs in the current checkout. Use it on the original main and the assembled tree, in disposable worktrees with the offline npm cache populated. Groups `js`, `py` and `extra` can run separately. The separate Python group returns a nonzero exit for the same Exa prompt assertion in both checkouts. SQL-dependent timing, scoring and ingestion tests are excluded. The supplemental runner disables network connections and SQLite construction. No test sends a digest, refreshes a hosted job or stages files for publication.

```sh
python "$R/verification/suites.py" "$LOGS" after --groups js py
python "$R/verification/suites.py" "$LOGS" after --groups extra
```

After collecting both log sets and checking the supplemental Node receipt, run `python "$R/verification/verify.py" "$P" "$LOGS" before after` from the assembled worktree. This checks site file hashes, clocks, label compatibility, rank shapes, public field guards, row coverage and the UTF-8 byte limit. The [receipt](receipt.json) contains no prices. The proposed public contract is in [docs/ta_summary.md](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c05-what-changed/docs/ta_summary.md) with the later source-clock and exact-tie changes in [the E1 parent](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c05-ta-summary/docs/ta_summary.md).
