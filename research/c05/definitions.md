# C05 E6 · State context grid

**CONTEXT ONLY · A58/C01 found no tradable edge.** The table describes historical
changes conditional on two observations at a completed close. There is no
selection step, trading rule, cost model, multiple-testing claim or holdout.
Freeze this file and its SHA-256 receipt before computing any forward moves.

## Universe and clocks

- Use the same canonical daily series, completed session cutoffs and asset
  classes as the C05 summary. Include every asset and all available clean
  history, once per canonical instrument. FX uses hourly observations on the
  17:00 New York roll. Never substitute Yahoo daily spot FX candles.
- Use each instrument's observed native sessions in date order. Do not fill
  missing days. Holidays, source gaps and the shorter histories of some
  markets can change the calendar span of a fixed number of observations.
  Revisions and contract rolls in the supplied history remain in the sample.
  This describes the current data vintage and current membership.
- Both the asset and its class comparison end no later than that asset's
  last completed session date. A stale asset keeps its own date and lag.
  A class includes its target asset. A missing history contributes no moves.

## Grid and units

Publish the Cartesian product in this order for each asset and each class
comparison, including empty cells. The current row points to its matching
state and extension bucket. Do not rank or filter by outcome.

| Dimension | Values |
| --- | --- |
| TL1 short trend | down, up |
| Signed extension from SMA20 | low, middle, high |
| Following sessions | 5, 20 |

1. Reproduce TL1 on the supplied history. True range uses the largest of
   high minus low and each extreme's absolute distance to the previous
   close. Use the close for a missing extreme, so a close-only series uses
   the absolute change. The first bar has no range. ATR20 is the arithmetic
   mean of the latest 20 ranges through session t.
2. Start short trend at the first SMA35 using the sign of SMA5 minus SMA35,
   with an initial tie up. Subsequently flip up strictly above +b ATR20
   and down strictly below −b ATR20. Otherwise hold. Use b = 0.5 for FX
   and DXY, 0.25 elsewhere.
3. At every t compute (close − SMA20) / ATR20. Rank against the same
   asset's **preceding** 1,260 sessions, using at least 252 finite prior
   extensions. The fractional rank is (number below + half the number
   tied) / number valid. Rank below 1/3 is low, above 2/3 high, and the
   rest middle. Never fit terciles on a later sample. A missing extension
   or nonpositive ATR makes the state ineligible for that date.
4. Measure (close at t+h − close at t) / ATR20 at t. Require a completed
   end bar. Changes retain the quote's sign. Positive means a higher quote,
   yield, ratio or spread, as defined for that row. A hit means the move
   has the sign of the short trend at t. Zero counts as a miss.

## Sample and uncertainty

- Within each cell independently take the earliest eligible start date.
  The next start must be at or after the end of that window. Endpoints may
  touch because their one-session increments then do not overlap.
- In a class, keep all eligible assets starting on a selected date as one
  cluster. Block further starts until the **latest** end in that cluster.
  Each selected start date has weight one split equally among its constituent
  moves. This prevents simultaneous moves from inflating sample size.
  Report both non-overlapping dates (n) and individual moves.
- For n below 40, print **too few** and withhold all distribution estimates
  and intervals. For n of at least 40 show the 25th percentile, median and
  75th percentile in ATR units and hit rate in percent. Use weighted
  empirical quantiles, taking the first value that reaches the target mass.
  If mass equals the target exactly, average that value with the next.
- Draw 1,000 circular moving-block bootstrap samples, each of n date
  clusters, taking consecutive blocks of five with uniformly random starts
  and truncating the final block. Keep contemporaneous members together.
  Use NumPy PCG64 with seed 20261215 reset for each cell. Report 5th and
  95th percentiles of the bootstrap medians and hit rates, using linear
  interpolation. These are descriptive 90% intervals. Dependence can
  extend beyond the block. Comparisons across cells are not independent.
- Every cell carries **CONTEXT ONLY** and the A58/C01 no-tradable-edge
  verdict, including suppressed cells. No absolute price, candle or
  observation-level outcome is published.
