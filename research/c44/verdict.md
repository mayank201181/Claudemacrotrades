1. **Henry Hub’s front premium kept shrinking after a big fall.** From backwardation, M1−M6 narrowed a median 21.5¢/MMBtu over 20 sessions from the next close versus 1.8¢ normally (49 dates, 7.2¢ cost, A).
2. From contango the same fall led to just 0.5¢ of narrowing (147 dates). After a big **rise** from backwardation it still narrowed 17.55¢ (72 dates, both costs 7.2¢). The starting premium matters.
3. **Only three of 6,065 comparisons earned A after a delayed entry.** Two cover the same Henry Hub event. The third is US two-year yields after a Brent jump into falling equities, +3.5 bp over five sessions (66 dates, 1.25 bp cost).
4. The other 47 As describe the first reaction. Gas followed the survey surprise when season disagreed. Gasoline and diesel stocks moved their cracks. None of those responses earned A after the close.
5. At the 24 December close, both crude curves exceeded every five-year seasonal peer at all three tenors. Their subsequent histories diverge. The most recent Henry Hub trigger, 17 December, still lacks a five-session outcome.

# C44 · Energy curves | 27 December 2026, Singapore

All moves below are **gross medians** unless labelled otherwise. Costs are estimated round trips including switches. Oil and products use USD/bbl, Henry uses USD/MMBtu, Dutch gas uses EUR/MWh. Dates span 3 January 2000 through 24 December 2026 where available. [Test IDs](tests.csv) link each estimate to [dated observations](cases.csv.gz), [source receipts](receipts.csv.gz) and the [frozen definitions](frozen.md). An event window includes the first response. Later fact windows begin at that close. Price signals wait to the **next** close before measurement.

## The one curve result that survived

A fall of at least two normal daily moves in first minus sixth month, with that spread positive before the fall, occurred 66 times. A normal move is 1.2533 times the mean absolute change over the previous 21 sessions. A fall need not cross zero. [Independent dates](independent_dates.csv) show every trigger and the missing paths.

| Henry Hub in ¢/MMBtu | 5 sessions · 3104 | 20 sessions · 3105 |
|---|---:|---:|
| Complete windows / groups after joining overlaps | 59 / 49 | 49 / 28 |
| Spread change / ordinary change | −9.2 / −0.6 | −21.5 / −1.8 |
| Ordinary windows / median event cost | 6,385 / 3.6 | 5,809 / 7.2 |
| Narrowing beyond cost / ordinary rate | 38 of 59 (64.4%) / 32.1% | 35 of 49 (71.4%) / 36.9% |
| Net narrowing / net excess over own period | +4.1 / +3.3 | +14.3 / +12.1 |
| Matched spread change / paired net excess | −1.55 / +2.95 | −5.85 / +13.0 |
| Through 2018 · change (n) / net excess | −9.85 (30) / +5.45 | −13.3 (20) / +3.9 |
| 2019–26 · change (n) / net excess | −7.1 (29) / +2.8 | −26.8 (29) / +18.8 |
| Excess after dropping best two years | +2.8 (2003, 2005) | +4.8 (2022, 2003) |
| Excess after dropping 2008 and 2020 | +3.8 | +13.25 |
| Shift p / adjusted q / maximum-statistic p | .0010 / .0324 / .760 | .0025 / .0729 / .778 |

Net and matched excess are medians of case-by-case differences after costs. Six five-session windows and 44 twenty-session windows included a roll, so subtracting the median charge from the median change can give a different number.

