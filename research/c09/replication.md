# Independent replication

**All three primary episode estimates and all 195 prespecified discovery rows agreed.** The two implementations also agreed on which of 780,000 simulated values were defined. The largest absolute difference on a defined draw was 2.23 × 10⁻¹⁵ or less. This comparison covers the audit run of the discovery calculation on the specified menus. Full-family selection, transfer and grading are separate questions.

## Repeating the original search

The [A1 replication](replay_selection.md) matched all 14,840 rows on 25 fields, the 15 original selections in order and all 3,000 shifted leaders. The sum of the top three reached the observed sum on 871 draws. The [sealed record](replay_selection_seal.json) precedes the replicator's comparison with the production null. The [portable replay](replay_selection.md#every-shifted-comparison) also matched all 14,840,000 displaced rows and 69,920,000 individual control dates, including the false-alarm decisions below the ranking cut.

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

### How much of each placebo tail repeats a release?

**In 82–95% of matched sets at least as successful as the observed US episodes, the same publication counts more than once.** The actual episodes never reuse a publication. Reuse is already common before looking at the hit count, as the second column shows.

| Original question | Reuse among all sets | At least as many hits | Reuse in that tail | Distinct releases but close dates in tail | Full gap in tail |
|---|---:|---:|---:|---:|---:|
| L1 · PMI upturn | 75.31% | ≥22 of 27 | 94.68% | 5.27% | 0.0548% |
| L2 · steeper curve | 70.38% | ≥16 of 20 | 95.29% | 4.53% | 0.1784% |
| L3 · weaker IP | 43.86% | ≥13 of 16 | 82.36% | 15.75% | 1.8873% |

