# Porting the terminal-window engine to TypeScript

## Starting point

The public source is the May commit `6f3e201eefcffe685360d5f588d53746b6077451`. Both scanner files duplicate several helpers. The public tree did not expose `client/src/lib/stats.ts`. Names proposed for that module below are new names. Match them to the private app's existing Wilson and percentile helpers when integrating. Keep an explicit legacy switch for archive replays and display the selected mode.

- [Conditional scanner](https://github.com/mayank201181/hybrid-pair-selection-package/blob/6f3e201eefcffe685360d5f588d53746b6077451/client/src/lib/dualPeriodCondProb.ts)
- [Co-mover scanner](https://github.com/mayank201181/hybrid-pair-selection-package/blob/6f3e201eefcffe685360d5f588d53746b6077451/client/src/lib/coMoverScanner.ts)
- [Asset formulas](https://github.com/mayank201181/hybrid-pair-selection-package/blob/6f3e201eefcffe685360d5f588d53746b6077451/client/src/lib/assets.ts)
- [Divergence card and color thresholds](https://github.com/mayank201181/hybrid-pair-selection-package/blob/6f3e201eefcffe685360d5f588d53746b6077451/client/src/pages/ConditionalProbPage.tsx)

## CLI dashboard defaults and file boundary

The PM-facing entry points are `hps.scan_source` for a pluggable price source, `hps.scan` for wide frames, and `python -m hps --source-dir <directory> --anchor EURUSD --direction below --move 2 --tenor 63 --years 5`. A directory may contain `EURUSD.csv` or `EURUSD.parquet` with one row per observation (date and close, optional high/low) and optional `metadata.csv`. Providers normalize yields to percent levels and preserve input fixing labels. Supply a separate already publication-lagged rate panel for forward estimates, and a separate co-timed FX panel or trusted clock metadata for strict alignment. No internet access or built-in public quote history is required for this path.

Keep the original dashboard defaults in the TypeScript product: spot strikes, overlapping maturities, direction and move calibrated on the chosen sample, Wilson bands, original ranking and all eligible rows. The Python research batch separately applies the corrected configuration. The dashboard's new default diagnostic adds effective n to the existing unadjusted display. It leaves the number of eligible starts and the raw count of anchor hits visible. For conditional HR the Bartlett HAC diagnostic uses `(jointHit - condHR * anchorHit) / mean(anchorHit)` on daily rows, lag T−1 and an implied-binomial-variance denominator, capped at the raw anchor-hit count. For unconditional joint HR use its own indicator and the raw window denominator. An unestimable effective count is null with a reason. A Wilson interval may remain defined at a boundary.

In the file/API response the keys `table1`, `table2`, `comovers` and `card` carry the original rankings. A conditional row contains `n_windows`, `anchor_hits`, `n`, `n_eff`, `cond_hr`, `individual_hr`, `joint_hr`, side (`direction`), strike (`move`), signed move quantiles, and separate full/recent objects. Co-movers preserve their unrounded calibrated marginal under `individual_hr`, with the realized marginal at the displayed strike under `realized_individual_hr`. Retain the full dates and probability units in `meta`. Opt-in changes add an `options` object with independently scored HR, n, effective n, interval, rank, q, placebo, quantiles and status. A missing common fixing or unavailable funding can withhold an adjusted rank without removing its original row. The independently re-ranked `options_card` uses adjusted absolute divergence across the full eligible universe. Use strict JSON null for undefined values. See `dashboard.md` for the complete operational example.

## 1. Resolve the fixing, calendar and terminal strike before counting

**Change** `fetchAssetPrices` and `computeHitRate` in both scanners. In `dualPeriodCondProb.ts`, also replace the repeated hit logic in `computeCondStatsWithBreakdown`. In `coMoverScanner.ts`, replace the per-window hit checks inside `runCoMoverScan`. Have both callers use `stats.ts` functions `alignFixings`, `makeWindows`, and `terminalHit`.

```ts
// Pseudocode. Positions refer to a sorted, unique, common observation calendar.
observations = innerJoin(byObservationDate(anchor), byObservationDate(candidate))
aligned = chooseSharedFixing(observations, sourceMetadata, requestedClock)
for (i = 0; i + T < aligned.length; ++i) {
  window = { start: aligned[i], expiry: aligned[i + T] }
  require(window.expiry.timestamp <= cutoff)
  if (leg.kind === 'rate') move = 100 * (yieldAtExpiry - yieldAtEntry)
  else if (leg.kind === 'fx') {
    // S is quote currency per unit of base. Both rates must be known at entry.
    tau = actualCalendarDays(window) / 365
    forward = spot * (1 + quoteRate * tau) / (1 + baseRate * tau)
    move = 100 * (spotAtExpiry / forward - 1)
  } else move = 100 * (priceAtExpiry - priceAtEntry) / abs(priceAtEntry)
  hit = direction * move >= strikeMagnitude
}
```

Read both currency legs of the rate differential in decimals. Store rate tenor, publisher, day count, availability time and maximum staleness. Use a market forward outright if actually observed with matching settlement conventions and fixing. A rate differential proxy can differ from executable NDF/FX forward points. Preserve that field in the result. Missing either rate makes the forward-struck cell unavailable. Zero is valid for a yield or curve spread. Use explicit finite-value checks. The May source's `!aE` suppresses zero.

Use one published fixing for both legs when available. Examples include joint ECB reference quotes and like-for-like H.10 observations. An Asian index close and a later FX fixing require a shared timestamp for strict ranking. Keep daily-date and one-local-session-lag results as labeled sensitivities. Derive the lag on the Asian instrument's native observations. Keep US-listed proxies on their own exchange clocks. Preserve holidays so forward-filled quotes cannot create a new window. Store actual first/last observations and the fixing or proxy for each cell.

## 2. Rebuild cross quotes in the displayed direction

**Change** the ordered `computeFrom` operands in `assets.ts` and the two scanner copies of `fetchAssetPrices`. For CADJPY, CADCHF, CHFJPY, NOKJPY, SEKJPY, NOKSEK, SGDJPY and SGDCNH, the input arrays contain the base-currency-per-USD leg first. The public division function evaluates first divided by second. Swap the operands for these named quotes once in the catalog, or derive them from currency units.

```ts
perUsd[c] = nativeQuoteIsUsdPerC ? 1 / native : native
crossBaseQuote = perUsd[quoteCurrency] / perUsd[baseCurrency]
assert(closeEnough(crossBaseQuote * perUsd[baseCurrency], perUsd[quoteCurrency]))
```

Keep multiplication and correctly oriented division for the remaining legacy IDs. Curves use the long yield less the short yield, with both yields in percentage points. Test the displayed label and leg IDs so a reciprocal cannot pass by internal consistency alone. Compare to an independently sourced quote where available and match fixing clocks when interpreting residuals.

## 3. Freeze candidate side and strike before scoring

**Change** `getBestDirection` and `calibrateMoveSize` in `dualPeriodCondProb.ts`, and `getBestCoMoveDirection` and `calibrateMoveSize` in `coMoverScanner.ts`. Both `runDualPeriodCondProbScan` and `runCoMoverScan` should drive a common `stats.walkForward`. The audit calls `hps.fixed.walk_forward`. Match its defaults from `audit_config.json`.

```ts
for (fold of groupsOfNextTCommonStarts(evaluationStart)) {
  t = fold.firstEntry
  training = pairedWindows.filter(w => w.start >= t.minusYears(Y) && w.expiry <= t
                                    && inputsAvailableBy(w, t))
  if (training.length < max(126, 2*T)) continue
  target = mean(training.anchorHits)
  if (target === 0 || target === 1) continue
  side = count(moves >= 0.01) >= count(moves <= -0.01) ? +1 : -1
  strike = nearestAttainableTailStrike(training.candidateMoves, side, target)
  score(fold.starts, frozen(side, strike, target))
}
```

Search sorted, signed, pre-entry observations. Select the nearest attainable empirical rate, handle ties at the cutoff explicitly and use the exact returned strike for both calibration and scoring. Round for formatting. Use a strict positive floor for an unreachable target. Persist direction, strike, target, actual training HR, training dates and OOS counts by fold. Non-overlapping scoring uses the first start in each fold. For Table 2 keep a separately calibrated recent model and its full-history diagnostic. Label a full-history backcast using today's recent strike as descriptive.

## 4. Estimate uncertainty on common start dates

**Change** `computeCondStatsWithBreakdown`, the summary assembly in both scanner entry points and private Wilson/badge rendering. Add `stats.blockInference` and `stats.hacRatio`. Wilson remains available in legacy mode. The opt-in block method uses paired circular moving blocks of length T and a deterministic seed. Use the same sampled dates for both legs and for the conditional and individual numerator/denominator.

```ts
A = anchorHit.map(Number); C = candidateHit.map(Number); J = A * C
cond = sum(J) / sum(A); individual = mean(C); delta = cond - individual
for (b of draws) {
  indices = sampleCircularBlocks(nWindows, T, cellRng).truncate(nWindows)
  condBoot[b] = safeRatio(sum(J[indices]), sum(A[indices]))
  deltaBoot[b] = condBoot[b] - mean(C[indices])
}
conditionalCI = quantiles(finite(condBoot), [0.025, 0.975])
effectiveAnchorHits = min(sum(A), cond * (1-cond) / sampleVariance(condBoot))
influence = (J - cond*A) / mean(A)
hacSE = sqrt(bartlettLongRunVariance(influence, T-1) / nWindows)
```

Withhold a bootstrap interval at a boundary, with fewer than two full blocks, or when too many replicates lack anchor hits. If variance vanishes, show effective n as unavailable. Compute dependence significance on the paired excess `cond − individual`, allowing both rates to vary. For conditional move quantiles retain signed candidate %/bp observations on anchor hits and use linear interpolation. Display raw windows, anchor hits, usable blocks, effective anchor hits and CI. A green badge tied to thirty raw overlapping events carries only a raw-count meaning. Group legacy calendar breakdowns by entry year.

## 5. Test the complete family before showing a short list

**Change** ranking in `runDualPeriodCondProbScan`, `runCoMoverScan` and React's `topDivergences` in `ConditionalProbPage.tsx`. Add `stats.bh`, `stats.centeredBlockP`, `stats.offsetPlacebo` and `stats.rankwiseCardNull`. Label the family and test statistic.

```ts
observedDivergence = cond(recent) - cond(full) // same side/strike in both
// Stationary-null pseudo-histories; recent is nested INSIDE each full draw.
for (b of draws) {
  sample = pairedCircularBlocksAcrossFullHistory(T).truncate(full.length)
  nullDivergence[b] = cond(sample.last(recent.length)) - cond(sample)
}
p = (1 + count(abs(nullDivergence) >= abs(observedDivergence))) / (1 + usableDraws)
q = backwardsCumulativeMinimum(sortPAscending(allFiniteP) * m / rank)
for (b of seededDraws) {
  shift = T * randomInteger(1, floor((n-1)/T))
  sim[b,candidate] = signedStatistic(roll(A,shift), C)
}
p95Cell = percentile(abs(sim[:,candidate]), 95)
p95ForRankK = percentile(kthLargestWithinDraw(abs(sim)), 95)
```

Sort absolute *Table 1* divergence for the card. Keep amber/red as UI thresholds. Persist the number of distinct offsets and usable draws. Exclude non-estimable rows from inference and retain a reason. A zero count of recent anchor hits makes conditional HR and divergence undefined. For a cross-tenor or cross-anchor search show the broader BH family alongside the displayed-list family. For conditional rankings test conditional excess. For regimes test the joint-HR difference and OOS forecast gain. Pass q-values and placebo flags through each result contract before filtering to a top list. Use deterministic tie breaks.

## 6. Time-order the regime and test its incremental value

**Change** `computeSMA`, `classifyRegime`, `regimeMatchCount` and the historical regime loop inside `runCoMoverScan`. Compute 50-observation moving averages on each instrument's completed sessions. Preserve strict `close > SMA`, `VIX < 15 / <= 20 / > 20` and `slope < 0 / <= 50 / > 50bp`. Missing factors cannot match. Require at least three matches. If the US state was published after an entry fixing, use the latest state already available at entry.

```ts
for (entry of fold.starts) {
  state = latestAvailableState(entry.timestamp)
  matched = training.filter(w => commonNonmissingMatches(w.entryState, state) >= 3)
  pBase = mean(training.jointHits)
  pRegime = matched.length > 10 ? mean(matched.jointHits) : pBase
  squaredLossGain = (jointOutcome - pBase)**2 - (jointOutcome - pRegime)**2
}
```

Show fallback usage and matching regime count. Positive mean squared-loss gain means the regime forecast improved OOS Brier score. Re-evaluate regime classification in each fold using information available by entry. The historical lift relative to today's state is a separate descriptive column.

## 7. Show past-year truncation

**Change** recent-period slicing in `runDualPeriodCondProbScan`, `computeCondStatsWithBreakdown` and `runCoMoverScan`. Record first/last eligible starts, last known expiry, mature windows and unexpired starts with each estimate.

```ts
cohort = commonDates.filter(d => d >= yearAgo && d <= cutoff)
eligible = startsWithin(cohort).filter(s => expiryKnown(s, T, cutoff))
unexpiredStarts = cohort.length - eligible.length
```

When too few windows have matured, show coverage and an unavailable statistic. A separate trailing-expiry view can include trades initiated before the service year. Give it a distinct cohort label. Missing expiry is never a hit or miss.

## Acceptance

Run the parity runner and tests in the package README. The source algorithms must continue matching the five deterministic fixtures in legacy mode. For the fixed path compare cutoffs, hit flags, fold training observations, source/fixing labels, effective n, q-values and seeded thresholds to the packaged outputs. If the JS random generator differs, pass identical presampled bootstrap indices and offset draws to both runtimes for numerical parity.

For a slim tab response, serialize the active estimates to the `hps.compact.v1` contract in `dashboard_compact.json`. Retain `windows`, `n` and `effective_n` as distinct fields and preserve unscored rows with nulls. A workflow can read the first non-null rank from `candidates.table1`; the full diagnostic response stays available for drill-down.
