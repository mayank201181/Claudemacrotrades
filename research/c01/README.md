# C01 · Research files

Start with the [study](study.md), [frozen protocol](definitions.md), [audit results](checks.csv) and [registration receipts](manifest.json). The holdout has been consumed. Ordinary review requires no market download or simulation. The [source ledger](sources.csv.gz) gives hashes and public URLs. Raw market files, event tapes, draw matrices and unrestricted holdout estimates remain outside Git.

## Read the cells

- Join by `cell`, the exact text key `asset|variant|h|regime|bucket`. A prefix of `@` denotes the class pool. `all|all` is the unconditional comparator. [Grid](grid.csv) includes unmeasurable keys. See [inventory](inventory.csv), [contracts](contracts.csv), [coverage](coverage.csv) and [cleaning counts](cleaning.csv) for eligibility, direct CFTC mappings, sample gaps and costs.
- [IS](cells_is.csv.gz) and [validation](cells_validation.csv.gz) contain the complete grid. [Directions](directions.csv) fixes the orientation. [Candidates](candidates.csv) is the immutable positive intersection. The published [holdout](cells_holdout.csv.gz) is its exact subset of the full test, with labels and paired control means appended. Empty candidates stay in the file. The full-grid digest in `holdout_runs` refers to the sealed internal table. The delivery digest refers to the published extract. The internal label digest is for plain CSV, the published file is gzip.
- [Labels](labels.csv.gz) covers the full grid. Inspect `measured_splits` and `n` before interpreting a grade. `n=0` means missing evidence. Only `BASELINE` applies to unconditional rows. [Counts](label_counts.csv), [gate attrition](gate_counts.csv), [medians](medians.csv) and [SPA](spa.csv) summarize the same trials. In aggregate files, uppercase `ALL` means that dimension was aggregated. Different groupings overlap. Do not add their counts.
- The `atr_*` and `unit_*` columns describe **net unstopped** forward returns. Hit rates are fractions. Units are percentage points or bp for yields, positive for a rise before applying side. `ev_gross` and `ev_net` are **stopped** means in R, with the realized exit close including overshoot. `delta_atr`, `delta_unit` and `delta_ev` subtract the same signal over all eligible dates. Pool deltas match constituents. `members` counts contributing instruments. `n` counts overlapping trades.
- `pct_a` ranks the incremental ATR statistic under regime-block permutations. `pct_b` ranks stopped net EV under matched dates. Both use a 0–100 scale. `p_raw`, `rw_p`, `q` and `spa_p` use a 0–1 scale. The gate uses signed `dsr_z`. `dsr_prob` is its normal CDF. Exact formulas, missingness rules and seed streams are in [definitions](definitions.md).
- [Current regimes](current_regime.csv) distinguishes the usable release from the latest published release and any pending input. [Signal lookups](current_signals.csv) use the instrument's own last completed close, which may precede the common cutoff. `value_unit` identifies sign, policy spread in percentage points, trend sign or positioning z. `frozen_side` applies the IS orientation. Only `lookup=linked` joins to a cell. Inactive, missing and unavailable rows are preserved. A linked cell can itself have no historical trades. [Section 8](section8_desk.py) is the only optional dashboard reader.

## Review without unlocking anything

From the repository root in the pinned [Python environment](requirements.txt), `python research/c01/delivery.py` checks the public artifact hashes, registration, counts and joins. The [rebuild comparison](rebuild.csv), [replica differences](comparison.csv), [sample](replication_sample.csv), [clock checks](clock_audit.csv), [statistical checks](stat_checks.csv) and [adversarial review](redteam_notes.md) document the independent tests. The [candidate challenges](redteam_candidates.csv.gz) show individual failed gates. These files are sufficient to inspect the decision without ranking discarded holdout cells.

## Reproduction record

Linux, CPython 3.12, single-threaded BLAS per worker. Source adapters import the repository's A49, Hybrid and volatility code at the base revision recorded in the manifest. Source details are in [FX](fx_notes.md), [rates](yields_notes.md), [macroeconomic](macro_notes.md), [policy](policy_notes.md) and [COT](cot_notes.md) notes. The indexed release calendars and evidence tables are included. Downloaded market data are excluded. The optional early-close diagnostic in `yields_probe.py` additionally uses `pandas_market_calendars`.

The following is the development sequence for a **separate audit tree**. `WORK` denotes a fresh, absolute path outside the repository. `RAW` is the retained archive or a new source tree. For a new snapshot only, `python research/c01/assemble.py --source "$RAW" --fetch` collects public sources. A fresh download can differ from the registered bytes as vendors revise history, change their hourly windows or retire series. It cannot replace the archived snapshot for an exact rebuild. Both original clean builds began from the same captured bytes and receipt sidecars.

```bash
export PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
C="$PWD/research/c01"
R="$WORK/registration"
A="$WORK/build_a"
B="$WORK/build_b"
mkdir -p "$R"
cp "$C/definitions.md" "$C/prior_research.csv" "$R/"
python "$C/design.py" --directory "$R" --contracts "$RAW/cot/metadata.csv"
for build in "$A" "$B"
do
  python "$C/assemble.py" --source "$RAW" --target "$build" --registered "$R"
  python "$C/run.py" develop --root "$build" --directory "$R" --workers 4
done
python "$C/run.py" seal --root "$A" --twin "$B" --directory "$R"
python "$C/compare.py" --root "$A" --twin "$B" --directory "$R"
python "$C/rehearse.py" --a "$A" --b "$B" --registration "$R"
```

The rehearsal used validation only. `compare.py` runs the independent programs and development checks. The original run started the first replica early and reused its output at preflight. The coordinator then committed the candidate hash **before** the single `run.py launch` invocation with both builds, the registration directory and four workers. This consumed the permit and performed independent verification in the same job. Both builds aggregated the same one-time holdout payoff tape. A second launch on this registration is rejected. A new evaluation would be a separately disclosed rerun.

The final publishing steps only read the sealed estimates. `summaries.py --root "$A" --directory "$R"` exports tables and current states. Its optional `--desk` argument points to the separate directory of dated public cross-checks. `report.py --root "$A" --directory "$R"` renders this study from those tables and the FX cleaning ledger. The report describes the frozen findings and asserts that its narrative still applies. Neither publishing script refits a rule or evaluates a trade.
