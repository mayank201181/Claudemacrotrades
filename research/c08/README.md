# C08 · Turning points and FX regimes

**DESCRIPTIVE** · [Study and findings](study.md) · [PM research list](leads_for_pm.md) · [As-of state](current_state.md) · [What remains open](UNFINISHED.md)

## Read the results

| Question | Detail |
|---|---|
| What was already known? | [Research register](prior_research.csv) and [prior work](prior.md) |
| What was visible when? | [Frozen methods](definitions.md), [data exceptions](data_notes.md), [input hashes](manifest.json) and [opening receipt](analysis_start.json) |
| Which activities turn first? | [Economy summary](best_by_economy.csv), [event hits and false alarms](turning_point_table.csv), [publication calendar](lead_calendar.csv.gz) |
| Is co-movement unusual in tails? | [Tail and event-window comparisons](tail_corr.csv) |
| How do FX correlations vary? | [Regime comparisons](fx_regime_corr.csv), [FX-only medians](fx_summary.csv) and [post-stabilisation windows](stabilisation.csv) |
| What changed after requiring a prior release? | [Matched comparisons](confirmation.csv), [country breakdown](confirmation_by_economy.csv) and [event-by-event timing](confirmation_timing.csv.gz) |
| What do the paths look like? | [Event profiles and heat maps](charts/README.md) |
| What was checked? | [Grid totals](grid_counts.csv), [replay](replay_checks.csv), [independent replication](replication.md), [challenge log](redteam.md) |

## Verify a clean checkout

Run at the repository root. Use the [pinned package versions](manifest.json). Paths below assume the repository root is on the Python module search path, as for the original build. No data account is required. The snapshot renderer itself uses only the Python standard library. The public checker also needs NumPy, pandas, SciPy and Pillow.

```bash
export PYTHONPATH=".:${PYTHONPATH:-}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python research/c08/freeze.py public
python research/c08/run_current.py
python research/c08/check_public.py
```

The synthetic tests also import the repository's `technicals/` and `scripts/trendlabels/` packages, plus the pinned C01 methods. In a shallow clone, fetch that one object if absent. No observation cache is needed.

```bash
c01=$(python -c 'import json; print(json.load(open("research/c08/revisions.json"))["astra/c01-regime-signals"])')
git cat-file -e "$c01:research/c01/features.py" 2>/dev/null || git fetch --no-tags --depth=1 origin "$c01"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p no:cacheprovider -q -W error research/c08/test_scan.py research/c08/test_confirmation.py research/c08/test_stabilisation.py
```

The current report replays the committed cut. It never calls a live endpoint. Download the CSVs for analysis if the GitHub preview truncates a file. Blanks are unavailable estimates, including undefined rates on zero denominators. The reported BH flag uses the unrounded joint grid. A one in that column is a descriptive screen only.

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

For a second computation run `replay.py` once with each of `turning_point_table`, `tail_corr`, `fx_regime_corr`, `stabilisation` and `confirmation`. Each writes to its own ignored directory and compares the bytes. After these comparisons, run the following checks and report builders. Use the pinned Git objects and original cached files for the first three commands.

```bash
python research/c08/replicate.py
python research/c08/redteam.py
python research/c08/audit_confirmation.py
python research/c08/replay.py finish
python research/c08/study.py
python research/c08/check_public.py
```

For optional lossless chart compression, install `zopfli==0.4.3` and run `python research/c08/png_size.py`. It checks all decoded pixels before replacing a PNG. The [first-run receipt](first_run.json) is historical evidence from the original host. Filesystem modification times on a fresh Git checkout are not evidence of measurement order.
