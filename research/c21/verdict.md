# The payroll rebound is in the survey

**No approved direction on any of the five prints as of 26 December, 11:45 Singapore.** The payroll poll already assumes an acceleration of 76k. Two better-than-expected claims reports give very little reason to add to it. The only active reference is below 7.75m job openings, with 21/38 correct on that side. The wage calendar has the best evidence of systematic survey errors, yet the current calendar effects partly cancel and later forecasts raise absolute error.

The most useful distinction for the simultaneous report is between **a headline with offsetting revisions and a report where revisions preserve the surprise**. In eight recent cases where payrolls and unemployment disagreed and the revisions cancelled the headline news, the first-hour two-year direction always followed unemployment. The earlier period gives no such rule. These data are available only when the report arrives.

[Release sheet and thresholds](brief.md) · [Frozen directions](frozen.md) · [Coverage and limitations](completeness.md) · [Reproduction](README.md)

## 1 · What is already in the poll

The [dated calendar](tables/calendar.csv) confirms 08:30 New York / **21:30 Singapore on Friday 8 January 2027**. The TradingView capture in `codex-inputs` is stamped approximately 03:45 UTC on 26 December. A 25 December 07:46:51 UTC mirror agrees on all five clocks, polls and prior values. It shares the vendor, so this checks transcription and scheduling only. The [ISM check](tables/ism_dates.csv) rejects duplicate unpolled placeholders on 4 and 6 January. The dated schedule and surveyed entries agree on **5 and 7 January at 23:00 SGT**. PMI headline polls of 55 and 55.3 cannot stand in for the employment indices.

The table measures a surprise as first print less that release's own poll. A higher jobless rate is an upward numerical surprise. The reference month determines seasonality, the publication year determines the walk split. December and January below are separate historical samples, including the December 2009 report released in January 2010.

| Release | Current poll vs last | Prior surprise / revision announced last time | December above / exact / below | January above / exact / below |
|---|---:|---:|---:|---:|
| Payrolls, k | 70 vs −6 | −98 / −21 | 8 / 0 / 9 | 10 / 0 / 7 |
| Unemployment, % | 4.1 vs 4.0 | −0.1 / 0 pp | 2 / 4 / 11 | 6 / 1 / 10 |
| Earnings m/m, % | 0.3 vs 0.2 | −0.1 / 0 pp | 6 / 5 / 6 | 8 / 5 / 4 |
| ADP, k | 40 vs 76 | −4 / −19 | 12 / 0 / 5 | 10 / 0 / 7 |
| JOLTS, m | 7.75 vs 7.739 | +0.30 / +0.01 | 6 / 1 / 7 | 11 / 0 / 3 |

FF records October openings at 7.74m. The upcoming JOLTS report covers November. Last payrolls were −6k against FF 92k and an alternative 90k. Retain FF consistently. [Dates and survey changes](tables/context_dates.csv) include prior surprise, prior known revision, poll minus last first, poll minus prior poll, and magnitudes above or below the trailing median. [Conditional counts](tables/context_summary.csv) cover all five numbers. The [poll differences](tables/poll_range.csv) measure dispersion **between vendor medians**. An individual forecaster range and historical day-26 snapshots were unavailable. On 105 final payroll calls with a WSCN comparison, six classifications changed, four reversed outright and hits fell from 55 to 53. [Vendor sensitivity](tables/poll_sensitivity.csv) keeps the signals fixed.

## 2 · Payrolls and the negative first print

**The revision and the next forecast error have different signs often enough to separate the questions.** The 17 expansion pairs include the early recovery after June 2009. Treating all as independent modern analogues would overstate the sample. Recession classifications are the December 2026 ALFRED USREC history for the negative reference month. Requiring both months outside recession leaves the same 17 pairs.

| Negative first, 2007 onward | Forward pairs | Next above / equal / below | Median miss | First revision up / flat / down | Median revision |
|---|---:|---:|---:|---:|---:|
| All | 37 | 16 / 0 / 21 | −4k | 15 / 1 / 21 | −5k |
| Outside recession | 17 | 8 / 0 / 9 | −17k | 10 / 0 / 7 | +15k |
| Recession | 20 | 8 / 0 / 12 | −4k | 5 / 1 / 14 | −11k |

