# C22 · What is left in the survey error?

**Leave the seven polls unchanged when they appear.** At 23:52:51 Singapore on 26 December, the latest checked calendar still had no usable consensus for any target. The historical evidence gives a separate reason to abstain. Every inflation reference **increased** mean absolute error, including when the entire exercise excluded 2020–21. Atlanta’s final forecast improved both halves but failed the joint placebo. Its estimate this early in the quarter’s last month has a different record.

- **Core CPI has a January pattern in the annual number.** Ten beats, one miss and three exact prints. Three of those beats came with an in-line monthly number. The release on 13 January is for **December**, whose annual record is three beats, three misses and eight exact.
- **A large Cleveland disagreement on monthly core PCE usually ends with the poll exactly right.** Since 2022 that happened 21 times in 31. The poll won 29 of the 31 absolute-error comparisons. Reversing Cleveland’s direction would have caught just eight.
- **GDPNow’s best recent run coincided with an unreliable rates response.** Eight correct calls out of eight since 2022. Across the entire history with TY quotes, just 4 of 16 correct GDP calls had the expected yield response at 30 minutes. The GDP price index often surprised the other way.

[Seven-row brief](brief.md) · [Rejected rules, controls and breaks](scorecard.md) · [Year by year](annual.md) · [Markets](markets.md) · [Methods and replay](README.md) · [Coverage](completeness.md)

## What could move the January readings

[TradingView](tables/poll_checks.csv) as of 17:58:21 Singapore showed four blank CPI forecasts. The matching core PCE and advance GDP q/q rows were absent. The other dated calendars ended before these events. The [BLS and BEA schedules](tables/calendar.csv) put CPI at **21:30 Singapore on Wednesday 13 January**, and both PCE and GDP at **21:30 on Thursday 28 January**. No inference from positioning is possible here.

The table uses the 24 December Cleveland vintage and the 23 December Atlanta vintage. The last row is a secondary check from NY’s 25 December sheet. A positive gap means the estimate exceeds the eventual poll. For the mechanical upside diagnostic the poll must be strictly below the lower boundary, for downside strictly above the upper boundary. These **release-eve** boundaries hold the current forecast fixed. The [brief](brief.md) shows the separately estimated **day-26** bands. The updater recomputes the bounds as forecasts change.

| Measure | Estimate % | Final gap needed, pp | Poll below → above | Poll above → below | Historical above · below | Grade |
|---|---:|---:|---:|---:|---:|---:|
| CPI m/m | 0.02164 | 0.04878 | −0.02714 | 0.07041 | 17/43 · 21/54 | C |
| Core CPI m/m | 0.24073 | 0.04004 | 0.20069 | 0.28078 | 15/35 · 28/67 | C |
| CPI y/y | 3.40493 | 0.05271 | 3.35222 | 3.45764 | 18/44 · 20/55 | C |
| Core CPI y/y | 2.92646 | 0.05164 | 2.87482 | 2.97810 | 13/41 · 23/51 | C |
| Core PCE m/m | 0.28010 | 0.03431 | 0.24579 | 0.31440 | 6/40 · 10/57 | D |
| Core PCE y/y | 3.37645 | 0.03263 | 3.34382 | 3.40907 | 11/33 · 10/43 | C |
| Real GDP q/q SAAR · Atlanta | 0.77583 | 0.65344 | 0.12239 | 1.42927 | 8/13 · 9/13 | B |
| Real GDP q/q SAAR · NY | 2.95000 | 0.50756 | 2.44244 | 3.45756 | 0/2 · 0/3 | D |

**None has a live directional probability.** Exact prints count as non-wins. The [illustrations](tables/scenarios.csv) use the prior same-side record with one artificial win and one artificial non-win. A future survey can activate a diagnostic. Under the [frozen decision](frozen.md) a new historical grade would also be necessary to promote it.