- **The front did the work.** The [mean change](legs.csv.gz) over 20 sessions was −30.04¢, comprising −47.81¢ in the front and a 17.77¢ offset from the cheaper sixth month. Mean cost was 6.83¢. The middle half ran from −53.0¢ to +5.2¢. The 13 January 2022 trigger preceded a +175.9¢ widening at 7.2¢ cost.
- **Concentration matters.** September–December accounts for 38 of 49 dates, 2022 for 11. Only five paths avoided a roll. The earlier matched excess was **−0.2¢** against +15.0¢ later. The A rule requires a pooled matched win. A requirement to beat controls in each period would fail here. Matching uses quarter, recent trend, volatility and period. It leaves exact delivery month and the size of the initial premium uncontrolled.
- **Other tenors and starting states weaken the case for momentum.** All large falls together gave −3.3¢ (196). The contango and opposite-direction results above are 3108 and 3093. The latter reversed the prespecified continuation sign (D, q .770). Its size is a warning about interpretation, with little statistical support for a separate reversal effect. A high seasonal rank alone gave −2.0¢ (105) against −1.8¢ normally. Each costs 7.2¢. After a fall from backwardation, M1−M2 gave −3.2¢ (62) and M1−M12 −14.85¢ (66), both at 7.2¢ cost. The latter’s late net excess was −0.8¢. See 3066, 2364, 3057 and 3153.
- I put more weight on the loss of a seasonal prompt premium than on the sign of the shock. A fresh winter with independent events and a positive matched difference would strengthen that reading. This sample cannot isolate the incremental effect of a fall relative to an equally rich starting spread.

## What was priced at the last completed close

- [24 December 2026](energy_state.json) · Henry Jan−Jun was +0.878, at the 91st percentile of 101 seasonal peers. The day’s move was −0.70 normal moves. The [17 December drop](market_z.csv.gz) was −2.55. Measurement began on 18 December, with four subsequent closes by the cutoff. The 21.5¢ history describes a full window from entry. It cannot be assigned to the remaining days.
- [18 December stocks, public 23 December](today.json) · US gas was 240 Bcf above its seasonal median, at the 85th percentile. The change was 10.5 Bcf tighter than seasonal, only 0.57 normal errors. [Managed money](position_clock.csv) on 21 December, public 23 December at 15:30 New York, was net short 14.16% of Henry open interest, 3rd percentile. A renewed cold shock could squeeze the front. These reports show outright exposure. They cannot locate calendar positions.
- WTI and Brent M1−M12 were +11.09 and +15.69 on 24 December, above 101 and 47 seasonal peers. From the top fifth, WTI subsequently fell 0.58 versus a normal 0.06 fall (96, 0.36 cost, B, q .134). Brent rose 0.975 versus +0.24 (82, 0.36 cost, D). Even the WTI result loses the multiplicity test. See 2298 and 2316.
- US crude and Cushing stocks ranked at the 50th and 60th percentiles on 18 December. Distillate was at the 5th and gasoline the 75th. The same CFTC release put WTI and NYMEX Brent managed money at the 10th and 13th percentiles, RBOB at the 89th and HO at the 39th. ICE Brent’s last usable report was 41 days stale. There is little evidence here of a crowded outright crude long.
- Henry Jan−Feb was +0.319 (84th percentile, 67 peers) and Mar−Apr +0.019 (39th, 101). Dutch Jan−Feb was −0.031 (55th, 55) despite EU fullness 21.615 percentage points below its median on 18 December, known on 21 December. A fixed pair and a rolling pair can match today and have different peers.
- Of 26 spreads, 23 have 24 December marks. Dutch M1−M6, M1−M12 and Mar−Apr are stale by 27, 210 and 301 days. Their current values are null. RB and HO M1−M6 each have only two earlier years of seasonal peers. Their ranks are null. [Sources and settlement limits](energy_sources.md).

## Stocks, surprises and the kink

The first four numeric columns give the first close’s movement in the direction implied by a seasonal surprise of at least one normal error, with dates in parentheses. A positive number means higher on a tighter report or lower on a looser report. The final column gives the M1−M6 moves **after** that close at 1, 5 and 20 sessions. The spread cost shown applies at 0, 1 and 5 and doubles at 20. The [tests](tests.csv), 1–2280, cover all three tenors, both signs, both periods and separate first-issue checks where available.