- Across all 237 adjacent pairs in the archive, the next report beat 52.3% and the first revision was positive 54.4%. The expansion counts have one-sided within-year shuffle p values of 0.331 for a beat and 0.437 for an upward revision. The pooled q values are both 1. The all-case mean next miss of +312k reflects May 2020's +10,259k surprise. Medians tell a different story.
- [All 39 recent cases](tables/negative_all.csv) give the original and next release dates, both polls where available and the actual revision date. November 2026 is pending. October 2025 was released at −105k **alongside** November on 16 December 2025. November printed +64k against +51k. October went to −173k on 9 January 2026. Including it descriptively gives 17/38 next beats and 15/38 upward revisions, but there was no earlier October signal.
- The [Philadelphia workbook](tables/payroll_vintages.csv) yields another [112 negative first estimates before the poll archive](tables/negative_pre_archive.csv). Revisions were 57 up, 55 down. In expansion months they were 32 up, 26 down. Those are vintage months without dated polls. The [coverage reconciliation](tables/negative_coverage.csv) keeps them out of the surprise denominator.
- For the 8 May 2020 release, both Philadelphia and ALFRED support −20,500k and a revised −870k prior, replacing FF's −20,537k and −881k. [Original fields retained](data/events.csv). In the shutdown gap the October 2025 workbook column carried August's +22k. Its next actual issue showed −4k. Reference the issue date when measuring revisions.

### What the incoming indicators add

- **Claims.** The week ending 12 December had initial claims of 181k versus 195k on 17 December and continuing claims of 1,652k versus 1,680k on 23 December. That is a 45k decline versus the November survey week's first 1,697k, which later became 1,686k. Initial claims for 19 December were also 181k versus 190k. In [55 historical double undershoots](tables/conditional_cases.csv), payrolls beat 31 times, 56% against 55% unconditionally (111/203). The double overshoot was more informative descriptively, with 20 misses out of 32. The raw initial and continuing survey-week surprises have rank correlations −0.021 and −0.160 with payroll errors. [First values and dates](tables/weekly_claims.csv).
- **ISM timing exception.** Manufacturing was published **90 minutes after payrolls on 13 of 203 dates**. On 190 it arrived first, including 47 with no verified employment component. Services arrived first 135 times and all 135 have usable components. For ADP the corresponding earlier, usable counts are 107 manufacturing and 20 services. [Every ISM headline clock](tables/ism_timing.csv) is compared with each target, even where the employment reading itself is missing.
- **Surveys.** Strong employment indices did poorly as signals for a positive payroll surprise. Manufacturing ISM employment had rank correlation −0.168 on 143 earlier observations, services −0.274 on 135 and the district average −0.131 on 161. These are raw levels versus forecast errors. Consensus can absorb the same news. The frozen demand rule got only 26/62 in the later period, including 18 large wrong calls versus 11 large right across the full sample. Reversing the sign after inspection would be a new hypothesis.
- **Coverage.** The six usable first-release district series are NY, Philadelphia and Dallas manufacturing and services. The December numbers currently captured are NY 25 and −5.4, Philadelphia 5.3 and 10.2. Richmond and Kansas City lack a usable first-release series here. Challenger cuts, dated before 203 reports, had rank correlation −0.073 on the signed input. Prior-month openings surprises were positively related to payroll errors (+0.369) on just 56 earlier releases, all from 2022 onward. No pre-2019 validation is possible for that term. [Component results](tables/components.csv) and [dated observations](tables/component_dates.csv).
- **Conference Board and NFIB.** The later vintage of the jobs differential in the Fed's 6 April 2018 figure has correlations +0.101 for payrolls and +0.182 for unemployment on 98 matched releases. The change has +0.041 and −0.031. NFIB hiring from the June 2020 SBOIHIRE file gives +0.070 on 128 months. A separate uncertain 2026 layout gives +0.017 on 65. [First-only rule beside each retrospective slice](tables/retrospective_pairs.csv). These series cannot establish a pre-release advantage.
- **Disruptions.** On 70 historical pre-report Cornell snapshots, 20 show a documented full-week strike of at least 1,000 workers. Payrolls still beat in 14. Including recent unresolved large strikes gives 26 beats in 42. The 25 December snapshot shows three survey-week starts and no confirmed large full-week strike. A missing end date cannot establish a payroll loss. On 41 survey weeks with qualifying disasters declared before the release there were 20 beats, 20 misses and one match. Government-related state claims comments appeared on 17 of 139 covered reports, with 12 beats. These proxies miss ordinary bad weather, payroll status, workforce counts and some federal separations. [Exposure dates](tables/disruption_dates.csv) keep the actual government payroll change as a co-released outcome only. The current weather and government observations are unavailable.
- **Federal claims cross-check.** The [DOL ETA-539 c4 chart](data/ucfe_proxy.csv) archived 29 November 2026 provides a distinct measure of initial claims by former federal employees. On [41 surveyed payroll dates since 2023](tables/federal_dates.csv), the survey-week level has rank correlation −0.332 with the first government jobs change but only −0.050 with the total payroll surprise. When federal claims rose from the prior survey week, payrolls beat 11/20 times versus 9/16 when flat or down. The very largest observation, 10,064 in the week ending 18 October 2025, has **no separate payroll poll**. A furlough can generate a claim without a permanent job loss. This is a later chart vintage with 192 plotted Saturdays. Missing points were left blank. [Same-date first-only rule and MAE](tables/federal_comparison.csv).

### ADP after the redesign

