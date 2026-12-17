# C08 · Turning points and FX regimes

**DESCRIPTIVE** · [Study and findings](study.md) · [PM research list](leads_for_pm.md) · [As-of state](current_state.md) · [What remains open](UNFINISHED.md)

[Joint hit rates vs rho](study.md#joint-hit-rate-vs-rho-where-they-disagree) · [Portable results](C08_tables.zip) · [Export guide](#joint-tables) · [Event viewer](charts/joint/paths.html)

## Read the results

| Question | Detail |
|---|---|
| What was already known? | [Research register](prior_research.csv) and [prior work](prior.md) |
| What was visible when? | [Frozen methods](definitions.md), [data exceptions](data_notes.md), [input hashes](manifest.json) and [opening receipt](analysis_start.json) |
| Which activities turn first? | [Economy summary](best_by_economy.csv), [event hits and false alarms](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/turning_point_table.csv), [publication calendar](lead_calendar.csv.gz) |
| Is co-movement unusual in tails? | [Tail and event-window comparisons](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/tail_corr.csv) |
| How do FX correlations vary? | [Regime comparisons](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/fx_regime_corr.csv), [FX-only medians](fx_summary.csv) and [post-stabilisation windows](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/stabilisation.csv) |
| What changed after requiring a prior release? | [Matched comparisons](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/confirmation.csv), [country breakdown](confirmation_by_economy.csv) and [event-by-event timing](confirmation_timing.csv.gz) |
| What do the paths look like? | [Event profiles and heat maps](charts/README.md) |
| What was checked? | [Grid totals](grid_counts.csv), [replay](replay_checks.csv), [independent replication](replication.md), [challenge log](redteam.md) |

## Joint tables

**DESCRIPTIVE.** [Read the comparison](study.md#joint-hit-rate-vs-rho-where-they-disagree) or download the [offline chart](charts/joint/paths.html) and open the saved HTML. It works without a server. Select a quote, driver, tenor, direction and calendar or enter a path ID. The observation menu shows dated turns and recognition dates. Overlay individual paths or export their monthly hit counts with **Download event CSV**. The dashed path is always the matched group mean.

For the complete flat tables, download [C08_tables.zip](C08_tables.zip). In a writable folder run the following directly on the ZIP with Python 3 and its standard lzma module.

```bash
python3 C08_tables.zip
```

The ZIP contains the five original, byte-identical CSVs and a compact column representation of the new results. Its embedded [Python source](export_joint.py) verifies the original hashes, restores rates from exact hit counts where available, joins the original comparison rows and writes the three joint CSVs. It checks all eight SHA-256 hashes against the [v2 manifest](manifest_v2.json) and [table index](joint_tables.json). No account, Git, inputs, external packages or new simulations are needed. The tables require about 300 MB once expanded. A different local CSV with the same name stops extraction. The earlier links above point directly to the original files at the pre-addendum commit.

| File | Rows | Interpretation |
|---|---:|---|
| `joint_regime.csv` | 349,472 | Every FX comparison × two maturities × four sign combinations. Base is regime-observable history including the selected windows. Both legs’ realised volatilities enter the matched samples. [FX summary](joint_fx_summary.csv) · [Illustrations and non-overlap counts](joint_fx_examples.csv) |
| `joint_tail.csv` | 123,840 | Every tail identity. Change is inside the band versus outside. A signed release extreme is repeated across the ten family and band choices. Confirmed activity turns have all four signs in their own band. [Examples](joint_tail_examples.csv) |
| `joint_turns.csv` | 87,290 | Stack of `paths`, `desk` and `recovery`, identified by `group`. [Path totals](joint_path_summary.csv) · [Dated examples](joint_path_events.csv) · [Desk results by economy and period](joint_desk_summary.csv) · [Two-case recoveries](joint_recoveries.csv) |

**Field guide**

- All IDs are zero-based. `rho_id` links to the original FX, tail or confirmation table in its original order. Its key and statistics are copied through. Names in conflict receive a `rho_` prefix on the original statistics, including `rho_p`, `rho_q` and `rho_bh10`. `path_id` links to the offline chart. Recoveries link to the four earlier horizons via `v1_id_5`, `v1_id_10`, `v1_id_20` and `v1_id_40`. They have no same-tenor v1 return.
- `tenor` counts shared sessions. `dir_a` and `dir_b` use +1 for up, −1 for down, in the quoted orientation. Units are %, bp, percentile or turn. Probability columns are fractions. Lowercase `j_cond` counts joint hits. Uppercase `J_cond` is their share. CSV readers must preserve case. `I` is the product of marginal hit rates. `X` is excess over I. `dJ` uses the reference named below. Before rounding, `100 × dJ = legs_pp + correl_pp`.
- `n_windows` and `neff` refer to the selected sample. `n_full` and `neff_full` describe the entire eligible sample or the −6 month baseline for paths. `J_ref`, `I_ref`, `X_ref` supply the actual comparison. The reference is full history for FX and desk, outside for tails, −6 months for paths and means across matched draws for recovery. The recovery product is recalculated in each draw. `joint_lo/hi` and `correl_lo/hi` give 95% block intervals for **changes**, in probability units. Blanks mean unavailable or undefined. Zero hits can leave effective n undefined. `reason` records gaps or limited support.
- `placebo_pctl` and `placebo_x_pctl` use 0 to 100 with half ties. For FX, tails and recovery they rank selected J and X. For paths they rank changes from −6 to zero months. The desk ranks retained successful fires among subsets of the same size. In tails the p values compare both arms on each shift, so they need not follow the selected sample's percentile alone.
- `paths` averages dated events within the same country, instrument and label. Window appearances can exceed unique windows. Effective n is on the chronological union. `desk` puts the market first and activity second. Its last-fire diagnostic is identified by `asof`. Precision and coverage use all eligible fires or events in the stated period. `recovery` puts the equity index first and the quoted currency second. Each cell keeps its own calendar and controls.
- `p, q, bh10` apply to X in FX and tails, ΔX in paths, incremental precision in desk and J in recovery. `p_j, q_j, bh10_j` give the second J slot in FX and tails. See [combined screen](joint_screen.csv) and [v1 rows under the expanded adjustment](joint_v1_screen.csv.xz). Numeric p counts include all-selected comparisons fixed at one. Unavailable p values enter the adjustment at one. Every flag is descriptive.
- The [predeclared protocol](definitions_v2.md) covers calibration, gaps, recognition, horizons, support, block resampling, seeds and selection. [Independent replication](joint_replication.md), [challenge log](joint_redteam.md), [timing receipt](first_run_v2.json) and [byte comparisons](joint_replays.csv) cover the addendum.

The [packer](joint_pack.py) writes transposed CSV blocks of up to 131,072 observations per column. The ZIP uses LZMA for the original grids and stores the XZ-compressed blocks unchanged. Counts retain integer precision. Confidence bounds use four significant digits, most other displayed estimates five and p and q ten. Changes of event or placebo means keep ten. Do not recompute classifications from displayed precision. The viewer reconstructs observed paths from exact counts. Plotted placebo levels round to 0.05 percentage points.

## Verify a clean checkout

Run at the repository root. Use the [pinned package versions](manifest.json). Paths below assume the repository root is on the Python module search path, as for the original build. No data account is required. The snapshot renderer itself uses only the Python standard library. The public checker also needs NumPy, pandas, SciPy and Pillow.

```bash
export PYTHONPATH=".:${PYTHONPATH:-}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python research/c08/export_joint.py
python research/c08/freeze.py public
python research/c08/joint_freeze.py public
python research/c08/run_current.py
python research/c08/check_public.py
python research/c08/check_joint.py
```

The synthetic tests also import the repository's `technicals/` and `scripts/trendlabels/` packages, plus the pinned C01 methods. In a shallow clone, fetch that one object if absent. No observation cache is needed.

```bash
c01=$(python -c 'import json; print(json.load(open("research/c08/revisions.json"))["astra/c01-regime-signals"])')
git cat-file -e "$c01:research/c01/features.py" 2>/dev/null || git fetch --no-tags --depth=1 origin "$c01"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p no:cacheprovider -q -W error research/c08/test*.py
```

The current report replays the committed cut. It never calls a live endpoint. Download the CSVs for analysis if the GitHub preview truncates a file. Blanks are unavailable estimates, including undefined rates on zero denominators. The reported BH flags use unrounded p values within each of the two stated families. A one in that column is a descriptive screen only.

## Reconstruct the historical inputs

The local working directory is `research/c08/.cache/`. It is ignored. No raw price histories are in the PR. The [revision ledger](revisions.json) identifies the Git objects needed for original C01, C04, the dashboard and the data branches. A clone needs those objects locally to stage them with `snapshots.py`. Later requests can change even at a fixed observation cutoff. Use an isolated worktree for a new acquisition. No command below re-seals or moves the original freeze.

1. Restore the captured public downloads and normalized panels where available. [Market notes](markets_notes.md), [FX notes](fx_notes.md), [macro sources](macro_notes.md) and [alternative inputs](alt_notes.md) document the exact requests, the use of public indexed text and known obstacles to fresh acquisition. The pinned historical price readers have separate fetch and replay modes. Use `python research/c08/snapshots.py stage` to stage the C01 source files.
2. Rebuild policy with `policy.py` (add `--audit` to test prefixes). Run `markets.py --replay`, `fx_data.py --replay`, `macro_data.py` and `macro_audit.py`. Follow the [alternative series replay order](alt_notes.md#acquisition-and-replay), including the separate claims and petroleum archives. The [signed action file](policy_moves.csv) and date-only release ledgers are public.
3. For US leads, `classic.py fetch` obtains public downloads where reachable. Use `vintages.py urls` for the dated first-print requests, `vintages.py fetch` for direct requests or the same CSV through public indexed text, then `vintages.py parse` and `classic.py build`. Use ALFRED release identifiers 27 and 50 for the construction and employment calendars, respectively. The parser requires an issue-stamped header. Run `leads.py` for transforms, the deduplicated release ledger and prior-day phase histories.
4. Use `positioning.py capture` and `positioning.py weekly` for the public CFTC downloads, then `reports`, `mapped` and `implied` as distinct arguments to that script. Run `snapshots.py macro` for the pinned C01 macro inputs. Run `regimes.py` with `c01`, `special` and `states` in order. `freeze.py mapping` creates the transparent country map. The [input manifest](manifest.json) identifies every normalized analysis dependency and its expected SHA-256.
5. Verify with `python research/c08/freeze.py verify`. A mismatched rebuilt input is a different snapshot. Preserve the original calendars, definitions and receipts for audit.

## Repeat with the frozen working cache

These commands use the original input fingerprints and require the pinned branch objects, an available Liberation Sans or DejaVu Sans font, and the original data cache. Keep the five scored tables and any independent replays in separate directories.

```bash
python research/c08/turning.py
python research/c08/tails.py
python research/c08/fx_scan.py
python research/c08/stabilisation.py
python research/c08/confirmation.py
python research/c08/screen.py
python research/c08/charts.py
python research/c08/run_current.py
python research/c08/sources.py
python research/c08/pm.py
```

For a second computation run `replay.py` once with each of `turning_point_table`, `tail_corr`, `fx_regime_corr`, `stabilisation` and `confirmation`. Each writes to its own ignored directory and compares the bytes. After these comparisons, run the following checks and report builders. Use the pinned Git objects and original cached files for the first three commands. The final study generator runs after the joint comparisons below.

```bash
python research/c08/replicate.py
python research/c08/redteam.py
python research/c08/audit_confirmation.py
python research/c08/replay.py finish
```

For optional lossless chart compression, install `zopfli==0.4.3` and run `python research/c08/png_size.py`. It checks all decoded pixels before replacing a PNG. The [first-run receipt](first_run.json) is historical evidence from the original host. Filesystem modification times on a fresh Git checkout are not evidence of measurement order.

## Repeat the addendum with the frozen working cache

Use a separate working copy with the original normalized inputs, unrounded v1 grids, state masks, historical receipts and restored v1 exports. The joint stage initially expects no previous run in its ignored `.cache/joint/` directory. The Hybrid bootstrap also requires a C++17 compiler. Use the same root and environment variables as for the clean checks. Nothing here changes the original definitions, calendars or receipts.

```bash
python research/c08/joint_freeze.py verify
python research/c08/joint_replication.py select
python research/c08/joint_replication.py measure
python research/c08/joint_regime.py --workers 3
python research/c08/joint_tail.py
python research/c08/joint_recovery.py
python research/c08/joint_confirmation.py
python research/c08/joint_paths.py
python research/c08/joint_replication.py compare
python research/c08/joint_regime.py --repeat --workers 3
python research/c08/joint_tail.py --replay
python research/c08/joint_recovery.py
python research/c08/joint_confirmation.py
python research/c08/joint_paths.py --replay
python research/c08/joint_screen.py
python research/c08/joint_replay.py
python research/c08/joint_redteam.py
python research/c08/joint_examples.py
python research/c08/joint_paths.py --charts
python research/c08/joint_paths.py --event-chart 2731
python research/c08/joint_paths.py --event-chart 20324
python research/c08/joint_pack.py
python research/c08/study.py
python research/c08/check_public.py
python research/c08/check_joint.py
```

Running recovery and confirmation a second time writes separate replay files. The chart builder saves outputs to `.cache/joint/paths/`. Compare `paths.html`, `correl.png`, `legs.png` and both dated PNGs with [the gallery](charts/README.md#joint-hit-rates). With the frozen cache, `python research/c08/joint_paths.py --event 2731` emits the selected trajectory at full precision. The public browser viewer also exports every supported group's individual counts and recognition dates without that cache.
