1. **Tokyo looked late for about an hour.** After large Nasdaq 100 days, the Nikkei added 0.220 normal days net from the cash open across 432 dates, grade A. On 56 recent dates, 97.6% of the mean gross continuation came by 10:00 Tokyo. The rest averaged −0.019 net.
2. **Asia had already priced 95.9% of the five-session response at the open.** On 1,643 New York shock dates the Asian day added 0.019 gross and lost 0.138 after costs. None of the six broad state splits covered costs.
3. **Taiwan equities were persistently late.** TAIEX ranked fourth through 2018 and third since, with 38.3% of its full-sample response after the open. The overall ranking did not persist. The rank correlation was −0.16.
4. **Missing the opening forecast rarely meant easy catch-up.** Only 6.1% of large undershoots closed by the first local close. By the fifth subsequent close 50.9% had crossed at least once, but just 29.2% had the target itself through the original forecast at that endpoint.
5. **The stronger directional link ran from Korea to US cash equities.** The S&P 500 moved 0.219 normal sessions net in the forecast direction after big KOSPI days. With the markets reversed, KOSPI faded after its open and continuation lost 0.343 net.

## How much was left in Singapore?

The direct sample uses US 10-year yields, S&P 500, SOX, Nasdaq 100, DXY, spot gold and VIX against 18 markets with an opening observation. Each New York date gets one vote. Source dates run from 15 February 2001 to 10 December 2026 after calibration and filters. Individual histories differ. The pooled result describes a changing mix of markets.

Every move below is in the receiving market's normal days unless labelled otherwise. Positive means along the direction predicted by the trailing 250-session beta. The prior 21 sessions set the scale. The open is measured from the last local close. Day one is the session that receives the shock. The fifth close is D+4. The next five start at the first close and end at D+5.

| Same paths to the fifth close | Dates | At open | First close | Fifth close | Share at open | After open, net to fifth close |
|---|---:|---:|---:|---:|---:|---:|
| Direct | 1,643 | +0.414 | +0.434 | +0.432 | 95.9% | −0.140 |
| Through 2018 | 1,118 | +0.400 | +0.413 | +0.430 | 92.9% | −0.113 |
| From 2019 | 524 | +0.445 | +0.476 | +0.435 | 102.4% | −0.197 |
| Equities | 1,638 | +0.337 | +0.360 | +0.363 | 92.8% | −0.074 |
| FX | 1,641 | +0.507 | +0.511 | +0.489 | 103.7% | −0.265 |
| Including timed proxies | 1,831 | +0.381 | +0.398 | +0.379 | 100.4% | −0.161 |

- **95.9% is a ratio of signed means.** A reading above 100% means part of the gap subsequently reversed. Against the first close the share was 95.5%. One date straddles the two periods. The split since 2019 matters. Equities gave back part of the gap, with 123.1% already in the open. FX contributed later, with 91.9% already in.
- **Most liquid FX adjustment preceded the Singapore morning.** For USD against JPY, CNH, SGD and AUD, the average move from the previous 17:00 Singapore was +0.565 by 17:00 New York. Only +0.024 followed by 08:00 Singapore and +0.004 during 08:00–17:00, or −0.106 net. All three marks were available on 1,510 shock dates. THB has only the Singapore split here.
- **The day barely differed from controls.** The direct day made +0.019 before a 0.158 round trip. It missed matched days by 0.002 net on 1,640 dates with controls. Even before fees, the next session added only +0.009 and the next five combined −0.005. After fees those legs were −0.181 and −0.194. Each endpoint uses all valid observations, so its constituents can differ slightly from the common-path table.
- The [prior work](prior_research.csv) points to rapid international repricing. The strongest departure is the Japanese cash-index print. The independent hourly check sharply narrows that exception. These data measure prices and scheduled news. They do not identify investor positioning or a live consensus.

![Open and fifth-close response for 18 markets](01_absorption.png)

## Which links survived?

The table gives gross moves and the cost and net for the first session. Later columns start at the first close. The [220-pair grid](pairs.csv) includes all periods, raw sign responses, separate endpoint counts, weak denominators and missing marks. [All tests](tests.csv) put costs beside each forward horizon.