**Do not read an ADP miss as confirmation of a payroll miss.** Among the 51 pairs since the August 2022 reference month, NFP beat 34 times. After ADP missed it beat 21/30, after ADP beat it beat 13/21. Median payroll surprises were +16.5k and +48k respectively. The signs agreed only 22/51 times. The gated single-input rule got 1/7, too few to infer a stable inversion.

| Matched, earlier ADP releases | Same sign | Pearson | Rank correlation | Gated hits |
|---|---:|---:|---:|---:|
| Legacy | 74/150 | +0.914 | +0.029 | 44/86 |
| Legacy excluding 2020–21 outcomes | 63/126 | −0.271 | +0.063 | 36/70 |
| New method | 22/51 | −0.115 | −0.016 | 1/7 |

The apparent legacy fit in levels of surprise is dominated by the pandemic. The [method split](tables/adp_link.csv) filters outcomes in the existing walk. The [separate re-estimation](tables/scores.csv) also removes pandemic observations from training. [Every matched pair](tables/adp_pairs.csv) is dated. The weekly four-week pace moved from 9k on 8 December to 1.25k on 15 December and 4.75k on 22 December. There are just 14 earlier matched payroll observations (rank −0.248), no prior active early ADP weekly calls and one final call. Multiplying a four-week average by four cannot supply a calibrated 40k forecast. [Weekly releases](tables/weekly_adp.csv).

## 3 · Unemployment and wages

### The 4.05% boundary is the wrong hurdle for an upside surprise

The November release gave 6,868k unemployed and a 170,505k labour force, or **4.028034%** reconstructed from the published thousands. At an unchanged labour force, about 37.5k more unemployed gets to 4.05% and a displayed 4.1%. That merely matches consensus. It takes about **208k** more to reach 4.15% and beat a 4.1% poll numerically. The previous month can also be revised. [First and revised levels](tables/prior_vintages.csv).

- Rounding alone has a +0.031 rank correlation with the next U3 miss. With a flat poll and an upper-half prior there were 20 high, 14 exact and 21 low prints. A lower-half prior gave 20, 17 and 28. The frozen rounding rule got 58/132, worse than always below on those dates (64/132). Today its +0.0182 pp is inside the 0.0584 pp gate. Inertia points down but got only 21/65, with 23 wrong and 21 exact.
- For a poll **up a tenth**, the split was 3 high, 7 exact and 17 low. Restrict to an upper-half prior and it becomes 0, 6 and 10. The zero-high cell has p 0.0023, q 0.137. In the top quarter, matching the current residual of +0.0280 pp, it is 0, 3 and 6. The apparent edge in calling low is 62.5% versus 63.0% for the broader group. [Conditional dates](tables/conditional_cases.csv) and [tested tails](tables/placebo.csv).
- The continuing claims change has rank +0.196, its survey-week forecast error +0.024 and the prior participation swing +0.097. November participation fell 0.1 pp to 61.8%. The frozen slack rule uses the opposite of that change. In the final window it got 27/39 on low calls but 11/51 on high calls. The combined rule raises early error. Substituting final data changes 45 of 203 decisions.
- **December's seasonal revision is live risk.** In 17 December reports, the previous month's reconstructed rate changed 17 times and crossed a displayed rounding boundary four times. Mean absolute revision was 0.0183 pp, comparable with today's 0.0220 pp gap to 4.05. December U3 printed below poll 11/17 times. In January the comparable count is 10/17. The January population step ranged from −679k to +3,047k, with a median of +170k. The series combines ordinary population growth and control adjustments. It cannot isolate the counterfactual control effect. The February 2026 report also changed January's exact U3 by +0.0391 pp. Do not apply a January level adjustment to December. [Annual resets](tables/annual_resets.csv) and [summary](tables/annual_summary.csv).

![Calendar and rounding comparisons in counts](figures/calendar.svg)

### Wages have the strongest calendar effect and no current signal

The weeks ending 14 November and 12 December are **20 weekdays apart**. Tuesday the 15th falls outside the latter week. Standardised short interval +0.701 and fifteenth flag −1.134 leave a correction of −0.0073 pp, inside the 0.0311 pp gate.

| Wage subset | Below / exact / above | Evidence |
|---|---:|---|
| All reports | 88 / 53 / 62 | 43% below |
| 20 weekdays, 15th inside | 6 / 18 / 21 | Only 6/45 low versus 53/88 when outside |
| 20 weekdays, 15th outside | 53 / 19 / 16 | Low 31/47 then 22/41. Shuffle p 0.00010, q 0.0388 |
| Same, 0.3% poll | 16 / 8 / 6 | p 0.0578, q 0.768 |
| Same calendar, December | 4 / 3 / 1 | Only eight observations |
| Same calendar, December and 0.3% poll | 1 / 2 / 0 | 10 Jan 2020, 10 Jan 2025 and 9 Jan 2026. p 0.367 for no high miss |

