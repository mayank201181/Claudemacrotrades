# KOSPI · B retained · hold small, avoid chasing

**Keep upside risk limited to premium. Pass on fresh risk at modeled prices.** Six held episodes all gained at 60 sessions, even with next-close entry. The slowing filter still bought ahead of the 2008 crash. On 16 December, the prior close was 22.48% below its 200-day mean and RV20 was 58.75%. No held signal combined that depth and volatility.

## Monday 21 December

- **Live holding window.** The [Seoul close](state.csv) was **5,290.34** at 15:30:40 local, +2.72% on the day and +2.65% since Thursday’s 5,153.66 trigger. Two of 60 sessions have elapsed. The close remains below the updated 50/200 means of 5,337.98 and 6,485.78. The [07:05 UTC KRX-only update](latest.csv) shows a twelfth sale of KRW 426.83bn, up from Friday’s 267.51bn. From 4 December, foreigners have sold KRW 12.61tn, 6.44% of turnover. The last two sales combined were KRW 0.694tn. This extends the episode without a fresh trigger. A purchase or flat day would reset the count.
- **At the trigger.** The 16 December close of 5,039.69 was below 5,422.37 and 6,500.99. The first ten sales totaled KRW 11.92tn, or 7.27% of turnover. Only one of eight comparable episodes exceeded that share. Sales eased from KRW 3.766tn on days 7–8 to 1.357tn on days 9–10. [First post-close snapshots](publication.csv) confirm the first eleven signs. All eleven amounts changed later, so treat Monday’s number as provisional. **Discretionary veto** on a close below the 15 December low of 5,010.04 alongside renewed two-session selling above KRW 1.36tn. The backtest has no stop.
- **Crowd.** [Friday’s KOSPI 200](positioning.csv) put/call ratios were 0.41 by volume and 1.02 by open interest, versus prior 252-session medians of 1.07 and 1.70. Cash sellers risk chasing a rally. Call activity could already reflect upside demand. Those ratios do not identify buyer direction, dealer gamma or consensus. [Research](../literature/section.md) finds persistent foreign cash trading in Korea and opposite persistence in futures.
- **Price.** Friday’s VKOSPI 44.17 was below its trailing 252-session median of 53.79 and broad-index realized vol of 55.60. A fresh 60-session 100/110 call spread costs [3.71% of spot in the model](option_marks.csv), or **3.81%** with 10 bp included. That exceeds 18/20 historical costs on either entry clock. Breakeven 5,491.80. Maximum net gain 6.19%, or 1.63× risk. That misses D07b’s illustrative one-third-width debit even before costs. For 2× maximum upside, pay at most 3.33% all-in. Cap this at a quarter of normal premium risk. For scale, a 10 bp NAV loss budget at the limit buys 3% of NAV in spot notional. These are indicative broad-index economics. A KOSPI 200 quote still needs skew, basis and strike checks.

## The 60-session evidence

Count the tenth consecutive KRX foreign cash sale once. Require the prior close at or below its 50- and 200-session averages. The collector omits same-day totals until 15:40 Seoul. Use next-close entry for execution. Returns are net of 2 bp.

| Trigger and entry | Main hits · mean | Training mean | Held hits · mean | Held median | HAC t | Matched / shuffled p |
|---|---:|---:|---:|---:|---:|---:|
| Signal close | 17/20 · +6.68% | +2.80% | 6/6 · +15.76% | +9.91% | 3.29 | .001 / .001 |
| Next close | 18/20 · +8.11% | +4.33% | 6/6 · +16.93% | +9.66% | 2.51 | .001 / .002 |
| Slowing, signal close | 7/9 · +7.31% | −0.39% | 3/3 · +22.70% | +26.47% | 2.82 | .001 / .001 |
| Slowing, next close | 8/9 · +8.95% | +0.56% | 3/3 · +25.72% | +25.50% | 2.12 | .001 / .001 |

- **Selection can explain it.** [D07’s full-history score](../selection/section.md) fell below every one of 1,000 best-of-scan null scores. Upper-tail p was 1.000 across the scan and .837 within the Korean topic. The six held windows are disjoint, though January 2016 overlaps training and D07 had seen all six. Training returned 2.80% against [matched dates](primary.csv) at 2.94%. Held returns and both nulls sustain B. [Global BH](../grades.csv) q = .365. Independent delayed wins and a multiplicity pass would raise conviction. Fresh losses in liquidation episodes would cut it.
- **Every [neighbor](neighborhood.csv.gz) stayed positive**, even after dropping its best case. The 161 rules share 48 sets of entry/exit dates and nine sets of selling runs. Runs starting in July 2019, March 2020 and September 2023 recur in every row. Removing both March 2020 and April 2025 leaves four primary holds averaging +8.43%. The two cases in the separate [2000–04 KRX archive](krx_coverage.csv), 29 July 2002 and 11 May 2004, lost 6.50% and 7.81%.
- **Slowing adds little protection.** The [advance rule](freeze.md) requires less selling on days 9–10 than days 7–8. Four of the [original six holds](slowing.md) qualify. At the next close, the screen lifts the held mean by 4.81 percentage points and cuts the training mean by 5.62. Splitting the nine qualifying events afresh moves January 2016 into training. At this signal, [prior volatility and trend gaps](stress.md) fell outside the matched ranges.

