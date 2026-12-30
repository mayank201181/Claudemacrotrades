# D13 · 27 December 2026

## What stands out for the next two weeks

- **[Brent reopening](detail/t01_tables.md) · THIN.** After an attack report and a gap ≥1% above Friday, Tuesday still held at least half in **9/10** vs **26/55** such gaps. Six were in 2026. On 24 Dec daily BZ matched February and hourly BZ matched March.
- **[China support](detail/t03_tables.md).** From the prior close through +2, CSI rose **6/18** after formal backing without new funds vs **1,504/2,910** overall. Explicit Huijin endorsements alone gave **3/5** (THIN) against that base, all after a down month.
- **[Gas cutoff](detail/t08_tape.md).** TTF rose from the prior close through the second close on **2/13** preannounced cuts vs **2,606/5,361** all dates. Seven cluster in 2022. January 2025 was one of the two rises.
- **[31 Dec PMI](detail/t07_tables.md).** After a manufacturing beat below 50, copper rose from the prior close to matched D0 dates in **9/12** Shanghai and **3/12** COMEX observations vs **74/142** and **68/142**. The closing hours differ.
- **[WTI and US 10y](detail/t04_extra.md).** The rolling gap more than halved while the fixed-start gap widened on 8–24 Dec. That happened in **1/59** episodes vs **29/1,276** wide dates. The 12-session horizon was chosen after the fact.
- **[January equities](detail/t05_extra.md) · THIN.** With DXY above its 50-day mean at year-end, leaders lagged over 20 local closes in **9/10** vs **13/25** Januaries. All ten spill into February somewhere. At five closes it was **6/10** vs **11/26**.
- **[Malaysia](detail/t10_extra.md) · THIN.** From the pre-shock mark through +2, MYR weakened against USD **5/7** times vs **2,479/4,819**, but against equal SGD/CNH only **2/6** vs **1,573/3,033**. Two dates share one crisis.
- **[India VIX](detail/t09_tape.md) · THIN.** From January’s first close to the eve of a 1 Feb budget it rose **10/10** times vs **16/17** complete Januarys. The distinction was on budget day, up just **1/22** vs **2,181/4,646** ordinary sessions.

**Window ahead · 28 Dec 2026–29 Jan 2027.** Data through the 24 or 25 Dec close where available. The [calendar and coverage audit](completeness.md) identifies stale marks, blocked sources and unverified dates. Every result is descriptive. A plus sign counts local sessions after the first responsive close. THIN marks small groups. The chance figures use independent draws at the displayed reference rate, which can overstate the surprise when events cluster.

[Digest](codex_research.json) · [Candidate rules](confirm_candidates.md) · [Data clocks](data/market_dates.csv) · [Rebuild and checks](code/README.md)

## 1. Weekend oil scares

**THIN · When Brent opened at least 1% above Friday, it kept half that gap or more at Tuesday’s close in 9/10 cases versus 26/55 comparable weekends.** It finished Monday above Friday in 10/10 versus 44/58. The chance of at least 9 of 10 at that Tuesday base is 0.7% under independent draws. Of these 10 observations, 6 are from 2026, so independence is doubtful. Before 2026 it was 4/4 versus 18/41 at Tuesday’s close. Only one of the ten had a verified flow cut. Nine were unknown.

**Pending as of 27 Dec.** [UKMTO 270-26](detail/oil_sources.md) was a third-party report of a tanker strike off Al Jubail on 25 Dec at 15:02 UTC. The last oil close was Thursday 24 Dec. A physical interruption and the opening gap are unknown. The historical ledger has 78 dated weekends. Its coverage is uneven.

**Check delivery month first.** On 24 Dec, the daily BZ=F close matched February at $90.80. Its final hourly close matched March at $88.22. Switching months would show a 2.84% fall before any weekend news. Both WTI marks matched February at $80.93. [Same-contract checks](detail/t01_delivery.csv) use New York dates. The holiday start also differs from the Friday sample.