The distinction survives obvious calendar grouping and weakens on today's poll and month. The tested calendar **rule** has 76 hits, 38 misses and 38 exacts. Its sign result survives the joint correction (q 0.052) because many wages match the poll exactly. The shuffled hit benchmark reflects the tie frequency and directional mix. Its later absolute error is worse by 0.0040 pp per report. The narrower cells above are exploratory and cannot replace the rule.

November pay rose from $38.02 to $38.10 in the same vintage, +0.2104%, against a 0.3% poll and 0.2% display. Prior rounding has rank −0.007 versus the next miss. Prior surprise has −0.204. The giveback rule's hit rate fell from 34/63 to 23/55. Hours at 34.4 and the November Atlanta median wage tracker at 3.6% give a negative pay correction. Prior hours have rank +0.027, the hours change −0.112 and the dated wage series +0.153 on just 35 observations. [Inputs and vintages](tables/current_inputs.csv). The SBET extract has a compensation heading next to series ending 32 and 11, which match job openings and hiring on the front page. I could not verify an NFIB compensation-plans series and left that input empty.

## 4 · Five decisions and the rules that failed

[All rule scores](tables/scores.csv) use the first print and first-available inputs. The table compares alternatives using each historical release’s final pre-report information set. Upcoming observations remain blank until published. Day-26 results appear separately below. Each split gives correct / called. A positive MAE gain means the correction improved on consensus across eligible dates, including abstentions. Units are thousands for jobs, percentage points for U3 and AHE, millions for openings.

| Final rule | 2010–18 | 2019–26 | MAE gain by half | Grade | Reason to reject |
|---|---:|---:|---:|:---:|---|
| Payroll news | 33/59 | 22/46 | +0.55 / −14.98 | C | 55 hits versus 56 always above. Later loss persists without the pandemic. |
| Payroll demand | 33/66 | 26/62 | −0.88 / −67.73 | D | 68 wrong against 59 right. |
| ADP alone for payrolls | 31/57 | 14/36 | −0.30 / −20.45 | D | 1/7 after the redesign. |
| U3 rounding | 30/72 | 28/60 | −0.0030 / −0.0135 | C | Worse than always below. |
| U3 slack | 18/51 | 20/39 | −0.0048 / +0.0067 | C | Poor upside calls and no pooled rejection. |
| U3 inertia | 16/50 | 5/15 | −0.0020 / +0.0052 | D | Wrong signs exceed hits. |
| AHE calendar | 44/80 | 32/72 | +0.0006 / −0.0040 | B | Later error rises despite q 0.052. |
| AHE pay | 30/70 | 18/52 | −0.0027 / −0.0597 | C | Two poor halves and patchy survey coverage. |
| AHE giveback | 34/63 | 23/55 | +0.0022 / −0.0084 | C | q 0.136. The favourable result needs pandemic exclusion. |
| ADP claims | 22/41 | 25/43 | −0.41 / +6.76 | C | Worse early. q 0.867. |
| ADP business | 23/40 | 28/58 | −0.94 / −24.81 | C | Both halves raise error. |
| ADP weekly | 0/0 | 1/1 | — / +0.78 | C | One call on 5 August 2026. |
| JOLTS hiring | 23/45 | 22/31 | +0.0010 / +0.0055 | B | Nominal p 0.040 becomes q 0.586. |
| JOLTS vacancies | 24/51 | 36/65 | −0.0005 / −0.0007 | C | Neither half beats consensus. |
| JOLTS season | 10/20 | 42/72 | −0.0027 / −0.0026 | C | January streak is inapplicable to November. |

**JOLTS.** November's −98k NFP surprise and −4k ADP surprise contribute −1.062 and −0.016 standardised units. The hiring rule is effectively a payroll miss signal this time. Its −56.8k correction clears an 8.7k gate. The historical below probability is (21 + 1)/(38 + 2) = 55%. On both sides the typical improvement is small, from 280k to 276k mean absolute error. The vacancy rule is slightly positive and silent. Seasonality is negative with only 12/25 correct on that side. The manufacturing release comes at the same instant, so there is no opportunity to incorporate it.

**ADP.** At the early cutoff the claims rule is +9.9k against a 30.6k gate and got 41/84 against 42 wrong signs. The final historical scale gives a provisional +14.4k against 11.1k with the same inputs. A smaller threshold creates that difference. On-poll 31 December claims pull it back to +0.9k. This is sensitive to the continuing-claims screen, which has only six eligible prior late observations for ADP. The weekly bridge points down. The [current panel](tables/today.csv) retains both clocks and all rejected alternatives.

### Comparisons on exactly the same dates

Day-26 reference rules below. Unbiased means zero correction. Always above and always below are scored on the rule's call dates. The repeat column compares the rule and an ungated repeat on the common dates with a nonzero prior surprise. The final column counts large correct / wrong signs at one trailing forecast-error SD or more. Exact releases never count as hits.

