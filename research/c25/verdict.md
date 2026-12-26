**After moves of at least four normal days, 31.7% fully retraced within ten sessions.** A random walk gives 13.3% at prior volatility and 32.3% at the volatility that followed.<br>
**In 48.3% of those retracements, the market first extended another normal day.** From the close, the full touch earns A and the test of which barrier hit first earns C.<br>
**Following all shocks for five sessions lost 0.063N from the close and 0.070N from the open after cost.** Of six sign and size groups, only 3–4N rises earned A on the five-day mean at both entries.<br>
**Realised vol rose.** The next 21 sessions ran at 1.255× prior RV. On the smaller sample with implied marks, RV was 0.867× IV. Ordinary days had much the same implied cushion.<br>
**Managed FX showed no extra tendency to fade.** Five-session fade rates at the New York close were 48.1% for five managed pairs and 49.1% for floaters.<br>

## What clears

- **Full retracements and higher realised volatility held up better than direction.** Across all shocks both earned A. The five-day mean reversed (D). US equity dips still rebounded in both periods, but ordinary down days did better in the later matched sample (B).
- **Only three of the 56 requested markets had a grade A five-day mean on a given side across all sizes.** Nikkei and STI rises continued. VIX rises faded. None of the down-day means earned A. The VIX result measures an index without a tradable cash instrument.
- **Grading.** Across both entries 49,127 of 65,430 tests qualified for the through-2018 cut. Of those, 7,002 had q ≤ 10% after 2,000 common date shifts and 4,547 earned A. A requires the q cut in the early direction, clearance of costs or the direct benchmark in both periods, and an advantage over matched ordinary days in both periods and overall. B passes two checks. C is descriptive. D flags reversal. Related cells overlap heavily. There are far fewer independent signals.

[Market by market](markets.md) · [Horizon and size tables](horizons.md) · [Conditional tests](conditions.md) · [Latest cases](today.json) · [Coverage and audit](completeness.md)

These are public observations through 25 Dec 2026, captured 26 Dec UTC. The main pool contains 18,136 shocks in 46 requested markets with native histories. Six yield curves and four sparse FX series are separate. Early ends in 2018 and later covers 2019–26. Each calendar date gets one vote. N is the prior 21-session mean absolute move times 1.2533, subject to [floors](coverage.csv). Positive signed returns mean continuation. Up refers to the displayed price or yield in bp. Controls are earlier, same-market and same-sign ordinary days with similar prior volatility.

## An eventual hit can hide a large loss first

| Ten sessions from close | Dates | Full / prior walk / subsequent walk | Half / prior walk | Another N / prior walk | Extension first / walk | Full first / walk |
|---|---:|---:|---:|---:|---:|---:|
| All | 4,933 | 49.6 / 42.6 / 48.4% | 70.7 / 68.6% | 78.4 / 75.2% | 70.4 / 70.0% | 27.7 / 27.4% |
| 4+ | 623 | 31.7 / 13.3 / 32.3% | 59.4 / 43.7% | 80.6 / 75.2% | 78.4 / 75.0% | 15.9 / 9.9% |
| FX | 2,652 | 49.7 / 42.4 / 47.7% | 72.8 / 68.4% | 80.2 / 75.2% | 71.2 / 70.0% | 26.3 / 27.3% |
| US equity declines | 421 | 60.0 / 42.0 / 53.3% | 78.6 / 68.1% | 73.9 / 75.2% | 66.0 / 70.1% | 33.2 / 27.0% |

- **Frequency and ordering give different answers.** On all dates, the full touch was 7.0 percentage points above the prior-scale walk. The probability of reaching it **first** was only 0.2 points above. The extension beat the halfway mark 55.2% of the time against 55.5% on the walk. Among hits, median times were 4, 2 and 2 sessions for full, half and extension.
- Both outer levels traded on 29.5% of paths. A further N preceded 43.2% of completed full retracements in each period, measured as (full − full first − ambiguous) / full using constant date weights. The all-market race had 0.5% unresolved within one candle and 1.5% with neither level touched. The second walk uses subsequent squared moves, a hindsight check unavailable at entry.
- **At 4+ the gap to the walk almost vanished after rescaling.** Full touch was 30.6% early and 33.5% later against subsequent-scale walks of 31.3% and 34.1%. Against matched ordinary paths with the same barrier geometry the pooled pair was 31.9% versus 20.1%. The next 21 sessions averaged 1.58× prior RV. The full hit passed both clocks (early q = 0.0076). The difference between extension-first and retracement-first frequencies failed the matched test (q = 0.970 from the close). Conditional median times to full, half and extension were 5, 2 and 1 sessions against 7, 4 and 2 for the prior walk.
- The open comparison keeps both barriers fixed at the shock close. On 4+ days, 9.1% already crossed the extension at that open. Of surviving observations the date-weighted rate was 78.9%. Resetting the extension to one N from the new open gives 82.9%. The two conventions answer different questions.