| Source → target | Dates | Gap | Day | Cost | Net | Grade | Next | Next five | Share at open to fifth close |
|---|---:|---:|---:|---:|---:|:---:|---:|---:|---:|
| Nasdaq 100 → Nikkei | 432 | +0.776 | +0.268 | 0.049 | +0.220 | A | −0.059 | −0.027 | 73.0% |
| SOX → Nikkei | 271 | +0.758 | +0.295 | 0.048 | +0.247 | A | −0.009 | −0.029 | 71.9% |
| Nasdaq 100 → TOPIX | 437 | +0.766 | +0.182 | 0.064 | +0.119 | A | −0.024 | −0.036 | 79.7% |
| VIX → Nikkei | 228 | +0.725 | +0.271 | 0.043 | +0.228 | A | +0.047 | −0.155 | 80.9% |
| SOX → TAIEX | 265 | +0.732 | +0.320 | 0.124 | +0.196 | B | +0.160 | +0.251 | 52.5% |
| S&P 500 → KOSPI | 228 | +1.143 | −0.198 | 0.145 | −0.343 | D | +0.086 | −0.063 | 123.0% |
| US 10Y → USD/JPY | 358 | +1.001 | +0.024 | 0.043 | −0.020 | C | +0.094 | +0.146 | 82.3% |
| DXY → USD/JPY | 403 | +1.191 | −0.021 | 0.045 | −0.066 | D | −0.028 | −0.032 | 99.3% |

**Seven of 126 direct pairs passed all three gates at the first print.** Four are in the table. The other three were S&P 500, Nasdaq 100 and gold into ASX 200. No direct pair with an observed open earned an unconditional A from the open through the fifth close, from the first to the next close, or from that first close through D+5.

- The [preselected Nasdaq–Nikkei check](blind_reconciliation.csv) had positive betas throughout. Net was +0.138 through 2018 on 302 dates and +0.409 since on 130. Full, early and later adjusted p-values were 0.0088, 0.0088 and 0.0099. Net stayed +0.159 without 2025 and 2026, +0.226 without 2008 and 2020 and +0.229 without carries. The separate Nasdaq close-to-close shock definition gave +0.153 net on 475 dates.
- The Nikkei was positive after 5 bp on 252/432 dates. On the 430 with comparable days, it was 251/430 (58.4%) against 47.2% for controls. The paired net advantage was +0.215. The median was +0.160 and the 10th/90th percentiles were −0.959/+1.409 on the full sample.
- **09:00 Singapore is already 10:00 Tokyo.** On identical dates from January 2024 to November 2026, the Nikkei added +0.808 gross during the day. The first hour contributed +0.788. The remaining +0.019 faced 0.039 of cost, grade C, adjusted p 0.943. Even 32 wins in 56 failed to offset average losses of 0.493 versus gains of 0.336. The 97.6% figure is a ratio of these sample means. It cannot be projected back over 432 dates.
- SOX → Nikkei was also down to −0.004 net after the first hour on 62 recent dates. The apparent S&P 500 → KOSPI reversal weakened substantially. Continuation lost 0.584 early and 0.148 later, with a later adjusted p of 0.917. D grades describe the failed original direction. They do not validate the opposite one.

## Where did the dollar, rates and commodities transmit?

**None of the 63 direct FX pairs earned an A or B on the unconditional Asian day.** None reached A in any single state. After a large New York DXY move all five positive gross continuations below fell short of costs. DXY itself contains JPY, so some overlap with USD/JPY is mechanical. The opening share alone says little about the next few hours.

| DXY → USD against | Dates | At local open | Local day | Cost | Net | Grade | Share at open to fifth close |
|---|---:|---:|---:|---:|---:|:---:|---:|
| JPY | 403 | +1.191 | −0.021 | 0.045 | −0.066 | D | 99.3% |
| AUD | 400 | +1.119 | −0.031 | 0.055 | −0.086 | D | 100.3% |
| SGD | 377 | +1.345 | +0.068 | 0.164 | −0.096 | C | 91.8% |
| CNH | 211 | +0.959 | −0.107 | 0.307 | −0.414 | D | 90.6% |
| THB | 94 | +1.005 | +0.139 | 0.266 | −0.127 | C | 126.4% |
| KRW | 348 | +0.800 | +0.117 | 0.290 | −0.174 | C | 75.2% |
| TWD | 15 | +0.536 | −0.061 | 0.718 | −0.779 | D | Weak |
| INR | 146 | +0.619 | +0.040 | 0.453 | −0.413 | C | 85.3% |
| MYR | 343 | +0.951 | +0.034 | 0.577 | −0.543 | C | 69.7% |