Median changes from Friday’s close, in %. Each cell shows **reports (n) · all comparable weekends (n)**. Daily opens are the provider’s Monday marks. They can miss the first trade. The 19:00 NY column uses Friday 17:00 NY as its own starting mark.

| Contract | Reopen | Sun 19:00 NY | Mon close | Tue close | Wed close |
|---|---:|---:|---:|---:|---:|
| WTI | +0.16 (64) · +0.00 (951) | +0.07 (22) · +0.17 (80) | -0.12 (64) · -0.01 (950) | +0.07 (61) · +0.01 (895) | +0.34 (54) · +0.02 (805) |
| Brent | +0.00 (65) · +0.00 (950) | +0.16 (21) · +0.12 (79) | +0.01 (65) · -0.05 (950) | +0.07 (61) · -0.04 (910) | +0.49 (59) · +0.08 (868) |

**Waiting.** The extension over Sunday 18:00–19:00 NY exceeded the positive giveback by Monday 17:00 NY in 4/22 WTI cases versus 17/71, and 4/21 Brent versus 14/71. The hourly feed can miss the auction and switch contracts early. The result is a screen-price comparison. By Monday 09:00 Singapore the same test gives 4/22 vs 17/71 overall for WTI and 6/21 vs 16/71 overall for Brent.

**Large hourly gaps.** For Brent up at least 1% on the hourly feed itself, waiting until Sunday 19:00 NY cost more than the Monday 17:00 NY giveback in 0/6 vs 1/17 overall. THIN. These six reports all fall in 2026 and the sample differs from the daily one.

Pre-event split, Friday close to Monday close. Following a rising five-session WTI week, WTI rose 17/32 vs 472/950 overall, against 12/32 vs 472/950 overall after a non-rising week. [All splits and seven Asian markets](detail/t01_tables.md) · [Separate minute quotes](detail/t01_quotes.md) · [Dated ledger](data/oil_events.csv) · [Five nearest per market](detail/t01_nearest.csv).

![Weekend oil price paths and waiting cost](charts/t01.png)

## 2. Capacity talk faded more often in the CSI 300 than in rebar

**When the CSI 300 rose on a target-free statement, it gave back at least half the gain by +2 on 22/31 occasions versus 577/1,491 ordinary up-days.** Rebar did so 6/20 versus 550/1,460 and AUDUSD 5/21 versus 647/1,577. [CCTV recaps](data/t02_clock_check.csv) supplied 25 of the 31 CSI dates. Using the CCTV calendar day and delaying date-only reports by a day takes CSI to 13/26 against the same base.

Median % from the pre-report close to the first eligible close D0 and one and two sessions later. Each cell gives events (n) · all dates (n), 2015 to 25 Dec 2026.

| Asset and announcement | D0 | +1 | +2 |
|---|---:|---:|---:|
| CSI 300, words | +0.16 (47) · +0.02 (2912) | +0.01 (47) · +0.04 (2911) | −0.32 (47) · +0.05 (2910) |
| CSI 300, quotas and bans | +0.19 (22) · +0.02 (2912) | +0.26 (22) · +0.04 (2911) | +0.53 (22) · +0.05 (2910) |
| Rebar, words | −0.31 (46) · +0.02 (2912) | +0.03 (46) · +0.06 (2911) | −0.97 (46) · +0.10 (2910) |
| Polysilicon, words | −0.13 (16) · −0.17 (484) | +0.89 (16) · −0.17 (483) | +1.10 (16) · −0.21 (482) |

After a positive prior month, CSI gave back half the initial gain in 14/19 versus 293/792. After a flat or down month, 8/12 versus 284/699. The [expanded sample](detail/t02_expanded_tables.md) adds 25 official reports to the original 120. CSI fades fall to 24/38 versus 577/1,491, and to 12/22 versus 158/366 since 2024. Lithium-specific orders and provincial power cuts have poor coverage.

[Full tables including producers and +60 background](detail/t02_tables.md) · [Dates and scope](detail/t02_notes.md) · [Pre-event splits](data/t02_stats.csv) · [Fades](data/t02_fades.csv) · [Nearest five](data/t02_nearest.csv)

