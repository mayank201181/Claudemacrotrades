# C09 | Which conditions changed the odds?

**Q09 was the only provisional new signal at the 16 December 2026 close.** It suggests a small, short-lived tilt towards a lower S&P 500. SPX crossed into a 10% drawdown with an earlier upturn in permits growth still in the window. SPX fell over 21 sessions in 17/22 fresh episodes (77.3%) against 45.1% matched or 51.5% when the match also requires the drawdown. The median move was -2.48%, versus +0.52% matched. Its five misses had a median +3.21%.

**The drawdown triggered the flag.** Adding the prior month's drawdown status to the match leaves +20.3 pp of lift. Of that, +17.3 pp came from 12 cases already in drawdown. Seven of the ten entries like this one had no other matching year. The only two entries that moved the comparison both rely on August 1973. The Fed's historical tables leave the 1981 turn uncertain and conflict with the 1990 turn. [How the lift breaks down](odds_map.md#entering-a-drawdown)

Two [permits upturns](replication.md#the-permits-window-at-the-cut) qualify, on 29 April and 18 August. Permits growth turned down on 17 July and again on 18 November. The latest reversal was 28 days old at the cut. None of the ten historical drawdown entries had a reversal confined to the last 30 days after its assigned upturn. [Publication dates](turn_attribution.csv)

Since 2018 the lift was +2.2 pp in just three cases. Across held markets it was +12.7 pp on the same 22 dates and +4.4 pp giving each time block equal weight. The search-adjusted p is 1.00.

SPX was below its 200-session average, the Fed phase was hiking and VIX was high. Of the 22 cases, only 29 April 2022 had all three readings recorded together. SPX ended -1.30% over that horizon. The [high-VIX lift](regime_q09.svg) came entirely from two Fed pauses. Only [five of the 22 cases](permit_history.svg) finished lower at all three horizons.

**What would change the reading?** The November reversal reaches 30 days on 18 December. It leaves both upturns eligible on 31 December. A month-end drawdown smaller than 10% would switch Q09 off. Above the 200-session average, Q13 could point the other way. Its survey turn is present in the full history available at the cut and disappears when [each monthly report is saved separately](replication.md#what-changes-when-reports-are-saved-separately). Only a completed month-end matches the historical decisions. [Month-end conditions](odds_map.md#month-end-conditions)

**16 B, four C, no A or D.** All 20 passed the three-era and neighbourhood checks. Sixteen transferred with positive lift to the sealed economies. None cleared the full search. The US median lift of +31.4 pp fell to +5.4 pp abroad and +0.2 pp across other active US months. These selected conditional frequencies would overstate the evidence if used as forecast probabilities.

[First 15](leads_for_pm.md) · [Full CSV](odds_map.csv) · [Snapshot](odds_now.csv) · [Offline lookup](README.md#look-up-a-condition) · [Transfers](holdout.csv) · [All paths](odds_episodes.csv) · [Failures](#misses) · [Study](study.md)

## Flags at the cut

![Seven switched on, six off and seven unknown. All six repeats had less lift than fresh episodes.](odds_now.svg)

The December observation is provisional. One fresh onset, five continuations and a return before the minimum spacing elapsed. Six were off. Seven had insufficient coverage or stale releases. An opposite print is dated even if it arrived too recently to enter the window. All market and publication dates, quality flags and the inactive or unknown reasons appear in [odds_now.csv](odds_now.csv). DXY ends on 15 December, one US session behind.

| ID | Grade | Flag | Market · sessions | Start · month | Later opposite print | Like-for-like history | Lift pp |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Q09](#q09) | B | fresh | SPX down · 21 | 2026-12-16 · 1 | 2026-11-18 | 17/22 · 77.3% vs 45.1% | +32.2 |
| [Q10](#q10) | B | continuing | DXY up · 21 | 2026-05-29 · 8 | 2026-10-16 · since reversed | 81/156 · 51.9% vs 46.4% | +5.5 |
| [Q12](#q12) | B | continuing | NDX down · 126 | 2024-09-30 · 28 | 2026-07-17 | 64/259 · 24.7% vs 25.3% | -0.6 |
| [Q18](#q18) | B | continuing | SPX up · 21 | 2026-11-30 · 2 | 2025-11-07 | 16/25 · 64.0% vs 62.0% | +2.0 |
| [Q19](#q19) | B | continuing | RUT up · 63 | 2026-11-30 · 2 | — | 162/278 · 58.3% vs 62.4% | -4.1 |
| [Q01](#q01) | C | continuing | DXY down · 63 | 2026-11-30 · 2 | — | 35/59 · 59.3% vs 50.4% | +8.9 |
| [Q16](#q16) | B | cooldown | NDX down · 126 | 2026-12-16 · 1 | 2026-11-02 | 0/6 · 0.0% vs 21.4% | -21.4 |

**How many distinct runs?** Month counts include the provisional December reading when dating a run. Q12 is in month 28. Its 259 earlier measured continuations came from 23 runs, including 20 observations from the current run. Only two runs had any measured reading this late. At 244 of the 259 decisions, the previous continuation’s 126-session horizon was still open. Q10 is in month eight, a duration reached in 12 of 26 runs with measured continuations. These counts describe dependence. They leave the original frequencies unchanged. [Run counts](run_support.csv) · [Monthly dates and comparison pools](flag_history.csv.gz)

**What changed since November?** All five continuing flags reuse their previous qualifying turns. Historically 2,646 of 3,327 continuing months reused the same turns while the previous active month’s outcome was still pending. Q16 restarted with a newer petroleum turn. [Compare each repeat with its previous active date](replication.md#what-changed-between-active-months).

Of 486 US onsets, 81 had a later opposing turn inside the lookback. Another 44 already had one by the decision, too recent to enter the lookback. The last known turn still opposed at least one required leg in 112 cases. For Q09 this was 9/22. For Q10 at the cut an October reversal had itself reversed by 17 November. [Trace every decision](turn_attribution.csv).

The grade belongs to the fresh condition. For continuations the counts are active months following another active month. Cooldown counts restarts too close to the previous retained onset. Both sets of months may overlap.

### Which flags share the same evidence?

**The seven active flags do not provide seven independent readings.** All seven appeared together in two earlier month-ends, 28 November 2008 and 29 April 2022. Neither had the same combination of fresh, continuing and early repeat signals. The dates come from the original monthly history through November 2026, without applying the extra freshness check used only at the cut. [All 190 pairs](question_overlap.csv)

* **SPX.** A fresh Q09 and a continuing Q18 pointed in opposite directions over 21 sessions only once, in April 2022. That is also the lone case matching the three market regimes above. Q18 had +2.0 pp of lift across 25 continuing months. All 25 reused the preceding turn. Its [3m10y flattening](replication.md#how-much-does-rounding-matter-for-the-curve) cleared the turn by one third of a basis point. The curve turned steeper a month later. On 31 December the original flattening will be 450 days old, the last day it can qualify.
* **NDX.** Five of Q16’s six early restarts shared the same 126-session window with a continuing Q12. Counting both would double count those moves.
* **DXY.** Q10 and Q01 were both continuing on 11 dates. Their directions differ across 21 and 63 sessions. They can both be right.

The 486 measured US onsets span 318 dates and 442 distinct market windows. For example, 16 of Q05’s 27 onsets share a 21-session dollar window with Q02. Q05 and Q14 also draw on 18 of the same continuing-claims turns, despite forecasting different markets. These counts describe dependence only.

## Month-end conditions

**Q09 and Q13 already meet the release and spacing requirements for 31 December.** The 30-day minimum excludes prints after 1 December. This table shows which 21-session conditions could be fresh, assuming the archived release dates hold. The market close, data freshness and prior-day phase still have to be observed.

| SPX at the 31 December close | Drawdown at least 10% | Drawdown below 10% |
| --- | --- | --- |
| At or below its 200-session mean | Q09 down | Neither |
| Above its 200-session mean | Q09 down and Q13 up | Q13 up |

The latest qualifying upturn in permits growth dates to 18 August. The downturn in the annual change in Philly Fed new orders dates to 7 November. **Q13 is sensitive to revisions.** The complete ALFRED histories on 7 November and 16 December show the downturn. Keeping the earliest captured value for each month moves a prior upturn, leaving three months between turns where four are required. [The sequence](replication.md#what-changes-when-reports-are-saved-separately) matters because Q13’s 22/23 history relies on a revised survey and an assumed publication lag. Q09 and Q13 were both active on 23 prior month-ends. They were never fresh together. No joint probability was tested. For the Russell 2000, Q04 (C) could be fresh if the index is above its own 200-session mean. Its 7 July Baa narrowing still fits the 180-day limit. Its geographic lift was negative.

On the archived ledger, aging the prints alone changes no question’s release qualification. Q10's qualifying turn would move from 18 September to 17 November, still a continuation if the state holds. Q03, Q06, Q08 and Q17 lack a required turn. [All 20 release windows](month_end.csv)

**Why seven readings are unknown.** Q02, Q05 and Q14 have recent weekly claims releases. September and October 2025 lack enough coverage for the annual comparisons. That leaves only four usable assessments. Without backfills, the next complete seven-month growth path can end no earlier than May 2027. Q07, Q11 and Q20 use survey subindices last dated 8 October. For Q15, the seventh assessment published on 4 December reaches the 30-day minimum on 3 January. These are coverage constraints. No later status is assumed. [Dates and missing periods](replication.md#the-seven-unknown-readings)

## The 20 locked questions

**A** requires search p below 5% and positive transfer. **B** requires one of those with at least 10 pp of US lift. **C** requires neither, positive lift in all three usable eras and a strict majority of at least five measurable neighbours. **D** denotes a fragile reading and appears only from 15 pp of lift. Each transfer needs at least ten episodes, five multiyear alternatives and five common time blocks. Transfer credit depends on sign alone. The [protocol](definitions_v2.md) and [grid](grid.md) fixed the criteria before discovery.

Rank preserves the [discovery order](shortlist.csv) within grade. **US hits** count distinct fresh episodes. **On** counts covered active month-ends before pruning. **Base** uses the same observable market and horizon before requiring the condition. **Matched** reweights that pool to each episode's month and previous-day phase. The case itself stays in the pool. Lift is the conditional share less matched in percentage points. Each ID links to its dated misses.

| Rank · ID | Grade | Condition at month-end | Outcome · sessions | On | Base | US hits vs matched | Lift pp |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 · [Q02](#q02) | B | US initial claims growth turned up 30–270 days earlier, with DXY above its 200-session average at the decision | DXY up · 21 | 226 | 47.3% | 24/30 · 80.0% vs 49.1% | +30.9 |
| 2 · [Q03](#q03) | B | The 12-month change in US factory hours turned down 30–270 days earlier | NDX down · 63 | 267 | 30.3% | 15/23 · 65.2% vs 29.8% | +35.4 |
| 3 · [Q07](#q07) | B | ISM employment turned up and ISM new orders turned up, both 90–450 days earlier, with SPX above its 200-session average at the decision | DXY down · 21 | 280 | 52.4% | 20/24 · 83.3% vs 49.9% | +33.5 |
| 4 · [Q08](#q08) | B | OECD US business confidence turned up 30–270 days earlier, with NDX above its 200-session average at the decision | NDX up · 21 | 185 | 59.7% | 23/25 · 92.0% vs 61.8% | +30.2 |
| 5 · [Q09](#q09) | B | Growth in US building permits turned up 30–270 days earlier, with SPX at least 10% below its running high at the decision | SPX down · 21 | 192 | 40.4% | 17/22 · 77.3% vs 45.1% | +32.2 |
| 6 · [Q10](#q10) | B | The three-month change in US industrial production growth crossed below its prior 36-month mean 30–270 days earlier, with DXY above its 200-session average at the decision | DXY up · 21 | 186 | 46.4% | 19/23 · 82.6% vs 46.7% | +35.9 |
| 7 · [Q11](#q11) | B | Philly Fed activity turned up and ISM new orders turned down, both 30–180 days earlier, with SPX at least 10% below its running high at the decision | SPX down · 21 | 31 | 41.4% | 13/13 · 100.0% vs 45.5% | +54.5 |
| 8 · [Q12](#q12) | B | US industrial production growth turned down 60–365 days earlier, with US 10-year yield above the 2-year at the decision | NDX down · 126 | 286 | 25.8% | 14/22 · 63.6% vs 27.5% | +36.1 |
| 9 · [Q13](#q13) | B | The 12-month change in Philly Fed new orders turned down with four months of confirmation 30–270 days earlier, with SPX above its 200-session average at the decision | SPX up · 21 | 149 | 59.8% | 22/23 · 95.7% vs 61.1% | +34.5 |
| 10 · [Q14](#q14) | B | US continuing claims growth turned up 30–270 days earlier, with SPX above its 200-session average at the decision | SPX up · 63 | 238 | 65.4% | 27/30 · 90.0% vs 67.9% | +22.1 |
| 11 · [Q15](#q15) | B | The real-time Sahm measure turned down 30–270 days earlier, with US 10-year yield above the 2-year at the decision | NDX down · 126 | 253 | 25.9% | 13/25 · 52.0% vs 25.8% | +26.2 |
| 12 · [Q16](#q16) | B | ISM prices paid turned down and growth in US petroleum products supplied turned up, both 30–270 days earlier | NDX down · 126 | 180 | 22.3% | 11/22 · 50.0% vs 20.0% | +30.0 |
| 13 · [Q17](#q17) | B | The frequency of joint 63-session SPX and DXY upside hits turned down over 756 matured pairs 60–365 days earlier | SPX down · 126 | 342 | 27.5% | 14/21 · 66.7% vs 29.7% | +37.0 |
| 14 · [Q18](#q18) | B | US 3m10y turned flatter 90–450 days earlier, with 20-session SPX realised volatility above its trailing 80th percentile at the decision | SPX up · 21 | 78 | 62.5% | 23/28 · 82.1% vs 61.3% | +20.9 |
| 15 · [Q19](#q19) | B | The product of separate SPX and NDX 63-session upside hit rates turned down over 252 matured pairs 30–270 days earlier | RUT up · 63 | 307 | 62.6% | 25/27 · 92.6% vs 64.5% | +28.0 |
| 16 · [Q20](#q20) | B | ISM employment turned down 30–270 days earlier, with US 10-year yield above the 2-year at the decision | RUT down · 126 | 184 | 31.4% | 11/17 · 64.7% vs 34.1% | +30.6 |
| 17 · [Q01](#q01) | C | The 12-month change in Philly Fed activity turned up 30–180 days earlier, with SPX at or below its 200-session average at the decision | DXY down · 63 | 96 | 48.6% | 26/29 · 89.7% vs 50.5% | +39.1 |
| 18 · [Q04](#q04) | C | The US Baa spread over 10-year Treasuries turned narrower 30–180 days earlier, with RUT above its 200-session average at the decision | RUT down · 21 | 140 | 39.3% | 21/30 · 70.0% vs 41.4% | +28.6 |
| 19 · [Q05](#q05) | C | US continuing claims growth turned up 30–270 days earlier, with DXY above its 200-session average at the decision | DXY up · 21 | 162 | 47.2% | 22/27 · 81.5% vs 52.2% | +29.3 |
| 20 · [Q06](#q06) | C | ISM prices paid turned up and US 2s10s turned steeper, both 30–270 days earlier | DXY down · 126 | 170 | 45.9% | 21/25 · 84.0% vs 52.0% | +32.0 |

Growth means year over year. Hours use the difference in hours from a year earlier. The surveys refer to US manufacturing. Dates refer to confirmation prints, including the publication allowances. Q10 can trigger while annual growth remains positive. SPX, NDX, RUT and DXY denote the S&P 500, Nasdaq-100, Russell 2000 and dollar index. Trend includes the current close. High realised volatility uses the previous 252 observations as its reference. Q17 counts joint upside hits and Q19 multiplies separate hit rates on the same matured pairs. Both use a 5% SPX move and the other market's expanding, lagged, frequency-matched threshold. See [joint clocks](joint_inputs.py).

**How independent is the base?** For Q09 the match preserves month and phase. Two of its 22 observations exhaust their comparison pools. The expected overlap is 4.03 of the original dates per matched set, including those two. Across all 20 questions, 472 of 486 observations are in pools where the number of hits can vary. [Date audit](matching.csv)

US phases use the previous day's published information. For 251 onsets the source was the OECD leading indicator, 227 used IP growth and eight used the S&P. Of the 478 macro readings, 55 reverse direction and six become flat when both observations come from a single edition. The frozen match retains the original print sequence. [Vintage comparison](replication.md#which-phase-set-the-match)

The actual episodes satisfy a minimum gap. The random dates can bunch together. For Q09 only 0.47% of all matched sets keep the 22 dates more than 270 days apart. For 17 questions the share is below 0.1%. This describes the comparison design. It gives no direction for the effect on the p-value. [Exact counts](spacing.csv) · [Method](replication.md#spacing-of-the-comparison-dates)

## What the state already explains

Of 368 fresh observations with a state filter, 149 came when the state changed with no new qualifying release. **State base** restricts all covered dates to the required state. **Same state** reweights these dates to the case month and phase. **Same switch** also matches the prior month's state. **Free** counts anchors with an alternative in that last comparison. These descriptive cuts leave the primary base and order unchanged.

| ID | State base | Same state matched | Same state pp | Same switch pp | Free | Continuing pp |
| --- | --- | --- | --- | --- | --- | --- |
| [Q02](#q02) | 52.6% | 57.7% | +22.3 | +7.5 | 14/30 | +3.4 |
| [Q07](#q07) | 49.9% | 48.0% | +35.4 | +29.3 | 16/24 | -4.5 |
| [Q08](#q08) | 60.8% | 65.0% | +27.0 | +15.6 | 17/25 | +0.4 |
| [Q09](#q09) | 45.2% | 51.5% | +25.8 | +20.3 | 14/22 | +4.5 |
| [Q10](#q10) | 52.1% | 54.6% | +28.0 | +13.8 | 16/23 | +5.5 |
| [Q11](#q11) | 48.0% | 62.8% | +37.2 | +25.5 | 9/13 | -17.7 |
| [Q12](#q12) | 25.5% | 26.4% | +37.3 | +23.5 | 15/22 | -0.6 |
| [Q13](#q13) | 62.5% | 63.3% | +32.4 | +26.5 | 21/23 | +1.1 |
| [Q14](#q14) | 69.3% | 74.4% | +15.6 | +11.1 | 24/30 | +1.5 |
| [Q15](#q15) | 25.6% | 27.1% | +24.9 | +14.2 | 20/25 | -6.6 |
| [Q18](#q18) | 66.1% | 71.8% | +10.3 | +6.0 | 14/28 | +2.0 |
| [Q20](#q20) | 30.5% | 33.0% | +31.7 | +21.7 | 15/17 | -5.9 |
| [Q01](#q01) | 56.8% | 72.7% | +17.0 | +6.4 | 11/29 | +8.9 |
| [Q04](#q04) | 41.5% | 43.9% | +26.1 | +18.5 | 22/30 | +3.4 |
| [Q05](#q05) | 52.6% | 59.3% | +22.2 | +9.6 | 19/27 | +4.6 |

**A change in state is hard to match.** In 178 of the 368 cases the required state had just switched on. In the same-switch comparison, 110 of these 178 had no date outside the selected cases. Another 32 had spare dates but only one outcome in the pool. Just 36 could change the matched hit count. Thin comparisons can force zero lift even if the effect is real. [Counts by question](transition_support.csv)

### Entering a drawdown

Q09's 17 declines in 22 episodes are fixed. The comparison changes as the match gets tighter. The last two columns contribute to the total in percentage points. Both use all 22 episodes as the denominator. The 12 existing drawdowns were fresh signals because the permits condition became eligible.

| Match | Baseline | Total pp | 10 entries | 12 existing drawdowns |
| --- | --- | --- | --- | --- |
| Month and phase | 45.1% | +32.2 | +13.5 | +18.7 |
| Also in drawdown | 51.5% | +25.8 | +8.5 | +17.3 |
| Also same prior drawdown status | 57.0% | +20.3 | +3.0 | +17.3 |

**How much came from comparing different conditions?** Of Q09’s original +32.2 pp, 21.2 came from comparison dates outside a 10% drawdown. Another 5.3 came from drawdowns without the permits upturn and 5.7 from dates when the signal was already on. After matching both drawdown states, the +20.3 pp split between 10.0 against no upturn and 10.3 against continuing months. These contributions keep the full denominator. For seven of the 15 questions with a state filter, more than half the original lift came from dates outside that state. [All 20 questions](lift_breakdown.svg) · [Calculation](replication.md#what-was-different-on-the-comparison-dates)

The ten entries have just two outside dates after matching the switch. The August 1981 and August 1990 declines share August 1973 as their sole alternative. All three use assumed publication dates. November 2000 and its November 1973 comparison both missed. Seven entries, including February 2020 and April 2022, match only themselves. [Date ledger and calculation](replication.md#which-dates-contributed-to-the-lift)

Even the original month-and-phase match always includes the November 1971 miss and April 1973 hit. Both lack an alternative year. [Matched sets with at least 17 declines](replication.md#which-comparison-dates-were-still-open) reuse 4.01 of Q09's original 17 decline dates on average.

**The two contributing entries also depend on revised data.** The Fed's staff tables leave the 1981 turn unresolved. In 1990 those tables imply the smoothed growth rate fell again in December 1989, contradicting a November trough. They were internal at the time and cannot establish the public first print. In two other successful entries, May 1984 and October 1987, using the construction release calendar would put the assigned reports outside 270 days. The original dates and all 22 observations remain in the estimates. [Vintage and timing checks](replication.md#how-reliable-were-the-permits-turns)

## Across eras and economies

![US and geographic lift with 90% common-block ranges and equal-block estimates](odds_chart.svg)

Each cell gives hits/episodes, the resulting rate and its own matched control. Era controls are rebuilt within each era, dropping any outcome that crosses the end. Missing evidence is shown as a dash. Thin groups can coincide with their own controls. [All denominators](odds_splits.csv) include the number of cases with a free multiyear alternative.

| ID | Before 2000 | 2000–17 | 2018 onward |
| --- | --- | --- | --- |
| Q02 | 12/16 · 75.0% vs 48.0% | 6/7 · 85.7% vs 55.6% | 5/6 · 83.3% vs 51.1% |
| Q03 | 5/8 · 62.5% vs 20.5% | 6/9 · 66.7% vs 43.5% | 4/5 · 80.0% vs 52.0% |
| Q07 | 13/15 · 86.7% vs 47.1% | 5/5 · 100.0% vs 71.9% | 2/4 · 50.0% vs 46.7% |
| Q08 | 9/9 · 100.0% vs 68.2% | 8/10 · 80.0% vs 53.2% | 5/5 · 100.0% vs 70.4% |
| Q09 | 9/11 · 81.8% vs 45.5% | 6/8 · 75.0% vs 44.2% | 2/3 · 66.7% vs 64.4% |
| Q10 | 8/11 · 72.7% vs 44.5% | 6/6 · 100.0% vs 56.1% | 5/6 · 83.3% vs 55.2% |
| Q11 | 8/8 · 100.0% vs 48.2% | 3/3 · 100.0% vs 57.1% | 2/2 · 100.0% vs 62.5% |
| Q12 | 4/8 · 50.0% vs 20.1% | 7/10 · 70.0% vs 43.6% | 3/3 · 100.0% vs 32.2% |
| Q13 | 10/11 · 90.9% vs 57.1% | 8/8 · 100.0% vs 64.8% | 4/4 · 100.0% vs 66.2% |
| Q14 | 14/15 · 93.3% vs 69.1% | 7/8 · 87.5% vs 66.4% | 4/5 · 80.0% vs 68.0% |
| Q15 | 4/9 · 44.4% vs 21.5% | 6/12 · 50.0% vs 39.3% | 3/4 · 75.0% vs 32.5% |
| Q16 | 1/3 · 33.3% vs 27.8% | 6/11 · 54.5% vs 28.3% | 4/7 · 57.1% vs 29.3% |
| Q17 | 6/10 · 60.0% vs 25.6% | 4/7 · 57.1% vs 35.8% | 4/4 · 100.0% vs 38.0% |
| Q18 | 12/13 · 92.3% vs 67.1% | 8/11 · 72.7% vs 60.1% | 3/4 · 75.0% vs 71.7% |
| Q19 | 9/10 · 90.0% vs 68.5% | 11/12 · 91.7% vs 64.0% | 5/5 · 100.0% vs 81.0% |
| Q20 | 4/7 · 57.1% vs 21.4% | 4/7 · 57.1% vs 29.8% | 3/3 · 100.0% vs 61.7% |
| Q01 | 13/15 · 86.7% vs 51.1% | 8/8 · 100.0% vs 62.6% | 5/6 · 83.3% vs 48.0% |
| Q04 | 6/9 · 66.7% vs 49.0% | 11/15 · 73.3% vs 54.6% | 4/6 · 66.7% vs 48.1% |
| Q05 | 12/15 · 80.0% vs 50.4% | 6/7 · 85.7% vs 57.2% | 3/4 · 75.0% vs 52.5% |
| Q06 | 11/12 · 91.7% vs 60.6% | 5/7 · 71.4% vs 37.1% | 5/6 · 83.3% vs 47.4% |

Even and odd refer to the [hash split](manifest_b.json). The even countries give context. The odd countries determine the transfer sign. Both carry the US signal to national benchmarks or appreciation-positive domestic effective exchange rates. Local markets differ from the US indices. A country comparison shares global shocks and sometimes the complete US calendar. Shared dates count exact overlap with the same US question. Blocks are common 270-day intervals.

| ID | Even discovery | Odd holdout | Held pp | Held 90% range, pp | Positive markets | Shared dates / dates | Blocks | Equal block pp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [Q02](#q02) | 142/261 · 54.4% vs 50.6% | 158/280 · 56.4% vs 53.1% | +3.4 | -1.3 to +7.8 | 8/14 | 9/131 | 38 | +4.0 |
| [Q03](#q03) | 120/210 · 57.1% vs 39.7% | 142/247 · 57.5% vs 43.7% | +13.8 | +3.1 to +24.2 | 12/15 | 23/32 | 32 | +11.3 |
| [Q07](#q07) | 68/129 · 52.7% vs 48.8% | 76/138 · 55.1% vs 48.8% | +6.2 | +1.1 to +11.1 | 10/14 | 10/10 | 10 | +6.3 |
| [Q08](#q08) | 127/226 · 56.2% vs 57.2% | 149/243 · 61.3% vs 57.1% | +4.2 | -1.9 to +10.2 | 9/14 | 19/93 | 45 | +3.1 |
| [Q09](#q09) | 88/137 · 64.2% vs 47.7% | 104/165 · 63.0% vs 50.3% | +12.7 | +0.3 to +26.0 | 12/15 | 22/22 | 22 | +4.4 |
| [Q10](#q10) | 126/248 · 50.8% vs 51.0% | 139/270 · 51.5% vs 49.9% | +1.6 | -3.5 to +6.6 | 6/14 | 11/119 | 38 | +3.8 |
| [Q11](#q11) | 52/62 · 83.9% vs 55.3% | 63/82 · 76.8% vs 49.0% | +27.8 | +18.4 to +39.1 | 14/15 | 13/13 | 13 | +15.1 |
| [Q12](#q12) | 92/184 · 50.0% vs 37.7% | 105/208 · 50.5% vs 39.6% | +10.9 | +0.3 to +21.2 | 13/14 | 22/25 | 25 | +5.7 |
| [Q13](#q13) | 119/181 · 65.7% vs 59.7% | 147/209 · 70.3% vs 58.2% | +12.1 | +4.2 to +19.3 | 15/15 | 23/23 | 23 | +13.3 |
| [Q14](#q14) | 154/221 · 69.7% vs 63.2% | 183/250 · 73.2% vs 63.0% | +10.2 | +0.0 to +19.5 | 13/15 | 30/30 | 30 | +12.0 |
| [Q15](#q15) | 111/229 · 48.5% vs 35.3% | 123/252 · 48.8% vs 37.5% | +11.3 | +1.6 to +21.3 | 14/15 | 25/29 | 29 | +5.0 |
| [Q16](#q16) | 115/241 · 47.7% vs 36.3% | 119/256 · 46.5% vs 37.4% | +9.1 | -1.2 to +19.4 | 14/15 | 22/22 | 22 | +7.5 |
| [Q17](#q17) | 83/146 · 56.8% vs 38.6% | 102/166 · 61.4% vs 39.8% | +21.6 | +12.5 to +31.3 | 13/14 | 21/21 | 21 | +15.0 |
| [Q18](#q18) | 133/200 · 66.5% vs 59.4% | 129/213 · 60.6% vs 55.9% | +4.6 | -2.6 to +11.4 | 9/13 | 16/105 | 46 | +6.6 |
| [Q19](#q19) | 170/258 · 65.9% vs 61.6% | 181/282 · 64.2% vs 59.6% | +4.6 | -5.2 to +13.6 | 10/15 | 27/27 | 27 | +6.4 |
| [Q20](#q20) | 69/154 · 44.8% vs 37.4% | 72/174 · 41.4% vs 37.5% | +3.9 | -4.9 to +13.8 | 9/15 | 17/24 | 24 | -0.9 |
| [Q01](#q01) | 84/192 · 43.8% vs 47.0% | 73/206 · 35.4% vs 47.6% | -12.1 | -17.3 to -7.1 | 2/14 | 15/15 | 15 | -12.1 |
| [Q04](#q04) | 113/256 · 44.1% vs 41.0% | 107/273 · 39.2% vs 41.3% | -2.1 | -9.7 to +4.9 | 6/14 | 25/88 | 48 | +3.5 |
| [Q05](#q05) | 113/211 · 53.6% vs 50.4% | 117/230 · 50.9% vs 52.2% | -1.3 | -6.8 to +4.4 | 8/14 | 10/90 | 31 | -6.7 |
| [Q06](#q06) | 90/181 · 49.7% vs 50.4% | 83/194 · 42.8% vs 48.5% | -5.7 | -11.9 to +0.9 | 4/14 | 14/14 | 14 | -5.3 |

Percentile ranges use 2,000 common draws of centred block contributions. They exclude selection uncertainty. Seven of the sixteen positive intervals include zero. The 4,338 held observations occupy just 76 common blocks across all questions. Q20 flips sign under equal country or equal time weights. The early US comparison produced five cases in total. [National coverage](transfer_markets.csv) · [Pooled comparisons](odds_comparisons.csv) · [Concentration checks](redteam_transfer.md)

### How much timing evidence is new?

**Only 327 of 4,338 country observations fell outside the US episode windows.** They cover 108 distinct dates. Of the rest, 3,213 shared the decision day, 567 more used the same release or pair on another day, and 231 used different releases within the spacing window. This comparison uses the nearest US onset of the same question in either direction and its original 270, 305 or 360 day spacing. More distant observations can still share shocks.

![The original US dates supply most of the pooled overseas lift for 14 of 16 grade B questions.](transfer_timing.svg)

The ten missing Q03 hours turns account for +10.2 points of +13.8 abroad. Q09 has stronger dated support. Its 11 documented turns account for +12.5 of +12.7 points. All 22 dates coincide with the US, so this is mainly evidence of a shared market response. [Weights and dates](replication.md#where-the-geographic-lift-came-from)

**Q09 has no new dates abroad.** These are all three US cases since 2018. The first accounts for 5.4 pp of the full +12.7 pp held lift. The 2023 miss offset 3.7 pp. A 10% drawdown and an uptrend relative to the 200-session average can coexist, as they did in that miss.

| Decision | SPX · Fed · VIX | SPX 21 sessions | Held markets down | Expected down | Pooled pp | Equal block pp |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-02-28 | bear · cutting · high | -16.36% | 15/15 | 6.1 | +5.4 | +2.7 |
| 2022-04-29 | bear · hiking · high | -1.30% | 8/14 | 6.7 | +0.8 | +0.4 |
| 2023-05-31 | bull · hiking · low | +5.56% | 1/15 | 7.2 | -3.7 | -1.9 |

The US control for May 2023 uses a rising CLI. The March reading beat December's original print, but fell short of the revised December figure in the April edition available on the 1 May study clock. At the December 2026 cut both comparisons give a rising CLI. [Phase evidence](phase_review.csv)

Expected counts sum the original matched downside probabilities on each date. The last two columns give contributions to the full sample. The pooled calculation gives each country observation equal weight. The second gives each time block the same total weight. [Date contributions for all 20 questions](transfer_dates.csv)

### Direct currency checks

Each test carries the domestic appreciation direction to AUD and JPY. A DXY rise corresponds to AUDUSD up and USDJPY down in this comparison. A falling DXY reverses both. These diagnostics do not alter the grade. Ten of twelve lost lift.

| ID | DXY direction | AUDUSD | AUD hits vs matched | AUD pp | USDJPY | JPY hits vs matched | JPY pp |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Q02](#q02) | up | up | 8/17 · 47.1% vs 48.6% | -1.5 | down | 6/16 · 37.5% vs 46.8% | -9.3 |
| [Q07](#q07) | down | down | 4/9 · 44.4% vs 48.1% | -3.7 | up | 3/9 · 33.3% vs 50.2% | -16.9 |
| [Q10](#q10) | up | up | 6/16 · 37.5% vs 47.5% | -10.0 | down | 7/15 · 46.7% vs 45.7% | +1.0 |
| [Q01](#q01) | down | down | 2/10 · 20.0% vs 45.2% | -25.2 | up | 5/10 · 50.0% vs 61.4% | -11.4 |
| [Q05](#q05) | up | up | 7/12 · 58.3% vs 55.4% | +3.0 | down | 4/11 · 36.4% vs 46.9% | -10.5 |
| [Q06](#q06) | down | down | 5/13 · 38.5% vs 53.5% | -15.1 | up | 5/12 · 41.7% vs 53.5% | -11.8 |

## US regimes

![Lift by era and regime with the count of episodes that have a free match](regime_chart.svg)

**Q09 hit more often in bear months, but added less to the odds.** Its 12 declines in 15 bear cases beat a 64.4% base by 15.6 pp. In bull months, five of seven beat a 37.9% base by 33.5 pp. The trend and drawdown measures can disagree. [Contributions by regime](replication.md#which-regimes-supplied-the-lift)

**Read the small denominators first.** Four high-VIX splits have five or more cases with an alternative year. Only Q01 and Q18 have five where picking a different year could change the total. The chart counts cases with an alternative. The tables below count hits.

**Two August comparisons account for Q09’s entire high-VIX lift.** Both were in Fed pauses. Both comparison months had the permits upturn but no 10% drawdown. April 2022, the only case matching all three current readings, had no alternative year in the high-VIX match. [See the five dates](regime_q09.svg)

Each cell gives hits/episodes, the resulting rate and a control matched again within the regime. Bull means SPX above its 200-session average. Bear includes equality. High VIX is above the 80th percentile of the prior 252 closes. A drawdown can coexist with a bull reading. The policy and VIX histories start later than several of the return histories. Missing observations stay missing.

Of 72 high-VIX onsets, **26 use backfilled history** from before the SPX-based index launched on 22 September 2003. Six low readings use a window spanning launch. On 30 September 2024 the FRED calendar gives high instead of low for Q12, Q15, Q16, Q19 and Q20. Using FRED on the original dates restores low. [Date-by-date checks](state_review.csv) · [Archive coverage](replication.md#checking-us-market-states-and-endpoints)

| ID | SPX bull | SPX bear | High VIX | Low VIX |
| --- | --- | --- | --- | --- |
| Q02 | 19/24 · 79.2% vs 51.6% | 5/6 · 83.3% vs 49.4% | 5/6 · 83.3% vs 66.7% | 11/14 · 78.6% vs 54.4% |
| Q03 | 10/18 · 55.6% vs 28.0% | 5/5 · 100.0% vs 57.3% | 3/3 · 100.0% vs 88.9% | 10/17 · 58.8% vs 27.9% |
| Q07 | 20/24 · 83.3% vs 48.0% | — | — | 12/14 · 85.7% vs 52.0% |
| Q08 | 22/24 · 91.7% vs 64.3% | 1/1 · 100.0% vs 66.7% | 1/1 · 100.0% vs 75.0% | 19/21 · 90.5% vs 64.8% |
| Q09 | 5/7 · 71.4% vs 37.9% | 12/15 · 80.0% vs 64.4% | 4/5 · 80.0% vs 60.0% | 5/7 · 71.4% vs 45.3% |
| Q10 | 14/17 · 82.4% vs 49.4% | 5/6 · 83.3% vs 57.2% | 3/3 · 100.0% vs 66.7% | 12/14 · 85.7% vs 54.7% |
| Q11 | 4/4 · 100.0% vs 38.5% | 9/9 · 100.0% vs 58.5% | 2/2 · 100.0% vs 75.0% | 3/3 · 100.0% vs 46.9% |
| Q12 | 11/18 · 61.1% vs 25.3% | 3/4 · 75.0% vs 54.2% | 1/1 · 100.0% vs 66.7% | 9/17 · 52.9% vs 26.2% |
| Q13 | 22/23 · 95.7% vs 63.3% | — | 2/3 · 66.7% vs 55.6% | 14/14 · 100.0% vs 64.3% |
| Q14 | 27/30 · 90.0% vs 74.4% | — | 1/3 · 33.3% vs 50.0% | 18/18 · 100.0% vs 70.8% |
| Q15 | 10/19 · 52.6% vs 25.4% | 3/6 · 50.0% vs 38.5% | 1/1 · 100.0% vs 100.0% | 11/22 · 50.0% vs 27.1% |
| Q16 | 8/18 · 44.4% vs 18.8% | 3/4 · 75.0% vs 52.1% | 1/3 · 33.3% vs 33.3% | 10/19 · 52.6% vs 22.6% |
| Q17 | 7/13 · 53.8% vs 26.0% | 7/8 · 87.5% vs 60.6% | 4/6 · 66.7% vs 44.4% | 4/7 · 57.1% vs 31.0% |
| Q18 | 15/16 · 93.8% vs 65.8% | 8/12 · 66.7% vs 48.6% | 8/11 · 72.7% vs 65.2% | 10/12 · 83.3% vs 67.8% |
| Q19 | 17/18 · 94.4% vs 64.6% | 8/9 · 88.9% vs 79.6% | 5/6 · 83.3% vs 75.0% | 17/18 · 94.4% vs 65.0% |
| Q20 | 7/12 · 58.3% vs 32.0% | 4/5 · 80.0% vs 37.3% | 0/1 · 0.0% vs 0.0% | 9/14 · 64.3% vs 35.4% |
| Q01 | — | 26/29 · 89.7% vs 72.7% | 6/7 · 85.7% vs 64.3% | 9/9 · 100.0% vs 50.0% |
| Q04 | 18/27 · 66.7% vs 40.8% | 3/3 · 100.0% vs 65.3% | 1/1 · 100.0% vs 100.0% | 18/27 · 66.7% vs 39.2% |
| Q05 | 17/21 · 81.0% vs 54.0% | 5/6 · 83.3% vs 53.6% | 4/6 · 66.7% vs 50.0% | 10/12 · 83.3% vs 61.1% |
| Q06 | 14/17 · 82.4% vs 50.6% | 7/8 · 87.5% vs 57.5% | 3/3 · 100.0% vs 66.7% | 9/12 · 75.0% vs 45.5% |

| ID | Fed hiking | Fed cutting | Fed pause |
| --- | --- | --- | --- |
| Q02 | 5/5 · 100.0% vs 76.0% | 5/6 · 83.3% vs 70.0% | 4/7 · 57.1% vs 45.6% |
| Q03 | 6/8 · 75.0% vs 55.8% | 5/5 · 100.0% vs 61.6% | 2/5 · 40.0% vs 47.0% |
| Q07 | 5/6 · 83.3% vs 69.4% | 2/2 · 100.0% vs 41.7% | 3/4 · 75.0% vs 54.2% |
| Q08 | 4/5 · 80.0% vs 73.0% | 5/5 · 100.0% vs 61.0% | 8/9 · 88.9% vs 69.8% |
| Q09 | 2/3 · 66.7% vs 58.3% | 5/5 · 100.0% vs 86.7% | 2/4 · 50.0% vs 56.2% |
| Q10 | 4/5 · 80.0% vs 51.3% | 3/3 · 100.0% vs 61.7% | 6/7 · 85.7% vs 70.2% |
| Q11 | 2/2 · 100.0% vs 83.3% | 2/2 · 100.0% vs 87.5% | 1/1 · 100.0% vs 50.0% |
| Q12 | 3/5 · 60.0% vs 45.7% | 4/5 · 80.0% vs 54.7% | 3/6 · 50.0% vs 15.0% |
| Q13 | 6/6 · 100.0% vs 68.1% | 2/2 · 100.0% vs 90.0% | 6/7 · 85.7% vs 57.4% |
| Q14 | 7/7 · 100.0% vs 82.9% | 3/3 · 100.0% vs 66.7% | 6/8 · 75.0% vs 73.8% |
| Q15 | 3/6 · 50.0% vs 37.8% | 3/4 · 75.0% vs 45.8% | 4/10 · 40.0% vs 18.8% |
| Q16 | 3/6 · 50.0% vs 25.0% | 4/5 · 80.0% vs 63.3% | 3/10 · 30.0% vs 13.1% |
| Q17 | 1/3 · 33.3% vs 13.3% | 4/5 · 80.0% vs 75.0% | 3/5 · 60.0% vs 24.4% |
| Q18 | 9/10 · 90.0% vs 74.0% | 2/2 · 100.0% vs 53.6% | 5/9 · 55.6% vs 61.8% |
| Q19 | 9/10 · 90.0% vs 74.7% | 7/8 · 87.5% vs 75.2% | 4/4 · 100.0% vs 65.6% |
| Q20 | 1/2 · 50.0% vs 16.7% | 4/5 · 80.0% vs 56.7% | 3/6 · 50.0% vs 41.5% |
| Q01 | 6/6 · 100.0% vs 64.4% | 7/7 · 100.0% vs 78.1% | 2/3 · 66.7% vs 61.7% |
| Q04 | 7/10 · 70.0% vs 36.3% | 6/9 · 66.7% vs 62.4% | 3/6 · 50.0% vs 48.7% |
| Q05 | 5/5 · 100.0% vs 68.7% | 3/4 · 75.0% vs 68.8% | 4/6 · 66.7% vs 57.3% |
| Q06 | 5/6 · 83.3% vs 50.0% | 3/3 · 100.0% vs 61.1% | 4/6 · 66.7% vs 38.8% |

## Typical moves, timing and cost of a miss

Raw index changes run from the first strictly later close through the stated number of sessions. Direction is always the sign of the quoted index. Each range is the 25th to 75th percentile. A miss includes a flat close. Timing is in calendar days to the first close on the indicated side **among terminal hits**. The release date is the later qualifying confirmation for a pair. The delay from release includes the waiting window. There is no claim to date the market extreme.

| ID | Outcome · sessions | Median move (IQR) | Matched median | Mean | Median hit | Misses | Median miss (IQR) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Q02](#q02) | DXY up · 21 | +1.02% (+0.47% to +2.65%) | -0.03% | +1.53% | +1.43% | 6/30 | -0.68% (-1.38% to -0.47%) |
| [Q03](#q03) | NDX down · 63 | -2.14% (-13.94% to +9.07%) | +2.93% | -4.46% | -11.60% | 8/23 | +9.57% (+8.68% to +12.16%) |
| [Q07](#q07) | DXY down · 21 | -1.20% (-1.91% to -0.41%) | +0.02% | -1.13% | -1.50% | 4/24 | +1.06% (+0.47% to +1.57%) |
| [Q08](#q08) | NDX up · 21 | +3.57% (+1.43% to +5.99%) | +1.43% | +3.61% | +4.57% | 2/25 | -1.86% (-2.04% to -1.68%) |
| [Q09](#q09) | SPX down · 21 | -2.48% (-6.07% to -0.03%) | +0.52% | -2.87% | -3.62% | 5/22 | +3.21% (+2.46% to +5.56%) |
| [Q10](#q10) | DXY up · 21 | +1.17% (+0.54% to +2.08%) | -0.17% | +1.12% | +1.46% | 4/23 | -0.55% (-2.03% to -0.22%) |
| [Q11](#q11) | SPX down · 21 | -3.56% (-4.92% to -1.30%) | +0.30% | -3.68% | -3.56% | 0/13 | — |
| [Q12](#q12) | NDX down · 126 | -3.89% (-8.70% to +13.08%) | +8.21% | +0.14% | -6.73% | 8/22 | +18.53% (+10.01% to +28.08%) |
| [Q13](#q13) | SPX up · 21 | +2.51% (+0.96% to +5.09%) | +1.26% | +2.77% | +2.75% | 1/23 | -5.41% (-5.41% to -5.41%) |
| [Q14](#q14) | SPX up · 63 | +3.71% (+1.60% to +7.93%) | +2.06% | +4.88% | +4.66% | 3/30 | -3.31% (-7.58% to -1.25%) |
| [Q15](#q15) | NDX down · 126 | -0.12% (-3.92% to +8.53%) | +8.63% | +3.94% | -3.92% | 12/25 | +8.58% (+7.31% to +18.40%) |
| [Q16](#q16) | NDX down · 126 | -0.71% (-6.33% to +17.89%) | +9.93% | +2.64% | -6.33% | 11/22 | +17.89% (+7.32% to +21.82%) |
| [Q17](#q17) | SPX down · 126 | -3.27% (-4.84% to +2.58%) | +4.60% | +0.28% | -4.09% | 7/21 | +6.46% (+2.58% to +17.67%) |
| [Q18](#q18) | SPX up · 21 | +2.39% (+0.46% to +4.04%) | +0.86% | +1.89% | +2.76% | 5/28 | -4.32% (-7.46% to -3.74%) |
| [Q19](#q19) | RUT up · 63 | +5.12% (+3.08% to +8.09%) | +3.06% | +5.84% | +5.26% | 2/27 | -9.54% (-16.72% to -2.36%) |
| [Q20](#q20) | RUT down · 126 | -3.92% (-10.88% to +6.29%) | +3.88% | -2.10% | -7.45% | 6/17 | +9.97% (+6.29% to +15.94%) |
| [Q01](#q01) | DXY down · 63 | -2.54% (-4.36% to -1.12%) | -0.07% | -2.33% | -2.79% | 3/29 | +4.46% (+2.96% to +5.64%) |
| [Q04](#q04) | RUT down · 21 | -1.15% (-5.42% to +0.48%) | +0.75% | -1.73% | -2.19% | 9/30 | +1.66% (+0.59% to +2.77%) |
| [Q05](#q05) | DXY up · 21 | +0.92% (+0.16% to +1.73%) | +0.13% | +1.06% | +1.12% | 5/27 | -0.77% (-1.38% to -0.72%) |
| [Q06](#q06) | DXY down · 126 | -2.01% (-6.22% to -1.02%) | -0.34% | -3.15% | -3.03% | 4/25 | +2.15% (+0.85% to +7.23%) |

For Q11 the US miss cost is unobserved. The held sample has 19 misses. A one-day change to the publication clock cuts its US result from 13/13 to 8/12. The mean is the raw arithmetic average across fresh US episodes. Only the median control is shown. [Move details](odds_moves.csv) · [Path summaries](odds_map.csv)

**Four of five six-month equity downside conditions had a positive average change.** For Q12, NDX fell a median 6.73% on 14 hits and rose 18.53% on eight misses. The declines contributed −7.56 percentage points and the rallies +7.70 to the average of +0.14%. The single rally after 31 July 1998 contributed +2.36 points. It also appears in Q15.

**That shared miss depends on a late curve move.** The latest weekly issue by 31 July still showed a nonpositive spread. The 3 August issue confirms the positive 30 July close used here. Earlier daily publication is possible. For Q12, Q15 and Q20 only 19 of 64 onsets have dated support in these archives for both the current and previous curve observations at the respective decisions. [Timing evidence](replication.md#daily-curve-availability) · [All decision dates](slope_review.csv)

![All 107 observations for the five 126-session equity questions. Only Q20 had a negative mean.](equity_paths.svg)

**A correct endpoint can hide a move in the other direction.** Of 381 US hits, 295 had at least one close on the opposite side of the starting close. For Q09, 13 of the 17 declines had an interim gain. The median of the 17 peak gains was 0.96%, counting zero when SPX never rose above its starting close. In 15 of the 17 declines, SPX spent more than half the window below entry. In the five misses it closed below entry on 0, 7, 7, 1 and 0 of the 21 days in date order. The November 2000 case turned positive on the last day, 3 January 2001, when the Fed cut rates. [Five dated paths](#q09) · [Individual endpoints and extremes](odds_episodes.csv)

**The terminal signs are easier to reproduce than the first favourable dates.** [Other public files](replication.md#how-much-do-the-paths-depend-on-the-price-source) give the same direction on all 486 US paths. Three Nasdaq dates differ. For Q12 in July 1989 the first decline came after 97 sessions in the study and one in FRED. The Q12 median across 14 hits moves from 3.5 to 3 calendar days, the upper quartile from 14.75 to 5.

| ID | Release age at decision | Decision to first favourable | Release to first favourable |
| --- | --- | --- | --- |
| [Q02](#q02) | 86 (50.75 to 145.5) | 5.5 (4 to 7) | 92 (55.75 to 158.75) |
| [Q03](#q03) | 56 (55 to 57) | 4 (3.5 to 8) | 60 (59 to 65) |
| [Q07](#q07) | 120.5 (91 to 148.5) | 4 (2 to 10) | 125.5 (95 to 154) |
| [Q08](#q08) | 61 (60 to 119) | 5 (2 to 8) | 75 (62.5 to 125.5) |
| [Q09](#q09) | 51.5 (42.25 to 152) | 4 (3 to 6) | 64 (45 to 158) |
| [Q10](#q10) | 105 (46.5 to 163.5) | 5 (4 to 7.5) | 126 (51 to 177) |
| [Q11](#q11) | 55 (52 to 60) | 5 (4 to 6) | 59 (56 to 80) |
| [Q12](#q12) | 76 (75.25 to 77) | 3.5 (2 to 14.75) | 81.5 (78.25 to 146) |
| [Q13](#q13) | 54 (53 to 54.5) | 4 (2 to 5) | 57.5 (56.25 to 63.75) |
| [Q14](#q14) | 54 (47.25 to 67.25) | 5 (2 to 9) | 56 (53.5 to 82) |
| [Q15](#q15) | 56 (56 to 59) | 5 (2 to 11) | 66 (61 to 117) |
| [Q16](#q16) | 58 (52.25 to 60) | 5 (2 to 8) | 62 (44.5 to 79.5) |
| [Q17](#q17) | 61 (60 to 89) | 3.5 (2 to 10.75) | 68 (63.25 to 93.75) |
| [Q18](#q18) | 235.5 (174.75 to 356.5) | 5 (3 to 6.5) | 239 (179.5 to 316.5) |
| [Q19](#q19) | 60 (56 to 60) | 4 (2 to 5) | 63 (60 to 64) |
| [Q20](#q20) | 59 (53 to 61) | 4 (2 to 8) | 62 (58 to 175) |
| [Q01](#q01) | 55 (54 to 116) | 3.5 (2 to 5) | 84 (57 to 144.5) |
| [Q04](#q04) | 54 (53 to 84.75) | 6 (5 to 7) | 60 (59 to 93) |
| [Q05](#q05) | 54 (47.5 to 133.5) | 5.5 (4 to 7.75) | 89.5 (53.25 to 155) |
| [Q06](#q06) | 54 (53 to 58) | 4 (2 to 7) | 62 (58 to 64) |

## How broad is the support?

Median US lift is +31.4 pp on the selected definitions and +12.0 pp taking each question’s median across its other measurable definitions. Sixteen questions vary only the window and horizon. Q01, Q10, Q12 and Q13 also vary the transformation or turn rule. Even distinct definitions often share their onset dates. [All 23 neighbourhoods](neighbour_support.csv) · [Constituent discovery cells](neighbour_cells.csv)

All 20 retain a majority when identical signed histories count once. Q10’s three-month change and the change in a three-month moving average give the same turns. Removing the duplicate of Q10 and counting each other clock definition once leaves 330/371 positive neighbours. [Repeated histories](sample_reuse.csv)

**Q09’s eleven positive neighbours use just four date sets and one permits filter.** The 21-session result is the strongest in each window. On the same 22 dates, fewer than half the outcomes were down by 63 sessions, even though that share still beat the matched rate. Cells show downside hits / episodes and lift in pp. Shared counts measure overlap with the 30–270 day sample.

| Lookback days | Shared dates | 21 sessions | 63 sessions | 126 sessions |
| --- | --- | --- | --- | --- |
| 30–180 | 16 | 14/23 · +21.5 | 10/23 · +8.2 | 8/23 · +6.3 |
| 30–270 | 22 | 17/22 · +32.2 | 10/22 · +11.1 | 7/22 · +4.0 |
| 60–365 | 11 | 14/19 · +27.3 | 7/19 · +5.0 | 6/19 · +2.3 |
| 90–450 | 8 | 11/16 · +18.9 | 5/16 · +0.1 | 5/16 · +2.0 |

Of the 17 declines at 21 sessions, nine were gains at 63 and 11 were gains at 126. Only five of 22 ended below the starting close at all three dates. These are endpoints. They say nothing about an uninterrupted decline. The first 11 cases use revised data and an assumed publication lag. [Dated returns, signs and windows](permit_history.csv)

![SPX history after Q09 with the trigger, latest permits turn and direction at each horizon](permit_history.svg)

### How long did the direction hold?

**All 20 questions had their highest lift at the chosen horizon.** Seventeen use exactly the same dates at 21, 63 and 126 sessions. A gap in DXY affects one Q07 episode and the cutoff affects one each in Q16 and Q20. Of 380 selected hits with complete endpoints, 216 were hits at all three closes, 103 at two closes and 61 only at the selected close. Each count is a question and date. The same move can enter multiple questions.

In Q09, eight of the 17 initial SPX declines were gains at both later closes. In Q12, nine of the 14 Nasdaq declines at 126 sessions started with a gain at 21 sessions. **The base also moves.** In Q18 SPX rose in 23/28 at 21 sessions and 24/28 at 126. The matched share rose from 61.3% to 76.6%, reducing lift from 20.9 to 9.1 pp. [All 60 cell estimates](horizon_counts.csv) · [Dated endpoints](horizon_paths.csv)

![Hits at three horizons and persistence of the selected hits](horizon_chart.svg)

## How strong is the evidence?

The first p-value is the exact matched tail. BH q, stepdown and selection p use the entire 11,350,976-cell family. The state permutation is a separate twelve-month block placebo. Neighbour counts exclude the question itself and require a measurable alternative. The final column gives the held matched tail. It conditions on country counts and can overstate precision when markets share dates. Use the common-block ranges above to read dispersion.

| ID | Matched p | BH q | Stepdown p | Selection p | State p | Neighbours positive | Held p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Q02](#q02) | 0.000244 | 1 | 0.982 | 1 | 0.000999 | 11/11 | 0.111 |
| [Q03](#q03) | 0.000174 | 1 | 0.948 | 1 | — | 11/11 | 1.14e-06 |
| [Q07](#q07) | 0.000183 | 1 | 0.982 | 1 | 0.005 | 11/11 | 0.0613 |
| [Q08](#q08) | 0.000452 | 1 | 1 | 1 | 0.000999 | 10/11 | 0.0813 |
| [Q09](#q09) | 0.000819 | 1 | 0.998 | 1 | 0.002 | 11/11 | 0.000176 |
| [Q10](#q10) | 0.00022 | 1 | 0.98 | 1 | 0.000999 | 385/431 | 0.297 |
| [Q11](#q11) | 2.28e-05 | 1 | 0.861 | 0.965 | 0.000999 | 11/11 | 3.73e-08 |
| [Q12](#q12) | 0.000205 | 1 | 0.977 | 1 | 0.000999 | 288/431 | 0.000179 |
| [Q13](#q13) | 0.000127 | 1 | 0.989 | 1 | 0.00899 | 340/431 | 4.16e-05 |
| [Q14](#q14) | 0.00288 | 1 | 1 | 1 | 0.00699 | 11/11 | 9.72e-05 |
| [Q15](#q15) | 0.00302 | 1 | 1 | 1 | 0.00599 | 10/11 | 2.53e-05 |
| [Q16](#q16) | 0.000381 | 1 | 0.998 | 1 | — | 10/11 | 0.00036 |
| [Q17](#q17) | 0.000317 | 1 | 0.977 | 1 | — | 10/11 | 4.03e-10 |
| [Q18](#q18) | 0.0105 | 1 | 1 | 1 | 0.00899 | 11/11 | 0.0735 |
| [Q19](#q19) | 0.000385 | 1 | 0.998 | 1 | — | 11/11 | 0.0413 |
| [Q20](#q20) | 0.00437 | 1 | 1 | 1 | 0.000999 | 11/11 | 0.132 |
| [Q01](#q01) | 2.32e-06 | 1 | 0.585 | 1 | 0.000999 | 367/431 | 1 |
| [Q04](#q04) | 0.000449 | 1 | 0.99 | 1 | 0.00599 | 10/11 | 0.807 |
| [Q05](#q05) | 0.000999 | 1 | 1 | 1 | 0.000999 | 11/11 | 0.704 |
| [Q06](#q06) | 0.000352 | 1 | 0.99 | 1 | — | 11/11 | 0.969 |

**How demanding is the search?** With the observed counts and matched rates fixed, nine of 20 questions could never clear it, even with all hits. Q11 would need 15 hits from 13 episodes. Two more, Q09 and Q20, would require more hits than their comparison pools contain in the relevant strata. This limits what a high selection p can tell us about a small effect. [Score limits](study.md#could-these-samples-clear-the-search-threshold)

**Why counting bearish signals can mislead.** Equities took [1,353 of the 3,000 places](selection_mix.svg) across the shifted searches, all on the downside. Both signs had equal eligibility. Low downside base rates make large positive lifts easier to attain. All five equity upside questions on this map would fall short of the cutoff even with perfect hits at their original matched rates. [Direction and the scoring formula](replication.md#why-the-search-favours-equity-downside)

## Could the desk have seen the turn?

**Eleven assignments disagree with a dated issue. Another 239 lack a complete check in the original release audit.** All 486 onsets remain in the reported odds. The check applies to the exact signal inputs, including both releases for a pair. It says nothing about the accuracy of the terminal market move.

**Archive** requires support for every leg from dated issues or report captures. **Calendar** includes at least one leg supported only by a dated calendar. **Market** uses the joint history rebuilt through each issue date. **Unverified** includes lagged revisions, incomplete archives and missing dates. **Absent** means a required turn was missing from the scheduled vintage. It takes precedence over an unverified second leg.

| ID | US onsets | Archive | Calendar | Market | Unverified | Absent |
| --- | --- | --- | --- | --- | --- | --- |
| [Q02](#q02) | 30 | 10 | 0 | 0 | 20 | 0 |
| [Q03](#q03) | 23 | 13 | 0 | 0 | 0 | 10 |
| [Q07](#q07) | 24 | 2 | 4 | 0 | 18 | 0 |
| [Q08](#q08) | 25 | 5 | 0 | 0 | 20 | 0 |
| [Q09](#q09) | 22 | 11 | 0 | 0 | 11 | 0 |
| [Q10](#q10) | 23 | 23 | 0 | 0 | 0 | 0 |
| [Q11](#q11) | 13 | 1 | 0 | 0 | 11 | 1 |
| [Q12](#q12) | 22 | 22 | 0 | 0 | 0 | 0 |
| [Q13](#q13) | 23 | 3 | 0 | 0 | 20 | 0 |
| [Q14](#q14) | 30 | 9 | 0 | 0 | 21 | 0 |
| [Q15](#q15) | 25 | 2 | 0 | 0 | 23 | 0 |
| [Q16](#q16) | 22 | 0 | 12 | 0 | 10 | 0 |
| [Q17](#q17) | 21 | 0 | 0 | 21 | 0 | 0 |
| [Q18](#q18) | 28 | 17 | 0 | 0 | 11 | 0 |
| [Q19](#q19) | 27 | 0 | 0 | 27 | 0 | 0 |
| [Q20](#q20) | 17 | 2 | 3 | 0 | 12 | 0 |
| [Q01](#q01) | 29 | 6 | 0 | 0 | 23 | 0 |
| [Q04](#q04) | 30 | 23 | 0 | 0 | 7 | 0 |
| [Q05](#q05) | 27 | 7 | 0 | 0 | 20 | 0 |
| [Q06](#q06) | 25 | 0 | 13 | 0 | 12 | 0 |
| Total | 486 | 156 | 32 | 48 | 239 | 11 |

**The claims history depends on retaining each week's first print.** The ten most recent Q02 assignments all reproduce that way. Rebuilding the full series as known on each decision date keeps six exact turns and one other turn in the allowed window. A [separate calendar check](replication.md#when-the-claims-turns-disappear) supports the February 2019 continuing-claims turn shared by Q05 and Q14. The table keeps both in the original unverified count.

**Q15 is a special case.** Only two turns have direct indicator vintages. The [underlying unemployment releases](replication.md#could-the-sahm-input-have-been-calculated) reproduce all seven inputs for all 25 turns. The earlier 23 remain unverified as publications. For July 1998 the curve's availability is still uncertain.

Q09's 18 August permit turn has dated support. Half of its historical assignments use the older revised series. For Q03, three of ten missing hours turns had a different qualifying turn in the window and seven had none. [Eight stayed missing through the end](revision_path.svg), accounting for 16.0 pp of the original lift. For Q11 a separate [survey calendar](replication.md#what-changes-when-reports-are-saved-separately) lacks any qualifying activity upturn for January 2008 or April 2022. ALFRED covers the latter. The turn [appears in January 2023](replication.md#when-did-the-missing-turns-appear). The additional calendar check leaves the evidence counts above unchanged. [Each input and source](release_evidence.csv) · [Survey vintages](survey_uses.csv) · [Manufacturing calendars](ism_timing.csv)

The evidence is especially sensitive to onset timing and release quality. Read the [clock, cycle and horizon checks](redteam_b.md) alongside the [replication record](replication.md).

## Misses

**89 of 105 US misses closed in the indicated direction at least once.** Only 15 did so for most of the window. Nine reversed on the final close. The tables give the best move from entry, number of favourable closes and last such close. A dated SPX change is the first different month-end trend. [Fed actions](fed_statements.csv) are announcement dates from February 1994. Both cover dates after entry through the end and establish sequence only. SPX is the comparison for DXY, NDX and RUT. DXY accompanies SPX. US2Y shows the yield direction. Comparisons use the same session count and omit end dates later than the miss or over seven days earlier. [All 3,920 misses](failure_paths.csv) include every held, even, early and spot case, with comparison dates. [All 8,906 paths](odds_episodes.csv) include the release and entry dates.

**Market context is retrospective.** The 105 US rows span 99 distinct windows. The Fed links date each account by meeting month. They cover overlapping periods, sometimes beyond the final close, and often describe broader equity or dollar baskets. These accounts suggest explanations without identifying causes. None entered the tests or the grades. [Passage locators and hashes](failure_context.csv) · [Scope](replication.md#reading-the-fed-accounts)

### Q02

**DXY up · 21 sessions** · US initial claims growth turned up 30–270 days earlier, with DXY above its 200-session average at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1976-07-30 | 1976-08-31 | SPX bull, Fed unknown, VIX unknown. DXY reached +0.46% before finishing -0.24%. 10/21 closes above entry, last on 1976-08-16. SPX fell, US2Y fell. | Disappointing US activity data coincided with a further fall in domestic interest rates. [Fed · 1976-08](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19760817.pdf) |
| 1989-05-31 | 1989-06-30 | SPX bull, Fed unknown, VIX unknown. DXY reached +2.72% before finishing -0.77%. 9/21 closes above entry, last on 1989-06-20. SPX fell, US2Y fell. | The dollar gave back its G10 rally after mid-June. The Fed identified no clear new catalyst. [Fed · 1989-07](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19890706.pdf) |
| 1995-08-31 | 1995-10-02 | SPX bull, Fed cutting, VIX low. DXY reached +1.85% before finishing -1.38%. 13/21 closes above entry, last on 1995-09-20. | The dollar reversed in September amid Japanese fiscal news and doubts over European monetary union. [Fed · 1995-09](https://www.federalreserve.gov/fomc/MINUTES/1995/19950926min.htm) |
| 1996-11-29 | 1996-12-31 | SPX bull, Fed pause, VIX low. DXY reached +0.29% before finishing -0.47%. 13/21 closes above entry, last on 1996-12-30. | Euro concerns had supported the dollar against the mark. DXY slipped back below entry on the final day. [Fed · 1996-12](https://www.federalreserve.gov/fomc/minutes/19961217.htm) |
| 2011-09-30 | 2011-11-01 | SPX bear, Fed pause, VIX high. DXY reached +0.19% before finishing -2.76%. 1/21 closes above entry, last on 2011-10-04. SPX rose. | October’s retreat from safe havens unwound much of the dollar’s late-September rally. [Fed · 2011-11](https://www.federalreserve.gov/monetarypolicy/fomcminutes20111102.htm) |
| 2021-06-30 | 2021-08-02 | SPX bull, Fed pause, VIX low. DXY reached +0.40% before finishing -0.59%. 10/21 closes above entry, last on 2021-07-26. SPX rose, US2Y fell. | Delta fears hurt risk appetite. The dollar strengthened across a broader set of currencies between meetings. [Fed · 2021-07](https://www.federalreserve.gov/monetarypolicy/fomcminutes20210728.htm) |

### Q03

**NDX down · 63 sessions** · The 12-month change in US factory hours turned down 30–270 days earlier.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1986-07-31 | 1986-10-30 | SPX bull, Fed unknown, VIX unknown. NDX reached -6.42% before finishing +0.41%. 40/63 closes below entry, last on 1986-10-29. SPX bear by 1986-09-30. SPX rose. | The Fed cut its discount rate in August. US money market rates eased despite rising long yields. [Fed · 1986-09](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19860923.pdf) |
| 1992-10-30 | 1993-02-02 | SPX bull, Fed unknown, VIX low. NDX reached -1.32% before finishing +14.26%. 2/63 closes below entry, last on 1992-11-04. SPX rose. | Broad equities hit records as growth expectations improved and bond yields fell. [Fed · 1992-12](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19921222.pdf) |
| 1993-07-30 | 1993-10-29 | SPX bull, Fed unknown, VIX low. NDX never closed in the indicated direction and finished +10.06%. SPX rose. | The Fed cited lower bond yields and inflows to equity funds as support for stocks. [Fed · 1993-09](https://www.federalreserve.gov/fomc/MINUTES/1993/19930921min.htm) |
| 2010-10-29 | 2011-02-01 | SPX bull, Fed pause, VIX low. NDX reached -1.63% before finishing +9.23%. 4/63 closes below entry, last on 2010-11-30. SPX rose. | A firmer recovery and encouraging early earnings reports extended the rally into January. [Fed · 2011-01](https://www.federalreserve.gov/monetarypolicy/fomcminutes20110126.htm) |
| 2012-01-31 | 2012-05-02 | SPX bull, Fed pause, VIX low. NDX never closed in the indicated direction and finished +9.91%. SPX rose, US2Y rose. | Better global data and receding fears about Europe eased financial stress by March. [Fed · 2012-03](https://www.federalreserve.gov/monetarypolicy/fomcminutes20120313.htm) |
| 2014-04-30 | 2014-07-31 | SPX bull, Fed pause, VIX low. NDX reached -1.50% before finishing +8.29%. 8/63 closes below entry, last on 2014-05-16. SPX rose, US2Y rose. | A decline in long yields and tighter corporate spreads accompanied the equity rally into June. [Fed · 2014-06](https://www.federalreserve.gov/monetarypolicy/fomcminutes20140618.htm) |
| 2017-11-30 | 2018-03-06 | SPX bull, Fed hiking, VIX low. NDX reached -1.17% before finishing +9.07%. 5/63 closes below entry, last on 2018-02-08. Fed hike on 2017-12-13. SPX rose, US2Y rose. | New tax legislation and a brighter global outlook bolstered shares through January. [Fed · 2018-01](https://www.federalreserve.gov/monetarypolicy/fomcminutes20180131.htm) |
| 2023-03-31 | 2023-07-05 | SPX bull, Fed hiking, VIX low. NDX reached -3.22% before finishing +15.63%. 19/63 closes below entry, last on 2023-05-04. Fed hike on 2023-05-03. SPX rose, US2Y rose. | A few large companies led the rally into June despite rising real yields. [Fed · 2023-06](https://www.federalreserve.gov/monetarypolicy/fomcminutes20230614.htm) |

### Q07

**DXY down · 21 sessions** · ISM employment turned up and ISM new orders turned up, both 90–450 days earlier, with SPX above its 200-session average at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1972-06-30 | 1972-08-02 | SPX bull, Fed unknown, VIX unknown. DXY reached -0.14% before finishing +0.19%. 9/21 closes below entry, last on 1972-07-18. SPX rose. | The Fed resumed FX operations as European ministers reaffirmed the Smithsonian parities in July. [Fed · 1972-08](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19720815.pdf) |
| 1982-08-31 | 1982-10-01 | SPX bull, Fed unknown, VIX unknown. DXY reached -1.04% before finishing +1.76%. 4/21 closes below entry, last on 1982-09-09. SPX rose, US2Y fell. | Worries about foreign financial stress coincided with a partial recovery in the US rate advantage. [Fed · 1982-10](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19821005.pdf) |
| 2019-02-28 | 2019-04-01 | SPX bull, Fed hiking, VIX low. DXY reached -0.80% before finishing +0.75%. 4/21 closes below entry, last on 2019-03-21. SPX rose, US2Y fell. | More accommodative guidance from foreign central banks weighed on other developed-market currencies. [Fed · 2019-03](https://www.federalreserve.gov/monetarypolicy/fomcminutes20190320.htm) |
| 2020-12-31 | 2021-02-03 | SPX bull, Fed pause, VIX low. DXY reached -0.49% before finishing +1.38%. 3/21 closes below entry, last on 2021-01-07. SPX rose, US2Y flat. | US growth forecasts rose on hopes of fiscal expansion as the nominal Treasury curve steepened. [Fed · 2021-01](https://www.federalreserve.gov/monetarypolicy/fomcminutes20210127.htm) |

### Q08

**NDX up · 21 sessions** · OECD US business confidence turned up 30–270 days earlier, with NDX above its 200-session average at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 2006-01-31 | 2006-03-03 | SPX bull, Fed hiking, VIX low. NDX never closed in the indicated direction and finished -1.68%. SPX rose, US2Y rose. | Treasury yields and policy rate expectations rose on strong US data. Broad shares fared better than NDX. [Fed · 2006-03](https://www.federalreserve.gov/fomc/minutes/20060328.htm) |
| 2013-05-31 | 2013-07-02 | SPX bull, Fed pause, VIX low. NDX reached +0.18% before finishing -2.04%. 2/21 closes above entry, last on 2013-06-18. SPX fell, US2Y rose. | Rates jumped after the June meeting as investors anticipated less Fed accommodation. [Fed · 2013-07](https://www.federalreserve.gov/monetarypolicy/fomcminutes20130731.htm) |

### Q09

**SPX down · 21 sessions** · Growth in US building permits turned up 30–270 days earlier, with SPX at least 10% below its running high at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1971-11-30 | 1971-12-31 | SPX bear, Fed unknown, VIX unknown. SPX never closed in the indicated direction and finished +6.97%. SPX bull by 1971-12-31. | The G10 agreed on currency realignment and wider trading bands at the Smithsonian on 18 December. [Fed · 1972-01](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19720111.pdf) |
| 1980-03-31 | 1980-05-01 | SPX bear, Fed unknown, VIX unknown. SPX reached -2.33% before finishing +3.21%. 7/21 closes below entry, last on 1980-04-21. DXY fell, US2Y fell. | Market rates fell sharply in April as evidence of a slowdown accumulated. [Fed · 1980-04](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19800422.pdf) |
| 2000-11-30 | 2001-01-03 | SPX bear, Fed pause, VIX high. SPX reached -3.84% before finishing +2.46%. 7/21 closes below entry, last on 2001-01-02. Fed cut on 2001-01-03. DXY fell, US2Y fell. | The Fed cut rates between meetings on 3 January, the day SPX reversed the signal. [Fed · 2001-01](https://www.federalreserve.gov/fomc/minutes/20010131.htm) |
| 2004-05-28 | 2004-07-01 | SPX bull, Fed pause, VIX low. SPX reached -0.41% before finishing +0.69%. 1/21 closes below entry, last on 2004-06-03. Fed hike on 2004-06-30. DXY fell, US2Y rose. | The Fed judged firmer data and earnings expectations sufficient to offset higher rates. [Fed · 2004-06](https://www.federalreserve.gov/fomc/minutes/20040630.htm) |
| 2023-05-31 | 2023-07-03 | SPX bull, Fed hiking, VIX low. SPX never closed in the indicated direction and finished +5.56%. DXY fell, US2Y rose. | Resilient activity and narrower credit spreads accompanied the rally despite higher expected Fed rates. [Fed · 2023-06](https://www.federalreserve.gov/monetarypolicy/fomcminutes20230614.htm) |

### Q10

**DXY up · 21 sessions** · The three-month change in US industrial production growth crossed below its prior 36-month mean 30–270 days earlier, with DXY above its 200-session average at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1979-05-31 | 1979-07-02 | SPX bear, Fed unknown, VIX unknown. DXY never closed in the indicated direction and finished -3.23%. SPX bull by 1979-06-29. SPX rose, US2Y fell. | The Fed cited expectations of US easing amid tighter conditions abroad and surging oil prices. [Fed · 1979-07](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19790711.pdf) |
| 1983-01-31 | 1983-03-03 | SPX bull, Fed unknown, VIX unknown. DXY reached +1.07% before finishing -0.83%. 3/21 closes above entry, last on 1983-02-04. SPX rose, US2Y fell. | US retail sales fell again in February. The dollar rose over the Fed’s longer interval to late March. [Fed · 1983-03](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19830329.pdf) |
| 1999-11-30 | 1999-12-30 | SPX bull, Fed hiking, VIX low. DXY reached +0.42% before finishing -0.26%. 5/21 closes above entry, last on 1999-12-17. | Gains against the euro coincided with losses against the yen in a mixed month for the dollar. [Fed · 1999-12](https://www.federalreserve.gov/fomc/minutes/19991221.htm) |
| 2021-09-30 | 2021-11-01 | SPX bull, Fed pause, VIX low. DXY reached +0.51% before finishing -0.17%. 7/21 closes above entry, last on 2021-10-29. SPX rose. | Rate expectations rose abroad as well as in the US. The Fed’s broader dollar basket edged up. [Fed · 2021-11](https://www.federalreserve.gov/monetarypolicy/fomcminutes20211103.htm) |

### Q11

**SPX down · 21 sessions** · Philly Fed activity turned up and ISM new orders turned down, both 30–180 days earlier, with SPX at least 10% below its running high at the decision.

No US misses observed. The cost of a miss is unknown.

### Q12

**NDX down · 126 sessions** · US industrial production growth turned down 60–365 days earlier, with US 10-year yield above the 2-year at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1990-12-31 | 1991-07-02 | SPX bear, Fed unknown, VIX low. NDX reached -4.04% before finishing +28.20%. 9/126 closes below entry, last on 1991-01-15. SPX bull by 1991-01-31. SPX rose. | Credit spreads narrowed sharply as investors anticipated a recovery in US activity and earnings. [Fed · 1991-03](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19910326.pdf) |
| 1992-10-30 | 1993-05-04 | SPX bull, Fed unknown, VIX low. NDX reached -1.32% before finishing +6.95%. 3/126 closes below entry, last on 1993-04-26. SPX rose. | Lower long rates supported equities through March despite policy concerns in health care. [Fed · 1993-03](https://www.federalreserve.gov/fomc/MINUTES/1993/19930323min.htm) |
| 1995-03-31 | 1995-10-02 | SPX bull, Fed hiking, VIX low. NDX reached -1.91% before finishing +27.96%. 5/126 closes below entry, last on 1995-04-19. Fed cut on 1995-07-06. SPX rose, US2Y fell. | The Fed cited lower rates, earnings optimism, mergers and buybacks behind September’s equity strength. [Fed · 1995-09](https://www.federalreserve.gov/fomc/MINUTES/1995/19950926min.htm) |
| 1998-07-31 | 1999-02-02 | SPX bull, Fed pause, VIX low. NDX reached -17.51% before finishing +51.90%. 48/126 closes below entry, last on 1998-10-27. SPX bear by 1998-08-31. 3 Fed cuts from 1998-09-29 to 1998-11-17. SPX rose. | Stocks rallied after the October Fed easing as primary credit markets reopened. [Fed · 1998-11](https://www.federalreserve.gov/fomc/minutes/19981117.htm) |
| 2003-07-31 | 2004-02-02 | SPX bull, Fed cutting, VIX low. NDX reached -4.51% before finishing +17.68%. 9/126 closes below entry, last on 2003-08-15. SPX rose. | Improving profit expectations and lower yields lifted stocks into January. [Fed · 2004-01](https://www.federalreserve.gov/fomc/minutes/20040128.htm) |
| 2007-03-30 | 2007-10-01 | SPX bull, Fed pause, VIX low. NDX never closed in the indicated direction and finished +19.38%. Fed cut on 2007-09-18. SPX rose, US2Y fell. | Strong earnings and improved sentiment helped erase the earlier stock market losses in April. [Fed · 2007-05](https://www.federalreserve.gov/fomc/minutes/20070509.htm) |
| 2015-04-30 | 2015-10-29 | SPX bull, Fed pause, VIX low. NDX reached -10.33% before finishing +4.28%. 68/126 closes below entry, last on 2015-10-21. SPX bear by 2015-08-31. SPX fell. | A rebound in risk appetite reversed the broad selloff after the September Fed meeting. [Fed · 2015-10](https://www.federalreserve.gov/monetarypolicy/fomcminutes20151028.htm) |
| 2017-11-30 | 2018-06-05 | SPX bull, Fed hiking, VIX low. NDX reached -1.17% before finishing +13.08%. 5/126 closes below entry, last on 2018-02-08. 2 Fed hikes from 2017-12-13 to 2018-03-21. SPX rose, US2Y rose. | Earnings beat forecasts, especially in technology, and May’s jobs report exceeded expectations. [Fed · 2018-06](https://www.federalreserve.gov/monetarypolicy/fomcminutes20180613.htm) |

### Q13

**SPX up · 21 sessions** · The 12-month change in Philly Fed new orders turned down with four months of confirmation 30–270 days earlier, with SPX above its 200-session average at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1997-09-30 | 1997-10-30 | SPX bull, Fed pause, VIX high. SPX reached +2.90% before finishing -5.41%. 13/21 closes above entry, last on 1997-10-22. DXY fell. | US stocks sold off as turmoil in Asian equity markets intensified in October. [Fed · 1997-11](https://www.federalreserve.gov/fomc/minutes/19971112.htm) |

### Q14

**SPX up · 63 sessions** · US continuing claims growth turned up 30–270 days earlier, with SPX above its 200-session average at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1984-08-31 | 1984-12-03 | SPX bull, Fed unknown, VIX unknown. SPX reached +3.35% before finishing -1.25%. 38/63 closes above entry, last on 1984-11-28. | A strike and parts shortages hit US auto output during September’s production slump. [Fed · 1984-11](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19841107.pdf) |
| 2015-06-30 | 2015-09-30 | SPX bull, Fed pause, VIX high. SPX reached +2.45% before finishing -7.58%. 28/63 closes above entry, last on 2015-08-19. SPX bear by 2015-08-31. DXY rose, US2Y fell. | Worries about growth in China triggered higher volatility and tighter US financial conditions. [Fed · 2015-09](https://www.federalreserve.gov/monetarypolicy/fomcminutes20150917.htm) |
| 2021-11-30 | 2022-03-03 | SPX bull, Fed pause, VIX high. SPX reached +6.28% before finishing -3.31%. 38/63 closes above entry, last on 2022-02-09. SPX bear by 2022-02-28. DXY rose, US2Y rose. | Russia’s invasion of Ukraine triggered a further spike in volatility near the end of the window. [Fed · 2022-03](https://www.federalreserve.gov/monetarypolicy/fomcminutes20220316.htm) |

### Q15

**NDX down · 126 sessions** · The real-time Sahm measure turned down 30–270 days earlier, with US 10-year yield above the 2-year at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1986-10-31 | 1987-05-05 | SPX bull, Fed unknown, VIX unknown. NDX reached -3.64% before finishing +31.02%. 22/126 closes below entry, last on 1987-01-02. SPX rose. | Broad equities hit new highs as corporate borrowing costs fell despite rising Treasury yields. [Fed · 1987-02](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19870211.pdf) |
| 1991-11-29 | 1992-06-02 | SPX bear, Fed unknown, VIX low. NDX never closed in the indicated direction and finished +7.93%. SPX bull by 1991-12-31. SPX rose. | The Fed cut its discount rate on 20 December and banks lowered prime rates. [Fed · 1992-02](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19920205.pdf) |
| 1994-07-29 | 1995-01-30 | SPX bear, Fed hiking, VIX low. NDX reached -1.72% before finishing +7.53%. 6/126 closes below entry, last on 1994-08-09. SPX bull by 1994-08-31. 2 Fed hikes from 1994-08-16 to 1994-11-15. SPX rose. | Strong fourth-quarter earnings reports supported broad equities late in the window. [Fed · 1995-02](https://www.federalreserve.gov/fomc/MINUTES/1995/19950201min.htm) |
| 1995-11-30 | 1996-06-03 | SPX bull, Fed cutting, VIX low. NDX reached -8.96% before finishing +17.42%. 33/126 closes below entry, last on 1996-01-30. 2 Fed cuts from 1995-12-19 to 1996-01-31. SPX rose, US2Y rose. | First-quarter earnings and a firmer growth outlook supported equities despite rising bond yields. [Fed · 1996-05](https://www.federalreserve.gov/fomc/minutes/19960521.htm) |
| 1998-07-31 | 1999-02-02 | SPX bull, Fed pause, VIX low. NDX reached -17.51% before finishing +51.90%. 48/126 closes below entry, last on 1998-10-27. SPX bear by 1998-08-31. 3 Fed cuts from 1998-09-29 to 1998-11-17. SPX rose. | Stocks rallied after the October Fed easing as primary credit markets reopened. [Fed · 1998-11](https://www.federalreserve.gov/fomc/minutes/19981117.htm) |
| 2004-09-30 | 2005-04-04 | SPX bear, Fed hiking, VIX low. NDX reached -1.91% before finishing +1.64%. 11/126 closes below entry, last on 2004-10-26. SPX bull by 2004-10-29. 4 Fed hikes from 2004-11-10 to 2005-03-22. SPX rose. | Equities rallied early in the window as speculative-grade bond yields edged lower and hiring accelerated. [Fed · 2004-11](https://www.federalreserve.gov/fomc/minutes/20041110.htm) |
| 2007-03-30 | 2007-10-01 | SPX bull, Fed pause, VIX low. NDX never closed in the indicated direction and finished +19.38%. Fed cut on 2007-09-18. SPX rose, US2Y fell. | Strong earnings and improved sentiment helped erase the earlier stock market losses in April. [Fed · 2007-05](https://www.federalreserve.gov/fomc/minutes/20070509.htm) |
| 2009-11-30 | 2010-06-03 | SPX bull, Fed pause, VIX low. NDX reached -3.06% before finishing +6.04%. 16/126 closes below entry, last on 2010-02-12. SPX bear by 2010-05-28. SPX fell, US2Y rose. | US data beat forecasts and investors welcomed early first-quarter results, especially at banks. [Fed · 2010-04](https://www.federalreserve.gov/monetarypolicy/fomcminutes20100428.htm) |
| 2012-12-31 | 2013-07-03 | SPX bull, Fed pause, VIX low. NDX reached -1.66% before finishing +7.10%. 27/126 closes below entry, last on 2013-04-18. SPX rose, US2Y rose. | Solid quarterly results and lower rates supported equities heading into May. [Fed · 2013-05](https://www.federalreserve.gov/monetarypolicy/fomcminutes20130501.htm) |
| 2014-08-29 | 2015-03-04 | SPX bull, Fed pause, VIX low. NDX reached -8.07% before finishing +8.53%. 40/126 closes below entry, last on 2015-01-15. SPX rose. | US jobs and inflation data surprised on the upside as the global outlook improved. [Fed · 2015-03](https://www.federalreserve.gov/monetarypolicy/fomcminutes20150318.htm) |
| 2017-02-28 | 2017-08-29 | SPX bull, Fed hiking, VIX low. NDX reached -1.08% before finishing +8.74%. 15/126 closes below entry, last on 2017-04-13. 2 Fed hikes from 2017-03-15 to 2017-06-14. SPX rose, US2Y rose. | Financial conditions stayed loose through July as the dollar weakened despite June’s Fed hike. [Fed · 2017-07](https://www.federalreserve.gov/monetarypolicy/fomcminutes20170726.htm) |
| 2020-11-30 | 2021-06-03 | SPX bull, Fed pause, VIX low. NDX reached -1.25% before finishing +8.63%. 4/126 closes below entry, last on 2021-03-08. SPX rose, US2Y fell. | Reopening prospects and policy support coincided with lower yields and a broad April rally. [Fed · 2021-04](https://www.federalreserve.gov/monetarypolicy/fomcminutes20210428.htm) |

### Q16

**NDX down · 126 sessions** · ISM prices paid turned down and growth in US petroleum products supplied turned up, both 30–270 days earlier.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1995-05-31 | 1995-11-29 | SPX bull, Fed hiking, VIX low. NDX never closed in the indicated direction and finished +22.12%. Fed cut on 1995-07-06. SPX rose. | Strong earnings and lower long rates lifted broad equities to records in the autumn. [Fed · 1995-11](https://www.federalreserve.gov/fomc/MINUTES/1995/19951115min.htm) |
| 1996-12-31 | 1997-07-02 | SPX bull, Fed pause, VIX high. NDX reached -3.88% before finishing +19.66%. 15/126 closes below entry, last on 1997-04-21. Fed hike on 1997-03-25. SPX rose. | US yields gave back earlier increases as inflation stayed subdued and a budget deal emerged. [Fed · 1997-05](https://www.federalreserve.gov/fomc/minutes/19970520.htm) |
| 2011-11-30 | 2012-06-04 | SPX bear, Fed pause, VIX low. NDX reached -4.07% before finishing +7.32%. 16/126 closes below entry, last on 2011-12-30. SPX bull by 2012-01-31. SPX rose, US2Y fell. | Better global data and receding fears about Europe eased financial stress by March. [Fed · 2012-03](https://www.federalreserve.gov/monetarypolicy/fomcminutes20120313.htm) |
| 2012-08-31 | 2013-03-08 | SPX bull, Fed pause, VIX low. NDX reached -8.93% before finishing +1.16%. 93/126 closes below entry, last on 2013-03-04. SPX rose. | A partial US fiscal deal and upbeat earnings reports lifted markets around the turn of the year. [Fed · 2013-01](https://www.federalreserve.gov/monetarypolicy/fomcminutes20130130.htm) |
| 2013-10-31 | 2014-05-06 | SPX bull, Fed pause, VIX low. NDX reached -1.73% before finishing +5.23%. 6/126 closes below entry, last on 2013-11-20. SPX rose. | Investors looked through soft US data as weather-related while emerging market worries eased. [Fed · 2014-03](https://www.federalreserve.gov/monetarypolicy/fomcminutes20140319.htm) |
| 2014-08-29 | 2015-03-04 | SPX bull, Fed pause, VIX low. NDX reached -8.07% before finishing +8.53%. 40/126 closes below entry, last on 2015-01-15. SPX rose. | US jobs and inflation data surprised on the upside as the global outlook improved. [Fed · 2015-03](https://www.federalreserve.gov/monetarypolicy/fomcminutes20150318.htm) |
| 2016-10-31 | 2017-05-04 | SPX bull, Fed pause, VIX low. NDX reached -2.23% before finishing +18.03%. 9/126 closes below entry, last on 2016-12-02. 2 Fed hikes from 2016-12-14 to 2017-03-15. SPX rose. | Investors expected changes in US fiscal policy to lift earnings, sustaining the post-election rally. [Fed · 2017-02](https://www.federalreserve.gov/monetarypolicy/fomcminutes20170201.htm) |
| 2017-07-31 | 2018-01-31 | SPX bull, Fed hiking, VIX low. NDX reached -1.84% before finishing +17.89%. 14/126 closes below entry, last on 2017-09-26. Fed hike on 2017-12-13. SPX rose. | Investors cited the prospect of US tax reform as a driver of the year-end rally. [Fed · 2017-12](https://www.federalreserve.gov/monetarypolicy/fomcminutes20171213.htm) |
| 2020-10-30 | 2021-05-05 | SPX bull, Fed pause, VIX high. NDX never closed in the indicated direction and finished +21.82%. SPX rose, US2Y flat. | Vaccine breakthroughs and reduced election uncertainty spurred broad equity gains despite rising Covid cases. [Fed · 2020-12](https://www.federalreserve.gov/monetarypolicy/fomcminutes20201216.htm) |
| 2023-01-31 | 2023-08-03 | SPX bull, Fed hiking, VIX low. NDX reached -4.31% before finishing +24.19%. 19/126 closes below entry, last on 2023-03-15. 3 Fed hikes from 2023-03-22 to 2023-07-26. SPX rose, US2Y rose. | A few large companies led the rally into June despite rising real yields. [Fed · 2023-06](https://www.federalreserve.gov/monetarypolicy/fomcminutes20230614.htm) |
| 2025-10-31 | 2026-05-06 | SPX bull, Fed cutting, VIX low. NDX reached -11.63% before finishing +10.11%. 109/126 closes below entry, last on 2026-04-14. SPX bear by 2026-03-31. Fed cut on 2025-12-10. SPX rose, US2Y rose. | Tech led the April rebound amid strong earnings expectations and signs of de-escalation in the Middle East. [Fed · 2026-04](https://www.federalreserve.gov/monetarypolicy/fomcminutes20260429.htm) |

### Q17

**SPX down · 126 sessions** · The frequency of joint 63-session SPX and DXY upside hits turned down over 756 matured pairs 60–365 days earlier.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1976-03-31 | 1976-09-30 | SPX bull, Fed unknown, VIX unknown. SPX reached -3.53% before finishing +2.93%. 47/126 closes below entry, last on 1976-08-30. DXY rose. | By August, corporate profits had rebounded and US market rates had eased. [Fed · 1976-08](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19760817.pdf) |
| 1985-09-30 | 1986-04-02 | SPX bear, Fed unknown, VIX unknown. SPX reached -1.73% before finishing +27.36%. 8/126 closes below entry, last on 1985-10-11. SPX bull by 1985-10-31. DXY fell. | The Fed saw falling oil prices, lower rates and dollar depreciation supporting activity. [Fed · 1986-04](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19860401.pdf) |
| 1996-04-30 | 1996-10-29 | SPX bull, Fed cutting, VIX high. SPX reached -4.27% before finishing +7.17%. 26/126 closes below entry, last on 1996-09-05. DXY fell. | Good earnings and a bond rally accompanied the rebound from July’s equity selloff. [Fed · 1996-08](https://www.federalreserve.gov/fomc/minutes/19960820.htm) |
| 1997-10-31 | 1998-05-06 | SPX bull, Fed pause, VIX high. SPX reached -3.52% before finishing +17.67%. 11/126 closes below entry, last on 1998-01-09. | US equities drew support from a bond rally as Asian markets remained unsettled. [Fed · 1998-02](https://www.federalreserve.gov/fomc/minutes/19980203.htm) |
| 2000-01-31 | 2000-08-01 | SPX bull, Fed hiking, VIX low. SPX reached -5.39% before finishing +2.05%. 34/126 closes below entry, last on 2000-05-26. 3 Fed hikes from 2000-02-02 to 2000-05-16. DXY rose, US2Y fell. | Equities rebounded as slowing demand and limited cost pressure reduced expectations of further tightening. [Fed · 2000-06](https://www.federalreserve.gov/fomc/minutes/20000628.htm) |
| 2006-03-31 | 2006-10-02 | SPX bull, Fed hiking, VIX low. SPX reached -5.71% before finishing +2.58%. 79/126 closes below entry, last on 2006-09-07. 2 Fed hikes from 2006-05-10 to 2006-06-29. DXY fell, US2Y fell. | Falling oil prices and soft inflation data helped pull down expectations for future Fed rates. [Fed · 2006-09](https://www.federalreserve.gov/fomc/minutes/20060920.htm) |
| 2016-06-30 | 2016-12-30 | SPX bull, Fed pause, VIX low. SPX reached -0.85% before finishing +6.46%. 6/126 closes below entry, last on 2016-11-04. Fed hike on 2016-12-14. | Equity prices and Treasury yields rose as markets anticipated fiscal expansion after the US election. [Fed · 2016-12](https://www.federalreserve.gov/monetarypolicy/fomcminutes20161214.htm) |

### Q18

**SPX up · 21 sessions** · US 3m10y turned flatter 90–450 days earlier, with 20-session SPX realised volatility above its trailing 80th percentile at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1998-08-31 | 1998-10-01 | SPX bear, Fed pause, VIX high. SPX reached +7.22% before finishing -0.79%. 16/21 closes above entry, last on 1998-09-30. Fed cut on 1998-09-29. DXY fell, US2Y fell. | The Russian crisis aggravated US market stress as banks tightened credit terms. [Fed · 1998-09](https://www.federalreserve.gov/fomc/minutes/19980929.htm) |
| 2000-10-31 | 2000-12-01 | SPX bear, Fed hiking, VIX low. SPX reached +0.77% before finishing -7.46%. 4/21 closes above entry, last on 2000-11-07. DXY fell, US2Y fell. | Disappointing earnings reports and slowing growth hit equities and widened credit spreads. [Fed · 2000-12](https://www.federalreserve.gov/fomc/minutes/20001219.htm) |
| 2010-05-28 | 2010-06-30 | SPX bear, Fed pause, VIX high. SPX reached +4.37% before finishing -3.74%. 15/21 closes above entry, last on 2010-06-28. DXY fell, US2Y fell. | Fears of spillovers from Europe’s fiscal crisis hit US equities. [Fed · 2010-06](https://www.federalreserve.gov/monetarypolicy/fomcminutes20100623.htm) |
| 2011-08-31 | 2011-10-03 | SPX bear, Fed pause, VIX high. SPX reached +0.96% before finishing -8.73%. 2/21 closes above entry, last on 2011-09-16. DXY rose, US2Y rose. | European sovereign and banking stress dominated trading as demand for safety rose in late September. [Fed · 2011-11](https://www.federalreserve.gov/monetarypolicy/fomcminutes20111102.htm) |
| 2021-12-31 | 2022-02-02 | SPX bull, Fed pause, VIX low. SPX never closed in the indicated direction and finished -4.32%. DXY fell, US2Y rose. | Faster expected tightening and escalating Russia–Ukraine tensions hit stocks in January. [Fed · 2022-01](https://www.federalreserve.gov/monetarypolicy/fomcminutes20220126.htm) |

### Q19

**RUT up · 63 sessions** · The product of separate SPX and NDX 63-session upside hit rates turned down over 252 matured pairs 30–270 days earlier.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1994-10-31 | 1995-02-01 | SPX bull, Fed hiking, VIX low. RUT reached +0.26% before finishing -2.36%. 2/63 closes above entry, last on 1994-11-03. SPX bear by 1994-11-30. 2 Fed hikes from 1994-11-15 to 1995-02-01. SPX rose. | November’s Fed tightening preceded a broad equity pullback through mid-December. [Fed · 1994-12](https://www.federalreserve.gov/fomc/MINUTES/1994/19941220min.htm) |
| 2008-10-31 | 2009-02-04 | SPX bear, Fed cutting, VIX high. RUT reached +1.39% before finishing -16.72%. 1/63 closes above entry, last on 2008-11-04. Fed cut on 2008-12-16. SPX fell. | Bank credit spreads surged in January and bank shares fell below their November lows. [Fed · 2009-01](https://www.federalreserve.gov/monetarypolicy/fomcminutes20090128.htm) |

### Q20

**RUT down · 126 sessions** · ISM employment turned down 30–270 days earlier, with US 10-year yield above the 2-year at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1992-12-31 | 1993-07-02 | SPX bull, Fed unknown, VIX low. RUT reached -1.01% before finishing +6.58%. 6/126 closes below entry, last on 1993-04-27. SPX rose. | Small companies led the early rally while large-cap indices barely moved. [Fed · 1993-02](https://www.federalreserve.gov/fomc/MINUTES/1993/19930203min.htm) |
| 1995-01-31 | 1995-08-02 | SPX bull, Fed hiking, VIX low. RUT never closed in the indicated direction and finished +20.34%. Fed cut on 1995-07-06. SPX rose, US2Y fell. | Declining Treasury yields helped lift equities into early July even as credit spreads widened. [Fed · 1995-07](https://www.federalreserve.gov/fomc/MINUTES/1995/19950706min.htm) |
| 1996-01-31 | 1996-08-01 | SPX bull, Fed cutting, VIX low. RUT reached -3.01% before finishing +0.66%. 9/126 closes below entry, last on 1996-07-31. SPX rose, US2Y rose. | July’s broad selloff erased the Russell’s gain before a final-day reversal. [Fed · 1996-08](https://www.federalreserve.gov/fomc/minutes/19960820.htm) |
| 2011-08-31 | 2012-03-05 | SPX bear, Fed pause, VIX high. RUT reached -14.03% before finishing +13.36%. 37/126 closes below entry, last on 2011-12-19. SPX bull by 2012-01-31. SPX rose. | Sentiment towards Europe improved and US releases beat expectations as equities rebounded into January. [Fed · 2012-01](https://www.federalreserve.gov/monetarypolicy/fomcminutes20120125.htm) |
| 2012-10-31 | 2013-05-06 | SPX bull, Fed pause, VIX low. RUT reached -7.05% before finishing +15.94%. 28/126 closes below entry, last on 2012-12-14. SPX rose. | Positive US data supported the rally through March despite renewed concerns about Europe. [Fed · 2013-03](https://www.federalreserve.gov/monetarypolicy/fomcminutes20130320.htm) |
| 2016-11-30 | 2017-06-05 | SPX bull, Fed pause, VIX low. RUT never closed in the indicated direction and finished +6.29%. 2 Fed hikes from 2016-12-14 to 2017-03-15. SPX rose, US2Y rose. | The broad rally extended into March as valuations rose and the equity risk premium compressed. [Fed · 2017-03](https://www.federalreserve.gov/monetarypolicy/fomcminutes20170315.htm) |

### Q01

**DXY down · 63 sessions** · The 12-month change in Philly Fed activity turned up 30–180 days earlier, with SPX at or below its 200-session average at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1978-10-31 | 1979-02-02 | SPX bear, Fed unknown, VIX unknown. DXY reached -0.21% before finishing +2.96%. 3/63 closes below entry, last on 1979-01-02. SPX bull by 1979-01-31. SPX rose, US2Y rose. | Washington announced a coordinated defence of the dollar on 1 November, the entry day. [Fed · 1978-11](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19781121.pdf) |
| 1982-04-30 | 1982-08-02 | SPX bear, Fed unknown, VIX unknown. DXY reached -1.62% before finishing +5.64%. 13/63 closes below entry, last on 1982-05-25. SPX fell, US2Y fell. | The Fed linked dollar strength to widening rate differentials and Middle East hostilities. [Fed · 1982-07](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19820701.pdf) |
| 2022-02-28 | 2022-05-31 | SPX bear, Fed pause, VIX high. DXY reached -0.02% before finishing +4.46%. 1/63 closes below entry, last on 2022-03-02. SPX bull by 2022-03-31. 2 Fed hikes from 2022-03-16 to 2022-05-04. SPX fell, US2Y rose. | Fed tightening expectations rose while Japan retained its easing stance and the yen weakened sharply. [Fed · 2022-05](https://www.federalreserve.gov/monetarypolicy/fomcminutes20220504.htm) |

### Q04

**RUT down · 21 sessions** · The US Baa spread over 10-year Treasuries turned narrower 30–180 days earlier, with RUT above its 200-session average at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1994-12-30 | 1995-02-01 | SPX bull, Fed hiking, VIX low. RUT reached -0.28% before finishing +0.11%. 2/21 closes below entry, last on 1995-01-31. Fed hike on 1995-02-01. SPX rose. | The Fed attributed broad equity gains to strong fourth-quarter earnings reports. [Fed · 1995-02](https://www.federalreserve.gov/fomc/MINUTES/1995/19950201min.htm) |
| 1997-05-30 | 1997-07-01 | SPX bull, Fed hiking, VIX low. RUT reached -0.22% before finishing +2.77%. 2/21 closes below entry, last on 1997-06-04. SPX rose, US2Y fell. | Expectations of further Fed tightening receded on weaker demand growth and subdued inflation. [Fed · 1997-07](https://www.federalreserve.gov/fomc/minutes/19970701.htm) |
| 1998-12-31 | 1999-02-03 | SPX bull, Fed cutting, VIX low. RUT reached -0.28% before finishing +0.59%. 2/21 closes below entry, last on 1999-01-27. SPX rose, US2Y rose. | Early 1999 surveys showed optimism on jobs and household finances as short rates eased. [Fed · 1999-02](https://www.federalreserve.gov/fomc/minutes/19990202.htm) |
| 2003-04-30 | 2003-06-02 | SPX bull, Fed cutting, VIX low. RUT never closed in the indicated direction and finished +10.98%. SPX rose, US2Y fell. | Falling bond yields and a better growth outlook supported the broad equity rally. [Fed · 2003-06](https://www.federalreserve.gov/fomc/minutes/20030625.htm) |
| 2005-01-31 | 2005-03-03 | SPX bull, Fed hiking, VIX low. RUT reached -1.63% before finishing +1.62%. 5/21 closes below entry, last on 2005-02-24. Fed hike on 2005-02-02. SPX rose, US2Y rose. | Stocks edged higher amid solid corporate balance sheets and renewed inflows to equity funds. [Fed · 2005-03](https://www.federalreserve.gov/fomc/minutes/20050322.htm) |
| 2009-06-30 | 2009-07-31 | SPX bull, Fed pause, VIX low. RUT reached -7.38% before finishing +7.59%. 9/21 closes below entry, last on 2009-07-15. SPX rose, US2Y rose. | Second-quarter earnings and signs of economic stabilisation supported the equity rebound. [Fed · 2009-08](https://www.federalreserve.gov/monetarypolicy/fomcminutes20090812.htm) |
| 2016-07-29 | 2016-08-30 | SPX bull, Fed pause, VIX low. RUT reached -1.38% before finishing +2.21%. 3/21 closes below entry, last on 2016-08-04. SPX rose, US2Y rose. | Corporate spreads narrowed and volatility stayed low for much of the period following July’s Fed meeting. [Fed · 2016-09](https://www.federalreserve.gov/monetarypolicy/fomcminutes20160921.htm) |
| 2020-09-30 | 2020-10-30 | SPX bull, Fed pause, VIX low. RUT never closed in the indicated direction and finished +0.48%. SPX fell. | Stronger data and earnings lifted stocks before rising Covid cases eroded part of the gain. [Fed · 2020-11](https://www.federalreserve.gov/monetarypolicy/fomcminutes20201105.htm) |
| 2025-10-31 | 2025-12-03 | SPX bull, Fed cutting, VIX low. RUT reached -6.72% before finishing +1.66%. 18/21 closes below entry, last on 2025-12-02. SPX fell. | Small caps reversed on the last close while SPX lagged. The Fed cited AI volatility in large tech stocks. [Fed · 2025-12](https://www.federalreserve.gov/monetarypolicy/fomcminutes20251210.htm) |

### Q05

**DXY up · 21 sessions** · US continuing claims growth turned up 30–270 days earlier, with DXY above its 200-session average at the decision.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1989-05-31 | 1989-06-30 | SPX bull, Fed unknown, VIX unknown. DXY reached +2.72% before finishing -0.77%. 9/21 closes above entry, last on 1989-06-20. SPX fell, US2Y fell. | The dollar gave back its G10 rally after mid-June. The Fed identified no clear new catalyst. [Fed · 1989-07](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19890706.pdf) |
| 1993-07-30 | 1993-08-31 | SPX bull, Fed unknown, VIX low. DXY reached +0.68% before finishing -0.72%. 4/21 closes above entry, last on 1993-08-13. SPX rose, US2Y fell. | Slower than expected easing in Germany and elsewhere in Europe supported the mark and its peers. [Fed · 1993-09](https://www.federalreserve.gov/fomc/MINUTES/1993/19930921min.htm) |
| 1995-08-31 | 1995-10-02 | SPX bull, Fed cutting, VIX low. DXY reached +1.85% before finishing -1.38%. 13/21 closes above entry, last on 1995-09-20. | The dollar reversed in September amid Japanese fiscal news and doubts over European monetary union. [Fed · 1995-09](https://www.federalreserve.gov/fomc/MINUTES/1995/19950926min.htm) |
| 2011-09-30 | 2011-11-01 | SPX bear, Fed pause, VIX high. DXY reached +0.19% before finishing -2.76%. 1/21 closes above entry, last on 2011-10-04. SPX rose. | October’s retreat from safe havens unwound much of the dollar’s late-September rally. [Fed · 2011-11](https://www.federalreserve.gov/monetarypolicy/fomcminutes20111102.htm) |
| 2021-11-30 | 2021-12-31 | SPX bull, Fed pause, VIX high. DXY reached +0.54% before finishing -0.40%. 14/21 closes above entry, last on 2021-12-28. SPX rose, US2Y rose. | As Omicron concerns eased, expectations of faster tightening lifted yields abroad from mid-December into January. [Fed · 2022-01](https://www.federalreserve.gov/monetarypolicy/fomcminutes20220126.htm) |

### Q06

**DXY down · 126 sessions** · ISM prices paid turned up and US 2s10s turned steeper, both 30–270 days earlier.

| Decision | End | Regime and path | Market context |
| --- | --- | --- | --- |
| 1984-05-31 | 1984-12-04 | SPX bear, Fed unknown, VIX unknown. DXY reached -0.38% before finishing +11.72%. 2/126 closes below entry, last on 1984-06-06. SPX bull by 1984-08-31. SPX rose, US2Y fell. | Positive US growth surprises and rising short rates helped the dollar shake off bank credit concerns. [Fed · 1984-07](https://www.federalreserve.gov/monetarypolicy/files/fomcropa19840717.pdf) |
| 2013-09-30 | 2014-04-02 | SPX bull, Fed pause, VIX low. DXY reached -1.15% before finishing +0.15%. 37/126 closes below entry, last on 2014-04-01. SPX rose. | The dollar strengthened broadly over December and January amid firm US data and emerging market volatility. [Fed · 2014-01](https://www.federalreserve.gov/monetarypolicy/fomcminutes20140129.htm) |
| 2015-07-31 | 2016-02-01 | SPX bull, Fed pause, VIX low. DXY reached -4.29% before finishing +1.55%. 61/126 closes below entry, last on 2015-12-09. SPX bear by 2015-08-31. Fed hike on 2015-12-16. | Markets raised the probability of a December Fed hike as the dollar rallied and commodities weakened. [Fed · 2015-12](https://www.federalreserve.gov/monetarypolicy/fomcminutes20151216.htm) |
| 2018-05-31 | 2018-11-29 | SPX bull, Fed hiking, VIX low. DXY reached -0.84% before finishing +2.75%. 13/126 closes below entry, last on 2018-09-25. SPX bear by 2018-10-31. 2 Fed hikes from 2018-06-13 to 2018-09-26. SPX rose. | The dollar gained broadly in the summer as trade tensions hurt the renminbi and overseas equities. [Fed · 2018-08](https://www.federalreserve.gov/monetarypolicy/fomcminutes20180801.htm) |
