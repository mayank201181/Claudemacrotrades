# Independent replication

**All three primary episode estimates and all 195 prespecified discovery rows agreed.** The two implementations also agreed on which of 780,000 simulated values were defined. The largest absolute difference on a defined draw was 2.23 × 10⁻¹⁵ or less. This comparison covers the audit run of the discovery calculation on the specified menus. Full-family selection, transfer and grading are separate questions.

## Three original US comparisons

The independent [A2 estimates](replication.csv) were sealed on 17 December 2026 at 06:40:30 UTC, before the replicator read the study's estimates or analysis implementation. Against [the three primaries](primary.csv), all counts and lag quartiles matched exactly. Rates, lift and standard errors expressed as fractions, matched p, t and stepdown p all agreed within 10⁻¹². The small differences reflect CSV precision.

| Lead | Eligible events | Distinct latest releases | Episode hits / episodes | Matched | Lift | Exact p | Stepdown p |
|---|---:|---:|---:|---:|---:|---:|---:|
| PMI up before an IP trough | 27 | 22 | 22 / 27 | 60.61% | +20.87 pp | .01220 | .00250 |
| 10y less 2y up before SPX stabilisation | 42 | 22 | 16 / 20 | 54.69% | +25.31 pp | .01566 | .00250 |
| IP down before a DXY peak | 29 | 16 | 13 / 16 | 51.48% | +29.77 pp | .01228 | .00250 |

* [Independent A2 code](replicate.py) reads staged observations, the pinned C08 phase tape and the frozen protocols. Rebuilding the seven-month assessments matched all 939 PMI, 600 slope and 1,267 IP entries by reference month, release date, sign including zero and eligibility.
* Independent date and recognition calendars matched all 39 IP troughs, 110 SPX stabilisations and 30 DXY peaks. The possible dates comprised 1,256 evaluable IP centres, 24,849 SPX sessions and 13,930 DXY move endpoints. Report coverage and prior-day phase left 909, 12,442 and 13,679 opportunities respectively.
* The distinct release column counts the latest matching publication per eligible event before clustering, with repeated dates counted once. Sorting events and joining every consecutive gap of at most 270 days leaves one representative per chain. Only the earliest eligible event contributes to its episode. Each digest in the A2 CSV binds the representative, matched release or blank, phase, month, stratum population, aligned dates and draw count, separated by pipes with LF endings.
* The exact marginal tail comes from multiplying integer polynomials that count subsets of dates within each month and phase. Their first two moments equal the algebraic hypergeometric moments in exact rational arithmetic.
* For Romano–Wolf, the replay assigns each centred episode residual to its calendar block and shares the same 2,000 multinomial draws across leads. In descending t order, L3, L1, L2, the remaining maxima reached the observed t on 4, 4 and 3 draws. The plus-one adjustment and monotonicity give 5/2,001 throughout. Centred episode errors varied less than draws from matched dates here. This explains why these stepdown probabilities can be below the separate matched probabilities. Neither calculation adjusts for the C08 search.

## Prespecified discovery comparison

The [195 cell IDs](audit_cells.csv) were selected from menu metadata before any B outcomes and frozen with [the execution ledger](grid.md). Every batch supplied twelve rows. Batches 1–10 contributed six dated-event and six forward rows apiece. The remaining six batches supplied forward rows only. Ten selections per batch favoured signal histories of at least 120 assessments where possible. Two had no length screen. The three original lead and target combinations were added on discovery dates. This covers all 12 target families, 19 state labels including the unconditional case, seven transforms and six turn rules. Of the 132 forward rows, 72 have a state condition.

The replicator sealed the main independent estimates and vectors at 07:13:04 UTC before seeing the corresponding audit output. [Per-row results](replication_b.csv) compare them with the same sweep computation run on audit menus. Counts and missing-value masks had to match exactly. The tolerance for floating-point quantities was 10⁻¹² in probability units for rates and lift. The largest absolute difference across the scalar checks, including moments, was 5.33 × 10⁻¹⁵ or less.

| Scope | Cells | Episode observations | Hits | Estimable tails | Estimable t | Rankable |
|---|---:|---:|---:|---:|---:|---:|
| Dated events | 63 | 689 | 284 | 62 | 60 | 34 |
| Forward directions | 132 | 1,401 | 671 | 127 | 119 | 70 |
| Total | 195 | 2,090 | 955 | 189 | 179 | 104 |

The totals count repeated use of the same periods across questions. They measure audit coverage. They should never be pooled to estimate a market probability.

