# C58 | The pricing signal breaks where the evidence conflicts

**No live surprise call at 23:40 Singapore, 28 December 2026.** The best new directional result is in manufacturing prices paid. The commodity vote was right **109/169**, but just **22/45** when districts pointed the other way, as they do now. TY cleared costs in the commodity direction on **17/45**, averaging −1.73 ticks. The full set of one-hour windows lost 0.20 ticks after one tick of cost. Most of the response to payrolls and ADP arrives before a 15-minute decision.

- **The two calendars do not describe two survey panels.** All five Myfxbook numbers match the vendor forecast field in a dated Trading Economics capture. The survey field is empty. TradingView’s five numbers are reproducible dated indications. No verifiable panel behind them was found. Do not treat 70k minus 25k as payroll dispersion.
- **Wages have a sample problem disguised as a rounding problem.** All 29 misses at 0.2% came by 2018. Rounding created zero in the available cents history. **Unemployment has a better distributional signal.** Falling initial claims improve the three-way score on 75/110 dates. At the 4.1% calendar level, 79/110 simulated prints are lower. This is sensitive to the state systems issue.
- **The conflict inside the US report matters.** Immediately after hikes, two-year futures sided with wages over payrolls on 9/11 conflicts at one hour. The corresponding unemployment result is sensitive to two dates. When the three European releases beat, EURUSD fell 12/15 in the first hour. The ordinary prior clock fell more on average. The more unusual observation is **17/18** net EURGBP continuations on recent exact core prints excluding 2020–21. Early 10/23. Keep it for replication.
- **What would move the assessment.** A contributor-backed poll, a completed commodity month, the actual sequence in Europe, or evidence that the claims observation is impaired. A forecast grade pertains to the economic statistic. It does not imply a net return.

[Release sheet](brief.md) · [Reaction and controls](reaction.md) · [Coverage](completeness.md) · [Reproduce or update](code/README.md) · [Frozen specification](frozen.md)

## A · Which expectation is usable

The five-way match is too exact to interpret the spread as disagreement among forecasters. The evidence identifies the numbers and fields. It cannot establish a licensing relationship between vendors or prove that no private survey exists.

| Target | TV 26 Dec, reconfirmed 28 Dec | Myfxbook 28 Dec | TE 23 Dec consensus | TE forecast | FF 28 Dec |
|---|---:|---:|---:|---:|---:|
| NFP | 70k | 25k | blank | 25k | blank |
| AHE m/m | 0.3% | 0.2% | blank | 0.2% | blank |
| Manufacturing ISM | 55.0 | 55.5 | blank | 55.5 | blank |
| November openings | 7.75m | 7.30m | blank | 7.30m | blank |
| ADP | 40k | 60k | blank | 60k | blank |

