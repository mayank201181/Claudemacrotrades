# Independent replication

**DESCRIPTIVE · PASS · 25/25 sampled cells.** The [audit table](replication.csv) compares
10 FX regime cells, 6 tail or event-window cells and 9 turning-point
cells. The check covers 675 numerical entries and 3
blank entries. The largest absolute discrepancy outside the likelihood fit was
6.81e-14. Counts require exact agreement. The absolute tolerance
for other estimates was 1e−10, with 0.0002 for independently optimized likelihood statistics.

## Selection before comparison

The sampler reads identifiers and observation counts only. It sorts each eligible pool by
the key fields in [replicate.py](replicate.py) and uses NumPy PCG64 to draw without
replacement. Each stream uses the [frozen](definitions.md) SHA-256 convention with fields
`20261217|replicate|stratum`, substituting the stratum name in the audit table.
The draws are stratified and deliberately exclude low counts. There were no redraws.

- Each FX frequency contributes three currency drivers, one rate or equity driver and
  one commodity or VIX driver. Each row needs at least 40 selected observations.
- Tails require at least ten selected observations. Draw one upper and one lower joint
  tail, then one official and one market comparison for each of the ±3 and ±6 month windows.
- Turning points require at least five matched events. Draw three macro cells, one
  each for FX and both equity thresholds, and one each for first or second, last and
  penultimate policy decisions. All period variants enter the eligible pools.

## What the check covers

The replicator verified the [manifest](manifest.json), reused the frozen events, phase
history, state masks and normalized panels, and imported no study code. It rebuilt
daily and Friday returns, monthly target changes, joint thresholds and event windows.
It replayed the variance correction, paired block intervals and circular placebos from
the paired observations. On the activity side it checked the release clock and rebuilt
the turn direction from the signed monthly inputs on admitted dates. It reconstructed
target support, scoring, matched draws and false alarms. Each of the 1,000 random
draws per comparison uses the original seed convention.

The table's `original` and `replay` columns compare the raw correlation or hit rate.
The placebo columns compare the mean shifted correlation or the mean matched hit rate.
The `fr` columns give the variance-adjusted correlation. The `p` columns refer to the
raw screening comparison. Maximum errors cover all tested numbers, including interval
endpoints and counts. This checks computation conditional on the common inputs.
It does not independently source the data, rebuild all calendars or regime classifications,
audit the other grids or validate the grid-wide multiple-testing adjustment.

## Independently fitted Longin–Solnik diagnostics

The fit uses a scalar search for the Gaussian benchmark and constrained SLSQP for
the two observed generalized Pareto margins. These numerical differences are reported
separately from the correlation estimates and their placebos.

| Cell | Field | Original | Replay | Absolute difference |
| ---: | --- | ---: | ---: | ---: |
| 11 | `ls_lr` | 18.161505823 | 18.161586936 | 8.111e-05 |
| 11 | `ls_null` | 0.32931733459 | 0.3293168385 | 4.961e-07 |
| 11 | `ls_p` | 2.0293958551e-05 | 2.0293094187e-05 | 8.644e-10 |
| 11 | `ls_rho` | 0.57717269649 | 0.57717063738 | 2.059e-06 |

## Reproduction

Run `OPENBLAS_NUM_THREADS=1 python research/c08/replicate.py` after rebuilding the
normalized panels and three raw grids with the pinned packages. The stages
`select`, `measure` and `compare` may also be run separately in that order. The script
saves the sample, independent measurements and field-by-field differences in the
ignored `.cache/replication/` directory. Saved locks cannot be silently replaced.

- Selection SHA-256 `a22ad34eed5fb1544cd059f3d84f8ca38e6a2da2b4ccbde0ae617e50c07f2c17`
- Independent measurements SHA-256 `6c72a133b5bab8c4adc8dc2adcdd69f70c58bdcebed96f2206b0a6d53ccc47c2`
