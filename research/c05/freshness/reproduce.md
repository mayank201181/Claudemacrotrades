# Reproducing the source checks

The pinned releases, the lookup table and the on-disk format are described in the [reconciliation notes](../reconciliation/README.md#reproduce). Start with its `collect_tl1.py` and `collect_technicals.py` steps. Keep inputs and temporaries in a private working directory outside the checkout. No secret or login is required.

`T` is pinned main `eed500e1` and `P` is the audit-fixes checkout. The Technicals replay was measured on `743f7844`. `F` is the absolute path to this directory. `D` contains the two pinned snapshots, `C` contains `tl1` and `native` and `L` is a scratch output directory. All paths are absolute. Use the repository's Technicals and Hybrid dependencies. These probes use no randomness.

## Offline checks

The saved receipts are sufficient to re-render the incident narrative with `python "$F/report.py"`. To regenerate the before/after fixtures from the public capture, run

```bash
mkdir -p "$L"
export PYTHONPATH=.
I="$D/technicals-data/index.json"
cd "$T"
python "$F/inspect_snapshot.py" "$D"
python "$F/regress.py" "$I" "$F/../reconciliation/sessions.csv" "$C/tl1" > "$L/regress-baseline.json"
cd "$P"
python "$F/regress.py" "$I" "$F/../reconciliation/sessions.csv" "$C/tl1" > "$L/regress-audit-fixes.json"
python "$F/check_kernel.py"
python -m pytest -q tests/technicals scripts/trendlabels
```

`regress.py` checks the actual calendars for the sampled dates. It injects a synthetic future observation, an exception marker, one forming hour and a 24-hour FX path. No price levels appear in its output. `cal_schedule.py` and `check_calendars.py` also take the index path for calendar diagnostics. `reply_metadata.py` reads the TL1 raw cache. `factor_row.py` and `tl1_edge_patch.py` preserve intermediate development diffs against the baseline and the earlier audit checkpoint `374d1c3f` respectively. They only print a diff.

## Live probes and local replay

Public responses can change. Some probes use a rolling live window. Their original observations are in [receipts.json](receipts.json). Re-fetching after vendor revisions or archive expiry cannot recreate unreleased historical responses. A cloud 403 stopped the separate `dtcc_depth.py` ZIP check at the availability probe. Skip refused sources.

```bash
cd "$T"
python "$F/probe.py" "$I" > "$L/probe.json"
python "$F/inspect_vendor.py" "$I" > "$L/vendor.json"
python "$F/clock_probe.py" "$I" > "$L/clock_probe.json"
python "$F/verify_endpoints.py" "$I" > "$L/endpoints.json"
python "$F/check_cash.py" "$C/tl1/raw" > "$L/cash.txt"
python "$F/official_clock.py" "$I" > "$L/official-clock.json"
python "$F/boe_shapes.py" "$I" > "$L/boe-shapes.json"
python "$F/boe_check.py" "$I" > "$L/boe-check.json"
cd "$P"
python "$F/overlap.py" "$I" > "$L/overlap.json"
python "$F/check_fresh.py" "$C/tl1-fixed-v2" > "$L/tl-final-v2.json"
python "$F/refresh_public.py" "$C/native" "$C/fresh-v2" > "$L/acquire.json"
python "$F/refresh_public.py" "$C/native" "$C/fresh-v2" --replay --out "$C/fresh-derived-v2" > "$L/refresh-v2.json"
python "$F/inspect_head.py" "$C/fresh-v2"
python "$F/check_cohorts.py" "$C/fresh-v2"
python "$F/fx_diagnostics.py" "$C/fresh-v2" > "$L/fx-gaps.csv"
python "$F/fx_alternates.py" "$L/fx-gaps.csv" > "$L/alternatives.json"
python "$F/evidence.py" "$D" "$L" "$L/receipts"
```

`refresh_public.py` acquires the two FX groups and six front contracts only. The first live run used the refreshed spot observations and a separate refresh of the seven overnight instruments after adding the delivery check. `--replay` rebuilds the dated cards on that working copy. The FX repair step can still check the public CNH exception ledger. `evidence.py` verifies the observed incident signatures before writing new receipts, so a changed source path may cause an assertion. Do not overwrite the original evidence with a later vintage.
