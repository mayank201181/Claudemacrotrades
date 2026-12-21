| Item | Grade | Holdout wins · mean net | Null rank M / S | BH survives · q | Today's state | PM read |
|---|:---:|---:|---:|---:|---|---|
| [1 · UK GDP](i01/note.md) | **B** | 6/7 · +0.317% | 100.0 / 99.7 | No · .209 | Tue 07:00 UTC, +0.7% expected | Pass on +0.8% alone. |
| [2 · DXY fade](i02/section.md) | **D** | 8/20 · −0.280% | 37.8 / 28.7 | No · 1.000 | Triggered Fri at 106.29 | Avoid the fade even with a stop. |
| [3 · Gold](i03/section.md) | **B** | 5/5 · +6.19% | 93.0 / 97.4 | **Yes · .016** | Yield filter met, Mon entry pending | Price capped January upside. |
| [4 · KOSPI](i04/section.md) | **B** | 6/6 · +15.76% | 100.0 / 100.0 | No · .154 | Sale 11 at 5,150.48 | Best rebound candidate. Leave KRW out. |
| [5 · WTI](i05/section.md) | **C** | 5/5 · +1.83% | 100.0 / 94.2 | No · .100806 | Wed EIA, Feb at USD 80.69 | The calendar alone is insufficient. |
| [6 · TAIEX](i06/section.md) | **C** | 4/5 · +5.79% | 88.9 / 96.6 | No · .328 | Fri entry passed at 38,437.38 | Avoid chasing a 4.41% run-up. |

**No A.** Korea beat other weak-trend dates but missed the multiple-test cutoff. Gold cleared that cutoff against zero, yet other December entries already did well. Sterling has a different problem. The type of revision that drove the gains bears little resemblance to a one-tenth surprise on Tuesday.

