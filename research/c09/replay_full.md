# Independent replay of the discovery grid

**All 11,350,976 cells matched on episode counts, hits, comparison pools, rank eligibility and era flags.** The largest difference in exact matched tails was 1.12 × 10⁻¹⁵ or less. All 9,491,275 usable bootstrap t statistics agreed within 2.23 × 10⁻¹⁵. The only discrepancies above the initial 10⁻¹² absolute tolerance were in the score-deflation moments of 552 cells with two to four episodes. No affected cell was rankable. The [field audit](replay_full_agreement.csv) retains these differences by batch.

| Question | Planned | At least one episode | Matched subsets simulated |
|---|---:|---:|---:|
| Dated event | 2,046,512 | 1,968,782 | 1,968,782,000 |
| Forward direction | 9,304,464 | 8,724,300 | 8,724,300,000 |
| Total | 11,350,976 | 10,693,082 | 10,693,082,000 |

The replay found 4,308,964 rankable rows. Each had at least ten independent episodes, with at least five in month and phase strata containing both a spare date and multiple years. The 657,894 rows with no eligible episodes retain a marginal p of one in the family.

## Simulation accuracy

| Measure | Mean error | RMS error | Expected RMS error | 95th percentile absolute error | 99th percentile absolute error |
|---|---:|---:|---:|---:|---:|
| Matched hit fraction, pp | +0.064 | 0.601 | 0.612 | 1.228 | 2.117 |
| Raw upper tail, probability | +.00103 | .01176 | .01192 | .02500 | .03453 |
| Plus-one upper tail, probability | +.00138 | .01181 | .01192 | .02514 | .03467 |

At exact matched p below .05, 158,498 cells, the raw tail's 95th percentile absolute error was .01074. This is enough uncertainty to move a marginal result across a .05 threshold. The inference uses exact tails throughout. A separate [individual-date reconstruction](replay_full_sample.py) checked 189,000 simulated matched subsets for the 195 prespecified audit rows. All 2,090,000 sampled date assignments respected without-replacement matching and the resulting hit totals and exceedances agreed with the faster count method.

## Precision differences

All inputs to the matched test and the t calculation agreed within the original tolerance. For the separate deflation diagnostic, the absolute gap in the residual mean divided by sample standard deviation exceeded 10⁻¹² in 475 two-episode cells, 67 three-episode cells and ten four-episode cells. The largest absolute gap was 8.71 × 10⁻⁹ or less. Ten of the two-episode rows also exceeded the tolerance for skewness. All missing-value masks agreed.

A [third reconstruction](replay_full_precision.py) expressed the conditional probabilities as fractions and calculated the moments using exact rational arithmetic through the final square root. The [precision table](replay_full_precision.csv) reports every affected group. Small dispersion can make the ratio very large, magnifying round-off error in absolute terms. The largest production error in this ratio divided by the greater of one and the exact magnitude was below 5.32 × 10⁻¹³. Two unequal residuals have exactly zero skewness. The largest absolute production error there was below 5.83 × 10⁻¹². No nonzero moment changed sign. The original results and all above-tolerance counts remain intact.
## Scope of independence

The [195-row source replay](replication.md) rebuilt signals, market paths, comparators and null vectors from staged observations and event archives. The all-cell replay starts one step later. It shares the frozen [event opportunities](event_masks.csv.gz), [terminal signs and dates](market_signs.csv.gz), [state labels](state_clocks.csv.gz), [release clocks](discovery_clocks.csv.gz) and [later starts](common_clocks.csv.gz). It takes prior-day phases directly from C08. This checks the use of the shared panels across the full search. Agreement cannot validate every underlying observation or prove that a historical vintage was available.

The [independent implementation](replay_full.cpp) and [runner](replay_full.py) were sealed before reading the full production input records. All calculations proceed in cell order from the [frozen plan](grid.md). The replay collapses transitive groups of eligible dated events. It forms forward runs before censoring paths and matching phases. Missing conditions break a run, and a censored onset still consumes the cooldown. Ties in the market change miss both directions. Era cuts reuse the fixed onsets and exclude terminal dates after the era.