| Simulation | Slots | Defined | Missing-mask disagreements | Maximum absolute difference |
|---|---:|---:|---:|---:|
| Release rotation, rank score | 195,000 | 101,244 | 0 | 4.17 × 10⁻¹⁶ or less |
| Centred episode bootstrap, t | 390,000 | 358,000 | 0 | 2.23 × 10⁻¹⁵ or less |
| State block permutation, rank score | 195,000 | 40,087 | 0 | 1.12 × 10⁻¹⁶ or less |

All qualifying rotation and state exceedance counts agreed. The state placebo could compare 36 rankable observed conditions. A draw can itself qualify on a row whose observed sample is too small. The CSV leaves exceedances blank if there is no observed hurdle. The rotation counts in this audit are specific to each row. Family-wide selection still requires the joint maximum over the full grid.

### What the replay checked

1. [Independent B code](replicate_b.py) verifies the frozen metadata and source hashes, resolves menu offsets and rejects any held-out economy. It rebuilt 146 release clocks from monthly series and clipped another 31 from C08 assessments. All 82,560 dated signs, including neutral dates, agreed across the 177 distinct combinations of signal and start date.
2. The replay used C08 event and opportunity dates where specified. It independently ran the drawdown and reversal rules for new calendars on unfilled observations. It reconstructed decision dates, observable states, onsets, terminal signs and prior-day matching strata. A censored onset still consumed its cooldown. The exact tails used the integer calculation described above.
3. Each rotation uses a shared random stream per source. The replay recomputes the first months of runs and the matched mix. The state placebo shuffles twelve-observation blocks while preserving absent months. The bootstrap recomputes centred residuals from anchors and exact control probabilities before applying common block counts.
4. The audit also reconstructed the unconditional pool successes and counts with any spare comparison dates. Of 2,075 episodes with spare dates, 2,073 had those dates and multiple years in the same stratum. Two cells, 288216 and 1263789, differed by one episode between those definitions. Both implementations used the stricter count. For the 179 estimable rows the score ratio is the mean episode residual divided by its sample standard deviation. Skewness and ordinary kurtosis use the third and fourth centred moments scaled by the corresponding powers of the population standard deviation.

### Missing entries and units

Six rows had no episodes. The replay left the marginal p absent and the sweep used one for multiplicity. Their unconditional pools were still measurable and checked separately. A further eight single-episode rows and two zero-variance rows have no usable t. The replay could compute the variance floor for these ten rows. Both exclude them from bootstrap inference. The CSV leaves their inference standard errors blank. These conventions did not change eligibility or any test.

In [the B table](replication_b.csv), `active` counts eligible events or active months, `pool` includes cases, `n` counts episode anchors, `free` requires a spare date and `multiyear` adds the year condition. Rates and standard errors use fractions. Lift uses percentage points. `score` applies the n/(n+10) shrinkage to lift as a fraction for rankable rows. The three groups of draw fields report defined counts, discrepancies in missingness and maximum absolute differences on defined pairs. An empty difference means no defined pairs. `agrees` records numerical agreement only.

### Reproduction and limits

Run the following from the repository root with the pinned source tree in `$C09_WORK` and a new private destination. Running the second script without arguments executes synthetic tests only.

```sh
python research/c09/replicate.py --work "$C09_WORK"
python research/c09/replicate_b.py --work "$C09_WORK" --save "$C09_WORK/replica/recheck"
```

The replays import no analysis functions from the production run. They do share acquired observations, the phase ledger, inherited C08 opportunities and matured joint histories. Agreement cannot independently validate publisher timestamps, revised data, the original pairing calibration or inherited history. No sealed transfer outcomes entered this comparison.

| Sealed item | SHA-256 |
|---|---|
| A2 estimates | `ca61706ca478041861093252df3c1b020e5ed36e9c4ddbbec9a69ecd1a95b8ae` |
| Discovery IDs | `c6041079bc9dcd3c88b882bd939f587cf8014bc9191ec99204fc37ff136f180e` |
| Private independent discovery estimates | `1feaeceeec1b84a7d4fd9697a0aa50cafe1b6b3240a7c70a66f4b03d196af21c` |
| Private independent discovery draws | `c12c87fac0e7f03c048be031bbe53a116004647b9fbcc9229657738dd378c03e` |
| Audit menus, estimates | `4523c55078ed38800b35d80ad87831555044735b9df9a549874e5ffb42852dd5` |
| Audit menus, draws | `db3855ef47b6f875ecaf37aa18f782c59281407f9a5b4bfd7592c722334aafcb` |
