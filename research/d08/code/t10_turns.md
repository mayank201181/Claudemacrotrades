# 10 · Yen across the turn

[Scan](../stands_out.md) · [All pre-event splits and nearest setups](t10_states.md) · [Turn ledger](t10_events.csv) · [Source receipts](t10_sources.csv) · [Price archives](market_sources.csv) · [Chart](../charts/t10.png)

## The decision after US core PCE

**Limit the premium on USD calls and avoid a downside knock-out.** At the 21 Dec 2026 NY close USDJPY was 161.646, above its 50-day 159.366 and 200-day 159.298. Its RV ratio was 0.53×. The BoJ delivered the expected +25 bp on 18 Dec. Leveraged funds were short 27,749 yen contracts as of 16 Dec, released 18 Dec (net p64 over three years). That is a smaller short than the 82,640 contracts at the sole previous hike entry on 23 Dec 2025 (p8).

**The analogy breaks on breadth and rates.** All eight pairs were above both moving averages at that 2025 entry. Only USDJPY is there now. None of the 27 pre-holiday setups had USDJPY above both averages and GBPJPY below both. The JGB 2y move over the five observations to 21 Dec was +8.0 bp versus a maximum of +4.4 bp in those setups. Treat the December hike as a single observation. A large yen rally alongside another jump in short yields could make the position painful.

### Trigger levels for Wednesday 23 Dec

Use 17:00 New York marks. Assume the indicated change from Monday to Tuesday. The Wednesday close must exceed **both** rolling mean thresholds and stay inside the inclusive RV interval for a low-RV uptrend. Recompute both conditions once the actual Tuesday move is known. These are [scenarios](t10_scenarios.csv), with no PCE forecast embedded.

| 22 Dec move % | 22 Dec level | 23 Dec 50d | 23 Dec 200d | RV lower | RV upper |
| --- | ---: | ---: | ---: | ---: | ---: |
| −0.50 | 160.838 | 159.439 | 159.305 | 158.361 | 163.532 |
| 0.00 | 161.646 | 159.455 | 159.309 | 159.038 | 164.564 |
| +0.50 | 162.454 | 159.472 | 159.313 | 159.952 | 165.350 |

For an n-day mean the break price is the average of the n−1 preceding observations. For the RV bounds, solve for the Wednesday log change that puts the 20-day sample SD at its preceding 252-observation median. All inputs stop on Tuesday apart from the proposed Wednesday close.

**Carry illustration.** The BIS US rate of 4.125% on 15 Dec agrees with the midpoint of the Fed range announced on 9 Dec. Against the BoJ’s 1.50%, simple ACT/365 accrual would favour long USD by 11.5 bp on 23 Dec → 8 Jan and 16.5 bp on 23 Dec → 15 Jan. This assumes constant policy rates. Tradable tom-next, spot date rolls, turn basis and option skew are unavailable. All historical tables use spot only.

## USDJPY by entry trend and volatility

E is the final 17:00 NY close strictly before 24 Dec. 5 and 10 are the fifth and tenth January closes. For the 2026–27 turn, 23 Dec → 8 Jan fits the PM window. Session 10 would be 15 Jan. Returns below are median spot % with counts of positive outcomes. Low RV means a 20-day log return SD at or below its preceding 252-session median. The 2000 turn lacks this history. Subsets overlap the totals.

| USDJPY | n | E → 5 | Up | E → 10 | Up | 5 → 10 | Up |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 27 | +0.24 | 14 | −0.94 | 10 | −0.29 | 8 |
| Above both · low RV | 8 | +0.57 | 5 | +1.23 | 7 | +0.91 | 5 |
| Above both · high RV | 4 | −0.05 | 2 | −1.56 | 0 | −1.39 | 0 |
| Other trend · low RV | 3 | −1.14 | 1 | −1.00 | 1 | 0.00 | 1 |
| Other trend · high RV | 11 | −0.55 | 5 | −1.79 | 1 | −0.84 | 1 |
| All low RV | 11 | +0.34 | 6 | +0.46 | 8 | +0.15 | 6 |
| All high RV | 15 | −0.55 | 7 | −1.79 | 1 | −1.19 | 1 |

