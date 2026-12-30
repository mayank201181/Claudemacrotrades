# D16b confirmation · 30 December 2026

**These three findings were selected from a scan of twelve topics with many splits each. All three grade C.** Each beat its matched controls. None cleared the search correction or the joint 10% false-discovery threshold.

- **1. JGB auctions · C.** The 10y yield rose at 14/16 sales after eight hikes, against 12/16 matched and 149/264 overall.
  - The 5y and earlier 10y supported the result. A 0.840% block probability rose to 99.995% after allowing for the search.
  - Only 9/16 were higher by the second subsequent close. One January observation cannot establish a New Year effect.

- **2. US jobs · C.** TU moved against payrolls on 12/13 double conflicts versus 41/112 small surprises. Matched pairs gave 11/12 versus 4/12.
  - TY confirmed on 9/13 dates. The fixed 0.0050% shuffle probability rose to 15.44% across the jobs search.
  - At 08:35 only 6/13 were positive after half a tick, with a median of −1.75 units of 1/128. By next close the original count was 7/13.

- **3. Gold after manufacturing ISM · C.** Gold fell 20/24 times by 10:30 against 36/52 headline beats. Matched declines were 20/22 versus 12/22.
  - Silver fell 11/16 times, but gold fell on just 2/7 equivalent services prints. Search adjustment took 0.085% to 80.59%.
  - At 10:01, 15/23 same-instrument shorts gained after cost, median USD 0.62/oz. Gold was lower only 11/24 by the next 13:30.

[Coverage by test](completeness.md) · [Machine-readable verdicts](codex_research.json) · [Frozen protocol](rules/inference.md) · [Sources and reproduction](code/README.md)

## Joint decision

| Item | Fresh evidence | Hit counts, matched cases vs controls | Fixed p | Search p | BH q | Grade |
| --- | --- | ---: | ---: | ---: | ---: | :---: |
| 1 · JGB | Agrees domestically | 14/16 vs 12/16 | 0.840% | 99.995% | 99.995% | C |
| 2 · Jobs | Agrees in rates | 11/12 vs 4/12 | 0.0050% | 15.44% | 46.32% | C |
| 3 · Gold | Mixed | 20/22 vs 12/22 | 0.085% | 80.59% | 99.995% | C |

- **What failed.** Each fixed result looked unusual. Repeating the choices within its D16 topic lifted every probability above 5%. Applying Benjamini–Hochberg to those three search probabilities left no rejection at 10%. The smallest was 15.44%, already above the first 3.33% cutoff. [Full precision](joint_chance.csv)
- **How to read the grades.** With fresh agreement, a strictly higher matched hit rate, search p below 5% and BH q at most 10% are three separate requirements. All three give A, one failure gives B, two or more give C. Mixed fresh direction also gives C. A reversal gives D. The first item counts eight BoJ decisions, each with two sales. The US items count releases.
- **Limits.** Each test uses 20,000 shuffles with ties included and one added to both tail count and draw count. Search meant the largest absolute standardized gap in the JGB study and the smallest exact tail in each US study. These are different within-topic corrections. They leave the original choice among twelve topics unmeasured. Markets moving on the same news share risk. The fresh tests are cross-checks, with no claim to an independent forward sample.
- **Observed paths.** The [bar and close ledger](path_marks.csv) covers the 108 measured paths, including both US entry times, the three fully observed older payroll dates and the Japanese cash and futures series. Each bar records the worst, best and last signed move from the first anchor before costs. The [offline check](code/path_verify.py) rebases at the actual entry, excludes the entry bar and deducts one round-trip cost. A pre-release anchor describes existing exposure. Only the delayed entry can use the release itself.

## 1. Ten-year JGB auctions in the two months after a BoJ hike

### Prior research