![Ten-session touch comparisons](02-touches.png)

### Equal size, ten-session maximum adverse move

| Sample | Round trip | Follow median / worst tenth | Fade median / worst tenth |
|---|---:|---:|---:|
| Close · all | 0.124N | 2.58 / 9.00N | 2.69 / 10.76N |
| Open · all | 0.124N | 2.58 / 8.94N | 2.69 / 10.60N |
| Close · 4+ | 0.146N | 3.26 / 11.16N | 3.75 / 18.27N |
| Open · 4+ | 0.146N | 3.19 / 11.16N | 3.61 / 17.86N |
| Close · US equity declines | 0.088N | 3.22 / 8.56N | 2.39 / 10.78N |

One unit of risk per N. Loss is the largest adverse move plus one round trip. Worst tenth is the average of the most adverse 10%, with the [90th percentile and maximum](losses.csv.gz) reported separately. Even for US equity dips, the lower median excursion on a fade comes with the larger extreme loss. The largest pooled adverse excursions after charges from the close were 100.34N following and 86.66N fading. Both came from VIX observations in July 2024 ahead of the August spike.

## Direction after the close and after the gap

| Sessions | Close same | Close median / mean | Cost | Open same | Open median / mean | Cost |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 48.7% | −0.023 / +0.014 | 0.122 | 48.6% | −0.028 / +0.010 | 0.123 |
| 2 | 49.8% | −0.003 / +0.031 | 0.122 | 49.9% | 0.000 / +0.023 | 0.123 |
| 5 | 50.6% | +0.048 / +0.059 | 0.122 | 50.5% | +0.038 / +0.052 | 0.123 |
| 10 | 50.4% | +0.038 / +0.123 | 0.122 | 50.2% | +0.041 / +0.117 | 0.123 |

- The signed five-day close mean went from +0.119N on 3,555 dates to −0.080N on 1,519. Costs were 0.129N and 0.108N. The open moved from +0.109N to −0.080N. On the 5,042 dates with both entries, the gap accounted for 0.008N of the 0.060N close mean. Matched events averaged +0.076N at the close versus −0.065N on ordinary days. Beating a negative control still left a loss after crossing. The five-day fade lost 0.181N from the close and 0.175N from the open.
- **3–4N up was the exception.** Five-day continuation net of cost was +0.097N early on 605 dates and +0.293N later on 343 dates (q = 0.075). At the open it was +0.111N and +0.298N (q = 0.063). The respective round trips were 0.136N and 0.116N at the close, 0.138N and 0.116N at the open. Doubling the charge turns the early results into −0.039N and −0.027N. A 4+ down fade looks better on later data at +0.836N, but lost 0.038N early and earned C. Costs were 0.147N early and 0.109N later.
- Up does not imply a common dollar direction. EURUSD higher and USDJPY higher are both up. The same convention applies to yields. These were the only grade A sides in the five-day market grid for the requested names.

| Big up day | Dates early / later | Five-day reading | Cost early / later | Net close early / later | Net open early / later | Early q close / open |
|---|---:|---|---:|---:|---:|---:|
| Nikkei 225 | 142 / 80 | Continued | 0.247 / 0.119N | +0.372 / +1.040N | +0.168 / +0.876N | 0.023 / 0.096 |
| STI | 142 / 76 | Continued | 0.087 / 0.093N | +0.473 / +0.683N | +0.396 / +0.598N | 0.023 / 0.023 |
| VIX | 209 / 116 | Faded | 0.268 / 0.227N | +0.784 / +0.841N | +0.673 / +0.686N | 0.008 / 0.008 |

The same round trip applies at each entry within a period. Removing the best two years left +0.326N, +0.357N and +0.603N respectively at the close. [All 67 rows](markets.md) include weaker and reversed results.

