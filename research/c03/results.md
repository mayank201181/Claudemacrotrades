1. **UK inflation matters more than pay for gilt risk.** The two-year gilt response per 0.1pp of headline CPI surprise rose from +2.20bp to +3.47bp across the last two three-year blocks. Both fits use upside and downside misses. Strict pre-release quotes give +2.99bp. Recent regular pay gives −0.05bp.
2. **The surprise risk is a BoE hold.** [Reuters on 14 December](code/pricing_evidence.csv) put market pricing for a hike near 81%. Only 34 of 60 economists called one. On 134 decisions that matched consensus, two-year gilts still moved 4.06bp on average in absolute terms.
3. **Australian unemployment is the cleaner AUD read.** The slope per 0.1pp unemployment overshoot was −0.23% AUD on strict quotes, with 14 of 16 nonzero surprises moving AUD in the fitted direction. The +5.82bp jobs slope per SD masks a −4.28bp average two-year move on five jobs beats in the current regime.
4. **US retail and core PCE carry different front-end risk.** Two-year responses in the current regime per +1 SD are +0.11bp and +1.62bp respectively. Only eight PCE misses support the latter. The strict panel cannot identify this state. Its pooled estimate is −0.27bp (t = −0.34).
5. **No five-session drift qualifies** after correcting for all 16,448 hypotheses. The 25 WATCH rows include just one release due this fortnight, US retail sales against the two-year Treasury during hiking cycles. Its holdout q is 1.00.

## The next 14 days

**As of 15 December 2026 at 01:36:55 UTC**, ending just before 29 December at the same time. Historical cutoff 14 December at 23:51:24 UTC. The [VIX close](regime_snapshot.json) at 21:15 UTC on 14 December was 24.61 against a 252-close median of 17.44. All scheduled countries except Thailand are in the registered hiking state. Thailand is on hold. These are trailing 183-day net moves, so a meeting can be priced for no change during a hiking cycle.

**D0 sensitivities are DESCRIPTIVE.** The source class refers to the upcoming forecast alone. All displayed working slopes use primary history, including retrospective surveys. Each move is the fitted difference between a positive shock of the stated size and zero surprise. The intercept cancels. Front yields are in bp. FX and equities are log percent, with positive FX denoting a stronger local currency, or stronger DXY for US releases. A higher unemployment rate is a positive survey error. The **V** suffix uses high VIX alone and **A** uses all periods. Unmarked estimates clear the support screen in the joint state. A dash means the working estimate fails its scale or support rule. The exact joint coefficient and each alternative are separate in [upcoming.json](upcoming.json).

| Dec UTC | Event | Survey | Source class | 1 SD | Front | n / ≠0 | 10y | FX | Equity |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 15 07:00 | `GB_PAY` | 3.4% | Strict | 0.167pp | −0.39 | 22 / 14 | +0.04 | −0.21 | +0.16 |
| 15 07:00 | `GB_UNEMP` | 4.6% | Strict | 0.121pp | +0.29 | 23 / 15 | +0.47 | −0.02 | +0.21 |
| 16 07:00 | `GB_CPI` | 3.7% | Strict | 0.146pp | +0.84 | 20 / 15 | +1.14 | +0.14 | +0.03 |
| 16 07:00 | `GB_SERVICES` | 3.8% | Strict | 0.218pp | +4.88 V | 20 / 18 | +5.21 V | +0.08 V | −0.25 V |
| 16 TBC | `ID_BI` | 6.00% | Poll | 12.7bp | +0.99 V | 22 / 6 | +2.44 | +0.04 | +0.12 |
| 16 08:30 | `SE_RIKS` | 2.00% | Poll | 5.2bp | +0.42 V | 43 / 7 | +0.20 V | +0.03 V | −0.12 V |
| 16 13:30 | `US_RETAIL` | 0.0% | Strict | 0.343pp | +0.11 | 27 / 25 | −0.59 | +0.20 | −0.07 |
| 17 00:30 | `AU_EMP` | 20.5k | Strict | 39.3k | +5.82 | 14 / 14 | +3.15 | +0.06 | −0.06 |
| 17 00:30 | `AU_UNEMP` | 4.9% | Strict | 0.129pp | −2.50 | 14 / 10 | −2.88 | −0.23 | −0.12 |
| 17 06:30 | `PH_BSP` | 5.75% | Poll | 13.5bp | — | — | — | −0.01 A | +0.47 A |
| 17 09:00 | `NO_NORGES` | 4.50% | Poll | 7.5bp | +1.48 V | 44 / 9 | −0.58 V | +0.28 V | −0.09 V |
| 17 12:00 | `GB_BOE` | 4.25% | Strict | 0bp | — | — | — | — | — |
| 17 13:15 | `EA_ECB` | 2.90% | Strict | 0bp | — | — | — | — | — |
| 17 23:30 | `JP_CPI` | 2.6% | Strict | 0.084pp | +0.19 | 19 / 12 | +0.52 | +0.04 | +0.56 |
| 18 TBC | `JP_BOJ` | 1.50% | Date only | 3.1bp | — | — | — | — | — |
| 23 07:00 | `TH_BOT` | 1.00% | Calendar | 12.1bp | — | — | +1.53 V | −0.001 V | −0.05 V |
| 23 13:30 | `US_CORE_PCE` | 0.2% | Early | 0.051pp | +1.62 | 22 / 8 | +1.38 | +0.12 | +0.04 |
| 24 23:30 | `JP_TOKYO_CPI` | 2.8% | Early | 0.185pp | −0.08 | 17 / 11 | −0.71 | +0.19 | −0.14 |