- [Hattori and Takahashi, 2021](https://www.mof.go.jp/pri/research/discussion_paper/ron344.pdf) find a lower auction markup to when-issued yields after Japan changed its 30y format. Pooling long-end sales spans different auction designs.
- [Lou et al., 2013](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1659239) document US Treasury price declines ahead of supply and recovery soon afterwards.
- [Bellia, 2018](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3718948) finds intraday yield pressure peaking near Italian and 10y Bund auctions and easing over the following hours.
- [Lou, Pintér, Üslü and Walker, 2024](https://www.bankofengland.co.uk/-/media/boe/files/working-paper/2022/bond-supply-price-drifts-and-liquidity-provision-before-central-bank-announcements.pdf) find larger pre-news gilt yield increases when issuance coincides with dealers avoiding inventory.
- [Fleming, Liu and Nguyen, 2026](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6447502) link the US intraday rise and reversal to order flow and dealer capacity. None of these studies tests the two-month BoJ filter.

### Fresh evidence and execution

**Eight hikes, two sales each.** The 10y MOF yield rose at both sales after six hikes and at one of two after the other two. Median auction-day change was +1.7 bp against +0.4 bp for all sales. By the second subsequent close only 9/16 were higher, median +0.25 bp, against 137/264 and +0.1 bp overall. All comparisons start at the previous Tokyo close.

![Higher closes after each BoJ hike, against other sessions in the same window and matched sales](jgb.png)

| Panel | Hikes with sales | Up, equal hike weight | Up / unique sales | All sales up | Median bp after hike |
| --- | ---: | ---: | ---: | ---: | ---: |
| Japan 10y, 2005–26 · discovery | 8 | 87.5% | 14/16 | 149/264 | +1.70 |
| Japan 5y, 2005–26 | 8 | 75.0% | 12/16 | 110/264 | +0.75 |
| Japan 20y, 2005–26 | 8 | 50.0% | 8/16 | 101/264 | −0.25 |
| Japan 10y, 1990–2004 | 4 | 87.5% | 7/8 | 87/180 | +3.05 |
| Japan 30y, 2005–26 · already scanned | 7 | 28.6% | 4/13 | 92/214 | −2.10 |
| US 10y, 2005–26 | 34 | 27.9% | 15/50 | 114/249 | −2.00 |
| UK 10y, 2007–26 | 19 | 50.9% | 13/27 | 87/199 | −0.29 |
| Germany 10y, 2007–26 | 17 | 52.9% | 17/32 | 108/253 | +1.00 |

- **Fresh domestic check passes.** The [three prespecified panels](rules/jgb.md) averaged +28.1 percentage points against their own base rates. The 5y and older 10y supplied the clearest support. The 20y beat a low base with only half higher. The 30y went the other way. A holder of long-end duration cannot assume a parallel move.
- The old 10y observations follow [BIS](https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip) increases on 25 Dec 1989, 20 Mar and 30 Aug 1990, and the [11 Aug 2000 BoJ exit from zero](https://www.bis.org/speeches/20180727-economic-activity-prices-and-monetary-policy-japan.pdf). The latter, in the [C12 decisions](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/events.csv), corrects the BIS-only omission. The first three windows supplied 5/6 and the fourth 2/2. The first December leg precedes the sale sample. The two qualifying sales in January 1990 were on the 10th and 30th.
- **No general cross-country result.** US yields rose less often after hikes than at all sales. UK and German hit rates improved modestly. US uses [nominal note sales and reopenings](https://raw.githubusercontent.com/datasets/us-treasury-auctions/3f4f76362b03df0c83f752bc939765be0a782120/data/ten-year-notes.csv), Treasury par closes and D16 Fed decisions. UK and Germany use dated Forex Factory results and fitted BoE and Bundesbank curves, with Bank Rate and ECB main refinancing decisions. These are daily curve marks with differing local fixing clocks. In overlapping windows, 11 US, four UK and four German sale dates count toward two hikes. Each sale counts once in the raw fractions. [All sales](jgb_sales.csv) · [Panel summaries](jgb_fresh.csv) · [Turn splits](jgb_year_turn.csv) · [Source receipts](jgb_sources.csv)
- **Ordinary post-hike drift is too small.** The 10y rose on 155/303 other sessions in those windows, or 51.3% weighting hikes equally. Excluding all regular 2y, 5y, 10y, 20y, 30y and 40y sale dates gives 119/237, or 50.8% equally weighted. The sale-day share exceeded the other-day share in all eight windows. After 19 Dec 2025, December had zero 10y sales and 4/7 other days higher. From 5 January through 19 February 2026, both sales and 16/30 other days were higher. For the one cross-year daily comparison, the 30 December closing mark ended the December leg at 0 bp. The +4.5 bp move to 5 January belongs entirely to January. [Every session](jgb_sessions.csv) · [By leg](jgb_session_legs.csv)
- **Futures are a partial proxy.** The [dated JGB series](https://raw.githubusercontent.com/BorderCollieLover/pysystemtrade/22342a773e310abd63d8281b1b7bee4c0de3f92e/data/futures/multiple_prices_csv_spliced/JGB.csv) has 12 paired marks across six hikes through 1 May 2026. The vendor's 23:00 label does not verify the Osaka close. Comparable contracts fell on 10/12 dates. After a 0.02-point round trip, 9/12 exceeded cost and the median decline net of cost was 0.09 point. On 5 Sep 2006 the raw −0.51 included −0.40 of roll and −0.11 of same-contract change. The other 11 had zero roll. Four later dates have only MOF closes.
- **Timing remains unresolved.** No intraday MOF curve was available. On eight dates with hourly futures, prices fell on 4/8 up to the morning mark, 7/8 from there through the 12:30 Tokyo bar, and 4/8 thereafter. Median changes were +0.02, −0.105 and −0.01 point. The clock assumes UTC start labels, consistent with the observed 08:45 and 12:30 Tokyo session opens. The middle interval straddles 12:35. It cannot distinguish concession from a reaction to the result.

### Chance

Only **167 of 20,000** random reallocations of the eight two-sale blocks matched 14 rises. The one-sided probability was **0.840%** with the add-one correction. Across the actual D16 topic search, **19,999 of 20,000** matched or exceeded the observed standardized gap of 2.58 in absolute value, giving **99.995%**. The search test fails at 5%. The joint BH q is **99.995%**, above 10%. Even with the support from other tenors and matched sales, a holder cannot take the historical 87.5% as a forward probability.

Each draw synchronizes the two tenors, three markets, six return windows and all scope and state splits. Of 3,114 recorded return cells, 2,995 had nontrivial sample counts. The search includes the five prior sessions because D16 looked at them. The response ends by the second subsequent close. This asks whether *any* cell could look as exceptional under random assignment. The many overlapping cells need no independence assumption, although month blocks must be exchangeable under the null. Cross-topic selection from twelve studies remains outside this correction. [Permutation counts](jgb_chance.csv) · [Search code](code/jgb.py)

### Matched controls

**14/16 versus 12/16**, a 12.5 percentage point advantage. Only four pairs disagreed, three in favour and one against. Across hikes, three improved, four tied and one worsened. The advantage passes the specified directional test with little margin. All 16 controls were distinct, matched exactly on a trailing one-year high at the prior close, including one high case. The absolute gap in the preceding 20-session yield change was 0.05 bp at the median and 3.8 bp at worst. [Pairs with December and January legs](jgb_matches.csv)

### Fragility

| Fixed description | Hikes | Sales higher | Equal-hike share | All comparable sales |
| --- | ---: | ---: | ---: | ---: |
| One month | 8 | 7/8 | 87.5% | 149/264 |
| Two months | 8 | 14/16 | 87.5% | 149/264 |
| Three months | 8 | 19/24 | 79.2% | 149/264 |
| Four months | 8 | 25/30 | 83.3% | 149/264 |
| Omit 14 Jul 2006 | 7 | 13/14 | 92.9% | 149/264 |
| Omit 21 Feb 2007 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 19 Mar 2024 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 31 Jul 2024 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 24 Jan 2025 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 19 Dec 2025 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 16 Jun 2026 | 7 | 12/14 | 85.7% | 149/264 |
| Omit 18 Sep 2026 | 7 | 13/14 | 92.9% | 149/264 |
| 2024–26 | 6 | 11/12 | 91.7% | 23/36 |
| January | 1 | 1/1 | 100% | 14/22 |
| First regular sale after New Year | 1 | 1/1 | 100% | 14/22 |
| Excluding either group | 8 | 13/15 | 87.5% | 135/242 |

Every January 10y was the first regular nominal sale among the covered tenors. None occurred on the year's first Tokyo session. The sole post-hike January observation, 6 Jan 2026, went from +1.2 bp on the day to −2.8 bp by the second subsequent close. The four-month description includes overlapping windows and stops before January 2027 for the September hike. It describes eligibility only. [Full sensitivity table](jgb_fragility.csv)

### Path and holder impact

[Each case](jgb_path.csv) includes prior and sale dates, signed moves, next two closes, contracts, roll, costs and the worst and best observed changes. The cash proxy deducts 0.2 bp from a yield rise. Its net median was +1.5 bp with a range of −5.1 to +12.5 bp. Entry and exit bound the cash path. The eight sampled futures paths include hourly closes and deduct 0.02 point from a price decline. Worst observed net mark was −0.40 point on 3 Feb 2026 and best was +1.46 on 6 Aug 2024. True intervening extremes are unknown. A duration holder faced a real one-session drawdown in several episodes, but the apparent frequency fails the search test and much of the effect faded by day two.

### Current information

- [BoJ decision](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/details/t11_boj.csv) on **18 Dec 2026**, effective 21 Dec at 1.50%. No later 10y sale in December. The [28 Dec MOF announcement](https://www.mof.go.jp/english/policy/jgbs/auction/calendar/announcement/auct20261228ea.htm) lists **about ¥2.6tn** for **5 Jan 2027**. The January leg has yet to occur.
- [MOF 10y constant maturity](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv) last returned **2.765% on 25 Dec 2026**, stale by three Tokyo sessions at 30 Dec 15:38 UTC. The English and [Japanese](https://www.mof.go.jp/jgbs/reference/interest_rate/jgbcm.csv) feeds stopped there. The preceding calendar year ran from **2.039%** on 26 Dec 2025 to **3.111%** on 7 Oct 2026. The [two calendar legs](jgb_lookbacks.csv) ran from 2.039% to 2.066% over 26–30 Dec 2025 and from 2.083% to 3.111% over 5 Jan–25 Dec 2026. The reference close immediately before the January sale is still unknown. [Published range](jgb_today.csv)
- The separate [Naver 10y mark](jgb_market_quote.csv) was **2.776% for 30 Dec 2026**, captured at 15:26 UTC in a [dated public snapshot](https://raw.githubusercontent.com/fdo2a/fdo2a.github.io/21d8870d56aaeabe61473785db4553205be96607/japan/data/daily/candidate/2026-12-30.json). It ran 3.7–4.5 bp below MOF on the [six common closes on 17–24 Dec](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/details/t11_crosscheck.csv). It is excluded from the official series and all calculations.

## 2. US jobs when unemployment and earnings both contradict a small payroll surprise

### Prior research

- [Krueger (1996)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=8158) linked stronger hourly wages and employment to higher long yields. Unemployment and revisions carried little independent weight in that sample.
- [Beechey & Wright (2007), footnote 8](https://www.federalreserve.gov/pubs/feds/2007/200705/200705pap.pdf) found the rounding effect on unemployment easier to detect after excluding payroll errors over 150k. This offers weak support for a size effect.
- [Beechey & Wright (2008), Table 3](https://www.federalreserve.gov/pubs/feds/2008/200839/200839pap.pdf) estimated 10.34 bp on five-year yields per standard-deviation payroll beat versus 3.57 bp for stronger unemployment news.
- [Gilbert et al., FEDS 2015-046](https://www.federalreserve.gov/econresdata/feds/2015/files/2015046r1pap.pdf) found payroll news explained over 20% of announcement-day yield variation against about 2% for unemployment.
- [Ederington, Guan & Yang (2019)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3442501) found the headline dominated dollar reactions, with additional effects from unemployment and revisions. None tests this exact three-way split.

### Fresh evidence and execution

**The first five minutes account for 58.5 of 67.5 signed 1/128 points across 13 dates.** At 08:35, the median remaining move after cost was −1.75 with only 6/13 positive. The mean was still +0.33, but the best single delayed outcome (+12.25) exceeded all 13 combined (+4.25). A holder could see the components dominate the initial repricing without further follow-through. By the next 15:00 New York mark only 7/13 remained on the original side.

![Net low, high and endpoint in TU for both measurement clocks](jobs.png)

[All 239 reports](jobs_roster.csv) · [13 case records](jobs_events.csv) · [Comparisons](jobs_diagnostics.csv) · [Source receipts](jobs_sources.csv)

A payroll beat and unexpectedly high unemployment plus a monthly earnings miss count as a conflict. Reverse all signs for a payroll miss. Require a nonzero payroll surprise strictly below 50k in magnitude. Count TU, FV or TY up on a beat or down on a miss. Reverse price signs for the dollar. Keep flat responses in the denominator. All first-hour figures run from the final bar ending at 08:30 to 09:30 New York.

| Same dates | Against payrolls | Signed median | Evidence |
| --- | ---: | ---: | --- |
| TU, two-year | 12/13 | +3 in 1/128 | Discovery, versus 41/112 small surprises |
| TY, ten-year | 9/13 | +9 in 1/64 | New market on all dates |
| FV, five-year | 2/4 | −3 in 1/128 | New market on four dates |
| DXY cash index | 0/1 | −0.106 point | Only 7 Feb 2025 has the exact hour |
| DX future | 8/12 | +0.0875 point | No 9 Mar 2007 mark |
| Six-leg dollar basket | 9/13 | +8.50 price bp | OANDA spot reconstruction |
| USDJPY | 7/13 | +13.19 price bp | Mean −3.01 bp, heavily affected by 7 Jun 2013 |

- **Fresh rates direction passes.** Giving each date one vote and averaging available TY and FV indicators within a date gives 9.5/13, or 73.1%. FV alone was evenly split. The TY and FV checks share the announcement and rate risk with TU. The FX series have no vote. D16 had already examined USDJPY, DX and DXY.
- **Clock check.** For TU and TY the [D16 convention](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/code/t04_prices.py) converts Chicago bar ends to New York by adding one hour. Each TU and TY window has all 13 required marks. Independent [Polygon bars](https://github.com/kyewellsthebest/FutureTradingBot/blob/80ca34f0a1f12ea452ba86ba62600514691cba2d/research/fetch_polygon_history.py) use UTC starts plus five minutes. The two overlapping TU hours agree exactly, two of three TY hours agree exactly and one differs by 1/64.
- **FV coverage.** [Non-jobs mornings](jobs_clock.csv) identify the same five-minute timestamp adjustment against TY for all seven candidate months from 2019. The DexWilder FV tape passed the coverage and clock checks for May 2022, August 2023 and February 2025. Four other months lacked 200 paired non-release FV changes. The separate Polygon tape supplies 1 Sep 2023. A missing hour stays missing. The separate FV prior-close comparison gave 7/13 on both the dated and Yahoo strips. They agree on signs, though the respective median signed moves differ at +6 and +5 in 1/128.
- **Roll.** [Carver contract IDs](jobs_events.csv) show a single contract per series per event day for all 13 dates. The 2025 IDs use the [later archive](https://github.com/BorderCollieLover/pysystemtrade/tree/22342a773e310abd63d8281b1b7bee4c0de3f92e/data/futures/multiple_prices_csv_spliced), which also supplies DX. Dated FV daily marks have zero roll on 13/13. The independent identifiers cannot prove which contract a continuous feed used. The TU, TY, DX and DexWilder FV intraday strips assume zero roll. Polygon rolls at midnight UTC, so the 1 Sep 2023 FV hour includes zero roll by construction. Its quarterly convention can retain a different, less liquid delivery month.
- **Next-close TU.** [All 13 changes](jobs_rolls.csv) from the pre-release anchor to the next 15:00 mark agree with the raw strip. Independent delivery IDs show zero roll on 12/13. The 7 July 2017 case had a +4 move in units of 1/128. Both independent archives omit the 10 July identifier, so its roll contribution is unknown. Each of the six earlier case dates has one recorded delivery month on the day.
- **Dollar check.** [Six spot legs](code/jobs_fx.py) require both exact endpoints and at least 75% of minutes per leg. The OANDA minute ending at the release is the pre-announcement anchor. A [separate raw-bar audit](code/jobs_verify.py) reproduced the DX hours from New York end stamps and the DXY hour from UTC minute starts advanced one minute. Its USDJPY hour reconciles to D16 on all 13 dates. The reconstructed basket agrees in direction with DX on all 12 overlaps and the cash index on its one overlap. It cannot recover an official DXY print.
- **Exactly one component opposing.** TU moved against the headline on 18/53 small surprises, comprising 6/26 unemployment alone and 12/27 pay alone. The other component may be inline. With neither opposing it was 11/46. Together the three groups reconcile to 41/112, including three flats. The case for the joint signal rests on the difference between 12/13 and 18/53.
- **1997–2006.** The [early ledger](jobs_early.csv) has 75 complete triplets from October 2000. No complete earlier triplets were found. Only 13 of 30 small surprises had all TU bars, including three of six double conflicts. All three hit versus 4/13 in the measured small group. The [early calendar](code/jobs_early.py) combines a separate payroll and unemployment survey with the older monthly earnings population. The poll time is unverified. [Historical source list](additional_sources.csv) The source file’s earnings sign differs from the reconstructed sign once on 6 Oct 2006, outside the filter at −69k. The two eras are kept separate. Half the earlier cases are unpriced.

### Chance

**The search changes the verdict.** No fixed-rule shuffle out of 20,000 reached 12/13, giving 0.0050% with the add-one correction. The exact hypergeometric tail is 0.00170%, below that simulation's resolution. In the same 20,000 draws, 3,087 yielded a result at least that rare somewhere in the jobs search. The search probability of **15.44%** fails the 5% test. The [joint adjustment](joint_chance.csv) gives **46.32%**, above the 10% false-discovery threshold. A holder should distinguish a striking historical reaction from a reliable estimate of repeatability.

The [search](jobs_search.csv) uses all eight D16 markets, seven reaction windows where observed, raw and payroll-relative signs in both directions, the 50k cutoff, component cells, Fed actions and nine pre-release state variables. Shared random priorities permute dates within each eligible pool, preserving counts. Of 71,182 comparisons across pools, 26,782 could attain the observed tail even with the most extreme possible allocation. The test compares each draw’s smallest exact tail with the frozen tail. Correlation across windows remains, and the procedure assumes dates within each pool are exchangeable. It does not cover selection across the twelve topics. [Permutation counts](jobs_chance.json) · [Frozen design](rules/jobs.md)

### Matched controls

**11/12 versus 4/12**, a 58.3 percentage point advantage. Eight pairs favoured the conflict, one the control and three were tied on hit status. [Unique controls](jobs_pairs.csv) minimize total distance in absolute payroll surprise among other small releases in the same last scheduled Fed decision category. Median distance was 1k, maximum 10k. Four pairs have opposite headline signs because size takes precedence. Only five hike controls were available for six hike cases, leaving 7 Jul 2017 unmatched. Stage matching cannot control for all differences between cycles.

### Fragility

| Descriptive slice | Against payrolls by 09:30 | Signed median, 1/128 | All gaps within cutoff |
| --- | ---: | ---: | ---: |
| Below 25k | 7/8 | +3 | 30/70 |
| Below 35k | 8/9 | +3 | 33/88 |
| Below 50k, frozen | 12/13 | +3 | 41/112 |
| Below 75k | 16/21 | +3 | 52/150 |
| Since 2015 | 10/11 | +3 | — |
| Since 2019 | 6/7 | +3 | — |
| Hiking cycle starting 30 Jun 2004, observed from 2007 | 1/1 | +26 | — |
| From 16 Dec 2015 | 3/3 | +3 | — |
| From 16 Mar 2022 | 3/4 | +6.5 | — |
| From 16 Sep 2026 | 0 observations | — | — |
| Across hiking cycles | 7/8 | +6.5 | — |
| Outside hiking cycles | 5/5 | +3 | — |
| Last scheduled Fed action hike / hold / cut | 5/6 · 6/6 · 1/1 | +3 · +6.75 · +0.5 | — |

An episode runs from the first hike until the next cut using [Fed decisions](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/details/t05_policy.csv) strictly before release. That includes intervening holds. The 75k description adds only four hits in eight extra cases. The positive median persists, but the 2022 cycle contains the largest loss. The original rule stays fixed.

### Path

Signed moves are in 1/128 of a price point. For each entry take the worst and best five-minute extremes through 09:30, including entry at minus cost. Exclude the bar ending at entry. Charge half a tick once per round trip using the prior 31 days' quote grid. That is 0.50 units on the first six dates and 0.25 on the final seven. Holding cost fixed at 0.50 gives the same 6/13 positive delayed results, mean +0.19 and median −2.00. These marks do not include a queue or extra market impact. The 08:30− anchor measures exposure already held. The 08:35 entry can condition on the published numbers.

| Date | NFP k | U3 pp | AHE pp | 08:30− worst | Best | Net | 08:35 worst | Best | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2007-03-09 | −3 | −0.1 | +0.1 | −0.5 | +26.5 | +25.5 | −1.5 | +8.5 | +7.5 |
| 2013-06-07 | +8 | +0.1 | −0.2 | −1.5 | +6.5 | +2.5 | −5.5 | +0.5 | −2.5 |
| 2015-09-04 | −42 | −0.1 | +0.1 | −11.5 | +10.5 | +8.5 | −2.5 | +6.5 | +4.5 |
| 2016-02-05 | −38 | −0.1 | +0.2 | −3.5 | +17.5 | +12.5 | −2.5 | +13.5 | +8.5 |
| 2017-07-07 | +47 | +0.1 | −0.1 | −2.5 | +6.5 | +2.5 | −4.5 | +0.5 | −2.5 |
| 2018-07-06 | +18 | +0.2 | −0.1 | −0.5 | +5.5 | +1.5 | −3.5 | +0.5 | −2.5 |
| 2020-09-04 | −4 | −1.4 | +0.4 | −0.25 | +2.75 | +2.75 | −0.75 | +1.25 | +1.25 |
| 2022-05-06 | +38 | +0.1 | −0.1 | −8.75 | +10.25 | +2.75 | −13.25 | +3.75 | −1.75 |
| 2022-09-02 | +20 | +0.2 | −0.1 | −6.25 | +18.75 | +15.75 | −8.75 | +15.25 | +12.25 |
| 2023-08-04 | −18 | −0.1 | +0.1 | −26.25 | +12.25 | −25.75 | −18.75 | +7.25 | −18.25 |
| 2023-09-01 | +18 | +0.3 | −0.1 | −10.75 | +17.25 | +9.75 | −7.75 | +1.25 | −3.75 |
| 2025-02-07 | −26 | −0.1 | +0.2 | −22.25 | +6.75 | +4.25 | −0.75 | +6.75 | +4.25 |
| 2025-12-16 | +13 | +0.1 | −0.2 | −1.25 | +15.25 | +0.25 | −4.25 | +4.25 | −2.75 |

Earlier measured cases, same units, worst / best / endpoint after cost. On 3 Sep 2004 these were −19.5 / +100.5 / +36.5 from 08:30− and −2.5 / +11.5 / +7.5 from 08:35. The extreme is a first-bar print whose execution cannot be verified. On 4 Mar 2005 they were −11.5 / +13.5 / +13.5 and −4.5 / +8.5 / +8.5. On 3 Nov 2006 they were −0.5 / +30.5 / +27.5 and −2.5 / +8.5 / +5.5. The other three cases had only 6/13 marks on 3 Nov 2000, 12/13 on 5 Jan 2001 and 7/13 on 2 May 2003. No reaction window crossed 31 December.

### 8 January 2027 at 08:30 New York

| [Vendor snapshot or source revision](forecasts.csv), UTC | Payrolls | Unemployment | Earnings m/m |
| --- | ---: | ---: | ---: |
| TradingView · 30 Dec 15:09 | +67k | 4.1% | +0.3% |
| FXStreet · 30 Dec 13:43 | — | — | — |
| Myfxbook · 28 Dec 01:54 | +25k | 4.1% | +0.2% |
| Forex Factory · 28 Dec 01:53 | — | — | — |

The 42k gap is nearly the entire 50k cutoff. A payroll print between +25k and +67k changes sign across sources, and a +0.2% earnings print is either inline or a miss. No authenticated common poll median was available as of 30 December at 15:28 UTC. Blank forecasts stay blank.

## 3. Gold after a manufacturing ISM beat and prices miss

### Prior research

- [McCoy, Modugno, Palazzo & Sharpe, Tables A.1–A.2](https://www.federalreserve.gov/econres/notes/feds-notes/macroeconomic-news-and-stock-prices-over-the-fomc-cycle-20201014.html) report Bloomberg alert relevance of 95 for the manufacturing headline and 74 for prices paid. Those weights measure attention.
- [Boehm & Kroner, IFDP 1371](https://www.federalreserve.gov/econres/ifdp/files/ifdp1371.pdf) separate ISM activity and price news. Their half-hour Treasury estimate on manufacturing headline news is positive, consistent with a rates channel.
- [Beechey & Wright, Table 3](https://www.federalreserve.gov/pubs/feds/2008/200839/200839pap.pdf) estimate +1.89 bp in five-year TIPS yields versus +0.24 bp in inflation compensation per one-standard-deviation NAPM beat over −15 to +15 minutes.
- [Gürkaynak, Kısacıkoğlu & Wright, NBER 25016](https://www.nber.org/papers/w25016) find a latent release-detail factor improves on headline surprises alone. None of these studies validates this gold split.

### Fresh evidence and execution

**Mixed.** Silver fell on 11/16 covered dates, but gold fell on just 2/7 services releases with the same split. Both needed a majority under the [frozen rule](rules/gold.md). The dollar rose broadly, yet the services result weakens the case that prices below forecast reliably add to a strong headline. A holder saw first-half-hour pressure more often than a lasting decline.

The [D16 roster and marks](https://github.com/mayank201181/Claudemacrotrades/tree/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/details) cover 238 eligible releases from 2007 to 2026 after two clock or correction exclusions. Of the 238 releases, 48 met both surprise conditions. The [event ledger](gold_events.csv) has 113 exact gold windows from May 2017, covering 24 of those 48 signals. From just before 10:00 to 10:30 New York, **20/24 fell** against 60/113 overall, 36/52 headline beats and 16/28 other beats. From the original anchor, 18/24 were lower at 13:30 that day and **11/24** at the next 13:30. Ties count as failures.

| Check | Direction | Hits | Median change |
| --- | --- | ---: | ---: |
| Gold, manufacturing | Lower | 20/24 | −17.66 bp |
| Spot silver, frozen sample | Lower | 11/16 | −16.72 bp |
| Spot silver, supplementary Dukascopy minutes | Lower | 5/6 | −25.83 bp |
| Spot silver, supplementary HistData minutes | Lower | 1/1 | −36.20 bp |
| Cash DXY | Higher | 5/5 | +6.77 bp |
| Six-leg spot dollar reconstruction | Higher | 21/24 | +6.06 bp |
| DX futures | Higher | 17/21 | +6.26 bp |
| Five-year US real yield, prior to same-day Treasury mark | Higher | 16/24 | +2.50 yield bp |
| SLV, prior close to same-day close | Lower | 16/24 | −28.74 bp |
| Gold, same split in services | Lower | 2/7 | +8.29 bp |
| Gold, manufacturing miss and prices beat | Higher | 14/25 | +11.81 bp |

- [Same dates](gold_cross.csv) use the same half-hour except for the two daily rows. The real yield comes from [Treasury’s par real curve](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_real_yield_curve&field_tdr_date_value=2026). Its 16 rises are consistent with pressure on gold, but a daily mark cannot tell a holder whether real rates moved during the release. The [OANDA reconstruction](code/jobs_fx.py) requires all six exact endpoint pairs. Cash DXY, DX and the mirror already featured in D16. Gold rose on 37/61 headline misses overall, compared with 14/25 for the mirror.
- **Spot silver fell on 17/23 measured dates.** The original 11/16 result drives the fresh test. The two later coverage checks are separate. Extending the [Dukascopy minute source](https://github.com/super3461/Trading-data/tree/a97fb0414afadab47f4c8d82ea81e990f96aa133/m1/SILVER_XAG) to 2019–22 recovered six complete windows. It lacked the minute ending at 10:00 on 1 Feb 2019. A separate [HistData bid archive](https://github.com/marounnader993-coder/gym-market-data/blob/16ee81c293acdc69b5c3f9f333938c8ac5ce2d43/README.md) supplied [all 31 marks on that date](gold_silver_gaps.csv). The archive ended on 13 Nov 2026. For 1 Dec 2026 only the dated March silver future was available intraday. It fell 136.12 bp, with zero roll. No return joins different feeds.
- The [services ledger](gold_services.csv) uses [C58 forecasts](https://github.com/mayank201181/Claudemacrotrades/blob/c3ae427be5ee379b78ad69f7af66540829126ee5/research/c58/tables/events.csv). Only 37 of 116 release windows have both forecasts. Seven qualifying observations are too few to establish the opposite direction.
- **What remained at 10:01.** On 23 dates with the original instrument, a short to 10:30 gained after USD 0.30/oz round trip on **15/23**, median **+0.624** and mean **+2.585** USD/oz. The pre-release benchmark on those dates was 18/23 positive after cost, median +2.280. Two dates, 2 February and 1 December 2026, contributed 53.27 of 59.46 USD/oz in summed delayed outcomes (89.6%). The median stayed positive, but a holder cannot extrapolate that mean from a typical release. For 2 November 2026, dated GC has five-minute bars only. A separate Dukascopy spot leg from 10:01 to 10:30 gave +5.673 after cost. No return switches instruments.

### Chance

| Permutation pool | Observed | One-sided probability | Exact check |
| --- | ---: | ---: | ---: |
| All observed gold dates | 20/24 against 60/113 | 0.085% | 0.066% |
| Headline beats only | 20/24 against 36/52 | 3.955% | 3.966% |
| Best result in the D16 ISM search | Frozen all-date tail or smaller | **80.59%** | — |

**Fails the search and joint tests.** The fixed contrast remains unusual even among headline beats. Once all recorded ISM choices are available, four in five shuffles find at least one comparison that rare. The [joint BH value](joint_chance.csv) is **99.995%** against a 10% threshold. Matched outperformance remains descriptive evidence of a reaction. The 20/24 frequency overstates what a holder can rely on from a newly selected split.

[20,000 draws per test](gold_chance.json), seed 161603, include ties and use the add-one correction. The [search ledger](gold_search.csv) covers seven assets, eight windows, both directions, the disagreement cells, raising-year and other-year groups, nine prior-state cutoffs and the Treasury size and employment splits. Common random priorities preserve counts in each eligible pool. Of 11,314 labels, 8,954 distinct comparisons remain after collapsing duplicates. The exact tail is attainable in 6,313. This assumes exchangeability within pools and covers only the ISM topic. The beat-only shuffle conditions on the observed number of falls, so differs from a binomial calculation using 36/52 as a fixed probability.

### Matched controls

**20/22 against 12/22**, a 36.4 percentage point difference. Nine pairs favoured the split, one the control and 12 tied. [Unique matches](gold_matches.csv) minimize total headline surprise distance among other beats with the same last Fed action before release. Median distance was 0.1 index point, maximum 1.1. Only one post-cut control was available for three dates. The omitted 1 April 2020 and 1 October 2025 were both misses for the gold rule, so restriction to matched dates flatters it.

### Fragility

| Descriptive slice | Lower by 10:30 | Median price bp | Lower by next 13:30 |
| --- | ---: | ---: | ---: |
| Frozen | 20/24 | −17.66 | 11/24 |
| Since 2020 | 14/17 | −18.61 | 8/17 |
| Both absolute gaps ≥0.5 | 14/16 | −18.75 | 9/16 |
| Both absolute gaps ≥1.0 | 7/8 | −17.79 | 5/8 |
| Headline only ≥0.5 | 15/17 | −18.88 | 9/17 |
| Headline only ≥1.0 | 9/10 | −19.94 | 6/10 |
| No other US release at 10:00 | 1/2 | −37.15 | 1/2 |

The threshold checks keep the direction, but **22/24 dates shared the exact release minute**, including 21 with construction spending. The [archived calendar](https://github.com/amedrycki/ForexFactoryScraper/blob/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) leaves only 1 October 2025 and 2 February 2026. Those split one each. The [slices](gold_fragility.csv) cannot distinguish an ISM effect from the response to the whole announcement bundle. No substitute rule was selected.

### Path and contract checks

![Worst, best and final net move for each gold case from each entry](gold.png)

[All 24 paths](gold_paths.csv) include the initial cost and every subsequent complete bar through 10:30. Worst and best median moves for the pre-release short were −1.14 and +5.26 USD/oz. On 2 February 2026 the delayed short was down as much as 33.51 before finishing up 30.77. Quoted extremes are bounds, with no assurance of execution. None of the event windows crosses December 31.

- [Source receipts](gold_sources.csv) cover the Exness minute archive and additional tapes. The [D16 clock convention](https://github.com/mayank201181/Claudemacrotrades/blob/173b257d30600dd44e8abeda7598ecd012220f6b/research/d16/code/t02_marks.py) corrects the opening week of May 2017 and 2 February 2018. For 2 November and 1 December 2026, dated GCZ26 and GCG27 match the continuous tape through 10:30 and at the next 13:30. **Roll contribution is zero** on both paths. The DX tape assumes zero intraday roll. A [separate delivery-month archive](gold_dx_contracts.csv) showed a single contract on all 21 measured dates, without identifying the continuous tape's contract.
- **Data revision.** The 1 December D16 move was −93.5441 bp. The fresh [February GC minute tape](https://query1.finance.yahoo.com/v8/finance/chart/GCG27.CMX?interval=1m&period1=1796083200&period2=1796169600) agrees with both five-minute series at −94.9037 bp. The frozen counts, tests and controls keep D16. Intrabar paths use the new quotes. Minor further differences at 11:00 and the same 13:30 on the two futures dates are shown in the path ledger. No direction changed. Yahoo intraday history expires, so [offline checks](code/gold_verify.py) work from the published ledgers.

### Today

**5 January 2027, 10:00 New York.** These are dated calendar forecasts. The vendors disagree and a contributor-level median could not be verified. A print between their estimates can change the classification.

| [Calendar receipts](forecasts.csv) | Snapshot UTC | Headline | Prices paid |
| --- | --- | ---: | ---: |
| [TradingView](https://raw.githubusercontent.com/worrawoot-git/economic-calendar/a96e13aa16d195704582943c8b5aaa8189641d42/data.json) | 30 Dec 2026 15:09 | 55.1 | 69.3 |
| [Myfxbook](https://raw.githubusercontent.com/QuarkFX/forex-economic-calendar/be1ec905b0a5b4fdf36adae7065e3dd8b9f0ee96/output/myfxbook_21days.json) | 28 Dec 2026 01:54 | 55.5 | 68.0 |
| FXStreet and Forex Factory | 30 Dec 13:43 and 28 Dec 01:53 | Blank | Blank |

[Yahoo continuous GC](https://query1.finance.yahoo.com/v8/finance/chart/GC%3DF?interval=1d&period1=1136073600&period2=1798588800) closed at **3,564.20 USD/oz on 29 December 2026**, the last completed US session. That is **6.85% below** the 50-session mean of 3,826.16 and **16.44% below** the 200-session mean of 4,265.56. Both [unadjusted averages](gold_today.csv) include contract changes and serve as background only.