![Half of D0 gain given back by the close two sessions later after statements without targets](charts/t02.png)

## 3. The CSI 300 rose by +2 in a third of formal support cases

**The CSI 300 finished above its pre-report close by +2 on 6/18 dates when officials endorsed a stabilisation mechanism without announcing fresh funds.** The ordinary count was 1,504/2,910. Restricting this to explicit Huijin backing gives 3/5 against the same base, all after a down month. THIN, with a 53% chance of at least three rises at the ordinary rate. [Dates and timing checks](detail/t03_notes.md).

Positive counts from the last pre-report close to the first eligible close D0 and one and two sessions later. Events · all dates since 2015 through 25 Dec 2026 for the CSI and 24 Dec for Hong Kong and New York. USDCNH up means weaker CNH.

| Market and announcement | D0 | +1 | +2 |
|---|---:|---:|---:|
| CSI 300, general support | 17/38 · 1,492/2,912 | 19/38 · 1,492/2,911 | 21/38 · 1,504/2,910 |
| CSI 300, formal backing | 9/19 · 1,492/2,912 | 6/18 · 1,492/2,911 | 6/18 · 1,504/2,910 |
| HSCEI, formal backing | 11/18 · 1,461/2,946 | 11/18 · 1,459/2,942 | 7/18 · 1,451/2,938 |
| USDCNH, formal backing | 9/18 · 1,570/3,104 | 10/17 · 1,590/3,100 | 8/17 · 1,558/3,096 |

**After a rising 21-session month**, CSI finished up by +2 in 0/4 formal cases versus 777/1,490. THIN, 5.2% chance of zero under independent draws. D0 dates were 22 Jul 2024, 11 Mar 2025, 13 Mar and 21 Dec 2026. Changing the report clock gives 1/3 against the same base. After a flat or down month the count was 6/14 versus 727/1,420. Reports cluster in 2026.

The 24 Dec evening report on Huijin's role preceded a −0.68% CSI move from the 24 Dec close to the 25 Dec close. Hong Kong has yet to respond. Further 25 Dec evening reports may overlap. The [pending list](data/t03_pending.csv) keeps them out of completed paths.

[Words, rules, facilities and cash by prior month](detail/t03_tables.md) · [Matched counts](data/t03_matched.csv) · [Pre-event splits](data/t03_stats.csv) · [Nearest five](data/t03_nearest.csv)

![CSI 300 returns from the last pre-report close through D0 plus two sessions, with the prior 21 sessions](charts/t03.png)

## 4. The oil–yield gap narrowed on screen while prices moved further apart

The 8 Dec WTI–US 10y trigger began at −1.53. WTI and the yield moved +$0.70 / 0 bp from 7 to 8 Dec, then −$0.28 / −9 bp by 9 Dec and −$0.38 / −8 bp by 10 Dec from the trigger. By the 24 Dec close, WTI had fallen $1.36 and the yield had risen 3 bp in 12 joint sessions. **The gap widened to −1.71 with the start fixed.** Moving the start from 10 to 28 Sep added 1.49 units, taking the rolling reading to −0.20 after rescaling.

| Window from trigger close, within one calendar year | Episodes | All wide dates | All eligible dates |
|---|---:|---:|---:|
| +12 closes, rolling gap at least halves while fixed gap widens | 1/59 | 29/1,276 | 287/6,473 |
| By +20, fixed gap fully closes | 3/55 | 43/1,195 | 1,903/6,122 |
| By +60, fixed gap fully closes | 9/41 | 123/795 | 2,304/4,623 |

The first row uses today’s elapsed window, chosen after the fact. The 20/60-session comparisons are background, **not caused by the event**. The yield led 6/9 +60 closures versus 41/123 wide and 1,174/2,304 all-date closures. After an up week in WTI before the trigger, 3/21 closed by +60 against 6/20 after a flat or down week, versus 123/795 wide and 2,304/4,623 all dates. Matching today’s weekly sign pattern, linked majority and at least four of seven regime flags left one case.

