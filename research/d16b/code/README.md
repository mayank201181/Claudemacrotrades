# D16b replication

These are three selections from the D16 scan of twelve topics, each with many splits. Reusing the original observations reproduces the scan. Same-date cross-asset evidence shares its shocks.

## Audit trail

- Fetched main at `b5b44cfbaa6b6f8e566ddfb6e9f084a6a60ec326` and verified the [brief](../../../astra_tasks/D16b_confirm_2026-12-30.md) with SHA-256 before reading. The [inference protocol](../rules/inference.md) and all three analysis programs were committed in `ed75da3` before outcome computation. Calendar inputs were downloaded separately. `4c9a7c2` added the first nominal auction, year-boundary and D+2 display fields before the JGB test. `8b9a571` pinned extra metal bars before the ISM test. No change to the selected signals, clocks, cutoffs, costs or grading.
- Two policy-calendar omissions surfaced when checking the first run. The BIS historical rate alone misses the 11 August 2000 exit from zero. The [decision record used by D16 T11](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/events.csv) supplies that date. The same file supplies November and December 2006 decisions before the auction calendar begins in January 2007. All overlapping UK and ECB hike dates agree. This restores two earlier Japanese sales and one German sale to their respective conditional samples. The eight primary BoJ cases, draws, controls and grade are unchanged. The year-end ledger identifies incomplete windows and counts only observations already in the file.
- UK and German ten-year auction dates use the Forex Factory archive in [T02](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/details/t02_sources.csv). Keep actual auction records only. Curves use the [T09 pinned receipts](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/details/t09_sources.csv) for `uk_ak.csv` (BoE nominal spot, checked against `uk_full.csv`) and `fresh_de10.csv` (Bundesbank Svensson). Dated marks are percentages. Union the XLON or XETR calendar with reported dates as in T09 and keep unobserved scheduled sessions blank. [European inputs by sale](../europe_auction_marks.csv) include the preceding date. An auction archive is not an official issue-by-issue completeness audit.