- **CPI.** At an illustrative +0.2% core m/m survey Cleveland clears the upside threshold by less than 0.001 pp. The smoothed probability is 43%. A +0.3% survey gives a 42% downside diagnostic. Keep full precision. The November core print was +0.24478% against +0.2%. Its hidden fraction alone leaves the lag rule inside its band.
- **Headline.** EIA regular retail gasoline averaged $3.3937/gal over the first three December observations versus $3.8200 in November. The prior December ratio of SA to NSA growth factors was 1.05139. A 28 December observation below $3.96055 activates the monthly fuel downside diagnostic once available and buffered. Above $4.94815 activates upside. The corresponding annual cutoffs are $3.99664 and $4.91471. An incomplete average never enters the rule. [Weekly inputs](tables/gasoline.csv) · [Cutoffs](tables/component_thresholds.csv)
- **Core pressures.** Eight usable inputs average +0.053 historical SD. If both December ISMs arrive as scheduled on 5 and 7 January, their prices indices must average more than +2.41 or less than −2.83 standard deviations from their own trailing means to activate the monthly rule. The 12 January NFIB release cannot remedy the short dated sample. [Pending inputs](tables/pending_inputs.csv)
- **PCE.** Wait for core CPI on 13 January and core PPI on 14 January. Their mean standardised surprise has to clear ±0.442 SD for the monthly joint rule. Against an illustrative +0.3% survey, the late Cleveland estimate would need to cross +0.33431% or +0.26569%.
- **GDP.** Atlanta and NY are 2.17 points apart. Against an illustrative 2.0% poll Atlanta points below in the early exercise, 2/6 or 38% smoothed. NY points above using its final gate. If the poll were still 2.0% on release eve, Atlanta below 1.34656% gives a downside diagnostic with a 9/13 record, 67% smoothed. Above 2.65344% gives upside. Only **7 of 18** historical early calls kept their side, five vanished and six flipped. That comparison fixes each final survey. It cannot measure changes in an early survey nobody archived.

## Cleveland sees inflation. Economists see most of it too.

![Cleveland wins relative to survey at gaps of at least 0.05 percentage point](charts/cleveland.svg)

On gaps of at least 0.05 point, compare absolute errors against the published number. This differs from the variable-width directional test above. [Every release year](annual.md) and [each disagreement](tables/cleveland_events.csv) retain the actual vintage, both errors and the winner.

- On **core CPI m/m**, Cleveland went from 13/35 through 2021 to 14/28 since. In 2025 and 2026 combined it won 6/9, including 3/5 in 2026. On **core y/y** the split stayed 13/34 in both periods. Literal previous-calendar-day coverage gives 26/61 monthly wins against 27/63 using the last publication up to seven days old. In 145 of 158 pairs the core m/m estimate was unchanged to seven decimal places between day 26 and the final update. All 102 paired active monthly calls retained their sign.
- On **headline m/m** the win count went from 17/44 to 11/32. The 4/5 result in 2025 fell back to 2/7 in 2026. The annual rate went from 14/42 to 14/35. Late petrol information moved the estimate, yet the final adjustment still raised matched monthly MAE from 0.0849 to 0.0886 pp.
- **Core PCE m/m** is the clearest rejection. Cleveland won 8/23 through 2021 and 2/31 later. It won none of the 12 in 2025–26. Since 2022, MAE on disagreements was 0.1085 pp against the poll’s 0.0323. Using unrounded issue-day outcomes still gives the poll 26/31. Across all years, strict T−1 gives Cleveland 10/51 compared with 10/54 under the fallback. Annual PCE wins fell from 11/26 to 4/26. Just 57 of 103 early monthly PCE calls survived to release eve.
- The same model clears a very different hurdle against the C20 **seasonal baseline**. Core CPI m/m was right 65/85, headline m/m 78/88 and core PCE m/m 70/92. Their survey records are 43/102, 38/97 and 16/97. Those denominators differ. The seasonal comparison never substitutes for a poll. The current seasonal exercise flags only headline m/m above and y/y below. [Win definitions and vintages](tables/cleveland_winners.csv) · [Day-26 pairs](tables/day26_transition.csv) · [Full results](tables/scores.csv)

## The calendar result survives a demanding test, with a narrow interpretation

| Reference period | Core m/m above · below · exact | Above q | Core y/y above · below · exact | Above q |
|---|---:|---:|---:|---:|
| December | 2 · 6 · 9 | 1.000 | 3 · 3 · 8 | 1.000 |
| January | 9 · 2 · 6 | 0.227 | **10 · 1 · 3** | **0.024** |
| First quarter | 17 · 16 · 18 | 0.746 | 19 · 12 · 11 | 0.150 |