- **The US dip beat costs but lost its advantage over ordinary dips.** Across SPX, NDX and RUT the signed five-day means were −0.502N from the close and −0.422N from the next open. The fade retained 0.414N and 0.334N after 0.088N. Yet in 2019–26, comparable big-day rebounds were 0.561N at the close against **0.663N on ordinary down days**. The earlier comparison was 0.574N versus 0.057N.
- Across those 421 US dates the full hit beat the prior walk by 18.1 points, still 6.7 points above the subsequent-scale walk. 43.9% of full recoveries hit a further N down first. The 21-day RV ratio was 1.443 on 419 dates. [Independent reconstruction](independent_check.csv) confirms the seven inputs, with period-specific counts.

![Five-session directional outcomes](01-direction.png)

## Higher realised volatility and a rich option mark can coexist

| Subsequent RV | 5 sessions | 10 sessions | 21 sessions |
|---|---:|---:|---:|
| Close / prior 21 | 1.183 | 1.221 | 1.255 |
| Open / prior 21 | 1.163 | 1.211 | 1.250 |
| Close / day IV | 0.818 | 0.850 | 0.867 |
| Open / day IV | 0.805 | 0.844 | 0.864 |

- At 21 sessions only 32.0% went quieter. The mean close ratio was 1.235 early and 1.300 later. Even ordinary matched dates averaged 1.146, so raw persistence overstates the incremental effect. Matched shocks averaged 1.252. The paired 21-session excess was 8.5 percentage points early and 15.7 later (A, q = 0.0076).
- Same-date IV was available for 3,699 observations on 1,797 dates. The 21-day short-volatility margin averaged 7.5% of IV after a 5.8% buffer. Its worst tenth lost 60.3% of IV on average, rising to 73.1% later. On matched observations, RV/IV was **0.871 versus 0.875**. This small incremental difference earned B from both entries (q = 0.373 close, 0.437 open). No 21-session cell earned A for RV exceeding IV after costs.
- **Timing changes the interpretation.** Only 918 of those 3,699 marks were already available by the underlying close. On that subset RV/IV averaged 0.844, paired 0.849 versus 0.850 ordinary. At the next open, when IV was above prior RV, the buffered short margin averaged 8.5% of IV. At or below prior it was −2.9%, and buying also fell short after the 6.0% buffer.
- After 4+ shocks the 21-day average RV/IV was 0.898. The mean **squared** ratio was 0.998 on 162 dates, effectively at parity before costs. The 4+ buffered short margin fell from +13.7% early to −4.2% later. In the later sample the mean squared ratio reached 1.286.
- **Breadth mattered for IV.** On declines shared with at least five other aligned markets, 21-day RV/IV was 0.911 against 0.808 alone, on 129 and 190 dates. The difference between their matched effects was +13.8 percentage points early and +15.6 later (A, q = 0.018). After costs the short margin on shared declines shrank to 0.7% later versus 12.7% alone. The worst tenth on shared declines lost 151% of IV in that period. The underlier mix differs, and many marks came later than the cash close.
- **In metals, countertrend shocks left more implied cushion.** Gold and silver against their ETF marks realised 0.823 of IV across 235 dates. The short margin after the 6.3% buffer was 11.4%, split 16.0% early and 7.6% later. The paired comparison was 0.827 versus 0.892 ordinary (A, q = 0.018). At the open the buffered margin was also 11.4%.
- Across all shock sizes US 10y RV averaged 0.978 of MOVE, leaving −3.9% after the 6.2% buffer. Thirty-day marks compare most closely with 21 sessions. The shorter windows, US equity close versus the later option mark, ETF versus local or spot exposures and MOVE versus single tenors all carry basis. [Index ranges](iv_coverage.csv) and [other clocks](alternate_iv.csv) show the gaps. There is no delta-hedged return series.

![Volatility versus prior and implied](03-volatility.png)

## What was visible that evening