- The first verdict and complete JGB ledgers were committed at `076c4fd` before either US confirmation. The initial interval for the JGB q was 99.995% to 100%. The final three-test calculation replaces that provisional bound. `1441c13` and `76a1e20` added FV source and clock checks before the payroll run. `4795cfd` parsed a text field in the older earnings check as numeric. `2bfbeb9` added later contract IDs for daily FV and DX checks. Delivery-month coverage changed, with no change to the intraday test. The [earlier survey](https://raw.githubusercontent.com/raj-rao-rr/BBG-ECO-EXCEL/e7da7237a2a5b96e46aa8d963883172a68f91d87/Output/bloomberg_economic_releases.csv) contains payroll and unemployment medians. The [first payroll vintage](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/7c2d526b037382f7bd6031206dfe3449eb6b4f6c/research/c21/tables/payroll_vintages.csv) agrees on all 83 overlapping releases. The [FML archive](https://raw.githubusercontent.com/vojtechbrezna/FML-project-repository_GROUP5_MacroeconomicSurprises/b4b83a1914d5aedfc53c1c71e4fe7f5c05794478/FINAL%20-%20Datasets%20used%20for%20final%20analysis/macro_surprises_final_fedincl.csv) supplies the earlier monthly wage proxy. Details of the rounding exception and missing hours appear in the report.
- `59798b7` added the 2023 silver tape and a separate futures check before the gold run. `757155e` retained the original D16 return for inference and separated the revised 1 December GC quote for the execution path. That commit also extended the same silver source to 2019–22 as a separate, ungraded coverage check. `eb2a43e` added input receipts and independent checks of rolling lookbacks, the Naver mark and DX identifiers. The grades use the original cross-market votes. No alternative split entered a verdict. After the first draft, [a separate two-date audit](../gold_silver_gaps.csv) checked the remaining XAG gaps against HistData bid bars. UTC open labels are converted to New York minute ends. The feed supplies no trade volumes. All 31 valid marks from one feed are required, and this check has no vote in the grade.

## Source map

| Panel | Inputs and outputs |
| --- | --- |
| Japan | [T11 inputs](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/details/t11_sources.csv), [historical MOF file on codex-inputs](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/jp/mof_jgb_yields.csv), [public source receipts](../jgb_sources.csv), [annual legs](../jgb_lookbacks.csv), [standalone Naver observation](../jgb_market_quote.csv). |
| Jobs | [D16 T04 code](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/code/t04_prices.py), [source receipts](../jobs_sources.csv), [extra survey and FX receipts](../additional_sources.csv), [five-year clock validation](../jobs_clock.csv), [TU delivery check through the next close](../jobs_rolls.csv). |
| Gold | [D16 T02 code](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/code/t02_marks.py), [source receipts](../gold_sources.csv), [independent DX IDs](../gold_dx_contracts.csv) from the DX_late.csv entry in jobs_sources.csv. |
| US release calendars | [Four feeds with URL, timestamp and SHA-256 per field](../forecasts.csv). The 30 December UTC cutoff is 15:28:19. A repository timestamp identifies a file revision when the source gives no collection time. Empty forecasts are preserved. |

For both US studies, `jobs_fx.py` reconstructs the dollar basket by multiplying six FX price relatives raised to fixed signed exponents. The official index series is shown separately. Both endpoints and at least 75% of the minutes must be observable in each currency. The dollar results in the ledgers are in price bp, except when D16 provided DX or DXY point changes for jobs. The gold half-hour comparison starts with the last pre-release close and ends at 10:30 New York. A positive execution outcome denotes the specified directional move after one charge. The Treasury price units and gold USD/oz paths are not comparable in size.

## Reconstructing the paths

[Signed observations](../path_marks.csv) are ordered by sequence within each date and asset. Price gains consistent with the tested direction are positive. For the cash proxy, a yield rise is positive. Point observations have equal low, high and last values. Tokyo futures bar times are approximate starts. Their endpoint labels are vendor dates only. US bars are labelled by New York end time. The 2 November 2026 delayed gold series starts at 10:01 in spot, so it has its own zero anchor. This file contains derived changes over the event windows only.

For each entry, subtract the signed value at that entry from subsequent observations, include zero for immediate close-out, then deduct the cost once. TU changes on four recent dates show decimal rounding of at most 0.0000128 in units of 1/128. The path ledger retains that precision and the [offline check](path_verify.py) verifies it against the input quote precision before using the same half-unit grid as the published TU results. The 108 paths comprise 16 cash and 12 futures JGB paths, 26 discovery and six earlier TU paths and 48 gold paths. Missing high-frequency observations remain unmeasured.

## Offline verification

From the repository root, run `python -B research/d16b/code/verify.py` with Python 3.12, NumPy, pandas, SciPy and Pillow. This requires neither Git history nor network. The command checks the brief hash, the three input ledgers, case dates, matched pairs, net paths, exact null tails, completeness rows, source receipt formats and local links. It computes BH independently with SciPy. Each item also has its own verifier. The optional `python -B research/d16b/code/jobs_verify.py --raw` checks TU, TY, DX and DXY directly from their pinned input files after checking hashes.

## Full rerun

Use the versions in [requirements.txt](requirements.txt) in an isolated Python 3.12 environment. From a checkout of this branch with the original Git objects available, run the following commands. The public data fetches write to the ignored `research/d16b/.cache/`. The programs overwrite the derived ledgers and PNGs in this directory.

```bash
git fetch --no-tags origin astra/d16-daily-20261230 codex-inputs
git cat-file -e 173b257d30600dd44e8abeda7598ecd012220f6b^{commit}
git cat-file -e 7347b50e9ea982b251341c058608c93cbc1b2d0a^{commit}
cd research/d16b
export OPENBLAS_NUM_THREADS=1
python -B code/europe.py
python -B code/jgb.py
python -B code/turns.py
python -B code/joint.py --first
python -B code/jobs_early.py
python -B code/jobs.py
python -B code/tu_rolls.py
python -B code/forecasts.py
python -B code/gold.py
python -B code/silver_gaps.py
python -B code/path_marks.py
python -B code/audit_inputs.py
python -B code/joint.py
python -B code/verify.py
```

The search programs use D16's saved tables at the pinned revision, including missing marks and the original choice sets. The three small per-item JSON files hold the editorial text and the measured inputs for `joint.py`. It recomputes q, grade, `joint_chance.csv` and `codex_research.json`. The independent verifier tests those inputs against each analysis. Narrative and snapshot dates are specific to this run.

Some public URLs return changing vintages, especially the MOF monthly workbook, Treasury daily curves and Yahoo intraday bars. The intraday feeds have short retention. A later download may differ or expire. Keep a receipt mismatch visible and use the checked-in ledgers for an offline audit. The public inputs and D16 tables were read without writing to either source branch.
