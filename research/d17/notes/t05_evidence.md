# 5 · A sub-17 VIX has meant different things across corrections

**The three finished cases divide by year.** In both 2018 episodes VIX was below 17 but above its own one-year median. Over the next 21 closes, realised volatility exceeded VIX by 3.04 and 15.36 points. On 1 November 2023 VIX already stood below both thresholds and realised came in 4.64 points under. The December 2026 case shares the latter threshold combination. That leaves **one** comparable observation. All signal groups are **THIN**.

[Decision rules](t05_design.md) · [Chart](../charts/t05_volatility.png) · [All events](../cases/t05_cases.csv) · [Every forward window](../cases/t05_windows.csv) · [Current marks](../cases/t05_live.csv)

## First triggers and the information clock

Start at the close. Require an S&P 500 drawdown of at least 10% from its highest close in 252 sessions. A fresh running low restarts a ten-session clock. Any lower close supersedes the previous low. The two rules take their first VIX close strictly below 17 or the same-day median of 252 closes, respectively, in sessions 1–10. Each can fire once per correction until another 252-session high. This permits continued declines after the trigger. Using a future final bottom would wrongly omit December 2018.

From 2 January 1990 to 30 December 2026, [17 correction cycles](../cases/t05_cycles.csv) produced 151 qualifying fresh lows and 544 subsequent [eligible dates](../cases/t05_candidates.csv). Standalone VIX and S&P marks were complete. The 252-print VIX comparator is unknown during its first 251 observations. A literal trailing 12 calendar months, added as a diagnostic, gives the [same nine trigger dates](../cases/t05_calendar_check.csv). Allowing day zero or requiring the starting VIX to be above or equal to its cut also leaves these dates intact. Counting each new low separately adds 20 October 1999 and 18 April 2001 to the median rule. Those repeated lows raise +21 S&P gains to 5/6 vs 305/488 eligible dates. [Alternative clocks](../cases/t05_alternatives.csv)

Decide after all closing inputs for date T, including New York 17:00 FX. S&P results use the following published open through the close of T+h, with h measured in S&P sessions. The opening index is a price proxy, subject to constituent timing. Results are gross. The volatility windows measure index changes and realised volatility from T close through that same T+h close. The index marks describe the market, without assuming a VIX spot fill. In the table below, both rules show the rolling median for comparison.

| Rule | Running low · decline | T · sessions after low | VIX / rolling median | S&P open → +21 close | S&P | VIX change | Realised − VIX |
|---|---|---|---:|---|---:|---:|---:|
| Below 17 | 8 Feb 2018 · −10.16% | 23 Feb · 10 | 16.49 / 10.740 | 26 Feb → 26 Mar 2018 | −3.58% | +4.54 | +3.04 |
| Below 17 | 23 Nov 2018 · −10.17% | 3 Dec · 6 | 16.44 / 14.240 | 4 Dec 2018 → 4 Jan 2019 | −9.00% | +4.94 | +15.36 |
| Below 17 | 27 Oct 2023 · −10.28% | 1 Nov · 3 | 16.87 / 18.445 | 2 Nov → 1 Dec 2023 | +7.65% | −4.24 | −4.64 |
| Below 17 | 15 Dec 2026 · −11.84% | 23 Dec · 6 | 15.68 / 17.485 | 24 Dec 2026 → 26 Jan 2027 | Open | Open | Open |
| Below median | 29 Sep 1999 · −10.60% | 1 Oct · 2 | 24.93 / 25.245 | 4 Oct → 1 Nov 1999 | +5.56% | −2.84 | −0.73 |
| Below median | 30 Nov 2000 · −13.91% | 8 Dec · 6 | 22.41 / 22.940 | 11 Dec 2000 → 10 Jan 2001 | −4.13% | +4.39 | +6.85 |
| Below median | 15 Jul 2008 · −22.38% | 21 Jul · 4 | 23.05 / 23.195 | 22 Jul → 19 Aug 2008 | +0.76% | −1.77 | +0.12 |
| Below median | 27 Oct 2023 · −10.28% | 31 Oct · 2 | 18.14 / 18.490 | 1 Nov → 30 Nov 2023 | +8.72% | −5.22 | −5.54 |
| Below median | 15 Dec 2026 · −11.84% | 18 Dec · 3 | 17.39 / 17.485 | 21 Dec 2026 → 21 Jan 2027 | Open | Open | Open |