- 10 of 18 forecasts meet the seven-day timestamp rule. Of 124 event–asset lookups, 88 have an estimable exact joint response and a usable current scale. The working screen keeps 67 joint, 28 VIX-only and 5 pooled estimates. It leaves 24 blank. Counts in the table are standardized front observations and nonzero shocks in the working bucket.
- [Survey sources](code/calendar_sources.md) retain the competing numbers. The 16 December BI time is uncertain. Calendar indications include 07:30 and 08:00 UTC. The [BoJ](https://www.boj.or.jp/en/about/calendar/) explicitly left the announcement time open, with estimates around 03:00–03:30 UTC. Its 06:30 UTC press conference is a separate clock within the same event. BSP uses the new 06:30 UTC announcement and 07:00 UTC briefing protocol.
- The [Australian Bureau of Statistics](https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia) schedules November CPI for 6 January. [Korea](https://www.mods.go.kr/schdl.es?mid=a20301000000) schedules December CPI for 31 December local time. Partial-month export updates do not count as full-month releases.

[Event risk](#where-the-risk-sits) · [Drift gates](#five-session-drift) · [Markets](#market-by-market) · [Regimes](#regime-changes) · [Spillovers](#us-spillovers) · [Limitations](#where-the-estimates-can-mislead) · [Sources wanted](#sources-wanted)

## Where the risk sits

<details>
<summary>When a large slope has a poor hit rate · current front-end estimates</summary>

For each working D0 front response, the signed means show what actually happened after positive and negative survey errors in the same standardized sample. A positive surprise can coincide with a negative average even when the fitted slope is positive. A slope is a marginal sensitivity with an intercept. Hit uses nonzero surprises. Weight is the largest observation's share of centered shock variation. Residual is the standard deviation around the fitted line in bp. These measures describe historical fit only.

| Event | Working state | bp / SD | t | R² | Mean if + (n) | Mean if − (n) | Hit | Weight | Residual |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `GB_PAY` | Hiking, high VIX | −0.39 | −0.19 | 0.1% | +2.48 (12) | +6.91 (2) | 35.7% | 18.8% | 6.70 |
| `GB_UNEMP` | Hiking, high VIX | +0.29 | +0.52 | 0.2% | +1.75 (3) | +2.09 (12) | 46.7% | 33.0% | 6.68 |
| `GB_CPI` | Hiking, high VIX | +0.84 | +1.25 | 2.1% | −0.97 (8) | −0.81 (7) | 60.0% | 26.3% | 5.66 |
| `GB_SERVICES` | High VIX | +4.88 | +3.96 | 50.6% | +2.26 (7) | −6.56 (11) | 72.2% | 42.0% | 4.70 |
| `ID_BI` | High VIX | +0.99 | +2.30 | 22.3% | +3.13 (4) | −2.40 (2) | 83.3% | 25.4% | 2.74 |
| `SE_RIKS` | High VIX | +0.42 | +1.87 | 5.9% | +7.55 (3) | −8.65 (4) | 100.0% | 92.0% | 5.55 |
| `US_RETAIL` | Hiking, high VIX | +0.11 | +0.11 | <0.1% | +1.00 (14) | +0.55 (11) | 32.0% | 21.3% | 6.78 |
| `AU_EMP` | Hiking, high VIX | +5.82 | +2.15 | 11.7% | −4.28 (5) | −0.48 (9) | 42.9% | 46.7% | 11.39 |
| `AU_UNEMP` | Hiking, high VIX | −2.50 | −0.73 | 3.3% | −3.70 (5) | −2.46 (5) | 60.0% | 22.9% | 11.92 |
| `NO_NORGES` | High VIX | +1.48 | +2.00 | 14.3% | +1.74 (5) | −9.53 (4) | 77.8% | 21.6% | 5.52 |
| `JP_CPI` | Hiking, high VIX | +0.19 | +0.65 | 1.5% | −0.19 (8) | −0.93 (4) | 41.7% | 15.2% | 1.76 |
| `US_CORE_PCE` | Hiking, high VIX | +1.62 | +1.93 | 10.0% | +3.00 (4) | −3.25 (4) | 50.0% | 36.3% | 5.50 |
| `JP_TOKYO_CPI` | Hiking, high VIX | −0.08 | −1.05 | 0.6% | −0.25 (6) | ≈0 (5) | 45.5% | 72.7% | 1.29 |

</details>

### Britain and the euro area · 15–17 December

- **Watch for a hold if both releases soften.** The [wire panel](code/calendar_polls.csv) went from 30 of 56 expecting a hold on 10 December to 34 of 60 expecting 4.25% a day later. Changing samples preclude a vote-by-vote comparison. [Reuters](https://www.globalbankingandfinance.com/sterling-dips-bank-england-comes-focus/) reported about 81% hike pricing at 12:19 UTC on 14 December. [MUFG](https://www.mufgresearch.com/macro/european-macro-14-december-2026-boe/) put its own probability at 60% that day. Forecaster shares, risk-neutral pricing and subjective probabilities answer different questions.
- **Use inflation to confirm the labour signal.** The 15 December hurdle is 3.4% regular pay and 4.6% joblessness. The current two-year pay coefficient is −0.39bp per SD with t = −0.19. On 16 December watch for headline below 3.7% **and** services below 3.8%. In the recent headline sample, 13 downside surprises averaged −6.66bp, while 12 upside surprises averaged +3.54bp. Those are conditional means with different shock sizes. The exact hiking and high-VIX headline slope is only +0.84bp per SD against +7.08bp in the last three years. The two screens overlap and give very different magnitudes. Survey provenance changes too. Strict quotes supply 2 of 36 earlier headline prints, 27 of 36 recent prints and only 1 of 20 in the exact current state. That makes a pure regime interpretation unsafe.
- **Services is a thin fallback.** A +0.218pp surprise maps to +4.88bp at the high-VIX slope, n = 20, 18 nonzero, HAC t = 3.96. One date contributes 42% of centered shock variation. Only one standardized observation falls in the exact state and only one survey passes the strict timestamp test across all states. Headline and services share a timestamp. Adding their slopes double-counts the news.
- **Scenario arithmetic.** If 81% of a 25bp step is still priced after soft data, a receiver in the MPC-dated SONIA interval has about 20.25bp of favorable repricing on a hold versus 4.75bp adverse on a hike, roughly 4.3 to 1 before costs and basis. The calculation measures the policy step and excludes any move along the gilt curve. At 75% the ratio falls to 3 to 1. Pass below that pricing threshold, on a services beat or if regular pay exceeds consensus. A hawkish hold, a nonbinary outcome or a shift in the SONIA–Bank Rate spread changes this estimate. This judgment is separate from the five-session test.
- **Separate the two meetings.** The BoE precedes the ECB decision by 75 minutes. The ECB refi consensus is 2.90%, while the deposit poll is 73 of 73 for 2.75%. The [14 December 08:16 UTC report](code/pricing_evidence.csv) put about 96% on a deposit hike. Guidance can dominate both closes. The ECB AAA curve is fixed at noon Frankfurt, before the decision, so its D0 mark is normally the following session.

### Australia, Asia and the Nordics · 16–24 December

- **Australian labour.** The [latest eligible forecast](code/calendar_quotes.csv) is +20.5k versus +25k in the earlier Myfxbook capture. A +39.3k surprise puts employment near +60k. In the exact state, the largest of 14 observations accounts for 47% of centered shock variation. The two-year slope has t = 2.15, but the fitted direction was right just 6 times. The AUD slope is only +0.06% per SD with t = 0.24. Use the jobs slope only to stress the rate exposure. Strict raw slopes are +1.13bp per 10k jobs and −0.226% AUD per 0.1pp higher unemployment, with HAC t of 3.88 and −4.18. Both have 29 observations. [Eligible sources](coverage.csv) disagree on 22 of 29 jobs forecasts but only 1 of 29 unemployment forecasts. The chosen forecast differs from the retrospective archive on 18 and 1 respectively. At 5.0% unemployment against 4.9% expected, the downside AUD case strengthens if hiring also misses. A participation-led rise with firm hiring would weaken that reading. Daily AUD includes subsequent US news.
- **BI versus BSP.** [Reuters](code/forward_polls.csv) had 19 of 31 for a BI hold at 6%, with a separate Bloomberg panel split 20 of 37 for a hold by residual count. The two-year high-VIX response is +1.17bp per 10bp surprise, with only six nonzero standardized surprises. A 25bp upside miss would scale to about +2.93bp at the raw slope. Jakarta timing is uncertain. For BSP, 19 of 22 in BusinessWorld expected 5.75%. The Philippine front sample has only four nonzero standardized shocks in all regimes and no working estimate.
- **Nordic holds are consensus.** Infront panels each had 10 of 10 for unchanged rates. For Norges a pooled +10bp miss was associated with +2.37bp in the three-year yield and +0.47% NOK. The yield history ends in June 2026. For Sweden, a single observation supplies 92% of the high-VIX front-end shock variation. Avoid using the smaller Swedish slope to rank like-for-like meeting risk.
- **Japan has two very different CPI windows.** National core at 2.6% comes just before the BoJ decision in the same Tokyo session. All 70 economists in the [wire poll](code/calendar_polls.csv) saw 1.50%. [Deutsche Bank](code/pricing_evidence.csv) reported 97% futures pricing at 12:28 UTC on 14 December. With no nonzero *standardized* BoJ rate shocks, even a large native t is fragile. Matching the forecast still coincided with a 0.66% average absolute JPY move across 98 meetings.
- **Tokyo CPI comes at [08:30 local on Christmas Day](https://www.e-stat.go.jp/release-calendar/detail/00200573/202612250830).** The JPY coefficient in the joint sample is +0.19% per SD, but one shock supplies 73% of variation. The [US holiday](https://www.stlouisfed.org/about-us/resources/legal-holiday-schedule) pushes the H.10 observation beyond the local equity and rates session. The BoJ policy state may also have changed by then. The 23 December BoT number is a long-lead calendar estimate with no named panel. Its policy history is 11 days behind the previous day at publication.

### US releases and positioning

- The 16 December retail hurdle is flat. The full-sample two-year raw response is +0.02bp per 0.1pp, rising to +0.66bp in the last three years. The strict estimate is +0.46bp, t = 1.49. Revisions and the control group can dominate the headline. For 23 December core PCE, 0.2% is an early forecast. The current regime gives +3.03bp per 0.1pp with t = 2.10. The strict pooled raw estimate is +2.69bp (32 prints), even though its SD slope is slightly negative (24 prints). Only seven nonzero standardized surprises survive. The smaller sample and different weighting matter. [Third-estimate GDP and profits](https://www.bea.gov/node/43027) are due at the same time as [personal income and outlays](https://www.bea.gov/node/43028).
- [CFTC futures-only TFF](positioning.csv), positions on 8 December released 11 December at 20:30 UTC. Leveraged funds were short 81,580 EUR contracts, the lowest net in 156 weeks, while asset managers were long 241,488. GBP leveraged longs fell 13,549 to 7,144, near the sixth percentile of net positions. The relative pain is EUR short-covering if sterling loses rate support. It is hard to argue that leveraged funds are heavily long GBP. JPY was near flat at −644 and AUD was +8,728. These are lagged USD legs, with no direct observation of cross positions, swaps, option books or dealer gamma.
- Leveraged funds were short 1,123,673 two-year Treasury futures, yet that was their **smallest net short** in 156 weeks. Three-month SOFR net was −2,360,060, at the 15.5th percentile. Basis activity and different contract durations make a single directional crowding inference unsafe. No instrument-specific positioning was verified for the Asian policy meetings.

### When a central bank delivers consensus

The BoE and the ECB each matched consensus on all 23 surveyed decisions in the last three years. A zero three-year survey-error SD leaves their standardized working moves blank. Yet the typical absolute move on a meeting day is material. Across the entire sample, in-line ECB decisions coincided with an average absolute 1.02% move in EURO STOXX 50 and in-line BoE decisions with 0.58% in GBP. The table captures the statement, any conference before the mark, simultaneous news and background volatility together. It cannot value an event straddle or isolate guidance.

| Decision | Surprises / polls | Front ≠0 / scaled | Front bp (n) | 10y bp (n) | FX % (n) | Equity % (n) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `US_FED` | 2 / 119 | 1 / 36 | 4.66 (117) | 4.62 (117) | 0.43 (117) | 0.76 (117) |
| `EA_ECB` | 6 / 131 | 5 / 103 | 2.50 (125) | 3.78 (125) | 0.57 (125) | 1.02 (125) |
| `GB_BOE` | 4 / 138 | 2 / 62 | 4.06 (134) | 4.70 (134) | 0.58 (134) | 0.74 (134) |
| `JP_BOJ` | 3 / 101 | 0 / 39 | 0.79 (98) | 1.84 (98) | 0.66 (98) | 0.94 (98) |
| `AU_RBA` | 16 / 156 | 15 / 152 | 3.49 (137) | 3.98 (140) | 0.61 (140) | 0.68 (140) |
| `NZ_RBNZ` | 11 / 108 | 9 / 86 | 5.81 (81) | 5.35 (97) | 0.94 (97) | 0.53 (97) |
| `CA_BOC` | 7 / 120 | 5 / 77 | 3.83 (113) | 3.80 (113) | 0.42 (113) | 0.62 (113) |
| `CH_SNB` | 5 / 59 | 4 / 18 | 2.40 (54) | 2.46 (54) | 0.61 (54) | 0.73 (54) |
| `NO_NORGES` | 13 / 106 | 12 / 92 | 3.78 (89) | 4.30 (89) | 0.78 (93) | 0.64 (93) |
| `SE_RIKS` | 14 / 91 | 14 / 91 | 3.54 (77) | 3.76 (77) | 0.54 (77) | 0.70 (77) |
| `KR_BOK` | 11 / 140 | 10 / 139 | 3.83 (129) | 3.95 (129) | 0.42 (129) | 0.83 (129) |
| `IN_RBI` | 21 / 90 | 18 / 76 | 5.20 (64) | 5.57 (67) | 0.31 (69) | 0.72 (69) |
| `ID_BI` | 31 / 179 | 9 / 37 | 1.85 (28) | 4.20 (148) | 0.34 (148) | 0.66 (148) |
| `PH_BSP` | 11 / 113 | 4 / 24 | 2.20 (25) | 3.58 (25) | 0.24 (102) | 0.83 (102) |
| `TH_BOT` | 15 / 109 | — | — | 2.45 (63) | 0.23 (94) | 0.58 (94) |

The first count covers all surveyed releases since 2012. The second is conditional on an observed front yield and valid rolling scale. The four return columns are mean absolute D0 changes on **zero raw surprises only**, each with its own count. US FX is DXY. The [reaction table](reaction_table.csv) also carries the mean and median magnitude across all available meetings, including those without a poll.

## Five-session drift

**0 TRADABLE DRIFT · 25 WATCH · 16,423 NONE.** A nonzero surprise and a nonzero D0 move are required. Positive signed follow-through means extension. Negative means reversal. Each change uses the return unit of its own asset. No return accounts for costs. Only the five-session leg is tested.

| Panel | Registered | Dev tests | OOS tests | Both valid | Same sign | OOS p < .10 | OOS q < .10 | WATCH |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| primary | 8,224 | 4,213 | 3,947 | 2,985 | 1,487 | 428 | 0 | 25 |
| pre_only | 8,224 | 0 | 1,806 | 0 | 0 | 205 | 0 | 0 |

- The [registration](definitions.md) fixes 2012–21 for development and 2022 through the cutoff for holdout. A development leg cannot end in 2022. The test uses calendar-time HAC with a 63-day Bartlett kernel and a minimum of eight observations per split. Each split has one Benjamini–Hochberg family of 16,448. Missing tests count as p = 1. The raw-p and q columns above refer to all defined holdout tests irrespective of development.
- Random dates preserve the mark year, weekday, announcement-to-mark lag, prior policy and VIX states. Each placebo uses its own D0 sign. There are 1,999 draws, with ≥8 matches and ≥80% coverage required. The development mean fixes the direction. TRADABLE DRIFT requires matching nonzero signs in both valid tests, holdout q < 0.10 and a matched holdout mean in that direction with placebo p < 0.05. Among the remaining cells, matching nonzero signs and both raw p < 0.10 earn WATCH. Of 2,985 cells with both tests, 1,487 repeat the sign and 224 also beat the matched control. None clears q < 0.10. The 25 WATCH cells represent 18 distinct event–asset pairs. Twenty beat the control.
- **The lowest q still fails.** For US core CPI and DXY in high VIX, the strict sample has q = 0.156 on 11 holdout shocks, with no development observations. The primary sample has q = 0.476 on 22 holdout shocks. Its raw p of 0.000084 is a useful warning against a single-cell reading. Both labels are NONE.
- **This fortnight's sole WATCH.** In US hiking cycles, retail surprises had mean signed two-year follow-through of +2.32bp in development and +4.23bp in the holdout, with 59% extension in the latter. Holdout p = 0.097, q = 1.00 and placebo p = 0.056. No five-day exposure follows from that result.

<details>
<summary>All 25 WATCH cells · gross signed moves and holdout tests</summary>

Positive means continuation. The test fixes direction in development. The initial price move sets the sign, independent of the sign of the surprise. A cell and its parent can contain many of the same releases. The NO_2Y key represents the Norwegian three-year benchmark.

| Release | Asset | State | Dev sign | Unit | IS n / mean / p | OOS n / mean / p | Extend | q | Matched | Control p |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `US_CPI` | `IN_FX` | all | fade | % | 70 / −0.20 / 0.029 | 31 / −0.19 / 0.044 | 41.9% | 1.000 | 100.0% | 0.028 |
| `US_CPI` | `IN_FX` | cutting | fade | % | 11 / −0.44 / 0.030 | 8 / −0.50 / 0.059 | 25.0% | 1.000 | 100.0% | 0.017 |
| `US_CPI` | `NO_2Y` | hiking vix low | extend | bp | 8 / +2.62 / 0.041 | 9 / +13.16 / 0.012 | 77.8% | 1.000 | 100.0% | 0.021 |
| `US_CORE_CPI` | `US_10Y` | vix low | fade | bp | 45 / −2.42 / 0.037 | 15 / −4.00 / 0.099 | 40.0% | 1.000 | 100.0% | 0.162 |
| `US_NFP` | `EA_FX` | cutting | fade | % | 13 / −0.53 / 0.030 | 17 / −0.50 / 0.092 | 41.2% | 1.000 | 100.0% | 0.177 |
| `US_NFP` | `NZ_FX` | cutting | fade | % | 12 / −1.25 / 0.086 | 17 / −0.76 / 0.037 | 17.6% | 1.000 | 100.0% | 0.017 |
| `US_NFP` | `CA_EQ` | all | extend | % | 118 / +0.39 / 0.035 | 58 / +0.47 / 0.080 | 62.1% | 1.000 | 96.6% | 0.112 |
| `US_NFP` | `CA_EQ` | hiking | extend | % | 36 / +0.50 / 0.055 | 24 / +1.38 / <0.001 | 75.0% | 0.529 | 95.8% | 0.019 |
| `US_NFP` | `CA_EQ` | hiking vix high | extend | % | 18 / +1.10 / 0.014 | 8 / +1.82 / 0.008 | 75.0% | 1.000 | 100.0% | 0.198 |
| `US_NFP` | `PH_FX` | hold vix low | fade | % | 42 / −0.23 / 0.082 | 10 / −0.37 / 0.028 | 10.0% | 1.000 | 100.0% | 0.001 |
| `US_NFP` | `TH_FX` | prior 3y | extend | % | 12 / +0.40 / 0.055 | 20 / +0.56 / 0.055 | 75.0% | 1.000 | 100.0% | 0.021 |
| `US_NFP` | `CH_2Y` | cutting | extend | bp | 13 / +1.68 / 0.062 | 16 / +2.42 / 0.043 | 81.2% | 1.000 | 93.8% | 0.004 |
| `US_NFP` | `NO_FX` | cutting | fade | % | 13 / −1.57 / 0.059 | 17 / −0.59 / 0.058 | 23.5% | 1.000 | 100.0% | 0.017 |
| `US_NFP` | `SE_FX` | cutting | fade | % | 13 / −1.07 / 0.022 | 17 / −0.67 / 0.074 | 23.5% | 1.000 | 100.0% | 0.038 |
| `US_NFP` | `SE_FX` | cutting vix high | fade | % | 10 / −1.15 / 0.047 | 12 / −1.02 / 0.029 | 16.7% | 1.000 | 100.0% | 0.005 |
| `US_RETAIL` | `US_2Y` | hiking | extend | bp | 25 / +2.32 / 0.061 | 22 / +4.23 / 0.097 | 59.1% | 1.000 | 100.0% | 0.056 |
| `CA_EMP` | `CA_EQ` | all | extend | % | 120 / +0.38 / 0.048 | 60 / +0.54 / 0.045 | 55.0% | 1.000 | 100.0% | 0.045 |
| `CN_CPI` | `CN_10Y` | all | extend | bp | 90 / +1.35 / 0.063 | 43 / +1.65 / 0.050 | 53.5% | 1.000 | 97.7% | 0.001 |
| `CN_PPI` | `CN_10Y` | all | extend | bp | 98 / +1.60 / 0.031 | 47 / +1.74 / 0.012 | 59.6% | 1.000 | 97.9% | 0.002 |
| `CN_PPI` | `CN_10Y` | hold | extend | bp | 69 / +1.75 / 0.064 | 17 / +1.66 / 0.070 | 70.6% | 1.000 | 94.1% | 0.002 |
| `IN_CPI` | `IN_EQ` | all | fade | % | 98 / −0.50 / 0.051 | 59 / −0.46 / 0.041 | 42.4% | 1.000 | 96.6% | 0.001 |
| `IN_CPI` | `IN_EQ` | vix high | fade | % | 47 / −1.07 / 0.008 | 27 / −0.66 / 0.054 | 44.4% | 1.000 | 100.0% | 0.012 |
| `IN_CPI` | `IN_EQ` | 2020 2026 | fade | % | 22 / −1.53 / 0.031 | 59 / −0.46 / 0.041 | 42.4% | 1.000 | 96.6% | 0.001 |
| `ID_CPI` | `VIX` | vix low | fade | pt | 59 / −0.40 / 0.065 | 34 / −0.64 / 0.033 | 38.2% | 1.000 | 100.0% | 0.004 |
| `PH_CPI` | `BRENT` | vix low | extend | % | 48 / +0.69 / 0.074 | 35 / +2.34 / 0.024 | 65.7% | 1.000 | 100.0% | 0.007 |

</details>

## Market by market

**Pooled primary panel, DESCRIPTIVE.** D0 moves per +1 trailing SD. Front column shows the actual tenor. Yields are in bp, FX, equity, DXY and Brent in log percent and VIX in points. A dash denotes a missing or unidentified response. The support counts apply to the front slope. The raw response is a separate regression per stated step, with its own sample. A large t with only one or two nonzero shocks is especially misleading. [All cells](reaction_table.csv) retain the raw and scaled sample sizes, HAC statistics, R², hit rates, both sides of the distribution and all windows.

[US](#us-united-states) · [EA](#ea-euro-area) · [GB](#gb-united-kingdom) · [JP](#jp-japan) · [AU](#au-australia) · [NZ](#nz-new-zealand) · [CA](#ca-canada) · [KR](#kr-south-korea) · [CN](#cn-china) · [IN](#in-india) · [ID](#id-indonesia) · [PH](#ph-philippines) · [TH](#th-thailand) · [TW](#tw-taiwan) · [CH](#ch-switzerland) · [NO](#no-norway) · [SE](#se-sweden)

### US United States

DXY represents the dollar. One payroll observation supplies 79% of full-sample standardized regressor variation. Only two surveyed Fed decisions differed from consensus, +25bp on 15 June 2022 and −25bp on 18 September 2024. Only the latter can be scaled. A sign on that coefficient has little economic meaning.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI m/m | 178 / 27 | 178 / 108 | +1.68 | +2.72 | 0.1pp | +1.94 | +1.23 | −0.16 | +0.09 | +0.25 | +0.06 |
| Core CPI m/m | 178 / 27 | 178 / 112 | +1.51 | +3.17 | 0.1pp | +2.03 | +1.07 | −0.04 | +0.12 | −0.04 | −0.06 |
| Nonfarm payrolls | 179 / 31 | 179 / 176 | +0.26 | +1.51 | 100k | +0.06 | +0.45 | +0.09 | +0.02 | −0.04 | +0.07 |
| Core PCE price index m/m | 177 / 32 | 177 / 71 | +0.67 | +2.04 | 0.1pp | +1.18 | +0.03 | −0.08 | +0.06 | +0.16 | +0.22 |
| Retail sales m/m | 179 / 30 | 179 / 165 | +0.31 | +1.89 | 0.1pp | +0.02 | +0.34 | +0.02 | +0.05 | +0.07 | +0.04 |
| ISM manufacturing PMI | 180 / 29 | 180 / 179 | +2.14 | +5.24 | 1pt | +1.23 | +1.72 | +0.14 | +0.12 | −0.20 | +0.11 |
| Fed upper bound | 119 / 22 | 36 / 1 | −0.75 | −2.15 | 10bp | −5.40 | −1.48 | +0.02 | +0.04 | −0.09 | +0.06 |

### EA Euro area

The AAA spot curve uses a noon Frankfurt mark. HICP is the flash estimate. ECB shocks refer to MRO, while deposit rates define the policy cycle. The press conference is included when it precedes the first eligible price.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Flash HICP y/y | 180 / 28 | 180 / 117 | +0.23 | +1.28 | 0.1pp | +0.18 | +0.36 | +0.02 | −0.15 | −0.002 | +0.13 | +0.36 |
| ECB main refinancing rate | 131 / 20 | 103 / 5 | +0.04 | +0.08 | 10bp | −2.29 | −0.40 | +0.06 | +0.14 | −0.01 | −0.19 | +0.46 |

### GB United Kingdom

The regular-pay and jobless surprises share one clock, as do headline and services CPI. Most early services prints have no numerical public consensus. The seven-day subset has one unscaled services surprise.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI y/y | 179 / 29 | 179 / 131 | +2.54 | +4.27 | 0.1pp | +1.77 | +1.71 | +0.13 | −0.16 | −0.05 | −0.05 | +0.07 |
| Services CPI y/y | 37 / 1 | 29 / 26 | +4.42 | +4.24 | 0.1pp | +2.41 | +4.43 | +0.09 | −0.15 | −0.08 | +0.69 | +0.27 |
| Regular pay 3m y/y | 178 / 20 | 170 / 121 | +0.69 | +1.78 | 0.1pp | +0.53 | +0.44 | +0.03 | −0.03 | −0.02 | −0.02 | +0.43 |
| ILO unemployment 3m | 179 / 28 | 179 / 107 | −0.07 | −0.26 | 0.1pp | −0.25 | −0.03 | −0.08 | −0.05 | +0.02 | −0.08 | −0.46 |
| BoE Bank Rate | 138 / 19 | 62 / 2 | +0.37 | +2.54 | 10bp | +1.18 | −0.51 | +0.05 | −0.03 | +0.02 | −0.16 | −0.33 |

### JP Japan

Both inflation series exclude fresh food. Policy regimes are missing when there was no numeric BIS target. Three policy decisions surprised in raw units. No nonzero shock survived standardization.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tokyo CPI ex fresh food y/y | 179 / 31 | 179 / 127 | +0.10 | +1.21 | 0.1pp | +0.05 | +0.03 | +0.03 | +0.14 | −0.02 | −0.003 | +0.03 |
| National CPI ex fresh food y/y | 179 / 29 | 179 / 88 | −0.03 | −0.39 | 0.1pp | −0.06 | −0.11 | −0.01 | −0.03 | −0.01 | −0.13 | +0.07 |
| BoJ short-term rate | 101 / 0 | 39 / 0 | — | — | 10bp | +5.69 | — | — | — | — | — | — |

### AU Australia

Quarterly q/q and monthly y/y inflation measure different releases. The monthly indicator starts in October 2022 and includes the subsequent change to comprehensive monthly CPI. An employment beat and an unemployment miss can coexist.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Monthly CPI y/y | 50 / 28 | 42 / 38 | +5.82 | +3.79 | 0.1pp | +1.49 | +4.19 | +0.20 | −0.36 | +0.13 | +0.06 | +0.34 |
| Quarterly CPI q/q | 60 / 9 | 59 / 51 | +3.15 | +4.37 | 0.1pp | +1.68 | +0.85 | +0.25 | −0.33 | +0.07 | +0.44 | −0.05 |
| Employment change | 179 / 29 | 176 / 175 | +1.41 | +3.05 | 10k | +0.39 | +1.15 | +0.08 | −0.12 | +0.001 | +0.02 | −0.11 |
| Unemployment | 179 / 29 | 176 / 125 | −0.71 | −1.47 | 0.1pp | −0.58 | −0.39 | −0.04 | +0.10 | −0.03 | +0.17 | −0.25 |
| RBA cash target | 156 / 23 | 152 / 15 | +2.61 | +2.80 | 10bp | +5.47 | +1.39 | +0.10 | −0.21 | +0.01 | −0.03 | −0.03 |

### NZ New Zealand

Inflation and unemployment are quarterly. Missing two-year sessions depress the front sample. The FX response to a positive unemployment surprise has the opposite sign to an inflation beat.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI q/q | 60 / 8 | 50 / 44 | +2.58 | +4.78 | 0.1pp | +1.26 | +1.98 | +0.26 | −0.07 | +0.03 | +0.09 | −0.22 |
| Unemployment | 60 / 9 | 51 / 41 | −2.84 | −2.82 | 0.1pp | −0.85 | −0.58 | −0.26 | +0.10 | +0.04 | +0.20 | −0.45 |
| RBNZ OCR | 108 / 16 | 86 / 9 | +3.02 | +4.88 | 10bp | +3.26 | +1.40 | +0.24 | −0.21 | +0.001 | −0.05 | +0.41 |

### CA Canada

Use headline CPI m/m. Employment and US payrolls often print simultaneously. Only five nonzero standardized BoC decisions support the front slope.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI m/m | 180 / 29 | 179 / 136 | +1.25 | +3.49 | 0.1pp | +0.59 | +0.30 | +0.13 | −0.13 | −0.02 | +0.08 | −0.42 |
| Employment change | 180 / 29 | 180 / 180 | +0.60 | +1.64 | 10k | +0.04 | +0.61 | +0.05 | −0.04 | +0.01 | −0.01 | +0.65 |
| BoC overnight target | 120 / 20 | 77 / 5 | +3.78 | +3.49 | 10bp | +6.57 | +2.47 | +0.09 | −0.17 | +0.04 | +0.13 | −0.23 |

### KR South Korea

Use the full-month preliminary exports estimate, including weekend announcements. The continuous front instrument is the three-year KTB. The two-year series starts in 2021.

| Release | Pairs / strict | n / ≠0 | 3Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI y/y | 179 / 12 | 178 / 145 | +0.30 | +1.33 | 0.1pp | +0.11 | +0.12 | +0.09 | +0.08 | +0.02 | −0.06 | +0.003 |
| Preliminary exports y/y | 180 / 18 | 171 / 167 | +0.56 | +2.32 | 0.1pp | +0.02 | +0.75 | −0.02 | +0.08 | +0.05 | −0.04 | −0.03 |
| BoK base rate | 140 / 7 | 139 / 10 | +1.11 | +1.77 | 10bp | +1.94 | +0.93 | +0.05 | +0.04 | −0.05 | +0.44 | −0.16 |

### CN China

Trade is the USD balance, including combined January–February releases. The spot series is onshore CNY. PPI and CPI share a window, and the first post-release local mark can differ from the New York FX observation.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI y/y | 180 / 27 | 180 / 140 | +0.25 | +1.77 | 0.1pp | +0.12 | +0.32 | +0.001 | +0.04 | +0.02 | −0.28 | −0.11 |
| PPI y/y | 180 / 27 | 180 / 152 | +0.18 | +1.09 | 0.1pp | +0.05 | +0.18 | −0.03 | −0.07 | +0.06 | +0.005 | −0.14 |
| Official manufacturing PMI | 180 / 26 | 171 / 152 | +0.08 | +0.70 | 1pt | +0.04 | +0.08 | −0.01 | −0.04 | +0.01 | +0.23 | −0.17 |
| Trade balance | 173 / 1 | 172 / 172 | +0.32 | +1.68 | 10bn | +0.18 | +0.24 | +0.02 | +0.14 | +0.03 | −0.19 | +0.20 |

### IN India

The rate panel ends in 2026 before the study cutoff. The first 16 CPI announcements have reported outcomes without qualifying polls. No national headline is used for April or May 2020.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI y/y | 161 / 16 | 142 / 139 | +0.73 | +1.62 | 0.1pp | +0.22 | +0.84 | −0.02 | −0.10 | +0.06 | −0.05 | −0.03 |
| RBI repo | 90 / 11 | 76 / 18 | +5.67 | +6.11 | 10bp | +4.96 | +4.39 | +0.01 | −0.01 | −0.01 | +0.24 | −0.09 |

### ID Indonesia

Fitted two-year records begin on 23 October 2023. The front sample is much shorter than FX. A BI poll must reference the target in force at the announcement.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI y/y | 180 / 7 | 37 / 36 | −0.10 | −0.67 | 0.1pp | −0.01 | −0.10 | +0.002 | +0.05 | +0.02 | −0.10 | −0.06 |
| BI policy rate | 179 / 13 | 37 / 9 | +1.46 | +2.39 | 10bp | +1.59 | +0.57 | +0.07 | −0.04 | −0.03 | +0.06 | +0.16 |

### PH Philippines

The two-year BVAL panel begins on 15 August 2022 and misses July 2025. The ECB reference cross is the peso mark. Off-cycle meetings with no poll enter absolute-move statistics only.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI y/y | 179 / 5 | 51 / 47 | +1.41 | +2.86 | 0.1pp | +0.38 | +2.98 | +0.005 | −0.08 | −0.02 | −0.26 | −0.04 |
| BSP overnight RRP | 113 / 0 | 24 / 4 | +0.68 | +2.79 | 10bp | +0.81 | +0.94 | −0.01 | +0.47 | −0.10 | +0.26 | −0.16 |

### TH Thailand

There is no continuous short sovereign series in the approved sources. All Thai front reactions remain blank for domestic and US releases. The ten-year series starts in 2016 and has large gaps in 2022–23.

| Release | Pairs / strict | n / ≠0 | Front bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CPI y/y | 179 / 4 | 0 / 0 | — | — | 0.1pp | — | +0.34 | +0.01 | +0.08 | +0.002 | −0.04 | −0.87 |
| BoT policy rate | 109 / 3 | 0 / 0 | — | — | 10bp | — | +1.00 | +0.01 | −0.06 | −0.02 | +0.08 | +0.13 |

### TW Taiwan

The release is exports, excluding orders. The fitted government curve starts in November 2021. Trade announcements at 16:00 Taipei are after the regular local equity close.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Exports y/y | 179 / 4 | 60 / 60 | −0.15 | −0.59 | 0.1pp | −0.002 | +0.14 | +0.01 | +0.12 | −0.03 | +0.26 | −0.31 |

### CH Switzerland

Swiss target conventions change over time. Comparable observations use a like-for-like rate. The 2019 target transition has no comparable poll. Four standardized nonzero decisions support the front slope.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SNB policy rate / prior target | 59 / 9 | 18 / 4 | +4.03 | +1.25 | 10bp | +0.66 | +1.93 | +0.42 | −0.57 | −0.12 | −0.47 | +0.07 |

### NO Norway

The front slot uses the three-year sovereign. The linked benchmark history ends on 9 June 2026. June 2021 overlap offsets remove the artificial jump at the curve change.

| Release | Pairs / strict | n / ≠0 | 3Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Norges Bank policy rate | 106 / 4 | 92 / 12 | +1.49 | +2.30 | 10bp | +2.37 | −0.75 | +0.38 | −0.12 | −0.01 | −0.07 | −0.12 |

### SE Sweden

The benchmark is a two-year government yield. One observation supplies 82% of the standardized shock variation in the pooled sample. Compare the raw fit before using the SD measure.

| Release | Pairs / strict | n / ≠0 | 2Y bp | t | Step | bp / step | 10y | FX | Index | DXY | VIX | Brent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Riksbank policy rate | 91 / 4 | 91 / 14 | +0.48 | +1.92 | 10bp | +2.44 | +0.16 | +0.04 | −0.13 | −0.02 | +0.12 | −0.19 |

## Regime changes

**The UK and US examples show why the units matter.** A larger SD slope can reflect a different shock distribution. For UK headline CPI, the two-year sensitivity rose in both units. For payrolls the two-year response fell from +16.38bp to +5.13bp per trailing SD while the response per 100k rose from +1.24bp to +7.37bp. The earlier block contains a period when the rolling denominator still included pandemic volatility. Treat a change in point estimates as descriptive.

The first block spans 15 December 2020 to 14 December 2023. The latest starts 15 December 2023. Deltas equal latest minus earlier. Each SD coefficient shows its own n. FX is local appreciation or DXY. Strict uses its own pre-release history across all years and mostly represents recent data. Fewer than five observations or no x variation yields a dash.

| Event | Front earlier | Front latest | Δ bp | Δ bp / step | Strict front | FX earlier | FX latest | Δ % | Strict FX |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `US_CPI` | +3.40 (36) | +4.17 (34) | +0.77 | +0.10 | +4.16 (19) | +0.29 (36) | +0.31 (34) | +0.03 | +0.37 (19) |
| `US_CORE_CPI` | +3.41 (36) | +4.23 (34) | +0.83 | +1.65 | +3.36 (19) | +0.27 (36) | +0.31 (34) | +0.04 | +0.34 (19) |
| `US_NFP` | +16.38 (36) | +5.13 (35) | −11.25 | +6.12 | +3.18 (23) | +0.90 (36) | +0.30 (35) | −0.60 | +0.23 (23) |
| `US_CORE_PCE` | +1.59 (36) | +0.46 (35) | −1.14 | −1.10 | −0.27 (24) | +0.11 (36) | +0.12 (35) | +0.01 | +0.12 (24) |
| `US_RETAIL` | −0.88 (37) | +2.36 (35) | +3.24 | +0.70 | +1.11 (22) | +0.0002 (37) | +0.17 (35) | +0.17 | +0.11 (22) |
| `US_ISM` | +2.69 (36) | +3.23 (36) | +0.55 | +1.74 | +1.97 (21) | +0.02 (36) | +0.19 (36) | +0.17 | +0.18 (21) |
| `EA_HICP` | +0.61 (36) | +0.41 (36) | −0.20 | +0.26 | +0.65 (20) | −0.06 (36) | −0.01 (36) | +0.06 | +0.02 (20) |
| `GB_CPI` | +3.63 (36) | +7.08 (36) | +3.45 | +1.27 | +3.07 (21) | +0.07 (36) | +0.15 (36) | +0.08 | +0.07 (21) |
| `GB_SERVICES` | — | +4.42 (29) | — | — | — | — | +0.09 (29) | — | — |
| `GB_PAY` | +2.38 (37) | −0.12 (35) | −2.50 | −1.64 | −3.34 (12) | +0.14 (37) | +0.02 (35) | −0.13 | −0.18 (12) |
| `GB_UNEMP` | −1.09 (37) | −1.20 (35) | −0.11 | −0.08 | −2.70 (20) | +0.08 (37) | −0.09 (35) | −0.17 | −0.03 (20) |
| `JP_TOKYO_CPI` | +0.09 (36) | +0.04 (36) | −0.05 | −0.04 | −0.04 (23) | −0.04 (36) | +0.14 (36) | +0.19 | +0.09 (23) |
| `JP_CPI` | −0.08 (36) | +0.18 (36) | +0.26 | +0.40 | +0.29 (21) | −0.01 (36) | +0.10 (36) | +0.11 | +0.04 (21) |
| `AU_CPI_M` | +11.88 (6) | +5.17 (36) | −6.71 | +0.88 | +3.69 (20) | +0.15 (6) | +0.19 (36) | +0.04 | +0.25 (20) |
| `AU_CPI_Q` | +1.84 (12) | +11.27 (12) | +9.43 | +4.83 | — | +0.09 (12) | +0.35 (12) | +0.26 | — |
| `AU_EMP` | −0.06 (37) | +3.85 (35) | +3.91 | +0.89 | +3.15 (21) | +0.15 (37) | +0.15 (35) | −0.002 | +0.07 (21) |
| `AU_UNEMP` | −1.96 (37) | −3.97 (35) | −2.01 | −2.54 | −3.05 (21) | −0.05 (37) | −0.26 (35) | −0.21 | −0.23 (21) |
| `NZ_CPI` | +3.28 (11) | +2.63 (12) | −0.65 | +0.78 | — | +0.22 (12) | +0.14 (12) | −0.07 | — |
| `NZ_UNEMP` | −3.02 (12) | −5.61 (12) | −2.59 | −3.41 | — | −0.64 (12) | −0.08 (12) | +0.56 | — |
| `CA_CPI` | +1.35 (36) | +2.89 (36) | +1.54 | +0.81 | +2.69 (19) | +0.09 (36) | +0.08 (36) | −0.01 | +0.03 (19) |
| `CA_EMP` | +10.15 (36) | +3.82 (36) | −6.33 | +0.63 | +3.45 (21) | +0.69 (36) | +0.17 (36) | −0.51 | +0.19 (21) |
| `KR_CPI` | +1.55 (36) | −1.38 (36) | −2.93 | −1.14 | — | +0.06 (36) | +0.04 (36) | −0.03 | — |
| `KR_EXPORTS` | +2.11 (36) | +0.40 (36) | −1.70 | −0.04 | −1.10 (10) | −0.15 (36) | −0.05 (36) | +0.10 | +0.06 (10) |
| `CN_CPI` | +0.45 (36) | +0.53 (36) | +0.07 | +0.05 | +0.15 (19) | +0.03 (36) | +0.01 (36) | −0.01 | −0.02 (19) |
| `CN_PPI` | +0.20 (36) | +0.02 (36) | −0.18 | −0.04 | −0.10 (19) | −0.04 (36) | +0.05 (36) | +0.09 | +0.01 (19) |
| `CN_PMI` | +0.47 (35) | +0.56 (36) | +0.08 | +0.65 | +0.15 (18) | +0.20 (36) | +0.03 (36) | −0.17 | +0.03 (18) |
| `CN_TRADE` | −0.38 (33) | +0.29 (33) | +0.67 | +0.42 | — | −0.05 (33) | +0.04 (33) | +0.09 | — |
| `IN_CPI` | +0.65 (36) | −0.30 (25) | −0.95 | −0.24 | — | −0.06 (36) | +0.10 (35) | +0.16 | +0.27 (8) |
| `ID_CPI` | — | −0.10 (35) | — | — | — | −0.04 (36) | +0.03 (36) | +0.07 | — |
| `PH_CPI` | +1.02 (16) | +1.54 (35) | +0.52 | +0.11 | — | −0.05 (36) | +0.002 (36) | +0.06 | — |
| `TH_CPI` | — | — | — | — | — | +0.06 (36) | +0.12 (36) | +0.06 | — |
| `TW_EXPORTS` | −1.09 (26) | +0.06 (34) | +1.15 | +0.02 | — | +0.01 (36) | +0.004 (36) | −0.01 | — |
| `US_FED` | — | −0.35 (24) | — | +8.59 | — | — | +0.08 (24) | — | — |
| `EA_ECB` | +0.54 (11) | — | — | — | — | −0.17 (11) | — | — | — |
| `GB_BOE` | +0.49 (16) | — | — | — | — | +0.05 (16) | — | — | — |
| `JP_BOJ` | — | — | — | — | — | — | — | — | — |
| `AU_RBA` | +2.21 (33) | +5.17 (24) | +2.96 | −2.28 | +6.20 (15) | +0.06 (33) | +0.04 (24) | −0.03 | +0.05 (15) |
| `NZ_RBNZ` | +0.14 (21) | +2.76 (21) | +2.62 | +3.86 | +3.22 (8) | −0.06 (21) | +0.25 (21) | +0.31 | +0.51 (8) |
| `CA_BOC` | +5.94 (11) | — | — | — | — | −0.04 (11) | — | — | — |
| `CH_SNB` | +5.05 (6) | +3.55 (12) | −1.50 | +1.19 | — | +0.52 (6) | +0.35 (12) | −0.17 | — |
| `NO_NORGES` | +0.19 (25) | +1.65 (19) | +1.46 | +1.75 | — | +0.30 (25) | +0.26 (23) | −0.04 | — |
| `SE_RIKS` | +2.22 (15) | +0.14 (23) | −2.08 | −2.37 | — | −0.11 (15) | −0.10 (23) | +0.01 | — |
| `KR_BOK` | −3.07 (24) | +0.96 (24) | +4.03 | +5.24 | — | +0.02 (24) | +0.06 (24) | +0.05 | — |
| `IN_RBI` | +4.28 (18) | +5.09 (12) | +0.81 | +1.30 | — | −0.03 (18) | −0.04 (18) | −0.01 | — |
| `ID_BI` | — | +1.47 (36) | — | — | +1.98 (5) | −0.01 (36) | +0.06 (36) | +0.06 | +0.15 (5) |
| `PH_BSP` | — | +0.64 (13) | — | — | — | — | +0.01 (13) | — | — |
| `TH_BOT` | — | — | — | — | — | — | −0.07 (17) | — | — |

<details>
<summary>All 47 front-end slopes by policy cycle, VIX and era · bp per SD (n)</summary>

The event country's effective rate path determines policy state. High VIX means the last close exceeded its trailing 252-close median. These are marginal splits. Unknown prior states need not enter any column of the corresponding split.

| Event | Hiking | Hold | Cutting | High VIX | Low VIX | 2012–19 | 2020–26 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `US_CPI` | +3.86 (61) | +1.00 (87) | +0.14 (30) | +2.82 (80) | +1.09 (98) | +0.23 (96) | +2.75 (82) |
| `US_CORE_CPI` | +4.01 (61) | +0.90 (87) | +0.42 (30) | +1.89 (80) | +1.03 (98) | +0.55 (96) | +2.24 (82) |
| `US_NFP` | +1.82 (61) | +3.72 (87) | +0.03 (31) | +0.17 (83) | +2.47 (96) | +2.07 (96) | +0.15 (83) |
| `US_CORE_PCE` | +1.35 (61) | −0.04 (86) | +0.50 (30) | +0.80 (77) | +0.62 (100) | +0.17 (95) | +1.30 (82) |
| `US_RETAIL` | +0.06 (60) | +1.20 (89) | +0.09 (30) | +0.20 (80) | +0.63 (99) | +0.61 (96) | +0.17 (83) |
| `US_ISM` | +2.76 (61) | +2.14 (88) | +1.19 (31) | +2.01 (84) | +2.35 (96) | +1.91 (96) | +2.44 (84) |
| `EA_HICP` | −0.42 (26) | +0.33 (100) | +0.25 (54) | +0.34 (80) | +0.05 (100) | +0.19 (96) | +0.28 (84) |
| `GB_CPI` | +5.57 (38) | +1.23 (105) | +2.47 (36) | +1.83 (81) | +2.94 (98) | +1.44 (96) | +3.71 (83) |
| `GB_SERVICES` | — | +17.32 (5) | +4.03 (23) | +4.88 (20) | −0.73 (9) | — | +4.42 (29) |
| `GB_PAY` | +3.58 (38) | +0.45 (96) | −0.34 (36) | +0.02 (81) | +1.38 (89) | +0.32 (87) | +0.80 (83) |
| `GB_UNEMP` | −0.34 (38) | −0.20 (105) | −0.02 (36) | +0.05 (84) | −0.46 (95) | +0.08 (96) | −0.20 (83) |
| `JP_TOKYO_CPI` | −0.06 (29) | +0.01 (103) | — | +0.16 (77) | +0.05 (102) | +0.12 (96) | +0.06 (83) |
| `JP_CPI` | +0.13 (27) | +0.02 (105) | — | −0.06 (78) | −0.004 (101) | −0.15 (96) | +0.06 (83) |
| `AU_CPI_M` | +7.28 (21) | +6.09 (9) | +3.67 (12) | +5.64 (21) | +5.86 (21) | — | +5.82 (42) |
| `AU_CPI_Q` | +7.20 (11) | +2.89 (23) | +2.31 (25) | +3.33 (27) | +3.19 (32) | +3.57 (31) | +3.40 (28) |
| `AU_EMP` | +3.19 (34) | +1.40 (68) | +1.16 (74) | +0.92 (80) | +2.01 (96) | +2.63 (93) | +0.68 (83) |
| `AU_UNEMP` | −3.67 (34) | −2.26 (68) | −0.38 (74) | −0.41 (80) | −2.68 (96) | −2.30 (93) | −0.39 (83) |
| `NZ_CPI` | +3.77 (11) | +1.40 (22) | +4.70 (17) | +3.32 (22) | +1.80 (28) | +2.35 (27) | +2.88 (23) |
| `NZ_UNEMP` | −5.36 (11) | −3.77 (23) | −1.51 (17) | −1.46 (24) | −4.75 (27) | −1.46 (27) | −5.07 (24) |
| `CA_CPI` | +1.47 (45) | +1.14 (93) | +1.03 (41) | +0.94 (82) | +1.58 (97) | +0.76 (96) | +1.82 (83) |
| `CA_EMP` | +1.61 (46) | +1.92 (92) | +0.32 (42) | +0.32 (83) | +2.54 (97) | +1.56 (96) | +0.39 (84) |
| `KR_CPI` | +1.26 (40) | +0.03 (72) | +0.11 (66) | +0.55 (84) | +0.07 (94) | +0.35 (95) | +0.35 (83) |
| `KR_EXPORTS` | +0.41 (42) | +1.22 (64) | +0.15 (65) | +0.40 (82) | +0.69 (89) | +0.61 (87) | +0.51 (84) |
| `CN_CPI` | — | +0.43 (107) | −0.10 (71) | +0.07 (80) | +0.40 (100) | +0.41 (96) | +0.11 (84) |
| `CN_PPI` | — | +0.24 (107) | +0.08 (71) | +0.15 (80) | +0.17 (100) | +0.38 (96) | −0.03 (84) |
| `CN_PMI` | — | +0.50 (101) | −0.02 (69) | +0.01 (80) | +0.40 (91) | +0.55 (90) | −0.05 (81) |
| `CN_TRADE` | — | +0.33 (105) | +0.32 (65) | +0.57 (69) | +0.03 (103) | +0.32 (95) | +0.36 (77) |
| `IN_CPI` | +1.56 (29) | +0.48 (49) | +0.69 (64) | +1.68 (66) | +0.17 (76) | +1.24 (71) | +0.43 (71) |
| `ID_CPI` | +0.27 (18) | — | −0.19 (16) | −0.16 (16) | −0.05 (21) | — | −0.10 (37) |
| `PH_CPI` | +1.15 (25) | +1.86 (5) | +1.55 (21) | +1.89 (18) | +0.90 (33) | — | +1.41 (51) |
| `TH_CPI` | — | — | — | — | — | — | — |
| `TW_EXPORTS` | −0.65 (24) | −0.07 (36) | — | −0.34 (26) | −0.06 (34) | — | −0.15 (60) |
| `US_FED` | — | −0.63 (11) | — | −0.35 (18) | — | — | −0.75 (36) |
| `EA_ECB` | +0.84 (15) | −0.60 (51) | −1.20 (37) | −5.87 (47) | +0.14 (56) | −0.67 (70) | +1.01 (33) |
| `GB_BOE` | +0.44 (23) | — | — | — | +0.49 (29) | — | +0.39 (38) |
| `JP_BOJ` | — | — | — | — | — | — | — |
| `AU_RBA` | +2.20 (28) | +5.82 (61) | +4.32 (63) | +2.03 (67) | +4.42 (85) | +4.60 (84) | +2.30 (68) |
| `NZ_RBNZ` | +1.87 (17) | +2.83 (39) | +3.64 (30) | +2.58 (37) | +3.35 (49) | +3.95 (44) | +1.92 (42) |
| `CA_BOC` | +5.63 (25) | +2.54 (28) | +1.48 (24) | +4.45 (37) | +2.91 (40) | +2.00 (42) | +5.99 (35) |
| `CH_SNB` | +5.05 (6) | +13.24 (5) | −3.68 (7) | — | +4.13 (11) | — | +4.03 (18) |
| `NO_NORGES` | +0.33 (23) | +2.66 (48) | +1.89 (21) | +1.48 (44) | +1.58 (48) | +2.37 (44) | +0.57 (48) |
| `SE_RIKS` | +1.27 (16) | +0.38 (40) | +1.99 (35) | +0.42 (43) | +0.93 (48) | +0.40 (48) | +1.39 (43) |
| `KR_BOK` | −2.75 (26) | +1.51 (58) | +1.50 (55) | −0.17 (58) | +2.24 (81) | +1.91 (83) | +0.42 (56) |
| `IN_RBI` | +5.24 (15) | +2.11 (30) | +7.03 (31) | +4.39 (37) | +6.35 (39) | +6.61 (42) | +4.10 (34) |
| `ID_BI` | +0.78 (16) | — | +1.92 (17) | +0.99 (22) | +2.67 (15) | — | +1.46 (37) |
| `PH_BSP` | +0.63 (13) | — | +0.66 (10) | +0.28 (9) | +0.95 (15) | — | +0.68 (24) |
| `TH_BOT` | — | — | — | — | — | — | — |

</details>

<details>
<summary>Horizon and sign diagnostics · all 47 domestic front-end series</summary>

All pooled primary D0, D1, D5 and D20 coefficients measure a +1 SD surprise from the same pre-event observation. Positive and negative columns are separate D0 slopes with their own intercepts. Hit is the fraction of nonzero shocks whose fitted response sign matched the realized move. It is in-sample. The last three columns give eligible count, average signed D0-to-D5 change in bp, and extension share. Those use nonzero raw surprises with nonflat D0. See the label before interpreting them.

| Event | D0 | D1 | D5 | D20 | Positive | Negative | R² | Hit | Drift n | Mean | Extend | Label |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `US_CPI` | +1.68 | +1.79 | +1.33 | +3.08 | +0.18 | +0.12 | 7.7% | 50.9% | 88 | −0.28 | 42.0% | NONE |
| `US_CORE_CPI` | +1.51 | +1.55 | +1.52 | +2.86 | −2.31 | −3.17 | 6.4% | 57.1% | 95 | −0.42 | 38.9% | NONE |
| `US_NFP` | +0.26 | +0.23 | +0.12 | −0.02 | +0.03 | −0.09 | 1.2% | 61.9% | 156 | +0.03 | 44.9% | NONE |
| `US_CORE_PCE` | +0.67 | +0.83 | +1.28 | +0.64 | +0.71 | −1.98 | 2.7% | 46.5% | 56 | +0.57 | 48.2% | NONE |
| `US_RETAIL` | +0.31 | +0.02 | +0.28 | −0.17 | +0.03 | +0.02 | 0.7% | 49.1% | 134 | +0.28 | 39.6% | NONE |
| `US_ISM` | +2.14 | +2.24 | +2.05 | +3.53 | +0.43 | +2.93 | 14.4% | 58.7% | 149 | −0.23 | 47.0% | NONE |
| `EA_HICP` | +0.23 | +0.76 | +1.53 | +1.49 | +0.47 | −0.21 | 0.6% | 49.6% | 117 | −0.31 | 51.3% | NONE |
| `GB_CPI` | +2.54 | +2.76 | +2.85 | +3.90 | +2.46 | +1.01 | 19.2% | 74.0% | 131 | −0.67 | 43.5% | NONE |
| `GB_SERVICES` | +4.42 | +4.34 | +4.83 | +4.17 | +0.80 | +6.81 | 39.9% | 69.2% | 34 | +0.45 | 44.1% | NONE |
| `GB_PAY` | +0.69 | +0.63 | +1.11 | +0.82 | +0.19 | −0.15 | 2.3% | 62.8% | 126 | +0.49 | 51.6% | NONE |
| `GB_UNEMP` | −0.07 | −0.34 | −0.70 | −0.56 | +3.66 | +0.36 | <0.1% | 53.3% | 107 | −0.70 | 45.8% | NONE |
| `JP_TOKYO_CPI` | +0.10 | +0.21 | −0.05 | −0.13 | −0.12 | +0.19 | 0.6% | 39.4% | 94 | +0.29 | 42.6% | NONE |
| `JP_CPI` | −0.03 | −0.01 | +0.02 | +0.02 | −0.19 | +0.56 | 0.1% | 38.6% | 63 | −0.08 | 42.9% | NONE |
| `AU_CPI_M` | +5.82 | +6.06 | +9.33 | +9.83 | −2.62 | +3.47 | 24.9% | 78.9% | 46 | −0.19 | 63.0% | NONE |
| `AU_CPI_Q` | +3.15 | +4.27 | +6.31 | +8.98 | +1.66 | +3.14 | 19.6% | 66.7% | 50 | +1.22 | 62.0% | NONE |
| `AU_EMP` | +1.41 | +1.29 | +0.71 | −0.84 | +1.25 | +0.81 | 7.1% | 58.9% | 172 | −0.34 | 48.3% | NONE |
| `AU_UNEMP` | −0.71 | −0.65 | −0.68 | −0.65 | −1.38 | −0.11 | 3.4% | 64.8% | 122 | −0.11 | 48.4% | NONE |
| `NZ_CPI` | +2.58 | +3.51 | +2.59 | +3.70 | +2.16 | +1.21 | 36.1% | 79.5% | 42 | +0.36 | 45.2% | NONE |
| `NZ_UNEMP` | −2.84 | −3.28 | −3.65 | +0.07 | −4.99 | −0.12 | 19.5% | 70.7% | 40 | −1.02 | 37.5% | NONE |
| `CA_CPI` | +1.25 | +1.70 | +0.96 | +2.34 | −0.45 | +1.53 | 8.6% | 54.4% | 112 | −0.89 | 43.8% | NONE |
| `CA_EMP` | +0.60 | +0.67 | +0.35 | +0.74 | +0.17 | +0.43 | 4.3% | 64.4% | 160 | −1.11 | 41.2% | NONE |
| `KR_CPI` | +0.30 | +0.85 | +1.79 | +2.75 | +1.20 | +1.20 | 0.8% | 46.9% | 125 | +0.26 | 50.4% | NONE |
| `KR_EXPORTS` | +0.56 | +0.59 | +0.86 | +1.50 | +0.04 | +1.52 | 2.1% | 52.7% | 164 | −0.72 | 44.5% | NONE |
| `CN_CPI` | +0.25 | +0.40 | +0.45 | +0.28 | +0.05 | −0.01 | 0.9% | 54.3% | 136 | +1.12 | 54.4% | NONE |
| `CN_PPI` | +0.18 | +0.08 | +0.37 | −0.69 | +0.02 | +0.13 | 0.6% | 52.0% | 148 | +1.06 | 52.0% | NONE |
| `CN_PMI` | +0.08 | +0.13 | +0.72 | +1.31 | +0.15 | +0.02 | 0.3% | 56.6% | 135 | +1.29 | 61.5% | NONE |
| `CN_TRADE` | +0.32 | +0.43 | +0.75 | +1.88 | +0.15 | +1.10 | 2.4% | 52.3% | 167 | +1.59 | 57.5% | NONE |
| `IN_CPI` | +0.73 | +1.17 | +1.76 | +3.10 | +0.62 | +1.49 | 1.5% | 56.8% | 145 | −0.70 | 51.7% | NONE |
| `ID_CPI` | −0.10 | +0.14 | +2.26 | +2.00 | +0.27 | −0.28 | 0.5% | 44.4% | 35 | +1.73 | 40.0% | NONE |
| `PH_CPI` | +1.41 | +1.07 | +4.50 | +12.58 | +2.65 | +0.69 | 21.8% | 44.7% | 47 | +4.21 | 66.0% | NONE |
| `TH_CPI` | — | — | — | — | — | — | — | — | 0 | — | — | NONE |
| `TW_EXPORTS` | −0.15 | −0.07 | +0.07 | −0.78 | +0.63 | −1.53 | 0.6% | 48.3% | 57 | +0.01 | 52.6% | NONE |
| `US_FED` | −0.75 | −0.79 | +0.88 | −7.47 | — | — | 0.5% | 100.0% | 2 | +5.50 | 50.0% | NONE |
| `EA_ECB` | +0.04 | +0.49 | +0.52 | −1.40 | — | — | <0.1% | 40.0% | 6 | +1.93 | 50.0% | NONE |
| `GB_BOE` | +0.37 | +1.20 | +0.45 | −2.80 | — | — | 0.3% | 100.0% | 4 | +3.58 | 75.0% | NONE |
| `JP_BOJ` | — | — | — | — | — | — | — | — | 3 | −5.70 | 33.3% | NONE |
| `AU_RBA` | +2.61 | +2.54 | +4.78 | +1.81 | +0.34 | +6.77 | 30.7% | 100.0% | 16 | +3.13 | 50.0% | NONE |
| `NZ_RBNZ` | +3.02 | +3.19 | +3.04 | +2.87 | — | +5.01 | 14.2% | 77.8% | 10 | −0.90 | 20.0% | NONE |
| `CA_BOC` | +3.78 | +4.05 | +3.48 | +4.76 | — | — | 29.7% | 100.0% | 7 | +1.71 | 42.9% | NONE |
| `CH_SNB` | +4.03 | +7.46 | +8.82 | +3.70 | — | — | 13.4% | 50.0% | 5 | +1.42 | 60.0% | NONE |
| `NO_NORGES` | +1.49 | +1.74 | +2.94 | +3.47 | +1.07 | −2.05 | 8.9% | 75.0% | 13 | −0.48 | 53.8% | NONE |
| `SE_RIKS` | +0.48 | +0.56 | +0.82 | +1.29 | −0.14 | −1.79 | 4.6% | 92.9% | 14 | +3.99 | 64.3% | NONE |
| `KR_BOK` | +1.11 | +1.20 | +0.94 | +1.37 | −3.17 | −0.76 | 3.4% | 70.0% | 10 | +0.12 | 60.0% | NONE |
| `IN_RBI` | +5.67 | +6.36 | +4.78 | +6.69 | +18.17 | +3.26 | 36.0% | 83.3% | 20 | −1.91 | 45.0% | NONE |
| `ID_BI` | +1.46 | +3.21 | +6.38 | +10.65 | — | +1.06 | 27.9% | 77.8% | 9 | +7.85 | 77.8% | NONE |
| `PH_BSP` | +0.68 | +1.42 | +4.14 | +7.41 | — | — | 9.6% | 100.0% | 5 | +13.80 | 100.0% | NONE |
| `TH_BOT` | — | — | — | — | — | — | — | — | 0 | — | — | NONE |

</details>

## US spillovers

**Watch the currency leg first.** Over the last three years a +1 SD US core CPI surprise coincided with −0.29% EUR (t = −3.24) and −0.18% JPY (t = −1.83). A +1 SD payroll surprise coincided with −0.31% EUR and −0.30% JPY. Australian two-year and Korean three-year payroll sensitivities over the same period had absolute t below 0.25. Local closes, weekend carry and the next session's data can obscure the immediate move.

Each entry is **front bp / local FX % / equity %**. D0 uses the destination market clock. Rates for Norway and Korea are three-year. Joint splits elsewhere in the CSV use US policy for US news. CPI components coincide and must not be added. The full-sample payroll coefficient is dominated by a single shock. One nonzero scaled Fed observation at most supports each destination. Even when reported, those Fed coefficients cannot reliably separate a decision from guidance.

**Last three years**

| Destination | Headline CPI | Core CPI | Payrolls | Fed upper bound |
| --- | ---: | ---: | ---: | ---: |
| Euro area | +0.76 / −0.25 / −0.27 | +1.02 / −0.29 / −0.28 | +0.71 / −0.31 / −0.15 | +0.08 / −0.10 / −0.53 |
| United Kingdom | +1.97 / −0.23 / −0.25 | +1.28 / −0.30 / −0.19 | +1.45 / −0.37 / −0.25 | −0.52 / −0.17 / −0.20 |
| Japan | +0.93 / −0.32 / +0.26 | +0.73 / −0.18 / +0.05 | +1.08 / −0.30 / +0.13 | −0.13 / +0.15 / −0.44 |
| Australia | +1.56 / −0.47 / −0.07 | +1.00 / −0.45 / +0.05 | +0.05 / −0.46 / +0.11 | −1.35 / −0.23 / −0.14 |
| New Zealand | +1.88 / −0.46 / +0.17 | +1.32 / −0.44 / +0.23 | +0.19 / −0.49 / +0.22 | −0.42 / −0.18 / −0.13 |
| Canada | +2.09 / −0.25 / −0.10 | +2.39 / −0.28 / +0.03 | +1.44 / −0.32 / −0.19 | −0.28 / −0.09 / +0.06 |
| South Korea | +1.16 / −0.13 / −0.67 | +0.77 / −0.12 / −0.68 | −0.47 / −0.29 / +0.15 | −0.26 / +0.05 / −0.03 |
| China | +0.24 / −0.05 / −0.15 | −0.02 / −0.02 / −0.20 | −0.19 / −0.01 / −0.42 | −0.81 / −0.06 / −0.22 |
| India | +0.65 / +0.05 / −0.12 | +0.15 / +0.01 / +0.04 | +2.24 / +0.10 / −0.09 | +0.23 / −0.04 / −0.05 |
| Indonesia | +0.61 / −0.11 / −0.004 | −0.05 / −0.07 / −0.16 | +0.33 / −0.18 / +0.15 | +0.85 / −0.20 / −0.31 |
| Philippines | +1.19 / −0.01 / −0.19 | +1.97 / −0.04 / +0.08 | −0.01 / −0.05 / −0.02 | +3.10 / −0.09 / −0.18 |
| Thailand | — / −0.21 / +0.004 | — / −0.21 / +0.16 | — / −0.16 / +0.03 | — / −0.08 / −0.38 |
| Taiwan | +0.14 / −0.04 / −0.08 | −0.63 / −0.05 / −0.32 | −0.16 / +0.04 / +0.45 | +0.01 / −0.06 / −0.32 |
| Switzerland | −0.33 / −0.30 / −0.24 | −0.25 / −0.32 / −0.13 | −0.58 / −0.35 / −0.26 | −1.31 / +0.03 / −0.21 |
| Norway | +2.62 / −0.44 / −0.30 | +0.94 / −0.41 / −0.20 | +1.25 / −0.54 / −0.08 | −1.03 / −0.29 / −0.17 |
| Sweden | −0.07 / −0.42 / −0.26 | +0.29 / −0.43 / −0.34 | +0.21 / −0.48 / −0.05 | +0.32 / −0.13 / −0.45 |

<details>
<summary>Full-sample D0 spillover slopes · 2012 through the cutoff</summary>

| Destination | Headline CPI | Core CPI | Payrolls | Fed upper bound |
| --- | ---: | ---: | ---: | ---: |
| Euro area | +0.26 / −0.09 / −0.06 | +0.09 / −0.14 / −0.07 | −0.02 / −0.02 / +0.11 | +0.05 / −0.08 / −0.51 |
| United Kingdom | +0.72 / −0.11 / +0.09 | +0.46 / −0.14 / +0.08 | +0.10 / +0.02 / +0.06 | −0.90 / −0.16 / −0.20 |
| Japan | +0.09 / −0.15 / −0.17 | +0.08 / −0.12 / +0.04 | +0.02 / −0.03 / +0.02 | −0.15 / +0.18 / −0.46 |
| Australia | +0.64 / −0.13 / −0.16 | +0.28 / −0.19 / −0.06 | +0.07 / +0.01 / +0.04 | −1.38 / −0.21 / −0.14 |
| New Zealand | +0.84 / −0.13 / −0.11 | +0.94 / −0.14 / −0.10 | +0.91 / +0.02 / +0.08 | −0.58 / −0.15 / −0.10 |
| Canada | +1.01 / −0.05 / −0.07 | +1.04 / −0.06 / −0.02 | +0.15 / +0.01 / +0.06 | −0.72 / −0.08 / +0.07 |
| South Korea | +0.49 / −0.05 / −0.18 | +0.31 / −0.07 / −0.14 | +0.05 / +0.03 / −0.02 | −0.37 / +0.09 / −0.03 |
| China | +0.26 / −0.04 / −0.01 | +0.06 / −0.03 / +0.12 | +0.09 / +0.01 / −0.01 | −0.82 / −0.04 / −0.19 |
| India | +1.02 / −0.01 / −0.16 | +0.60 / −0.08 / −0.06 | +0.07 / −0.004 / −0.05 | +0.12 / −0.04 / −0.04 |
| Indonesia | +0.78 / −0.07 / −0.12 | +0.05 / −0.08 / −0.08 | +0.43 / −0.01 / +0.03 | +0.75 / −0.19 / −0.24 |
| Philippines | +1.81 / −0.02 / −0.06 | +2.51 / −0.01 / +0.04 | +0.03 / −0.01 / −0.01 | +2.98 / −0.09 / −0.14 |
| Thailand | — / −0.08 / −0.14 | — / −0.08 / −0.05 | — / +0.002 / −0.02 | — / −0.05 / −0.29 |
| Taiwan | +0.37 / −0.02 / −0.15 | −0.13 / −0.02 / −0.11 | −0.09 / +0.01 / +0.03 | −0.03 / −0.05 / −0.31 |
| Switzerland | +0.13 / −0.10 / −0.01 | +0.13 / −0.15 / −0.01 | −0.004 / −0.03 / +0.03 | −1.26 / +0.03 / −0.20 |
| Norway | +0.82 / −0.12 / −0.12 | +0.54 / −0.16 / −0.08 | +0.10 / +0.01 / +0.06 | −0.91 / −0.25 / −0.16 |
| Sweden | +0.25 / −0.13 / +0.004 | +0.41 / −0.18 / −0.07 | +0.02 / −0.01 / +0.07 | +0.13 / −0.10 / −0.42 |

</details>

## Where the estimates can mislead

### What was observed

- [Coverage](coverage.csv) spans 7,074 timed targets, including simultaneous components separately, plus 1,008 warm-up records. 6,840 have usable forecasts (96.7%), of which 830 pass the strict test (12.1%). The other 6,010 are retrospective. Of 514 pooled primary D0 cells, 501 have a one-SD slope. Missing cells remain in the file. [Seven untimed releases](excluded_events.csv) are all in 2011.
- [C02](https://github.com/mayank201181/Claudemacrotrades/tree/bf10242f71adf091f915c10e1e787cf5e51f063e/research/c02/consensus) supplied 250 verified archive pins. We reproduced 228 overlapping UK pre-release records before applying C03's final clock and target filters. There are 850 [calendar files](code/pre_sources.md) plus four sidecars, 3,993 qualifying snapshot candidates and 1,177 distinct calendar clocks before matching. Only one strict quote falls in development. Git timestamps establish file revisions. They do not establish the field's first availability or a survey submission deadline.
- Competing eligible values differ on 200 of 830 strict releases. The chosen quote and the retrospective archive disagree on 134 of 829 overlaps. The latest eligible observation wins. Replacing an archive quote can change both today's surprise and subsequent SDs. The strict subset and primary panel overlap, so agreement is a robustness check with a different time mix.
- [The dated article review](code/supplements.md) adds 242 survey records and 22 outcomes without point surveys. Of the 7,074 timed targets, 4,379 carry the `calendar_first_proxy` tag. Other dated evidence ranges from official vintages to later snapshots. Historical revision risk remains material for the earnings and unemployment series. Closing-time estimates also matter, particularly for Indonesia.

### Vintages, clocks and co-releases

- [US vintage checks](us_first_prints.csv) cover 1,057 observations including warm-up. On 8 May 2020 the published CES change was −20,537k and differencing the archived employment levels implied −20,500k. The direct first-release change wins. [Canada](code/g10_sources.md) on 8 August 2014 uses the first +0.2k jobs figure ahead of the corrected +41.7k. The [September 2019 HICP flash](code/flash_sources.md) was 0.9%, later 0.8%. [India](code/asia_sources.md) withheld two pandemic headlines. A March revision never becomes April news.
- [A15](../../astra_tasks/A15_event_reaction_database.md) applies separately to every mark. Use the last strictly earlier and first strictly later observed price. Skip ties and reject gaps over seven days. [Timing checks](timing_audit.csv) cover 56 exact ties in the full audit, with selected cases in the file. D0, D1, D5 and D20 have 75,935, 75,824, 75,543 and 74,651 usable event–asset windows across all timed primary releases before the survey requirement.
- [Daily closes and fixings](code/markets_sources.md) are not executable release prices. H.10 is New York noon. IDR and PHP use the ECB reference cross. For US afternoon decisions, these normally react in the following day's fixing. The [yield clocks](code/rates_sources.md) include local proxies. DXY and physical Brent use 21:00 UTC because only dates are available. The Brent assessment can in practice precede a US afternoon decision. VIX uses the regular or shortened Cboe close.
- The policy surprise is decision less same-instrument survey. The statement and conference belong to the same event. A mark may fall before the conference. No separate communication shock was estimated. Measured absolute moves at consensus include other news, revisions and positioning. A scheduled decision that matches economists can still surprise a probabilistically priced market.
- Each regression uses one survey error and an intercept. Correlated releases, revisions, concurrent foreign decisions and the longer windows defeat clean causal attribution. Daily data cannot establish the first intraday reaction, a barrier touch or the realized price obtainable after entry. Conditional t-statistics and slope changes are descriptive and have no multiple-testing label.

## Sources wanted

1. **Thailand and the shorter Asian histories.** ThaiBMA, Bank of Thailand and AsianBondsOnline were outside the direct download allowlist. A public Git LFS short-curve source and an OECD financial-market request returned 403. There is no daily Thai front series. The Thai ten-year series is incomplete. Direct histories from RBNZ, BoC, SNB, Norges, Riksbank, BoK, ChinaBond, RBI or FBIL, PHEI, PDEx and TPEx would improve coverage and timing verification. The largest gaps are early Indonesia, Philippines and Taiwan, late Norway and India, and several New Zealand periods.
2. **Original yields, prices and precise fixes.** BoE IADB, bulk gilt and MPC date pages returned 403. Direct FRED and ALFRED requests returned 503. A Cboe CSV redirected outside the allowed hosts. Stooq's index export returned 404 and an alternate ECB market-rate query gave no usable series. Yahoo initially rate-limited a request. Its SET and PSEi histories held only a snapshot. Public index archives supply both series. Exact DXY and Brent cutoffs, auction times, early closes and official intraday observations would improve identification.
3. **Contemporaneous survey editions.** UK services CPI before late 2023, older payroll and Asia survey snapshots, time-stamped panel counts, contributors, quote validity and publication deadlines are the priorities. Direct Investing and Trading Economics history downloads were outside the allowlist. Commit search for Japanese releases encountered a secondary limit. Without the older vintages a strict-panel development test is infeasible.
4. **Original release clocks.** Direct historical downloads from NBS and China Customs, Korean statistics and trade agencies, MoSPI, RBI, BPS, BI, PSA, BSP, TPSO, BoT and Taiwan MoF were outside the allowlist. Archived public issuer releases, indexed reports and exchange calendars supply partial evidence. Original wire times for exceptional meetings, a fixed BI or BoJ release time when announced, and reliable 2027 calendars remain useful. No blocked host was bypassed.

### Audit trail

- [Registration](https://github.com/mayank201181/Claudemacrotrades/commit/93ec0813c7034db5bcb2ba0fbe87edf130480a0b) at 00:01:53 UTC on 15 December. [Input and development seal](https://github.com/mayank201181/Claudemacrotrades/commit/905b905c99764cb05b0eba8a227c3248bfc7c660) preceded the [single holdout pass](receipt.json) from 01:36:09 to 01:36:40 UTC. The separate [start witness](holdout.started.json) records the Git tree and seal hash. [Checks](checks.csv) verify all candidate keys, the two BH families, the label gates and all saved development rows.
- Two independently downloaded caches matched across 17 normalized input and study files. The independent development calculation covered 90 event–asset–panel–window combinations. [Live refresh](refresh_receipt.json) took 6.35s including startup. All 18 events matched the same-clock offline run excluding feed names. [Rebuild and reading guide](README.md) · [Data contract](upcoming.schema.json).
- [Source register](event_sources.csv) · [G10](code/g10_sources.md) · [Asia](code/asia_sources.md) · [Flash HICP](code/flash_sources.md) · [Strict captures](code/pre_sources.md) · [Article register](code/supplements.md) · [Forward polls](code/forward_polls.csv) · [Market pricing](code/pricing_evidence.csv) · [Sovereigns](code/rates_sources.md) · [FX and indices](code/markets_sources.md). C01 evidence includes public meeting dates and additional rate cross-checks from [InterestRateDecision.com](https://interestratedecision.com/).
