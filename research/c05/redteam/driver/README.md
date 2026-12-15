# E5 · Divergence replay

[Repaired replay](wire.json) as of 2026-12-15T00:21:00.297263+00:00 checked all 98 targets against the serialised summary. 77 had both horizons. 14 were stale, 3 had short histories, 2 closed early, 1 had no input and 1 lacked a required driver. Unavailable horizons had no flags.

- Fit a centred regression by pivoted QR at each interval start. Rebuild the prior calendar dates for local equities, factor units, linked contributions, ATR, residual history and unrounded two-sigma flags. The check reuses the canonical input panel, holiday definitions and recorded factor selections. It independently solves the arithmetic on those selections.
- All 158 calculable intervals used labelled local refits on this snapshot. This includes 4 thin-FX intervals withheld from the summary. Maximum absolute differences were 4.9e-05 ATR and 4.98e-05 standard deviations. Every field was within its own rounding tolerance.
- The [earlier spot check](spot.json) used the original source clocks and normal equations. It covered 18 horizons including 1 direct Drivers fit, and independently checked 5 pre-window slope vectors. These are separate vintages.
- [Before](before.json) and [after](after.json) are synthetic development controls. The candidate now rejects an orphaned prior fit, measures staleness despite a supplied zero lag and uses close-only ATR when one bound is missing. It also suppressed all 24 missing-observation cases. The fixture clock comes from the seed.

## Reproduce

Run from E5 with `R` pointing to the absolute `research/c05` directory. `C` is the public-input cache from the [source replay](../../freshness/reproduce.md), including `tl1-fixed-v2`. `D` holds the pinned data checkouts including `drivers-data` at `b8663823`. `P` is a fresh scratch directory outside Git. The offline replay also uses the cached E4 responses in `C/ratios` (same-stem JSON URL metadata and binary response files) and E5's completed SOX observations in `C/divergence/SOX.csv`. Keep all source histories outside Git. Later observations or revisions can change the counts.

```sh
export PYTHONPATH=.
E="$R/redteam/driver"
python "$E/probe.py"
python tests/c05_divergence_spot.py "$C" "$D"
python "$R/verify_pipeline.py" "$C" "$D" "$P" --fixed
python "$E/recompute.py" "$C" "$P" "$D"
```

For the earlier synthetic control run the probe with `--before` and E5's pre-fix module from commit `46496e50`. The assembled replay used E5 `9a93e1eb` and the [chart comparison](../../replication/e2/README.md) used UI `58ec3cf5`.