- The January annual core error averaged **+0.086 pp**, against −0.005 in the other months, where only 40/160 beat. The January beats were 4/6 to 2018 and 6/8 later. Excluding 2020–21 leaves 9/12 and no outright miss. The one-sided within-year shuffle gave p = 0.00050, q = 0.02375 across all 475 tests. January m/m faded from 6/9 to 3/8.
- Seven of the ten annual beats also beat m/m. The [January 2019, 2020 and 2023 annual numbers](tables/core_pairs.csv) beat with exact monthly prints. Only two annual beats fell into the near-rounding bucket. The annual CPI index is seasonally unadjusted. A change to SA factors cannot mechanically produce the annual effect.
- Every January annual poll in this test comes through one supplemental calendar. The eleven overlapping mirror observations agree on the minute, poll and first print. They may share an upstream source. Fourteen observations and a common survey history limit confidence outside that feed. [All months and dates](tables/seasonality.csv) · [Poll comparisons](tables/calendar_checks.csv) · [Underlying gaps](tables/rounding_events.csv)
- **Annual reset.** Comparing the same monthly CPI observations in 31 January and 28 February vintages, 41/191 rounded core rates changed, 21 up and 20 down. Mean absolute revision was 0.023 pp. Thirty changed survey classification, all to or from exact. **Zero** went directly from beat to miss or vice versa. December changed in 5/17, three up and two down, with mean revision +0.0003 pp. Headline changed in 95/191, 49 up and 46 down, with mean absolute revision 0.056 pp. Sixty-six changed class, five across the poll. December changed in 10/17. These are later revisions to previously released history. The performance tables retain the first print. [Reset pairs](tables/seasonal_revision_events.csv) · [Summary](tables/seasonal_revisions.csv)

## Inputs that looked promising in isolation

**The dated pressure basket was wrong more often than right.** It had 32 correct, 33 wrong and 39 exact, moving monthly core MAE from 0.0807 to 0.0838 pp. Substituting later datasets would show 35 correct and 33 wrong, still losing MAE. Only 88 active calls agreed across vintages. One directly reversed. The composition changes with available history.

| Core m/m pressure | Usable z observations | Correlation with survey error | Reading |
|---|---:|---:|---|
| ISM manufacturing / services prices | 202 / 147 | +0.066 / +0.194 | Services went from −0.130 in the first half to +0.306 later |
| Empire paid / received | 135 / 135 | +0.140 / +0.125 | Omitting either improved the basket’s matched correlation slightly |
| Philadelphia paid / received | 138 / 122 | +0.097 / +0.138 | Same result on omission |
| Import prices, one month back | 201 | +0.104 | Little incremental contribution |
| Air fares, one month back | 146 | +0.222 | −0.184 early, +0.314 late. Omitting fares costs 0.029 of full-sample correlation |
| Wholesale cars, one month back | 6 | −0.121 | Later Manheim history shows +0.288 on 181. Only 12 historical dated inputs before warm-up |
| Asking rents, twelve months back | 17 | −0.185 | Five dated national ZORI files. The longer retrospective sample gives −0.071 on 111 |
| NFIB net price plans | 0 | — | Two verifiable SA issues, 37 in October and 34 in November. The NSA response snapshot gives +0.175 on 189 |

These are descriptive contributions to one frozen rule. Differences between short dated and long revised samples include coverage, changes in adjustment and revisions. No inference from six car observations. [All components and omissions](tables/pressure_components.csv) · [Matched vintage comparisons](tables/matched_vintages.csv) · [Car snapshots](tables/wholesale_snapshots.csv) · [Rent snapshots](tables/rent_snapshots.csv) · [NFIB issues](tables/nfib.csv)