- **A 52-week break separated stronger from weaker cases** (five-day contrast A, q = 0.078). On its own the breakout mean went from +0.539N against 0.132N cost to +0.091N against 0.106N (B). Going with the 50-day trend left +0.292N early and +0.002N later before costs of 0.131N and 0.107N.
- A listed release gave +0.027N over five sessions versus +0.041N on dates with no listed release, at 0.119N and 0.120N cost. Official changes were more distinctive early (+0.416N against 0.144N cost) but later gave +0.050N against 0.092N. News outside the [monitored calendars](calendar_notes.md) is unclassified.
- **Managed FX.** The 5-day NY fade rate was 47.3% versus 48.3% early, 49.3% versus 50.9% later. On dates when both groups moved after 2018, 45.7% versus 45.6% (219 and 220 resolved dates). The [synchronous ECB check](common_fixing.csv) for seven managed and five free currencies gave 48.2% versus 48.7% later on 233 common dates. The nine-name mixed-history check gave 48.9% versus 50.7% pooled. The NY fade difference earned C (q = 0.794). These data cannot identify authority intervention.
- When lagged carry favoured the FX move the five-day mean fell from +0.050N to −0.177N, with 0.124N and 0.111N costs. When opposed it fell from +0.176N to +0.100N against 0.119N and 0.107N. Policy-rate signs omit basis and deliverability.
- [Every comparison](conditions.md) is shown separately for both clocks and periods, including trend, breakouts, release, official action, breadth, finish, holidays, expiry, month and quarter ends, VIX, MOVE, EVZ and G10 FX volatility.

### Managed currencies against floaters

On the New York sample the managed minus floating fade share at 1, 2, 5 and 10 sessions was −1.3, +0.4, −1.0 and −0.8 percentage points from the close. The next-open gaps were −2.3, −0.1, −1.4 and −0.9 points. None cleared the early cut.

Five-session fades below use both signs. Matched columns compare shocks with ordinary moves of the same pair on common support. Grades apply to each close-entry fade frequency. A flat close counts as neither direction.

| Quote or group | Basis | Early n · fade | Later n · fade | Matched / ordinary | Open n · fade, pooled | Grade |
|---|---|---:|---:|---:|---:|---:|
| USDCNH | NY | 126 · 50.0% | 145 · 52.4% | 51.1% / 55.0% | 271 · 51.3% | C |
| USDINR | Proxy | 395 · 51.1% | 148 · 43.9% | 49.0% / 51.2% | 58 · 44.8% | D |
| USDIDR | Proxy | 442 · 52.0% | 176 · 48.9% | 51.3% / 52.0% | 58 · 53.4% | D |
| USDMYR | Proxy | 245 · 44.5% | 175 · 44.0% | 43.6% / 50.5% | 71 · 49.3% | B |
| USDSGD | NY | 250 · 54.4% | 140 · 45.7% | 51.6% / 50.7% | 390 · 50.8% | D |
| USDTWD | NY | — | 25 · 68.0% | 73.7% / 62.3% | 25 · 68.0% | C |
| USDKRW | NY | — | 27 · 55.6% | 58.3% / 59.7% | 27 · 51.9% | C |
| USDPHP | Proxy | 362 · 50.8% | 168 · 50.6% | 50.8% / 48.2% | 62 · 53.2% | C |
| USDTHB | NY | 288 · 39.9% | 148 · 46.6% | 43.5% / 48.8% | 436 · 41.5% | B |
| Five managed | NY | 563 · 47.3% | 341 · 49.3% | 48.9% / 50.8% | 904 · 47.6% | B |
| Floaters | NY | 1,610 · 48.3% | 701 · 50.9% | 48.8% / 51.0% | 2,310 · 49.0% | D |
| G10 | NY | 1,451 · 48.2% | 602 · 50.9% | 48.9% / 50.6% | 2,052 · 49.0% | D |

TWD looks exceptional at 68.0%. Its New York sample starts only in March 2024 and includes 25 resolved dates. KRW has 27. The four proxy histories include earlier fixings that have no open. Floaters comprise G10 dollar pairs plus BRL, MXN and ZAR. The [dating audit](fx_notes.md) and [case counts](coverage.csv) document the seams.

## Five habits that lost in the early sample

Rank fixed through 2018 with one slot for each family and distinct markets. For IV rows the charge and net margin are percentages of implied volatility over 21 sessions. Direction rows are five-session close returns in N. [Full ranking](donts.csv) includes ordinary-day gaps, losing tails and unselected cases.