Of the 15 high-RV turns, 14 closed lower at 10. Excluding January 2019 leaves −1.63% (n=14). The only positive E → 10 was January 2024. From the fifth close to the tenth alone, USDJPY fell on 14 of 15 high-RV turns. That second week lies outside the 8 January horizon.

### Changing the entry

All January outcomes are 2000–26, medians in %. E+1 is the next regular NY close after E, and YE is the final December close. The first three rows always use the information at E. The nearest row uses all available pre-state blocks, which can select both RV groups. Delaying entry by one close still leaves seven of eight low-RV uptrends positive at 10.

| Entry state | n | E+1 → 5 / 10 | YE → 5 / 10 | E → 5 / 10 |
| --- | ---: | ---: | ---: | ---: |
| Above both · low RV | 8 | +0.59 / +0.99 | +0.41 / +1.16 | +0.57 / +1.23 |
| High RV | 15 | −0.66 / −1.59 | +0.31 / −0.96 | −0.55 / −1.79 |
| All | 27 | +0.25 / −0.69 | +0.35 / −0.67 | +0.24 / −0.94 |
| Nearest to 21 Dec | 7 | −0.13 / −0.47 | +0.47 / −0.43 | −0.18 / −0.45 |

### Intraday risk versus close-to-close returns

For each year start at E and end on the indicated January close. Low / high is the median of each turn’s minimum / maximum spot move during the interval. Down and up counts are observed excursions of at least 1% from E. A gap can cross a level without a fill. [Annual observations, dates and early lags](t10_paths.csv).

| Group | Exit | n | Final % min / median / max | Low / high % | Down 1% | Up 1% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Above both · low RV | 5 | 8 | −0.24 / +0.57 / +3.34 | −0.33 / +0.99 | 2 | 4 |
| Above both · low RV | 10 | 8 | −2.43 / +1.23 / +5.41 | −0.59 / +1.82 | 3 | 6 |
| High RV | 5 | 15 | −4.51 / −0.55 / +1.25 | −1.75 / +1.09 | 12 | 8 |
| High RV | 10 | 15 | −6.36 / −1.79 / +2.33 | −2.44 / +1.09 | 13 | 9 |
| All | 5 | 27 | −4.51 / +0.24 / +3.34 | −1.35 / +0.93 | 16 | 13 |
| All | 10 | 27 | −6.36 / −0.94 / +5.41 | −1.59 / +1.29 | 18 | 16 |

On 3 Jan 2019 the USDJPY low of 104.819 at 09:36 Sydney was −5.76% from E on 21 Dec 2018. Session 5 closed −2.24% from E. A 1% downside knock-out would also have been exposed on two of the eight low-RV uptrends by session 5, despite no session-5 finish that low in the group.

**Mechanism.** The [RBA’s account of 3 January 2019](https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html) describes retail carry liquidations and stop-loss orders hitting a thin market between the US close and the Tokyo open. That explains jump risk. The direction of the ten-session drift is less clear.

### Ordinary calendar comparison

For each February–December 2000–26, use the same USDJPY rule from the last close before the 24th of the previous month to the fifth / tenth close of the stated month. This comparison holds the trend and RV definitions constant. Calendar spans and holidays differ. [Dates and moves](t10_other_months.csv).

| USDJPY | n | E → 5 | Up | E → 10 | Up | 5 → 10 | Up |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 297 | +0.20 | 165 | +0.34 | 163 | +0.20 | 171 |
| Above both · low RV | 68 | +0.15 | 38 | +0.25 | 37 | +0.19 | 40 |
| Above both · high RV | 52 | +0.18 | 28 | +0.47 | 31 | +0.42 | 36 |
| Other trend · low RV | 87 | +0.16 | 47 | +0.08 | 46 | +0.17 | 48 |
| Other trend · high RV | 89 | +0.27 | 51 | +0.48 | 48 | +0.01 | 46 |
| All low RV | 155 | +0.16 | 85 | +0.14 | 83 | +0.19 | 88 |
| All high RV | 141 | +0.26 | 79 | +0.48 | 79 | +0.22 | 82 |

