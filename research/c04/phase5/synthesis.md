# Risk assets through 29 Jan 2027

**My lean is a stabilisation attempt over the next few weeks. A durable rebound through January has much weaker support.** The broad chart comparisons are more optimistic than the episodes that match the size of both losses. I give the latter more weight.

- **Start with the size of the move.** Through the 14 Dec 2026 close, SPX changed −3.29% in five sessions and −7.63% in 20. It stood −10.67% from its 252-session high. Of 72 earlier declines matching both the five- and 20-session losses, in raw percentages and in volatility units, 42 finished flat or higher after 31 sessions. The overall median was +1.66%. The median low before then was −4.70%.
- **Give recent history its own weight.** From the first VIX observation on 02 Jan 1990, 12 of 24 finished flat or higher. The median was +0.15%. 9 had smaller losses and 3 had severe losses. The VIX history defines the split, so the date is independent of the forward return.
- **What would change the view.** A failure to recover the five-session mean by 21 Dec 2026, new closing lows and a widening paper–bill gap would make the loss paths more relevant. A durable recovery would be easier to credit if dollar pressure also eased. [First-week comparisons](early.md).

Public snapshot at 14 Dec 2026, 23:53 UTC. No backtest or forecast probabilities. [Offline phone edition](brief.html) · [All dated scenarios](scenarios.html) · [Monthly evidence](monthly_evidence.md) · [Desk indicators](desk_balance.md) · [Cross-market atlas](companions.md)