- Prior unrounded monthly core less its poll got **47/126**, taking MAE from 0.0806 to 0.0826. Simply repeating the preceding printed surprise got 53/127 but cost 0.0234 pp of MAE. A few persistent signs do not cover the errors on exact observations.
- **Raw gasoline is the lone survey-model audit passing the joint cut.** It caught 45/104, including 16 big surprises right against three wrong, p = 0.0030, q = 0.0838. Yet a +0.0016 pp MAE saving in 2010–18 turned into a **0.0064 pp cost** in 2019–26. The later record was 20/54, only 11/37 with 2020–21 excluded. The frozen seasonally adjusted measure got 32/84 and cost MAE in both halves. Prior food got 40/116, also losing in both. Neither justifies moving the headline poll.
- The dated weekly fuel history starts in November 2009. Two late May 2012 prices differ by $0.001 from the current file. With the longer current-file warm-up the raw record is 42/106, and the later 20/54 is identical. The early gain is sensitive to initialisation. [Coverage check](tables/gas_coverage.csv) · [Revisions](tables/gas_revisions.csv)

## CPI and PPI are largely in the PCE poll

Once both had printed, the **monthly** core CPI surprise and the **monthly** core PCE surprise were on the same side 27/126 times when CPI missed the poll in either direction. Thirty went opposite, 69 hit the PCE poll exactly. Conditioning on both being off poll gives 27/57.

| Core CPI m/m versus its poll | Core PCE m/m beat | Miss | Exact | Core PCE y/y beat | Miss | Exact |
|---|---:|---:|---:|---:|---:|---:|
| Beat | 8 | 18 | 29 | 15 | 11 | 16 |
| Miss | 12 | 19 | 40 | 10 | 8 | 29 |
| Exact | 8 | 19 | 48 | 9 | 16 | 23 |

A monthly PCE beat followed 8/55 monthly CPI beats, barely different from the unconditional 28/201. Matching annual to annual gives 23 same-side, 24 opposite and 39 exact. In the frozen monthly rule, adding core PPI news to CPI gave 30/124 correct and 22 wrong, 72 exact. MAE rose from 0.0448 to 0.0489 pp. CPI alone gave 26/116, 26 wrong. Annual PCE had 21/76 right jointly and 18/76 on CPI alone. Each increased error. [Transfer tables](tables/pce_transfer.csv) · [Actual timing](tables/pce_news_events.csv)

## A small initial yield move is different from a reliable fade

Across the six correlated inflation labels, **zero of 641 off-poll prints** had a reconstructed gap of at most 0.05 pp versus the displayed poll. That is largely arithmetic with tenth-point rounding. We cannot see an unrounded survey median. The informative comparison is near the boundary versus the rest of the same displayed tenth.

| Monthly core CPI | Count | TY paired n | TY +30 → close, price bp | Initially aligned TY moves that faded |
|---|---:|---:|---:|---:|
| True gap >0.05 through 0.075 pp | 40 | 40 | +1.09 → +1.95 | 8/20 |
| Rest of a displayed tenth | 63 | 59 | +8.28 → +8.71 | 17/40 |
| Larger printed surprise | 24 | 21 | +16.01 → +22.67 | 7/16 |

Signed for the realised surprise, with a Treasury price fall positive on upside data. The two medians use identical observations. A fade counts a smaller signed move by the close among initially aligned moves. In the boundary group TU faded 6/21, four reversing, and TY 8/20, six reversing. Starting at +60 gives 9/24 and 11/25. Restricting to a flat or reinforcing headline gives 5/20 and 6/18 at +30. The initial response is smaller. There is little evidence of systematic retracement. Of 75 exact core prints, 33 hid at least 0.025 pp. [All measures](tables/rounding_counts.csv) · [Matched paths](tables/yield_event_paths.csv) · [Fade definitions and counts](tables/yield_fade.csv)

The table below uses the same near-boundary definition on all seven numbers. Each fade fraction uses only moves with the expected initial sign and a matched close. The labels overlap within release packets.

| Target | Near boundary / off poll with precision | Matched TU / TY | TU fades after +30 | TY fades after +30 |
|---|---:|---:|---:|---:|
| CPI m/m | 26/125 | 26 / 26 | 4/13 | 3/12 |
| Core CPI m/m | 40/127 | 40 / 40 | 6/21 | 8/20 |
| CPI y/y | 37/129 | 36 / 36 | 9/20 | 10/20 |
| Core CPI y/y | 26/107 | 24 / 24 | 5/15 | 5/12 |
| Core PCE m/m | 43/84 | 40 / 40 | 9/21 | 9/19 |
| Core PCE y/y | 21/69 | 21 / 21 | 3/6 | 3/6 |
| Real GDP q/q SAAR | 1/49 | 1 / 1 | No initial alignment | No initial alignment |