| Rule | All calls | Always ↑ / ↓ hits | Rule vs repeat (paired n) | MAE consensus → rule | Ex-2020–21 hits / n | Large right / wrong |
|---|---:|---:|---:|---:|---:|---:|
| JOLTS hiring | 45/76 | 40 / 35 | 44 vs 31 (74) | 0.280 → 0.276 | 51/91 | 20 / 10 |
| ADP claims | 41/84 | 41 / 42 | 40 vs 42 (83) | 96.77 → 101.72 | 47/85 | 5 / 8 |
| NFP news | 53/93 | 48 / 45 | 53 vs 46 (93) | 141.76 → 172.60 | 54/93 | 13 / 13 |
| U3 rounding | 58/132 | 40 / 64 | 39 vs 48 (101) | 0.166 → 0.174 | 51/122 | 10 / 12 |
| AHE calendar | 76/152 | 53 / 61 | 52 vs 36 (116) | 0.154 → 0.156 | 67/135 | 22 / 14 |

[Both gated and simple repeat comparisons](tables/comparisons.csv) · [Above and below separately](tables/directions.csv) · [Large calls with dates](tables/large_calls.csv) · [Probability calibration](tables/calibration.csv). Day-26 Brier scores range from 0.253 to 0.269. Even flat 50% odds score 0.250 on a binary call-hit indicator. The small apparent tilts are poorly calibrated.

### What stopped working

The split is fixed at 2018 year-end. These are crossings of 50% or zero MAE gain, with no fitted break date. The [break register](tables/breaks.csv) includes revised and excluded-year replays. [Direction-specific breaks](tables/direction_breaks.csv) give first and last call dates on each side of the split. [Annual counts](tables/by_year.csv) and the [full ledger](tables/walk.csv) show every intervening observation.

- **6 Dec 2018 → 3 Jan 2019, ADP.** Early claims went from 22/42 to 19/42. Business went from 20/36 to 27/54 early and 23/40 to 28/58 final. Even the gated repeat fell from 28/46 to 8/17. The business upside calls alone fell from 13/18 to 10/21 at the early cutoff.
- **7 Dec 2018 → 4 Jan 2019, payrolls.** Early demand fell from 20/38 to 26/57, final ADP alone from 31/57 to 14/36 and final news from 33/59 to 22/46. Early news kept a majority (30/51 then 23/42) but its MAE gain swung from +0.70k to −66.70k. Excluding 2020–21 before training still gives −0.47k later. Final news then gets only 20/51 in the second half and loses 1.55k.
- **Same BLS split, wages.** Calendar went from 44/80 to 32/72 and giveback from 34/63 to 23/55. Both lost their error advantage. No comparable aggregate crossing in the first-vintage U3 or openings rules.
- **The pandemic also changed the rule's willingness to speak.** At day 26 the median payroll threshold was 7.8k in 2010–18, 134.8k in 2022–24 and 76.2k in 2025–26. That last sample had one early call in 23 reports and three final calls. The 60-observation memory of extreme errors can affect the forecast scale long after the shock. [Scale and coverage by era](tables/scale_by_era.csv).

### Small samples to keep in proportion

[All date-level cases](tables/thin_cases.csv) include actual, poll, direction, hit, conditional chance and adjusted q. [Perfect cells](tables/perfect_cells.csv) list the complete date strings. The examples are selected for interest after inspection, never for a model change.

- ADP final business upside in December reference months got 3/3 on 4 Jan 2018, 3 Jan 2019 and 5 Jan 2022. Shuffle p 0.114, q 0.895.
- JOLTS hiring downside for December got 3/3 on 11 Feb 2014, 7 Feb 2017 and 5 Feb 2026. p 0.102, q 0.860.
- January JOLTS seasonal upside got 8/8 on 15 Mar 2019, 17 Mar 2020, 11 Mar 2021, 9 Mar 2022, 8 Mar 2023, 6 Mar 2024, 11 Mar 2025 and 13 Mar 2026. p 0.0102, q 0.360. A January **release date** does not qualify.

## 5 · Which number yields follow

Use labour-strength signs of +payrolls, −unemployment and +wages. Of 203 reports, **24 were strictly unanimous**, 129 contained opposing signs (90 two against one) and 50 had only one direction plus at least one exact print. There were 89 reports with a tie in at least one series. The following counts are ordered as shown in the first column. Zero includes an exact print in either series. Yield columns give first / second / unchanged. For futures, falling prices count as rising yield direction.

| Pair | Agree / conflict / zero | Rank correlation | TU first hour | TY first hour | Cash 2y close | Cash 10y close |
|---|---:|---:|---:|---:|---:|---:|
| Payrolls vs unemployment | 66 / 86 / 51 | −0.089 | 46 / 36 / 2 | 49 / 34 / 1 | 50 / 26 / 10 | 57 / 27 / 2 |
| Payrolls vs earnings | 70 / 78 / 55 | −0.036 | 35 / 41 / 1 | 40 / 36 / 1 | 41 / 27 / 10 | 42 / 34 / 2 |
| Unemployment vs earnings | 61 / 55 / 87 | +0.018 | 19 / 33 / 2 | 21 / 33 / 0 | 19 / 32 / 4 | 16 / 38 / 1 |