| Report → market | Outright | M1−M2 | M1−M6 | M1−M12 | Cost outright / spread | Later M1−M6 at 1 / 5 / 20 |
|---|---:|---:|---:|---:|---:|---:|
| US crude → WTI | .36 (315) | .01 (302) | .06 (309) | .12 (314) | .06 / .18 | .02 / .04 / .05 |
| US crude → Brent | .285 (316) | 0 (309) | .02 (316) | .055 (266) | .06 / .18 | −.01 / .02 / .025 |
| Cushing → WTI | .14 (273) | 0 (263) | .03 (267) | .04 (275) | .06 / .18 | −.02 / 0 / −.07 |
| Gasoline → RB | .882 (315) | .084 (281) | .4158 (276) | .5628 (285) | .168 / .504 | −.0042 / −.0273 / −.1638 |
| Distillate → HO | .756 (335) | .042 (295) | .1554 (293) | .2835 (302) | .168 / .504 | .0084 / .0252 / −.0672 |
| US gas → Henry | −.002 (311) | .001 (311) | .003 (311) | .003 (311) | .012 / .036 | −.002 / .002 / .019 |
| EU fullness → TTF | .039 (141) | −.005 (140) | −.032 (117) | −.004 (114) | .18 / .54 | −.039 / −.0035 / .048 |

- **What the market expected matters most in US gas.** Against the survey the signed move was +.044 (293, A), corroborated by +.039 in the 10:00–11:00 New York bar (29, C), both at .012 cost. On 351 reports where the poll and seasonal errors disagreed, the move followed the poll by .035 (.012 cost, A). Thereafter it was −.001, −.0235 and −.0705 at 1, 5 and 20 sessions (.012, .012 and .024 costs). See 1476 and 1480–84. These mixed-news windows do not isolate a causal effect.
- **The clearest bend is local.** In the bottom Cushing decile, median WTI M1−M2 response per unit of stock surprise was +.148 in daily normal units (41), versus zero in the next band (45) and the top decile (72). National crude gave −.107 (21) and +.188 (27) in the first two bins. Gasoline peaked in the second bin at +.526 (19), versus +.234 (36) in the first. The [six bins](kink.csv) give no universal scarcity threshold.
- **Positioning separates gasoline responses better than slope.** RB M1−M12 on the day rose in the report direction by .5775 with managed money in the middle 60% (96, A) versus .4452 in the outer fifths (103, B). At .504 cost, matched excess in the first group was only .0168. Low/high stock responses were .6762/.5691 (51/126), backwardation/contango .5523/.5670 (172/100). Each of those four missed the later-period net hurdle. These comparisons do not establish a significant interaction. See 1061–1101.
- Large gasoline errors alone gave .609 (57, .504 cost, A) at the first close. The next 1, 5 and 20 sessions gave .1848, .0231 and −.2667 (.504, .504 and 1.008 costs). See 1133–36. The initial response was largely spent.
- [US vintages](physical_sources.md) cover most first issues, but only 804 of 1,185 for Cushing. [GIE](external_sources.md) is revised on 824 of 833 dates. The separate ICE M1−M12 check gave +.020 on 43 dates at .54 cost. Singapore had 63 adjacent residual-fuel changes and no five-year baseline. No free ARA series qualified.

![First-day prompt response per unit of inventory news by prior seasonal stock percentile](01_inventory.png)

## Supply shocks and cracks

- [C33 and C29](news.csv) yield 44 eligible disruptions, 36 relief dates, 121 unsigned meetings and 24 signed decisions. The first eligible WTI change was −.585 on 24 attacks, −.55 on 14 closures and +1.96 on just six sanctions. Cuts gave +.055 and increases −.015 (12 each). Cost .06 throughout. The WTI rise cleared cost on 8/31 disruptions through 2018 and 12/13 later. Pooling gives −.345, D. The sample and announcement clocks changed. A signed decision is a poor proxy for the surprise. See 3349–3811.
- [Paired retention](paired_shocks.csv) requires both initial moves to exceed cost. The table counts which stayed on the initial side of the pre-news close. The two counts share the same dates. A one-tick residual qualifies. The separate tests of subsequent movement start a close later and yield no A.