[Year-turn legs, linked markets and regime](detail/t04_extra.md) · [Pre-event splits](data/t04_odds.csv) · [Nearest five](data/t04_nearest.csv) · [Dated sources](data/t04_sources.csv)

![WTI and 10y gap, rolling against 8 Dec anchor, 8–24 Dec 2026](charts/t04.png)

## 5. Equity reversals were concentrated in strong-dollar Januaries

**THIN.** When DXY ended December above its 50-session mean, the previous year’s equity leaders lagged the losers over the next 20 local closes in **9/10** years, versus **13/25** all Januaries and **63/146** comparable DXY-high month-ends. By close 5 it was only 6/10 versus 11/26 all Januaries. Six DXY-high years lack full baskets. Holding the end no later than January’s last close gives 8/9 versus 10/23. The +20 pattern also appeared in July, 9/14 versus 12/27.

Last December, June or any month-end close → local session 5 or 20, 1995–2026 starts. **Best third beat worst** in x/n turns. Parentheses give the median spread in percentage points, or bp of yield change. Session 20 can spill into the next month.

| Market | Jan 5 | Jul 5 | All 5 | Jan 20 | Jul 20 | All 20 |
|---|---:|---:|---:|---:|---:|---:|
| G10 FX | 17/32 (+0.04) | 20/32 (+0.20) | 180/384 (-0.09) | 13/32 (-0.65) | 11/32 (-0.30) | 189/375 (+0.02) |
| Asia FX | 19/32 (+0.15) | 16/32 (-0.01) | 202/381 (+0.05) | 21/32 (+0.25) | 16/32 (-0.03) | 206/369 (+0.13) |
| Equities | 15/26 (+0.62) | 16/28 (+0.39) | 188/354 (+0.14) | 12/25 (-0.44) | 15/27 (+0.52) | 167/293 (+0.27) |
| Commodities | 14/29 (-0.01) | 17/30 (+0.56) | 201/378 (+0.25) | 14/27 (+0.46) | 16/29 (+0.48) | 172/353 (-0.24) |
| 10Y yields | 15/32 (-0.43) | 19/32 (+1.98) | 183/378 (-0.23) | 14/32 (-5.27) | 18/32 (+2.53) | 178/361 (-0.10) |

**Pre-turn split.** From December close through session 20, individual winning indices rose 74/138 after an up week and 28/41 otherwise, versus 103/181 all January observations and 1,281/2,143 all month-ends. Names in a year move together.