**The sole GDP boundary case depends on the survey source.** On 28 July 2017 the first estimate was 2.56771%, printed at 2.6%, against the specified FF poll of 2.5%. The [alternate survey](tables/alternate_polls.csv) was 2.6%. The [GDP price index](tables/gdp_concurrent.csv) missed by 0.3 pp. TU and TY prices rose 1.44 and 4.97 price bp by +30, reaching +4.33 and +26.12 by the close. Yields were already moving against the growth surprise. There is no initially aligned move to fade. Only 50 quarters have sufficient published precision for this exercise.

## GDPNow is a useful late check, with a different rates problem

![GDP surprises, frozen Atlanta calls and release responses since 2022](charts/atlanta.svg)

- Across **50 public updates** selected one per quarter, Atlanta’s final raw bias, forecast less advance print, was +0.156 pp. MAE was 0.783 against 0.638 for the poll. Bias shifted from −0.051 through 2018 to +0.273 later. Excluding 2020–21 turns the bias to −0.074 and MAE to 0.566 versus 0.600. Since 2022 the raw sign was right 18/20, bias +0.005 and MAE 0.614 versus 0.795.
- On **13 common quarters** since NY’s public relaunch, Atlanta got the raw sign right 11 times and NY six. Bias was −0.165 for Atlanta and −0.088 for NY. MAE was 0.665 and 1.153 against the poll’s 0.646. NY got all four signs in 2024, then one each in 2025 and 2026. Atlanta’s bias was −0.846 in 2025, +0.188 in 2026. NY’s 2026 bias was +0.565. A small average NY bias conceals large two-way errors. [Annual table](annual.md) · [Common quarters](tables/gdp_bias.csv)
- **Why keep watching Atlanta?** After the warm-up and own-SD filter, 17/26 right against eight wrong, one exact, with big surprises 8–1. Always below would have scored 14 and always above 11 on the same dates. The quarter-size correction reduced MAE from 0.659 to 0.591 on all 44 eligible dates. The saving was 0.021 early, 0.085 late. Raw shuffle p = 0.0669 became q = 0.504. Grade B.
- The eight correct calls since 2022 came on 27 Jan, 28 Jul and 27 Oct 2022, 26 Jan, 27 Apr and 26 Oct 2023, 30 Apr 2025 and 30 Apr 2026. Removing 2020–21 from training narrows the filter and yields **15/15 on the same post-2021 window**, 20/25 across the full exclusion replay. Given the year-specific mix of surprises, the descriptive chance of these exact all-right patterns is 1.56% and 0.058%. The observations overlap. These are split descriptions without a new selection test. [Threshold path](tables/atlanta_gate.csv) · [Exact dates and chance](tables/split_paths.csv)
- Five out of five large downside calls looks stronger than it is. Conditional chance was **18.75%**. Four out of four Q1 downside calls had 4.69% chance and q = 0.424. NY’s five active calls were all opposite, a 4.17% all-wrong pattern. No sign reversal or new filter follows. [All small cases](scorecard.md#small-samples-with-one-outcome-throughout)

**How much depends on the poll supplier?** On 60 growth releases with a second poll, identical actual and identical clock, 22 surveys differed. Six would change the beat, exact or miss classification, including one outright reversal on 29 April 2021. Since 2022 four of 20 polls differed, yet **all 20 realised surprise signs agree**. That checks the labels behind the recent run. It does not guarantee that the same gaps would clear the gate. The scores use the frozen source order throughout. [Alternative survey by date](tables/alternate_polls.csv) · [All seven sensitivity counts](tables/survey_sensitivity.csv)

**Prices did not consistently follow either model.** From prior close to release, the raw Atlanta direction aligned with TY in 20/47, DX in 25/47, USDJPY in 28/50 and the S&P proxy in 23/50. Corresponding NY counts were 4/10, 6/10, 5/13 and 9/13. On nine Atlanta updates where date and rounded value matched an intraday calendar, the pre-release move aligned in 4/7 TY, 3/7 DX, 5/9 USDJPY and 2/9 S&P observations. These timestamps are proxies. [All updates](tables/gdp_follow.csv) · [Drift from dated inputs](tables/gdp_from_input.csv)

**Growth and rates can disagree within a single release.** On Atlanta’s correct calls, median signed +30 moves were −6.84 price bp in TY, −0.7 in DX, −4.6 in USDJPY and +4.1 in the S&P proxy. On wrong calls they were −0.02, −7.3, −2.1 and −0.6. The GDP price surprise opposed growth on **11/16** correct calls with TY quotes. TY aligned on only three of those eleven, median −10.05. Only three of the remaining five had a reinforcing price surprise and two had no matched deflator poll. This attribution is retrospective. All four 2026 releases shared a timestamp with core PCE. So will 28 January. [Co-releases](tables/gdp_attribution.csv) · [Response by companion release](tables/gdp_packet_split.csv)

## Which relationships broke?

The first and second halves are fixed by release year. The table gives right / calls, then wrong. Exact results explain the difference. These are changes across predefined samples, without dating a structural break inside either half.

| Relationship | Through 2018 | Since 2019 | What disappeared |
|---|---:|---:|---|
| Cleveland → CPI m/m | 18/36, 4 | 20/61, 21 | Sign advantage and MAE saving |
| Cleveland → core CPI y/y | 17/36, 7 | 19/56, 23 | Sign advantage and MAE saving |
| Cleveland → core PCE m/m | 9/35, 3 | 7/62, 19 | Sign advantage |
| Cleveland → core PCE y/y | 7/18, 0 | 14/58, 14 | Sign advantage |
| Core CPI news → core PCE m/m | 15/62, 11 | 11/54, 15 | Sign advantage |

The [complete break list](scorecard.md#every-lost-edge) includes early versions, gasoline, individual sides and the exact date ranges. [Every affected call](tables/break_dates.csv) and [every comparison](tables/breaks.csv) include lesser deteriorations. In particular, the Cleveland monthly core downside record slipped from 15/35 with six wrong to 13/32 with thirteen wrong. The aggregate masks that loss.

## Was inflation already priced?

For monthly core CPI, TY drift aligned with the Cleveland call 44/97 times, DX 47/97, USDJPY 47/100 and S&P 44/99. TY’s median signed +30 move was −1.3 price bp after aligned drift and +5.7 otherwise. A right call got +5.35 versus −14.71 on a wrong one, against an ordinary absolute move of 12.4. Even the right cases were small relative to the misses. The S&P response on right calls changed from +10.6 at +30 to −3.2 by the close. For core PCE m/m the TY +30 medians were −2.42 right and +1.92 wrong.

The prior close may predate a daily nowcast. Restricting the window to the **last five minutes** before core CPI gives 33/99 TY moves aligned, 47/99 DX, 43/102 USDJPY and 50/100 S&P. Flat quotes count as unaligned. From the first 00:05 NY observation after the date bound, USDJPY aligned 48/101 and S&P 30/72. These proxies do not capture the precise moment an estimate became public.

For inputs with an observed release time the interval can be much longer. From the last eligible pressure release to core CPI, spot USDJPY aligned 60/104 and the S&P proxy 45/99. From the last upstream CPI or PPI release to core PCE the counts were 52/119 and 61/109. These span more than two sessions and include other news. No long futures return is spliced across a possible contract change.

There is little consistent advance alignment. The poll seems to contain most of the inflation inputs. Prices alone cannot establish how much respondents revised forecasts, how accounts were positioned or how an isolated component would have traded. [Every instrument and horizon](markets.md) · [Input-specific pre-moves](tables/pricing.csv) · [Actual versus opposing companion surprise](tables/co_release.csv)

The probabilities also lag changes in performance. The average walk-forward probability for monthly core PCE was 29.6% against a realised 16.5%. Atlanta’s was 52.4% against 65.4%. Neither historical fraction supplies a current probability in the absence of an actual poll. [Calibration](tables/calibration.csv)