- **Decision time** · Mon 21 Dec 2026, 03:00 UTC / 11:00 SGT. [Market references](code/panels.csv) use the last completed closes available then, Fri 18 Dec unless flagged. FX is at 17:00 New York. CFTC figures are public futures positions dated 16 Dec, released on the 18th. Proposed option prices are limits, with no live premiums assumed.
- **Read across** · Each [frozen primary](rules.md) reserves the most recent 30% of completed events, rounded up. Returns include the stated round trip. M / S are percentile ranks of the mean in 1,000 weekday-and-month matched non-event draws and 1,000 shuffled-date draws. Higher favours the trade. [Counting or bounding the full placebo distributions](null_audit.csv) confirms all 12 pass/fail decisions. Alternatives can overlap the actual windows.
- **Grades** · A requires positive net holdout mean and median, both nulls at 5%, global Benjamini–Hochberg at 10% and robustness. B passes two tests or all three with a robustness failure. C remains a scan. D fails with nonpositive mean. [All 114 tests](variants.csv) include empty and underpowered cases. Five survive BH, three gold specifications and two retrospective WTI comparisons. [D07](https://github.com/mayank201181/Claudemacrotrades/pull/815) already saw the later years. This checks stability after selection. It cannot undo that selection.

[Tuesday one-screen note](i01/note.md) · [Grade calculations](grades.csv) · [Prior papers and public code](prior_research.csv) · [Rules and Git hashes](freeze.csv) · [Sources, checks and replay](README.md) · [Digest](codex_research.json)

## 1 · Sterling needs confirmation beyond the GDP headline

**Pass on a one-tenth beat.** [Tuesday’s Q3 consensus](i01/calendar.csv) and the first estimate are both +0.7% q/q. The +0.5% previous field is Q2. Look at the current account against −£20.1bn, investment against +0.4% and borrowing ex banks against £10.9bn. The release is at 15:00 Singapore. The tested FX entry is 15:30 and the exit is Wednesday 06:00 Singapore.

| Short EURGBP | Wins/n | Hit | Median | Mean | HAC t | Mean ex best | Null ranks |
|---|---:|---:|---:|---:|---:|---:|---:|
| In sample | 12/16 | 75.0% | +0.081% | +0.121% | 1.55 | +0.079% | 91.8 / 81.6 |
| **Holdout** | 6/7 | 85.7% | +0.245% | +0.317% | 2.33 | +0.208% | 100.0 / 99.7 |

| Final q/q | Short EURGBP | Long GBPUSD | UK 2y daily | Interpretation at +30 minutes |
|---|---:|---:|---:|---|
| ≥+0.9% | 2/2 · +0.750% | 2/2 · +0.285% | −3.35 bp | Consider the cross short only on broad strength. Both held beats were +0.3 pp. |
| +0.8% | 5/6 · +0.058% | 4/6 · −0.041% | −1.01 bp | Short-cross winners averaged 0.76× the one loss. |
| +0.7% | 5/11 · −0.083% | 8/11 · +0.165% | −3.29 bp | No GDP trigger. Read the external balance. |
| +0.6% | 2/4 · −0.045% | 0/4 · −0.234% | −0.01 bp | Cable weakened more consistently. |
| ≤+0.5% | 1/1 · +0.233% | 1/1 · +0.774% | +2.22 bp | One case gives no useful direction. |

These are **held wins/n and means** within each revision bucket. The [one-screen note](i01/note.md) uses medians. The daily 2y column is the prior-day to release-day yield change less 1 bp for short duration, including the initial surprise. It cannot measure the post-release window. [D07 OANDA minutes](i01/sources.csv) proxy EURGBP via EURUSD/GBPUSD and cable directly, less [1.2 pips per pair](i01/rules.md). Dukascopy quotes were unavailable.

- **Identification.** All 23 upgrades coincided with the current account. The single separate release was a downgrade. All seven held upgrades fell on quarter-end weekdays during British summer time. Four revisions in 2021–22 account for 92.6% of the gain. Only [14 of 279,936](null_audit.csv) matched draws equal or beat the pooled result, but those controls do not match quarter-end flows. The +0.1 pp subset ranks just 68.5 / 62.5. The four earlier 2007 releases contain no upgrade.
- **At risk.** [Friday](i01/state.csv) EURGBP was 0.83542 below both moving averages, GBPUSD 1.27707. BoE 2y was 4.4828% on 17 Dec, stale by one day. Leveraged funds were short 6,715 EURGBP contracts, 18th percentile. A wider deficit or weak investment would veto the GBP long and put the crowded cross short at risk.
- **B to A** needs directly quoted upgrades that keep both passes and clear BH. Winter releases away from quarter-end would improve transfer to Tuesday.

[Full UK analysis and prior work](i01/section.md) · [63 tests](i01/summary.csv) · [Events](i01/events.csv) · [Decades, week and trend](i01/robustness.csv) · [Payoffs](i01/payoff.csv)

![Four large 2021–22 revisions supplied 93% of the holdout gain on short EURGBP.](charts/i01_gdp.png)

## 2 · The dollar failed to hold the high. The fade still loses.

**No short DXY or mechanical long EURUSD.** On [16 Dec](i02/current.csv), DXY closed at 106.62. The US 2y differential to an equal-weight euro area, Japan, UK and Canada basket widened 8.07 bp. The rolling three-year fit through T−21 attributes 18.1% of the 2.965% monthly run to rates, below 25%. The lower T+2 close on Friday qualified at 106.29. DXY was 106.441 and EURUSD 1.06689 at 17:00 NY. The new trade is still open in calendar terms and unscored.

| Short DXY to +10 | Wins/n | Hit | Median | Mean | HAC t | Mean ex best | Null ranks |
|---|---:|---:|---:|---:|---:|---:|---:|
| In sample | 28/44 | 63.6% | +0.446% | +0.304% | 0.78 | +0.159% | 98.3 / 98.8 |
| **Holdout** | 8/20 | 40.0% | −0.407% | −0.280% | −0.70 | −0.410% | 37.8 / 28.7 |

| Held from T+2 | To T+10 · wins and mean | To T+20 · wins and mean | Mean win / loss at +10 / +20 |
|---|---:|---:|---:|
| Daily DXY short | 8/20 · −28.0 bp | 9/19 · −19.7 bp | 0.94× / 0.79× |
| Daily DXY short with stop | 5/20 · −23.4 bp | 5/19 · −24.5 bp | 1.75× / 1.50× |
| Six-FX replica short at 17:00 NY | 8/20 · −27.8 bp | 10/19 · −21.1 bp | 0.95× / 0.63× |
| EURUSD long at 17:00 NY | 8/20 · −24.6 bp | 9/19 · −6.2 bp | 0.98× / 0.99× |

- **The stop changes the loss profile.** A daily close above the original high, now 106.62, stopped [13/20 by +10 and 13/19 by +20](i02/risk.csv). At +10 the worst loss fell from 341 to 136 bp. The median overshoot was 23.8 bp. Five wins in 20 fell short of the 36.4% break-even at that payout. Twenty held entries span just five runs and ten disjoint windows.
- **Execution.** The direct 17:00 index has two held dates per horizon. The replica’s median absolute gap is [0.26 bp on 494 dates](i02/coverage.csv). [BIS historical fallback spreads](i02/costs.csv) deduct 7.252 bp on DXY and 4.99 bp on EURUSD. The primary lost 20.8 bp gross. The +20 EURUSD variant on FX-native dates is more sensitive, breaking even at 4.82 bp. The Canadian 2y benchmark leaves no earlier complete estimation window.
- **Squeeze risk.** Leveraged funds were short 79,224 euro contracts, below the first percentile, against a modest long 1,386 DX contracts. A euro squeeze remains plausible. A small rates contribution alone gives no evidence on its timing.
- **D to C** needs a positive net mean and median across a fresh set of runs. The losses are too noisy to justify reversing direction.

[Full dollar analysis and prior work](i02/section.md) · [20 tests](i02/summary.csv) · [Every stop](i02/events.csv) · [Decades, week and trend](i02/robustness.csv) · [Curve and execution gaps](i02/exclusions.csv)

![The DXY fade lost at both clocks. Only five runs supplied all 20 held dates.](charts/i02.png)

## 3 · Gold has a January case, with limited evidence for the timing filter

**Lean long at Monday’s close through the last January close.** The strictly prior [US real 10y](i03/current.csv) mark is fixed at 2.84%, up 23 bp in 63 observations and down 4 bp in 21. Friday’s nearby gold close of USD 3,677.90 is a reference. The entry and its 21-session z-score are still pending. Friday z was −0.12. A Monday close above roughly USD 3,931.63 would clear +1.

| Long gold | Wins/n | Hit | Median | Mean | HAC t | Mean ex best | Null ranks |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1975–99 proxy | 4/10 | 40.0% | −1.17% | +2.12% | 0.49 | −1.87% | 61.0 / 80.8 |
| In sample | 9/10 | 90.0% | +4.98% | +5.16% | 2.88 | +3.99% | 93.1 / 98.9 |
| **Holdout** | 5/5 | 100.0% | +5.68% | +6.19% | 11.95 | +5.71% | 93.0 / 97.4 |

| Gold condition | Held wins/n | Net mean | M / S p | Global q |
|---|---:|---:|---:|---:|
| Real yield up, gold z ≤ +1 | 4/4 | +6.72% | .082 / .022 | **.031** |
| Real yield up, gold z > +1 | 2/2 | +5.45% | .254 / .109 | 1.000 |
| Every December | 6/8 | +3.86% | .428 / .095 | .158 |
| Real yield flat or down | 2/4 | +1.39% | .864 / .591 | .998 |
| Real yield up, same April future | 4/4 | +5.61% | .016 / .019 | **.031** |

- **The benchmark matters.** The five direct holdouts returned +5.22% to +8.14%, unusually tight around the mean. But [24,033,240 matched sets](i03/matched_exact.csv) average +3.62%, and 8.45% match or beat the actual mean. Of 105 eligible dates, 56 share part of an actual hold. All four past 63-up / 21-down yield readings came with gold z above +1. The April contract test ends with the 2022 entry. The [cost model](i03/rules.md) deducts USD 0.4828/oz on nearby and USD 0.2414 on April or older spot. Roll gaps remain in nearby.
- **Before TIPS.** London PM gold and nominal 10y less two-month-lagged annual CPI give a negative median. Removing 1979 flips the mean negative. The [proxy](i03/proxy_audit.csv) agrees on rising versus non-rising yields in only 12/23 later years. That limits what this earlier challenge can establish.
- **Expression.** Managed money was long 106,910 contracts, 27th percentile. A rebound can force chasing. Price a 29 Jan XAU 100%/104% call spread at no more than one-third of width, risking 1.33% for up to 2.67% of spot before costs at that limit. Drop the thesis if real yields break 2.95% while nearby gold closes below USD 3,627.70.
- **B to A** needs the primary to clear the December-matched null as new years accrue, retaining the other tests.

[Full gold analysis and prior work](i03/section.md) · [Six tests](i03/summary.csv) · [Events](i03/events.csv) · [Decades, week and trend](i03/robustness.csv) · [Calendar](i03/calendar.csv)

![Five gold wins, alongside the exact distribution for alternative December dates.](charts/i03.png)

## 4 · Korea has the strongest rebound case, with substantial drawdown risk

**Prefer equity upside to a won position.** The [tenth KRX foreign sale](i04/state.csv) qualified on Thu 17 Dec at 5,153.66. Friday’s one-close-later mark was 5,150.48 on sale 11, still below the 50/200 means of 5,359.86 and 6,490.55. Both entries have passed. Another sale extends the run without creating a new tenth-sale entry. USDKRW closed at 1,342.98 at 17:00 NY.

| Long KOSPI to +60 | Wins/n | Hit | Median | Mean | HAC t | Mean ex best | Null ranks |
|---|---:|---:|---:|---:|---:|---:|---:|
| In sample | 11/14 | 78.6% | +4.08% | +2.80% | 0.73 | +0.66% | 46.6 / 57.3 |
| **Holdout** | 6/6 | 100.0% | +9.91% | +15.76% | 3.29 | +12.04% | 100.0 / 100.0 |

| From sale 10 | +20 wins · mean | +60 wins · mean | +60 median | +60 worst drawdown |
|---|---:|---:|---:|---:|
| KOSPI at signal close | 5/6 · +5.22% | 6/6 · +15.76% | +9.91% | −8.39% |
| KOSPI one close later | 4/6 · +6.91% | 6/6 · +16.93% | +9.66% | −8.14% |
| Short USDKRW at NY noon | 4/6 · +0.95% | 5/6 · +2.94% | +3.65% | −6.15% |

- **Being early hurts.** Final flows can arrive after the close. Delaying one close preserves the result. Six disjoint holdouts beat [all 2,047,032 matched sets](null_audit.csv), yet the training mean of +2.80% trailed the +2.94% simulated mean on other weak-trend dates. One training exposure overlaps the first hold. No comparable KRX-only flows before 2005 were verified.
- **Tails matter.** Three of six held equity paths drew down over 5%. The [worst full-sample drawdown](i04/path_risk.csv) reached 37.48% in 2008. The H.10 fix is missing at that crisis entry. FX won just 10/19 over +60 in the combined sample. The [round trips](i04/rules.md) are 2 bp on equity and 10.5 bp on FX, indicative proxies for futures and NDF costs. Drawdowns use gross closing marks from running peaks.
- **Positioning.** Foreign cash selling reached KRW 12.18tn over 11 days, a nominal record among these runs. At 6.72% of turnover it lagged two of six available precedents. Monthly KOSPI 200 put/call open interest was [1.02 against a 1.70 trailing median](i04/derivatives.csv). Cash sellers risk chasing a bounce, but the options data give little support for a universal short.
- **Expression.** Price a three-month 100%/110% KOSPI 200 call spread. At a one-third-width debit the maximum net payout is 2× premium. The debit limits losses in a repeat of 2008. The option and tested cash index have different underlyings. A close below the 15 Dec streak low of 5,010.04 alongside renewed heavy selling invalidates the exhaustion read.
- **B to A** needs joint BH on new, independent episodes while retaining both passes and robustness.

[Full Korea analysis and prior work](i04/section.md) · [12 tests including sale 11](i04/summary.csv) · [Event paths](i04/events.csv) · [Decades, week and trend](i04/robustness.csv)

![KOSPI returns, maximum drawdowns and short USDKRW outcomes over six holdouts.](charts/i04_korea.png)

## 5 · The oil calendar does too much work

**Pass on the mechanical long.** [EIA’s next report](i05/section.md) is due Wed 23 Dec at the regular 10:30 NY / 23:30 Singapore slot, subject to holiday changes. The rule buys Tuesday’s close and sells Wednesday’s close. Use February as the reference. [Friday](i05/current.csv) January was USD 81.25 into Monday expiry, February 80.69 and March 79.91. February already rallied 5.41% over five sessions, with Feb–Mar at +0.78. No verified 23 Dec survey was available at the cut.

| Long nearby WTI | Wins/n | Hit | Median | Mean | HAC t | Mean ex best | Null ranks |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2002–10 proxy | 6/8 | 75.0% | +0.83% | −0.44% | −0.30 | −0.94% | 3.4 / 31.0 |
| In sample | 7/9 | 77.8% | +1.05% | +0.97% | 1.77 | +0.63% | 27.3 / 93.1 |
| **Holdout** | 5/5 | 100.0% | +2.27% | +1.83% | 4.41 | +1.57% | 100.0 / 94.2 |

| 2020–24 comparison | Wins/n | Mean | Volume / prior median | What it identifies |
|---|---:|---:|---:|---|
| 18–24 Dec EIA | 5/5 | +1.83% | 0.73× | All five traded thinly. |
| Other EIA dates | 139/254 | +0.22% | 1.06× | Same years, 250 complete volume histories. |
| Same week without EIA | 10/19 | +0.21% | 0.76× | Similarly thin with smaller gains. |
| Excess over same-year EIA | 5/5 | +1.57% | — | q = .0876, uses other dates including later releases. |
| Excess within volume bucket | 5/5 | +1.71% | — | q = .0931, uses realized volume. |

- **Thin trading alone looks insufficient.** The [volume comparison](i05/comparisons.csv) leaves a large difference, but volume reacts to the news and the roll. Both BH survivors are retrospective. The [three matched Wednesdays](i05/matched_dates.csv) all lost money. With replacement they produce just 21 distinct means. The shuffled p of .059 stays above 5% even [without simulation noise](null_audit.csv), around .061. Reassigning the target among [same-year EIA releases](i05/within_eia.csv) gives p = .081, confirmed across [all 372,754,512 assignments](code/i05/check.py). The primary q of .100806 misses 10%.
- **Earlier history cuts against it.** Of 21 requested years, eight 2002–10 EIA bulletin proxies are priced, including −9.37% in 2008. The [1990–2001 issue dates and 2005 front mark](i05/presample_bounds.csv) are missing. Allowing one report on any traded day in each undocumented week gives −2.10% to +0.93% across the 20 priceable years. Before Feb 1994 a 17:00 NY release could follow settlement. The full-period mean is unidentified.
- **Risk.** [USD 0.024/bbl round trip](i05/rules.md) includes spread only. Same-maturity returns still average +1.89% on four held dates. Managed money was net −645, sixth percentile but nearly flat outright. A surprise draw could force buying. Only with a separate inventory view versus a dated survey would I price a February call spread, debit capped at one-third of width. Exit by the report close. A build versus expectations plus flattening Feb–Mar kills the long.
- **C to B** needs the primary to pass BH or both placebo tests on further observations with the positive holdout intact.

[Full oil analysis and prior work](i05/section.md) · [Seven tests](i05/summary.csv) · [Events](i05/events.csv) · [Decades, week and trend](i05/robustness.csv) · [Earlier calendar search](i05/calendar_search.csv)

![WTI rose on the five held reports, but neither shuffled dates nor other same-year reports clear the threshold.](charts/i05.png)

## 6 · Taiwan has already rallied into the entry

**Leave fresh January delta alone.** The entry was [38,437.38 on Fri 18 Dec, 13:30 Taipei](i06/current.csv), the last close before 21 Dec. The five-session move of +4.41% exceeded the largest 2011–25 run-up of +1.74%. The index remained below both moving averages. January TX was 38,561 at the cash cut, a 32 bp premium that includes carry.

| Long TAIEX to +20 | Wins/n | Hit | Median | Mean | HAC t | Mean ex best | Null ranks |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1990–2010 | 16/21 | 76.2% | +3.93% | +3.91% | 2.20 | +3.16% | 73.7 / 97.0 |
| In sample | 9/10 | 90.0% | +2.32% | +2.92% | 2.20 | +2.19% | 78.1 / 96.9 |
| **Holdout** | 4/5 | 80.0% | +3.99% | +5.79% | 2.01 | +3.57% | 88.9 / 96.6 |

| Calendar or state | To year-end · wins and mean | To +20 · wins and mean |
|---|---:|---:|
| 1990–2010 | 16/21 · +2.87% | 16/21 · +3.91% |
| 2021–25 holdout | 4/5 · +2.27% | 4/5 · +5.79% |
| 2011–25, positive prior week | 5/5 · +1.29% | 3/5 · +0.26% |
| 2011–25, flat or down week | 9/10 · +2.43% | 10/10 · +5.69% |
| 2018–25, US chip action in window | 2/2 · +2.83% | 4/4 · +9.20% |
| 2018–25, no recorded action | 5/6 · +1.63% | 3/4 · +1.28% |

- **The clock matters.** All four +20 chip windows followed negative weeks. One included easing. The split is known only after entry and coverage before 2018 is unknown. [Friday’s first report](i06/chip_clocks.csv) came at 12:42 ET, already Saturday in Taipei. It could not have informed Friday’s cash entry.
- **Risk and crowd.** After an up week the main sample’s +20 winners averaged +3.04% versus −3.90% for losers, 0.78×. The 1990–2010 test showed little such separation. At [5.2 points per round trip](i06/rules.md), the shorter holdout missed both nulls at 91.6 / 90.0. A squeeze remains the cost of waiting. Foreign and mainland accounts were short 104,631 TX contracts, eighth-largest net short in 233 readings, while foreign cash buying reached NT$27.14bn in five days. Hedging could explain part of the divergence.
- **Expression.** Trim existing longs into year-end. A close below Friday’s cash mark or a surprise restriction impairing foundry shipments removes the residual bullish bias.
- **C to B** needs both nulls or BH on additional fixed entries that retain a positive mean and median. The ex-post policy split cannot qualify them.

[Full Taiwan analysis and prior work](i06/section.md) · [Six tests](i06/summary.csv) · [Events](i06/events.csv) · [Decades, week and trend](i06/robustness.csv) · [Calendar differences](i06/calendar_differences.csv)

![TAIEX annual returns since 1990. No chip-action window followed a rally like this one.](charts/i06.png)

### Sources wanted

The linked logs include the unsuccessful requests. Only dated releases enter the tests. Positioning describes the current setup and plays no role in entry selection.

- [UK](i01/source_checks.csv) and [dollar](i02/unavailable.csv) · Dukascopy returned 503 and 429. Direct FX bid/offers, matched intraday gilts, earlier release clocks, a longer 17:00 DXY series and real-time curve vintages remain missing.
- [Gold](i03/section.md) and [Korea](i04/extension_search.csv) · Earlier direct real yields, common fixed-contract gold marks, earlier KRX-only daily flows, release times and current executable spreads.
- [Oil](i05/prior_sources.csv) and [Taiwan](i06/search.csv) · Earlier WPSR dates and clocks, missing settlement and named-contract refreshes, dated survey forecasts, full chip-action history and primary listing text. The appendices record the unavailable literature searches and archives.