**2026 so far.** From the final 2025 marks through 23–25 Dec, Taiwan, Korea and Japan led equities. DXY was above its 50-day mean on 24 Dec. No prior month-end matched all seven measured conditions. Ranks can change through 31 Dec. Tax-loss selling can affect US stocks at year-end ([Poterba & Weisbenner, 1998](https://www.nber.org/papers/w6616)). The cross-country dollar link and other seasonal stories are unknown.

[Full ranking, layers and dates](detail/t05_extra.md) · [Pre-turn splits](data/t05_pre.csv) · [Nearest five](data/t05_nearest.csv) · [Close audit](data/t05_dates.csv)

![Equity leaders underperformed more often after strong-dollar Decembers, with June and all month-end comparisons](charts/t05.png)

## 6. January missed no more often than the full year

**THIN.** The same five numeric year-end calls missed three times in January, four by March and three by year-end. Three were single-house USDINR forecasts. Broadening the sample to poll headlines makes January look worse, but several give no end-of-year level. The January story is unknown.

Final December ECB reference rate → final January, March or following December rate. Cells show **misses / calls vs misses / comparable turns**. Replay each direction in the same pair over all 20 complete years since December 2005, or 21 for January and Q1 where available. Repeated pairs get repeated weight.

| Sample | January | Q1 | Full year |
|---|---:|---:|---:|
| December, numeric, same completed years | 3/5 vs 48/100 | 4/5 vs 51/100 | 3/5 vs 34/100 |
| December, numeric, including 2025 where measurable | 4/8 vs 76/168 | 5/8 vs 78/168 | 3/5 vs 34/100 |
| December polls including directional headlines | 5/6 vs 55/120 | 3/6 vs 54/120 | 4/6 vs 47/120 |
| Separate November RBA poll, December quarter | 10/20 vs 208/420 | 11/20 vs 224/420 | 8/19 vs 180/380 |

**Pre-turn split.** Numeric January misses were 2/3 after the pair rose over the previous 21 fixes and 2/5 otherwise, versus 4/8 overall. Three of four December 2025 EURUSD houses were below 1.1750. Spot gained 1.44% in January, then stood 2.14% below December at Q1.

**Current surveys.** The 18 Dec BoE one-year GBPUSD median was 1.3200 (67 answers), 3.33% above 24 Dec spot. A 23 Dec report put end-2027 USDJPY at 153 (over 40 forecasts since mid-November), 5.53% below 161.95. The RBA’s November range for AUDUSD in Q4 2027 was 0.67–0.78. **All 29 answers exceeded the 24 Dec fix of 0.65166.** Only 1/20 previous ranges sat entirely above the corresponding fix. This measures the distance to an older survey. December remains open.

[Seven pairs and horizons](detail/t06_extra.md) · [BoE and RBA](data/t06_surveys.csv) · [Sources](data/t06_sources.csv) · [Splits](data/t06_pre.csv) · [Nearest five](data/t06_nearest.csv)

![Year-end FX calls, actual quote changes and comparable December miss counts](charts/t06.png)

## 7. China’s official PMI and the 50 threshold

**A beat below 50 looked different by copper venue.** On the 12 releases with the same D0 closing date, Shanghai rose 9 times and COMEX 3, versus 74/142 and 68/142 across paired releases. The ordinary-release counts were 64/128 and 60/128. Both contracts had different currencies and closing hours.

Manufacturing, Jan 2012–Nov 2026. Cells give **up/n · median % · median absolute %**. FX runs from the last completed pre-release minute. D0 runs from the prior close to the first local close within two calendar days. Ordinary means |z| < 1. The two beat columns exclude exactly 50.

| Market and window | Beat below 50 | Beat above 50 | Ordinary | All releases |
|---|---:|---:|---:|---:|
| AUDUSD +30m | 7/12 · +0.02 · 0.07 | 23/42 · +0.01 · 0.08 | 53/112 · -0.01 · 0.07 | 58/121 · -0.01 · 0.07 |
| AUDUSD +60m | 9/12 · +0.07 · 0.08 | 23/42 · +0.02 · 0.11 | 59/111 · +0.01 · 0.10 | 65/120 · +0.02 · 0.10 |
| USDCNH +60m | 4/12 · -0.02 · 0.06 | 14/39 · -0.03 · 0.07 | 38/97 · -0.02 · 0.06 | 41/105 · -0.02 · 0.06 |
| HSCEI D0 | 10/13 · +0.51 · 1.07 | 31/56 · +0.03 · 0.82 | 80/153 · +0.04 · 0.93 | 89/169 · +0.08 · 0.95 |
| SHFE copper D0 | 9/12 · +0.21 · 0.43 | 32/53 · +0.13 · 0.61 | 72/144 · +0.01 · 0.61 | 82/158 · +0.06 · 0.61 |
| COMEX copper D0 | 3/13 · -0.47 · 0.72 | 36/59 · +0.35 · 0.83 | 72/156 · -0.04 · 0.76 | 84/174 · -0.02 · 0.80 |
| Dalian ore D0 | 8/12 · +0.50 · 0.70 | 30/47 · +0.76 · 1.18 | 69/129 · +0.14 · 1.11 | 76/141 · +0.17 · 1.13 |
| CME ore D0 | 6/13 · -0.02 · 0.22 | 28/59 · +0.00 · 0.79 | 63/152 · -0.06 · 0.53 | 73/170 · -0.06 · 0.61 |

**THIN, 30–31 Dec.** COMEX rose 1/8 at D0 versus 72/156 ordinary and 84/174 overall. The chance of at most one rise at that base is 4.3% under independent draws. The year-end story is unknown. Across all manufacturing dates, Shanghai copper rose at D0 on 43/91 after a positive five-session run-up and 39/67 otherwise, versus 72/144 ordinary and 82/158 overall.

The staged 26 Dec calendar lists **31 Dec, 09:30 Singapore**, manufacturing forecast 49.5. No non-manufacturing forecast is shown there. Forex Factory supplies the historical consensus. Its official non-manufacturing series includes construction. Pure services consensus is unavailable.

[All release windows, ordinary days and year-end legs](detail/t07_tables.md) · [Surprise ledger](data/t07_calendar.csv) · [Pre-event splits](detail/t07_splits.csv) · [Five nearest](detail/t07_nearest.csv)

![Manufacturing beats by threshold, local closes versus FX at 60 minutes](charts/t07.png)

## 8. Prompt gas rose in just two of thirteen announced cuts by D+1

**January 2025 was one of the two.** After Ukraine stopped transit, TTF rose 1.70% from 31 Dec to 3 Jan, then stood 3.01% below the same start on 6 Jan. Seven of the thirteen cases cluster in 2022. The EU18 storage deficit on 21 Dec 2026 was 18.66 percentage points against the same date in the prior five years, versus 5.22 on 1 Jan 2025 against its own five years.

| Prior close to first session on or after cutoff, then through +1 or +2 | M1 up / all dates up | Median M1 / all | Winter−summer wider / all |
|---|---:|---:|---:|
| D0 · 1 close | 5/13 vs 2,620/5,410 | −1.33% / −0.04% | 5/11 vs 2,130/4,411 |
| +1 · 2 closes | 2/13 vs 2,606/5,361 | −2.33% / −0.09% | 6/11 vs 2,050/4,276 |
| +2 · 3 closes | 4/13 vs 2,541/5,312 | −2.12% / −0.17% | 4/11 vs 2,033/4,172 |

After an up week, 1/9 rose through +1 vs 1,226/2,481 comparable dates. After a flat or down week, 1/4 vs 1,317/2,730. Both **THIN**. [EIA, 21 Dec](https://www.eia.gov/todayinenergy/detail.php?id=68645) puts **all Russian LNG imports** under the 1 Jan 2027 EU cutoff. The later stage appears to cover pipelines. Private termination clauses and exceptions remain unverified. Across the 17 closes from 1 to 24 Dec, January TTF fell 23.76% and its premium over February slipped from €0.46 to −€0.03/MWh. The full seasonal strips end 12 Nov.

[Case table, year-turn legs and closest five](detail/t08_tape.md) · [Legal scope and data gaps](detail/t08_extra.md) · [Pre-event splits](data/t08_splits.csv) · [December quotes](data/t08_december.csv)

![European gas changes from the prior close to D0, D+1 and D+2](charts/t08.png)

## 9. India VIX rose on just one of 22 budget days

**The exception was Sunday 1 Feb 2026.** India VIX rose 10.79% from Friday’s close, then stood 5.36% below Friday by Tuesday. Across all 22, the one-session median was −8.99% versus −0.26% across 4,646 sessions. Even after a flat or down five sessions into the eve it rose 0/9 vs 1,179/2,438 (**THIN**). After an up week it rose 1/13 vs 992/2,178.

| Rises from prior close vs all comparable dates | D0 · 1 session | Through +1 · 2 | Through +2 · 3 |
|---|---:|---:|---:|
| India VIX | 1/22 vs 2,181/4,646 | 3/22 vs 2,198/4,606 | 2/22 vs 2,243/4,583 |
| Nifty | 10/26 vs 2,930/5,451 | 12/26 vs 2,949/5,407 | 16/26 vs 2,987/5,385 |
| USDINR, ECB reference | 13/26 vs 2,810/5,605 | 15/26 vs 2,845/5,546 | 18/26 vs 2,873/5,505 |
| India 10y yield | 17/26 vs 2,717/5,506 | 15/26 vs 2,688/5,462 | 14/26 vs 2,695/5,440 |

D0 is the first dated mark on or after the speech. **A January VIX rise was common even before budgets moved to 1 Feb.** From first to last January close, India VIX climbed into 10/10 budgets held on 1 Feb since 2017 vs 16/17 complete Januarys (**THIN**, 55% chance of ten at that rate). January story unknown. A drop in the [option premium](https://github.com/shivasaikuduka28-spec/quantscreener/blob/b5a3f014f233926f918ff54681308e4462adedce/quantscreener/data/events.py#L9-L12) once the budget is public could explain D0. **1 Feb 2027 is provisional**. Official notice unverified. Only one comparable borrowing forecast found.

[January to eve, every reaction and closest five](detail/t09_tape.md) · [Election years, flows and borrowing](detail/t09_extra.md) · [Splits, dates and thin tails](data/t09_splits.csv)

![India VIX on each Union Budget day and from the first to last January close](charts/t09.png)

## 10. The ringgit weakened against regional peers in two of six cases by +2

**THIN.** USDMYR rose on 6/7 government shocks at D0 versus 2,486/4,847 all dates. Only 4/7 moved above +0.10% versus 1,760/4,847. Two sessions later MYR was weaker against equal SGD and CNH in only **2/6** versus **1,573/3,033**. Two events belong to the same 2021 crisis. Six or more D0 rises have a 7.1% independent-draw probability at that base.

Prior mark to first responsive close D0 and through one and two more sessions, 2008–24 Dec 2026. Cells give **up/n · median % / all dates up/n · median %**, MGS in bp. A rising cross means MYR weakens.

| Market | D0 | +1 | +2 |
|---|---:|---:|---:|
| USDMYR | 6/7 · +0.47 / 2,486/4,847 · +0.00 | 6/7 · +0.38 / 2,485/4,833 · +0.01 | 5/7 · +0.14 / 2,479/4,819 · +0.02 |
| SGDMYR | 4/7 · +0.04 / 2,506/4,847 · +0.01 | 5/7 · +0.25 / 2,536/4,833 · +0.02 | 2/7 · −0.19 / 2,562/4,819 · +0.03 |
| CNHMYR | 4/6 · +0.03 / 1,578/3,096 · +0.01 | 4/6 · +0.36 / 1,580/3,058 · +0.02 | 2/6 · −0.10 / 1,552/3,033 · +0.01 |
| MYR per SGD/CNH basket | 4/6 · +0.04 / 1,593/3,096 · +0.01 | 4/6 · +0.27 / 1,599/3,058 · +0.02 | 2/6 · −0.19 / 1,573/3,033 · +0.02 |
| MYR per G10 basket | 4/7 · +0.14 / 2,398/4,847 · −0.00 | 5/7 · +0.54 / 2,405/4,833 · −0.00 | 4/7 · +0.38 / 2,393/4,819 · −0.01 |
| KLCI | 1/7 · −0.45 / 2,358/4,631 · +0.01 | 4/7 · +0.09 / 2,361/4,610 · +0.02 | 4/7 · +0.64 / 2,373/4,589 · +0.04 |
| MGS 10y | 4/6 · +2.00 / 1,558/4,215 · +0.00 | 3/6 · +1.50 / 1,619/4,034 · +0.00 | 5/6 · +4.00 / 1,617/3,864 · +0.00 |

**21 Dec withdrawal.** From 18 to 23 Dec (D0 +2), USDMYR moved −0.384 log %. Broad USD accounted for −0.164 at unit beta, leaving −0.220. The regional basket moved −0.009, leaving −0.375. At 17:00 Kuala Lumpur the regional residual was −0.207. These are accounting comparisons. On 25 Dec Anwar still claimed support. The last MGS observation was 16 Dec.

After an up week USDMYR rose at D0 in 5/6 versus 1,290/2,473 comparable dates. After a flat or down week, 1/1 versus 1,171/2,309. [Cases, residuals and clocks](detail/t10_extra.md) · [21–25 Dec reports](data/t10_updates.csv) · [Splits](data/t10_splits.csv) · [Nearest five](data/t10_nearest.csv)

![Ringgit against dollar and neighbours over three reference marks](charts/t10.png)
