- **EURAUD earns C** because only 11 of 20 earlier turns fell and a 45-cross search matched or beat the recent 16 of 21 hit count in 55.7% of date shuffles.
- AUD strength drove the average December decline in 2005–25, while EUR weakness accounted for 63 of the 65 log bp EURAUD lost on average in January.
- **The current state weakens the case for lower EURAUD** because just one of the five nearest turns fell, even though all eight broad macro sign matches fell.
- The 10y JGB yield rose 3.5 bp after September’s ¥200bn cut, the only completed exact nominal match with a confirmed after-close release and no policy meeting.
- **The BoJ put ¥180bn of the new ¥200bn monthly cut in 1–10y** and left buying beyond 25y unchanged for the fourth consecutive quarter of roughly ¥200bn cuts.

[All 41 EURAUD turns](tables/euraud_years.csv) · [Japanese notices, missing periods and reactions](tables/jgb_notices.csv)

## EURAUD | The strongest results came early in the discovery sample

**The original numbers cannot all be reproduced.** Both contiguous 20-year samples give 15 declines with a −0.87% median. [Rebuilding the two C18 legs](tables/fx_c18_replay.csv) gives 21 complete turns from 2005 through 2025, 16 lower with a −0.84% median. Ordinary rolling eight-session windows fell 51.7% of the time. The other 231 month ends fell 52.8% of the time. Neither comparison establishes the source of the quoted −0.58% median.

- [Earlier history](tables/fx_robustness.csv) gives −0.21% median and a one-sided p of .377. Before the 1998 conversion turn, DEM/AUD rose in eight of 13 years. The original RBA DEM series failed a [workbook check](changes.md) after the first run. BIS replaced it under a second lock. UK daily spot confirms the weak early result.
- [The G10 search](tables/fx_placebo.csv) raises EURAUD’s two-sided p from .026 to .472 using the best standardized score. Its BH q is .578. No cross or designated peer clears 10%. At least one cross met **both** original hurdles of 15/20 and a median of −0.58% or lower in 52.9% of shuffles for 2005–24 and 51.0% for 2006–25.
- [The joint equity, metals and China residual](fx.md#removing-contemporaneous-risk) still falls in 15/21 recent turns. Repeating the search on residuals gives maximum p .501. Simple equity beta is insufficient, and a recurring directional flow remains unproven.
- **The endpoint hides the exposure.** By 31 December just 24% of the eventual decline had occurred in the median winning year. The median adverse move using intraday ranges was 0.92%. The 2018 turn finished 0.24% lower after trading 3.91% above entry on 3 January 2019.

[At the 24 December 2026 close](state.md), EURAUD had already fallen 1.25% in five sessions. The five closest turns returned a median +0.96%, versus −0.92% for the other 30. None of the eight sign matches was among those five. The current S&P and US 10y gaps were smaller than in every sign match. Leveraged funds’ EUR short was the largest share of open interest in 156 weekly readings, while asset managers leaned the other way. EUR short covering is the clearest positioning risk. The two futures legs do not identify cross exposure.

![EURAUD annual changes, USD leg decomposition and shuffled winners](charts/euraud.png)

## JGBs | The schedule clock changes the inference

**The median next-session 10y move was −4.2 bp after three similar announcements and +0.5 bp across 35 ordinary quarter ends.** The only two precisely timed schedules moved in opposite directions. The three-event 10y median becomes **+1.0 bp** if the announcement day is included, and **+2.1 bp** if measured at implementation quarter ends. The latter replaces just one date, 16 June with 30 June.

| 2026 release | Nominal cut per month | Next close | 5y | 10y | 20y | 30y | 10s30s |
|---|---:|---|---:|---:|---:|---:|---:|
| 31 Mar, time unverified | ¥195bn | 1 Apr | −4.9 | −5.1 | −7.1 | −7.6 | −2.5 |
| 16 Jun, 15:00 JST, policy day | ¥195bn | 17 Jun | −4.8 | −4.2 | −3.0 | −3.8 | +0.4 |
| 30 Sep, 17:00 JST | ¥200bn | 1 Oct | +0.8 | +3.5 | +3.3 | +2.4 | −1.1 |
| Other quarter ends, n = 35 | — | Median | +0.5 | +0.5 | +0.6 | +0.8 | +0.2 |

Changes in bp at the MOF 15:00 Tokyo fix. Positive 10s30s means steepening. [Dated observations](tables/jgb_windows.csv) and [comparison groups](tables/jgb_stats.csv).

- The curve steepened on the next session after **all six ¥400bn steps**, versus one of three ¥200bn steps. USDJPY fell on all six and rose on all three at 17:00 New York. At the Fed noon fixing only one of the three USDJPY rises survives. The two sizes belong to successive policy periods. A size effect cannot be identified.
- Across 14 completed schedule cuts the median next-day 10y change was zero. The [prior press record](jp_sources.md) establishes direction for only two schedule cuts and one policy announcement. No explicit contrary call was verified. The three small cuts followed public guidance and all three lack a verified advance press call on that specific step. There is no reliable surprise comparison.
- The [Q1 2027 plan](inputs/jp_maturities.csv) takes monthly buying to ¥2.07tn nominal plus ¥30bn of linkers. Only ¥20bn comes out of 10–25y, down from ¥45bn in March. The 25 December notice arrived at 17:00 JST. The next Tokyo close is 28 December, outside this 26 December study. **No current reaction is measured.**

![BoJ schedule dates, daily changes and distribution of cuts by maturity](charts/jgb.png)

## Evidence limits

[FX test](fx.md) · [State and positioning](state.md) · [Japan event study](jgb.md) · [Japan sources and gaps](jp_sources.md) · [Coverage by task](completeness.md) · [Rules](frozen.md) · [Reproduction](README.md)

The Japanese archive verifies 53 of 85 requested schedule periods. Standard JGB futures end on 1 May 2026 and the separate SGX mini series ends on 18 September. Historical bid–offer and turn-forward quotes are unavailable. Fresh, independently recorded EURAUD turns surviving the same search penalty, or more precisely timed Japanese releases with dated prior expectations, would be the most useful new evidence.