[Joint reports](tables/joint_dates.csv) · [Pairs](tables/joint_pairs.csv) · [Disagreements by horizon](tables/yield_disagreements.csv) · [Contemporaneous multivariate sensitivities](tables/response_slopes.csv). Pearson correlation of payrolls and inverted unemployment is +0.912 despite weak rank and sign agreement. The pandemic drives the discrepancy. The third number can align with either side of a pair.

![First-hour two-year yield direction in conflicts, split by whether both payroll revisions offset the headline](figures/revisions.svg)

**The recent reversal is narrower than it looks.** Between 2010–18 and 2019–26 the two-year split in payroll/U3 conflicts changed from 31/14/2 to 15/22/0. The ten-year moved from 32/15/0 to 17/19/1. The recent TU split becomes 12/15 without 2020–21 and 15/17 after removing other US announcements. Wages sided with payrolls in 22 earlier cases (18/2/2) but only ten later (5/5/0). They sided with unemployment in 21 later cases, where TU followed U3 14 times. [Controls](tables/conflict_splits.csv).

Recompute monthly payroll changes from the **same** ALFRED issue before differencing successive issues. Add those two revisions to the current payroll surprise, assuming zero expected net revisions as a diagnostic. The [revision ledger](tables/revision_packet.csv) can do this on 202 of 203 releases. The missing comparison is the 2025 shutdown. Benchmark revisions, simultaneous news and any market expectation for revisions can distort this measure.

- **Both revisions erase or reverse the headline.** On 4 Oct 2019, 1 Apr 2022, 6 May 2022, 2 Sep 2022, 1 Sep 2023, 8 Mar 2024, 5 Jul 2024 and 7 Feb 2025, TU followed unemployment 7/8 at 30 minutes and 8/8 at 60. TY and cash 2y each did so 6/8 at their respective hour and close. The first-hour TU result has p 0.0046 and pooled q 0.223. Earlier TU was 6 payroll, 4 U3 and 1 flat.
- **One case hangs on a 1k margin.** The [eight-date audit](tables/offset_dates.csv) holds the sample fixed. On 6 May 2022 payrolls printed +428k against FF +390k. Revisions totalled −39k. The net was −1k, versus **+9k** using WSCN's +380k poll. The net direction is unchanged for the other seven dates. In five of the eight, wages also supported the unemployment signal. Two had flat wage surprises and one had the opposite wage sign. The price split cannot distinguish the effect of U3 from that of a revision with the same sign.
- **Headline stays intact.** The later first-hour TU split was 15 payroll versus 13 U3. Using only the most recent month's revision gives a related 6/6 U3 pattern in the offset cases (p 0.0324, q 0.548), and 15/15 split in the rest. [One- and two-month sensitivities](tables/packet_sensitivity.csv). The tests overlap. An offset cannot be known before the report.

## 6 · Market impact and anticipation

A payroll report within one trailing surprise SD still moves markets materially. On a matched quiet clock the first hour is much smaller. A correct call need not produce the expected sign. The table uses the **early payroll rule** for the conditional medians and **all ordinary payroll reports** with matched controls for the last column. Each value is price bp, 10,000 times the simple return. Positive is the direction implied by the call, with the sign of bond prices inverted for a positive payroll call. The last column is absolute.

| Market | First hour right / wrong (n) | Same close right / wrong | Ordinary hour / control (pairs) |
|---|---:|---:|---:|
| TU | +2.13 / −1.80 (53/40) | +2.48 / −2.16 | 4.41 / 0.72 (148) |
| TY | +13.00 / −14.76 (53/40) | +11.22 / −17.46 | 22.36 / 4.53 (152) |
| ICE DX | +6.93 / −11.18 (53/40) | +11.99 / −18.89 | 20.84 / 6.75 (151) |
| DXY index | +34.36 / — (3/0) | +46.83 / — | 25.20 / 9.38 (12) |
| USDJPY | +11.52 / −22.90 (53/40) | +19.56 / −24.91 | 24.47 / 5.29 (156) |
| ES | +18.63 / — (4/0) | −13.76 / — | 28.09 / 8.21 (24) |
| S&P 500 CFD | +11.74 / −8.03 (42/28) | +34.41 / −17.79 | 20.85 / 7.46 (126) |

