# What survives a change of sample

**No primary holdout clears pooled BH.** Two full-period results survive. Removing BRL from the EM universe or keeping the 21 December 2026 weights fixed reverses the recent median. In the Bund test, keeping the original 2025 issue cuts that year’s move to 0.715 bp before costs. The first table in [verdicts](../verdicts.md) reports BH on the full-period comparison, alongside the holdout performance.

| Price test | n | Shuffle p | Match p | Selection p | BH q | Tail n | Tail p | Tail BH q | All passes / tests | Grade |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [Brent M2](t05_audit.md) | 9 | 0.079 | 0.082 | 0.855 | 0.288 | 3 | 0.248 | 0.562 | 0/52 | C |
| [EM carry](t18_carry.md) | 21 | 0.001 | 0.001¹ | 0.004 | 0.048 | 7 | 0.058 | 0.242 | 8/27 | B |
| [USDJPY](t10_states.md) | 8 | 0.039 | 0.001 | 0.532 | 0.211 | 3 | 0.622 | 0.959 | 0/31 | D |
| [US 10y](t16_states.md) | 9 | 0.129 | 8/9 only | 0.756 | 0.387 | 3 | 0.062 | 0.248 | 0/17 | C |
| [Bund vs swap](t09_evidence.md) | 6 | 0.004 | 0.030² | 0.044 | 0.061 | 2 | 0.019 | 0.145 | 4/23 | B |
| [ES wings](t14_measurement.md) | 9 | 0.679 | 0.409 | 0.985 | 1.000 | 3 | 0.781 | 1.000 | 1/18 | C |

¹ EM matching permits dates shifted within a turn. Of the 21 slots, at most 17 can be matched simultaneously after excluding all shared daily returns. [Support by event](i2/support.csv)

² Bund matching reuses December dates. Only four non-overlapping control windows are available for six slots. The 10y full-period match fails for lack of a ninth compatible window. The three-event 10y tail has just one joint matched assignment. Repeating it 1,000 times supplies no additional evidence.

## How to read the tests

- **Direction.** The [event reconstruction](scorecard.csv) shows the most recent 30% by count, rounded up. For items 1–5 require both positive mean and positive median. Item 6 measures the credit needed to cover the realised payoff. Inside a wing is not an option profit.
- **Nulls.** Each full-period one-sided p compares the mean with 1,000 shuffled calendars. Match p conditions on month, weekday and pre-event trend. Selection p takes the largest standardised result in each shuffled draw. Both the matched and selection tests must pass at 10%, subject to support. The individual [methods](README.md) specify how scarce matches, ties and joint dates are handled.
- **Multiplicity.** Apply the 10% Benjamini–Hochberg step-up once to the 168 testable one-sided shuffle probabilities, including the separate holdout rows. Matching and selection are checks on the same hypotheses. Every measurable comparison has its own [row](tests.csv). The 13 passes comprise eight EM specifications, four Bund specifications and the low-RV ES comparator. They share data and cannot be counted as independent replications.
- **Monte Carlo precision.** Only 3 of 1,000 Bund shuffles equalled or exceeded the observed mean. If 4 more had done so, holding every other row fixed, the Bund q would rise from 0.061 to 0.103. This illustrates the resolution of the mandated draw count. The published result uses the original seed and draws.
- **Grading.** EM clears the nominal full-period p thresholds and the direction test, but concentration, overlapping control dates and missing forward prices preclude A. Bund clears direction and pooled BH only. Brent and US 10y clear direction alone. USDJPY fails direction on the mean, selection and BH. ES is capped at C with no executable credit. [Frozen protocol](design.md)
- **Limits.** D08 used the entire sample to choose these rules. The within-item replay cannot undo selection across 18 topics. Tail p compares the same rule and exit on the selected recent subset, using each item's stated control population. The supplementary Treasury check was added after the first report. A nominal p of 0.001 means zero exceedances in 1,000 draws after rounding with the plus-one correction. It cannot establish a zero chance of a false positive.