## Other yen pairs and the December hike

A means above and B at or below the 50- and 200-session means in that order. All figures are spot % from E to the fifth / tenth January closes, with n in parentheses. The mixed trends are separated below. Each trend and hike classification uses the entry date. The last two columns in the main report are separate splits.

| Pair | AA | AB | BA | BB | Unknown | All |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| USDJPY | +0.57 / +0.45 (12) | −0.57 / −1.19 (4) | −1.88 / −2.03 (2) | +0.24 / −1.26 (9) | — / — (0) | +0.24 / −0.94 (27) |
| EURJPY | 0.00 / −0.06 (15) | −0.74 / −4.28 (2) | +0.66 / +0.49 (3) | −1.29 / −0.60 (7) | — / — (0) | −0.10 / −0.15 (27) |
| GBPJPY | +0.99 / +0.98 (15) | — / — (0) | +0.59 / +0.71 (3) | −0.21 / −1.80 (9) | — / — (0) | +0.89 / +0.71 (27) |
| AUDJPY | +1.42 / +1.45 (12) | −0.67 / +0.27 (1) | +0.11 / −0.67 (5) | +0.35 / +0.02 (9) | — / — (0) | +0.37 / +0.27 (27) |
| NZDJPY | +1.52 / +0.78 (15) | −3.82 / −4.66 (3) | +1.01 / +1.78 (3) | +0.43 / −1.01 (5) | — / — (0) | +0.73 / +0.75 (26) |
| CADJPY | +1.45 / +0.48 (12) | +0.74 / −0.22 (3) | +0.91 / +0.41 (4) | +0.37 / −0.33 (8) | — / — (0) | +0.74 / +0.02 (27) |
| CHFJPY | −0.58 / −0.44 (15) | +0.66 / −2.20 (2) | +1.73 / +0.95 (3) | −3.35 / −3.03 (3) | +1.11 / +0.51 (1) | −0.07 / −0.49 (24) |
| MXNJPY | +0.45 / +1.28 (9) | −0.12 / −1.94 (4) | +0.20 / −0.62 (4) | +0.06 / +1.28 (6) | −3.43 / −4.81 (1) | +0.07 / +0.41 (24) |

Each cross is formed from same-date legs on the shared New York series, without filling. EUR, GBP, AUD and NZD multiply their USD rate by USDJPY. CAD, CHF and MXN divide USDJPY by the corresponding US dollar quote. A higher number means yen weakness. Joint outcomes share the same yen leg. An individual cross also embeds the foreign leg’s return.

### H.10 noon comparison on the full 2000–26 calendar

Rebuild contemporaneous noon crosses from the Fed’s H.10 and count observed US fixes. The origin remains the last available mark strictly before 24 Dec. Session 5 / 10 can fall on different dates. The comparison covers all 27 turns for each pair. [Annual records at noon](t10_noon.csv).

| Pair | Above both | Mixed | Below both | No Dec hike | Dec hike |
| --- | ---: | ---: | ---: | ---: | ---: |
| USDJPY | +0.57 / +0.42 (12) | −1.48 / −0.80 (7) | −0.27 / −1.21 (8) | −0.05 / −0.64 (26) | +0.36 / +1.39 (1) |
| EURJPY | +0.53 / −0.13 (14) | +0.07 / −0.18 (6) | −1.12 / −0.56 (7) | +0.23 / −0.27 (26) | −0.67 / −0.08 (1) |
| GBPJPY | +1.16 / +0.93 (15) | +0.18 / −0.06 (4) | +0.74 / −1.23 (8) | +1.01 / +0.78 (26) | −0.04 / +0.65 (1) |
| AUDJPY | +1.53 / +1.48 (12) | +0.24 / −0.01 (6) | +0.43 / −0.52 (9) | +0.82 / +0.60 (26) | +0.36 / +1.55 (1) |
| NZDJPY | +1.60 / +1.10 (15) | +0.07 / +0.48 (6) | +1.06 / −1.05 (6) | +1.30 / +0.93 (26) | −1.05 / −0.16 (1) |
| CADJPY | +1.49 / +0.97 (11) | +0.52 / +0.14 (8) | +0.15 / −0.71 (8) | +1.14 / +0.26 (26) | −0.73 / +0.05 (1) |
| CHFJPY | +0.64 / +0.14 (17) | +0.98 / −0.21 (6) | −2.13 / −2.40 (4) | +0.71 / +0.07 (26) | −0.84 / −0.29 (1) |
| MXNJPY | +1.46 / +1.05 (10) | −0.31 / −1.59 (9) | −0.21 / +1.22 (8) | +0.46 / +0.75 (26) | +0.02 / +2.90 (1) |