- DXY → IDR and PHP showed +0.677 and +0.460 at the regional close on 197 and 208 dates, signed by DXY alone. The clocks do not support domestic gaps or stable 250-session fits. The cost estimates for onshore currencies describe the underlying, without an NDF basis or fixing assumption.
- US 2Y → USD/JPY lost 0.017 net on 407 daily par shocks. With a timed two-year note future it lost 0.029 on 143 dates. Both were C. US 10Y shocks reached Japan and Australia 10Y closing assessments at +0.784 and +1.481 local units on 442 and 443 dates. The following session went against the forecast even before costs in both. The timing within the first session is unknown.
- After Brent, copper and gold shocks, USD/AUD averaged −0.121, −0.033 and −0.033 net on 196, 79 and 447 dates. The first two sources are CFDs and the third is spot. In the short futures check copper → USD/AUD turned positive at +0.323 net on 16 dates, grade C with adjusted p 0.144 and no early sample.

## Who was late, and who just had a poor opening mark?

- [Ranks by market and period](late.csv) use the signed fraction after the open through D+4. At least 20 dates and a total response of 0.10 are required. The 15 names ranked in both periods had Spearman −0.164. Adding timed proxies gave −0.086 on 14 names. Changes in coverage and source mix can move ranks.
- **ASX 200** ranked first in both periods, 64.6% after the open overall. Its staggered opening and the last accepted opening on 1 September 2023 make that rank unreliable today. There is no overlap with the recent hourly sample. From the first completed hour on 247 recent dates across the available source clocks, the mean was −0.114 net.
- **USD/TWD** ranked second at 51.6%. That rests on only 58 shock dates since August 2025 and a print reported after 09:00. The post-open move of +0.331 did not cover a 0.622 cost. **TAIEX** had 1,501 dates, with 33.5% after the open early and 50.3% later. Net to D+4 was +0.098, grade B. The early adjusted p of 0.129 missed. Its first-session net on 227 recent matched dates went from +0.188 to −0.050 after the first hour across available clocks.
- CNH fell from second to twelfth and Nifty from third to sixteenth. KRW rose from fifteenth to fifth, with domestic opens ending in September 2024. CSI 300's full-period response of +0.087 was too small to rank. IDR, PHP and the two official Asian yields lack a verified opening split.

## Does a miss get corrected?

Require a forecast of at least 0.25 normal days in magnitude. A large miss is an absolute gap from forecast of at least 1. A broken link delivers at most a quarter of forecast at the open, including a move the other way. The categories overlap. Keep the initial beta fixed. Each source date has one vote within each row, so a date can appear in different rows for different pairs.

| Direct sample | Initial miss | Crossed day one | Crossed by D+5 | Target first | Source first | Still open | Target alone through original forecast at D+5 | Target net to D+5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Large undershoot | 1.420 | 6.1% | 50.9% | 35.5% | 15.4% | 49.1% | 29.2% | −0.176 |
| Large overshoot | 1.500 | 7.3% | 44.4% | 35.1% | 9.3% | 55.6% | 28.6% | −0.534 |
| Broken | 0.937 | 15.7% | 60.6% | 47.0% | 13.6% | 39.4% | 35.0% | −0.199 |
| Opposite sign | 1.044 | 12.1% | 57.2% | 45.1% | 12.1% | 42.8% | 33.6% | −0.236 |

- The crossing print more often came from Asia. Both markets could contribute and the gap could reopen. Alternating closes give Asia the first checkpoint. A missing checkpoint censors an unresolved path. “Still open” ends at D+5. On 500 broken-link dates with both markets observed at 08:00 and 17:00 Singapore, simultaneous repricing left just 7.7% through the gap at 17:00 versus 8.8% holding the source fixed.
- **Local news made little difference to the crossing rate.** Archived releases or meetings produced 58.6% by D+5 on 558 observable dates versus 59.8% on 1,152 monitored dates with no flag. The local day averaged −0.133 versus −0.172 net. A further 750 dates had observable crossings or completed paths but inadequate calendar coverage. The archive is retrospective.
- With a schedule or release observable before the open, the source reversal averaged +0.426 net in source units on 266 dates versus +0.037 on 1,213 dates without a pre-open flag. Grade B for flagged dates. The early adjusted p was 0.834. Across all broken links the source reversal was +0.050 net, 0.019 worse than controls, and turned negative without its two best years.
- **A concrete exception was Nifty ignoring the S&P 500.** On 43 dates Nifty continued away from forecast, −1.015 net to D+5 in Indian units. The S&P reversed by +1.863 gross in US units, +1.821 after costs and +0.958 ahead of controls, grade A for attribution. Of that gross reversal, +0.670 was already in the next US cash open. The remaining +1.193 gross was +1.151 net and has no separate grade. The full reversal starts before the Indian opening signal exists.