![Next-close net cash returns across checkpoint ages and holding periods](../charts/korea_grid.png)

## Losses and recovery

[Median adverse excursion](path_risk.csv) was 4.31% at closes. Nine of 20 lost at least 5%, two at least 10%. Of 16 underwater, 14 regained entry by +60 in a median three sessions from the low. The June and September 2008 trades took 393 and 134 sessions from their in-window lows. September’s trade fell **33.63% from entry** by the 24 October close and **37.48% from the September peak**. The intraday loss reached 36.92% on 27 October. The delayed trade lost 33.29% from entry at its worst close.

![KOSPI path and sessions to recover entry from the worst close](../charts/korea_path.png)

| 100/110 target | Main hits | Median cost | Mean net / spot | Held hits | Held mean / median |
|---|---:|---:|---:|---:|---:|
| 60-session cash model, signal | 13/20 | 3.14% | +2.75% | 6/6 | +5.61% / +5.85% |
| 60-session cash model, next | 13/20 | 3.27% | +2.67% | 6/6 | +5.00% / +6.33% |
| Listed KOSPI 200 front, signal | 9/18 | 1.91% | +0.68% | 4/6 | +1.96% / +1.52% |
| Listed KOSPI 200 front, next | 11/19 | 2.12% | +1.27% | 3/6 | +1.27% / +0.24% |

[Models](option_summary.csv) use prior VKOSPI from 2010, earlier traded ATM call IV where comparable, otherwise 1.20 × 20-session realized vol, flat vol and zero carry. The 2002 and 2004 modeled spreads both lost their full debit. [Listed legs](option_events.csv.gz) use nearest in-range strikes and expiry cash. Next-close entries had a median 14 sessions left across 19 completed spreads, 13 in the held six. Seven short legs closed at 0.01 across both timings. Exclusions include the 13 March 2008 same-day expiry and the March 2014 upper target outside the listed range. Stale marks, asynchronous closes and the different underlying limit comparisons.

## Transfer through 18 December

| Cash market and flows | Main hits · mean | Held hits · mean | Next close held | Read |
|---|---:|---:|---:|---|
| TAIEX · TWSE from April 2004 | 10/16 · +3.96% | 3/5 · +6.69% | 3/5 · +5.39% | Without March 2020 the signal-close held mean falls to +0.22%. |
| Nifty · NSDL from 2003 | 16/21 · +8.47% | 6/7 · +5.41% | 5/7 · +4.77% | Four disjoint holds, shuffled p .409 and one missing match cell. |
| Nifty · exchange route, Dec 2009–Feb 2026 | 13/20 · +4.75% | 5/6 · +6.50% | 5/6 · +5.94% | Three disjoint holds. |
| SET · 110 usable reports from July 2026 | — | — | — | 5 October reached ten. Prior close 1,571.62 exceeded MA200 of 1,487.03. |
| JCI · 66 IDX reports from July 2026 | — | — | — | 1 October qualified, only 56 subsequent closes by 18 December. |
| JCI · estimate since 2020 | 9/13 · +4.91% | 3/4 · +6.26% | 3/4 · +7.77% | Two disjoint holds. Regular VWAP × net foreign shares matches 61/66 reported signs. |

[Peer controls](transfer_nulls.csv.gz) compare the same weak-trend opportunity set. India uses the [NSDL reporting date](india.md), which can lag the trades. Missing reports interrupt streaks. The 9 October Nifty and 27 November TAIEX signals were still open. Several gains share a single crisis.

## Sources wanted

[Reproduction](README.md) · [Sources](sources.csv) · [Exploration](search.csv.gz) · [All variants](variants.csv.gz)

Direct KRX, Naver, ECOS, NSDL, SET, IDX and Bank Indonesia hosts were outside the allowlist. Earlier KRX detail, full daily SET and IDX values and contemporaneous three-month KOSPI 200 quotes remain gaps. A supplemental 21 May 2012 TWSE request hit HTTP 403 after the completed [checks](twse_checks.csv.gz). Supplemental Thai GitHub searches returned 403, one Korean volatility repository inventory returned 503 and Yahoo SET history returned no bars.
