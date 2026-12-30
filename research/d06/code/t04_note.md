# Core PCE · pricing, sensitivities and event dates

[Scan](../stands_out.md) · [C12 splits and nearest dates](t04_states.md) · [All slopes](t04_slopes.csv) · [Pricing](t04_pricing.csv) · [Friday strip](t04_friday.csv) · [Source receipts](t04_sources.csv)

## The 2y sensitivity is concentrated

**15 releases, 13 distinct next meetings.** The condition is more than 70% priced for a hike at the next FOMC and the Treasury 2y higher over five marks ending before release. D0 runs from the last mark before the announcement to the first after it. The 24 Feb 2023 print contributed +1.56 bp of the +1.82 bp/SD slope (86%). Each contribution is the centered surprise times the centered move divided by total squared centered surprises. The large response came when more than a full quarter-point was priced.

**Just one hot print with 17.5 to 25 bp priced.** On 30 May 2017, the +0.1 pp surprise coincided with a −2 bp 2y move. The 19.69 bp hike estimate relies on extrapolating the effective rate. Requiring two contract prices leaves four of the seven dates and no hot prints. Six of the seven surveys are retrospective. The split also compares different stages of the tightening cycle.

**Closest on the two headline inputs alone.** On 25 Nov 2015, 82.7% was priced and the 2y had risen 7 bp over five marks. On a −0.1 pp miss, the 2y move was 0 bp and DXY moved +0.27% on D0. One observation. The full C12 ranking considers more variables.

Price is the implied next decision in bp. Run-up is the preceding five-mark US 2y move in bp. Surprise is m/m actual less survey in pp. Rate changes are bp and currencies use 100 × log(end/start).

| Release | Price | Run-up | Surprise | SD | 2y bp | 10y bp | DXY | USDJPY | EURUSD | USDCAD | USDSGD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2015-11-25 | +20.7 | +7 | −0.1 | −1.53 | 0 | −1 | +0.27 | +0.14 | −0.17 | −0.13 | −0.37 |
| 2016-11-30 | +22.1 | +1 | 0.0 | 0.00 | +2 | +7 | +0.56 | +1.83 | −0.57 | +0.05 | +0.59 |
| 2017-05-30 | +19.7 | +2 | +0.1 | +1.56 | −2 | −4 | −0.12 | −0.36 | +0.20 | +0.02 | −0.15 |
| 2017-11-30 | +22.4 | +1 | 0.0 | 0.00 | 0 | +5 | −0.27 | +0.54 | +0.47 | +0.24 | +0.11 |
| 2018-08-30 | +23.7 | +7 | 0.0 | 0.00 | −3 | −3 | +0.13 | −0.61 | −0.34 | +0.56 | +0.22 |
| 2018-11-29 | +22.0 | +2 | −0.1 | −1.68 | 0 | −3 | −0.01 | −0.18 | +0.23 | +0.05 | −0.17 |
| 2022-01-28 | +30.0 | +10 | 0.0 | 0.00 | −3 | −3 | +0.01 | −0.11 | +0.05 | +0.25 | +0.24 |
| 2022-02-25 | +28.1 | +2 | 0.0 | 0.00 | +1 | +1 | −0.54 | 0.00 | +0.69 | −0.93 | −0.20 |
| 2022-03-31 | +43.3 | +18 | 0.0 | 0.00 | −3 | −3 | +0.53 | −0.11 | −0.83 | +0.20 | +0.20 |
| 2022-08-26 | +64.3 | +13 | −0.1 | −1.05 | +2 | +1 | +0.30 | +0.76 | −0.11 | +0.88 | +0.43 |
| 2022-09-30 | +65.9 | +5 | +0.1 | +1.05 | +6 | +7 | −0.12 | +0.22 | −0.13 | +1.05 | +0.20 |
| 2022-12-23 | +32.7 | +1 | 0.0 | 0.00 | +7 | +8 | −0.11 | +0.34 | +0.18 | −0.38 | −0.21 |
| 2023-01-27 | +25.9 | +8 | 0.0 | 0.00 | +2 | +3 | +0.09 | −0.31 | −0.21 | −0.08 | +0.04 |
| 2023-02-24 | +30.3 | +4 | +0.2 | +2.16 | +12 | +7 | +0.58 | +1.33 | −0.47 | +0.43 | +0.57 |
| 2023-06-30 | +21.5 | +10 | 0.0 | 0.00 | 0 | −4 | −0.42 | −0.31 | +0.43 | −0.04 | −0.32 |

## D0 per one positive surprise SD

From the last mark before release to the first after it. Counts give hotter, in-line and softer releases. The 25 bp cut separates a partial or full quarter-point hike from pricing for more. Small samples make even the signs unreliable. The same-date row excludes the eleven lagged ZQ.c quotes.