| Disruption pair | At 5 · spread vs oil / n | At 20 · spread vs oil / n | Median spread cost at 5 / 20 | Oil cost at 5 / 20 |
|---|---:|---:|---:|---:|
| WTI M1−M2 | 5 vs 2 / 5 | 3 vs 0 / 4 | .36 / .36 | .12 / .12 |
| WTI M1−M6 | 14 vs 12 / 18 | 11 vs 7 / 14 | .18 / .36 | .06 / .12 |
| WTI M1−M12 | 17 vs 17 / 24 | 11 vs 11 / 18 | .18 / .36 | .06 / .12 |
| Brent M1−M2 | 7 vs 5 / 7 | 4 vs 5 / 6 | .18 / .36 | .06 / .12 |
| Brent M1−M6 | 21 vs 21 / 29 | 15 vs 18 / 27 | .18 / .36 | .06 / .12 |
| Brent M1−M12 | 13 vs 15 / 22 | 9 vs 12 / 15 | .18 / .36 | .06 / .12 |
| Gasoline crack vs WTI | 26 vs 20 / 34 | 19 vs 17 / 29 | .342 / .456 | .06 / .12 |
| Diesel crack vs WTI | 30 vs 22 / 39 | 17 vs 19 / 33 | .342 / .456 | .06 / .12 |

- WTI M1−M6’s 20-day advantage came entirely from the early sample (10 vs 6 on 12 dates, then 1 vs 1 on two). After OPEC cuts the same comparison went 2 vs 5 on five dates in WTI and 2 vs 5 on seven in Brent (.36 vs .12 cost). These tiny counts cannot establish persistence.
- [Abqaiq](shock_paths.csv) shows the problem with direction alone. From 16 September to 14 October 2019 the original Brent jump of 8.80 dwindled to .66, M1−M6 from 2.41 to .13, and WTI’s 8.05 became −1.26. Initial costs .06/.18/.06 and full-window costs .12/.36/.12.
- **Refinery cuts do not explain a common lead.** After a two-normal-move diesel crack fall, WTI over 20 sessions was −.215 versus +.73 normally (168, .12 cost, B, q .941). With WTI itself above −1 normal move, it rose .185 (140, .12 cost). Next full-week crude inputs rose 42 vs 29 kbbl/day normally (159). Gasoline crack falls preceded lower runs (−37 vs +29, 129) but WTI rose .96 (127, .12 cost). Runs are physical quantities.
- Reversing the sequence, WTI falls preceded **wider** diesel and gasoline cracks by .347 and 1.914 over 20 sessions, versus +.214 and +1.002 normally (206 and 162, .456 cost each). A common crude denominator can widen the crack mechanically. See 3951–3974. The stock news response itself was +.670 in gasoline and +.444 in diesel (313 and 332, .228 cost each, A). Twenty sessions later the signed changes were −.084 and −.454, both at .456 cost. See 1145–48 and 1447–50.

![Paired survival of calendar, crack and outright changes after disruptions](02_shocks.png)

## Winter gas and the speed of giveback

- **Low stocks did little for fixed Henry pairs.** At 20 sessions in October–March, Jan−Feb changed −.0145 after low stocks (10) vs −.008 after high (23), ordinary −.005. Mar−Apr gave −.051 (15) vs −.0255 (38), ordinary −.033. Cost .048 for either. In TTF the outright gave +.121 vs −1.181 (20 each, ordinary −.451, cost .36), while M1−M2 gave −.193 (19) vs +.0205 (20, ordinary −.034, cost 1.08). All high-stock Dutch cases were late. See 4172–74, 4272–74, 4516–18 and 4948–50.
- [NOAA forecasts](external_sources.md) compare the same six valid dates across issues. After a prior swing of at least two normal revisions, the response in the new direction on a turn was zero in Jan−Feb (23) and +.005 in Mar−Apr (35). Smaller swings gave −.001 (197) and −.002 (314). Each cost .048. Even Mar−Apr after a large turn with low stocks gave .036 (5) vs .0065 with high stocks (10). See 4095–4115 and 4195–4215.
- In separately lagged **observed** NOAA heating data, large swings gave Mar−Apr +.022 (29) at low stocks and −.002 (67) at high, cost .048. A three-station continental proxy gave TTF M1−M2 −.023 (16) and +.014 (24), cost .54. See 4263/67 and 4895/99. Revised temperatures cannot reconstruct an earlier forecast.
- [Giveback](giveback.csv) requires an earlier move with the forecast that exceeded cost. Positive means the earlier move unwound, negative means it extended. These are medians of [individual ratios](weather_paths.csv), with changing samples. Fractions over 100% are possible.