- **Vendor numbers.** [TE capture](https://github.com/hayhahen-ui/Trade.2026/blob/0f0c1ae53810b24bd18b253319d6d99b905408b7/data/economic_calendar_data.json) generated 23 Dec 18:13:46 UTC, archived six seconds later. Manufacturing and services are stamped 4 and 6 January, a day early in each case. This is a field comparison against the named December reports, never a clock match for scoring. The six component values also agree, including 68 for both prices indices, as does 6.5 for Dallas. [Myfxbook capture](https://github.com/QuarkFX/forex-economic-calendar/blob/be1ec905b0a5b4fdf36adae7065e3dd8b9f0ee96/output/myfxbook_21days.json) and [FF capture](https://github.com/QuarkFX/forex-economic-calendar/blob/be1ec905b0a5b4fdf36adae7065e3dd8b9f0ee96/output/forexfactory_21days.json) use their common 28 Dec 01:54:35 UTC commit bound. The [collector](https://github.com/QuarkFX/forex-economic-calendar/blob/be1ec905b0a5b4fdf36adae7065e3dd8b9f0ee96/scripts/myfxbook_scraper.py#L166-L203) copies one field into both forecast and consensus.
- **The fallback changes with availability.** Against a preceding same-event TE capture within 24 hours, Myfxbook matched the model on 22/26 quote-days when TE consensus was empty. It matched the survey field 37/38 times when both fields existed and differed. These counts span only 10 and eight distinct releases. TV matched the model in 2/8 blank cases and the survey field in 8/10 distinct cases. [Daily matches](tables/A_lineage.csv) · [counts](tables/A_lineage_counts.csv).
- **Working indications.** [TV snapshot](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/us_calendar_tradingview_20261226.csv) at about 26 Dec 03:45 UTC. The [28 Dec raw feed](https://github.com/worrawoot-git/economic-calendar/blob/9e365453584bfade99bc40d0ce903eaee9402d4d/data.json), fetched 06:31:57 UTC, has forecast and raw units, no respondent count. Spain 3.7% and Chicago 56.1 are FF indications. Chicago also shows 55.9 TV and 56.6 FXStreet/Myfxbook. C19 and C20 below hold the original 55.9 fixed first. [Side-by-side proof](tables/A_proof.csv) · [all live fields](tables/A_current.csv) · [schedule](tables/calendar.csv).

### When the same provider moved

**C. Prefer the later dated estimate for measurement. No reliable overshoot rule.** Of 114 pairs, 45 were unchanged within the 14-day comparison. Among changes, the last was closer 47 times, first 21, one tie. Exact two-sided p = 0.00219, q = 0.269. In the last week 46 were unchanged. The release passed the new number in the direction of revision 40 times, reversed 27, landed on it once. One-sided p = 0.071, q = 1. No pre-2019 pair was recovered. All 114 later pairs are **2025–26**, so removing 2020–21 changes nothing. There are zero pairs in 2019–24 too.

| Release | 2010–18 pairs | 2019–26 pairs | Last closer / first / tie | Carried / reversed / exact |
|---|---:|---:|---:|---:|
| Payrolls | 0 | 23 | 11 / 7 / 0 | 11 / 7 / 0 |
| Wages | 0 | 23 | 3 / 0 / 0 | 0 / 0 / 1 |
| Manufacturing | 0 | 23 | 10 / 7 / 1 | 9 / 10 / 0 |
| Openings | 0 | 22 | 9 / 3 / 0 | 6 / 6 / 0 |
| ADP | 0 | 23 | 14 / 4 / 0 | 14 / 4 / 0 |

The last visible same-provider quote is the **final proxy**, median 1.06 hours before the print, versus a median interval of 125 hours. Only 45/114 match the reference archive’s final estimate exactly. Among these, the closer test becomes 15/18 versus 3, carry 11/17 versus five with one exact. No cross-provider revision is manufactured. The three wage improvements were 6 Mar, 3 Apr and 4 Sep 2026. Two of those moves predated the last-week comparison. With a tiny sample and an unreliable time series of individual medians, they do not establish direction. [Pairs](tables/A_pairs.csv) · [provider selection](tables/A_providers.csv) · [scores](tables/A_scores.csv) · [archive check](tables/A_final_check.csv).

## B · The new Dallas information

### B1 · A weaker activity index barely moves the probability

**Dated evidence.** The [issue-day extraction](tables/district_prices.csv) uses the 30 Nov and 28 Dec Dallas vintages in [ALFRED](tables/district_queries.csv). The first two rows of the query ledger contain the exact eleven-series URLs, reference months and selection digests. C19 and TV give 28 Dec 15:30 UTC. This confirms the official figures from a dated copy. An issue-day vintage can contain a correction within the day.

| TMOS | Nov first | Dec first | Change |
|---|---:|---:|---:|
| General activity | 6.8 | −1.9 | −8.7 |
| Production | 4.4 | 20.2 | +15.8 |
| New orders | −1.0 | 5.1 | +6.1 |
| Shipments | 11.7 | 16.2 | +4.5 |
| Employment | 11.6 | 8.0 | −3.6 |
| Hours | 15.2 | 10.9 | −4.3 |
| Raw materials / selling prices | 41.7 / 29.4 | 45.8 / 25.7 | +4.1 / −3.7 |
| Wages | 24.3 | 22.8 | −1.5 |
| Delivery times / finished inventories | 14.3 / −3.0 | 8.7 / 4.9 | −5.6 / +7.9 |

[Before, after and stresses](tables/dallas_replay.csv). The C19 update includes activity, production, orders, employment, deliveries and inventories. Price changes enter C58 separately. The quote 6.5 is supported as a vendor forecast with a blank survey. The −8.4 gap is a sensitivity. The activity fall qualifies this month independently.

| Original references | Before Dallas | After Dallas |
|---|---:|---:|
| C19 M at 55, raw correction | −0.057 | −0.156 |
| Calibrated above / exact / below | 52.25 / 0.53 / 47.22% | 52.08 / 0.06 / 47.86% |
| Historical band counts above / exact / below | 96 / 1 / 92 | 92 / 0 / 90 |
| Chicago print for a raw M downside / upside | ≤38.0 / ≥77.0 | **≤40.2 / ≥79.2** |
| C20 secondary Chicago at 55.9, correction | −0.819 | −0.962 |
| Shrunk estimate / probability below | 55.08 / 63.4% | 54.94 / 63.4% |

- **ISM.** The C19 gate is ±0.868. The calibration changes information stage when Dallas arrives. The probability changes little because the update stays in a broad band and uses the later stage’s history. Once Chicago is observed, each index point moves the estimate 0.0446. At FF 56.1 the post-Dallas triggers are **40.4 and 79.4**. At 56.6 they are 40.9 and 79.9. Forcing a Dallas survey of 6.5 gives −0.160 and 40.3/79.3 at original references. Moving the M target to 55.5 gives −0.420 and 46.1/85.1. Neither turns it on. Services at TV 55.3 is −0.201 vs a 1.097 gate, 53.2% above. M enters that update once released. Both inherited first-print ridge references are D on C19’s own assessment. No new headline test.
- **Chicago.** The late rule remains below in the same 25/39 cell. Its smoothed probability is 26/41. Repricing at FF 56.1 gives 55.23 before and 55.09 after. Above about 54.04 the late rule still points down. Its estimate of the unshrunk level is 52.05 after Dallas. The primary C20 rule, 56/109, remains silent. The A grade belongs to the earlier secondary study, q = 0.0043 there. All six contributors gave 55/71 and 16/17 on downside calls, versus 4/11 and 2/4 with five. Omitting Dallas on the same complete dates preserves 69/71 decisions. The three December downside calls across all input counts were wrong in 2011 and 2018 and right in 2023. The six-input subset contains only 2023. Availability changes the composition of the sample. [C20 results](https://github.com/mayank201181/Claudemacrotrades/blob/0f2aefc744891f269ef71faa49b48a39a5ffa1ae/research/c20/verdict.md).

### B2 · National activity more often followed the weak headline

**C.** The rule needs both Texas internals rising and either a fall or an own-poll miss in general activity. There are 20 completed cases plus this month. Fifteen activity declines, 16 misses and 11 overlaps. On activity declines, M missed in 12/15. On Dallas misses, M missed in 10/16. On both, 8/11. That distinction is material given the questionable 6.5.

| National first print | Down / flat / up vs prior first | Miss / exact / beat vs own poll |
|---|---:|---:|
| Manufacturing headline | 13 / 1 / 6 | 14 / 0 / 6 |
| New orders | 12 / 0 / 8 | 3 / 0 / 0 |
| Production | 6 / 0 / 6 | 0 observations |

The headline missed 3/4 through 2018 and 11/16 later, 11/16 excluding 2020–21. Orders missed on 1 Jul 2019, 1 May 2024 and 1 May 2026. Three is the **entire** poll sample. Production is missing a change in eight cases. No adjusted pass. The strong internals do not warrant reversing C19.

All completed reference months are Apr, Jun and Aug 2016, Apr 2018, Apr, Jun, Jul and Dec 2019, Dec 2020, Jul and Nov 2021, Dec 2022, Sep 2023, Apr 2024, Mar, Jun and Nov 2025, Apr, Jul and Sep 2026. [Each release date and value](tables/B2_dates.csv) · [all 240 reference months from Jan 2007](tables/B2_months.csv) · [subsets](tables/B2_counts.csv). For 120 months a required first reading or adjacent change is missing. Another 12 have rising internals but an unresolved activity comparison. Dallas issue-day components start in Feb 2016, with Aug 2018–Feb 2019 unavailable. Earlier cases cannot be ruled out.

## C · Manufacturing and services internals

**The strongest grade is confined to manufacturing prices.** The national headline has no part in these rules. Each component has some historical own forecasts. The price vote uses changes during the reference month. District votes use the sign of each first-to-first monthly change available strictly before the national release. Poll gaps remain unscored. There is no mixing in changes to boost the denominator.

| Component and rule | Grade | Own polls | Right / calls | 2010–18 | 2019–26 | Ex 2020–21 | MAE saved on scaled calls |
|---|:---:|---:|---:|---:|---:|---:|---:|
| M prices, commodities | A | 204 | 109/169 | 66/98 | 43/71 | 96/149 | +0.140 on 169 |
| M prices, districts | B | 204 | 77/130 | 23/34 | 54/96 | 62/107 | +0.084 on 130 |
| M new orders | C | 24 | 13/24 | 1/1 | 12/23 | 13/24 | −0.155 on 12 |
| M employment | D | 113 | 43/93 | 16/36 | 27/57 | 37/80 | −0.093 on 90 |
| S prices, districts | D | 39 | 14/37 | 0/0 | 14/37 | 14/37 | −0.226 on 27 |
| S prices, commodities | D | 39 | 12/26 | 1/2 | 11/24 | 12/26 | −0.251 on 17 |
| S new orders | C | 33 | 0/0 | 0/0 | 0/0 | 0/0 | No eligible vote |
| S employment | D | 34 | 12/32 | 0/0 | 12/32 | 12/32 | −0.268 on 22 |

**What earns the A.** Equal votes from at least three of WTI, gasoline, copper and US hot-rolled coil. In four months there were too few liquid legs. The remaining 200 votes tied 31 times. Direction p = 0.000101, q = 0.0287. The quarter-SD correction cut MAE from 3.576 to 3.436, saving 0.150 early, 0.127 late and 0.128 excluding 2020–21. Removing the two largest savings leaves 0.122. On 96/169 the absolute error improved, p = 0.045, **q = 1**. The directional comparison clears, the size correction has much weaker support. Prior errors scale the correction, so the initial twelve poll errors can support a sign count before they can support an MAE estimate.

- **Today’s exception.** From 30 Nov through the last available close on **24 Dec** the [continuous futures](tables/commodities.csv) moved CL −1.47, RB −0.0162, HG −0.007 and HRC +18 in contract quote units. Steel traded four contracts at that endpoint. The series can contain rolls. Two inputs are energy, and copper barely moved. The provisional vote is –2, implying **−1.17 points** relative to an eventual own survey. One negative leg turning positive creates a tie. Do not apply the offset to the 68 placeholder. November’s first was 70.2 vs 71.4.
- **Districts say the opposite.** NY +12.1, Philadelphia −6.9 and Dallas +4.1 imply +1.17 points. The district vote saves 0.117 early and 0.071 late but fails the pooled adjustment. In the [overlap ledger](tables/C_support.csv) agreement gave 45/60, disagreement 22/45 for commodities, including just 13/31 later. On the latter 31, the commodity adjustment increased MAE by 0.287 points. This is descriptive overlap of the two fixed rules. No third rule or new threshold was fitted. Without a steel vote commodities were right 52/74, with steel 57/95. Contract availability and era overlap.
- **Why a better forecast still struggles.** On those 45 disagreements the signed one-hour TY move, less one tick, averaged **+0.36 ticks on 22 correct calls and −3.74 on 23 incorrect calls**. The median across all 45 was −4.00. On 42 matched clocks, −2.50 compares with +2.21 on ordinary days. Removing the two worst releases, 1 May 2025 and 3 April 2023, leaves −0.35 overall. The later 31 alone go from −1.10 to +1.00 after removing those dates. Excluding 2020–21 leaves −0.04 on 24 later dates. Even the +0.97 net average on 60 agreements turns into −0.48 without 3 Sep 2019 and 3 Oct 2022. These are descriptive contributions to the existing rule. Neither a reversal nor an agreement filter was tested. [Signed windows and controls](tables/C_price_windows.csv) · [splits and deletions](tables/C_price_response.csv).
- **Orders and employment.** Dallas, NY and Philadelphia manufacturing orders all rose, +6.1, +6.0 and +21.9. The 13/24 record and four improvements on 12 scaled dates offer little reason to move the survey. M employment changes −3.6, +6.9 and −6.3 point down. There were 48 wrong vs 43 right and two exact. The sign may still describe the district, but it does not reliably beat forecasts for the national component.
- **Services.** NY and Philadelphia input prices fell 0.9 and 9.1. Districts were wrong 23/37, commodities 14/26. Both made absolute errors larger. Employment is split at −4.9 vs +7.4 before Dallas services. There were 19 wrong, 12 right, one exact. Only Philadelphia supplies the current order change (−6.1), so no two-reporter test is possible despite 33 polls. A shared negative manufacturing cost vote has no demonstrated services analogue.
- **Coverage.** The [regional ledger](tables/district_inputs.csv) combines C19 first components with 786 issue-day price observations. [Component source and clock audit](tables/component_audit.csv) maps the FF archive, C21 employment vintages, dated calendar fields and original releases. No usable numerical US flash PMI **prices or employment** subindex history was recovered. Flash headlines stay out. [All calls](tables/C_dates.csv) · [scores by split](tables/C_scores.csv) · [current votes and timestamps](tables/C_live.csv).

## D · Jobs

### D1 · The wage miss is not caused by one-decimal display

**C at both polls.** The 20-weekday gap and 15th outside the survey week reproduce 53/88 published misses. This December the reference weeks end 14 Nov and 12 Dec. The 15th falls after the latter. Polls other than 0.2 and 0.3 account for eight of the 53 misses in 11 observations. The same-poll comparison is the harder test.

| Monthly poll | Calendar misses | Ordinary same poll | Early / late | Ex 2020–21 | December only | One-sided Fisher p / q |
|---|---:|---:|---:|---:|---:|---:|
| 0.2% | 29/47 | 16/46 | 29/43 · 0/4 | 29/44 | 3/5 | 0.0082 / 0.570 |
| 0.3% | 16/30 | 16/56 | 1/2 · 15/28 | 15/27 | 1/3 | 0.0216 / 0.931 |

- At **0.2**, ten were exact. The conditional sign comparison of 29 misses to eight beats clears (q = 0.076). That is weaker evidence than it looks for a *calendar effect*. It drops ties and ignores the other same-poll months. The same-poll Fisher comparison keeps exacts as non-misses and fails after adjustment. All four later releases, 2 Aug 2019, 3 Apr 2020, 8 Jan 2021 and 5 Mar 2021, met or beat. A −0.05 pp adjustment saved 0.0174 early but cost 0.0500 later. One supportive deletion loses the pooled sign cutoff.
- At **0.3**, eight were exact, six beat. The same shift saved 0.0033 pp overall. The early gain is zero with two observations. Recent evidence for misses is the more relevant of the two polls, but a 15/28 miss rate and two exacts in three December observations do not justify a directional override.
- **Rounding alone created zero misses.** Calculate 100 times the ratio of first published hourly earnings to the same issue’s prior-month dollar value, minus 100. The available dollar series is in cents, not payroll microdata. It reproduces 189/189 displayed growth rates. In the 0.2 cell with dollars available, **26/43 displayed vs 33/43 unrounded**. Seven shortfalls were hidden. Four earlier cases lack cents, three published misses among them. At 0.3, **16/30 vs 18/30**, two hidden. Ordinary unrounded misses are 19/40 and 25/56, Fisher q = 0.493 and 1. With a poll on the printed tenth grid, rounding to nearest cannot by itself turn an at-or-above-poll value into a miss.
- The impressive 33/39 early unrounded misses at 0.2 pass against 17/37 ordinary dates in that era, q = 0.079. The modern version is 0/4. The change of poll regime almost separates the samples. Neither cell has five observations in both halves.

[Calendar reconstruction and issue cents](tables/D1_wages.csv) · [same-poll tests](tables/D1_calendar.csv) · [Fisher deletion checks](tables/D1_deletions.csv) · [ALFRED CES series](https://alfred.stlouisfed.org/series?seid=CES0500000003).

### D2 · The starting rate favours a lower print at a 4.1 reference

**A for the initial-claims distribution only.** The November first vintage on 4 Dec gives 6,868k unemployed and 170,505k labour force, or 4.028034%. The gap to the upper rounding boundary is 0.021966 pp. Holding the labour force fixed, the [integer changes in thousands](tables/D2_thresholds.csv) are as follows.

| Printed | Exact change interval, thousands | Whole thousands |
|---|---:|---:|
| 4.0% | [−133.0525, +37.4525) | −133 through +37 |
| 4.1% | [+37.4525, +207.9575) | +38 through +207 |
| 4.2% | [+207.9575, +378.4625) | +208 through +378 |

For a labour force change of L thousand, add 0.0395L, 0.0405L, 0.0415L and 0.0425L to the successive boundaries. Thus +100k in labour force lifts the 4.1 threshold from +37.45k to +41.50k. This counts changes in the unemployed stock. Payroll jobs cannot be substituted.

Apply each earlier first-to-first **unrounded rate change** to November’s exact starting point and round once. These are analogues, without conditioning on a forecaster’s knowledge of the current month. The dated U3 indication is 4.1, unchanged across the two public screens. Their agreement is not a verified survey.

| Eligible history | N | <4.0 | 4.0 | 4.1 | 4.2 | >4.2 | Below / on / above 4.1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 202 | 82 | 53 | 45 | 17 | 5 | 66.8 / 22.3 / 10.9% |
| Initial down | 110 | 50 | 29 | 22 | 7 | 2 | 71.8 / 20.0 / 8.2% |
| Continuing down | 131 | 57 | 34 | 29 | 9 | 2 | 69.5 / 22.1 / 8.4% |
| Both down | 79 | 38 | 16 | 19 | 4 | 2 | 68.4 / 24.1 / 7.6% |
| Both below own polls | 55 | 19 | 12 | 15 | 6 | 3 | 56.4 / 27.3 / 16.4% |

- **What was known.** For the week ending 12 Dec, initial 181k vs 195k, down 22k from the preceding survey week, published 17 Dec 13:30 UTC. Continuing 1,652k vs 1,680k, down 45k, published 23 Dec 13:30 UTC. [First observations and clocks](tables/D2_changes.csv). Both definitions are true. They are correlated conditions. There is no multiplication of probabilities.
- **What worked.** On common dates with ≥12 past analogues, the initial-down distribution cut three-way Brier loss from 0.738 to 0.707, 75/110 improvements, q = 0.025. Gains were 0.0314 early and 0.0309 late, just 0.0063 late excluding the pandemic. Below 4.1 on today’s arithmetic was 43/60 early, 36/50 late and 65/93 excluding 2020–21. The improvement removes little of the substantial base uncertainty.
- **What failed.** Continuing alone improved on 68/121, mean gain 0.0246 and positive in both halves, B. Both down improved 41/69 with early loss 0.0256 and late gain 0.0801, C. Both below their polls actually **increased** loss by 0.0465 with just 18/43 improvements, D. Requiring validated claims errors does not mechanically reinforce the case for a lower U3 print. C21’s rounding direction remains unpromoted.
- **Seasonal reset.** In December reports the prior November rate crossed a displayed tenth **4/17** times, up in Dec 2011 and 2012 reports, down in Dec 2022 and 2025 reports. Two of nine early, two of eight later, four of 15 excluding 2020–21. The reconstructed shift for Nov 2025 was −0.02835 pp, larger in magnitude than today’s distance to 4.05. This is a paired November revision at the annual reset. The unpublished December rate under the old seasonal factors is unavailable. An isolated frequency for December itself cannot be inferred.

[Distribution](tables/D2_distribution.csv) · [expanding predictions](tables/D2_forecasts.csv) · [loss comparison](tables/D2_scores.csv) · [seasonal pairs](tables/D2_resets.csv).

### D3 · Payroll tail risk is the more credible question

**C for a current spread-conditioned forecast. No new payroll direction.** September through November first prints were +29k, +165k and −6k. The mean of +62.7k fits the 0–100k bucket. The opening indication of 70k would place the strict tails below −5k and above 145k. At the 25k vendor scenario the cutoffs would be below −50k and above 100k. A negative print and a lower-tail error are different events.

| Prior information | Negative first print | Absolute error >75k | Median absolute error |
|---|---:|---:|---:|
| All | 14/203 (6.9%) | 74/203 (36.5%) | 57k |
| Mean below zero | 5/10 | 7/10 | 92k |
| **Mean 0–100k** | **2/21 (9.5%)** | **10/21 (47.6%)** | **74k** |
| Mean above 100k | 7/169 | 57/169 | 51k |
| 0–100k, narrow vendor range | 1/11 | 4/11 | 66k |
| 0–100k, wide vendor range | 1/10 | 6/10 | 96k |

- The current trend bucket had 1/11 and 1/10 negative early and late. Absolute tails increased from 3/11 to 7/10, and are 8/19 without 2020–21. Three of 203 dates lack three adjacent priors. The three late wide-range cases cleared 75k on 5 Mar 2021 (+182k), 2 Apr 2021 (+264k) and 6 Nov 2026 (+100k). Two were pandemic prints. One modern non-pandemic date cannot establish a new regime.
- **Forecaster dispersion is unavailable.** A separate C21 proxy compares same-clock published medians across sources, including FF. Wide means strictly above the expanding prior median after twelve observations, currently 4k. Collapsing repeated Investing sources and ignoring subsequent actual revisions changes two historical ranges relative to C21 and zero buckets. These calendar fields are archived expectations, with no individual submissions and no continuous as-of capture. TV vs a known model does not populate today’s range.
- **The proxy has information about size.** Historically wide 44/81 above 75k vs narrow 30/122. Early 17/41 vs 9/67, late 27/40 vs 21/55. The expanding spread-only Brier comparison improved on 126/188 dates, q = 0.0011, mean gain 0.0218. Joint trend and spread improved 104/150, q = 0.00081, saving 0.0158 early and 0.0240 late. These would clear the numerical hurdles, but a proxy cannot earn a panel-forecast grade. Trend alone **worsened** average tail loss by 0.0026. The 10/21 is a useful reference frequency with considerable uncertainty.
- **The smallest p in this study is a trap.** The trend-conditioned negative-print probability won on 171/188 dates, with mean Brier gain 0.0987 early and **−0.0023** late. A lower probability of a rare event wins frequently when the event does not occur. That can coexist with larger losses when it does. The sign test asks which model wins more often, not which one is better calibrated. B for the historical score comparison, no direction.
- **Other job inputs.** No rerun of the original hypothesis search. The inherited final-information ADP claims reference points above (47/84, C) and JOLTS hiring below (45/76, B) on the calendar scenarios. Both fall short of A. C21 payroll news is +19.77k inside its 25.42k gate, 55/105, C. These are results at the packet cutoff with partial information. Same-time JOLTS and M are not allowed to predict each other. Later claim releases affect C21 while the survey-week resampling above remains fixed.

[Date-level first prints](tables/D3_dates.csv) · [calendar sources and duplicate decisions](tables/D3_vendors.csv) · [tails](tables/D3_tails.csv) · [Brier history](tables/D3_forecasts.csv) · [scores](tables/D3_scores.csv).

### D4 · State unemployment systems

**The direct risk to this analysis is in the claims inputs.** The [17 December dispatches](https://github.com/448776129/news-aggregator/blob/55db39372964ca02da1e4af91f8e8fb916b96576/data/2026-12-17/finance.json) describe some application portals closing and estimates for six states in initial claims. The [23 December report](https://github.com/448776129/news-aggregator/blob/55db39372964ca02da1e4af91f8e8fb916b96576/data/2026-12-23/finance.json) names Maryland, New Jersey, Pennsylvania and Texas among at least 17 affected states. These are [dated secondary reports](tables/D4_reports.csv) from one news service. They give neither a complete shutdown list nor a quantified filing backlog. [Source hashes](tables/claims_sources.csv). There is no evidence here for adding jobs or subtracting unemployed people from the January release.

- CPS interviews measure household labour status for the week containing 12 Dec. Filing or receiving UI is not a condition for unemployment. CES collects employer payrolls, hours and earnings for the pay period containing the 12th. A failure of a state benefits portal does not mechanically alter either sample. A separate failure affecting employer or BLS survey collection would be different evidence.
- Initial filings can be delayed, estimated or bunched when systems recover. Continuing certifications can lag too. A low first figure could reflect processing. A later catch-up need not signal new layoffs. This undermines the conditional distribution, particularly when the apparent confirmation is the two claims releases together. Without claims the below-4.1 reference falls from 71.8% to **66.8%**. For the 12 December week, [adding 14k to initial claims or 28k to continuing claims](tables/D4_thresholds.csv) would end the “both below poll” condition. A 22k or 45k addition respectively would erase the corresponding survey-week decline. These are breakpoints only. A filing in a later week need never revise this first print.
- Administrative **employer wage records** inform the QCEW frame and later CES benchmarking. Those are separate from benefits processing and arrive with a lag. A broader persistent interruption could affect later benchmarks. [Federal Reserve on filing and processing delays](https://www.federalreserve.gov/econres/feds/files/2020055pap.pdf) · [CES and QCEW, section 3](https://www.federalreserve.gov/econres/feds/files/2019065pap.pdf) · [C21 weekly ledger](https://github.com/mayank201181/Claudemacrotrades/blob/7c2d526b037382f7bd6031206dfe3449eb6b4f6c/research/c21/tables/weekly_claims.csv).

## E · Europe

### E1 · Core has almost no independent sample

**C.** Only nine first Spanish core readings could be paired to a verified national flash clock and a dated capture. Six adjacent changes reach a euro core forecast. Five produce nonzero votes, **two right, two wrong, one exact**. The sixth is a flat input. There are zero usable early votes and all five later calls are outside 2020–21. National and euro definitions differ. One country cannot answer a three-country question reliably.

- January and February 2025 reference months had lower Spanish core and an upside euro error. March 2025 and November 2026 had lower Spanish core and a downside euro error. June 2025 was on consensus. October 2026 had no change in Spanish core.
- Zero qualifying French or German first core changes, zero same-definition national services chains, zero usable euro services first-print/poll pairs. A later final, harmonised headline or UK services quote would change the question. No component override.
- Two calendar header dates were a day early. February and June 2025 require the corresponding first Spanish headline in the same workbook, a matching independent release clock and a capture between the real national and euro prints. Both stamps are preserved. [Sources](tables/E1_sources.csv) · [every date](tables/E1_dates.csv) · [counts](tables/E1_tests.csv).
- The existing **C45 headline-input** rule is distinct. Spain and France at the entered 3.7 and 2.9 references would leave German national CPI thresholds of ≤2.5 or ≥3.2 for euro headline, ≤2.4 or ≥3.3 for core. At Germany 2.9 the first-three-state mean change would need to be below +0.186 or above +0.414 pp to cross its diagnostic. Seven provisional state clocks coincide. C45 achieved 13/14 on the German reference with one exact, no early history. All 24 apparent own state forecasts equal the prior first release, so they are [quarantined](tables/state_placeholders.csv). Germany still uses actual changes. See [the inherited logic](https://github.com/mayank201181/Claudemacrotrades/blob/c5eb9eb991690498ea564976d4d2f9cb5cb62b54/research/c45/verdict.md).

### E2 · Three national beats did not give a reliable euro rule

**C. The first hour is interesting, the comparison days are decisive.** This is a replication of a selected C45 pattern. All three national errors must be positive and known earlier. The original flag permits a national monthly fallback. Restricting to all annual prints leaves 11. Require a same-era earlier non-unanimous euro flash, prefer the same euro headline error sign. All 15 found the same sign, using 12 distinct controls. Some controls repeat. No FF USD announcement occurred in the following hour on either side of those pairs, so the exclusion removes zero. There is no separate confirmation from an unchanged sample.

| Instrument | First hour down | Mean raw change | Falls clearing cost | Ordinary flash mean | Down at close | Down next close |
|---|---:|---:|---:|---:|---:|---:|
| EURUSD | 12/15 | −5.07 | 11 | −0.63 | 7/15 | 11/15 |
| EURGBP | 10/15 | −2.66 | 10 | −0.22 | 7/15 | 7/15 |
| EURCHF | 9/15 | −1.62 | 9 | +7.03 | 10/15 | 8/15 |
| EURJPY | 8/15 | +4.91 | 8 | +1.31 | 8/15 | 11/15 |
| Bund future | 3/7 | +11.29 | 3 | +8.17 on 6 pairs | 3/7 | 2/5 |
| Schatz future | 3/8 | +2.13 | 3 | −2.14 on 7 pairs | 5/8 | 2/6 |
| Bund CFD | 6/15 | +6.89 | 6 | +6.04 | 7/15 | 7/14 |

FX in pips, futures and CFD in hundredths of a price point. The price of a bond falls when yields rise. German prices were up on average. On common futures dates the event means were +5.67 Bund and +2.86 Schatz. No unified rates or cross-currency response.

- **EURUSD by era.** Pre-2022, down 5/6 in one hour, 4/6 at close, 5/6 next. Since 2022, 7/9, 3/9 and 6/9. First-hour means −5.60 and −4.71 pips. All annual 9/11 down and 8/11 net. Excluding 2020–21 gives 9/11 and 8/11 too, on a different sample. One-hour gross p = 0.0176, q = 0.864. After one pip the mean in the falling direction is +4.07, p = 0.059, q = 1.
- **Paired comparison.** EURUSD fell further than other euro flashes in 9/15, p = 0.304. Against the matched no-news clock it was eight wins, six losses and one tie. That ordinary mean was **−7.19 pips**. The sign of the excess move depends on the comparator.
- **Concentration.** Removing the two strongest hours, 29 Jul 2022 and 31 May 2018, still leaves +2.11 pips net. The same-close +7.84 pips turns into −0.68 without 29 Oct and 30 Jul 2021. Next close +23.36 falls to +12.30 without 31 Aug 2023 and 1 Apr 2022. Since 2022 the next-close decline averages 16.49 pips vs 18.04 on ordinary releases. The next session includes other news. **Zero of 1,861** E2 comparisons clear the family cut.

[Three national inputs and control dates](tables/E2_pairs.csv) · [raw, costs and both controls](tables/E2_dates.csv) · [era, currency and instrument tests](tables/E2_tests.csv).

## F · Response and inference

[Reaction by release](reaction.md) gives the five response questions and the full asset tables. **The clearest anomaly is continuation in EURGBP when euro core lands on poll.** In the later non-pandemic sample, 17/18 net gains into the close compare with 5/18 on ordinary clocks. The direct cross confirms the count. The instability across eras, a handful of first moves near a pip and selection across thousands of cells put it in C. The ordinary exact-core comparison is a distinct question from the preselected triple-beat EURUSD decline.

- **Immediate response.** 1,708 of 114,721 F1 tests pass. Many are the same packet seen across horizons, instruments and splits. They show that prices respond to releases. They do not tell us the sign beforehand.
- **Asymmetry.** 1/146,953 passes, a two-year CFD comparison on 12 complete payroll pairs with a strong dollar. The comparable TU result fails. The joint regime supplies 11 opposite-side pairs across all release labels and no payroll pair. No regime multiplier.
- **Follow/fade.** 14/38,964 pass. Most are repeated EURGBP windows. **Conflicts** give 0/1,627. **Pre-release** gives 10/15,665, notably weaker USD before large Chicago misses against the same ordinary clock. Outcome-conditioned histories cannot be read backwards as forecasts.

### What the adjusted probabilities mean

The [freeze commit](https://github.com/mayank201181/Claudemacrotrades/commit/5318b36a53f99155cad53a7bf5dfdbbf659795b3) preceded scoring. Release year controls the split. The 2007–09 observations warm up trailing moments where available. Early is 2010–18, late 2019–26, with 2020–21 shown separately and removed from the scored dates in both pooled and later comparisons. Information known at the time stays in training. No retest of the earlier headline searches.

- As in C20, more wrong than right is D. Fewer than 20 calls or fewer than five on either side of the time split caps a rule at C. Otherwise A requires lower error both halves and a pooled adjusted pass. B clears one hurdle, C neither. No promotion solely on proxy inputs. For distributions the loss is Brier, for component corrections MAE. A direction and the magnitude of a correction are separate hypotheses. Reported prior-study grades use those studies’ own samples. Descriptive conditional payoffs and deletion arithmetic are not new rule searches.
- One Benjamini–Hochberg cut at 10% covers **320,279 comparisons**, including sensitivity splits, ordinary controls and adverse directions. **1,766** pass, with last raw p = 0.0005461. Signs use nonzero differences. Exact prints remain in the descriptive raw counts. The 38 Fisher comparisons of same-poll incidence count exacts as non-misses. Event dates, second most supportive dates, p and mean after deletions are in the [full ledger](tables/tests.csv.gz). [Family details](tables/family_detail.csv) hold the original cutoff fixed for influence checks.
- **Search-wide chance.** The smallest raw p, 1.7261 × 10⁻³³, is the negative-payroll Brier sign count discussed above. Under valid null p-values, the union bound for any result at least as extreme is 5.53 × 10⁻²⁸, almost identical under independence. Flipping all contributions sharing a date together, 0 of 20,000 draws reached the observed minimum across 320,241 sign comparisons. The add-one estimate is 0.000050. Only 3,917 cells could attain that minimum. The permutation excludes Fisher tests, which are in the bound and the common adjustment.
- These calculations assume sign symmetry under a fair-sign null. Serial dependence, recurring controls, overlapping close windows and rare-event losses limit that interpretation. A tiny probability under this null does not establish a better estimate of the mean or a likely executable return. [Search summary](tables/family.csv) · [all adjusted passes](tables/discoveries.csv) · [9,685 thin unanimous cells with dates](tables/thin.csv.gz). The latter include duplicates across splits. No cutoff or rule was selected from them.