![Which market supplied the first crossing](02_convergence.png)

## From Asia to Europe and New York

- The direct European window averaged +0.002 gross and −0.177 net on 1,355 dates. New York averaged +0.025 and −0.090 on 1,485. The [72-window grid](west.csv) contains 70 calibrated windows. The short JGB future sample gave no usable fit against US 10Y or copper in Europe. Its ten other windows had just 7–9 dates each.
- **KOSPI → S&P 500 cash was the only unconditional A in the grid.** On 212 dates, +0.254 gross less 0.035 cost left +0.219, with 115 positives. On 203 matched dates the net advantage was +0.237. The full adjusted p was 0.046. Net fell from +0.390 through 2018 to +0.100 since, with later adjusted p 0.566. Without the two best years it was +0.143.
- The beta pointed in the same direction as Korea on 146 of those 212 dates. Using just the KOSPI sign without fitting a beta gave +0.225 gross across 253 observations, including dates without a valid fit. The preceding European S&P CFD window gave −0.275 net on its separate 146-date beta sample. The clocks and instruments differ.

![Net western sessions after large Asian days](03_west.png)

## Which state mattered?

Each column below uses the preceding observation and one split at a time. High VIX or MOVE means at or above its previous 250-close median. The 60-session correlation uses S&P returns versus **negative** US 10Y yield changes. The table gives net moves on each window's own dates. State comparisons are descriptive. The grade applies to the cell, with no separate test of the difference between states.

| State | Asia day, dates | Asia day | Nasdaq → Nikkei | Asian sources → S&P cash |
|---|---:|---:|---:|---:|
| VIX high | 771 | −0.129 C | +0.354 A | +0.124 B |
| VIX low | 872 | −0.146 C | +0.097 B | −0.013 C |
| MOVE high | 678 | −0.122 C | +0.279 B | +0.090 B |
| MOVE low | 862 | −0.150 C | +0.190 A | +0.026 C |
| Equity–bond positive | 364 | −0.126 C | +0.447 A | −0.103 D |
| Equity–bond nonpositive | 1,279 | −0.141 C | +0.152 A | +0.115 A |

- The correlation split was clearest in US cash. After KOSPI shocks, net was +0.340 on 158 nonpositive-correlation dates versus −0.135 on 54 positive dates. High VIX also separated Nikkei → S&P (+0.367 A versus −0.088 D) and USD/JPY → S&P (+0.366 A versus +0.026 C). The later high-VIX cells alone missed the adjusted cut. Missing MOVE history leaves 103 direct dates unclassified.
- **What would change the conclusion?** Sustained positive returns after the first completed hour, on the same dates and after costs, would undermine the opening-price explanation. None of the 88 unconditional delayed windows passes. All lack an early hourly sample. For the broad Asian day, dropping its best two years gave −0.148, dropping 2008 and 2020 gave −0.141, and removing each asset class in turn gave −0.231 to −0.079.
- The family includes opening information, daily proxies, overlapping states, horizons and controls. A requires both full and early adjusted p ≤0.10, positive net in each adequately populated period and a positive matched advantage with coverage. The later adjusted p is reported separately. A grade on an index print is evidence about timing. It does not establish an available fill.

## Latest New York close

**No observed shock reached 2.0** on 18, 21, 22, 23 or 24 December 2026 as of 17:00 New York on 24 December (06:00 Singapore on 25 December). The largest observed absolute reading was VIX at −1.528 on 18 December. The [snapshot](today.json) has 48 of 50 primary readings. US 2Y is a daily par change and the 24th was unreleased. Copper lacked a complete prior scale on the 18th. The separate note future had no usable z that week. All 45 further daily checks were below threshold. No target or analogue rows were triggered.

[Clocks, costs and file guide](README.md) · [Frozen specification](frozen.md) · [Coverage, corrections and independent check](completeness.md) · [Thin samples](thin.csv)