The two 2023 triggers and the two live triggers each share one correction. For the 2026 paths, VIX closed exactly at 17 on 21 December. That day fails the strict test.

## All four horizons

Each cell shows the signal vs **all comparable sessions 1–10 from qualifying lows**, including the signals, with complete outcomes and the relevant threshold history. The S&P column is the median gross price move from next open. The other medians are in vol points from T close. Annualised realised is 100 times the square root of 252 times the mean squared daily log change, without demeaning. Subtract the original VIX and then take the median of the differences. Positive means the realised measure exceeded the implied mark.

| Cut · T+h | n / base | S&P up | S&P median | Median VIX change | Median realised − VIX | Realised under VIX |
|---|---:|---:|---:|---:|---:|---:|
| 17 · +5 | 3 / 539 | 1/3 vs 299/539 | −2.40% vs +0.52% | +3.10 vs −0.63 | +1.33 vs −2.75 | 1/3 vs 348/539 |
| 17 · +10 | 3 / 534 | 2/3 vs 307/534 | +1.06% vs +0.62% | −1.85 vs −1.20 | −0.04 vs −3.18 | 2/3 vs 367/534 |
| 17 · +21 | 3 / 529 | 1/3 vs 329/529 | −3.58% vs +1.91% | +4.54 vs −3.25 | +3.04 vs −5.23 | 1/3 vs 398/529 |
| 17 · +63 | 3 / 524 | 1/3 vs 349/524 | −1.07% vs +3.52% | −3.02 vs −6.00 | −0.21 vs −7.35 | 2/3 vs 442/524 |
| Median · +5 | 5 / 498 | 3/5 vs 282/498 | +1.00% vs +0.56% | −1.96 vs −0.66 | −1.88 vs −2.24 | 4/5 vs 309/498 |
| Median · +10 | 4 / 493 | 1/4 vs 293/493 | −1.70% vs +0.97% | +2.13 vs −1.37 | +0.08 vs −2.82 | 2/4 vs 327/493 |
| Median · +21 | 4 / 488 | 3/4 vs 305/488 | +3.16% vs +2.19% | −2.305 vs −3.335 | −0.30 vs −4.55 | 2/4 vs 357/488 |
| Median · +63 | 4 / 483 | 2/4 vs 314/483 | +0.98% vs +3.79% | +2.425 vs −6.090 | −2.99 vs −6.83 | 2/4 vs 401/483 |

- **Different denominators.** At +21 the below-17 S&P result of 1/3 compares with 5,932/9,296 on all dates and 2,776/4,312 on all sub-17 dates. The median rule’s 3/4 compares with 5,805/9,045 on all dates after warm-up and 3,042/4,911 on all dates below their median. [Three complete panels, including both eras](../cases/t05_summary.csv)
- **VIX horizon.** The last S&P close on or before T+30 calendar days is closest to the implied tenor among the clocks tested. For the two cuts the median realised gaps were +1.12 vs −5.07 (3 / 529) and −0.28 vs −4.33 (4 / 488) with the post-low comparison. The 21-session mean variance differences, realised squared less VIX squared, were +238.54 vs −4.01 and +38.40 vs +34.46 squared vol points. The right tail matters.
- **Calendar variance check.** Using 365/30 times the same sum of squared log changes through the last close on or before day 30, then taking the square root, gives median gaps of +0.82 vs −5.23 (3 / 529) and −0.14 vs −4.24 (4 / 488). The 21 July 2008 observation switches from −0.32 to +0.38 points. This supplementary annualisation check does not imply a quote on a market holiday. The December legs store additive calendar variance contributions.
- **Information delay.** To avoid locking in an already published implied mark, start both measures at the following close and hold 21 further sessions to T+22. The two median gaps become +4.24 vs −5.31 (3 / 528) and +0.35 vs −4.72 (4 / 487). VIX measures 30-day implied volatility. It does not establish the transaction price or option P&L. Shorter and longer windows have tenor mismatch. Only the median rule’s +5 includes a completed 2026 observation.