- Daily cash, previous close through report day, gives **+2.0 / −2.0 yield bp** on CMT2, **+3.0 / −2.5** on CMT10, +2.2 / −17.0 price bp on DXY and +37.3 / −16.8 on SPX. Cash equities are shut at the BLS and ADP clocks. True SPX intraday reactions are measured where open, including JOLTS. Shorter DXY, ES and cash yield samples are kept separate from proxies. No precise cash 2y intraday series was available.
- For JOLTS the ordinary TY hour was 6.15 bp versus 4.96 on 89 controls and the conditional medians were +1.12 / −1.18 on 43/29 calls. ADP's ordinary USDJPY hour was 10.11 against 5.46 on 162 pairs and conditional medians +9.17 / −4.00 on 40/42 calls. U3 and wages share the payroll timestamp. Their ordinary TY hours were 23.27 / 4.85 on 160 pairs and 22.57 / 4.79 on 144. They cannot be interpreted as independent events.
- **Partial anticipation is most plausible in final payrolls.** TY aligned from the last input in 58/103 calls, median +5.60 signed price bp. Correct calls then delivered +3.70 at one hour following aligned drift (32) and +28.00 following contrary drift (19). Wrong calls delivered −21.10 (25) and −22.15 (21). Across all calls the subsequent medians were −2.66 and −9.93. Conditioning on correctness uses future information. The asymmetric response alone cannot establish a predictable return.
- In the prior hour USDJPY aligned in 45/73 openings calls, 45/83 ADP, 50/93 payroll, 51/132 U3 and 70/152 wage calls. The respective subsequent aligned / contrary medians were −0.2 / +0.7, +2.0 / +2.1, −13.9 / +9.0, −13.3 / +12.3 and −4.5 / +12.2 bp. There is no common evidence that a directional move was already priced. These are historical price responses. No direct position data or future pre-release price path is observed.
- [Overlap counts](tables/market_overlaps.csv) include 51 simultaneous other US entries on 174 openings releases and additional announcements inside 75 ADP hours. There were zero qualifying releases from 24 December through 2 January. No holiday effect can be estimated.

[Raw moves by print](tables/market_by_print.csv) · [Calls, ties and both horizons](tables/market_calls.csv) · [Ordinary and matched clocks](tables/market_baseline.csv) · [Direction by side](tables/market_sides.csv) · [Aligned vs contrary](tables/pricing_reference.csv) · [Condition on correct / wrong](tables/pricing_outcomes.csv) · [Event rows](tables/market_reference_events.csv).

## 7 · Updating the view

Recompute all features on the [final rule scale](tables/current_inputs.csv) once new prints arrive. The 26 December payroll correction is +10.46k against a 49.04k gate on early history. On final history it is provisionally +19.77k against 25.42k. Equal surprises have different z scores across inputs because the earlier mean errors and standard deviations differ. Nothing below changes the grade.

| Information through, Singapore | Mechanical changes given stated conditions |
|---|---|
| Thu 31 Dec 21:30 | Initial poll 190k. **No continuing poll** puts the upside payroll crossing below 174.59k and the ADP crossings below 185.42k or above 215.65k. **Continuing on poll** moves those to 164.18k for payrolls and 171.53k / 211.84k for ADP. With both on poll the NFP correction falls to +8.33k. |
| Tue 5 Jan 23:00 | November JOLTS enters NFP. With no other additions, above 8.4405m turns the calculation up. With both 31 December claims on poll that is beyond the ±3 SD cap. A 7.75m print after those claims leaves +5.87k. Manufacturing employment only enters secondary payroll and ADP demand. |
| Wed 6 Jan 21:15 | ADP on poll after the previous neutral releases leaves +4.86k. ADP above 207.34k alone with no intervening updates would turn the reference calculation up. The rejected standalone rule crosses below −51.45k or above 132.89k. |
| Thu 7 Jan 21:30 | Replace each late claim only if a dated poll exists. No polls are available yet. With other news neutral neither initial nor continuing alone can cross the NFP gate. A continuing error below −80.88k or above +60.50k turns the U3 slack rule down or up at either claims release. |
| Thu 7 Jan 23:00 | Services employment enters payroll demand only. Manufacturing at 50 then services at 50 leave demand at +1.67k against 64.33k, with other demand inputs as currently known. Neither alone can cross. Claims and services are too late for ADP. |
| Fri 8 Jan 21:30 | Payrolls, U3 and wages close simultaneously. U3 rounding and wage calendar remain fixed. A changed poll alters the level to beat. It can change the rejected U3 inertia and ADP weekly calculations. |

The combined examples assume **31 December claims on poll**. The latest claims, JOLTS and ADP columns are errors against their own surveys. The ISM pair gives manufacturing / services employment **levels**. Dollar and rates outcomes play no part in these scenarios.

| Scenario | Latest IC / CC, k | JOLTS, m | ADP, k | ISM | NFP news, k | NFP demand, k | Reference direction |
|---|---:|---:|---:|---:|---:|---:|---|
| Neutral | 0 / 0 | 0 | 0 | 50 / 50 | +4.86 | +1.67 | None |
| Firm | −15 / −40 | +0.35 | +75 | 56 / 54 | +21.93 | +13.42 | None |
| Weak | +15 / +40 | −0.35 | −75 | 44 / 46 | −12.20 | −10.09 | None |
| Broad upside | −35 / −90 | +0.80 | +165 | 60 / 58 | +42.97 | +19.40 | Above, C |
| Broad downside | +35 / +90 | −0.80 | −165 | 40 / 42 | −32.82 | −19.09 | Below, C |