**Through 31 Dec 2026 vs January itself.** On [actual calendar anniversaries](seasonal.html#SPX_both_2021_2013) with both trailing declines, 17/23 rose to the first month-end (median +1.37%). In January alone 10/23 rose (median −1.00%). The full span gave 14/23 and +0.41%. Both raw loss sizes were matched on 2 anniversaries. The first and second periods can differ. [Seasonal detail](seasonal.md).

## Three ways the path could develop

Medians in percent from the comparison close. The last column is the median lowest close relative to the start. These are separate point-in-time medians. No one line has to follow them.

|SPX outcome|n|+1|+5|+10|31 Dec|+20|+31|Low|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|[Stabilise or rebound](cases/Rebound.png)|42|+0.93%|+1.98%|+2.31%|+2.97%|+4.34%|+5.49%|−1.29%|
|[Keep falling](cases/Continue.png)|15|+0.21%|+0.01%|+0.02%|+0.10%|−1.89%|−2.30%|−6.49%|
|[Much worse](cases/Worse.png)|15|−0.82%|−2.80%|−6.87%|−7.29%|−13.11%|−16.49%|−20.47%|

“Much worse” means down at least one horizon SD at the end, scaled using each episode’s preceding 60 daily changes. Today that distance is **7.44%**. A fixed 5% loss instead puts 15 of 72 in the severe group. Along the way 28 crossed the local threshold and 4 of those finished flat or higher. Flat endings count with rebounds. The historical counts are neither odds nor performance estimates.

- **Stabilise or rebound.** The closest 20-session lead in this group ended [24 Sep 2002](case_paths.html#Rebound-1) and subsequently moved +12.75%. The group’s middle half finished between +2.54% and +9.54%. The median low came at session 2. 31 of 42 were higher after a week.
- **Keep falling.** The closest 20-session lead in this group ended [27 Aug 1998](case_paths.html#Continue-1) and subsequently moved −4.30%. The group’s middle half finished between −3.81% and −1.73%. The median low came at session 26. 8 of 15 were higher after a week.
- **Much worse.** The closest 20-session lead in this group ended [24 Jun 2002](case_paths.html#Worse-1) and subsequently moved −11.68%. The group’s middle half finished between −19.96% and −12.26%. The median low came at session 26. 4 of 15 were higher after a week.

**Why the denominator matters.** The first two sets start from selected historical charts, states and clocks. The loss screens start from every qualifying daily SPX close and take the first date at least 60 sessions after the last retained date. The dual screen applies all four cutoffs before spacing. Each row is separate.

|Comparison|n|Flat/up|Down|Worse|Median +5|Median +31|Median low|
|---|---:|---:|---:|---:|---:|---:|---:|
|[Five reference lenses](scenarios.html#CORE-1)|22|16|5|1|+0.32%|+1.65%|−2.22%|
|[Wider selection](scenarios.html#EXTENDED-1)|75|53|16|6|+0.65%|+1.87%|−1.62%|
|[Wider · both signs down](scenarios.html#EXTENDED_WEAK-1)|37|27|7|3|+1.42%|+3.23%|−0.89%|
|[Raw losses](scenarios.html#DROP-1)|80|42|23|15|+1.45%|+0.61%|−4.49%|
|[Volatility-scaled losses](scenarios.html#SHOCK-1)|156|95|31|30|+0.36%|+2.51%|−2.70%|
|[Both loss thresholds](scenarios.html#BOTH-1)|72|42|15|15|+1.48%|+1.66%|−4.70%|
|Both from 02 Jan 1990|24|12|9|3|+1.10%|+0.15%|−5.25%|
|Both · last 20 years|16|8|6|2|+1.81%|+0.15%|−4.42%|

Of 22 reference dates, 1 satisfied both the raw and volatility-adjusted loss requirements. The 31 Dec column applies 12 historical sessions. The 31-session endpoint corresponds to 29 Jan 2027. [All family counts, calendar sensitivity, exclusions and dated charts](daily_evidence.md).

![The first five by distance](cases/All.png)

The chart orders the last 20 sessions within this sample by volatility-adjusted distance. Colours identify past dates. [Every path in distance order](case_paths.html#All-1) · [Line numbers and outcomes](case_dates.csv).

## Two paths from 2002

I chose [24 Jun 2002](case_paths.html#All-1) and [24 Sep 2002](case_paths.html#All-1) from the first five by distance because they came from the same year and finished at opposite extremes. The first table uses the [diagnostic publication rules](diagnostics.md), including revised monthly credit data. The second shows what changed over the next five sessions.

![Current SPX and two earlier paths with the same match year](two_dates.png)

The overlay gives 60 sessions of context in percent. The ranking above uses the last 20 in volatility units. In the [downloaded cross-market book](companions.html), tap **Compare two dates** to see this pair in the other markets, change either date or hide the continuation. Each legend retains the actual local dates.

|At the match|Today|24 Jun 2002|24 Sep 2002|
|---|---:|---:|---:|
|SPX · 20 sessions (%)|−7.63|−8.41|−13.57|
|VIX (vol)|24.61|26.98|40.52|
|US 2s10s (bp)|14.00|194.00|176.00|
|DXY · 21 days (%)|2.66|−4.07|−0.42|
|GZ corporate spread · change in 3m (bp)|20.55|−22.35|123.35|

|Next five sessions|24 Jun 2002|24 Sep 2002|
|---|---:|---:|
|SPX|[−2.42%](diagnostic_paths.html#spx-Worse-2)|[+3.49%](diagnostic_paths.html#spx-Rebound-14)|
|VIX|[+0.13 pts](diagnostic_paths.html#vix-Worse-2)|[−6.40 pts](diagnostic_paths.html#vix-Rebound-14)|
|SOX relative to SPX|[−4.73%](diagnostic_paths.html#sox-Worse-2)|[+0.79%](diagnostic_paths.html#sox-Rebound-14)|
|DXY|[−1.57%](diagnostic_paths.html#usd-Worse-2)|[−0.42%](diagnostic_paths.html#usd-Rebound-14)|

By session 31, SPX was −11.68% and +12.75% respectively. The path that rebounded still closed 5.19% below its match at one point.

## What would change the reading

1. **Does the bounce hold?** The first close was higher in 31/42 rebounds and 14/30 negative endings. By 21 Dec 2026, look for a close above the running five-session mean. That happened in 30/42 rebounds versus 11/30 losses. From session five onward, median change **above vs otherwise** was +1.77% (41) vs −0.03% (31). Repeated closes below it and a fresh low would shift the balance toward a continuing decline.
2. **Does funding ease?** Where the AA financial paper–bill gap narrowed by the fifth close, the rest of the SPX move versus a flat or wider gap was +3.32% (8) vs −2.31% (15). The wider date set gives +2.73% (21) vs +2.12% (27). The gap also moves with bill scarcity. I would give greater weight to simultaneous cash-credit deterioration, a rising front end of the volatility curve and new equity lows.
3. **Does dollar pressure lift?** DXY lower with AUDJPY higher by day five coincided with remaining changes of +4.53% (3) vs −2.73% (13). The first count is small. A lone change in yields is ambiguous. The Treasury response in severe losses depends on the comparison set.

**A check against circular reasoning.** Even the five-day mean can repeat what SPX has just done. Keeping only positive first weeks gives +1.91% (38) vs −3.78% (5) for the original comparison and +2.12% (43) vs +2.58% (7) for the wider one. The ordering can reverse. [All first observations and denominators](early.md).

## The public desk cross-check

- **Tape.** SPX is Down M0 on the A58 reconstruction. 0 of nine equity indexes are above SMA5. Among the 41 matching technical states in this sample, 22 ended flat or higher, 12 lower and 7 much lower. The public TL1 momentum turns are [separate](desk_state.md).
- **Crowd and currency.** Weekly leveraged net positions were SPX p96.1 on 2026-12-08, NDX p94.8 on 2026-12-08. High historical ranks weaken a crowded-short reading. Basis trades and hedges are included. DXY moved +2.66% over its own 21 sessions to 2026-12-14. Over 21 shared observations to 2026-12-14, the dollar residual against earlier US two-year sensitivity was +3.02 pp.
- **Stress.** VIX less VIX3M was −0.45 points on 2026-12-14. The three-month change in the excess bond premium was +15.2 bp on 2026-11-30. SOFR less IORB was −2.0 bp on 2026-12-11. Separate a wider corporate risk premium from a breakdown in overnight funding.
- **Current resemblance.** Only the rebound group’s middle half contained today’s readings for 20-day HYG/LQD and foreign US equity transactions. Only the loss group’s middle half contained today’s readings for the dollar’s 21-session move, realised vol rank, the excess premium change, weekly Japan equity flows, the earlier CPI vintage and SPX–NDX correlation. These comparisons share dates and cannot be added up. [See flows, country releases, seasonals, correlations, positioning, drivers and funding with sample counts](desk_balance.md).

**Overnight premise.** For the 2026-12-14 New York overnight window the aligned change was −0.10% in ES, −0.29% in GBPUSD and −0.28% in EURUSD. This did not meet the joint threshold. [Contract roll, US hours and all near misses](../phase1/divergence_now.md).

## Where the families split

- **Path.** The volatility-adjusted 120-session SPX comparison gives +7.44% after 20 sessions. Pure shape gives −4.58%. The respective medians are positive at 21/21 and 0/21 nearby lengths from 110 to 130. The SPX leg of the basket gives −0.31% over 20 common observations. Adjacent windows recycle dates. [All lengths](tenor_context.md).

Historical SPX changes over **US sessions** below, regardless of which market selected the date. The three counts are **flat or up / down / much worse**. No row is a new independent vote.

|What picked the dates|Counts|+5|+20|+31|
|---|---:|---:|---:|---:|
|[SPX · 60](scenarios.html#SPX60-1)|2 / 3 / 0|+3.80%|−1.03%|−2.55%|
|[SPX · 120](scenarios.html#SPX120-1)|3 / 2 / 0|+2.33%|+7.44%|+6.15%|
|[SPX · 120, shape](scenarios.html#SHAPE-1)|1 / 2 / 2|+0.28%|−4.58%|−4.31%|
|[SPX · since turn](scenarios.html#SPXTURN-1)|1 / 2 / 2|−0.08%|−1.93%|−3.21%|
|[SPX · 120, time warp](scenarios.html#DTW-1)|3 / 2 / 0|−0.64%|+7.44%|+6.15%|
|[Six markets](scenarios.html#BASKET120-1)|3 / 1 / 1|+0.35%|−0.31%|+1.79%|
|[Nasdaq 100](scenarios.html#NDX120-1)|3 / 1 / 1|−0.32%|+3.83%|+0.65%|
|[Semiconductors](scenarios.html#SOX120-1)|1 / 2 / 2|−0.32%|−5.97%|−5.24%|
|[Dow · 120](scenarios.html#DOW120-1)|2 / 2 / 0|−0.47%|−3.05%|−0.57%|
|[Full macro state](scenarios.html#FULL-1)|3 / 1 / 1|+0.43%|+0.96%|+0.58%|
|[Release-based macro](scenarios.html#RELEASE-1)|3 / 1 / 1|+1.09%|+1.56%|+3.45%|
|[Fed · first hike](scenarios.html#FED_HIKE-1)|7 / 1 / 0|+0.20%|+1.20%|+4.34%|
|[ECB · first hike](scenarios.html#ECB_HIKE-1)|2 / 3 / 1|−1.16%|+0.91%|−0.63%|
|[Capex milestones](scenarios.html#BOOM-1)|0 / 3 / 1|−1.21%|−2.67%|−4.14%|
|[Capex price matches](scenarios.html#BOOMPATH-1)|3 / 1 / 0|−0.66%|−1.18%|+1.74%|
|[Repeat inaugural address](scenarios.html#RETURN-1)|8 / 1 / 0|+0.64%|+4.61%|+3.90%|
|[Tariff increases](scenarios.html#TARIFF-1)|4 / 1 / 0|−1.24%|+0.67%|+0.55%|

- **Very long prices.** From the 12-month matches the median three-month change was +5.09% in Shiller prices, −2.47% in real prices and +1.10% in the Dow. Inflation adjustment changes the dates selected. [Pre-SPX and annual comparisons](monthly_evidence.md) stay on their own clocks.
- **Macro.** The first two full-state matches, [31 Oct 2023](../phase3/macro_paths.html#FULL-SPX) and [28 Sep 2018](../phase3/macro_paths.html#FULL-SPX), gave +15.54% and −13.97% over three months on SPX. CAPE and earnings growth account for 81% of the first match’s squared distance. The full state uses revised monthly valuation and earnings histories. [How those two states differ](../phase3/macro_contrast.md).
- **Sensitivity to dates.** The first-edition panel [RELEASE](../phase3/macro_state.md) shares 2/5 months with FULL and ranks 2018-09 first. The same dates recur after removing valuation and earnings and adding corporate spreads. The six-month inflation change is −0.57 pp through 2026-11 in FULL and +0.48 pp through 2026-09 in RELEASE. The available months and variables both change.
  The current US real yield and CAPE both exceed every counterpart in the FULL matches. Treat the closest state as an incomplete resemblance.
- **Investment.** The four buyers’ cash purchases rose from 61.4% to 90.9% of operating cash in the year to 2026-09-30. SBC reached 91.8% for fiscal 2000. That full-year ratio is retrospective and played no role in dating either historical comparison. The buyers still grew operating cash +26.10%. Their total purchases include non-AI spending. For telecoms, the published milestone [31 Mar 2000](../phase4/boom_paths.html#US_TELECOM-NDX-1) and the nearest price month [31 Oct 2000](../phase4/boom_stage.html#US_TELECOM) gave three-month NDX changes of −14.42% and −21.00%. These dates share the same boom. [Cash-flow overlays](../phase4/capex_charts.md).
- **Two clocks for the same booms.** Both rows use the same 4 booms with modern SPX paths out of 7 local equity windows. The dates move from the first close after a milestone to a price-matched month-end. 1 of 4 milestones and 1 of 4 price dates had declines at both lengths. The respective numbers matching the size in volatility units were 0 and 0. These comparisons describe investment timing. They offer little direct evidence on how a loss of today’s size resolves.
- **Event clocks.** The Fed and ECB rows count the original instrument changes. Read the [restart and corridor sensitivity](../phase4/event_cautions.md) before attributing the moves to policy. Repeat inaugural addresses include consecutive terms. Only [1 interrupted return](../phase4/event_paths.html#US-inauguration-return-interrupted_days-USH_DOW_D-1) has a railway-era Dow comparison. The 5 tariff matches include 3 non-overlapping 60-session continuations. On the 31-session SPX clock, 4 of 5 fit without overlap. Treat the political comparisons as narrative.

## If SPX follows one of these paths

Median moves to the same US horizon, measured from local closes. Parentheses give the available observations. Each link opens that market’s dated comparisons. The equity outcome defines the row groups after the fact. Check the counts before applying the severe US path to a newer market.

|Market|Flat or up|Down|Much worse|
|---|---:|---:|---:|
|NDX|[+7.69% (12)](companions_index.html#BOTH/Rebound/NDX/final)|[−3.94% (9)](companions_index.html#BOTH/Continue/NDX/final)|[−15.59% (4)](companions_index.html#BOTH/Worse/NDX/final)|
|SOX|[+7.89% (12)](companions_index.html#BOTH/Rebound/SOX/final)|[−3.28% (8)](companions_index.html#BOTH/Continue/SOX/final)|[−22.17% (3)](companions_index.html#BOTH/Worse/SOX/final)|
|BKX|[+6.70% (12)](companions_index.html#BOTH/Rebound/BKX/final)|[−3.07% (8)](companions_index.html#BOTH/Continue/BKX/final)|[−12.45% (3)](companions_index.html#BOTH/Worse/BKX/final)|
|N225|[+1.73% (28)](companions_index.html#BOTH/Rebound/N225/final)|[−4.54% (12)](companions_index.html#BOTH/Continue/N225/final)|[−8.90% (7)](companions_index.html#BOTH/Worse/N225/final)|
|KOSPI|[+1.25% (12)](companions_index.html#BOTH/Rebound/KOSPI/final)|[−1.54% (8)](companions_index.html#BOTH/Continue/KOSPI/final)|[−11.53% (3)](companions_index.html#BOTH/Worse/KOSPI/final)|
|TAIEX|[+4.85% (12)](companions_index.html#BOTH/Rebound/TAIEX/final)|[−1.33% (8)](companions_index.html#BOTH/Continue/TAIEX/final)|[−12.33% (3)](companions_index.html#BOTH/Worse/TAIEX/final)|
|HSI|[+5.47% (12)](companions_index.html#BOTH/Rebound/HSI/final)|[−4.96% (9)](companions_index.html#BOTH/Continue/HSI/final)|[−21.47% (3)](companions_index.html#BOTH/Worse/HSI/final)|
|DXY|[+0.95% (18)](companions_index.html#BOTH/Rebound/DXY/final)|[+0.90% (11)](companions_index.html#BOTH/Continue/DXY/final)|[+0.63% (5)](companions_index.html#BOTH/Worse/DXY/final)|
|AUDJPY|[+3.08% (8)](companions_index.html#BOTH/Rebound/AUDJPY/final)|[+2.31% (6)](companions_index.html#BOTH/Continue/AUDJPY/final)|[−13.98% (2)](companions_index.html#BOTH/Worse/AUDJPY/final)|
|EURUSD|[+0.84% (8)](companions_index.html#BOTH/Rebound/EURUSD/final)|[−0.26% (6)](companions_index.html#BOTH/Continue/EURUSD/final)|[−7.02% (2)](companions_index.html#BOTH/Worse/EURUSD/final)|
|US10Y|[−4.0 bp (22)](companions_index.html#BOTH/Rebound/US10Y/final)|[−15.5 bp (12)](companions_index.html#BOTH/Continue/US10Y/final)|[−11.0 bp (7)](companions_index.html#BOTH/Worse/US10Y/final)|
|VIX|[−8.18 pts (12)](companions_index.html#BOTH/Rebound/VIX/final)|[−0.93 pts (9)](companions_index.html#BOTH/Continue/VIX/final)|[+11.75 pts (3)](companions_index.html#BOTH/Worse/VIX/final)|
|HYG / LQD|[−0.00% (8)](companions_index.html#BOTH/Rebound/HYG_LQD/final)|[+0.95% (6)](companions_index.html#BOTH/Continue/HYG_LQD/final)|[−11.11% (2)](companions_index.html#BOTH/Worse/HYG_LQD/final)|
|BRENT|[−0.74% (8)](companions_index.html#BOTH/Rebound/BRENT/final)|[+1.63% (6)](companions_index.html#BOTH/Continue/BRENT/final)|[−39.95% (2)](companions_index.html#BOTH/Worse/BRENT/final)|
|Gold|[+1.76% (11)](companions_index.html#BOTH/Rebound/GOLD_FUT/final)|[+0.59% (7)](companions_index.html#BOTH/Continue/GOLD_FUT/final)|[−3.08% (3)](companions_index.html#BOTH/Worse/GOLD_FUT/final)|

HYG/LQD is a price ratio affected by duration and distributions. A positive yield move means a higher rate. The [cross-market report](companions.md) also shows how much the Treasury comparison changes with the episode set.

## Scope

The directional judgment concerns the current comparison only. This exercise does not measure selection skill. Markets have changed, company cases include hindsight, and economic data can be revised. Session counts refer to observed closes. Missing or late inputs reduce the evidence. The [methods and source limits](../study.md) identify the remaining gaps.