Each month and exact prior-day phase defines a stratum. Integer case counts weight the exact control probabilities. Convolving hypergeometric laws yields the matched upper tail, with deterministic strata included. The replay also checks the t statistic and standard error entering the common-block correction, plus the residual ratio, third and fourth moments used for score deflation. Every pair of anchors in one cell is more than 270 days apart, so each centred observation occupies a different common block in that cell. The standard error uses the larger of the centred variance and the exact finite-population floor. This check covers inputs to joint inference. The [subsequent full comparison](replication.md#every-matching-assignment-and-simulation-score) extends the individual-date and draw-by-draw checks from the 195 prespecified examples to every cell.

## Random matched dates

For each stratum order the eligible dates by hit first, then chronologically. Draw a uniform rank, remove that date and repeat until the required number has been drawn. All ordered subsets of that size have the same probability under this scheme. The remaining hits stay at the beginning of the list, so updating their count suffices to evaluate the next rank. Sorting by hit cannot favour a date because every remaining rank is equally likely. Cases remain in the pool. No spacing rule is imposed on placebo dates.

The runner uses NumPy PCG64 with the first eight bytes, little endian, of SHA-256 of `20261217|C09|Bmatch`. Each of 1,000 columns is one matched draw. Its first rank uses slot (149 × cell ID + 31) mod 256. Subsequent ranks advance one slot, including places occupied by deterministic outcomes. Strata follow phase string and month in ascending order. The replay checks that no cell exceeds 256 anchors. Multiply-high sampling with rejection removes integer rounding bias. Each stratum uses disjoint random slots inside a cell. Different cells reuse common random numbers. The error summaries are descriptive, with no assumption that millions of errors are independent.

The marginal probability printed in the discovery results remains the exact matched tail. The simulation checks numerical accuracy only. In [the simulation table](replay_full_mc.csv), errors are simulated minus exact in probability units. `matched_rate` compares the average simulated hit fraction with its exact conditional mean. `raw_tail` is the fraction of simulations at or above the observed hit count. `plus_one_tail` uses (1 + exceedances) / 1,001. The two tails serve different numerical purposes. A plus-one correction gives the latter an expected bias of (1 − p) / 1,001. Expected root mean square error uses the exact variance of a matched hit fraction or the binomial variance of a tail frequency, including squared bias where applicable.

The CSV's universe column gives the size of the whole batch or full roster. Scope identifies which measurable cells contribute to that row. The all-batch scopes overlap. The simulation's mean signed error can deviate from its expected bias because cells share random numbers. The row-level RMS benchmark does not require independence between cells.

## Reproduction

The full replay ran on 17 December 2026 from 07:30:56 to 07:34:58 UTC on one CPU thread. The [comparison](replay_full_audit.py) read only the 17 listed fields of each production record after the independent records were hashed. No selection order or sealed sample entered this check. The following commands use GNU C++17, zlib, Python, NumPy and pandas. Set `C09_WORK` to the staged private input root and `AUDIT` to a new private directory outside the repository. The two-stage comparison prints the original tolerance warning even when the rational review has completed.

```sh
python research/c09/replay_full.py --work "$C09_WORK" --private "$AUDIT"
python research/c09/replay_full_audit.py --work "$C09_WORK" --private "$AUDIT" \
  --production "$C09_WORK/discovery/universe.bin" --out "$AUDIT/check"
python research/c09/replay_full_sample.py --work "$C09_WORK" --private "$AUDIT"
```

| Item | SHA-256 |
|---|---|
| Independent engine | `2cecd1177aad32b394cf4cad134f8bab550176a023a2233ee0bd63e18eb7ac45` |
| Runner and PCG64 source | `7ee4400626295c69d5fb83dc14e4bcb1c7e632cf47ce9cd7ee819aa383661c98` |
| Independent private records | `f91b86b6976437e76fb40cea36d05a2afa9f4753c220cf8612cb1fbe4b1d2894` |