For USDJPY all 12 years above both averages retain their entry RV classification and their session-10 sign on the noon convention. A different fixing time still changes some states and magnitudes. Noon and closing data cover the same dates in many years.

| USDJPY | n | E → 5 | Up | E → 10 | Up | 5 → 10 | Up |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 27 | +0.08 | 14 | −0.47 | 11 | −0.43 | 9 |
| Above both · low RV | 8 | +0.57 | 5 | +1.34 | 7 | +0.93 | 5 |
| Above both · high RV | 4 | −0.08 | 2 | −1.78 | 0 | −1.81 | 0 |
| Other trend · low RV | 7 | −1.18 | 3 | −1.25 | 3 | −0.07 | 2 |
| Other trend · high RV | 8 | −0.13 | 4 | −1.12 | 1 | −1.87 | 2 |
| All low RV | 15 | +0.08 | 8 | +0.35 | 10 | −0.06 | 7 |
| All high RV | 12 | −0.13 | 6 | −1.12 | 1 | −1.87 | 2 |

## Sources and timing checks

- **Market clock.** [Common sources](market_sources.csv) and [history lengths](market_coverage.csv). Primary prices exclude 25 Dec and 1 Jan. Use NY 17:00 OANDA bars from 2005, with Yahoo from 2 Dec 2026. On 21 Dec the last available quote was at 16:58 for AUD and NZD, 16:59 for the other legs. Before 2005 use the final timed minute in the preceding hour where available. MXN and CHF use snapshots of uncertain time through 2004. The first January is 2001 for NZD, 2003 for CHF and MXN, and 2000 otherwise. The 2003 CHF and MXN entries lack a full 200-session mean. The noon table provides a separate full-history comparison.
- **Early quotes.** [Clock diagnostics](market_clocks.csv) and [turn-specific check](t10_paths.csv). In January 2000 the RV lookback would contain four marks ending over five minutes early. The prior 252-observation RV median was unavailable. The two earliest qualifying low-RV uptrends were January 2001 and 2002. Every one of their 21 entry-window marks ended within two minutes of 17:00 NY. The pre-2005 entry and January exit lags never exceed one minute.
- **Intraday.** For USDJPY only, use the C12 early MT5 bars through 2004, grouped by the following 17:00 NY cut. Use OANDA trading-day ranges thereafter. Report all observed weekday ranges, including thin holiday quotes if present. Confining extrema to dates with a regular close leaves the 1% and 2% excursion counts unchanged. One-minute OANDA data verify the 2019 low. Venue ranges are indicative and cannot certify barrier events.
- **BoJ.** C12 decision dates in Tokyo, corroborated by BIS effective rates. The only historical December hike came on 19 Dec 2025, effective 22 Dec. The latest BIS observation was 15 Dec 2026. Use FinancialJuice reports 9900011 and 9900024 at 02:53:06 UTC on 18 Dec 2026. TradingView ID 1001645337901 confirms the decision and forecast. The Fed range is in report 9887244. [Dated receipts](t10_sources.csv).
- **Controls.** JGB 2y, last available through each NY close. Direct leveraged funds appear for yen futures and intermittently for EURJPY. [Additional leg splits](t10_legs.csv) give the US 2y and both currencies’ futures separately, with percentages and horizons as in the turn ledger. Positive base-leg positions mean long the currency against USD. The yen leg always uses the JPY futures sign. Untimed or stale direct crosses remain empty.