| Habit | Early / later n | Cost early / later | Net early / later | What limits the conclusion |
|---|---:|---:|---:|---|
| Paying VXEWZ after Bovespa rose | 65 / 60 | 6.2 / 6.4% | −41.8 / −48.6% | A USD ETF embeds FX and tracking risk absent from local cash. |
| Paying VXSLV after silver fell | 49 / 78 | 7.9 / 6.3% | −31.7 / −17.4% | The index references an ETF and the spot clock differs. |
| Paying VIX after SPX rose | 145 / 59 | 6.7 / 5.6% | −29.2 / −21.4% | The evening VIX mark came after the cash close. |
| Fading an HSCEI rally | 179 / 62 | 0.091 / 0.088 | −1.201 / +0.056 | **Reversed.** Early losses failed to persist. |
| Chasing a Nifty decline | 98 / 63 | 0.761 / 0.352 | −1.199 / −0.403 | The 45-point stress floor dominates. Later gross was only −0.050N. |

## Last five observed closes per market

- **USDCNH, 24 Dec 2026 at 17:00 New York, −4.27N.** Isolated, thin holiday, against the 50-day trend, near the low. The denominator hit its 10 bp floor. [Two hourly feeds](current_fx_check.csv) confirm the date and size. **2 of 13** prior 4+ declines fully retraced, 10 extended. Six early cases had no full hit, seven later had two. The walk at this distance gives 17.7% full and 75.2% further. The preset fallback across all 151 declines gives 42.4% and 75.5%, versus 39.4% and 75.2% on those cases. Applying 42.4% to a 4.27N barrier would distort the distance comparison.
- **JCI, 18 Dec 2026, +2.11N.** Against trend on the expiry proxy. Of 192 same-band advances, 37.5% fully retraced and 80.2% extended, versus cohort walks of 45.4% and 75.2%. Supplemental MXX was +2.21N on 18 Dec. [Screen, five nearest cases each, dates and outcomes](today.json). All odds start at the event close, including the days that have already passed.
- Three BRL sessions lack sufficient history after a gap. AU10, UK10, JP10 and BRL are respectively 8, 7, 1 and 1 calendar days behind their local proxies. [Cutoffs and costs](cutoffs.md) identify fixing-only curves, sparse FX and every last observation.

### The five nearest USDCNH declines

All five bounced on day one. Only one touched the pre-shock close. The closest case by the frozen distance measure, 28 Aug 2025, had rebounded 1.92N by day five but finished day ten 0.80N below the shock close. The odds above use the full eligible cohort.

| Case | Shock z | +1 | +5 close / open | +10 | Cost | Full / half / further |
|---|---:|---:|---:|---:|---:|---:|
| 2025-08-28 | −3.69 | −0.24 | −1.92 / −1.93 | +0.80 | 0.121 | no / yes / no |
| 2017-12-20 | −3.84 | −0.12 | +3.13 / +3.33 | +7.95 | 0.105 | no / no / yes |
| 2021-10-19 | −4.73 | −1.66 | −0.16 / −0.32 | −2.43 | 0.109 | no / yes / no |
| 2021-05-07 | −4.38 | −0.60 | −2.10 / −1.71 | −1.93 | 0.100 | no / yes / no |
| 2024-07-11 | −3.37 | −0.60 | −1.37 / −1.36 | +3.74 | 0.119 | yes / yes / yes |

Returns are gross in N. Positive here means a further USDCNH decline. The one- and ten-session figures start from the event close. The charge applies at either entry.

## What would change the reading

- **[Deletion tests](stresses.csv.gz).** From the close, the 4+ full touch exceeded the prior walk by 18.4 percentage points. The gap was 17.4 points without the two strongest years (2020 and 2026), 17.6 without 2008 and 2020, and 16.2–20.7 omitting each asset class. The all-shock 21-day RV ratio remained 1.241, 1.242 and 1.247–1.263 under the same three rules. The two strongest years are metric-specific.
- On the same checks, five-day net continuation was −0.088N, −0.079N and −0.090N to −0.046N across all moves. For 3–4N rises it was +0.075N, +0.188N and +0.072N to +0.303N. The pooled IV comparison is less stable. Removing its best two years flips the matched RV/IV difference from −0.4 to +1.5 points.
- The walk using future volatility reuses part of the path. It cannot prove the cause of a touch. Independent intraday barrier ordering and same-clock option prices showing a persistent gap after costs and ordinary-day matching would change the interpretation. Positioning and option premiums for these specific barriers were unavailable.

See [all tests and rejection reasons](tests.csv), [thin cases](thin.csv), [case records](events.csv.gz), [prior research](prior_research.csv) and the [frozen protocol](frozen.md).
