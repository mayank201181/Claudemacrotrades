# The survey is still the best starting point

**Nine releases have a current calendar forecast. None clears the preselected test.** Two secondary US rules qualify historically and both point below. Dallas has the stronger record. Chicago has the larger gap between the rule's record and what could be known on Saturday. Neither reliably translates into a first-hour rates move.

- **Dallas** at 6.5 is the clearer numerical discrepancy. The level rule gives 3.88. Its 30/36 hit rate improves on 26/36 from simply saying below. One calendar supplies the current forecast.
- **Chicago** at 55.9 looks high against a regional estimate of 55.08. The downside reading survives the alternative 56.6 survey. Monday's Dallas print can remove it. The survey would have to fall substantially for this rule to point up.
- **Claims** shows the reverse problem. Treasuries respond to the surprise. The week, state and payroll rules do not reliably predict it.
- **Korea** has no recoverable current survey. Workdays and base effects can explain much of the change against a seasonal baseline. Little survives against a live forecaster's benchmark.

[Week sheet](brief.md) · [Rule-by-rule results](#the-33-survey-rules) · [Market reactions](#which-releases-moved-markets) · [Limitations](completeness.md)

## What was tested

The [plan](frozen.md), rule definitions and [engine](code/lean_engine.py) were committed together in [0ce586b](https://github.com/mayank201181/Claudemacrotrades/commit/0ce586bdd63dadc3c7b35af7f1b759f38b37656c) before scoring. The highest-ranked rule was fixed by release. Only an active A in that slot can set the headline. A secondary A is a finding about the rule. Moving it into first place after seeing the results would give this week the benefit of hindsight.

- The target is the first headline minus its forecast. A smaller deficit is above. A higher claims count is above. Use forecasts published by the [26 December 04:55 UTC cutoff](tables/calendar.csv) and the historical archive's release-specific survey. A calendar value can change between Saturday and the release. Historical panels do not identify the exact Saturday consensus or its participants.
- Walk forward from 2010 where possible. Require strictly earlier prints, lagged means and scales, a minimum history and a correction **greater than half its own prior SD** in absolute value. Leave the survey unchanged on silent dates. Compare MAE on every eligible date, including zeros for abstentions. [Input clocks](tables/input_clocks.csv) and [current readings](tables/live_inputs.csv) use UTC. The period column is the target period.
- The 10,000 within-year shuffles keep decision times, signs and abstentions fixed. **215 comparisons** share one Benjamini–Hochberg 10% threshold, including 64 full tests and 151 small subsets. Ten clear it. Of the 33 survey rules, 32 produced calls and only two clear it. Other passes concern seasonal baselines. No repeat rule clears it. A shuffle p is the probability of at least as many hits under that null. It is different from the current probability of a correct sign.
- The [source audit](README.md) records additional archived observations found after freezing. These change coverage and trailing inputs. The final scores use one common rebuild. Price screens, survey substitutions and counts by available input set are diagnostic. They cannot change a grade.

## Where the evidence matters

### Chicago and Dallas

**The forecasts are high relative to the level of the regional surveys. Their latest changes tell a much weaker story.** New York printed 15.9 against 10 and Philadelphia 2.3 against 12. Richmond was 4 and Kansas City composite 14. The [16 December flash](tables/asia_context.csv) was 52.2 versus 54.0, confirmed on two feeds despite the staged blank. The regions are stronger than their own trailing means in aggregate. Their strength still falls short of what 55.9 implies for Chicago.

| Calendar forecast | Unshrunk level | Correction before cutoff | Half SD | Adjusted estimate | Same-side correct · smoothed probability |
|---|---:|---:|---:|---:|---:|
| Dallas 6.5 | −3.97 | −2.62 | 1.06 | **3.88** | 25/30 · 81.3% |
| Chicago 55.9, five inputs | 52.63 | −0.82 | 0.50 | **55.08** | 25/39 · 63.4% across all input sets |
| Chicago 55.9 if Dallas is 6.5 | 52.74 | −0.79 | 0.50 | **55.11** | Same historical rule |
| Chicago 56.6 if Dallas is 6.5 | 52.74 | −0.97 | 0.50 | **55.63** | Same historical rule |

- **Dallas.** Across 61 eligible dates the survey MAE falls from 7.16 to 6.26. The rule called 36 times, 30 below. It was 22/28 in 2016–20 and 8/8 in the later five observed years, with only 19 eligible later dates. The historical survey is available on 73 of 143 prints. On dates with exactly today's five components the record is 17/20 and 13/15 on downside calls. The full test has p = 0.0004 and q = 0.0123. The current 6.5 comes from Myfxbook alone. The separate seasonal baseline of 4.9 also produces a negative correction. A survey at or below 0.274 removes the survey downside.
- **Chicago.** MAE falls by just 0.037 point in 2010–18 and 0.274 in 2019–26. The full test has p = 0.0001 and q = 0.0043. On the 118 calls, staying always above would have scored 66. The model gets 77. It gets 63/104 excluding 2020–21. On 76 calls matched to [Investing](tables/survey_sensitivity.csv), keeping the original signs gives 54 wins against ForexFactory and 52 against Investing. Only two error signs reverse. This check holds the decision fixed.
- **Information timing.** The two early Chicago rules stop 96 hours before release. The late rule uses whatever has actually been published. With all six inputs the late rule scored 55/71 overall and 16/17 below. With the same five as today it scored 4/11 and 2/4 below. That is a comparison across different dates. Availability is correlated with the calendar and archive coverage. The counts cannot identify Dallas's incremental value. Full and partial sets are [listed separately](tables/regional_coverage.csv).
- **How much Dallas changes Chicago.** On the same 71 dates with six inputs, [removing Dallas alone](tables/regional_inputs.csv) preserves 69 of the calls, including 16 of 17 below. Only July 2016 and March 2020 lose their original signals. The median absolute change in the correction is 0.096 PMI point. The better six-input record mostly reflects which dates had complete data. The calculation keeps the original survey, scales and half-SD threshold fixed. It measures sensitivity of existing calls and says nothing about accuracy on dates when the original model abstained.
- **Which print matters now.** Dropping Philadelphia alone takes the Chicago correction from −0.819 to −0.494, just inside the 0.496 threshold. Dropping any other available input leaves the downside intact. At 56.6 even Philadelphia can be omitted without losing the signal. Dallas’s own downside survives every single omission at 6.5, with corrections ranging from −3.11 to −2.28 against a 1.06 threshold.
- **What could change.** At 55.9 the Dallas threshold is 20.954, so 21.0 at published precision removes the negative signal. At 56.6 the cutoff is 29.544, or 29.6 at published precision. No Dallas value can generate an upside signal against either forecast given the three-SD cap. With Dallas at 6.5, the Chicago survey would need to drop below 50.75 to generate upside or to 54.72 to remove downside. [Scenario grid](tables/chicago_scenarios.csv) and [offline calculator](code/update_week.py).
- **Calibration and skew.** Earlier downside calls carried average stated probabilities of 69.6% for Dallas and 46.1% for Chicago, against realised rates of 83.3% and 64.1%. Downside Brier scores were 0.164 and 0.250. Chicago's current 63.4% is a smoothed full-history frequency. It has little direct calibration for this Saturday. Median absolute misses when predicting below were larger on errors than successes in both cities, 7.2 versus 4.6 points in Dallas and 3.4 versus 2.6 in Chicago. [Calibration](tables/calibration.csv) · [Surprise sizes](tables/directions.csv).
- **Year-end.** Chicago's December-window calls were 6/10, and survey MAE increased from 3.44 to 3.50. The three year-end downside calls were wrong on 29 Dec 2011 and 28 Dec 2018 and right on 29 Dec 2023. Dallas was 3/3 below on 31 Dec 2018, 27 Dec 2022 and 29 Dec 2025. Its within-year chance probability was **36.4%**. A secondary report of 86 gross November Boeing orders lacks primary verification. The 45 deliveries are separate. There is no complete dated December order series.

### Japan

**The size of the bias adjustment determines the IP sign.** The November manufacturers' plan is +3.9% m/m. METI's reported adjustment puts it at +2.3%. The last 60 paired plans missed high 57 times, averaging 3.415 points too high, giving **+0.485%** under the frozen correction. Applying both adjustments would count the bias twice. At the 1.2% survey the shrunk miss is −0.179 point, inside the 0.219 threshold. The 1.3% alternative is inside too.

- The Japan export miss, +11.5% versus +15.1%, gives the one mechanical negative. Its 40/72 is just one win above always below. MAE improves in both halves but deteriorates slightly outside the pandemic years. The flash at 53.7 versus 53.5 is a small offset. Honda's domestic production fell 2.2% y/y while global output rose 24.6%. Registrations excluding minis fell 2.6%. The national production total is unverified.
- Retail expectations already imply a deceleration from +3.6% on the October first print. Watchers fell from 46.1 to 45.7 and confidence from 35.0 to 34.5. The implied 3.34% sales rate is inside the rule's band against both forecasts. The household rule raises MAE in both halves. The −0.1% chain print has only six earlier observations and too few prior corrections to score.
- [Japan audit](asia_notes.md) documents the original +3.6% against the staged +3.7% previous field, and the first −1.6% IP print against −1.4% revised. A later plan history disagrees in 86 of 91 overlaps. The gaps stay open.

### China

**The physical indicators disagree, and December's calendar provides little reason to override the surveys.**

- Earlier releases in December refer mostly to November. IP 4.6% versus 5.0%, retail 0.5% versus 0.7%, fixed investment −8.9% versus −8.3% and a $117.54bn trade surplus versus $122bn all missed. Private manufacturing was 51.6 versus 51.4 and services 51.4 versus 50.7. The two activity means are −0.21 and −0.01 SD. The private services beat largely offsets the hard data for non-manufacturing.
- [Transport releases](tables/asia_logistics.csv) through 20 December average −1.48% y/y. Rail and containers rose 1.92% and 4.38%, trucks and port tonnage fell 6.34% and 5.87%. Korea's China-bound exports rose 129.2%. The global semiconductor contribution does not identify the destination mix. Joint physical scores fail against both surveys. The longer, revised customs versions also miss the pooled threshold.
- [Steel, energy and cars](tables/asia_context.csv) do not line up. Early key-mill output rose 0.5% from late November. Weekly hot metal was down about 0.9% y/y and furnace utilisation fell 0.53 point. Power coal burn rose 4.1% on the coast and 18.4% inland, with heating a confounder. Car retail was −15% y/y but +18% against the equivalent November dates, wholesale −5% y/y. Earlier private surveys are usable. December EPMI could not be verified.
- [December has 23 workdays](tables/asia_holidays.csv), the same as last year. Through the 20th there was one fewer, through the 25th the counts were equal. The Lunar New Year is 37 days from month-end against a historical median of 36. Manufacturing missed in 10 of 17 Decembers, with mean error −0.106 against a 0.211 threshold. Non-manufacturing split 4/4, and its mean of −0.213 reflects a −4.2 miss in 2022. Its same-month rule scored 82/100 against a naive seasonal baseline but just 5/11 against surveys and worsened MAE in both survey halves.

### Initial claims

**All six most recent final Saturdays missed low. The wider history offers much less support.** For reference years 2020–25 the misses were 45k, 7k, 26k, 15k, 11k and 20k. Across 20 [final Saturdays](tables/same_calendar.csv) there were 12 below, seven above and one exact. Mean −11.3k, median −8k. The mean misses the 14.7k gate. Six consecutive misses would occur 1.6% of the time under independent fair signs if the six dates had been chosen in advance. That run was noticed afterwards and is descriptive. The actual frozen holiday downside subset scored 2/6, p = 0.881.

- The dated [state archive](tables/state_clocks.csv) ends with the 10 December publication. It cannot supply non-estimated state pairs for the 19 December week. Historically 172/302 is better than always below at 160, but state breadth increases MAE in both halves and misses the joint threshold.
- The latest [ADP pace](tables/us_first_prints.csv) is +4.75k per week over four weeks to 5 December. Its signal is above because the pace is low relative to its own short history. The comparable upside calls were 0/4. Always below scored 15/19 across ADP calls. The next release is too late for the fixed five-day cutoff.
- The current forecast implies a 9k rebound against the latest first print or 4k using the other calendars. [17 December reporting](https://github.com/448776129/news-aggregator/blob/55db39372964ca02da1e4af91f8e8fb916b96576/data/2026-12-17/finance.json) at 22:41 Singapore and the [23 December report](tables/us_first_prints.csv) flag disrupted filings. Six states used estimates in the 17 December report. The later account names at least 17 states affected by system disruptions. Catch-up could defeat the familiar year-end pattern. Repeating the previous surprise gets 221/392, yet raises MAE from 22.13k to 24.96k and has q = 0.175.

### Korea

**Removing the survey makes the partial-month and base-effect rules look exceptionally good.** The difference is visible even on the same vintage class. Keep the [first issues, later readings and calendar proxies](krin_notes.md) separate.

- Exports were +83.4% in days 1–10 and +83.5% in days 1–20. The latter had 15.5 versus 16.5 workdays and December has 24 in both years. The constant daily pace estimate is 1.835 × 16.5 / 15.5 − 1 = **95.34%**. Semiconductors rose 237.3%, contributed 64.31 percentage points and left ex-chip growth at 26.34%. DRAM export prices rose 1.99% m/m after 5.52%. Broad export price inflation slowed from 36.7% to 30.7%.
- The day-20 first issue scored 7/10 against surveys in a single year. Every one of those ten outcomes beat the survey, giving p = 1 under the within-year sign test. Downside calls were 0/3. Against the **103.9% seasonal baseline** the rule points below, with 5/5 overall and 2/2 below, smoothed 75%. Full p = 0.0134, q = 0.175. Do not transfer that probability to a survey.
- The revised day-20 series is a warning. It gets **57/57** against seasonal forecasts and **26/50** against surveys, where always above was 30/50. Fourteen of 18 overlapping worldwide customs growth rates differ by vintage. Calendar days alone score 39/50 against seasonal and 32/62 against surveys. Equal workdays make the calendar rule silent now.
- CPI rolls to **2.56%** y/y against a 2.70% seasonal baseline. The correction of −0.035 point is inside a 0.037 threshold. The rule gets 44/52 against seasonal forecasts but 22/52 against surveys, including ten exact ties. The won strengthened 0.75% on average against USD through day 24. KRW Brent fell 4.09% through day 17. Matched petrol and diesel fell 2.17% and 1.91%, while the median of 70 matched produce lines rose 8.71% m/m. These are different windows and weights. Neither currency nor fuel clears both survey tests. The seasonal fuel signal also falls just short today.
- [Cash equities close after 30 December](krin_notes.md). The 4 January reopening is beyond both event windows. No KOSPI return is carried over.

### India and US goods

**India's festival count looks strongest in the direction opposite this month's flag.** Diwali moved from 20 October 2025 to Sunday 8 November 2026. The rule got 8/8 on past positive calls, 5/7 on negative calls including one tie. For the negative side p = 0.314. Across 15 calls it got 13 right and six large surprises right against zero large errors, p = 0.0206 and q = 0.212. It points to 4.88% against 5.5%. November had 21 weekdays versus 20 a year earlier. A material production drag requires shutdowns beyond the Sunday itself.

- The [new core index](krin_notes.md) rose 4.5%, down from October's initial 10.9% and subsequent 11.6%. Electricity contributed 3.32 points and growth outside electricity was about 1.69%. Electricity's weight is 30.93% in core against 10.87% for electricity and gas in IIP. Energy met rose 10.65% after 21.04%, and rail freight rose 3.63%. Counting the power data again would overstate independent confirmation. IIP rebased in April and core in June. The core bridge gives 4.23% before shrinkage, momentum 6.8%. Both fall inside wide bands.
- The **advance goods** import-price shock was +0.8% m/m versus −0.4%. The negative correction of $7.0bn would widen the deficit to about $155bn. It scores 42/78 versus 48/78 always below and increases MAE even outside 2020–21. November retail was flat as forecast. October's broad deficit was $120.3bn versus $119.4bn. That rule also points below but loses its early error reduction later. The three year-end import downside calls were right on 29 Dec 2021, 28 Dec 2023 and 27 Dec 2024. Their p was 0.248 and q 0.875.

<!-- generated evidence tables -->

## The 33 survey rules

Each group begins with its fixed reference. **Now** is the mechanical direction at the frozen gate. A dash means no usable input, scale or current survey. **MAE** compares the survey with the corrected survey on identical eligible dates. The two halves show hits and calls in chronological order. **Big** counts correct and wrong signs on surprises at least one trailing SD from the survey. **Ex** reruns training and scoring without 2020–21. All counts include exact outcomes as non-hits.

An A needs lower MAE in both halves and q ≤ 0.10. B fails one hurdle. C is descriptive, including fewer than 20 calls or fewer than five in either half. D has more wrong signs than correct ones. “MAE early” or “MAE late” flags the failed half. “q” flags rejection at the single pooled threshold. A historical pass still has to clear today's gate and the reference rule.

| Release · input | Now | Grade | Right | MAE before → after | Early · later | Big R/W | Ex | q | Decision |
|---|---|:---:|---:|---:|---:|---:|---:|---:|---|
| **JP IP · Plans** | none | D | 35/75 | 1.192 → 1.229 | 20/37 · 15/38 | 14/10 | 26/60 | 1 | More wrong than right |
| JP IP · Exports | below | B | 40/72 | 1.178 → 1.15 | 25/41 · 15/31 | 12/9 | 31/62 | 0.7649 | q |
| JP IP · Flash | none | C | 39/74 | 1.18 → 1.21 | 16/33 · 23/41 | 11/6 | 31/61 | 1 | MAE both, q |
| **JP sales · Households** | none | D | 38/95 | 0.91 → 1.134 | 24/55 · 14/40 | 14/12 | 39/92 | 1 | More wrong than right |
| JP sales · Confidence | none | D | 50/115 | 0.91 → 0.95 | 28/63 · 22/52 | 17/15 | 48/107 | 1 | More wrong than right |
| JP sales · Chains | — | C | — | — | — · — | — | — | — | Too little history |
| **CN mfg · Activity** | none | D | 41/94 | 0.449 → 0.464 | 15/43 · 26/51 | 5/7 | 33/81 | 1 | More wrong than right |
| CN mfg · Transport + Korea | none | D | 1/5 | 0.36 → 0.419 | — · 1/5 | 0/1 | 4/10 | 1 | More wrong than right |
| CN mfg · Calendar | none | C | 41/73 | 0.482 → 0.539 | 21/43 · 20/30 | 9/4 | 43/84 | 0.4353 | MAE both, q |
| **CN non-mfg · Activity** | none | D | 7/23 | 1.156 → 1.26 | 3/16 · 4/7 | 1/3 | 15/32 | 1 | More wrong than right |
| CN non-mfg · Transport + Korea | none | D | 2/6 | 0.467 → 0.609 | — · 2/6 | 0/0 | 4/10 | 1 | More wrong than right |
| CN non-mfg · Calendar | none | C | 5/11 | 0.937 → 1.387 | 1/5 · 4/6 | 0/0 | 16/24 | 1 | Thin, MAE both, q |
| **Chicago · NY + Philly** | none | C | 56/109 | 3.818 → 3.846 | 30/56 · 26/53 | 21/19 | 51/98 | 1 | MAE late, q |
| Chicago · Changes | none | C | 67/131 | 3.818 → 3.876 | 40/70 · 27/61 | 22/26 | 60/108 | 1 | MAE late, q |
| Chicago · Levels, late | below | A | 77/118 | 3.818 → 3.67 | 36/61 · 41/57 | 32/14 | 63/104 | 0.0043 | **Pass** |
| **Claims · Week** | none | D | 176/365 | 22.176 → 25.831 | 116/258 · 60/107 | 37/42 | 211/429 | 0.9501 | More wrong than right |
| Claims · State breadth | — | C | 172/302 | 29.396 → 46.186 | 123/222 · 49/80 | 38/22 | 153/297 | 0.5165 | MAE both, q |
| Claims · ADP | above | C | 11/19 | 7.125 → 7.043 | 11/19 · — | 2/2 | 11/19 | 1 | Thin, q |
| **KR exports · Day 20** | — | C | 7/10 | 5.882 → 5.693 | 7/10 · — | 6/2 | 7/10 | 1 | Thin, q |
| KR exports · Workdays | — | C | 32/62 | 2.752 → 2.764 | 14/29 · 18/33 | 12/7 | 26/45 | 1 | MAE late, q |
| KR exports · Export prices | — | C | 34/64 | 2.604 → 2.746 | 17/31 · 17/33 | 8/3 | 24/44 | 0.6252 | MAE both, q |
| **KR CPI · Base roll** | — | C | 22/52 | 0.197 → 0.199 | 17/33 · 5/19 | 11/7 | 19/44 | 1 | MAE late, q |
| KR CPI · KRW Brent | — | C | 36/74 | 0.192 → 0.193 | 20/47 · 16/27 | 16/8 | 37/70 | 0.7709 | MAE early, q |
| KR CPI · Won | — | C | 34/63 | 0.192 → 0.191 | 19/36 · 15/27 | 12/6 | 23/49 | 0.5067 | MAE late, q |
| **IN IIP · Core** | none | C | 23/42 | 1.896 → 2.016 | 21/38 · 2/4 | 7/7 | 28/55 | 0.5886 | Thin, MAE both, q |
| IN IIP · Momentum | none | D | 11/29 | 1.806 → 2.105 | 11/29 · — | 4/8 | 19/43 | 1 | More wrong than right |
| IN IIP · Diwali | below | C | 13/15 | 1.938 → 1.841 | 7/8 · 6/7 | 6/0 | 10/12 | 0.2119 | Thin, q |
| **Dallas · NY + Philly** | none | B | 19/31 | 6.896 → 6.574 | 12/17 · 7/14 | 4/1 | 18/28 | 0.6858 | q |
| Dallas · Levels | below | A | 30/36 | 7.162 → 6.262 | 22/28 · 8/8 | 9/1 | 30/36 | 0.0123 | **Pass** |
| Dallas · Changes | none | C | 23/35 | 6.955 → 6.529 | 19/26 · 4/9 | 8/2 | 21/33 | 0.5441 | MAE late, q |
| **US goods · Import prices** | below | C | 42/78 | 5.711 → 5.796 | 18/40 · 24/38 | 20/10 | 35/61 | 1 | MAE both, q |
| US goods · Retail | none | D | 29/60 | 5.714 → 5.797 | 21/41 · 8/19 | 10/16 | 29/64 | 1 | More wrong than right |
| US goods · Broad trade | below | C | 30/57 | 5.714 → 5.908 | 14/24 · 16/33 | 11/10 | 29/49 | 0.9501 | MAE late, q |

### Controls and small samples

The unbiased control issues no call. Its three counts are actuals above, below and exactly on forecast. Repetition requires an adjacent surprise and passes through the same half-SD gate. The MAEs in the last column use the repeat rule's eligible set. [Same-date comparisons](tables/comparisons.csv) additionally match each model to constant directions and the repeat rule on its own call dates.

| Release | Above / below / exact | Survey MAE | Repeat correct | Survey → repeat MAE |
|---|---:|---:|---:|---:|
| JP IP | 81 / 118 / 4 | 1.193 | 49/116 | 1.193 → 1.78 |
| JP sales | 100 / 95 / 8 | 0.91 | 49/116 | 0.91 → 1.367 |
| CN mfg | 76 / 98 / 20 | 0.515 | 30/67 | 0.515 → 0.758 |
| CN non-mfg | 37 / 48 / 8 | 1.285 | 9/27 | 1.285 → 1.954 |
| Chicago | 99 / 103 / 1 | 3.818 | 65/133 | 3.818 → 5.465 |
| Claims | 372 / 481 / 26 | 22.114 | 221/392 | 22.131 → 24.962 |
| KR exports | 64 / 56 / 4 | 2.833 | 33/62 | 2.804 → 3.892 |
| KR CPI | 48 / 54 / 19 | 0.189 | 35/65 | 0.191 → 0.244 |
| IN IIP | 62 / 56 / 3 | 1.945 | 16/40 | 1.977 → 2.917 |
| Dallas | 26 / 35 / 0 | 7.162 | 19/30 | 5.919 → 7.626 |
| US goods | 43 / 71 / 0 | 5.577 | 36/71 | 5.661 → 8.07 |

- [All calls and abstentions](tables/walk.csv) include past-only probabilities, headroom and surprise scales on eligible dates. [Detailed scores](tables/scores.csv) include both halves, split years, calls-only MAE and the full non-pandemic replay. [Same calendar windows](tables/calendar_splits.csv) also hold the 2018 cutoff fixed across releases.
- [Every small subset](tables/thin_cases.csv) includes date, direction, outcome, n, hits, shuffle p and pooled q. Overlapping subsets can contain the same dates. No small survey subset passes. The two small passes are conditional on a seasonal baseline, large downside calls in Korean CPI and Dallas. Neither is a survey result.
- [All shuffle tests](tables/placebo.csv) include repeat, seasonal and revised-vintage exercises in one family. A missing test means no directional observations. [Scores by year](tables/by_year.csv) reveal concentration that two half-sample counts can hide.

## Which releases moved markets?

**Claims moves ten-year futures. China manufacturing has a clearer first-hour signal in AUD than CNH. Japan IP and retail do not reliably move the yen on this clock.** Even on 120 IP dates without retail nearby, the yen rose 0.021% on 24 beats and 0.018% on 45 misses. All 72 AUD hours with a non-manufacturing survey also contained manufacturing. Attribution to services alone is impossible.

The first four columns of returns below are **raw signed market moves**, with counts in parentheses. Above and below require more than half a trailing SD. Near is the middle band. The matched event and ordinary columns compare **median absolute** moves at the same clock. The last column gives absolute holiday versus other moves on **all** releases, adding unquoted dates once. Holiday means 24 December through 2 January on the publisher's calendar.

Currencies are local appreciation against USD. TY ticks are 1/64, JGB ticks 0.01 point, cash US ten-year changes basis points, all others percent. DX is the dollar index future. Closes use the last completed close through the first eligible close on release day or the following calendar day. Noon NY is a separate Fed fixing. A missing window is never zero.

| Release · market | Above (n) | Below (n) | Near (n) | Ordinary (n) | Matched abs · ordinary abs | Holiday abs (n) · other abs (n) |
|---|---:|---:|---:|---:|---:|---:|
| JP IP · JPY 60m | +0.031 (50) | +0.012 (82) | −0.004 (95) | +0.015 (239) | 0.072 · 0.069 | 0.079 (19) · 0.069 (220) |
| JP IP · JGB close | +2 (45) | −1 (71) | 0 (73) | +1 (201) | 9 · 10 | 14 (17) · 9 (184) |
| JP sales · JPY 60m | −0.005 (67) | +0.01 (65) | +0.01 (95) | +0.015 (239) | 0.066 · 0.069 | 0.079 (19) · 0.064 (220) |
| JP sales · JGB close | +4 (56) | −2 (54) | +2 (79) | 0 (201) | 9 · 11 | 14 (17) · 9 (184) |
| CN mfg · AUD 60m | +0.112 (18) | −0.019 (28) | +0.029 (85) | +0.031 (139) | 0.102 · 0.086 | 0.044 (8) · 0.108 (154) |
| CN mfg · CNH 60m | +0.044 (14) | −0.014 (19) | +0.015 (71) | +0.002 (104) | 0.06 · 0.047 | 0.027 (5) · 0.06 (99) |
| CN mfg · Copper CFD 60m | +0.119 (16) | −0.067 (18) | −0.02 (65) | +0.026 (97) | 0.194 · 0.24 | 0.114 (6) · 0.197 (93) |
| CN mfg · Copper close | +0.525 (18) | −0.317 (28) | −0.023 (85) | −0.189 (139) | 0.991 · 0.709 | 1.471 (7) · 1.063 (157) |
| CN mfg · HSCEI close | +0.613 (20) | −0.195 (29) | +0.039 (97) | −0.13 (155) | 0.974 · 0.784 | 0.987 (11) · 1.058 (172) |
| CN non-mfg · AUD 60m | +0.037 (11) | −0.031 (9) | +0.035 (44) | +0.014 (72) | 0.073 · 0.081 | 0.047 (6) · 0.096 (158) |
| CN non-mfg · CNH 60m | +0.022 (11) | −0.013 (9) | +0.027 (43) | −0.008 (71) | 0.055 · 0.049 | 0.027 (5) · 0.046 (104) |
| CN non-mfg · Copper CFD 60m | +0.054 (11) | −0.072 (8) | +0.023 (42) | +0.011 (69) | 0.186 · 0.288 | 0.114 (6) · 0.2 (96) |
| CN non-mfg · Copper close | −0.139 (11) | −0.132 (9) | −0.246 (43) | −0.216 (72) | 0.841 · 0.612 | 1.539 (6) · 0.848 (158) |
| CN non-mfg · HSCEI close | −0.116 (12) | −0.173 (10) | −0.027 (51) | −0.31 (82) | 0.955 · 0.825 | 0.86 (7) · 1.19 (184) |
| Chicago · TY 60m | +1 (74) | +2 (64) | +2 (78) | +1 (228) | 5 · 4 | 2 (19) · 5 (209) |
| Chicago · DX 60m | +0.005 (73) | −0.005 (63) | −0.006 (77) | 0 (213) | 0.091 · 0.095 | 0.085 (18) · 0.091 (197) |
| Chicago · US10Y close | −0.35 (80) | −2.05 (66) | −1.2 (81) | −0.7 (239) | 2.8 · 3 | 2.1 (19) · 2.9 (220) |
| Chicago · DXY close | +0.051 (80) | −0.012 (66) | −0.022 (81) | +0.087 (239) | 0.271 · 0.269 | 0.204 (19) · 0.272 (220) |
| Claims · TY 60m | +3 (202) | −4 (255) | 0 (528) | +1 (997) | 7 · 5 | 5 (26) · 7 (971) |
| Claims · DX 60m | −0.025 (190) | +0.013 (242) | +0.005 (509) | 0 (934) | 0.095 · 0.075 | 0.076 (26) · 0.097 (915) |
| Claims · US10Y close | −1.75 (208) | +1.2 (268) | −0.2 (548) | 0 (1035) | 3.6 · 3.4 | 2.9 (27) · 3.6 (1009) |
| Claims · DXY close | −0.011 (208) | 0 (268) | +0.016 (548) | +0.01 (1035) | 0.292 · 0.26 | 0.311 (27) · 0.292 (1009) |
| KR exports · KRW 60m | −0.109 (3) | — | — | +0.07 (3) | 0.109 · 0.076 | — · 0.109 (3) |
| KR exports · KRW close | −0.213 (11) | — | −0.067 (4) | −0.151 (15) | 0.238 · 0.508 | 0.148 (1) · 0.243 (14) |
| KR exports · KRW noon NY | −0.005 (24) | −0.111 (19) | −0.094 (39) | +0.047 (89) | 0.31 · 0.33 | — · 0.31 (93) |
| KR exports · KOSPI close | +0.261 (24) | +0.278 (21) | +0.071 (53) | +0.052 (107) | 0.624 · 0.58 | 0.52 (8) · 0.645 (104) |
| KR CPI · KRW 60m | — | +0.03 (2) | −0.012 (3) | +0.001 (5) | 0.059 · 0.035 | — · 0.059 (5) |
| KR CPI · KRW close | +0.608 (1) | +0.157 (3) | +0.461 (9) | +0.252 (13) | 0.461 · 0.508 | — · 0.461 (13) |
| KR CPI · KRW noon NY | +0.179 (33) | −0.128 (31) | +0.025 (54) | +0.047 (130) | 0.357 · 0.376 | 0.195 (9) · 0.359 (122) |
| KR CPI · KOSPI close | +0.191 (32) | −0.051 (30) | +0.193 (49) | +0.156 (120) | 0.616 · 0.695 | — · 0.616 (122) |
| IN IIP · INR 15:30 IST | −0.003 (3) | — | −0.124 (9) | −0.014 (12) | 0.185 · 0.138 | 0.212 (1) · 0.196 (20) |
| IN IIP · INR noon NY | +0.089 (23) | −0.082 (18) | −0.038 (76) | +0.015 (129) | 0.156 · 0.164 | 0.211 (1) · 0.156 (139) |
| IN IIP · Nifty close | +0.502 (13) | −0.039 (7) | +0.128 (45) | −0.03 (72) | 0.408 · 0.527 | 0.013 (1) · 0.408 (78) |
| Dallas · TY 60m | 0 (14) | +3 (16) | +1 (28) | +1 (70) | 4 · 3 | 4 (11) · 4 (124) |
| Dallas · DX 60m | −0.011 (14) | −0.01 (16) | +0.015 (28) | −0.01 (70) | 0.057 · 0.064 | 0.046 (11) · 0.057 (124) |
| Dallas · US10Y close | −1 (15) | −2.55 (16) | −2 (30) | −0.5 (73) | 2.6 · 2.5 | 2 (11) · 3.05 (132) |
| Dallas · DXY close | −0.096 (15) | −0.182 (16) | +0.015 (30) | +0.075 (73) | 0.211 · 0.264 | 0.096 (11) · 0.232 (132) |
| US goods · TY 60m | 0 (29) | +1.5 (40) | +2 (36) | 0 (117) | 5 · 4 | 3 (9) · 5 (109) |
| US goods · DX 60m | +0.03 (29) | 0 (40) | 0 (36) | +0.011 (117) | 0.086 · 0.065 | 0.109 (9) · 0.086 (109) |
| US goods · US10Y close | −1 (29) | −0.4 (44) | −0.3 (40) | 0 (125) | 3.6 · 3 | 4 (9) · 3.3 (118) |
| US goods · DXY close | −0.072 (29) | −0.034 (44) | +0.093 (40) | +0.11 (125) | 0.281 · 0.245 | 0.238 (9) · 0.289 (118) |

<!-- end generated evidence -->

### Was the direction already in the price?

**There is no stable post-release advantage from an aligned pre-move.** [Right and wrong medians](tables/market_leans.csv) use the sign of the call and the market response specified before scoring. The [direction split](tables/market_us_directions.csv) isolates the relevant below calls. A positive number here means the move followed the indicated direction. Historical drift is the only positioning proxy. It cannot identify current dealer inventory, survey dispersion or option-implied event risk.

| Downside rule · TY ticks | Pre-hour aligned | Right · wrong (observations) | All calls · ordinary | After aligned · unaligned pre-hour |
|---|---:|---:|---:|---:|
| Dallas levels | 17/29 | +1 (24) · −3 (5) | +1 · +1 | +1 · +1 |
| Chicago late | 20/39 | +2 (25) · −1.5 (14) | +2 · +2 | +1 · +2 |
| Goods imports | 19/28 | +2 (25) · +0.5 (16) | +1 · −1 | +2 · −3 |

**What changes after matching each hour individually.** On correct downside calls, ten-year futures gained more than in their own control hour on 13/24 Dallas dates and 12/25 Chicago dates. Median paired differences were +1 and −1 ticks. On errors they were −2 and −4 ticks. Goods was +3 ticks when right and +3.5 when wrong. The size of the goods move therefore offers little evidence that traders were responding to the forecast error. These paired comparisons use all available controls, prior to the overlap screen.

- **Chicago.** Across both directions, right and wrong calls each have a −1 tick median. Exclude other major US events around the release and the downside-only comparison becomes +2 on 14 hits and −11 on seven misses. Requiring the control hour to be clear as well changes it to +2 on nine hits and −0.5 on four misses. The extreme loss estimate is fragile. On the 42 clear pairs across both directions, TY moved with the rule on 27 in the final five minutes, median +2 against −1 in controls, then only 14 in the next hour, median −1. The earlier 55 minutes had a −0.5 median. This could reflect timestamp differences or earlier dissemination. It does not establish a leak.
- **Dallas.** The comparable clear-event downside response is +1 on 19 hits and −5.5 on four errors. The full-sample one-tick response on a correct call matches the ordinary-hour median. DX is nearly flat on both beat and miss dates. The model is better at predicting the release than the dollar reaction.
- **Claims and goods.** With nearby high-impact releases removed, claims still gives +3, −3 and zero TY ticks on above, below and near surprises. The [matched clear subsample](tables/market_us_screen.csv) has median absolute moves of five ticks versus four on controls. Only 76 of 362 week-rule TY windows have a complete pre-hour. Goods gives zero, +2.5 and +2 on the clear screen, with absolute moves no larger than the ordinary four ticks. A smaller deficit does not produce a reliable rise in yields.
- **Japan retail.** This release does not move markets in a reliable direction on the measured windows. The median yen move on a beat is −0.005% and on a miss +0.010%. Absolute JGB moves are smaller than on matched ordinary days. The IP co-release also limits attribution.
- **Elsewhere in Asia.** On manufacturing activity calls AUD's oriented median was −0.036% after aligned pre-moves and +0.025% otherwise. CNH shows −0.013% and +0.019%. That is consistent with some prior incorporation but the rule itself is wrong more often than right. Yen drift is about a coin toss on both Japanese rules. KOSPI and Nifty medians include other news, sometimes through the next session. The larger Indian equity median on positive surprises has only 13 observations, and absolute moves are smaller than ordinary. The sparse won hours and missing rupee hours cannot establish intraday pricing.
- **Holiday liquidity.** The first hour was quieter for Chicago, claims, goods and the Chinese PMIs. Dallas TY was unchanged at four ticks across all 11 holiday prints versus 124 others. Using only survey dates would suggest seven versus four on five holidays. Japanese JGB close moves were larger, 14 versus nine ticks, but the common holiday yen move of 0.079% was close to the ordinary 0.082%. India has only one holiday observation, without a survey. Korean CPI has no qualifying holiday KOSPI window. These are realised moves with different shock sizes. They do not measure market depth.

See [market clocks, sources and exclusions](market_notes.md), [release-level changes](tables/market_events.csv), [price direction by US rule](tables/market_us_directions.csv) and [the full holiday sample](tables/market_holiday.csv).