## Which markets confirmed?

The known S&P low was 6,893.46 on 15 December 2026. VIX was 25.40. The table compares the first median trigger, the first sub-17 trigger and a non-trigger monitoring update at ten sessions. Changes below start on 15 Dec, except HY, which compares observations two US equity sessions before **both** endpoints. Level tests use the decision date, except Treasury rates, which use the previous scheduled Treasury session. Equal levels fail a strict cut.

| Flag and window | 18 Dec 2026 | 23 Dec 2026 | 30 Dec 2026 |
|---|---:|---:|---:|
| VIX3M / VIX above 1 | 1.167 · yes | 1.222 · yes | 1.137 · yes |
| VVIX from 105.82, lower | −18.24 · yes | −24.29 · yes | −20.64 · yes |
| HY tighter from 11 Dec, bp | +9 to 16 Dec · no | −23 to 21 Dec · yes | −28 to 28 Dec · yes |
| USDJPY up, NY17 | −0.014% · no | −0.004% · no | +0.400% · yes |
| AUDJPY up, NY17 | +0.387% · yes | +1.082% · yes | +0.952% · yes |
| S&P above 50-session mean | 7,301 vs 7,439 · no | 7,378 vs 7,411 · no | 7,331 vs 7,387 · no |
| DXY below 50-session mean | 106.44 vs 103.39 · no | 106.33 vs 103.62 · no | 106.98 vs 103.98 · no |
| Ten-year below 50-session mean, % | 17 Dec 4.99 vs 5.017 · yes | 22 Dec 5.02 vs 5.002 · no | 29 Dec 5.07 vs 4.991 · no |
| 2s10s positive, same prior Treasury day | +18 bp · yes | +17 bp · yes | +22 bp · yes |
| Fed flat or easing vs three months earlier | No | No | No |
| Linked / regime votes, each out of five | 3 / 2 | 4 / 1 | 5 / 1 |

USDJPY missed the 23 December test by less than half a basis point. Treat that as effectively flat. The yen crosses share one leg. VIX appears in both the signal and the curve ratio. A simple majority counts correlated votes, with every input required. Missing components preclude a label. The transition from four to five votes by 30 December does not relabel the 23 December signal. The only sub-17 trigger with all five linked flags already in place was 3 December 2018. Over the next 21 sessions that gives 0/1 S&P gains vs 34/65 such post-low dates (THIN, p=.954).

### Cumulative filters at +21

The table counts S&P gains from next open through T+21 close. Each comparison uses eligible recovery dates with **the identical filters**. A dash means no completed trigger. The full [layer file](../cases/t05_layers.csv) also lists each of the ten indicators individually, both sides, missing states, exact vote counts, VIX and realised outcomes and all four horizons.

| Filter | Below 17 · all | Below 17 · 2010 onward | Below median · all | Below median · 2010 onward |
|---|---:|---:|---:|---:|
| First trigger | 1/3 vs 329/529 | 1/3 vs 151/228 | 3/4 vs 305/488 | 1/1 vs 151/228 |
| All ten inputs available | 1/3 vs 204/329 | 1/3 vs 151/228 | 2/2 vs 204/329 | 1/1 vs 151/228 |
| Also at least three linked flags | 1/3 vs 158/260 | 1/3 vs 124/187 | 2/2 vs 158/260 | 1/1 vs 124/187 |
| Also at least three regime flags | 0/2 vs 87/144 | 0/2 vs 64/95 | 1/1 vs 87/144 | — vs 64/95 |
| Linked majority with fewer than three regime flags | 1/1 vs 71/116 | 1/1 vs 60/92 | 1/1 vs 71/116 | 1/1 vs 60/92 |

There is no 2026 match on all ten individual flags among finished first triggers. The two observations with fewer than three regime flags in the last row are adjacent sessions in 2023. The older median signals in 1999 and 2000 lack complete linked inputs. Before 2010 the median rule gained 2/3 vs 154/260 at +21. No sub-17 episode qualified then, against 178/301 positive recovery dates.