[All paths](tables/scenarios.csv) · [One-input grid](tables/single_updates.csv) · [Exact boundaries, assumptions and impossible cases](tables/thresholds.csv) · [CSV updater](code/run_lean.py). For the full final NFP panel, even an extreme ADP or JOLTS surprise alone cannot move the average across the threshold if the other forthcoming innovations are zero. Never treat an unknown poll as a zero surprise.

## 8 · Design, data and audit limits

1. [Frozen commit](https://github.com/mayank201181/Claudemacrotrades/commit/407ff05aa323c94b16fb4bcc27f48414e710acc5) fixed 15 signed rules, thresholds and grading before scoring. The unchanged [C20 engine](code/lean_engine.py) uses past observations only. Value rules average available signed z scores capped at three, scaled by one quarter of trailing surprise SD. At most 60 earlier observations, six needed per standardisation and 12 for the surprise SD. Direct, flag, bridge, season and repeat definitions are in the [freeze](frozen.md). A call requires a correction strictly greater in magnitude than half its own prior SD with six past corrections and positive scale.
2. Primary historical first prints and polls come from [FF 708acbc](https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) since 2007. TradingView supplies pending targets and later weekly inputs. The scored sample from 2010 has 203 releases for each BLS series, 202 ADP and 174 surveyed openings. Missing polls never become automatic hits. Unpolled vintage changes, including joint shutdown releases, have separate records. The [calendar audit](tables/crosscheck.csv) retains conflicting vendors. [Source manifests](tables/sources.csv) and [ALFRED query selections](data/alfred_queries.csv) identify each extract.
3. Strictly earlier features only, with last eligible observation per series. Day 26 means 03:45 UTC in the reference month, or the following month for openings. Both replays use the archived poll at the release. The early score therefore measures information against the ultimate survey, with **no estimate of intervening poll drift**. Day-only observations use conservative cutoffs and cannot start intraday drift. [Clocks](tables/input_clocks.csv), [timing exclusions](tables/timing_exclusions.csv), [ISM employment](tables/ism_employment.csv) and [wire cross-check](tables/ism_wire_checks.csv). A calendar value with a defensible release clock can still have an uncertain vintage.
4. [Revision sensitivity](tables/vintage_pairs.csv) changes inputs only. On common eligible dates U3 rounding changes 123/202 decisions, from 58/132 on first data to 43/130 on revised. Final payroll demand changes 30/185, from 59/128 to 56/124. AHE giveback changes 97/202, from 57/118 to 56/127. Latest histories cannot qualify a rule. The ex-pandemic walk drops 2020–21 publication years for targets and inputs before recomputing past statistics.
5. [One joint 10% Benjamini–Hochberg cut](tables/placebo.csv) on **776 tests**. For each, 10,000 within-year shuffles include abstentions in the donor pool. Keep decisions fixed and use the upper tail of correct counts with a plus-one correction. The 556 original comparisons were expanded after the freeze by 184 diagnostic tails and 36 market conflict cells. [Those checks](code/extra_tests.py) are exploratory. The final q values were recomputed over all 776 together. No new rules or tuned signs. Nine rows pass, including duplicates across clocks and revised sensitivities. They are dependent and do not represent nine independent findings. Thin counts and retrospective conditioning limit inference. A requires both positive half-sample MAE gains and a passing full-sample sign q. B clears one, C is descriptive or thin and D has more wrong signs than hits.
6. [Market clocks](tables/market_clocks.csv) check overlapping series and seasonal clock shifts. For 30/60 minutes require completed pre-event anchor and continuous bars to the exact endpoint on one feed. TU, TY and DX use 15:00 New York, SPX/ES 16:00 and USDJPY/DXY 17:00. The next intraday close uses the next weekday only. Daily series use prior trading close to same or next observation. Daily Treasury rates are quoted constant maturities. Controls use the first prior weekday within ten calendar days with no FF high/medium US item from 60 minutes before through minute 59 after that local clock. They do not remove all other news.
7. [Last input](tables/market_origins.csv) uses the last precisely timed variable update and up to two weekday steps before the print. [Drift](tables/drift.csv) includes the input reaction, with a separate start 30 minutes later where possible. Older origins appear under `long_drift` with extra news and futures roll risk. The U3 prior is weeks old. A calendar-only rule has no announcement time. The preceding hour remains a separate comparison. Higher payrolls, ADP, vacancies and wages imply positive dollar and yield signs, higher unemployment reverses them. Equities have a positive employment sign and negative wage sign. Means, medians, unadjusted moves, exact cases and denominators remain available for every measured horizon. No market response selects a forecast.