| Pre-state | n | +/0/− | 2y bp | 10y bp | DXY | USDJPY | EURUSD | USDCAD | USDSGD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hike >70%, 2y up | 15 | 3/9/3 | +1.82 | +1.46 | +0.014 | +0.120 | −0.056 | +0.082 | +0.109 |
| Hike >70%, 2y flat/down | 11 | 2/7/2 | +4.81 | +4.52 | +0.174 | +0.315 | −0.169 | +0.178 | +0.148 |
| Hike ≤70%, 2y up | 61 | 6/36/19 | +0.41 | −0.67 | +0.090 | +0.110 | −0.060 | +0.057 | +0.043 |
| Hike ≤70%, 2y flat/down | 90 | 13/54/23 | +0.36 | +0.01 | +0.049 | +0.059 | −0.060 | +0.008 | +0.044 |
| Hike >70%, 2y up, ≤25 bp | 7 | 1/4/2 | −0.53 | −0.05 | −0.077 | −0.031 | +0.035 | +0.045 | +0.085 |
| Hike >70%, 2y up, >25 bp | 8 | 2/5/1 | +3.76 | +2.51 | +0.098 | +0.276 | −0.128 | +0.115 | +0.102 |
| Hike >70%, 2y up, ≤25 bp, two-contract strips | 4 | 0/3/1 | — | — | — | — | — | — | — |
| Hike ≤70%, same-date quotes | 140 | 19/82/39 | +0.34 | −0.30 | +0.063 | +0.083 | −0.056 | +0.032 | +0.044 |
| 2y down | 85 | 12/52/21 | +0.49 | +0.04 | +0.054 | +0.086 | −0.052 | +0.030 | +0.044 |
| 2y flat | 16 | 3/9/4 | +1.18 | +0.99 | +0.025 | −0.014 | −0.095 | −0.043 | +0.054 |
| Strict calendar quotes | 24 | 2/17/5 | −0.27 | −0.60 | +0.122 | +0.197 | −0.018 | +0.073 | +0.125 |

The [C03 ledger](https://github.com/mayank201181/Claudemacrotrades/tree/9d8052a742960f610468e3fbab950ae261984177/research/c03) supplies monthly prints and calendar surveys. Of 177 releases, 32 have a qualifying pre-release survey and 145 use retrospective estimates. The joint group has 2 pre-release surveys. Only 24 observations overall have a strict survey and enough earlier strict surveys to form an SD. That leaves 0 in the joint group. 3 actuals use a first-print calendar proxy.

For each print at time t, divide the raw miss by the sample SD of all prior misses in the three calendar years ending just before t. Include zero misses and require eight observations. The 2009–11 history seeds the scale. For 23 Dec 2026 the window starts 23 Dec 2023 at 13:30 UTC and ends just before 23 Dec 2026 at 13:30 UTC, giving 0.0500 pp (n=34). Fit each slope with an intercept, including in-line prints, only for n ≥5 with variation in the regressor. No surprise is known when defining the market state.

Treasury CMT is around 15:30 New York, DXY uses a vendor daily mark assigned 21:00 UTC, and the four bilateral pairs extend C03 using the 17:00 New York bar in quoted orientation. [C12 states](t04_states.md) use each instrument’s own previous mark. The pricing date is anchored to the last US 2y session. Market closures can postpone D0. Each endpoint is dated in the [ledger](t04_events.csv). D1, D5 and D20 end one, five and twenty observed sessions after D0, retaining the pre-print base. DRIFT_1_5 runs from D0 to D5. Incomplete windows are left empty. Intervening events matter most at longer horizons. The code checks both all-survey and strict-survey slopes against C03 for both Treasury yields and DXY over all five windows. The four bilateral pairs have no published C03 core PCE cells.

## What the meeting filter measures

| Source | First PCE | Last PCE | n | Hike >70% |
| --- | ---: | ---: | ---: | ---: |
| pyfedwatch | 2012-01-30 | 2023-08-31 | 139 | 24 |
| ZQ.c | 2023-09-29 | 2024-07-26 | 11 | 0 |
| aistatcharts | 2024-08-30 | 2026-06-25 | 22 | 0 |
| FedWatch | 2026-07-30 | 2026-11-25 | 5 | 2 |

Use the next scheduled FOMC, including the originally scheduled 18 Mar 2020 decision ahead of the emergency actions. For July–November 2026 sum the public FedWatch archive’s probability mass above the current range. July and August use settlement exports. September–November use US trade-day snapshots during the post-close market break. For other dates estimate a signed step from monthly ZQ prices. With adjacent 25 bp outcomes the implied probability of any hike is the step divided by 25 bp, bounded to [0, 1]. Thus a step strictly above 17.5 bp enters the high group, even when 50 or 75 bp is in play. This is a proxy. A futures mean alone cannot identify a general probability distribution. Term premia, the effective-rate basis and month ends matter.

For a decision on day d in a D-day month, assume the new rate applies the next day. Use rate = 100 less contract price. For a clean following month (post), multiply following less meeting-month rate by D/d. For a clean unexpired preceding month (pre), multiply meeting less preceding rate by D/(D−d). Only a month free of scheduled decisions qualifies. Prefer the less amplified pair and require at least four days in the denominator. When neither qualifies use C12’s current-month EFFR strip (MTD) or, for a future month, project the most recent H.15 EFFR strictly before the quote through decision day (EFFR) and scale the rate difference by D/(D−d). No subsequent Fed action or post-release contract price is used.

Data span several public archives. The early history uses named ZQ contracts with positive volume. The ZQ.c series maps the current calendar month to the nearby contract and later months to successive contracts. Its UTC day bars can contain trades after 17:00 New York, so all eleven use the preceding completed UTC day, one date earlier than the 2y mark. No bridge date enters the high group. The aistatcharts delivery-month series uses settlement or close. These methods may disagree around 70%. A single official timestamped archive would improve this split.

On 18 Dec 2026 the January and February 2027 Yahoo ZQ last-trade stamps were 16:59:57 and 16:59:48 New York. The 18.0 bp implied spread × 31/27 isolates the 27 Jan step because February has no decision. C12 gives 20.67 bp (82.7%). The vendor daily close field gives 21.24 bp (85.0%). Both clear 70%. The [derived spread receipt](t04_friday.csv) preserves the snapshot after the vendor’s last-trade metadata rolls. The provisional state can change before the 22 Dec close.