| Prior move | Turn close | +1 | +5 | +20 | Cost at 0–5 / 20 |
|---|---:|---:|---:|---:|---:|
| Henry outright | 1% (175) | 0% (175) | −19% (174) | −26% (172) | .012 / .024 |
| Henry Jan−Feb | No qualifying pair | — | — | — | .048 / .048 |
| Henry Mar−Apr | 27% (25) | 18% (25) | −16% (23) | −62% (20) | .048 / .048 |
| TTF outright | 160% (5) | −29% (5) | −135% (4) | — | .18 / — |

Mar−Apr’s first-day retracement disappeared by day five. The Dutch forecast archive has only 29 usable revisions in one partial winter. No large scaled Dutch forecast turn qualified. The five outright examples include turns before a scale existed. Any European speed estimate would be premature.

## Freight, exports and the two bases

- **Wide gaps usually failed to close.** From a top-fifth Brent−WTI spread the 20-session change was +.50 vs +.36 normally (93, .24 cost, D). The mean widening of .671 comprised +.334 in Brent and +.337 from weaker WTI (mean cost .232). From the bottom fifth the change was +.205 (60, .24 cost), short of normal. The 24 December basis was +9.87, above all 101 peers.
- The only hint of oil convergence came when BDTI was above its trailing median. The wide spread narrowed .245 (44) vs a further 1.15 widening on low freight (49, .24 cost each). The mean on high freight was −.132, with Brent −.643 partly offset by WTI’s +.512 contribution (mean cost .232). Adjusted q was .915. High vs low US crude exports gave +.31 (85) vs +.93 (8), cost .24. Named high Aframax and VLCC samples have just nine each.
- Converted TTF−Henry was +16.586 on 24 December, 73rd percentile. From the top fifth, the subsequent 20-session change was +.548 vs −.047 normally (38, .153 cost, D). The mean +.846 comprised +.974 Dutch gas, −.060 from Henry and −.068 FX (mean cost .149). Only four cases predate 2019. From the bottom fifth the gap contracted further by .274 (47, .153 cost).
- After a wide gas gap, high vs low US LNG exports gave +.861 (30) vs −.272 (8). High vs low US Gulf–Europe charter earnings gave +.111 (9) vs +.374 (10), each at .153 cost. The routes omit liquefaction, regasification and capacity rights. A front-month difference alone cannot establish arbitrage. See 2426–36 and 5241–5334 with [additive leg means](legs.csv.gz).

## Macro transmission

- **The five-year breakeven absorbed more of the immediate oil shock than the two-year yield.** For rises of at least two normal moves, the same-session US2 / BE5 / BE10 changes in bp were 0 / +3 / +2 for WTI (188/165/165), 0 / +2 / +2 for Brent (189 each), 0 / +1 / 0 for Henry (248/217/217) and 0 / 0 / 0 for TTF (143 each). The respective cost hurdles were 1.25 / 2 / 2 bp. Only WTI–BE5 earned A across those pooled responses.
- The [prior 63-session BE5 mean](regime_dates.csv) last crossed up through 2% on **22 February 2021**. WTI jump days gave +3 bp in BE5 either side (68 below, 96 above, 2 bp cost). No frozen same-day regime had a negative median across the three rates targets. From the next close, BE5 and BE10 fell 1 bp over one session after WTI jumps into falling equities (66 each, 2 bp cost, q .689/.736).
- The [trailing 20-jump US2 median](rolling_regime.csv) turned negative for Brent on 15 January 2025 and positive on 8 January 2026, reaching +2.5 bp on 22 October 2026. WTI turned negative on 3 April 2023 and positive on 5 March 2026, reaching +3 bp on 10 September 2026 (1.25 bp cost). Neither crude had a corresponding breakeven sign flip. These dates identify changes in rolling observations, with no test for a structural break.
- **The delayed exception** is a Brent jump after a negative prior 20-session S&P change. US2 was unchanged on the day (67) and rose 3.5 bp vs zero normally over five sessions from the next close (66, 51 groups, 1.25 bp cost, q .0324). It rose 2.5 bp through 2018 (46) and 8 bp later (20). Paired net excess was 2 bp. Removing 2008 and 2026 left .75 bp excess, removing 2008 and 2020 left 1.75 bp. Only 38/66 cleared cost versus 42.4% normally. Maximum-statistic p was .993.
- With the S&P rising or flat the five-day change was +1 bp (122). The equivalent weak-equity WTI sample gave zero (78). At 20 sessions even the Brent result had q .597 (66, +6.5 bp, B). Cost 1.25 bp throughout. The evidence is specific to one benchmark and horizon. See 5353 and 5475–94.

