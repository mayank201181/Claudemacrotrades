# Independent replication of joint hit rates

**DESCRIPTIVE · PASS** · 25/25 comparisons. See [the audit by cell](joint_replication.csv).

| Grid | Passed | Numeric fields | Paired missing fields | Max error excluding effective n | Max effective n error |
|---|---:|---:|---:|---:|---:|
| regime | 15/15 | 526 | 44 | 3.05e-16 | 1.7e-10 |
| tail | 10/10 | 342 | 18 | 8.88e-16 | 2.67e-11 |

The [independent Python implementation](joint_replication.py) follows the [v2 definitions](definitions_v2.md)
and imports no C08 or Hybrid estimators. It uses the frozen market histories, releases, event dates,
v1 identifiers and state labels. Data acquisition, state construction, the other grids and the
study-wide screen are outside this check.

- **Sampling used eligibility alone.** Each slot has a separate PCG64 permutation with seed 20261217.
  Take the first eligible v1 key with at least two block widths inside and outside. Slots cover
  both tenors and all four sign combinations, daily and weekly FX, activity turns and large moves
  versus FX, equities, yields and monthly or quarterly releases. Zero hits and missing intervals
  stay in the sample.
- **The replica rebuilt trading calendars, publication windows, event masks and FX strikes.**
  Every included release must fall after entry and by expiry. Checks cover counts, release timing
  eligibility, J, I, X, signed attribution, effective n via a Bartlett lag sum, 199 paired block
  draws using explicit positions and 1,000 placebos using joint volatility bins or direct shifts.
  Both placebo means, percentiles and unadjusted rank probabilities enter the comparison.
  Assigned publication lags remain subject to the v1 caveats.
- **The audit uses unrounded study rows.** Counts and preferred signs must match exactly.
  Absolute tolerances are 1e-08 for effective n and 1e-11 for other estimates.
  Empty fields and NaN both denote missing estimates. A numeric zero never matches a missing value.
- **To replay the audit**, run `python joint_replication.py` here with the frozen inputs and
  staging grids in `.cache`. The stages `select` and `measure` save independent estimates before
  `compare` opens the two study grids. Run `python -m unittest test_joint_replication` for
  [synthetic boundary tests](test_joint_replication.py).

SHA-256 of selected keys `26a126ef5b8e6d92c8774ee601ed2747080f86be24de90e65e2719885aaab843`

SHA-256 of independent estimates `467d648d5e77a7873365535a199ba9b72d0905edc42ca28b3a032c891e27cc81`