**Standard splits of finished +21 cases.** The 17 and median samples respectively had 2/0/0/1 and 0/0/0/4 observations in AA/AB/BA/BB, 3/0 and 3/1 up/down over the previous five sessions, 2/1 and 0/4 up/down over 21 sessions. Above/below its own one-year median VIX stood at 2/1 and 0/4 on the decision close, 2/1 and 4/0 on the preceding one. Fed raising/other was 2/1 and 1/3. [Bucket outcomes and comparable ordinary-date counts](../cases/t05_splits.csv)

## The December boundary

Split the S&P at the last tradable December close and compound the price legs. VIX changes add. Realised variance recombines by session weights. Every [crossing path](../cases/t05_legs.csv) and [leg comparison](../cases/t05_turns.csv) includes its own dates. For VIX, both legs start at the corresponding close.

- **8 Dec 2000 median signal.** From 11 December open to 29 December close, S&P −3.62% and VIX +4.44. To 10 January 2001 the second leg returned −0.53% and VIX −0.05.
- **3 Dec 2018 sub-17 signal.** From 4 December open to 31 December close, S&P −9.90% and VIX +8.98. To 4 January 2019 the second leg returned +1.00% and VIX −4.04.
- **18 Dec 2026 median signal.** From 21 December open through 30 December the S&P moved −0.19%, with VIX −0.57 from 18 December. The 28 December +5 exit had already printed. Eight sessions through 31 December, then 2 / 13 / 55 to 5 Jan, 21 Jan and 23 Mar for +10 / +21 / +63.
- **23 Dec 2026 sub-17 signal.** From 24 December open through 30 December the S&P moved −0.88%, with VIX +1.14 from 23 December. Five sessions to the 31 December close, then 5 / 16 / 58 to 8 Jan, 26 Jan and 29 Mar for +10 / +21 / +63. All future dates are scheduled only.

## Chance, checks and sources wanted

Randomly allocating the same number of labels to the 529 eligible +21 windows gives two-sided probabilities .641 for one S&P gain in three and .306 for one realised-under-VIX observation. Those controls repeatedly sample the same corrections. Drawing **one eligible date per actual signal cycle** gives .571 and .105 instead, using independent draws and an exact Poisson-binomial count distribution. That [cycle diagnostic](../cases/t05_within_cycle.csv) measures unusual timing within those particular cycles. It cannot establish independence across corrections.

The table probabilities double the smaller inclusive hypergeometric tail and cap at one. All 4,041 evaluable count comparisons adjust to 1.00 by Bonferroni, including repeated and overlapping cells. The 36 within-cycle rows reserve 108 separate tests. The smallest unadjusted table probability (.00216) selects exactly three regime flags since 2010 on the delayed T+1 close → T+22 close clock. Realised came in below the delayed VIX mark in 0/2 vs 72/75 matched dates. Both observations again came in 2018. The p-value is descriptive given the many views of those same two events.

- [Data, timestamps and availability](scan_inputs.md) · [Input marks 22–30 December](../cases/scan_close_audit.csv) · [Daily monitoring details](../cases/t05_monitor.csv) · [Fed and VIX split clock](common.md). The actual 30 December Treasury close, outside the deliberately lagged regime check, was 5.06% at ten years and +23 bp on 2s10s. Both classifications are unchanged. The Fed split compares the prior calendar day's rate to three months earlier, using like-for-like effective funds after the BIS series ends. FX dates are 17:00 New York close dates. S&P and VIX histories run through 30 December. HY ends on 29 December, stale by one calendar day. The two-session lag uses at most 28 December for the 30 December decision.
- **Sources wanted.** Same-time executable option and variance marks, dated credit release vintages and the missing early curve, VVIX and FX observations. Cboe’s history endpoint was unavailable as recorded in [common sources wanted](common.md#sources-wanted). Incomplete input paths stay unknown and the early index histories may include backfill.
- Run [the study](../code/t05_study.py), [the figure](../code/t05_chart.py) and [the independent checks](../code/t05_verify.py) with the shared environment. The verifier partitions S&P history at rolling records independently, reprices the events, reconciles annual legs and checks exact label tails. Pass `--raw` for linked-market and prior Treasury date checks.