| USD pair · log % | WTI same day (n) | Brent same day (n) | WTI +5 from next close (n) | Cost % |
|---|---:|---:|---:|---:|
| NOK | −.338 (164) | −.356 (187) | +.092 (163) | .10 |
| CAD | −.190 (189) | −.280 (191) | −.099 (188) | .06 |
| INR | +.024 (12) | +.163 (14) | +.119 (7) | .15 |
| JPY | +.046 (189) | +.069 (191) | +.153 (188) | .06 |

WTI’s contemporaneous USDNOK decline shrank from .373% to .217% and USDCAD’s from .246% to .051%, at .10% and .06% costs. All four delayed WTI comparisons have q = 1. INR starts in March 2024 and includes synthetic closes. The [FX date check](markets/market_sources.md) found all 20 testable Yahoo daily series aligned best one weekday earlier in the later period. The analysis used independent 17:00 New York constructions. See 5395–5457 and 5535–5597.

![Short yields and breakevens on energy jump dates by the prior inflation regime](03_macro.png)

## January

- [Every year, 2000–26](january.csv) includes days 1–2, 3–5 and 6–10. Of 486 year–market windows, 354 are complete, 71 lack an early January calendar and 61 lack a full link, including the 2026 WTI calendars. Jan−Feb expires before January. Missing outcomes remain blank.
- Across the first ten sessions, WTI M1−M2 changed +.06 vs −.03 normally (26), Brent +.24 vs +.06 (23), cost .18 each. Early/late changes were +.08/+.05 and +.24/+.18 respectively. The five-session January GSCI windows showed +.04 and +.08 (26 and 23, cost .18). There is no support for systematic front selling. C29’s BCOM history begins in August 2026. Actual weights and flows remain unobserved.
- The last three December PADD 3 reports available before year-end showed a net draw in 17/24 years. Only 8/17 rebuilt in the first three January weeks. WTI changed +1.77 after a draw (17) vs −1.24 otherwise (7, .06 cost). The tax explanation has neither a stable price sign nor identified ownership.
- Henry M1−M2 changed +.007 vs +.003 (27, .036 cost), Mar−Apr +.0005 vs −.016 (26, .048 cost), Dutch M1−M2 −.048 vs −.0135 (10, .81 cost). On January days following a colder or warmer US revision of at least one normal swing, Henry M1−M2 moved −.0015 (16) and +.0095 (14) respectively, .036 cost. All January grades are C or D. See 5909–6065.

## How much to believe

- One date counts once per test. All 6,065 rows, including 764 empty ones, share [2,000 circular shifts](shifts.csv) and a 10% false-discovery cut. Of 214 rows below the cut, 211 point the expected way. The smallest possible p is 1/2,001 and 167 rows tie there. The maximum-statistic check clears none of the three delayed As. Overlap and seasonal clustering limit the effective sample.
- The [class omissions](class_cut.csv) leave the Henry q below .083 and Brent–US2 below .035 wherever the necessary inputs survive. Removing energy leaves only two broad panels. No drop-one-class panel earned A. No date was selected for its 2019–26 outcome.
- The [blind rebuild](completeness.md) reproduced the five headline values. It also caught an exact break-even that the original code counted as a five-session win. Correcting ties changed 72 lower grades and no A. Every C and D has its supporting observation and failure in [tests](tests.csv). [Thin dates](thin.csv) are illustrations only.