For example, a steepening report can put several matched SPX dates in the hit column. It could only contribute one US episode. The last three columns partition the existing tail. The final column requires **every** pair of dates to be more than 270 days apart. The [whole comparison pool](#spacing-of-the-comparison-dates) seldom meets this condition either. A large reuse share cannot establish the size or direction of any bias in the original p.

The [exact counts](primary_counts.csv) cover every attainable and unattainable hit total. First count all matched subsets with integer hypergeometric coefficients. Then count subsets with distinct releases and those respecting the full gap. For each date either skip it or take it and jump back before the first use of that release, or before the 270-day gap, respectively. A miss has no release to exclude. Keep the same quota by calendar month and phase at each step. The state records the number of ways to obtain each hit count. A release can only cover a consecutive run of dates spanning at most 240 days, so all sets respecting the gap have distinct releases.

The [public A2 replay](replay_primary.py) uses the [pinned C08 directory](README.md#test-suite), signed calendars and original support masks. It compares the two implementations, all fields in the primary and independent results, 63 episode rows, 63,000 sampled comparison dates and 6,000 centred bootstrap scores. It needs no price or yield data. Summing the exact counts recovers the three registered matched rates and tail probabilities. No grade changes.

### Do other archives support the event dates?

**At least one complete archive supports each of the 20 SPX and 16 DXY dates counted in A2.** Two DXY dates deserve a caveat. The [comparison by date](event_marks.csv) covers all 42 eligible SPX stabilisations and 29 eligible DXY peaks, including the later events within each episode. The archives can share upstream data.

| Original event | What varies across the files | Relevance to A2 |
|---|---|---|
| DXY, 23 January 2015 | Two archives mark the peak about 25 bp lower. Both already exceed that high on 26 January. Neither reaches a one-sigma decline on 3 February. A third file agrees with the original using the original volatility but lacks the full prior year. | Later peak in the 3 October 2014 episode. It carries no separate weight. |
| DXY, 22 November 2024 | One file marks the peak 5.58 bp higher. Its 29 November reversal is 1.030 sigma against 0.997 in C08. The other complete archive agrees with C08 on 5 December. | The peak date is the same. The recognition date differs by six calendar days. |

* **SPX.** Given the original peak, check the first 10% breach, last lowest close and first subsequent close strictly above the prior 20. All 43 complete comparisons agree across 42 distinct dates. The historical file ends in October 2018 during one drawdown. FRED covers the January 2019 recovery.
* **DXY.** Given the original start and 21, 42 or 63 weekdays to the peak, check the two-sigma impulse, highest close and first one-sigma reversal within the next 21 weekdays. On the same observation dates, 42 of 45 complete comparisons agree through recognition. The other three comparisons are the two dates above. All four incomplete volatility histories agree on the price path test using the original scale. Holding volatility fixed also reproduces all three discrepancies.

The [check](event_marks.py) reads only the prescribed windows. It does not establish that a fresh full-history search would select the same starts or horizons. No calendar or score changes. In the CSV, `peak_gap_bp` is the relative difference between closes in basis points. Reversals at the original recognition and at the first conflict are log declines divided by the 21-weekday volatility estimated at the start. A negative value means a higher close. Use the [same archive files as for the US paths](#how-much-do-the-paths-depend-on-the-price-source) and the pinned C08 events, then run `python research/c09/event_marks.py --work "$C09_WORK"`.

### When the market window ended

The [date reconstruction](alarm_windows.py) checks the 15 A4 comparisons without computing a price change. It uses [presence flags and dated assessments](alarm_inputs.csv.gz) with five session calendars that reproduce the original SHA-256 values, the original C08 [support masks](c08_support.json.gz) and the [alarm labels](alarm_dates.csv). To check the public files use `python -I research/c09/alarm_windows.py --check`. Adding `--extract WORK` also compares with the pinned C08 publications, previous-day phases and original observation dates in the capture directory.

Across [13,035 windows](alarm_windows.csv.gz), the first session must be later than the report and within seven days. Each leg must pass weekday density and gap requirements. For volatility both trailing windows have to qualify. A control that overlaps a measured first fire is excluded, including the volatility history. Two returns can share a single closing observation. Eligible controls can overlap one another, as 197 of the 203 DXY controls do at 63 sessions. The [summary](alarm_support.csv) counts uses within a leg and horizon. Neither 427 matched cases nor 2,337 controls across the table are distinct shocks.

* **Dropped matches.** No nonoverlapping assessment remained for the DXY alarm of 1 December 1972. For SPX volatility at 126 sessions the May 2012 and May 2023 alarms shared only one eligible control, in May 2005. The study drops the entire stratum when there are fewer controls than cases.
* **Dates.** `target_by_end` counts calendar hits whose economic dates had passed by the terminal session. `known_by_end` requires the confirmation date as well. In the 63-session dollar comparison only the 15 July 2022 release had reached its peak by the endpoint. The peak was dated 27 September, confirmed on 3 October and the window ended on 14 October. The October 1973 release missed the 63-session endpoint by two days despite qualifying for the full 30–270 day alarm.
* **Direction.** Multiply the [published](forward.csv) matched direction share by its case count and do the same for the matched false alarms. Both products must be integers to rounding precision. Their difference gives the number of calendar hits that also moved in the indicated direction. Apply the same subtraction to case counts times weighted control shares to recover the matched expectation. The false-alarm controls use the number of false alarms in each pool, without selecting on control returns. Both contributions use the full matched count as denominator and sum to the original percentage-point difference. The calendar split is retrospective. These are identities for the published data, with no new predictor, p-value or change to the grades.

### Which moves followed the first publication?

**All three early L2 recoveries in the total-return sample still left losses at session 63.** These are the five matched cases where SPX met the definition by session 126. The recovery requires a close above the previous 20 closes. A return to the starting close can take much longer.

| L2 release | Stabilisation | Known by 63? | S&P total return at 63 | Volatility change at 63, points | Total return at 126 | Volatility change at 126, points |
|---|---|---|---:|---:|---:|---:|
| 7 Sep 2000 | 6 Nov 2000 | Yes | −9.84% | +8.13 | −20.56% | +9.42 |
| 7 Jul 2002 | 14 Aug 2002 | Yes | −17.72% | +13.83 | −4.08% | +4.12 |
| 7 Oct 2008 | 16 Dec 2008 | Yes | −6.91% | +27.66 | −11.69% | +3.09 |
| 7 Jun 2015 | 7 Oct 2015 | No | −7.13% | +8.42 | +1.66% | +4.63 |
| 7 Dec 2021 | 18 Mar 2022 | No | −9.06% | +6.34 | −13.89% | +12.09 |

All five windows show losses and higher realised volatility at session 63, including the two where the recovery still lay ahead. The volatility series starts earlier. One additional recovery, in April 1980, was observable by session 63. Volatility rose then too. [All dates and moves](alarm_moves.csv)

**Only one of seven dollar peaks confirmed by session 126 left DXY lower at that horizon.** In that case, following the 15 July 2022 IP release, DXY rose 5.53% by session 63 despite confirmation of the September peak. It ended 4.64% lower by session 126. These descriptions use knowledge of the later event. None of those confirmations was known at the initial release.

* **Across horizons.** The [first-release ledger](alarm_sequences.csv) groups the same 639 directional outcomes into 213 release and market combinations. A complete history requires a match at each endpoint. Of the 141 complete rows, the 15 steepenings followed by SPX stabilisation have no case with lower realised volatility at 21, 63 **and** 126 sessions. Of 14 IP downturns followed by a dollar peak, just two show lower DXY at all three closes. Seven show none. This describes three observations per path. It says nothing about the intervening closes. [Readout](primary_readout.svg)
* **Coverage.** Each of the 137 alarms has three horizons for each required market leg. Of 639 observations, 207 have no market window. Another five have a change but insufficient controls, leaving 427 matched. The `move` column is the raw change in the stated units. In each matched row, `controls_in_direction` divided by `matched_controls` is that case's expected share. Averaging those fractions gives the full control share. Restricting to false alarms gives the corresponding false-alarm control.
* **Reconciliation.** The [calculation](alarm_moves.py) uses integer basis points, scalar log returns, sample standard deviations and exact rational control weights. At a quartile boundary take the midpoint of adjacent observations. All 1,020 fields in [the 15 original rows](forward.csv) reconcile to the first-release dates and archived marks within rounding. The two unusual January 1990 total-return days enter no measured cases or controls. No new window, outcome definition or test enters the family.
* **Price checks.** Every measured alarm and control has at least one complete comparison on the original sessions, including the entire volatility lookback. All 565 checks on 432 alarm windows agree on direction. Across the [2,337 control uses](alarm_control_signs.csv.gz) there are 3,120 checks and two sign differences, both on the **same** control. The [archives](alarm_archives.csv) can share data providers. Agreement verifies the marks independently of the calculation, with no additional statistical observations.
* **The exception.** For the 16 March 2012 control, DXY rose 0.101% from 19 March to 18 April in the original. The other two copies show declines of 0.311% and 0.313%. Both mark the starting close over 0.42% higher. Its weight is 1/13 across 32 matched alarms and zero for false alarms. Counting it as a decline would raise the 21-session control share by 0.24 pp, widening L3's shortfall. The original marks stand.

To reproduce, use the original `inputs/cash.csv` and `inputs/fx.csv` in `$C09_WORK` with their [signed hashes](grid.json). Place the [FRED extracts](market_inputs.csv) in `state-audit`, the [market mirrors](path_files.csv) and the [two total-return copies](alarm_tr.csv) in `market-mirrors/bytes`, each under its recorded filename. The calculation reads only the registered US windows. The portable release audit also checks first-publication quantiles and all directional shares without market files.

```sh
python research/c09/alarm_moves.py --work "$C09_WORK" --check
```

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

## Checks against the completed discovery run

The completed sweep produced the same statistics as the earlier audit menus on all 195 rows. Only the internal storage offsets changed. The production and audit draw files have the same SHA-256, `db3855ef47b6f875ecaf37aa18f782c59281407f9a5b4bfd7592c722334aafcb`. Comparing the independent estimates and draws against the completed sweep regenerated [the original comparison table](replication_b.csv) byte for byte. The separate [full-grid audit](replay_full.md) covers all 11,350,976 cells and records the small precision differences in thin-sample moment estimates.

The [independent rotation and state replay](replay_null.md) also covers every discovery row. All 3,003 leader IDs agreed on the real data and 1,000 shifts. The cell-by-cell counts of valid and exceeding rotations and state shuffles all agreed.

### Independent selection order

**All 20 proposed IDs and their positions agreed, both before and after applying the caps.** The [order replay](replay_order.py) sealed its [selected rows](replay_order.csv) at 07:45:12 UTC on 17 December 2026 before reading the proposed list or the main neighbourhood and utility arrays. It used the frozen grid, discovery counts and expected hits, temporal flags and correction inputs. The rank calculation, source limits and calendar overlap comparisons were independent. Selection used discovery data alone.

* The replay grouped 9,304,464 prospective cells into 431,624 neighbourhoods. It held source and direction together when canonicalising a pair. Ticker, target direction and state stayed fixed. It excluded the cell itself before calculating the two positive shares. All four counts agreed across all prospective cells.
* Exactly 1,717,424 questions had positive lift and sufficient support. Their largest absolute utility difference was below 2.78 × 10⁻¹⁷ against the full-precision production array. Floating-point differences moved 42 uncapped positions. The first was position 168,358, long after the last examined position of 308. The largest utility gap at those differing positions was below 6.94 × 10⁻¹⁸.
* The replay scanned until it had 20 selections. Counting the first binding limit in the replay, 99 questions exceeded the source cap, 94 repeated a source within a target family, 90 exceeded the ticker cap and five failed the overlap test. Each candidate that reached the overlap test had its eligible onset months independently rebuilt. The largest same-family overlap among retained questions was 59.26% of the smaller sample, below the 60% ceiling.
* The [post-seal check](replay_order_check.py) confirmed all selected episode counts, multiyear counts, neighbour counts and correction inputs. The selected utilities agreed within 5 × 10⁻¹⁶ against the proposed CSV. A further return to staged historical inputs for these 20 questions reproduced all 13,260 assessments in 22 distinct clocks, all episode and hit counts, matched and unconditional rates, exact tails and applicable row-level rotation and state placebos.

The order CSV shows the seven multiplier inputs, counts and maximum overlap with an earlier retained question in the same family. The onset digest uses ascending `YYYY-MM` labels, each with a trailing LF. The full eligible-order digest covers ascending rank order stored as unsigned little-endian 32-bit cell IDs. These checks concern discovery and supply no transfer evidence.

| Sealed item | SHA-256 |
|---|---|
| Independent order program | `ab7f123cf6fcc60a7f67d2a79ef0eb37e73a563213e121c7aa576007f40daf0e` |
| All eligible IDs in independent order | `6400b8a36a6a9b5e07023def31983085a45115d639fe799537aaf0067ea021b3` |
| Independent 20 rows | `45d8676da7f191d72de541722918decca8f3eb1138649ccd4446c45cd753db21` |
| Proposed discovery table compared | `e991db29b362747cbd3fae1298ef83b306d731b238769d4775c92ac284810c2f` |

To reproduce this comparison, run in a fresh private directory with completed discovery records available.

```sh
python research/c09/replay_order.py --work "$C09_WORK" --private "$C09_WORK/replica/order"
python research/c09/replay_order_check.py --work "$C09_WORK" --order "$C09_WORK/replica/order" \
  --recheck "$C09_WORK/replica/ordered_source_check"
```

## Rebuilding the public archives

**All 204,317,568 checked fields agreed at published precision.** The clean directory contained only the public C08 phase history in addition to the code and signed C09 ledgers in this checkout. The [commands](README.md#reproduce-discovery-without-quotes) reconstruct discovery. They require no national validation data or private production outputs.

1. Repeating the independent observed and null programs reproduced the sealed binary hashes. The four null files agreed byte for byte, including the leaders, ties and sampled vectors.
2. The [block reconstruction](replay_blocks.py) uses the independent parser to emit dates, outcomes and integer matching margins for 97,547,904 episode records. It rebuilds residuals, finite population variances and calendar block weights. The largest absolute difference in the resulting t-statistics was 2.23 × 10⁻¹⁵ or less. Common 270-day blocks gave 18,982,550,000 studentised bootstrap scores across 9,491,275 estimable rows. The largest difference in either sequence of 2,000 maxima was below 6.3 × 10⁻¹⁵.
3. The [reader](audit_archive.py) streams the main file and all eight aligned shards, checking 18 fields for every ID. Counts, masks, stepdown and selection exceedances all match exactly. It independently rebuilds the BH adjustment and the deflated score probabilities. Floating columns are printed to seven significant digits and compared within half of one final digit plus 10⁻¹² for numerical order. Missing values agree.
4. **85 matched rates** round in opposite directions at the millionth. With rational arithmetic from the original stratum margins, all 85 lie exactly at a half-integer in millionths. Either display differs from the exact rate by 0.00005 percentage points. The raw counts, test statistics and ranking use unrounded inputs.

The [machine-readable comparison](archive_audit.json) includes digests, maximum errors, missing counts and the number outside each tolerance. This exercise verifies the transformation from public clocks and outcomes to the reported discovery evidence. It cannot establish first-release status for a revised input or validate use in a future regime.

### How many comparisons were identical?

**The observed Part B trio covered 18 different peak dates, with 15 appearing in all three entries.** Two cells (55,894 and 88,758) tested a US PMI downturn before the same IP growth peak using algebraically equivalent filters. Each had 15 hits in 18 episodes. The third (4,532,327) added a 10y minus 3m steepening requirement and used 15 of those 18 dates, with 11 hits. The fourth cell tied at the cutoff (4,845,991) was a second copy of the third. These are descriptive features of the discovery search. The [original C08 ranking](replay_selection.md) uses its own filters and counts.

Across the [1,000 shifted trios](leader_identity.csv), 246 reused at least one identical design, 261 repeated a matched date comparison and 68 used one target for all three positions. The 311 trios that reached the observed sum include 105 with an identical design repeated and 206 with three distinct designs. The registered statistic sums positions. Its observed and null values keep the same duplication. No rank is replaced. The first row is observed. The columns prefixed `ties_` also include every cell within 10⁻¹² of third place or above it. The union and intersection count dates across the original three positions only.

| Basis for equality, within a single target and direction | Cells with an episode, counted once per group | Rankable, once per group |
|---|---:|---:|
| Same episode dates, hits and pool counts | 7,611,818 | 3,778,695 |
| Also the same dates and responses in every pool with positive weight | 7,629,156 | 3,779,016 |
| Also the same eligible dates, responses and activation flags in the full base | 8,743,014 | 3,864,108 |
| Same release and state design including all fixed rotation inputs | 9,916,685 | 3,907,311 |
| Original cells | 10,693,082 | 4,308,964 |

The [full counts](record_identity.csv) retain the 16 batches and the 23 local comparisons. All 23 majorities persist under each grouping. For neighbours, copies of the anchor are removed first. Grouping the inputs of a one-sided test can combine clocks that have different signed histories. For example, an opposite and a neutral report both fail to meet the required sign. The stricter signed-clock grouping in [sample_reuse.csv](sample_reuse.csv) distinguishes them. These counts do not measure the number of independent trials.

The [reader](record_identity.py) uses only the signed discovery replays. The [equality check](record_identity.cpp) compares full byte strings, with no loss from hash collisions. A target fixes the ordered opportunities and phase of every date. We record which dates carry positive matching weight, which are cases and their binary responses. The wider record includes every eligible date even when the stratum has no cases. The design holds start year, window, target, state and the unordered pair of release legs fixed. For each leg it compares release dates, required-sign indicators and the complete vector of registered circular offsets. Thus identical designs remain equal under the discovery rotations and state permutations. Different designs may still give the same realised results. The reconstruction checks the six observed counts and matched expectation on every cell and the scores on all 3,138 positions including ties.

### How far did the dates move?

**Both tests used 1,000 distinct joint calendars.** Individual histories repeat because the allowed shifts are finite and sampling is with replacement. The US PMI, curve and production series in A1 gave 597, 469 and 674 distinct signed calendars. The single-input map questions had 382–509 each, including 509 for Q09. The four two-input conditions had 997–999 distinct pairs. These counts precede windowing and matching. They measure input diversity only.

| Screen | Histories with ≥48 assessments | Minimum shift in slots / reference months | Shifted nonzero assessments | Of those, 23 publication months apart | Top-three places with such a turn on the required side |
|---|---:|---:|---:|---:|---:|
| A1 | 91 | 24 / 24 | 6,974,000 | 227 | 2 of 3,000 |
| B | 5,642 | 24 / 24 | 232,946,000 | 1,196 | 0 of 3,000 |

* **Reference and release months.** For sufficiently long histories, the 24-slot minimum held in both directions. Gaps in reference data can only increase that distance. Publication lags vary, so the month labels of the original and destination releases were occasionally only 23 months apart. No shorter publication gap occurred in this group. The A1 exceptions among leaders were two third-place capital goods entries. This flags a placement anywhere in the corresponding signed history, even outside a window that could affect a score. Each discovery clock is counted once per starting boundary, before any reuse across targets.
* **Short histories.** The 63 shorter C08 sources could never pass its split coverage. In B, 280 histories had 2–47 slots and 16 had at most one. The predeclared exception uses a forward shift of at least 24 on a repeating history, avoiding whole cycles where possible. That cannot guarantee 24 slots in both directions. Of the 964,664 distinct cells involving any of these histories, 616,816 had episodes. **Zero qualified for ranking** in the observation or any rotation. A separate 12,502 rankable event cells had an all-neutral input, no hits and zero expected hits. They remain in the correction family.
* **Verification.** The [script](shift_audit.py) reconstructs the original streams, checks the exact production offsets, and compares each top-three input with its own draw. The [counts](shift_audit.csv.gz) give the signed patterns, most frequent offset count and publication gaps for each input. B counts in the last columns are uses of that input, so a two-input cell contributes to two rows. A1 uses the pinned C08 calendar without a new start boundary. The [replay instructions](README.md) end with the two commands for this check. No calendars were redrawn.

### Why the search favours equity downside

**The shifted search put equity downside in 1,353 of 3,000 places and equity upside in none.** Both signs had exactly 626,561,061 eligible scores across 1,000 shifts. The effect survives ties. Including every score tied at third adds 78 equity slots, all down. A single shift can supply three similar results. Equities occupied one, two or three places in 327, 288 and 150 draws respectively, with no places in the remaining 235. These are all discovery records.

![Both equity directions have identical eligibility but very different attainable scores.](selection_mix.svg)

* **Arithmetic.** For a matched rate `b` and `n` cases, the maximum possible score before allowing for limited control counts is `n × (1 − b) / (n + 10)`. Even 20/20 with a 47% base yields .3533, just shy of the .35445 threshold. In the observed grid the average matched base over 632,480 rankable equity variants per direction is 67.28% up and 32.72% down. Even before restricting the number of successes in each stratum, just 267 upside cells could clear the threshold, against 493,430 downside. Applying the stratum limits cuts these counts to 17 and 397,393.
* **Where the effect is strongest.** SPX downside alone accounts for 1,005 of the shifted places, spread over 21, 63 and 126 sessions. The imbalance is also pronounced for metals, at 756 down and two up. It is small for FX, at 130 and 125. Across the 2,760 forward places, 2,497 point down. The remaining 240 places in the full search ask about event dates. All three unshifted leaders ask about a US IP peak.
* **What it changes.** The number of negative equity questions in the map has little bearing on the probability of a bear market. The map used its own discovery ordering with caps and overlap checks. All five equity upside questions fall below the attainable global cutoff even at 100% hits with fixed matched rates. For Q13, 23/23 would reach .271. For Q18, 28/28 would reach .285. No grades change.
* **Limits.** Shifts preserve the market path, phases and state filters. They move each release sequence, re-form onsets and update matched rates. The asymmetry reflects these histories as well as the score. The fixed-margin calculation alone cannot explain its full magnitude. The exercise estimates neither a directional market prior nor a probability of false discovery for any individual question.

The [target table](selection_mix.csv) retains all 786 original target IDs. `mean_matched` averages the original controls equally over rankable variants. `within_n` and `within_matched` carry the two [attainability checks](selection_limits.csv) with the original counts fixed. `shifted_rankable` counts eligible variant and shift pairs. `shifted_slots` includes the three positions per shift, `shifted_slots_with_ties` includes all equal third-place scores within tolerance, and `shifted_draws` counts distinct draws occupying a position. Counts of draws can overlap across targets. The [calculation](selection_support.py) uses the discovery replay. The [charts](selection_chart.py) use the published results alone.

### The five percent boundary

**Use 158,498 for the strict unadjusted count.** The sealed [batch log](sweep_log.csv) and [summary](corrections_b.json) preserve the original 158,638. They used the analytic law in double precision. On all 11,350,976 cells the [integer audit](match_precision.py) rebuilt the within-stratum weights as products of binomial coefficients. It convolved them as integers, then compared 20 times the upper-tail numerator with the denominator before any division. Empty cells have p = 1.

| Population | Cells | Strictly below 5% | Exactly 5% | Could reach below 5% | Expected below 5% under each cell's matched null |
|---|---:|---:|---:|---:|---:|
| Event | 2,046,512 | 22,931 | 36 | 1,450,114 | 35,722 |
| Forward | 9,304,464 | 135,567 | 417 | 5,731,815 | 148,053 |
| All | 11,350,976 | 158,498 | 453 | 7,181,929 | 183,774 |
| Of which rankable | 4,308,964 | 96,231 | 2 | 4,217,593 | 116,140 |

The [453 tied IDs](matched_boundary.csv) include the distance from .05 measured in adjacent binary64 steps, using the operations of [the original kernel](c09_core.hpp) in the same order. These distances agreed with the original unrounded records at every ID. Of the 453, 304 compared equal, nine rounded one or two steps up, and **140 rounded one or two steps down**. All 140 are outside the rank set. Two are event cells and 138 are forward cells. The largest has nine episodes. The nearest non-tie was more than 7.8 × 10⁻⁸ from .05. The BH step-up scan of the integer-derived tails still has zero rejections. No other correction, shortlist position, grade or transfer result changes.

The [batch details](matched_exact.csv) sum the null probability mass of **attainable** outcomes whose tail is strictly below .05. A cell with no such outcome contributes zero. Additivity of expectations needs no independence assumption. The totals are rounded separately. This is a diagnostic of the finite comparison sets. It cannot supply a p-value for a count of related cells. The last column counts cells for which even the first BH threshold of 0.10 / 11,350,976 is attainable. The full step-up check covers all ranks.

### Order reconstructed with public inputs

The [public order check](audit_order.py) replaces even the original unrounded counts, expectations, corrections and era masks with their independent reconstructions. It verifies every selected ID, its uncapped and locked ranks, its onset month hash, its neighbour counts and all cap exclusions. The largest utility difference from the locked CSV was less than 5 × 10⁻¹⁶. The 1,717,424 eligible IDs in this order have SHA-256 `45ebab2f8e58dab30c6c171537b4e1b8a54e02915f065ec008baf76573b1fb34`.

With `--original` pointing at the original private work directory, the same check compares that order with the earlier independent replay that used the production numerical inputs. The candidate sets coincide. Rounding changed 2,857 positions, the first at 17,952. The maximum utility gap between IDs exchanging a position was less than 7.64 × 10⁻¹⁷. All 308 positions consulted in filling the shortlist agree. These differences are separate from the 42 positions in the production-versus-replay comparison [above](#independent-selection-order).

## From the captured sources to the signed panels

**The complete discovery input replay found no differing signs or dates.** The [original 195 checks](replication_b.csv) used prespecified examples. The checks below extend the same reconstruction to every public discovery clock and target, with no ranking or transfer input. They also verify how the partial-month reading handles publisher age and release order. Neither C09 calibration nor any score uses a hypothetical release after 16 December.

| Panel | Units | Rows compared | Differences |
|---|---:|---:|---:|
| Dated assessments, original and common starts | 3,151 + 2,787 | 2,359,811 | 0 |
| Event opportunity and occurrence flags | 498 | 3,532,320 | 0 |
| Forward dates, terminal dates and directions | 144 | 153,864 | 0 |
| Regime and availability states | 106 | 68,222 | 0 |
| Joint input histories, native boundaries | 672 | 313,320 | 0 |
| Joint input histories, common 1976 boundary | 672 | 308,280 | 0 |

* [Assessment reconstruction](replay_sources.py) takes the pinned C08 reference history when the protocol requires it. It reconstructs other signs from complete runs of monthly inputs, including each transformation, smoothing, confirmation, the last dependency's publication date and the local quality flag. There were 992,107 positive quality flags. Repeated transforms share data. The total is a count of records. All 24 legs in the snapshot also agreed on reference months, publication dates, ages and stale flags. Seven stale legs affect six questions. Q15 separately lacks the minimum report count.
* [Market reconstruction](replay_panels.py) recovers fixed C08 calendars, independently dates additional drawdowns and impulse reversals, checks recognition by the cut and applies the exact prior-day phase. It reconstructs the forward clock and signs on each available ticker and horizon. One calendar supplies both directions, including flat or missing outcomes. It reproduces all market state panels and verifies the 20 cut records against the dated closes and slope publications.
* [Joint history reconstruction](replay_joint.py) independently implements the Hybrid calibration with direct counts on the already known sample. It builds weekday windows on each anchor and common calendar, tests gaps, observes rate lags and breaks the trailing sample at gaps over a week. For both starts it reproduces the expanding calibration's implied input series, all availability dates and all 621,600 monthly J, I and X values exactly. It imports no production pricing or calibration routines. Repeated and overlapping observations are expected.

Run the following with the pinned C08 checkout and the matching private captures already staged. These optional checks reach further upstream than the public archive replay. Changes to a source archive, vintage convention or input capture are outside that replay.

```sh
python research/c09/replay_sources.py --work "$C09_WORK" --private "$C09_WORK/clock_check"
python research/c09/replay_panels.py --work "$C09_WORK" --private "$C09_WORK/panel_check"
python research/c09/replay_joint.py --work "$C09_WORK" --private "$C09_WORK/joint_check"
```

| Private comparison file | SHA-256 in both runs |
|---|---|
| clocks.csv | `e662d86a06f91a96490a060fd142fa9758b2140cb197cbcbc2cb5040354ee9a9` |
| panels.csv | `40352802e4aaae2a650429bac0bd8a66298314d7ceea2fc01dbfec48c04a99ee` |
| joint.csv | `8a826a7ca4307857588f1c99a0144eb391ec7a2575375d2b49dbfa538f0b3ace` |

### Could later market data change an earlier joint input?

The [truncation check](joint_prefix.py) removed every later observation at each of 21,796 scheduled releases across 48 pair, tenor and starting-year combinations. It rebuilt the full history to that point and compared each month, publication date, value and eligibility flag. **All 122,490,720 comparisons agreed**, including the 624 monthly SPX–DXY inputs for Q17 and 479 SPX–NDX inputs for Q19 at their native 63-session horizon. Many schedules publish on the same day.

This covers 509,856 monthly records before duplicating the eight Treasury schedules that are identical under both starting rules. Counting both copies gives 621,600 records in the two input tables. Treasury publication lags pushed 1,204 scheduled releases beyond the first day after month-end. Four individual rate observations on or before a reference month-end were still unpublished at the corresponding cutoff and were removed from the truncated histories. The exercise tests whether the calculation uses later data. Source revisions remain a separate concern.

[Schedule counts](joint_prefix.csv) · [Run times and hashes](joint_prefix.json)

```sh
python research/c09/joint_prefix.py --threads 3 --private "$C09_WORK/joint_prefix"
```

## Every matching assignment and simulation score

**The two implementations agree on all 25,467,329,132 defined scores.** Every missing score also agreed. No additional random data, tests or holdout observations enter this comparison. [Batch results](vector_check.csv) · [Run times and code digests](draw_check.json) · [Reproduction](README.md#reproduce-discovery-without-quotes)

| Discovery calculation | Defined scores | Largest absolute difference |
|---|---:|---:|
| Circular releases | 4,276,146,204 | 5.00 × 10⁻¹⁶ |
| State permutations | 2,208,632,928 | 0 |
| Common-block bootstrap | 18,982,550,000 | 4.45 × 10⁻¹⁵ or less |

The [public reconstruction](replay_binary.py) recovered both original input streams, including all 2,000 block weight vectors. Both were byte-identical to the files hashed in the [staging record](engine_inputs.json) at 07:14:21 UTC. That record was published with this later check. The [driver](replay_vectors.py) extracts the two existing implementations without changing their scoring logic. The [comparison](replay_vectors.cpp) retains their shift and state vectors for one menu at a time. For the bootstrap it checks independently reconstructed calendar block IDs and centred coefficients, then applies the same weights to both sets. The [separate sparse calculation](replay_blocks.py) also checks the joint maxima and stepdown at each observed rank.

### Where the comparison dates come from

The [date reconstruction](replay_dates.cpp) materialised **97,547,904,000 date assignments** in 10,693,082,000 matched subsets. It reconstructed each candidate pool from the dated releases and the target panel. It drew ranks from the same integer stream as the count simulation and mapped them to explicit calendar dates, skipping all dates already used within a stratum and draw. Every matched hit total, exceedance count and set of assigned episode dates agreed. A date can reappear in another draw or question. The public archive uses the exact matched tail.

| Contribution to the matched hit count | All discovery episodes across questions | Locked US episodes |
|---|---:|---:|
| Cases take every date in the stratum | 1,465,010 | 8 |
| Spare dates, all have the same outcome | 4,533,603 | 6 |
| Spare dates with variation in the outcome | 91,549,291 | 472 |
| Total | 97,547,904 | 486 |

The [matching file](matching.csv) gives these counts by batch and locked ID. A stratum of size N with k cases contributes k²/N expected case dates to its k matched draws, because each of the k original cases has selection probability k/N. Q09 has two exhausted strata, including one case with a positive return and one with a negative return. The expected overlap was 4.03 case dates per 22-date draw. The observed average in the 1,000 simulations was 3.968. Overlap is part of the fixed comparator. Neither a separate out-of-sample test nor a fresh historical era can be inferred from it.

### Which dates contributed to the lift?

The [US date ledger](control_dates.csv.gz) rebuilds 10,734 question–date rows on 669 decision dates from signed public discovery inputs. [Code](control_dates.py) first constructs the runs and applies the episode gap, then looks up endpoint coverage. It recovers all 486 fresh decisions, matches all 235 [split records](odds_splits.csv) and recovers the [red team's](redteam_b.csv) same-state and same-transition estimates. Five questions have no state restriction. Their same-state comparison duplicates the primary match. No new test or validation outcome enters.

Within each question and pool, N dates share the same month of year and prior-day phase. K are fresh cases. H dates and J cases have the indicated sign. In the main match the required state must be observable, whether on or off. The second pool requires it on and the third also matches its prior-month value (0 off, 1 on, −1 unknown). For a question with n episodes the expected weight of each date is K/(N × n). For each case, 100 × (hit − H/N)/n is its contribution to total lift in percentage points. The K cases are part of the pool. Even an exhausted pool can show opposite case contributions that cancel in aggregate. The [contributions by prior state](transition_support.csv) retain the same n in every column. They are not subgroup hit rates.

| Pool | Cases with a spare date | Hit count can vary | Both outcomes among spare dates |
|---|---:|---:|---:|
| Month and phase | 478 | 472 | 448 |
| Also in the required state | 462 | 442 | 398 |
| Also same previous state | 365 | 312 | 254 |
| Of those, entering the state (178 cases) | 68 | 36 | 7 |

These [case counts](control_support.csv) correspond to N > K, then also 0 < H < N, then 0 < H − J < N − K. A spare date is outside the fresh cases and may itself be active. Several cases can use one spare date. The stratum counts remove that duplication within a question. Questions can share dates. State, release, active, case and phase-conflict weights describe the primary match. A release requires the indicated turns in the window on every leg. Active requires both the state and the turns. Transition weight is the average share of a case's original pool with the same current and previous state. Phase conflict refers to the [same-edition check](#which-phase-set-the-match).

Q09's 658 covered dates include 229 with positive weight. The match already assigns 51.9% to drawdowns and 39.6% to dates with the full condition active. Only 39.1% match the respective transitions. After requiring those transitions, the ten new drawdowns have nine groups. Seven have no spare dates. Both 30 November 2000 and 30 November 1973 missed. In August with rising IP, the 1981 and 1990 cases both hit and the sole spare date in 1973 missed. That leaves 100 × (2 − 4/3)/22 = **3.03 points** from the ten entries. The remaining **17.25 points** come from the twelve cases in which SPX was already in drawdown. Low variation limits what we can learn about the current setup.

### What was different on the comparison dates?

**A large lift can come from comparing different market states.** For seven of the 15 questions with a state filter, dates outside the required state account for more than half of the original US lift. Q18, now in its second month, illustrates why this matters. Of +20.9 points at fresh onsets, +16.8 came from dates without high realised volatility. Only +1.5 came from high-volatility months without a qualifying curve turn. The remainder compares with repeats.

![Components of US lift for each question, by comparison date and by support for the turn](lift_breakdown.svg)

**Each row accounts for one result in two ways.** The left side classifies the control. The right side classifies the case, using the [original release evidence](odds_map.md#could-the-desk-have-seen-the-turn) for the assigned turn. For Q03 the ten factory-hours turns absent from the scheduled issues contributed +21.5 of the original +35.4 pp. An unresolved vintage has its own column. The counts and grades incorporate every case. These are arithmetic contributions, with no claim of causality or separate odds for subsets.

* **Calculation.** For each case, subtract each matched date’s 0/1 result from the case’s 0/1 result. Multiply each difference by 100 and divide by the product of the pool size and the total number of cases for the question. The sum equals the original lift in points. A case paired with itself gives zero. Two different fresh cases in one pool give offsetting differences. Sampling without replacement changes dependence but preserves the expectation. The 486 cases and the month and phase matches stay fixed.
* **Controls.** State off combines `neither` and `turn_only`. No turn means the state was satisfied and one or more required turns were missing. A question with no market filter always satisfies the state. Repeat combines continuations and restarts during cooldown. The [CSV](lift_breakdown.csv) also reports each group's weight in the matched rate. Fresh dates have positive weight even though their net contribution to lift is zero.
* **Reading Q09.** In the original comparison, +14.4 points came from dates with the right permits turn but no drawdown and +6.8 from dates with neither. After matching current and previous drawdown status, only 18.3% of the comparison weight sat on dates without an upturn. Continuing dates received 25.6% and fresh cases 56.1%. The resulting +10.0 and +10.3 points against no upturn and continuing months use all 22 cases. Adding the two gives the same +20.3 pp as the existing transition check.

The [date ledger](lift_by_date.csv.gz) retains each of the three previously published comparisons per onset. Run `python research/c09/lift_breakdown.py --check` to reconcile every case, prior state, question and pool from the public files. The three matches overlap and cannot be added together.

### Which regimes supplied the lift?

**Q09 was more likely to hit in bear months but added less to the matched odds there.** Its 12 declines in 15 bear episodes beat a 64.4% base by 15.6 percentage points. In bull months five of seven beat a 37.9% base by 33.5 points. The 10% drawdown requirement can hold in either trend. The earlier market high and the 200-session average measure different things.

![Q09 lift in each reported US regime and every comparison behind the high-VIX estimate](regime_q09.svg)

* **High VIX.** The entire +20 pp comes from two pairs. August 1998 and August 2011 were bear months in a Fed pause. Their respective August 1997 and August 2007 controls had the permits upturn, SPX above its moving average and a drawdown under 10%. So these two comparisons contain no difference in the permits condition. August 1998 uses backfilled VIX. The assigned permits upturn for August 2011 was still in the decision vintage but [disappeared the following May](permit_changes.csv). In February 2020 both other eligible years also saw declines. November 2000 and April 2022 had only themselves as matches.
* **SPX trend.** On the full 22-case denominator, the bull and bear comparisons contribute +10.65 and +10.61 points respectively. The shift in matched base when controls from both trends enter adds another +10.93, reconciling to the original +32.19 pp. For Q01, which always requires a bear reading, this shift accounts for +22.11 of +39.11 points. Across all questions it is positive in 17/20 and exceeds half the original lift only for Q01.
* **Fed phase.** Q09 has 12 dates with policy coverage. The three published phase comparisons contribute +3.03 pp together on the full denominator. Differences between the full and same-phase bases add +13.39. The ten cases without phase information contribute +15.76. The phase splits cannot be applied to those ten dates. These separate attributions use the same 22 decisions. They cannot be added across trend, policy and VIX.

| Regime | Case uses | Have a spare year | Count can change | Both signs among spare dates | Questions with ≥5 cases where count can change |
|---|---:|---:|---:|---:|---:|
| Bull | 350 | 345 | 333 | 310 | 18 |
| Bear | 136 | 120 | 101 | 75 | 10 |
| Hiking | 116 | 98 | 79 | 52 | 7 |
| Cutting | 90 | 79 | 64 | 43 | 4 |
| Pause | 123 | 106 | 95 | 85 | 12 |
| High VIX | 72 | 53 | 37 | 19 | 2 |
| Low VIX | 291 | 288 | 272 | 237 | 19 |

The rows count case uses across the 20 questions. A case can enter one row in each of the three families. Matched sets preserve the number of onsets in each calendar month and prior-day phase, within the reported regime. A spare year means the group includes dates outside its onsets. A variable count additionally requires both outcomes somewhere in the group. The fourth numeric column requires both outcomes outside its onsets. The final column is a count for reading sample size and has no role in grading.

[140 splits](regime_support.csv) · [1,178 dated case uses](regime_cases.csv) · [Attribution of the original lift](regime_weights.csv)

* **Regime denominator.** Within one split with n cases, compare each case to every date in its group of size N, including itself. A differing outcome contributes +100/(n × N) points for a hit and the negative of this for a miss. Comparisons between two cases cancel in pairs. The dated ledger lists only non-case dates as `other_dates` and identifies those with a different outcome in `different_dates`. The four parts of lift compare with dates meeting neither condition, only the turn requirement, only the market state, or both on a repeat. A condition with no state restriction always meets its market state. The separate `opposite_trend_pp` column cuts across those parts.
* **Full denominator.** For every covered onset write the original difference as the case sign less its regime baseline, plus that baseline less the original baseline. Dividing each sum by the total number of fresh cases, including those with unknown regimes, gives `within_pp` and `mix_pp` after conversion to points. Uncovered cases retain their original contributions in `unknown_pp`. A missing split has no lift estimate. Every row reconstructs a previously published comparison.
* **Reproduction.** Run `python research/c09/regime_support.py` and `python research/c09/regime_picture.py` against the public files. Each command verifies the existing outputs. Use `--write` to recreate them.

### Where the geographic lift came from

**For 14 of 16 grade B questions, more than half the net pooled lift came on the very dates used for the US comparison.** The exceptions are Q02 and Q08. A new country can add evidence about a market response even when the release and global shock repeat. A high grade from geographic transfer gives less evidence on timing a new cycle.

The [component table](transfer_components.csv) adds up the two existing contributions in [the 933 dates](transfer_dates.csv). There are three alternative ways to divide the same 4,338 country observations. Each split preserves the weights and denominator for each of the 20 questions. The US result is known only at the end of the window. These are accounts of the published estimate, with no new estimates fitted to subsets.

| US status on the overseas decision date | All observations | Outside US episode spacing |
|---|---:|---:|
| Same measured US onset | 3,213 | 0 |
| Continuing | 354 | 47 |
| Inside the spacing limit on a restart | 90 | 0 |
| US market filter off while the local filter was on | 619 | 221 |
| Fresh US flag with no measured US result | 36 | 36 |
| No active US flag or comparison record | 26 | 23 |
| Total | 4,338 | 327 |

* **Timing.** Of the 3,213 overlapping observations, 2,429 shared dates with a US hit and 784 with a miss. On other dates distinguish an identical release or pair, then the nearest measured US onset of the same question within the prescribed spacing, then dates outside that spacing. A separate US status check uses the [active months](flag_history.csv.gz) and [comparison dates](control_dates.csv.gz). For 221 of the 327 more distant observations, the US release condition held but a local trend or realised-volatility filter differed. An observation outside the US spacing is not necessarily a new macro shock.
* **Dated evidence.** The same US assignment appears in 3,780 observations, including 567 on another date. Link each to the [US release evidence](release_evidence.csv) for the original assignment. Leave the 558 without a matching release or pair separate. This classification checks US inputs only. It cannot certify local coverage or data quality.
* **Q03.** The ten dates with missing hours turns supply 101 country observations and +10.2 points of the total +13.8 overseas. Eight [missing through the US endpoint](revision_path.svg) contribute +6.2 points from 78 observations. The 13 dated turns account for +3.4 points and the 12 country observations on other dates add +0.2. Q11’s missing Philadelphia turn accounts for +2.3 points of +27.8.
* **Q09.** With all 22 dates shared, the 17 US hits contribute +18.0 points and the five misses −5.3. Under equal time weights, they contribute +10.5 and −6.1. The 11 permits turns with dated support account for 138 overseas observations and +12.5 points on pooled weights. The 11 early dates with uncertain timing account for 27 observations and +0.2 points. Under equal time weights these two contributions are +7.7 and −3.3. Much of the evidence for a common equity response therefore comes from the better documented releases, despite the weak evidence for [a new drawdown like this one](odds_map.md#entering-a-drawdown).

### Repeated dates within the map

The [overlap counts](question_overlap.csv) use only the dates, direction labels, run status and availability of a terminal date in the existing US records. The 486 measured fresh onsets land on 318 dates. At least two questions turned on together on 115 of those dates. Treating the same market, decision and terminal date as one window leaves 442 windows. Of those, 37 appear more than once, covering 81 onsets. Two have opposite directions, Q09 and Q18 in August 1998 and August 2011. Even the 442 distinct windows can overlap in time.

The 3,952 measured active observations, including continuations and early restarts, reduce to 3,135 windows. The `both_active` column includes dates without endpoints. `both_measured` requires both endpoints. `same_window` also requires the same market and end date. `common_fresh_turns` counts distinct identical input IDs, sides and release dates among measured onsets, even if the two decision dates differ. `cut_pair_dates` gives every date in the [recorded history](flag_history.csv.gz) with the two statuses present at the cut, provided both were on. It does not match the ages of the runs. None of these counts evaluates a new combination of signals.

Run `python -I research/c09/calendar_overlap.py` to compare all 190 pairs with the published table.

### What changed between active months?

**Four in five continuations reused the same qualifying dates while the previous outcome was still open.** Of 3,327 measured continuing months, 3,109 reused the previous turns, 2,820 had an open preceding window and 2,646 did both. Of 139 early restarts, 73 reused the same turns and 31 overlapped the previous window. A new monthly report can arrive without supplying a new qualifying turn.

| Flag on 16 December 2026 | Previous active date and status | Change in qualifying date | Earlier months of this status | Same turns | Previous outcome pending | Total lift, pp |
|---|---|---|---:|---:|---:|---:|
| Q10 continuing | 30 Nov continuing | None | 156 | 136 | 86 | +5.55 |
| Q12 continuing | 30 Nov continuing | None | 259 | 244 | 259 | −0.57 |
| Q18 continuing | 30 Nov early restart | None | 25 | 25 | 17 | +2.01 |
| Q19 continuing | 30 Nov early restart | None | 278 | 265 | 278 | −4.13 |
| Q01 continuing | 30 Nov fresh | None | 59 | 58 | 59 | +8.91 |
| Q16 early restart | 30 Oct continuing | Petroleum moved from 4 Mar to 4 Nov | 6 | 0 | 6 | −21.40 |

For Q18, the five continuations after a fresh signal contributed +4.04 pp, the eleven after another continuation +0.93 pp and the nine after an early restart like November −2.96 pp. For Q01, twenty continuations after a fresh signal contributed +8.31 pp. These contributions use **all** 25 or 59 months in the denominator. They split the published lift without estimating new odds. The six December rows have no outcomes.

The [date ledger](repeat_history.csv.gz) looks back to the immediately preceding **active** observation, including unmeasured dates. A window ending on the decision date counts as closed. Two preceding windows lack an endpoint in the history, August 1985 for Q15 and August 1987 for Q20. The earlier [run counts](run_support.csv) instead compare with the last measured date of the **same status**. That explains Q12’s 259 open preceding active windows versus 244 open preceding continuations.

Run `python research/c09/repeat_support.py` to check the ledger and [three separate breakdowns](repeat_support.csv) for all 20 questions. Within each question and status, each breakdown sums to the same original lift. Adding one breakdown to another would count the same months twice.

### Spacing of the comparison dates

The historical episodes keep a strict minimum gap. The registered placebo draws dates without replacement within month and prior-day phase. It does not apply that gap. The [red team](redteam.md) observed at least one close pair in 998, 995 and 969 of 1,000 sampled sets for L1, L2 and L3. The [exact calculation](spacing.csv) counts every possible set under the same design. No market direction, test threshold or return is needed.

| Question | Observations | Eligible dates in used strata | Expected pairs within the gap | Sets meeting the gap | Sets avoiding all case dates |
|---|---:|---:|---:|---:|---:|
| L1 | 27 | 283 | 5.86 | 0.0955% | 1.57% |
| L2 | 20 | 4,891 | 5.11 | 0.2285% | 91.17% |
| L3 | 16 | 4,610 | 3.16 | 2.6511% | 94.41% |
| Q09 | 22 | 229 | 4.54 | 0.4746% | 0% |

The two rightmost columns are separate comparisons. A date used by the original case can still satisfy the gap. For 17 of 20 forward questions fewer than one in 1,000 possible sets meet that question's episode gap. For seven, avoiding all cases is impossible. Overlap is part of a randomisation comparison with cases included. Serial dependence could affect the tail in either direction. These counts cannot supply a different p-value or change a grade.

The denominator multiplies the binomial coefficients for selecting each quota k from its N dates. To exclude all case dates, use N−k in each coefficient. For the spacing count, sort all eligible dates in the used strata. Count the ways to meet the quotas through each date. Either omit it, or take it and count the ways to meet the remaining quotas strictly before its gap begins. Drop partial counts that cannot reach a quota with the dates left. This recursion uses arbitrary-precision integers, checks the same count in reverse time and agrees with exhaustive enumeration on small calendars. The expected number of close pairs sums joint inclusion probabilities over every unordered pair within the gap.

With the [pinned C08 directory](README.md#test-suite) available, run the [date-only check](spacing.py) in a scratch directory.

```sh
python research/c09/spacing.py --work "$C09_WORK" --out "$C09_WORK/spacing.csv"
cmp "$C09_WORK/spacing.csv" research/c09/spacing.csv
```

### Which comparison dates were still open?

**Q09 is less exposed to overlapping horizons than the six-month readings.** In 28.3% of matched sets with at least 17 declines, another decision came before an earlier 21-session outcome was known. That compares with 25.3% across all sets. A different form of dependence is unavoidable. November 1971, a miss, and April 1973, a hit, each have no other year in their matching group. Every draw includes both. They add nothing to lift.

The table shows medians across questions. Each share is the fraction of matched sets with at least one earlier result still pending. The tail contains **all sets with as many hits as the observed onsets or more**, including ties. The last two columns count reused hit dates, excluding any original misses also drawn.

| Horizon | Questions | Pending, all sets | Pending, tail | Mean original hits, all sets | Mean original hits, tail |
|---|---:|---:|---:|---:|---:|
| 21 sessions | 10 | 44.51% | 46.72% | 3.02 | 4.45 |
| 63 sessions | 4 | 96.07% | 97.37% | 3.98 | 5.85 |
| 126 sessions | 6 | 99.90% | 99.98% | 2.00 | 4.39 |

* **Q09.** Among the sets with 17 or more declines, 28.28% have a pending result, 71.25% have every result in hand but at least one gap of at most 270 days, and 0.47% respect the full gap. This last share is close to 0.47% across all sets. The tail reuses 4.01 of the original 17 decline dates on average, compared with 2.66 over all sets.
* **Q11.** All 66,679,200 sets matching the perfect 13/13 use 29 September 2023. Of four eligible Septembers with a positive leading indicator phase, 2019, 2021 and 2024 missed. No other year could supply the thirteenth decline. Across the 20 questions, seven tails always reuse at least one original hit. All 20 give the original hit dates more weight in the tail than in a draw from the full matched distribution.
* **Interpretation.** Longer horizons naturally overlap more. These shares describe whole sets containing at least one such pair. They describe the existing placebo distribution. They do not establish a direction of bias or justify changing a p-value.

[By question](timing_summary.csv) · [Every hit count](timing_counts.csv) · [Exact calculation](timing_counts.py)

Use `python research/c09/timing_counts.py` to reconstruct the 506 bins from [US dates](control_dates.csv.gz), the [shortlist](shortlist.csv) and [spacing counts](spacing.csv). The gap recursion above carries a polynomial in hits. For a completed window, permit predecessors whose terminal date is on or before the next decision. For full spacing require a strictly larger gap than the question's minimum. Count in both time orders. The three disjoint columns are `pending`, `completed_close` and `spaced`. Separately, the same hypergeometric counts distinguish hits on original onset dates, hits elsewhere and misses. The `no_original_hit` column counts sets without an original hit and `original_hit_uses` sums the number of original hits across sets. The public audit recomputes the latter two with direct binomial coefficients. All 20 tail fractions reproduce the published probabilities.

## Rechecking archived US publications

**13,294 of 13,802 US assessment records could be independently reconstructed for 19 inherited series. All 13,294 agreed on reference month, issue date, sign and quality.** The total covers 33 clocks, including later sample starts. The remaining 508 records correspond to 254 unique assessment months by series. Each appears under two starts. The primary grid continues to use the original C08 assessment throughout.

* **Building permits.** The construction calendar returned 643 stamped ALFRED tables from 17 August 1999 through 25 November 2026. Earlier requests from January 1995 through July 1999 did not yield a table. Of the 643, 319 added no new month, 320 added one and four added two. The replay used 328 first prints, starting with July 1999, each against the year-earlier observation in the same vintage. The revised prefix has C08’s 60-day publication allowance. All 671 assessments on the 1970 clock matched, including the upturn released 18 August 2026 and the reversal on 18 November. Eleven of the 22 US Q09 turns lack the seven-month first-print flag.
* **Other monthly inputs.** The employment calendars returned 762 tables and 756 new payroll months. The 9 January 1970 table was unavailable. The comparison recovers the payroll and Sahm assessment dates on both B starts. Sahm is a retrospective reconstruction. Hours are revised. The public quality flag on a spread can mean a fixed publication convention.
* **Claims.** The Labor Department document host was off the permitted list. The ALFRED mirror reproduced the original hashes for 173 claim files and 44 weekly economic index files. Release-week alignment yielded 908 first readings for initial claims, 890 for continuing claims and 348 for the weekly economic index. For claims, [the replay](replay_releases.py) excludes any monthly assessment requiring a Labor Department report absent from ALFRED, both in the seven-month path and its year-earlier denominators. That includes four isolated report dates after 2009. The [254 dates](release_gaps.csv) use the [pinned C08 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/8846f188b0bd13b90871bacee41f002330182bb3/research/c08/lead_calendar.csv.gz) with SHA-256 `b8ba3be4f4f504c90fd1aab38e1183a766ad458a120299bb44545eb5f56c78b9`. Of 262 selected turn uses within this source review, 253 had direct reconstruction. One Q02, three Q05 and five Q14 uses depend on the archive. All original cases remain in the results.
* **Fuel.** All 801 EIA issue PDFs matched their C08 hashes. Poppler and pypdf agreed on the reference Friday and both columns for petroleum, gasoline and jet fuel on all 801 pages. Of 798 consecutive issue pairs, next week’s prior-week column differed twice for petroleum and once for gasoline. The reconstruction keeps the first issue. The earlier history uses the EIA workbook and C08’s 14-day allowance.

[Source requests and hashes](release_inputs.csv.gz) · [Clock totals](release_check.csv). To replicate, stage the named files outside the checkout under `$RAW` using the listed public URLs. For CSV LF retain the CSV header and dated rows, with LF after each line. For dates LF use distinct ISO release dates through 16 December 2026 in ascending order with LF. Preserve binary responses exactly. The text-reader captures use the same FRED and ALFRED URLs as the original data requests. With pandas, xlrd, Poppler and the pinned C08 archive available, run the following.

```sh
python research/c09/replay_releases.py --work "$C09_WORK" --inputs "$RAW" --private "$C09_WORK/issue_check"
```

The function reads source files and publication dates only. Agreement with an assumed clock cannot establish a release timestamp. The audit does not turn revised histories into first prints.

### Q16 and the EIA reprints

**The petroleum upturn on 4 November 2026 survives all three source checks.** The 62 Fridays behind it agree in the first issues, the latest values printed by that date and the historical workbook. The ISM prices reversal on 2 November concerns the other leg of Q16.

* A previous-week or year-ago column can establish what was public before an assessment even if the first report is missing. For 2 May 2012, dated reports cover all 31 older weeks needed as well as the 30 first issues. That brings the number of Q16 historical uses with complete petroleum evidence by assessment to 13 of 22. Twelve have complete first issues. The [original quality labels](release_evidence.csv) still require first issues for this leg.
* In the 801 [dated reports](release_inputs.csv.gz), 53 of 747 year-ago comparisons and two of 798 prior-week comparisons differ from the first print. Two printed changes involving 15 December 2023 do not reconcile to subtraction. All three printed weekly values for that Friday agree. The calculation uses those observations directly.
* The [latest column available by each date](fuel_history.csv) gives the same sign on all 178 fully documented assessments, even on 2 September 2020 when 22 weekly inputs differ. The later workbook differs from 270 of the 801 first prints. It moves a downturn from 5 January to 1 February 2017. All 22 assigned upturns agree, although agreement with an older input taken from the same workbook is mechanical.

The [replay](fuel_history.py) identifies the reference Friday printed above each column before matching it to a month. Year-ago columns cover 52 weeks earlier. The growth rate continues to compare whole months twelve months apart. The two missing Fridays stay excluded even where later records exist. With the same raw files and Poppler, run `python research/c09/fuel_history.py --raw "$RAW"`.

### When the claims turns disappear

**Q02 requires saving the weekly first prints.** All ten recent initial-claims assignments reproduce with that history. Looking up the full series on the decision date would give the same turn in six cases and a different qualifying date in one. The other three decisions were 31 May 2018, 31 August 2023 and 31 October 2024. This matters when using the odds map beside a chart that incorporates revisions.

Each row below covers assignments with an ALFRED history already available at the turn. First compute all seven annual comparisons using the history as of the assigned date. Then repeat with the edition available on the decision date and, separately, on 16 December 2026. The window column counts decisions with any qualifying upturn on the existing calendar using the decision edition.

| Question | Assigned uses | Exact at turn | Exact at decision | Any in window | Exact in December 2026 |
|---|---:|---:|---:|---:|---:|
| Q02 · initial claims | 10 | 6 | 6 | 7 | 6 |
| Q05 · continuing claims | 8 | 7 | 7 | 7 | 5 |
| Q14 · continuing claims | 11 | 8 | 8 | 10 | 6 |
| Total | 29 | 21 | 21 | 24 | 17 |

* The 29 uses represent 22 distinct series and turn dates. Of those 22, **15** have the same upturn in a single edition on the scheduled day. The missing December 2023 upturn accounts for both the Q14 decision in January 2024 and the Q05 decision in February 2024. The full window checks cover 224 assessments. Using each assessment's own publication date gives the same supporting dates with one unobservable assessment for Q05 on 11 January 2018.
* For the 58 earlier uses, an issue dated 28 May 2009 for initial claims or 10 September 2009 for continuing claims permits a later comparison only. That edition and the revised history agree with all 52 revised-prefix assignments and two of the six earlier uses that rely on Labor Department documents. Later histories cannot establish what was visible at the time.
* C08 saves the advance print for each week separately. A later edition can change both the numerator and the year-ago base. The original negative orientation means that `-1` in the [audit](claims_audit.csv) is an upturn in claims growth. Zero means no turn. A blank decision sign predates the issue archive. No date, hit, grade or cut status changes in this check.

**Evidence for the missing weekly reports.** Two [archived public calendars](realtime_sources.csv) cover part of the off-list Labor Department series. Forex Factory's initial claims agree with 906 of 907 overlapping ALFRED prints. The other calendar agrees on 1,674 of 1,678 overlaps across both series. We keep the ALFRED advance observation whenever available. An impossible negative calendar count on 16 October 2008 is excluded. The two archives may share a source.

These calendars fill every missing report needed for **84 of the 254** [incomplete assessment months](claims_gaps.csv). The signs agree in all 43 initial and 41 continuing assessments. Only two of the nine affected assignments gain this support. Both use 7 February 2019 and depend on the report of 11 January 2018 for a year-ago monthly average. That week's advance reading was still absent from ALFRED six days after release. The evidence remains indirect. Seven uses still rely on C08 alone and the [original evidence counts](release_evidence.csv) stand. This check cannot restore the missing 2025 comparison months.

The [source check](claims_audit.py) takes the original releases in `$C09_WORK/release-audit/standard`, pinned C08 inputs, `gb_events.csv` and the 2007–26 calendar files in `$C09_WORK/usmacro`. Store the [316 ALFRED captures](claims_issues.csv.gz) as JSON dictionaries from URL to CSV text with LF and one final newline in `$C09_WORK/claim-vintages/issues/`. Run `python -I research/c09/claims_audit.py --work "$C09_WORK"`. The two tables reproduce without market returns.

### How reliable were the permits turns?

**The assigned upturn and latest reversal are visible in the 16 December vintage.** The July reference month produced the 18 August upturn. October produced the 18 November downturn. Recomputing the seven growth rates entirely within each publication and again with information available at the cut confirms both signs.

The August 1981 and August 1990 cases supplied the entire positive contribution from [entering a drawdown](odds_map.md#entering-a-drawdown) under the closest match. Their earlier inputs are less secure.

| US decision | Evidence on the assigned upturn |
|---|---|
| August 1981 | The staff tables cover six of seven annual growth comparisons by the scheduled date and all seven by the decision. Allowing for vintages and rounding, the earliest flank could be 3.30 points below or 1.01 points above the candidate trough. |
| August 1990 | A November 1989 trough requires the December moving average to be higher. The tables put December **0.65–3.64 points lower**. The archived 1999 history later shows the upturn. |
| May 1984 and October 1987 | Two other successful entries used permits aged 245 and 243 days. The corresponding construction calendar dates imply 289 and 282 days, beyond 270. The [August 1983](https://www.federalreserve.gov/monetarypolicy/files/fomc19830823gbpt219830817.pdf) and [February 1987](https://www.federalreserve.gov/monetarypolicy/files/fomc19870211gbpt219870204.pdf) staff reports explicitly date the housing starts releases and separately publish the permits observations. This supports the timing concern without establishing the precise permits timestamp. |
| May 2004 | The 16 April upturn appears in the release vintage. Recomputing all inputs from the 28 May edition no longer gives a trough. The original rule retains earlier prints. |

[Every check](permit_audit.csv) · [335 documents, dates and hashes](permit_documents.csv) · [Calculation](permit_audit.py)

* **Dated portion.** The 11 more recent historical assignments all reproduce when the seven growth rates use only the assessment-day ALFRED vintage. Ten reproduce in a single vintage at the decision. Rewriting all seven growth rates with the final study history would lose four of the 11. The study keeps its original first-issue inputs.
* **Earlier portion.** All 11 proxy turns reproduce in the earliest complete ALFRED snapshot used here, dated 17 August 1999, the older St Louis Fed export and the study history. Those snapshots postdate the decisions. The original proxy adds 60 days to reference month-end. The alternative age column uses the sole release of the next month on ALFRED's [construction calendar](https://alfred.stlouisfed.org/release?rid=27). The calendar was called Construction Review until February 1973 and C20 Housing Starts through May 2001. It provides timing evidence for the existing assignment only.
* **Contemporary records.** Reviewed 152 Federal Reserve Greenbooks and 156 supplements from the [historical archive](https://www.federalreserve.gov/monetarypolicy/fomc_historical.htm). For each required month, the search starts with that next-month release and extends through the fourth following calendar month. The inventory identifies 296 legible monthly observations from 139 documents, covering 139 of 145 distinct months required. Use only the all-units, seasonally adjusted annual rate in monthly columns. Exclude quarterly figures, charts, illegible figures and undated columns. The staff reports were internal at the time. A table documents an estimate prepared by its cover date. It cannot establish publication to the market.
* **Bounds.** At each cutoff, bracket each month by its smallest and largest captured estimates, allowing half a displayed unit either way. For each of the seven annual changes divide the low numerator by the high year-ago denominator and vice versa. Different months can come from different editions. Cancel shared terms in the centre and flank averages before taking differences. The final eight columns give low and high differences in percentage points for each flank less the centre, at the decision. A trough needs all four strictly positive. At the 11 decisions two sets of bounds support it throughout, one contradicts it, five are unresolved and three lack full coverage. No assignment, grade or hit count changed.

For the source replay, retain the Fed PDFs by basename in `$C09_WORK/fed-books`, the 27 ALFRED issues as URL-to-CSV JSON dictionaries with LF line endings in `$C09_WORK/permit-vintages/issues` and the [older export](ism_inputs.csv) in `$C09_WORK/ism-audit`. Also use the dated construction calendar and full PERMIT series from the US release replay above. PDF pages count from one, including the cover. For horizontal tables the column counts numeric entries from one, including any annual and quarterly columns to the left. For vertical tables use the named month and rightmost field. Run `python research/c09/permit_audit.py --work "$C09_WORK"`.

### The permits window at the cut

**Two upturns qualify.** On 16 December the 30–270 day window contained seven assessments, exactly the minimum. Both 29 April and 18 August meet the directional test. Q09 keeps the latest. The 18 November downturn is 28 days old. It becomes eligible on 18 December without cancelling the upturns. All eight assessments fit on 31 December. They come from one series and produce at most one assignment.

| Last reference | Publication in 2026 | Age on 16 Dec | Age on 31 Dec | Saved first reports | Single issue | 16 Dec history | Closest gap · lower bound, pp |
|---|---|---:|---:|---|---|---|---:|
| March | 29 Apr | 231 | 246 | Up | Up | Up | 1.544 · 1.499 |
| April | 21 May | 209 | 224 | — | Down | Down | — |
| May | 16 Jun | 183 | 198 | — | — | — | — |
| June | 17 Jul | 152 | 167 | Down | — | — | 0.116 · 0.027 |
| July | 18 Aug | 120 | 135 | Up | Up | Up | 0.148 · 0.055 |
| August | 17 Sep | 90 | 105 | — | — | — | — |
| September | 20 Oct | 57 | 72 | — | — | — | — |
| October | 18 Nov | 28 | 43 | Down | Down | Down | 0.253 · 0.207 |

* **What was saved.** The original clock keeps each monthly growth rate with the year-ago denominator available in that same report. Two months arrived together on 29 April. The latest complete assessment takes the date. A dash means no strict extremum. Recalculating all seven growth rates in each single issue places the intermediate downturn in May instead of July. The December history gives the same eight signs as the single issues. The two upturns and the latest reversal agree under all three readings.
* **Precision.** Compare the centre of five overlapping three-month means of annual growth with all four flanks. Orient each difference toward the recorded sign. The last column gives the smallest margin on the saved reports and its worst case allowing half a displayed unit either way on each input, after cancelling repeated terms. All 36 dated upturns and 35 of 37 downturns remain strict throughout the rounding interval. The two uncertain downturns are in October 2008 and November 2014. Rounding bounds do not cover revisions.
* **What changed later.** Of 73 signed assessments, 62 have the same sign when recomputed in their issue and 50 in the December 2026 history. Among the 11 dated historical assignments, only the 16 April 2004 upturn disappeared by its decision date. The first issue without it was 18 May, ten days before the decision. The upturns used in August 2008, August 2011 and February 2020 disappeared after the respective decisions. The July 2019 assessment was absent in May 2021, back in May 2023 and missing again in May 2025. These are publication checks only. The study keeps every original assignment.

[318 assessments](permit_assessments.csv) · [Dated changes](permit_changes.csv) · [654 ALFRED queries and hashes](permit_editions.csv.gz) · [Reconstruction](permit_path.py)

The reconstruction extends the 643 captured construction dates back to a common January 1998 reference and includes the additional decision dates and cut. It verifies every overlapping observation against the short extracts above. For each signed assessment and the other four December references, the change file records the first issue, any sign change, assigned decision and cut. A change dates the first observed difference between captured editions. For the raw check use the two preceding ALFRED input directories and store each extended CSV with LF endings and a final newline in URL-to-text JSON dictionaries in `$C09_WORK/permit-path/issues`. Run `python research/c09/permit_path.py --work "$C09_WORK" --check`. The public audit ties the signed rows back to the sealed clock without needing the raw files.

### When the US monthly spreads were available

**All 16 L2 first alarms from December 1996 on could have been identified by day seven from the archived monthly components.** Ten of the 16 retrospective L2 assignments fall in that period and all ten agree too. Thirteen earlier first alarms and six earlier assignments predate the verification. Nine first alarms fall on weekends. The day-seven date is a convention and the market-change calculation starts at the next available close.

The [date audit](curve_vintages.csv) follows the original 600 US 2s10s assessments, 533 US 3m10y assessments and 605 Baa assessments. The three inputs also supplied 25, 28 and 30 US onsets in Q06, Q18 and Q04. Of those, 14, 17 and 23 were inside the common archive and all were supported. The remaining 29 uses predate it. The Baa direction in the file is reversed to match the C08 economic orientation.

| Spread | Scheduled dates from Dec 1996 | ALFRED component pairs complete | Also using dated H.15 | Supported nonzero turns / turns | Direct spread complete from June 2014 |
|---|---:|---:|---:|---:|---:|
| 2s10s | 361 | 343 | 358 | 47/47 | 150/151 |
| 3m10y | 361 | 343 | 358 | 55/55 | 150/151 |
| Baa less 10y | 361 | 334 | 349 | 60/61 | 141/151 |

* Query ALFRED **as of the seventh** for the seven reference months behind each turn. [1,897 as-of captures](curve_inputs.csv.gz) cover the components from December 1996 and published spreads from June 2014. Another 252 captures trace the first complete table on days eight through fourteen for late records. A blank ready date means outside the archive or still incomplete at the end of that check. These later values never fill a scheduled assessment.
* Read the prior-month column of [238 weekly Federal Reserve releases](h15_issues.csv) from December 1996 through September 2016. Use only issues dated by day seven and only to fill a missing component. Where both archives showed the latest month by that day, every value agreed. The release filed under 7 March 2005 is dated the eighth on its web page. For 7 August 2013 the ALFRED pair was complete on the twelfth, while the [5 August Board edition](https://www.federalreserve.gov/releases/h15/20130805/) already printed the July values. This verifies the L2 alarm and Q06 input without relying on a later snapshot.
* The combined evidence restores 45 seven-month windows. Of 1,065 complete component windows, 997 reproduced all seven published spreads exactly. Subtracting separately rounded yields can change the last digit. **All 1,065 signs including zeros agreed**, as did all seven values of every one of the 441 directly archived complete windows. These checks overlap. The remaining three Treasury gaps are 7 September in 1998, 2009 and 2015. All have neutral signs in the frozen ledger. The unverified Baa turn on 7 June 2017 was in the opposite direction to Q04. Neutral assessments still matter for report coverage. No clock, score or grade was changed.

The [as-of replay](curve_vintages.py) takes the three normalized original monthly spread files in `$RAW/fred` from the prior check. Store each listed ALFRED CSV as a JSON mapping from URL to CSV text, using LF throughout. Group URLs into files under `$ARCHIVE/issue/` for the seventh and `$ARCHIVE/late/` for later checks. Save each Board response by its listed filename under `$ARCHIVE/raw/`. The [table reader](h15_issues.py) hashes the whole response and the printed preformatted block or HTML statistics table separately. The latter normalizes CRLF and strips surrounding whitespace before a final LF.

```sh
python research/c09/curve_vintages.py --archive "$ARCHIVE" --fred "$RAW/fred" --check
```

### How much does rounding matter for the curve?

**The earlier monthly values check out. Their release dates remain uncertain.** A [St Louis Fed export saved in September 2004](pmi_documents.csv) contains all four component histories. Before December 1996 it reproduces all seven monthly inputs and signs on 239 curve, 172 bill-curve and 244 credit assessments. These include 13 early L2 alarms, six early assignments and all 29 early spread uses on the map. A later export cannot establish availability on the seventh.

**Order of operations matters.** Compute the mean of each daily H.15 series over its own business days, round each to the nearest basis point with halves up, then subtract. This reconstructs every monthly Treasury component. The resulting spread agrees in direction on all 1,133 curve assessments, even though four monthly values per curve differ from the respective FRED spread by one basis point. FRED describes a change to direct Treasury sourcing on 21 June 2019 for [2s10s](https://fred.stlouisfed.org/series/T10Y2YM) and [3m10y](https://fred.stlouisfed.org/series/T10Y3MM). All eight differences occur after that change.

| Input | 2004 export | H.15 monthly components | Daily H.15 legs averaged separately | Treasury daily legs averaged separately | Average of daily H.15 spreads |
|---|---:|---:|---:|---:|---:|
| 2s10s | 332/332 | 600/600 | 600/600 | 437/437 | 590/600 |
| 3m10y | 265/265 | 533/533 | 533/533 | 437/437 | 527/533 |
| Baa less 10y | 337/337 | 483/483 | 362/363 | — | 361/363 |

The entries count agreeing signs, including zeros, over complete seven-month windows. The final column averages on dates common to both legs and rounds the result once. It explains a replication risk. Every date, market observation and assigned score remains fixed.

* **L2.** Six of 16 assigned steepenings clear the nearest competing three-month mean by just one third of a basis point. If rounded only after taking the daily spread, 7 June 1977, 7 May 1979 and 7 July 2002 would be ties. These three dates were also first alarms. Q06 uses the first two dates and has another such tie on 7 May 2019.
* **Q18.** The current 3m10y input from 7 October 2025 has the same narrow margin. The May–July average exceeded July–September by one third of a basis point. H.15, Treasury and the dated monthly records agree on the flattening and on a reversal on 7 November. The original turn reaches its 450-day limit on 31 December 2026.
* **Earlier Q18.** The 7 October 1996 window covers March through September. Five [Board issues](slope_inputs.csv.gz), including the [October issue](https://www.federalreserve.gov/releases/h15/19961007/), verify May through September by the scheduled date. The [3 December 1996 and 29 August 1997 vintages](spread_documents.csv) both verify all seven months. The latter is the decision date. March and April remain unverified on the original clock.
* **Q04.** Monthly H.15 Baa data end in September 2016. Seven Baa monthly values differ from an average of daily values. One assessment, 7 December 1997, loses its turn on separately averaged daily data. Q04 never used it for a mapped onset.

In the [date ledger](spread_history.csv), `margin_sum_bp` measures the distance between the central three-month sum and the closest competing sum for a strict turn, zero otherwise. Divide by three for the margin in the moving average. The [source replay](spread_history.py) uses `$C09_WORK/yields/h15.zip` from the [yield register](yield_sources.csv), the [FRED inputs](release_inputs.csv.gz) in `release-audit/standard/fred`, the two 2004 files in `ism-audit/pmi-test/2004-09-03` and [Treasury and Board files](slope_inputs.csv.gz) under `curve-state` and `curve-state/board`. Save the [additional Board file](spread_documents.csv) in `old-curve` and the four normalized ALFRED URL-to-CSV responses as JSON dictionaries in `old-curve/issues`. Run `python research/c09/spread_history.py --work "$C09_WORK"`.

### What was visible in the survey and labour data?

**Q03 has the clearest revision problem.** The study assigned 23 downturns in the annual change in US manufacturing hours. Thirteen were present on their scheduled dates. Of the other ten, three had a different downturn within the same lookback. Seven windows lacked any downturn when each assessment used the information available on its own scheduled day. Only one of those ten assigned turns had appeared by the decision date, in June 1998. These are checks on the original inputs. They do not estimate a new hit rate.

| Question and input | Archived assessments with full history | Nonzero original turns reproduced | Assigned dates reproduced / checked | US onset count |
|---|---:|---:|---:|---:|
| Q01 · Annual change in Philadelphia Fed activity | 139 | 27/28 | 6/6 | 29 |
| Q03 · Annual change in factory hours | 674 | 60/101 | 13/23 | 23 |
| Q08 · US business confidence, OECD mirror | 123 | 14/16 | 5/5 | 25 |
| Q11 · Philadelphia Fed activity | 139 | 26/33 | 1/2 | 13 |
| Q13 · Annual change in Philadelphia Fed orders | 77 | 8/8 | 3/3 | 23 |
| Q15 · Real-time Sahm measure | 81 | 10/10 | 2/2 | 25 |

* **Q03.** Among the 674 complete comparisons, 41 frozen turns disappeared and 38 others appeared in the contemporaneous version. The seven windows with no qualifying scheduled turn ended at decisions on 29 April 1994, 31 July 1997, 30 June 1998, 28 February and 29 November 2002, 30 April 2014 and 31 December 2019. For the three windows with another downturn, that print may imply a different onset. The original study used a fixed 35-day lag on the revised series. Independently comparing sums of three annual changes in integer tenths confirmed the 13/23 result.
* **Q11.** The revised activity turn assigned to 7 January 2022 does not appear in the release history available that day or on 29 April 2022, the decision. No other scheduled Philadelphia activity upturn qualified within this window. The July 2023 turn for the September 2023 case agrees. This check concerns one leg. The ISM confirmation has its own clock. Eleven earlier assignments precede the archived Philadelphia series.
* **At the cut.** The dated versions confirm the Philadelphia turns assigned to Q01, Q11 and Q13, including the Q13 orders downturn scheduled on 7 November 2026. Its market filter was off. Q11 remained unknown because the required ISM window was short of reports. The 2020 start of the available new-orders vintages leaves 20 of Q13’s 23 onsets unchecked.
* **Q08.** The OECD US amplitude-adjusted business confidence series in ALFRED serves as a mirror. Differences can reflect series maintenance as well as revisions. Its history stops too early for some windows. A response entirely outside the requested months counts as zero months of coverage. The original OECD series and its three-full-month delay remain in the study.

[All 4,023 assessments](survey_vintages.csv) · [138 historical assignments and three at the cut](survey_uses.csv) · [1,183 dated requests with hashes](survey_inputs.csv.gz) · [Calculation](survey_vintages.py)

The calculation first reproduces the signed discovery file from its own source downloads. For each scheduled date with a vintage, it then uses a single ALFRED snapshot ending at the original reference month. Annual changes use both observations from that snapshot. Q13 rebuilds the entire four-month turning-point rule from January 1970 to preserve alternation and spacing. A second snapshot on the decision date checks the **same** reference month against any intervening revisions. The limit on later observations stays in force. A prior or incomplete record is missing evidence. A zero is a measured neutral sign. These are as-of snapshots under the study’s publication lags. They need not equal the first issue of each component.

To reproduce, keep the two source series from `realtime_sources.csv` in `$C09_WORK/usmacro/`, the FRED factory hours and Sahm files in `$C09_WORK/release-audit/standard/fred/` and the published OECD source in `$C09_WORK/sources/bci.csv`. Store each scheduled or decision CSV in the corresponding directory as a JSON mapping of URL to CSV text with LF endings. Preserve the stamped header and any returned history outside the requested period.

```sh
python research/c09/survey_vintages.py --issues "$SCHEDULED" --decisions "$DECISIONS" --check
```

### When did the missing turns appear?

**Eight of 23 Q03 downturns stayed absent from the scheduled date through the end of the market window.** These eight account for 16.0 of the 35.4 points of US lift. The chart keeps the original weights. It asks when the same historical assessment could be reproduced. It does not rescore the market.

![Q03 release history for every original US case, including the eight cases still missing at the end.](revision_path.svg)

| First appearance from the scheduled assessment onward | Q03 cases | Contribution to full lift, pp |
|---|---:|---:|
| On schedule | 13 | +13.95 |
| Later, by the decision | 1 | +2.90 |
| After the decision, by session 63 | 1 | +2.56 |
| After session 63 | 8 | +16.04 |

* **Q03.** Seven of those eight downturns first appear after the window. The other one, November 2002, shows why the clock matters. The up-to-date history on 6 September showed the downturn. The 4 October issue removed it one day before the scheduled assessment. It returned on 6 June 2003. Among all 23 assignments only four show the same sign on every complete check through the cut. All 23 are present in the final vintage.
* **If the desk saves one reading per month.** Keeping each month's first observation on the Employment Situation calendar reproduces only six of the 23 assignments. Nine of the 23 decision windows contain any qualifying downturn this way, compared with 16 using single complete histories on the scheduled dates. Across the [676 assessments](hours_reports.csv), both methods have 674 complete histories. September and October 2025 arrived after their respective deadlines. On the complete histories, 48 of 101 original nonzero signs agree using separately saved observations, against 60 using the scheduled vintage. A different turn in a window could also change the onset.
* **Q11 and Q01.** The activity upturn assigned to Q11 in January 2022 was absent through the 1 June endpoint. The [11 January 2023 vintage](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GACDFSA066MSFRBPHI&vintage_date=2023-01-11&cosd=2021-06-01&coed=2021-12-01) has no turn. The [12 January vintage](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GACDFSA066MSFRBPHI&vintage_date=2023-01-12&cosd=2021-06-01&coed=2021-12-01) does, 370 days after the scheduled date. The 2023 case agrees throughout. All six covered Q01 assignments agree at the decision and endpoint. The March 2020 case later disappeared on 11 January 2024 and returned on 9 January 2025.

**Method.** The [31 assignments](revision_path.csv) cover all available US cases for these three inputs. Each [dated sign](revision_signs.csv.gz) keeps the reference month fixed. The initial sign uses the earliest complete history checked, including earlier months as then revised. The saved sign instead keeps one early observation per month. The scheduled and decision histories are the originals from the survey check. A blank sign means that a required month had yet to appear. A zero means no turn. The end date is the original terminal session, including the wait for the first session after the decision.

The [additional requests](revision_editions.csv.gz) include 630 histories on employment or Philadelphia release dates, endpoints and the cut. Each of the 62 observed changes was narrowed to consecutive days with 75 additional requests. A further 232 shorter hours histories complete the 702-date payroll calendar. These are daily ALFRED comparisons, with no intraday timestamp. A change that reversed between two equal observations could go undetected. The first complete and last uninterrupted dates refer only to the editions checked.

**Replay.** Use the Employment Situation dates in `$C09_WORK/release-audit/standard/dates/50.txt`. Keep the survey files above in `$C09_WORK/survey-audit/issues` and `$C09_WORK/survey-audit/decision-captures`. Store the additional URL-to-CSV JSON dictionaries under `$C09_WORK/hours-revisions/`. Use `initial/issues` for role `initial`, `refine/issues` for `trace` and `issues` for the rest. Run `python research/c09/revision_path.py --check`. The chart alone uses only the public case contributions and signed records.

### What changes when reports are saved separately?

**Q13 depends on the treatment of revisions.** Both ALFRED histories available on 7 November and 16 December 2026 support the assigned downturn in the annual change in Philadelphia Fed new orders. A record built from one early observation per month has no qualifying downturn on any of the eight assessments in the window. The market filter already held Q13 off on 16 December. This distinction matters if SPX finishes the month above its 200-session average.

| Reference month | Scheduled assessment | Complete history on 7 Nov and 16 Dec | Separate monthly reports |
|---|---|---|---|
| Jun 2025 | 7 Jul 2025 | Down | Down |
| Sep 2025 | 7 Oct 2025 | No candidate | Up candidate too soon after June |
| Oct 2025 | 7 Nov 2025 | Up | No candidate |
| Jul 2026 | 7 Aug 2026 | Up candidate repeats the last direction | Up |
| Oct 2026 | 7 Nov 2026 | Down | Down candidate too soon after July |

The required gap between opposite turns is four months. A one-month shift in the 2025 candidate changes which later turn the rule can accept. The same-date histories also agree with the full vintage at each scheduled assessment in this table. The distinction concerns the construction of the history. It does not show that the November turn was unavailable at the time.

* **Coverage.** For each month we looked up the Philadelphia Fed release in the Forex Factory calendar, then took that month's observation in ALFRED. For orders the first query starts on 23 July 2020, a week after the calendar date. In November 2022 the two series first appeared in the checked archive on the 27th, ten days after the calendar date. The May 2015 activity observation remained missing through 7 June. We left that gap open. All 139 available activity reports agree with Forex Factory. All 73 overlapping orders reports agree with the dated Investing calendar. These are early archived readings. Corrections before archival remain possible.
* **Missing history.** For the orders rule we considered every admissible prior state for each incomplete history. Remember the direction and age of the latest accepted turn and the age of the preceding opposite turn. Ages of 15 or more are equivalent under the 15-month minimum cycle. This leaves 141 starting states including no prior turn. All paths from the 77 monthly orders observations and, separately, from the 143 calendar observations converge by the April 2026 reference month. The July and October decisions therefore do not depend on the missing prefix. Two additional replays use the full history from January 1970 in the November and December vintages.
* **Earlier warnings.** The Forex Factory series has no qualifying activity upturn in the five scheduled assessments behind Q11 in January 2008 or April 2022, or in the annual-change window behind Q01 in December 2011. The latter two findings also appear in the second calendar. ALFRED covers the April 2022 case and agrees. The dated orders calendar lacks the assigned September 2017 Q13 turn, but an earlier assessment in that window depends on prior history. These comparisons concern inputs at the original dates only. They leave the release classifications, rankings and grades intact.

| Input and source | Covered assessments | Unique sign agrees with original | Sign uncertain from missing prefix | Assigned US signs agreeing / covered |
|---|---:|---:|---:|---:|
| Q01 · Activity change, Forex Factory | 221 | 206 | 0 | 7/8 |
| Q11 · Activity, Forex Factory | 233 | 206 | 0 | 3/5 |
| Q13 · Orders change, Investing | 121 | 104 | 14 | 3/5, one uncertain |
| Q13 · Orders change, saved ALFRED observations | 55 | 49 | 3 | 2/2 |
| Q08 · US business confidence, OECD version 4.0 | 643 | 643 | 0 | 23/23 |

Both calendars use New York dates and omit placeholder times. The two activity calendars agree on dates throughout their 222-month overlap. They disagree on one value in March 2008, with no change in the overlapping signs. For Q08 all 889 monthly readings through January 2024 differ between the archived and current OECD versions but the turn dates agree. This checks stability across versions only. It provides no additional release dates and cannot verify the two latest assignments.

[Scheduled signs](survey_history.csv.gz) · [274 ALFRED requests and OECD version 4.0](survey_reports.csv.gz) · [Original calendars](realtime_sources.csv) · [Method](survey_history.py)

`candidate` precedes the alternation and spacing checks for Q13. `possible` lists the accepted signs across prior states, separated by a vertical bar. `states_after` counts distinct states remaining after the assessment. `last_report` dates the final input where available. Rows from the two full histories show January 2024 through October 2026, with the earlier prefix retained in the calculation. The `asof_sign` column is always the original check at the historical scheduled date. Calendar and earlier version rows need no market inputs.

Use the existing survey directories above and the pinned calendar files in `$C09_WORK/usmacro`. Keep the extra ALFRED responses as JSON objects mapping URL to LF-terminated CSV under `$MONTHLY`, separate from the earlier queries. Save the earlier OECD response as `$OLD_BCI`.

```sh
python research/c09/survey_history.py --monthly "$MONTHLY" --issues "$SCHEDULED" --decisions "$DECISIONS" --oecd "$OLD_BCI" --check
```

### Could the Sahm input have been calculated?

**The unemployment data support all 25 Q15 assignments, including the 31 July 1998 miss.** The indicator's own vintage archive covers just two of them. For the other 23, the historical calculation uses data available by the relevant release, without evidence that anyone used this particular measure then. They retain their original publication flags.

The [input reconstruction](sahm_inputs.py) follows the [source definition](https://fred.stlouisfed.org/series/SAHMREALTIME). On each scheduled payroll date take unemployment in the latest three reference months and compare the average with the lowest of the preceding 12 three-month averages in that same issue. Compute the difference before rounding to two decimals. Build the seven-month turn from successive real-time readings, with the direction sign reversed as in C08. This avoids using a later annual revision to fill a prior decision.

* [683 monthly UNRATE snapshots](sahm_history.csv.gz) cover January 1970 through November 2026. The complete 15-month windows reproduce 663 of 669 input readings exactly. Five differences concern December in 1970, 1972, 1976, 1977 and 1981. The sixth concerns March 2021. The direct published series agrees with its scheduled vintage in all 81 available checks, including March 2021.
* None of the six differences changes a turn sign. All 663 checkable assessments from the 1970 start agree, as do 591 from the 1976 restart. Every input in each assigned seven-month window agrees exactly. The July 1998 case uses the 5 June publication for May. Its [separate curve timing issue](#daily-curve-availability) remains.
* October 2025 is missing. The 14 affected unemployment histories through the cut remain incomplete. This prevents the component check of the final seven assessments on each clock. The dated indicator series remains the study input.

Use the original payroll and indicator files in `$C09_WORK/release-audit/standard` and the dated indicator files in `$C09_WORK/survey-audit/issues`. Store the listed unemployment issues as URL-to-CSV JSON dictionaries with LF line endings. Run `python research/c09/sahm_inputs.py --work "$C09_WORK" --issues "$UNEMPLOYMENT" --check`. The script verifies the input hashes and compares the decoded output, including each normalized response digest.

### The seven unknown readings

**The three claims cases are missing a comparison base, despite recent releases.** The [input calendar](cut_coverage.csv) reconstructs 52 assessments on each starting clock from July 2025. It uses the first weekly reports and the original dated subindex and Sahm records. Only dates and availability are used. The [snapshot](odds_now.csv) retains a blank switch for every unknown.

* **Q02, Q05 and Q14.** A month needs three weekly records and its last reference week must be within seven days of month-end. In September 2025 initial claims had three but the last ended on the 20th. Continuing claims had two. Neither series has October coverage in the first-print archive. Missing those two months breaks seven-month windows through April 2026. The same months are also the year-ago bases for September and October 2026. The November 2026 observations became available on 3 and 10 December respectively, but neither completes the growth path.
* **What a repair would require.** Without filling those historical gaps, seven consecutive monthly growth readings can next run from November 2026 through May 2027 at the earliest. The old assessments expire before that window can mature. Even assuming complete data thereafter, the seventh new assessment would need the November 2027 reference month, a publication after month-end and a 30-day wait. That sets a lower bound of 31 December 2027 for full coverage under the frozen 30–270 day rule. This calculation assumes no future sign or state.
* **Q07, Q11 and Q20.** The manufacturing employment and orders records end in September 2026 with an 8 October availability date. At 69 days old the latest assessments breach the 62-day freshness limit. Other subindices cannot substitute. Q11 also has only four of the required five orders assessments.
* **Q15.** The October 2025 Sahm gap leaves the first complete new seven-month reading in May 2026. At the cut, six published assessments qualify. The 4 December observation is inside the 30-day exclusion period through 2 January 2027. Passing the coverage floor alone cannot supply a required turn.

Run `python -I research/c09/cut_coverage.py --check` to check the public dates, or add `--work "$C09_WORK"` to compare with the original pinned captures as well. The check does not apply any post-cut releases.

### How much of the ISM history can be checked?

**Only six of the 22 assigned L1 turns have a second calendar covering all seven prints.** The Forex Factory archive sign agrees in all six. Its last issue falls 0, 2, 10, 31, 31 or 33 days before the C08 date. Two comparisons concern the historical proxy and four concern the dated portion of C08. Archived actuals can incorporate corrections. Only four assignments retain the original first-print quality flag.

An older St Louis Fed export bundled with Gretl supplies an additional check on values. It ends in January 2014 and gives no issue dates. It agrees on 17 of 18 assigned L1 turns covered. The exception is the November 2010 reference month, scheduled by C08 on 1 January 2011. The calendar mirror agrees with C08 and carries a 1 December 2010 date. Of 12 first alarms with calendar coverage, one differs in sign, the alarm dated 1 March 2012. These comparisons concern the assigned reference month alone. They neither redetermine the first fire nor rescore an event.

| Input | Scheduled assessments | Sign agrees with older export / covered | Sign agrees with fully dated calendar / covered |
|---|---:|---:|---:|
| L1 · Manufacturing PMI | 939 | 780/787 | 226/232 |
| Employment | 588 | 446/450 | 135/135 |
| Prices paid | 608 | 454/454 | 234/234 |
| New orders | 604 | 448/454 | 134/134 |

The counts include neutral assessments. Agreement on the subindices partly reflects shared inputs. The same calendar files supplied parts of the original history, so agreement checks extraction and timing there. The older export disagrees with both constituent turns in the 31 July 2012 Q07 case and the employment turn in the 31 August 2011 Q20 case. The precise first prints cannot be resolved from these snapshots.

Among the 24 Q07 decisions, **six** have all seven dates on both ISM legs in the calendar mirror. Two have all seven months on both legs in the original report captures. For the ISM component of Q06, Q11, Q16 and Q20 respectively, fully dated calendar coverage is 13/25, 2/13, 17/22 and 5/17. The source flags deliberately retain the earlier publication uncertainty.

[Every assessment](ism_timing.csv) · [Calculation](ism_timing.py) · [Fed export and index hashes](ism_inputs.csv) · [Report and calendar hashes](realtime_sources.csv)

The official ISM and newswire sites were outside the allowed list. Use the archived captures and calendars in `$C09_WORK/usmacro`, both original panel files in `$C09_WORK/inputs` and the pinned C08 checkout. Download the two files in `ism_inputs.csv` to `$HISTORICAL`. The calculation checks each file against its SHA-256 and uses the Fed index offsets to select just the four survey series. The two calendar mirrors agree on all 171 overlapping dated PMI records and 170 prices paid records. For orders and employment the Investing archive can contain backfilled dates with dummy times. These contribute to value checks only. Printed dates are in New York time.

```sh
python research/c09/ism_timing.py --historical "$HISTORICAL" --check
```

### The 2001-07 PMI history

**The September 2001 signal depends on which vintage of manufacturing history you read.** All seven usable St Louis Fed exports archived in 2004–07 place the upturn in May's assessment, two reference months earlier than the July assessment used by C08. The ECB's replication of Bernanke, Boivin and Eliasz ends in August 2001 and also gives May. Applying the unchanged C08 publication convention puts those assessments on 1 July and 1 September respectively. Both dates lie inside the lookback for the December 2001 IP trough. Neither date identifies when the survey first reached the market.

| C08 scheduled upturn | Days to assigned IP trough | Same assessment up in pre-2008 exports | Same assessment up in 2008 exports | Earlier weighting on the 2014 components, allowing rounding |
|---|---:|---:|---:|---|
| 1 Sep 2001 | 121 | 0/7 | 2/2 | Neutral |
| 1 Aug 2003 | 30 | 5/7 | 2/2 | Neutral or up |
| 1 Oct 2005 | 60 | 6/6 | 2/2 | Up |
| 1 May 2007 | 91 | 1/1 | 2/2 | Up |

The September and November 2005 archives shift the August 2003 signal to the next assessment. That puts it after the 31 August IP trough. All nine archives still show [the first alarm](alarm_dates.csv) on the March 2003 schedule, 183 days before the trough. The two other assigned turns in this period agree wherever covered. The counts measure vintage coverage. Repeated copies share the same data lineage. We preserved the four assignments, the episode counts and the first-print exclusions.

**A change in component weights helps explain the break.** The September 2007 and June 2008 exports agree in all 636 months before 2001. They differ in **78 of the next 79** overlapping months. The Fed's November 2002 and May 2003 Greenbook supplements describe unequal weights. The August 2008 supplement describes equal weights. The historical series provider dates the change to January 2008 and gives prior weights of 30%, 25%, 20%, 15% and 10% for orders, production, employment, supplier deliveries and inventories in that order. The detailed schedule comes from this secondary account. The archived calculations give an independent consistency check.

* In the 2014 export, 629 of 636 monthly headlines through December 2000 are consistent with the prior weights and 21 with equal weights. All 84 in 2001–07 fit equal weights and none fit the prior weights. All 720 headlines match C08. The ECB file has the opposite pattern for January–August 2001, with all eight matching the prior weights alone.
* Each component and headline can round by half a tenth. For each possible rounded monthly headline within one tenth of the reconstructed composite, retain the same reading in each overlapping three-month average. Enumerate the feasible seven-month paths, including ties. With the earlier weights, the May upturn and the absence of a July upturn hold throughout this range on both component panels. Seasonal revisions, including differences in component adjustment, can also change the timing. Neither panel recovers the original seven releases.

[Monthly signs and rounding bounds](pmi_formula.csv) · [Archive and method references with hashes and page numbers](pmi_documents.csv) · [Calculation](pmi_formula.py)

The `fed_YYYYMM` columns name the archived Git snapshots. `bbe` uses the ECB workbook. Signs are +1 for a turn up, −1 for down, 0 for neither and blank for missing. The `*_fits` flags refer to the last month. The `*_signs` sets apply a single formula to all seven inputs, even across January 2001. `same_0709_0806` compares the September 2007 and June 2008 headlines. The February 2006 index overstates its data file by 242 rows, so both files are pinned and excluded. As above, the original ISM site was outside the allowlist. Save the mirrors from `pmi_documents.csv` under the listed paths in the same folder as the two files in `ism_inputs.csv`.

```sh
python research/c09/pmi_formula.py --historical "$HISTORICAL" --check
```

### What the Fed plotted

**Two older PMI histories put the upturn one month earlier in 1985 and two earlier in 2001.** On the C08 schedule that moves the first case from 1 March to 1 February, 241 days before the IP trough. The second moves from 1 September to 1 July, 183 days before the trough. Both still fall in the original window. The figures come from the [November 2002](https://www.federalreserve.gov/monetarypolicy/files/FOMC20021106gbsup20021101.pdf#page=21) and [May 2003](https://www.federalreserve.gov/monetarypolicy/files/FOMC20030506gbsup20030502.pdf#page=17) Greenbook supplements. They show histories as staff plotted them later. They cannot verify contemporaneous release dates.

| History | L1 assigned upturn on same schedule | L1 first alarm on same schedule | Main difference |
|---|---:|---:|---|
| ECB replication workbook | 10/11 | 24/26 | 1997 and 2001 first alarms |
| November 2002 charts | 3/5 | 9/12 | 1985, 1997 and 2001 first alarms |
| May 2003 charts | 3/5 | 10/13 | 1985, 2001 and 2003 first alarms |
| [August 2008 charts](https://www.federalreserve.gov/monetarypolicy/files/FOMC20080805gbsup20080801.pdf#page=15) | 3/3 | 4/4 | All covered headline assignments agree |

Each denominator counts original assessments covered by that history. The same event can appear in several rows. For the first alarm scheduled on 1 March 2003, the May 2003 figure places the upturn in the preceding assessment. The August 2008 figure and the nine 2004–08 exports agree with C08. These are checks on the assigned months only. No episode or alarm was reselected.

* The August 2008 chart puts Q11's new-orders downturn on the October 2007 schedule, a month earlier but still in range. For Q16 the November 2002 prices-paid chart supports both the July 2000 and May 2001 assessments. The May 2003 chart shows neither downturn on the assigned date. It still shows an earlier one in the first window. The second window has no downturn in that chart. The May 2003 chart explicitly labels prices paid as unadjusted. The earlier figure has a general seasonal-adjustment heading. Comparability of these two histories is uncertain.
* The [chart index](pmi_charts.csv) gives the PDF page, series, plotted range, omissions and correlation with the 2014 archive. Read the original vector coordinates with pypdf and compare them with Poppler's SVG paths. All 1,635 vertices retained by both parsers agree on month and relative height within the plotting grid. Poppler omits one of 1,636 points. A missing PDF vertex anywhere in a seven-month assessment gives `gap`. No interpolation.
* The turn test compares three-month means, so the chart's vertical offset and positive scale cancel. Cancel shared months before bounding each difference. Allow one plotting increment (0.24 PDF points) either way per remaining ordinate. If the sign is ambiguous, report `unclear`. There are 1,293 comparisons across four series and three documents. Of those, 46 cross gaps and 41 are ambiguous. The sign agrees on 1,168 of 1,206 resolved comparisons, including neutral assessments.
* [The signs](pmi_chart_signs.csv) use the same date keys and convention as the formula table. `bbe` extends the headline check back through the available ECB workbook. Blanks mean no comparison. The [calculation](pmi_charts.py) needs the same folder as the formula check, pypdf and `pdftocairo`. The documents and their hashes are in the [existing inventory](pmi_documents.csv).

```sh
python research/c09/pmi_charts.py --historical "$HISTORICAL" --check
```

### When the PMI could have arrived

**The March 1999 miss sits on a publication boundary.** C08 dates the February PMI upturn to 1 April, one day after the 31 March IP trough. The first US session of March was the 1st, exactly 30 days beforehand. The [2–3 March MPC minutes](https://www.bankofengland.co.uk/-/media/boe/files/minutes/1900-2000/1999/minutes-march-1999.pdf#page=15) confirm the February rise was known at that meeting. The annex includes updates since the 26 February briefing. Two later plots, [August 2000](https://www.bankofengland.co.uk/-/media/boe/files/quarterly-bulletin/2000/the-international-environment-qb-2000-q3.pdf#page=3) and [February 2001](https://www.bankofengland.co.uk/-/media/boe/files/inflation-report/2001/february-2001.pdf#page=24), reproduce the seven-month upturn. None of these sources proves that the full path was available on 1 March. The miss stands.

* **How late was the proxy?** [Huang, Table 2 and note 2](https://www.federalreserve.gov/econresdata/feds/2015/files/2015097pap.pdf#page=34) reports a first-business-day schedule with exceptions, January 1993 through January 2015. Using the first S&P session of the following month as an approximation, C08 dates the seven assigned turns in that period 29–31 days later, median 31. Across the 15 first alarms the difference is 26–31 days, median 30. These are scheduling gaps. No price or event is measured again.
* **Check against dated observations.** The [timeline](pmi_timeline.csv) shows all 97 overlapping Forex Factory dates coincide with the first session. Of the 143 later dates, nine come later, each in January from 2018 through 2026. The calendar dates only the last release. It cannot verify a turn unless all seven required reports can be checked. June and November 2020 share their C08 capture date with the next reference month. Both appear with a blank direction and `retained=0`, preserving the one-update convention.
* **What the earlier histories change.** The August 1997 and November 1998 plots show no June 1997 upturn, the reference used for the 1 August 1997 first alarm. The [February 2002 chart](https://www.bankofengland.co.uk/-/media/boe/files/inflation-report/2002/february-2002.pdf#page=23) puts the 2001 upturn in the May assessment, two months earlier than C08. The May–August 2001 MPC minutes cover only five consecutive readings from March through July. The last four monthly changes alternate up, down, up and down. Those single-month directions are separate from the seven-month call.
* **How to read the plots.** The [six chart records](pmi_uk_charts.csv) cover 680 plotted months including repeat histories. Use the labelled axis, count the monthly steps between adjacent vertices and leave skipped months blank. The August 2000 article mentions June, but its 65 monthly chart points run from the January 1995 tick through May 2000. All six histories correlate above .98 with the dated 2014 export. Two PDF readers place every retained point within .003 PDF points of each other. Allow a full PDF point either way per unshared ordinate. Of 662 assessments, 112 lack a vertex, 163 are unresolved and 379 of the 387 resolved signs agree with C08. These comparisons include neutral months and overlapping charts.

For the [replay](pmi_calendar.py), save the [twelve PDFs](pmi_issue_files.csv) by the listed file names in `$C09_WORK/pmi-issues`. Keep the same Gretl export in `$C09_WORK/ism-audit` and the original release inputs in `inputs` and `usmacro` beneath that work directory. Use pypdf and Poppler.

```sh
python research/c09/pmi_calendar.py --work "$C09_WORK" --check
```

### Two archives of initial monthly industrial production growth

**All 13 L3 releases assigned to a dollar peak agree on their date and sign.** So do all 32 of the 61 first alarms with a complete first-print history. The other 29 predate the common history. The archives also agree on all 23 Q10 and 22 Q12 historical assignments and both of their 16 December readings. This checks the input to those cases. The matching dates and forward results stay fixed.

[Section III of the Board's revision guide](https://www.federalreserve.gov/Releases/g17/revhist.htm) calculates the initial monthly change with the current initial observation and the preceding month's first revision. The [check](ip_vintages.py) divides the same two months on the **first ALFRED issue containing the new observation**. It chains twelve monthly ratios from twelve reference months, retaining the double release on 23 December 2025. Only the last usable assessment per day enters the ledger. This is separate from A3's annual rate, which takes both endpoints twelve months apart from a single issue.

* [Monthly inputs](ip_months.csv) span February 1972 to November 2026. In 488/658 comparisons the two inputs agree exactly. In 638/658, growth agrees to a tenth of a percentage point. The Board archive has one decimal of source precision before 1992 and four thereafter. Allowing half the final digit on each input, the ratio ranges intersect in 656 cases. October 1994 and October 1995 remain about 0.098 pp apart. These ranges describe rounding alone. The only date difference is the November 1985 observation, dated 13 December by the Board and 14 December by ALFRED.
* [Signed assessments](ip_signs.csv) agree for 639/640 published L3 and Q12 readings and 604/606 Q10 readings. On 15 March and 16 May 1994 the ALFRED chain gave a downward and an upward crossing respectively for Q10. On 17 October 1995 it gave an upturn for L3 and Q12. The original readings were all neutral. The two October **reference months** with non-intersecting rounding intervals are distinct from those three **release dates**.
* Both archives report the same underlying economic series. Agreement supports timing and transcription. It adds no independent observations to the evidence on the market response.

[Input hashes](realtime_sources.csv) include the Board calendar and revision file, the two delayed-release notices and the 1,227 ALFRED issue tables. The explanatory Board page had SHA-256 `3aa10cbc971dda1a426505b60e6eb84ca79e730d0ca4ee40e3973c7714b33ff4` when read. With the pinned C08 files and US macro source captures, verify the result with

```sh
python research/c09/ip_vintages.py --check
```

### When the US policy state changed

**All nine month-end rate changes were announced by 14:15 New York time.** The 17 onsets on those days include five where the change moved the Fed from pause to hiking or cutting. Two were on 30 June 1999 and three on 31 July 2019. The other month-end change of phase, 30 June 2004, had no mapped onset. Published policy at the decision close and the previous day's matching phase have different roles.

* The [93 dated statements](fed_statements.csv) cover the first public move on 4 February 1994 through 9 December 2026. Every notice date agrees with C08. The [historical](https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm) and [recent](https://www.federalreserve.gov/monetarypolicy/openmarket.htm) Board tables give the same direction and implementation date in every case. Implementation was the same day for 60 and the next day for 33. The 16 December 2008 statement established a range. Its sign comes from the Board table. The earlier 208 retrospective estimates supply no US policy phase.
* Thirty-three notices give a time. For additional timing evidence, [Table A1 in Gürkaynak, Sack and Swanson](https://www.federalreserve.gov/pubs/feds/2004/200466/200466pap.pdf) covers 33 decisions and the [Jarociński and Karadi release calendar](https://github.com/marekjarocinski/jkshocks_update_fed/tree/f788aef7d573f87f28b70ffc3763e73c4886a53f) covers 91. The latter supplies the date and time of rate decisions alone. It excludes a separate correction to the 3 May 2005 statement. The public academic calendar is the permitted mirror for the authors' underlying timestamp sources. [Both hashes](fed_inputs.csv) identify the versions.
* Of 64 notices with two time sources, four differ by one or two minutes. These are 3 January, 18 April and 11 December 2001 and 6 November 2002. None was a monthly decision close. The 17:00 notice on 15 March 2020 was on a Sunday. The latest move in the sample was announced on 9 December 2026 at 14:00, before implementation the following day.
* The [calendar replay](fed_timing.py) takes the last announced direction, switching to pause at the six-calendar-month anniversary unless a new decision intervenes. It matches all 3,882 monthly indicators across the two discovery starts. Of 486 mapped US onsets, 116 are hiking, 90 cutting and 123 paused. The other 157 predate observable Fed policy under this definition.

For a fresh audit use the C08 ledger under `$C09_WORK/research/c08`. In `$FED`, put each notice under its ISO publication date plus `.html`, the two Board tables in `older.html` and `board.html`, and the two time sources under the names in `fed_inputs.csv`. The statement links use the final HTTPS destinations. Board pages include dynamic navigation, so raw-page hash changes require checking the body. The calculation uses `pdftotext -layout` for the paper.

```sh
python research/c09/fed_timing.py --work "$C09_WORK" --source "$FED" --check
```

### Checking US market states and endpoints

The same endpoint direction can hide a material difference in the move. For the 22 Q12 Nasdaq episodes the **mean absolute difference of 0.055 percentage points** is smaller than the +0.141% raw mean. Even moving every discrepancy against that mean leaves it positive. Its unusual combination of many declines and a positive mean survives this source check. Some individual magnitudes are less secure.

[Source inventory and hashes](market_inputs.csv) · [Daily overlap](market_overlap.csv) · [All dates](state_review.csv) · [Terminal comparisons](endpoint_audit.csv) · [US uses](endpoint_uses.csv)

The [replay](market_checks.py) verifies the original staging hash before rebuilding the archived states with a separate implementation. The comparison uses FRED's published series on their own calendars for states and **the original dates** for forward signs. FRED often distributes the same underlying source. Agreement checks the data path and calendars. It provides no further trials or independent market evidence. The two rate series start here in 1976. The other inputs start in 1970 or later. No early US or foreign validation history enters this comparison.

| Reading | Same / comparable decisions | Limit |
|---|---:|---|
| SPX above 200 closes | 111 / 111 | FRED's SP500 begins in December 2016 in this capture |
| SPX at least 10% off its running high | 120 / 120 | Requires the recorded peak to fall within the comparison history |
| High SPX realised volatility | 108 / 108 | Sample standard deviation of 20 log returns, compared with the preceding 252 rolling readings |
| Nasdaq 100 above 200 closes | 482 / 483 | On 28 February 2003 the secondary history says above. The only mapped onset that day is Q01, which uses SPX trend |
| High VIX | 429 / 431 | Two rolling calendars disagree. The 16 December cut is beyond the secondary archive |
| Positive US 2s10s | 607 / 607 | Same chosen close and same modelled availability on the two final histories |

These totals include the partial date where available. Both sources show the same SPX trend, drawdown, realised volatility, Nasdaq trend and curve state on 16 December. VIXCLS stops on 14 December, DGS2 and DGS10 on 15 December. The rate check applies the unchanged 14-calendar-day information lag through 1989 and one day thereafter, with availability dates kept in order. Agreement of latest histories alone cannot establish that a given day's quote was public on schedule.

**Backfilled VIX.** The [Cboe methodology, section 5, page 8](https://cdn.cboe.com/resources/indices/governance/Volatility_Index_Methodology_Cboe_Volatility_Index.pdf) distinguishes the January 1990 history from the 22 September 2003 launch of the SPX-based index. At 132 of 486 US onsets the entire window predates launch (26 high, 106 low). Another six low labels include prelaunch readings in the threshold. Of the 225 wholly postlaunch labels, 46 are high. The remaining 123 onsets have no label. Onsets count repeated questions on one date separately. The first wholly postlaunch month-end is September 2004.

* FRED gives high on 31 October 1995 and 30 September 2024 where the original gives low. Its 253 observations include one and seven additional dates respectively, displacing older observations. The latter window adds 23 November 2023, 15 January, 19 February, 27 May, 19 June, 4 July and 2 September 2024. This affects five onset labels on that date. The 1995 date has no mapped onset.
* Sampling FRED on the exact original 253 dates resolves both differences. All 398 windows with complete coverage on those dates agree. A missing quote leaves the comparison empty. A change in a non-onset date can still affect controls. The sealed classifications remain intact.
* The Cboe daily export redirects to a host outside the permitted list. The permitted substitute is the hashed VIXCLS history. The [FRED Russell notice](https://fred.stlouisfed.org/series/RU2000PR) explains why the series is unavailable. A broad dollar measure would change the DXY definition. Neither Russell nor DXY receives a like-for-like comparison here.

**Endpoint audit.** Of 7,148 measured US date and horizon pairs for SPX, Nasdaq 100 and the two Treasury tenors at 21, 63 and 126 sessions, the second source has both closes for 5,450. Signs agree for 5,448. Both differences are 21-session Nasdaq observations, 30 November 1994 and 31 January 2003. Neither was a selected onset. All 117 Nasdaq and 25 of 137 SPX uses with both endpoints match in direction. Nine Nasdaq uses differ in size by over 0.10 percentage points, three by over 0.50. The largest gap is 1.634 points on Q08, 30 June 2003. Intervening paths and unobserved endpoints receive no assurance from this check.

The 42 FRED captures in `$MARKETS` use the listed observation ranges. They are public CSV text as returned by the permitted reader, with LF line endings including one final LF. For a replay place them under the filenames in the inventory alongside the original methodology PDF. The independent staging input is `$C09_WORK/inputs/cash.csv`. The script uses `pdftotext` on page 8 and verifies the output bytes with `--check`.

```sh
python research/c09/market_checks.py --work "$C09_WORK" --source "$MARKETS" --check
```

### How much do the paths depend on the price source?

**All 486 US onsets have at least one public comparison covering every close. All terminal signs agree.** This additional check uses 29,130 observations including entries and repeated dates. It keeps the original sessions and checks each complete comparison archive separately. No missing dates are filled or combined across sources. The 709 complete comparisons include overlapping requests for the same path. Several files appear to carry the same vendor history. Agreement verifies the recorded moves, without adding independent observations.

| Market | Onsets | Complete comparisons | Largest terminal move gap, pp | Largest favourable gap, pp | Largest adverse gap, pp |
|---|---:|---:|---:|---:|---:|
| DXY | 158 | 265 | 0.333 | 0.058 | 0.256 |
| NDX | 117 | 210 | 1.634 | 1.190 | 0.753 |
| RUT | 74 | 93 | 0.000 | 0.000 | 0.000 |
| SPX | 137 | 141 | <0.001 | <0.001 | <0.001 |

Twelve cases show a terminal move difference above 0.10 pp in at least one file. Three are among the 105 misses. The largest miss discrepancy is 0.368 pp on Q15 in September 2004. RUT matches exactly on these dates. The two RUT files appear to be copies of the same price history. The long DXY archive alone covers 151 cases. There is no independent verification of its fixing time relative to the equity close.

The **first favourable close** differs on three NDX hits. All three have a second archived copy agreeing with the original. FRED's NASDAQ100 series is the differing source. The data do not identify which timestamp or observation convention drove these differences.

| Decision | Question | Original first favourable close | FRED | Sessions after entry |
|---|---|---|---|---:|
| 31 July 1989 | Q12 down | 18 December 1989 | 2 August 1989 | 97 vs 1 |
| 31 December 2003 | Q15 down | 4 February 2004 | 23 February 2004 | 22 vs 34 |
| 28 May 2004 | Q08 up | 7 June 2004 | 2 June 2004 | 4 vs 1 |

On Q12 the FRED entry is 67.9 bp above the original. The day after entry was almost flat in the original archive and lower in FRED. Using FRED for the same 14 Q12 hits changes the median time from decision to first decline from 3.5 to 3 days and the upper quartile from 14.75 to 5. From the qualifying publication the median moves from 81.5 to 80.5 days. For Q08 the upper quartile from decision changes from eight days to six. The Q08 and Q15 medians do not move. These are checks of reported timing on fixed dates. The original [map](odds_map.md#typical-moves-timing-and-cost-of-a-miss) retains the original source and comparison calendar.

The Cboe historical price request redirected to an off-list host. This check uses the [hashed FRED files](market_inputs.csv) and [seven public GitHub mirrors](path_files.csv). In [the comparison table](path_checks.csv.gz) `sign` is the raw direction of the index, `session` counts closes after entry and `entry_gap_bp` is 10,000 times the alternate entry divided by the original entry less one. The three absolute gaps compare the changes measured from each file's own entry. Store the raw GitHub files under the listed names in `$C09_WORK/market-mirrors/bytes`, the existing FRED observations in `$C09_WORK/state-audit` and the original hash-checked cash and FX files in `$C09_WORK/inputs`. Run `python -I research/c09/path_check.py --work "$C09_WORK"`.

### What happened before a miss?

**An early move in the right direction was common even on misses.** In 89 of 105 US misses, at least one close favoured the indicated side. Only 15 of those 105 paths spent more than half their sessions there, against 302 of 381 terminal hits. Nine misses reversed on the final session. Q09's November 2000 miss and Q04's December 1994 miss reversed on Fed announcement dates. The observations establish timing only.

| Q09 decision | Closes below entry out of 21 | Last below | First close back at or above entry after that | End move | Events during the window |
|---|---:|---|---|---:|---|
| 30 Nov 1971 | 0 | — | — | +6.97% | SPX back above its 200-session mean by 31 December |
| 31 Mar 1980 | 7 | 21 Apr | 22 Apr | +3.21% | SPX still below its mean at April month-end, US 2y yield down over the window |
| 30 Nov 2000 | 7 | 2 Jan 2001 | 3 Jan 2001 | +2.46% | [Fed cut](https://www.federalreserve.gov/boarddocs/press/general/2001/20010103/) on the final day |
| 28 May 2004 | 1 | 3 Jun | 4 Jun | +0.69% | [Fed hike](https://www.federalreserve.gov/boarddocs/pressreleases/monetary2004/20040630/default.htm) on 30 June came well after the reversal |
| 31 May 2023 | 0 | — | — | +5.56% | SPX remained above its mean at June month-end and the US 2y yield rose |

* Each US path uses the original session grid and counts strictly favourable closes after entry. A flat close misses. `best_date` takes the first occurrence of the best strictly favourable close. `last` takes the last favourable close and `reversal` the session immediately after it if one remains. A return to flat qualifies as a reversal. The `other_` columns use the comparison archive.
* **All 709 complete comparisons agree on the last favourable date, final reversal date and whether a majority of closes favoured the specified direction.** Counts differ in at least one archive on 16 paths including four misses. The only disagreement on best date concerns Q06 in September 2013. The DXY archives place it on 24 October against 25 October in the study. All five Q09 miss counts and dates agree.
* The last seven [miss ledger](failure_paths.csv) fields apply to the 105 US cases. The [monthly trend](state_review.csv) first differs from the initial classification on a subsequent month-end in 23 cases. The [Fed ledger](fed_statements.csv) records at least one change in 33. Both use dates strictly after entry and through the final session. The latter begins on 4 February 1994. Blank fields before that date mean missing policy coverage. These are retrospective descriptions and never enter a condition, ranking or grade.

### Reading the Fed accounts

**The [105 US misses](odds_map.md#misses) cover 99 distinct windows.** Six pairs cover the same dates and share an explanation. For example, Q12 and Q15 both caught the initial selloff after July 1998. The Fed [reported](https://www.federalreserve.gov/fomc/minutes/19981117.htm) a sharp recovery after mid-October as credit markets reopened. For the Q02 and Q05 dollar misses in June 1989, officials [saw no clear catalyst](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19890706.pdf) for the reversal.

* The [ledger](failure_context.csv) links each US decision, entry, end and market to one passage from 18 Records of Policy Actions and 71 sets of FOMC minutes. Each note describes a development during or overlapping the interval, selected retrospectively. The accounts often discuss a broader stock or currency basket over a different period. These are possible explanations. A narrative selected after a miss cannot establish what caused it or how often the same news occurred on hits.
* `archive_date` is the date in the Fed filename, which can refer to the start or end of a meeting. It is **not a publication date**. In 30 rows it falls after the final close, by at most 30 calendar days. None of the accounts enters the estimates, classifications, timing checks or grades. Outside US discovery, the [path ledger](failure_paths.csv) gives dated regime and market evidence only.
* `sha256` covers the original response body. `locator` is a short unique passage in the document, with spaces normalised and soft hyphens removed. To verify the passages, save each distinct URL under its original filename in `$ACCOUNTS`. The [checker](context_check.py) uses Poppler's `pdftotext -layout` for PDFs and visible text with scripts, styles and tags removed for HTML. A changed page, including a change to navigation, requires a fresh comparison.

```sh
python -I research/c09/context_check.py "$ACCOUNTS"
```

### Daily curve availability

**Q12 and Q15 share two timing risks.** The 31 July 1998 case accounts for the same large rally in both questions. The 31 January 2006 case relies on the curve having switched sign from the previous decision. Neither episode has documentation of both scheduled closes on time in the dated sources below. These are checks on the daily state, separate from L2's monthly turn.

| Daily 2s10s condition | US onsets | Exact dated support at onset | Both that month and previous month |
|---|---:|---:|---:|
| Q12 | 22 | 8 | 6 |
| Q15 | 25 | 9 | 8 |
| Q20 | 17 | 6 | 5 |
| Total | 64 | 23 | 19 |

The 64 uses occur on 54 dates. Both dates matter for distinguishing a fresh onset from an existing run. On 16 December 2026 the latest scheduled close and the previous month's observation are documented for all three questions. The direct spread and both component series support the sign. This is a date check. It cannot certify availability before the same day's equity close. The measured move starts at the first strictly later close.

* On **31 July 1998**, the latest available weekly issue in this archive was dated 27 July. Its closing pair for 24 July still gave a nonpositive spread. The [3 August issue](https://www.federalreserve.gov/releases/h15/19980803/) shows the required positive 30 July spread. That issue is dated the entry day. The daily update could have appeared earlier. This question is material to the size of false alarms, since both series count the same +51.90% Nasdaq move.
* On **30 December 2005**, both the weekly issue and the latest ALFRED pair ended on 23 December and showed a positive spread. The original state used 29 December and was nonpositive. The [3 January issue](https://www.federalreserve.gov/releases/h15/20060103/) documents the latter. The component pair appears in ALFRED on 4 January. By the next decision on 31 January both the latest available and the scheduled signs were positive. The earlier gap therefore bears on whether this was a switch.
* Three other latest ALFRED pairs disagree with the scheduled sign, in March, June and July 2006. None coincides with a mapped slope onset or its previous month. The 31 July weekly issue confirms the scheduled July close by that decision. The October 2012 case uses a scheduled date during the [Board closure](https://www.federalreserve.gov/feeds/h15.html). ALFRED records the exact pair on 1 November. The last available pair as of 31 October gives the same sign.

**How to read [slope_review.csv](slope_review.csv).** Each row names the original close and its modelled availability. The `uses` and `prior_for` fields link the date to each affected question. The partial cut has its own row and is excluded from the table above. A dated weekly bulletin, both ALFRED components or the direct ALFRED spread must show the exact scheduled observation by the decision date to enter `exact_sources`. A blank means no such verification. Matching an older sign or a later publication does not qualify. These checks do not change any dates, states or grades.

1. [Treasury](https://home.treasury.gov/system/files/276/yield-curve-rates-1990-2021.csv) and five annual files cover 9,245 common days from 1990. Both components match the staged final history throughout, including 444 scheduled closes. The [current methodology](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology) describes usual availability by 6 pm Eastern time and allows delays. A retrospective download gives no individual historical release timestamp.
2. The 451 dated weekly Board issues span June 1996 to September 2016. Both components agree with Treasury on 2,147 of 2,148 printed days. The 2-year figure differs on 28 May 2008, with no sign difference. All 243 scheduled observations found there match exactly, but only 35 issues were in hand by the decision. A blank weekly field can mean the following issue fell beyond coverage. The prior-week columns use a bulletin published that week by the decision. Bulletin dates come from the document, including replacements. The 28 April 2014 folder contains a 1 May issue. This check has no historical copies of the web-only daily updates.
3. ALFRED's daily component history of vintages begins on 28 June 2005 for [DGS2](https://alfred.stlouisfed.org/series?seid=DGS2) and [DGS10](https://alfred.stlouisfed.org/series?seid=DGS10). On 175 of 259 decisions the exact pair is present. For the other 84 the replay checks each following calendar day until both appear, a delay of one to seven days. Both components agree with the final history on first observation in this search. All 31 uses in range have the same sign on the latest available pair, even though 12 lack the intended close in those two tables. The [direct spread](https://alfred.stlouisfed.org/series?seid=T10Y2Y) starts on 27 January 2014 and agrees at all 156 decisions in range. It covers one additional date, 31 December 2021.

[Source hashes and URLs](slope_inputs.csv.gz) · [Replay](slope_history.py). Put Treasury CSVs and timing pages in `$SLOPE`, Board HTML under `board/`, and ALFRED snapshots under `raw/` for decision dates or `late/` for subsequent checks. Group the latter in JSON dictionaries keyed by complete URL with CSV text values, including the header and one final LF. Repeat the Treasury comparison from the staged file used for [US market states](#checking-us-market-states-and-endpoints). Hash changes in raw pages can reflect navigation changes. The Board table hashes isolate the printed portion.

```sh
python research/c09/slope_history.py --work "$C09_WORK" --source "$SLOPE" --check
```

### Which phase set the match?

**At the December 2026 cut both CLI readings point up.** The 1 December study date combines October's initial reading with July's original observation. Comparing October with the July value in the November edition also gives a rise. Older episodes are more sensitive. Using a single release for both months changes the direction of 55 of 478 macro phase assignments on US onsets and makes another six flat.

[Date ledger](phase_review.csv) · [Reconstruction](phase_audit.py) · [OECD files](oecd_sources.csv) · [US vintage hashes](realtime_sources.csv)

| US use | Total | CLI / differing | IP / differing | Equity | Missing |
|---|---:|---:|---:|---:|---:|
| Three original episode samples | 63 | 27 / 2 | 28 / 2 | 8 | 0 |
| First alarms, including censored | 137 | 44 / 9 | 50 / 11 | 38 | 5 |
| Mapped onsets | 486 | 251 / 34 | 227 / 27 | 8 | 0 |

* **C08 clock.** Take the preceding calendar day. Check eligible CLI, IP and manufacturing PMI in order, preferring the latest reference in a common publication. A nonzero change from exactly three months earlier qualifies for 75 calendar days. A tie or an unavailable comparison permits fallback. The US equity fallback uses 126 closes of change within 220 days, with ten days of freshness. Policy was never needed in the reconstructed US period. Match the phase source and direction as well as the calendar month.
* **Reconstruction.** After warming up the equity history entirely within discovery, all 20,623 daily phases from 1 July 1970 through the cut agree with the pinned C08 archive. This covers every mapped US onset. The first six 1970 month-ends, seven earlier primary events and 40 earlier alarm dates use the pinned labels directly. The reconstructed US phase uses IP on 30 September 2016 when CLI was stale and on 29 October 2021 when the CLI comparison was flat. The date ledger records each use once per date, including overlaps. A blank label is unavailable.
* **Vintage comparison.** C08 compares each CLI reading to a separate first print. For the check use the same OECD edition for both months, retaining the original month-end-plus-one-day publication clock. For IP, C08 chains 12 initial monthly growth estimates. Compare that direction with the change in annual growth calculated from four observations in the corresponding ALFRED release. Both months and their year-earlier denominators must be present. Comparisons use no issue later than the preceding day. This audit changes neither the assigned phase nor the outcome. It measures how often standard ways of reading a publication disagree. It does not establish that a single edition is preferable.
* **Where this matters.** The differences among the 63 primary episodes occur on 31 March 1999 and 31 August 2025 for L1, 10 November 1977 for L2 and 22 November 2024 for L3. In Q09 the affected dates are 30 April 1979 and **31 May 2023**, the latter the only miss since 2018. March's CLI was above the original December reading but below the revised December reading in the April 2023 edition available on the 1 May clock. The earlier two post-2018 cases agree on direction. A different phase could change both the control pool and its weights. No alternative control rate was fitted.

The standalone check requires the C08 ledger, the staged US and OECD monthly series, the SPX observations in `cash.csv` and the underlying `oecd/raw` and `usmacro/vintages` captures in `$C09_WORK`. It verifies each input hash before reading the corresponding values.

```sh
python research/c09/phase_audit.py --work "$C09_WORK" --check
```

### Matching outside the US

**The choice of vintage matters more for leading indicators than for production.** At 448 of 2,550 overseas month-ends using a composite leading indicator, the signal would reverse or tie if both months came from the same published edition. For industrial production this happened at 24 of 453. The comparison uses only the issue already available when the match was made. The C08 labels and all scores stay fixed.

| Prior-day source on the common schedule | Economy-months | Same edition agreed | Direction reversed | Tied |
|---|---:|---:|---:|---:|
| OECD composite leading indicator | 2,550 | 2,102 | 434 | 14 |
| OECD industrial production, annual growth | 453 | 429 | 24 | 0 |
| Local equity fallback | 1,857 | | | |
| Policy fallback | 1,804 | | | |
| Higher-priority input could not be checked | 244 | | | |
| No label available | 8,523 | | | |

* **Scope.** Each of the 13 overseas discovery countries has 1,187 scheduled dates from January 1928 through November 2026. These are possible matching dates before indicator and target eligibility. The [intervals](international_phase.csv.gz) also include WLD, the OECD aggregate, which has only retrospective targets. Neither the transfer sample nor any forward outcomes enter this audit.
* **Clock.** For each scheduled date inspect the previous calendar day. Rebuild the three-month change from the separate first editions of the current and earlier months. For IP compute annual growth within each reporting edition, keeping both denominators contemporaneous with their own numerators. Use the most recent reference for a multi-month issue. The sensitivity column uses that issue for both comparisons. A tie in the original inputs permits fallback. After the macro inputs, check local equity direction, then the last eligible published policy change and the six-calendar-month pause. No euro-area policy input was needed.
* **Evidence.** The [reconstruction](international_phase.py) matched 202,886 of 210,337 nonempty national daily labels and every blank. The remaining 7,451 days depend on unavailable source readings. On the month-end schedule this leaves 244 of 6,908 nonempty labels unresolved, including 140 for Malaysia, 100 for Taiwan, three for the Netherlands and one for India. Publisher hosts for these series are outside the permitted list. Their dates come from the [pinned C08 calendar](manifest.json). On three dates the recorded equity fallback agrees but the missing higher-priority reading cannot be checked.

Run `python research/c09/international_phase.py --work "$C09_WORK"` with the pinned C08 calendars, original `cash.csv` and `oecd.csv` inputs and the [OECD editions](oecd_sources.csv) under `oecd/raw`. The script checks the input hashes and compares the decoded interval file. The portable audit verifies the interval coverage against every date in the public discovery schedule.

### Rebuilding at every release

**All 2,315,264 assessments derived by C09 appeared on their assigned dates. No later input changed an earlier result.** The [cutoff replay](audit_prefix.py) made 2,495,312 calculations, including 180,048 release cutoffs with no new assessment. Each calculation compared the complete history then available with the same portion of the original ledger. This yielded 587,451,060 repeated row comparisons, each covering the reference month, availability, direction including zero and eligibility flag. The count is computational work, with no additional market trials.

| Histories constructed by C09 | Clocks | Release cutoffs | Rows compared |
|---|---:|---:|---:|
| US macro | 944 | 298,233 | 65,171,841 |
| Additional US macro | 368 | 163,510 | 35,826,788 |
| OECD business confidence | 792 | 390,276 | 96,458,430 |
| OECD CLI and production | 1,610 | 783,545 | 200,340,801 |
| Yields and spreads | 897 | 349,892 | 70,204,336 |
| Joint inputs | 1,152 | 509,856 | 119,448,864 |
| Total | 5,763 | 2,495,312 | 587,451,060 |

[Results by family](prefix_check.csv) · [Per clock](prefix_clocks.csv.gz) · [Execution hashes](prefix_receipt.json)

The script takes one release day at a time, preserving every missing reference month. For monotonically released data it truncates the monthly grid after the last available month. For out-of-order observations it rebuilds from the records available on that date. The `reordered` count covers all 30,710 cutoffs in 370 histories of the five ISM component series with non-monotone publication order. It is a count of full grid reconstructions. The reference information is unchanged.

This uses the frozen production transformations. The [independent final-history reconstruction](#from-the-captured-sources-to-the-signed-panels) addresses implementation errors separately. Neither can detect revisions already embedded in the staged inputs or certify a publisher's actual release date. The other 175 clocks (44,547 assessments) are inherited C08 calendars. They are listed with `inherited=1` and no recalculations here. The [US publication checks](#rechecking-archived-us-publications) report their individual source limitations.

To reproduce, set `C09_WORK` to the private root containing the captured monthly inputs, including the 1976 joint panels, and the pinned C08 checkout. Use a new destination outside Git. The run took about 129 minutes with three workers. The public read-only audit checks the receipt and links every clock to the sealed registries without rerunning the job.

```sh
python research/c09/audit_prefix.py --private "$C09_WORK/chronology" --threads 3
```

### Inherited discovery records

**All 44,547 records match their C08 source calendar.** The underlying observations were available for an additional check on 39,673. Another 1,024 support a check of the calendar and quality flag only. For 3,850 the evidence here ends at the signed C08 assessment. The 175 histories span 84 series. Repeated starting dates count separately because they enter different tests.

| Input path | Clocks | Checked from observations | Schedule only | C08 assessment only |
|---|---:|---:|---:|---:|
| US classic and alternative [release archive](release_check.csv) | 33 | 13,294 | 0 | 508 |
| OECD and US macro inputs | 50 | 24,536 | 0 | 0 |
| Taiwan industrial production and Mexican PMI | 4 | 498 | 0 | 0 |
| Indeed Hiring Lab | 8 | 208 | 0 | 0 |
| Baltic Dry and copper relative to gold | 6 | 1,137 | 0 | 0 |
| Six other national monthly inputs | 12 | 0 | 1,024 | 0 |
| Remaining alternatives | 62 | 0 | 0 | 3,342 |

[By signal](inherited_check.csv) · [Additional source inventory](inherited_inputs.csv.gz) · [Replay](inherited.py)

* Each reconstruction respects the original aggregation frequency, coverage floor, last usable observation, publication lag, latest dependency, first usable month and unique issue day. A year-ago denominator can precede launch when the observation was in a published history. All seven reference months must be live. The checks read the pinned C08 calendar directly and compare reference date, issue date, sign and eligibility. A full input reconstruction may use the same revised history or proxy clock. It provides no guarantee that those values were visible in real time.
* [Indeed Hiring Lab, CC BY 4.0](https://github.com/hiring-lab/job_postings_tracker/tree/783e77fd9dde68e3144043dbc051fd327e05fe4c) supplied the seasonally adjusted total postings series. All 13 retained commit lists and 224 archived CSVs for France, Great Britain, the Netherlands and the US have the original C08 hashes. Use the first commit sampled per month and the last eligible one, limited to the files captured by C08. Ignore files without an adjusted series. Take the first supplied observation on each date and date it one calendar day after the commit. Each country has 2,499 daily observations, including prelaunch history. The study uses monthly changes over a year. It distributes only metadata and derived results.
* The [pinned country histories](https://github.com/mayank201181/Claudemacrotrades/tree/80d9f8f7e589d6fbc9c4e85a56e189579ee82b69/hist) preserve the original two-month and one-month revision allowances respectively. The Baltic history is the pinned public secondary archive. The copper and gold check uses the original co-observed closes. These additional checks are confined to discovery.
* Publisher hosts for the remaining monthly surveys and Malaysian production fall outside the permitted list. The [C08 release dates](https://github.com/mayank201181/Claudemacrotrades/blob/8846f188b0bd13b90871bacee41f002330182bb3/research/c08/macro_dates.csv.gz) permit a seven-month clock check with missing months and no fabricated values. For the remaining alternatives the unavailable hosts include the PortWatch service, Treasury Fiscal Data, TSA, Hong Kong Immigration and Taiwan's economic and power agencies. The closest permissible record is the [C08 signed archive](https://github.com/mayank201181/Claudemacrotrades/blob/8846f188b0bd13b90871bacee41f002330182bb3/research/c08/lead_calendar.csv.gz). Both archives have [pinned hashes](manifest.json). The separate US gaps are claims observations described [above](#rechecking-archived-us-publications).

Place the additional source files below `$ORIGINAL` using the paths and hashes in the inventory. The script reads the earlier release audit results and the clock identifiers from the cutoff replay. The underlying US release captures can be checked separately with `replay_releases.py`.

```sh
python research/c09/inherited.py --work "$C09_WORK" --source "$ORIGINAL" --check
```
