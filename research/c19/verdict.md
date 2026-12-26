**December ISM — leave both polls unchanged.** No first-print rule reduces absolute error in both halves and survives the placebo.<br>
**Manufacturing, Tue 5 Jan 2027 at 23:00 Singapore.** Poll 55.0, raw correction −0.06, no lean. Above / exact / below **52.3% / 0.5% / 47.2%**.<br>
**Services, Thu 7 Jan at 23:00 Singapore.** Poll 55.3, raw correction −0.20, no lean. Above / exact / below **53.2% / 1.9% / 44.8%**.<br>
**The apparent services downside is weaker than it looks.** All three districts imply a miss. At this point in the month, comparable three-district signals went 7/14.<br>
**The lower threshold got services right 34/51 times since 2019.** The fits with and without districts agreed on 37 calls, 28 correct. Of the 14 calls added by districts, only six were right.

## Prior research

- [Kosakow & Scavette, Richmond Fed, 4 April 2024](https://github.com/adamscavette/adamscavette.github.io/blob/45d21d4a9bdc964f6f72db343e2bcea9d568379e/research.md#L60) ask whether district surveys reflect national manufacturing. The author’s bibliography verifies the question and date only.
- [Lazaryan & Pinto, 2017](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3339390) find that dynamics and Richmond components improve national tracking. The hurdle here is the published poll.
- [Harris, Owens & Sarte, 2004](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2184978) link Philadelphia and Richmond to ISM changes under a release order that put Richmond after ISM.

## What the December tape says

**Manufacturing has two distinct stories.** The regional components imply 56.65 against 55.0, driven in part by employment in New York and orders and shipments in Philadelphia. But Empire’s beat, Philadelphia’s miss and two exact prints give a standardised regional surprise of just −0.02 ISM points.

**Services looks soft in levels, much less so in changes.** New York, Philadelphia and Richmond convert to 52.44, 53.06 and 51.34. The change rule is +0.18 because the poll already anticipates a half-point decline.

**Two weak flashes do little to the fitted estimates.** The 1.8-point and 2.7-point misses contribute −0.10 and −0.11 respectively. The services fit also discounts November’s +1.2 surprise by 0.17, against a +0.21 historical intercept and +0.07 from the poll-implied fall. [Contribution ledger](tables/today_contributions.csv)

![December raw surprises against the no-lean bands, first and revised histories](charts/december.svg)

### What is known and what is pending

[TradingView snapshot](https://github.com/mayank201181/Claudemacrotrades/blob/7792980b2258142f7fba1bf44e82f86581b2423a/us_surveys/us_calendar_tradingview_20261226.csv), **26 Dec 2026, about 11:45 Singapore / 03:45 UTC**, supplemented only where blank. The forecast-bearing January rows agree with [a separate calendar based on ISM’s prior notices](evidence.md#january-calendar-resolved). The blank 4 and 6 January rows are duplicates.

| Series | Singapore date and time | Actual | Own poll | Surprise | Prior first | Change | ISM equivalent |
|---|---|---:|---:|---:|---:|---:|---:|
| M · Empire | 15 Dec 21:30 | 15.9 | 10.0 | +5.9 | 7.8 | +8.1 | 56.39 |
| M · Flash | 16 Dec 22:45 | 52.2 | 54.0 | −1.8 | 54.5 | −2.3 | 51.40 |
| M · Philadelphia | 17 Dec 21:30 | 2.3 | 12.0 | −9.7 | 6.3 | −4.0 | 51.29 |
| M · Kansas City composite | 18 Dec 00:00 | 14 | 14 | 0 | 18 | −4 | 56.83 |
| M · Richmond | 22 Dec 23:00 | 4 | 4 | 0 | 3 | +1 | 53.57 |
| S · NY Business Leaders | 16 Dec 21:30 | −8.3 | −5.6 | −2.7 | −10.6 | +2.3 | 52.44 |
| S · Flash | 16 Dec 22:45 | 51.7 | 54.4 | −2.7 | 54.7 | −3.0 | 52.55 |
| S · Philadelphia | 22 Dec 21:30 | −12.7 | −8.9 | −3.8 | −1.5 | −11.2 | 53.06 |
| S · Richmond revenue | 22 Dec 23:00 | −8 | — | — | −7 | −1 | 51.34 |
| M · Dallas business activity | Due 28 Dec 23:30 | — | — | — | 6.8 | — | — |
| S · Dallas revenue | Due 29 Dec 23:30 | — | — | — | 4.5 | — | — |
| Both · Chicago PMI | Due 30 Dec 22:45 | — | 55.9 | — | 57.4 | — | — |
| ISM M, also an S input | Due 5 Jan 23:00 | — | 55.0 | — | 55.4 | −0.4 implied | — |
| ISM S | Due 7 Jan 23:00 | — | 55.3 | — | 55.8 | −0.5 implied | — |

[Every input, including individual components, previous ISMs and context](tables/current.csv) · [Flash releases and November comparables](evidence.md#flash-readings-and-survey-differences) · [Regional estimates and vintages](regional.md)

- Level equivalents use the past sector mean and SD. Flash enters the ridge through its poll error. November flash-to-flash values differ from the 53.8 previous fields. Forex Factory (FF) had 54.5 for services flash. Using its available polls changes neither call.
- The wire estimates have no verified panel size. In 40 matched observations with Trading Economics consensus empty, Myfxbook matched its model forecast every time. That would turn Kansas City’s exact print into a five-point miss. The vendor’s −6 for Richmond services and 6.5 / 5 for Dallas stay outside primary news.
- No service district has 12 prior poll errors. Even filling the additional [vendor gaps](tables/regional_proxy_polls.csv) yields only six historical standardised readings and two calls, one correct. **Services regional news is untested.** Its absence contributes zero to the pooled fit.

### How much weight to give the services warning

**Unanimity loses its force at today’s breadth.** On day 26, all usable services district equivalents below consensus preceded 30 misses in 46 cases. But two-district cases contributed 23 of those misses. The 14 three-district dates had a median **+0.65** surprise.

| Services condition on day 26 | Misses / dates | Within-year chance of at least this many | Median surprise |
|---|---:|---:|---:|
| All usable equivalents below, at least two | 30/46 | 0.03% | −0.45 |
| Exactly two usable | 23/32 | 0.04% | −0.75 |
| Exactly three usable, as now | 7/14 | 34.2% | +0.65 |
| All available district polls missed, at least two | 0 dates | — | — |

The broad count has q = 1.26% across 42 day-26 combinations. The breadth split is an additional diagnostic. Its two-district q rises to 11.8% across the breakdowns. At the last pre-ISM cutoff, the broad condition gave 31/52 misses, q = 3.36%. These patterns were never used to choose a rule. [Day-26 dates](tables/snapshot_combination_dates.csv) · [Breadth](tables/combination_breadth.csv) · [Final dates](tables/combination_dates.csv)

**The model probabilities describe the forecast band.** The small negative estimates share a band with small positives. Counts below are out of sample. Probabilities include earlier warm-up observations and shrink each band toward the sector base rate with ten prior observations.

| First-print ridge at 11:45 SGT on day 26 | Manufacturing | Services |
|---|---:|---:|
| Primary threshold, ISM points | ±0.868 | ±1.097 |
| Same neutral band, above / exact / below | 96 / 1 / 92 | 103 / 4 / 87 |
| Same band and same available headline names | 27 / 0 / 27 | 22 / 2 / 15 |
| All day-26 calls right / called | 7/15 | 6/10 |
| Day-26 poll MAE → adjusted MAE | 1.299 → 1.316 | 1.630 → 1.666 |
| Alternative forecast-SD threshold | ±0.240 | ±0.341 |
| Alternative P(above / exact / below) | 47.0 / 0.1 / 52.9% | 51.0 / 1.3 / 47.6% |

**The historical day-26 poll is the main limitation.** The replay restricts the inputs to the same cutoff and removes Dallas, Chicago and same-month manufacturing, but must use the final historical poll. Five dated earlier quotes cover just three distinct releases, October 2026 M and December 2026 M and S. None triggered the primary rule. [Quotes](tables/early_polls.csv) · [Early history](tables/early_history.csv) · [Current probabilities](tables/today.csv) · [Alternative](tables/own_today.csv)

**The decision is more robust than the historical odds.** If each early poll could differ by up to half a point from its final value, 12 of 204 primary M decisions and 10 of 204 S decisions could change. The alternative is more exposed at 66 M and 68 S. Even among current-band dates, 60 of 189 M and 45 of 194 S outcomes lie within half a point of the poll. The bounds hold past fits and cutoffs fixed. Actual historical poll changes are unknown. [Sensitivity](tables/poll_sensitivity.csv) · [Dates](tables/poll_sensitivity_dates.csv)

### What would change the call

**Isolated releases have a high hurdle.** The table moves one number while holding the other pending headlines at 6.5 for Dallas M, 5 for Dallas S, 55.9 for Chicago and 55.0 for ISM M. Dallas figures are scenario references only. Additional Dallas components remain blank. Boundaries are rounded, with strict crossing required.

| Input varied | Primary below | Primary above | Forecast-SD below | Forecast-SD above |
|---|---:|---:|---:|---:|
| M · Dallas activity | < −47.79 | > 68.25 | < −8.15 | > 28.61 |
| M · Chicago | < 37.70 | > 76.60 | < 50.99 | > 63.31 |
| M · ISM poll | > 56.54 | < 53.25 | > 55.41 | < 54.37 |
| S · Dallas revenue | < −32.78 | > 59.31 | < −2.38 | > 28.91 |
| S · Chicago | < 39.98 | > 78.78 | < 52.79 | > 65.97 |
| S · ISM M actual | < 49.65 | > 62.69 | < 53.95 | > 58.39 |
| S · ISM S poll | > 56.99 | < 52.88 | > 55.63 | < 54.23 |

**Today’s polls alone could move the alternative first.** With every outstanding actual still blank, raising the M poll by more than 0.3453 or the S poll by more than 0.2626 would produce a downside call under the forecast-SD rule. With polls quoted to a tenth the first triggers are 55.4 M and 55.6 S. The primary rule stays neutral for a half-point shift in either direction.

**A cluster can clear the services hurdle.** With Dallas revenue at −5, Chicago at 49 and ISM M at 53, the primary correction is −1.16, taking S to 54.14. With 15, 64 and 59 it is +1.17, taking S to 56.47. These are mechanical scenarios with polls unchanged.

[Single prints and joint references](tables/flip.csv) · [Forecast-SD boundaries](tables/own_flip.csv) · [Dallas components held at prior](tables/flip_joint.csv) · [Joint examples](tables/scenarios.csv)

**Update offline** with [the CSV](inputs.csv) and [the reader](code/run_lean.py). Enter actuals as released, preserve genuinely missing polls and run `python -B code/run_lean.py inputs.csv` from this directory. The M actual updates S. Add `--own-sd` for the alternative. [Instructions and checks](code/README.md)

## Does any rule improve the poll?

**The districts add no dependable correction.** At the final information point the primary ridge got 12 right in each sector. Simply saying “above” on those same dates also got 12 right in each. Its 90% year-block ranges for average error saved span −0.062 to +0.018 M and −0.134 to +0.022 S.

**The level rule has information about direction but overstates size.** It made the forecast worse on 34 of its 77 correct manufacturing signs and 34 of its 60 correct services signs. In services the average 3.48-point correction was almost twice the poll’s 1.87-point absolute error on those dates. [Conditional sizes](tables/directions.csv)

**The regime break is strongest in manufacturing.** District poll surprises fell from 30/44 right in 2010–18 to 14/35 in 2019–26. The components fell from 23/33 to 24/59. Neither reduced error even in the earlier period.

### First prints, final information, 204 releases per sector

The first two hit columns split **release years** at January 2019. Large means at least one past surprise SD. Exact prints count as non-hits. MAE spans every release, including unchanged polls. Probability is the average issued probability of the called side. Lower Brier is better.

| Sector and rule | 2010–18 right / calls | 2019–26 right / calls | All right / calls | Exact | Large right / wrong | MAE | Probability | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **M · Poll** | — | — | — | — | — | **1.299** | — | — |
| M · Level | 46/70 | 31/68 | 77/138 | 2 | 20/13 | 1.840 | 55.3% | 0.259 |
| M · Own-poll news | 30/44 | 14/35 | 44/79 | 1 | 15/11 | 1.489 | 56.0% | 0.240 |
| M · Change | 27/45 | 19/37 | 46/82 | 1 | 14/7 | 1.498 | 54.3% | 0.253 |
| M · Components | 23/33 | 24/59 | 47/92 | 1 | 12/10 | 1.852 | 52.9% | 0.255 |
| **M · Pooled ridge** | 9/14 | 3/8 | 12/22 | 2 | 5/1 | **1.317** | 56.4% | 0.262 |
| M · Repeat surprise | 30/61 | 18/46 | 48/107 | 1 | 9/14 | 1.928 | 50.2% | 0.246 |
| M · Always above | 62/108 | 42/96 | 104/204 | 2 | 30/21 | 1.775 | 58.2% | 0.254 |
| M · Always below | 44/108 | 54/96 | 98/204 | 2 | 21/30 | 1.889 | 39.8% | 0.254 |
| **S · Poll** | — | — | — | — | — | **1.630** | — | — |
| S · Level | 27/48 | 33/62 | 60/110 | 1 | 21/15 | 2.599 | 50.9% | 0.246 |
| S · Own-poll news (unavailable) | — | — | — | — | — | — | — | — |
| S · Change | 16/26 | 18/34 | 34/60 | 0 | 11/6 | 1.746 | 55.4% | 0.259 |
| S · Components | 18/35 | 35/65 | 53/100 | 1 | 16/18 | 2.629 | 50.0% | 0.260 |
| **S · Pooled ridge** | 9/13 | 3/6 | 12/19 | 0 | 4/3 | **1.672** | 51.3% | 0.241 |
| S · Repeat surprise | 26/59 | 22/61 | 48/120 | 3 | 12/22 | 2.457 | 48.2% | 0.244 |
| S · Always above | 57/108 | 52/96 | 109/204 | 4 | 31/24 | 2.027 | 54.2% | 0.252 |
| S · Always below | 49/108 | 42/96 | 91/204 | 4 | 24/31 | 2.270 | 44.1% | 0.250 |

On called dates alone, poll MAE rises from 1.405 to 1.580 in M and 2.011 to 2.452 in S. [Every rule and split](tables/scores.csv) · [Band calibration](tables/calibration.csv) · [Individual forecasts](tables/predictions.csv)

### Threshold choice matters more than another district

**The alternative services signal is grade B.** With half the model forecast’s own SD as the cutoff it goes 72/120, including 24 large surprises right and 11 wrong. Always above gets 69/120 on those dates. The later sample improves that comparison to 34 versus 28 hits on 51 calls, but each wrong sign costs 1.09 points of MAE against only 0.51 saved per correct sign.

**The pandemic matters, but deleting it leaves little primary evidence.** Both primary rules show tiny gains outside 2020–21. Only two calls per sector remain in the later period after that exclusion. Under the alternative, late services still has 25/36 right and saves 0.075 points outside those two years.

Each entry is **right / calls · MAE saved per release**. Positive means better than the poll. Exclusions affect scoring only. All four rows use first prints.

| Ridge threshold | All | 2010–18 | 2019–26 | 2020–21 | All ex 2020–21 | Late ex 2020–21 |
|---|---:|---:|---:|---:|---:|---:|
| M · surprise SD | 12/22 · −0.019 | 9/14 · +0.011 | 3/8 · −0.052 | 2/6 · −0.211 | 10/16 · +0.007 | 1/2 · +0.0003 |
| S · surprise SD | 12/19 · −0.041 | 9/13 · +0.008 | 3/6 · −0.096 | 1/4 · −0.384 | 11/15 · +0.005 | 2/2 · −0.0004 |
| M · forecast SD | 81/135 · +0.018 | 54/83 · +0.073 | 27/52 · −0.043 | 12/18 · −0.069 | 69/117 · +0.030 | 15/34 · −0.034 |
| S · forecast SD | 72/120 · +0.008 | 38/69 · +0.028 | 34/51 · −0.015 | 9/15 · −0.282 | 63/105 · +0.046 | 25/36 · +0.075 |

![Cumulative forecast errors saved across the two sectors and thresholds](charts/walk_forward.svg)

### Which inputs carry the apparent signal?

**Removing all four district inputs lowers primary error in both sectors.** Removing Chicago helps M most among the individual pooled inputs. For the alternative S signal since 2019, the preceding ISM surprise and same-month manufacturing add the most to accuracy. Removing all regional terms there saves another 0.021 point and takes the hit count to 35/53.

**The services result comes from calls the model would have made anyway.** The forecast-SD rule got 28 of 37 common calls right since 2019. Adding districts brought in 14 calls and removed 16. It never reversed a sign in that period. All returns below are signed TY futures price bp over the first hour. Gains are ISM points saved on those dates by the fit making the call.

| Services since 2019, first prints | Right / calls | MAE saved | TY mean / median |
|---|---:|---:|---:|
| Same direction with or without districts, using full estimate | 28/37 | +0.025 | +7.51 / +7.08 |
| Called only with districts | 6/14 | −0.167 | −9.57 / −8.94 |
| Called only without districts | 7/16 | −0.028 | −0.76 / +2.58 |

Only three of the 14 additional calls had positive signed TY moves. Removing the largest loss on 5 January 2024 still gives −7.07. Without 2020–21, both fits got 25/36 right on different sets of dates and the districts **saved** 0.029 points per release. The paired 90% year-block range for the full 2019–26 effect is −0.081 to +0.036 points. This is a diagnostic, with too few observations to establish that districts systematically hurt. [Paired estimates](tables/paired.csv) · [Each date](tables/paired_dates.csv)

**Manufacturing is less clear.** Adding districts to the alternative rule saved 0.007 points per release overall, with a 90% range of −0.026 to +0.038. The 16 calls added since 2019 split eight right and eight wrong.

The entries are the **increase in MAE when removed** from each annual refit. Positive means the omitted input helped. Pooled slopes allow a services-only field to affect manufacturing.

| Omitted | Primary M | Primary S | Alternative S | Alternative S since 2019 |
|---|---:|---:|---:|---:|
| All four regional terms | −0.005 | −0.009 | −0.010 | −0.021 |
| Regional levels | +0.003 | +0.001 | −0.007 | −0.018 |
| District poll surprises | +0.004 | +0.002 | −0.003 | −0.0001 |
| Regional changes | −0.009 | −0.012 | −0.007 | −0.010 |
| Components | −0.013 | +0.005 | −0.008 | −0.017 |
| Prior ISM surprise | +0.002 | −0.001 | +0.008 | +0.035 |
| Poll-implied change | −0.013 | −0.016 | −0.024 | −0.034 |
| Chicago | −0.025 | +0.005 | −0.005 | −0.033 |
| Flash | −0.001 | +0.008 | −0.015 | −0.014 |
| Same-month manufacturing | +0.005 | −0.009 | +0.001 | +0.026 |

[Every input, district and component omission](tables/ablation.csv) · [Alternative refits](tables/own_ablation.csv)

- **Disagreement does not identify failures.** Primary M got 8/15 with polls split and 4/6 with unanimous beats or misses. S got 6/8 when changes split and 6/9 when unanimous. At day 26, two and three published districts gave M 0/2 and 5/10, S 2/5 and zero calls in 39 months. Coverage changes with time. [Breadth](tables/breadth.csv)
- **No ancillary release rescues either forecast on its own.** The preceding M prices surprise correctly signed 65/111 service calls but raised MAE by 0.389. Consumer confidence, Michigan preliminary, NFIB, claims, ADP, JOLTS and retail also increased pooled error wherever testable. Manufacturing prices are simultaneous with M. [Scores](tables/context_scores.csv) · [Timing](tables/context_timing.csv)
- **The forecast-SD result weakens at today’s information point.** At day 26 it got 63/122 M and 69/124 S, raising MAE to 1.323 and 1.653. A result observed after Chicago and ISM M cannot be assigned to the earlier forecast. [Alternative scorecard](tables/own_sd.csv) · [Calibration](tables/own_calibration.csv)

### Chance, revisions and polls

**A rule can beat random alignment while losing to consensus.** Across 10,000 common within-year shuffles, M levels earned a directional q of 4.3%, S levels and S components 8.4% each. All three increased error. The primary ridge’s MAE q was 93.5% for M and 55.2% for S.

| First-print ridge | Sign p | Sign q | MAE p | MAE q | Grade |
|---|---:|---:|---:|---:|:---:|
| M · surprise SD | 70.14% | 100% | 56.75% | 93.48% | D |
| S · surprise SD | 9.88% | 34.58% | 20.27% | 55.17% | D |
| M · forecast SD | 3.35% | 14.80% | 3.78% | 16.16% | C |
| S · forecast SD | 0.42% | 3.36% | 0.06% | 0.83% | B |

The 10% Benjamini–Hochberg cutoff covers 56 primary tests. Alternative q uses the broader 1,056-test family. Its S rule saves 0.008 points against zero and 0.104 against the shuffled mean. The 90% year-block range for saving against zero is −0.101 to +0.099. The alternative probabilities averaged 52.6% on S calls against 60% realised, Brier 0.242. [Placebos](tables/placebo.csv) · [Primary grades](tables/grades.csv) · [Alternative grades](tables/own_grades.csv) · [Exact sign checks](tables/own_uncertainty.csv)

**Revised history changes the trade-off between coverage and accuracy.** The revised M components call on 125 dates against 92 using first prints. Just 62 calls coincide in direction. Restoring revised values only where a contemporaneous first observation exists raises that overlap to 84, with no positive MAE gain.

| Rule | First prints, right / calls | Revised histories, right / calls | First MAE | Revised MAE | Same-direction calls |
|---|---:|---:|---:|---:|---:|
| M components | 47/92 | 64/125 | 1.852 | 1.955 | 62 |
| S components | 53/100 | 56/106 | 2.629 | 2.770 | 89 |
| M primary ridge | 12/22 | 17/27 | 1.317 | 1.315 | 16 |
| S primary ridge | 12/19 | 10/17 | 1.672 | 1.681 | 14 |

M’s alternative ridge earns B only on **revised** histories, falling to C on first prints. S’s alternative stays B. Its 80/129 revised result becomes 72/120 on first prints. [Common-date comparisons](tables/vintages.csv) · [Same-cell refits](tables/matched_changes.csv) · [Alternative](tables/own_matched_changes.csv)

**Changing poll providers rarely reverses the surprise.** Across 380 FF and LiveMacroEval observations, 217 polls differ, 12 sign classifications change and four flip directly between above and below. Both primary models still increase error. Removing supplemental district estimates changes just one M decision and no S decisions. [Provider pairs](tables/evidence_polls.csv) · [Refits](tables/matched_scores.csv)

**The FF archive contains corrections.** The 2 June 2014 M first release was 53.2. Restoring the archived 55.4 gives 13/25 M calls and raises MAE from 1.288 to 1.314. June 2022 Richmond first printed −19 against −4, with −11 appearing later. [Archived-value sensitivity](tables/as_archived.csv) · [Exceptions](tables/exceptions.csv) · [Wire audit](evidence.md)

### Rare combinations, descriptive only

**Five districts beating together looks perfect until the denominator is included.** All three such releases beat, but 19.5% of year-preserving shuffles did at least as well. Five misses gave 4/5, with an 18.7% chance. The adjusted q is 67.2% for both.

| Release | Five district poll errors | ISM M | Poll | Surprise |
|---|---|---:|---:|---:|
| 1 May 2013 | All negative | 50.7 | 51.0 | −0.3 |
| 2 Jan 2014 | All negative | 57.0 | 56.8 | +0.2 |
| 1 Aug 2014 | All positive | 57.1 | 56.1 | +1.0 |
| 2 Mar 2015 | All negative | 52.9 | 53.4 | −0.5 |
| 1 Mar 2017 | All positive | 57.7 | 56.2 | +1.5 |
| 1 Jun 2018 | All positive | 58.7 | 58.3 | +0.4 |
| 3 Jan 2019 | All negative | 54.1 | 57.7 | −3.6 |
| 3 Jan 2020 | All negative | 47.2 | 49.0 | −1.8 |

The less restrictive “all polled districts missed” pattern got just 9/22, p = 79.4%. Requiring NY, Philadelphia and Richmond all to miss gave 12/28. Every date, outcome and chance estimate for both signs is in the [date ledger](tables/combination_dates.csv), with empty definitions in the [summary](tables/combinations.csv).

## Market response

**Manufacturing’s correct calls did too little to offset its misses.** Ten-year futures moved +4.43 price bp on a correct sign after an hour and −8.88 on a wrong sign. The two exact ISM prints averaged −21.07. Together those 22 calls averaged −2.73, despite a positive median.

**No evidence of a catch-up move in unpriced M calls.** Nine of 17 valid TY drifts were aligned. The mean 30-minute response after flat or contrary drift was −4.37 versus +0.20 after aligned drift. At an hour the means were −2.97 and −2.00. Dropping the first five minutes of the regional reaction leaves the same ordering. A single qualifying services drift makes that comparison uninformative.

**The alternative services result has some rates follow-through.** Across 120 calls TY averaged +2.37 price bp at an hour, with a 90% release-year resampling range of −0.06 to +4.78. Since 2019 the cash 10-year move averaged +0.42 yield bp in the called direction across 51 releases. The S&P’s +9.32 price bp at an hour turned into −6.45 by the close.

### One release at a time

Each cell is **mean / median bp (n)**. Positive means higher yields, lower Treasury futures prices, a stronger dollar or higher equities on a beat call, and the reverse on a miss call. Ordinary releases have absolute surprises below one prior SD. Their unsigned moves give scale. The other columns are signed.

| TY price bp | All calls | Right | Wrong | Ordinary, absolute |
|---|---:|---:|---:|---:|
| M · primary +30 | −1.96 / −1.86 (22) | +5.09 / +5.02 (12) | −9.78 / −7.68 (8) | 12.36 / 8.41 (146) |
| M · primary +60 | −2.73 / +0.58 (22) | +4.43 / +3.76 (12) | −8.88 / −8.42 (8) | 13.38 / 9.75 (152) |
| S · primary +30 | +0.54 / 0.00 (19) | +2.27 / −0.65 (12) | −2.42 / 0.00 (7) | 9.58 / 7.54 (143) |
| S · primary +60 | +0.87 / +2.37 (19) | +0.77 / −0.02 (12) | +1.04 / +2.42 (7) | 10.96 / 8.42 (149) |
| S · forecast SD +30 | +0.89 / +1.48 (117) | +5.48 / +4.67 (71) | −6.20 / −5.88 (46) | 9.58 / 7.54 (143) |
| S · forecast SD +60 | +2.37 / +3.55 (120) | +6.75 / +6.13 (72) | −4.20 / −5.61 (48) | 10.96 / 8.42 (149) |

On ordinary dates that had a primary call, signed TY at +60 averaged −7.15 M and −3.74 S. The alternative S figure was +1.48. These are descriptive gross responses. Simultaneous releases and contract changes can affect the move.

![Hour-one aligned price changes after correct and incorrect signs](charts/one_hour.svg)

- **Other US events overlap 97 of the 120 alternative services calls.** Removing all such dates cuts TY’s hourly mean to +1.24 price bp, median zero. Excluding just medium and high events leaves +2.48 on 70 dates. For primary M, only two of 22 calls have a clear hour in the FF calendar. [Overlap audit](markets.md#other-announcements-during-the-window)
- **Cash DXY is thin.** It overlaps zero primary M calls and one S call. DX futures cover all 41. The +5.00 bp mean at 30 minutes on primary S calls falls to +1.96 without 6 September 2016.
- **The pre-release interval is retrospective.** Drift runs from just before the final precisely timed district or Chicago release to just before ISM, with both dates inside two sessions. A move in the forecast direction cannot establish whether the economist poll or investor positioning caused it.

[Full market tables and clocks](markets.md) · [Every first-print ridge call](tables/ridge_dates.csv) · [Raw event returns](tables/market_events.csv) · [Pricing](tables/market_pricing.csv) · [Uncertainty](tables/market_uncertainty.csv) · [Single-date influence](tables/market_influence.csv)

## How to read the evidence

- The [pre-score commit](https://github.com/mayank201181/Claudemacrotrades/commit/e49e300c05c1efacdf13d5c10135d0fc1b261d00) fixes the tests, sector scales, ridge penalty λ = 24 and the first-print live rule. Annual fits use only completed release years. Forecasts remain at consensus inside the half-SD threshold. Monthly inputs must precede the target, with no stale carry.
- **A** requires lower MAE in both halves and a pooled MAE placebo pass. **B** misses one requirement, **C** is descriptive or unavailable and **D** takes precedence on a pooled loss. D provides no evidence for inverting the call.
- The evidence needed to upgrade the conclusion is a genuine early-poll history and subsequent error reduction that survives the regional omission test. A new print crossing the mechanical threshold changes the live call without changing that evidence standard.

[Specification](frozen.md) · [Methods, changes and table guide](code/README.md) · [Regional audit](regional.md) · [Timing decisions](tables/timing.csv) · [Completeness](completeness.md) · [Machine-readable findings](codex_research.json)
