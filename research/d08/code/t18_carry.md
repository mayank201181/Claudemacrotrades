# 18 · EM carry, concentration and the year turn

[Scan](../stands_out.md) · [Annual spread ledger](t18_turns.csv) · [Monthly controls](t18_other_months.csv) · [Legs and basket](t18_events.csv) · [Pre-state and nearest](t18_states.md) · [Inputs](t18_sources.csv) · [Prices](market_sources.csv)

## Provisional basket at 21 December 2026

Use the higher-rate currencies against the lower-rate ones only if live forward and NDF quotes still favour that ranking at entry. The policy gap alone implies +0.26 pp over 24 Dec 2026 → 15 Jan 2027 under static rates for 22 calendar days. Turn basis, NDF pricing and dealing costs can consume that much. Treat this as a check on the hurdle.

| Leg | Policy % | Last mark or decision | vs US pp | Tercile cuts pp | Weight % | Spot | 5d / 21d % | TFF rank |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MXN | 6.25 | 2026-12-17 | 2.125 | 4.090 / 5.458 | −25 | 19.9490 | +0.77 / +4.15 | 31.5 |
| BRL | 13.75 | 2026-12-15 | 9.625 | 7.625 / 10.708 | +50 | 5.6416 | −2.46 / −4.54 | 76.1 |
| ZAR | 7.25 | 2026-12-11 | 3.125 | 3.708 / 5.375 | +50 | 17.7133 | +0.58 / +0.77 | 27.1 |
| INR | 6.00 | 2026-12-04 | 1.875 | 3.517 / 5.792 | −50 | 92.3600 | +0.20 / −1.00 | — |
| IDR | 6.25 | 2026-12-16 | 2.125 | 3.542 / 6.042 | −25 | 18380.2466 | −0.20 / +0.64 | — |

- **Rank.** At the last common observation strictly before entry, order currencies by local effective policy rate less the US rate. Buy the two highest and sell the two lowest with equal initial USD amounts. A tie divides the remaining slots equally. The 6.25% IDR/MXN tie divides one short slot. A weight of +50 means long USD 50 of that currency. Re-rank once per turn. No within-window rebalancing. For the coming turn the intended rank date is 23 Dec, for entry on 24 Dec if all marks exist.
- **Clocks.** [Live inputs](t18_live.csv) show each policy observation. BIS has the US midpoint of 4.125% and Brazil at 13.75% through 15 Dec and South Africa at 7.25% through 11 Dec. The [dated receipts](t18_sources.csv) identify the 9 Dec Brazil and 17 Dec Mexico holds, the 16 Dec Bank Indonesia hike and RBI release 64116 of 4 Dec. The BIS India series ends on 19 Oct. The provisional basket includes those subsequent decisions. A stale policy mark or new decision can change the weights.
- **Positioning.** Leveraged-fund net percentiles refer to long local currency futures over three years, report 16 Dec, released 18 Dec. BRL positioning is considerably longer than ZAR. No matching TFF for IDR or INR. At 21 Dec, MXN and ZAR are at 16:59 NY, BRL at 16:45 NY, INR at 14:49 NY and IDR at the ECB reference. [Five closing conventions](close_check.csv).
- **Mismatch.** BRL and ZAR were both in the top pair on 4 turns, with 3 gains through 15 Jan. The exact provisional basket occurred 0 times. USDBRL declined in 10/11 above-both turns, but only 2 followed a negative 21-session move. The largest such preceding decline was −3.29%, against −4.54% over 19 Nov–21 Dec 2026. The [event rows](t18_events.csv) give the actual pre-close and 21-mark origins.

- **Current basket trend.** The geometric basket index defined below rose +1.20% over 14 Dec–21 Dec and +2.53% over 19 Nov–21 Dec 2026, but remained below both moving averages. From the last joint marks by 24 Dec to the last by 15 Jan, all 10 below-both turns produced a positive spot spread, median +1.87 pp. None of those 10 had also risen over both periods before entry. The full current combination has no precedent in the sample.

## Dates and units

Use the common sample from the first December with all five BIS rates, 2005, to January 2026. For each currency the main entry is the last joint date on or before 24 Dec. Exits are the last joint dates on or before 8 or 15 Jan. The longer holding periods span 21–25 calendar days. MXN and ZAR use 17:00 NY, BRL and INR H.10 noon NY and IDR the ECB reference cross. These observed dates can differ from a tradable holiday calendar. H.10 is a retrospective fixing archive, with delayed publication. The leg prices have different clocks. A simultaneous fill is unverified. Individual C12 state ends at each asset’s last observed close strictly before entry.

For USDXXX quoted in local units per dollar, pair change is 100 × (end / start − 1). The inverted local return is 100 × (start / end − 1). Spread in pp is weighted long **less** weighted short local returns on USD 100 per side, before financing, costs and slippage. To express per USD 200 gross, halve the figure. A negative USD pair return is local appreciation. Worst means the lowest common daily close from entry, excluding intraday moves.

The [rate and weight ledger](t18_turns.csv) uses BIS WS_CBPOL observations effective by the rank date, including earlier national conventions. Those histories can be revised. Ranking five common observations earlier leaves the turn spread unchanged in all 21 years. For the separate accrual proxy, hold entry rates flat. If d is the number of calendar days and rates are annual percentages, multiply the inverted gross spot return by (1 + local × d / 36,500) / (1 + US × d / 36,500). Apply the same signed dollar weights. Forward points, delivery restrictions and basis are absent. Do not read the proxy as realised P&L.

For [basket conditioning](t18_states.md) only, apply that turn’s selected weights to the log of each local spot series over the trailing 300 common observations and exponentiate, rebased to 100 at the first mark. Use C12 on that geometric price for the pre-state. The post-entry spread remains arithmetic. No single TFF contract exists for this composite.

## Dates, denominators and concentration

All rows use the 24 Dec → 15 Jan convention unless explicitly changed. For alternatives, keep the original weights except where ranking itself changes. The 31 Dec split starts fresh notionals at the year-end mark. For the H.10 check use the same dates with MXN and ZAR replaced by noon NY fixes. All entries are spot spreads in pp.

| Window or portfolio | Up / n | p25 | Median | p75 | Mean | Worst |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 Dec → 8 Jan | 17/21 | +0.11 | +0.83 | +1.64 | +1.18 | −1.23 |
| 24 Dec → 15 Jan | 17/21 | +0.48 | +1.83 | +2.98 | +1.79 | −1.16 |
| 24 Dec → last mark by 31 Dec | 14/21 | −0.42 | +0.20 | +1.15 | +0.54 | −2.18 |
| Last mark by 31 Dec → 15 Jan, reset notionals at 31 Dec | 17/21 | +0.25 | +1.17 | +2.53 | +1.25 | −2.84 |
| Actual 24 Dec entries only → 15 Jan | 8/10 | +1.27 | +2.08 | +2.91 | +1.93 | −1.16 |
| One joint mark before main entry → 15 Jan | 19/21 | +0.57 | +1.55 | +3.08 | +1.87 | −0.68 |
| First joint mark on or after 24 Dec → 15 Jan | 19/21 | +0.69 | +1.71 | +2.34 | +1.67 | −1.16 |
| H.10 noon for MXN and ZAR too → 15 Jan | 17/21 | +0.71 | +1.77 | +2.50 | +1.74 | −1.16 |
| Rate ranking five joint observations earlier → 15 Jan | 17/21 | +0.48 | +1.83 | +2.98 | +1.79 | −1.16 |
| BRL and ZAR both in high pair → 15 Jan | 3/4 | +1.46 | +2.50 | +3.10 | +2.06 | −1.16 |
| Fixed 21 Dec 2026 weights → 8 Jan | 13/21 | −0.42 | +0.25 | +0.94 | +0.18 | −4.64 |
| Fixed 21 Dec 2026 weights → 15 Jan | 11/21 | −1.50 | +0.43 | +1.44 | +0.10 | −3.73 |
| Worst daily mark from entry through 15 Jan | 0/21 | −1.13 | −0.09 | 0.00 | −0.59 | −3.04 |
| Losing exits only → 15 Jan | 0/4 | −0.56 | −0.29 | −0.23 | −0.49 | −1.16 |
| Other months, 24th → following 15th | 121/231 | −1.35 | +0.08 | +1.47 | +0.06 | −7.56 |
| Other months excluding overlapping ties | 118/227 | −1.35 | +0.07 | +1.49 | +0.07 | −7.56 |

The worst mark was −3.04 pp on 04 Jan 2023 from 23 Dec 2022. The same basket ended at −0.36 pp on 13 Jan 2023. The four negative final returns ranged from −1.16 to −0.22 pp.

## What paid

Same 24 Dec → 15 Jan window. Re-rank after each exclusion. The short row is positive when the low-rate side weakened. Only the two labelled accrual rows use policy interest.

| Window or portfolio | Up / n | p25 | Median | p75 | Mean | Worst |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Top two alone | 17/21 | +0.38 | +1.36 | +2.39 | +1.45 | −2.66 |
| Short bottom two alone | 11/21 | −1.10 | +0.08 | +1.25 | +0.34 | −3.84 |
| Both sides | 17/21 | +0.48 | +1.83 | +2.98 | +1.79 | −1.16 |
| Highest minus lowest only | 16/21 | +0.87 | +1.80 | +2.82 | +1.38 | −2.42 |
| Frozen accrual alone | 21/21 | +0.20 | +0.27 | +0.32 | +0.26 | +0.09 |
| Spot with accrual | 19/21 | +0.71 | +2.17 | +3.32 | +2.05 | −0.97 |
| Exclude MXN, re-rank four | 16/21 | +0.20 | +2.13 | +2.60 | +1.52 | −1.84 |
| Exclude BRL, re-rank four | 15/21 | −0.25 | +0.44 | +2.45 | +1.16 | −1.74 |
| Exclude ZAR, re-rank four | 17/21 | +0.65 | +1.42 | +2.33 | +1.32 | −0.51 |
| Exclude INR, re-rank four | 19/21 | +0.31 | +1.33 | +1.79 | +1.52 | −1.59 |
| Exclude IDR, re-rank four | 17/21 | +0.51 | +1.54 | +2.67 | +1.63 | −2.20 |

Both sides made money on 7/21 turns. The long side gained in 17/21 and the short side in 11/21. Average contributions below include zero for an inactive position. The sums can differ by rounding. BRL, MXN and ZAR explain almost all of the mean result. In particular, MXN has been on both sides.

| Leg | Long n | Short n | Long wins | Short wins | Long pp | Short pp | Total pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MXN | 9 | 11 | 8 | 6 | +0.40 | +0.19 | +0.59 |
| BRL | 18 | 3 | 16 | 2 | +0.60 | +0.02 | +0.62 |
| ZAR | 6 | 9 | 4 | 5 | +0.23 | +0.35 | +0.58 |
| INR | 5 | 11 | 5 | 5 | +0.17 | −0.06 | +0.11 |
| IDR | 4 | 9 | 2 | 4 | +0.06 | −0.17 | −0.11 |

## Returns by policy differential and trend

Each currency has 21 completed turns. L/M/H are descriptive terciles of that currency’s own December policy differential across those 21 years. Interpolate the 1/3 and 2/3 quantiles and put equality in the lower tier, leaving an uneven ZAR split. These full-history labels are separate from the observable yearly ranking. Above means USDXXX above both its 50- and 200-session means at the last observation before entry. Below means at or below both means. Mixed covers the other states.

24 Dec → 15 Jan. Trend cells are median USD pair changes in % (n). Other columns use the whole stated tier. Local reverses the quotation exactly. The medians of spot, carry and total need not add. [All counts and both horizons](t18_thirds.csv)

| USD pair | Tier | Above | Mixed | Below | Down / n | USD pair | Local | Accrual | Local + accrual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| USDMXN | L | +2.77 (2) | +1.33 (1) | −0.20 (4) | 3/7 | +0.83 | −0.82 | +0.20 | −0.72 |
| USDMXN | M | +1.22 (2) | −1.61 (1) | −2.06 (4) | 6/7 | −1.61 | +1.64 | +0.26 | +1.97 |
| USDMXN | H | +0.57 (2) | −1.64 (2) | −0.96 (3) | 5/7 | −0.96 | +0.97 | +0.34 | +1.31 |
| USDMXN | All | +1.93 (6) | −0.14 (4) | −1.30 (11) | 14/21 | −1.22 | +1.24 | +0.26 | +1.47 |
| USDBRL | L | −3.15 (3) | −0.06 (2) | +0.44 (2) | 5/7 | −2.00 | +2.04 | +0.32 | +2.47 |
| USDBRL | M | −2.33 (3) | −0.42 (3) | −0.70 (1) | 6/7 | −0.70 | +0.71 | +0.54 | +1.33 |
| USDBRL | H | −2.32 (5) | −1.93 (2) | — (0) | 6/7 | −2.00 | +2.04 | +0.75 | +2.85 |
| USDBRL | All | −2.33 (11) | −0.78 (7) | −0.09 (3) | 17/21 | −1.87 | +1.90 | +0.54 | +2.47 |
| USDZAR | L | −0.66 (2) | −0.97 (1) | −0.64 (4) | 4/7 | −0.97 | +0.98 | +0.19 | +1.13 |
| USDZAR | M | −0.37 (3) | +2.57 (2) | +1.61 (3) | 3/8 | +2.03 | −1.99 | +0.30 | −1.74 |
| USDZAR | H | −0.74 (3) | −1.53 (3) | — (0) | 4/6 | −1.13 | +1.15 | +0.39 | +1.53 |
| USDZAR | All | −0.55 (8) | +0.72 (6) | +0.68 (7) | 11/21 | −0.37 | +0.37 | +0.29 | +0.68 |
| USDINR | L | +0.13 (4) | −2.24 (1) | −0.08 (2) | 4/7 | −0.24 | +0.24 | +0.11 | +0.31 |
| USDINR | M | −0.76 (3) | −0.34 (2) | −0.79 (2) | 5/7 | −0.76 | +0.76 | +0.27 | +0.98 |
| USDINR | H | −1.51 (4) | +0.78 (3) | — (0) | 4/7 | −0.34 | +0.34 | +0.46 | +0.80 |
| USDINR | All | −0.67 (11) | +0.22 (6) | −0.47 (4) | 13/21 | −0.34 | +0.34 | +0.27 | +0.80 |
| USDIDR | L | +0.89 (3) | −0.96 (2) | −0.56 (2) | 3/7 | +0.79 | −0.78 | +0.10 | −0.73 |
| USDIDR | M | +0.03 (4) | −3.45 (1) | −0.45 (2) | 4/7 | −0.11 | +0.11 | +0.25 | +0.45 |
| USDIDR | H | −0.43 (3) | −1.25 (4) | — (0) | 4/7 | −0.43 | +0.43 | +0.44 | +0.81 |
| USDIDR | All | +0.03 (10) | −2.71 (7) | −0.45 (4) | 11/21 | −0.11 | +0.11 | +0.25 | +0.45 |

## Other months and mechanism

Apply identical ranks, clocks and USD notionals to each month from Dec 2005 through Nov 2026, from last joint date by the 24th to last joint date by the next 15th. Ties in Aug–Nov 2018 straddled both cutoffs, so the overlapping positions netted to USD 100 gross. The comparison above also excludes these four windows. October and November 2026 use the latest Indian official observation through 19 Oct. All entries here are spot spreads in pp.

| Entry month | Up / n | p25 | Median | p75 | Mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| 01 | 14/21 | −0.96 | +0.48 | +1.91 | +0.49 |
| 02 | 8/21 | −1.35 | −0.74 | +1.26 | −0.38 |
| 03 | 14/21 | −0.46 | +0.55 | +2.01 | +0.70 |
| 04 | 13/21 | −0.30 | +0.64 | +1.43 | +0.61 |
| 05 | 12/21 | −1.58 | +0.07 | +1.65 | +0.05 |
| 06 | 14/21 | −0.35 | +0.92 | +1.73 | +0.76 |
| 07 | 7/21 | −2.06 | −1.01 | +0.49 | −0.57 |
| 08 | 10/21 | −1.48 | −0.19 | +0.64 | −0.24 |
| 09 | 13/21 | −1.96 | +0.82 | +1.71 | −0.18 |
| 10 | 8/21 | −0.93 | −0.18 | +1.23 | −0.01 |
| 11 | 8/21 | −1.40 | −0.47 | +0.38 | −0.56 |
| 12 | 17/21 | +0.48 | +1.83 | +2.98 | +1.79 |

**Mechanism.** The [BIS Quarterly Review, 5 Mar 2019](https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress) documents dealer balance-sheet constraints at reporting dates and earlier dollar-funding spikes against EUR and JPY. On 24 Dec, OANDA's activity field was a median 46% for MXN and 49% for ZAR of each preceding 20-session median ([14 observed holidays per pair](t18_activity.csv)). Dealer capacity can recover in January. That is a possible channel for the larger January leg. These broker observations cannot measure global flows. The specific flow story for BRL, INR and IDR is unknown.

## Annual ledger

Weights are in % of one side. All moves are in pp from the listed start, through the last common mark by the respective January date. Worst is through the final exit. The final column adds the static policy accrual estimate to each leg before aggregation.

| Rank on | Start | End | Local weights % | To 8 Jan | To 15 Jan | Worst mark | With accrual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2005-12-22 | 2005-12-23 | 2006-01-13 | BRL +50 ZAR −50 INR −50 IDR +50 | −1.23 | −0.22 | −1.53 | +0.30 |
| 2006-12-21 | 2006-12-22 | 2007-01-12 | MXN −50 BRL +50 INR −50 IDR +50 | +0.48 | +0.40 | 0.00 | +0.65 |
| 2007-12-21 | 2007-12-24 | 2008-01-15 | MXN −50 BRL +50 ZAR +50 INR −50 | +1.64 | +2.67 | 0.00 | +2.89 |
| 2008-12-23 | 2008-12-24 | 2009-01-15 | MXN −50 BRL +50 ZAR +50 INR −50 | +4.91 | +2.33 | 0.00 | +2.66 |
| 2009-12-23 | 2009-12-24 | 2010-01-15 | MXN −50 BRL +50 ZAR +50 INR −50 | −0.22 | −1.16 | −1.50 | −0.97 |
| 2010-12-22 | 2010-12-23 | 2011-01-14 | MXN −50 BRL +50 ZAR −50 IDR +50 | +0.26 | +0.48 | −0.31 | +0.71 |
| 2011-12-22 | 2011-12-23 | 2012-01-13 | MXN −50 BRL +50 ZAR −50 INR +50 | +0.08 | +2.03 | −0.96 | +2.31 |
| 2012-12-21 | 2012-12-24 | 2013-01-15 | MXN −50 BRL +50 ZAR −50 INR +50 | +0.11 | +1.12 | −0.08 | +1.30 |
| 2013-12-23 | 2013-12-24 | 2014-01-15 | MXN −50 BRL +50 ZAR −50 INR +50 | +1.49 | +3.44 | 0.00 | +3.73 |
| 2014-12-23 | 2014-12-24 | 2015-01-15 | MXN −50 BRL +50 ZAR −50 INR +50 | +0.83 | +1.83 | −0.09 | +2.17 |
| 2015-12-23 | 2015-12-24 | 2016-01-15 | MXN −50 BRL +50 ZAR −50 IDR +50 | +2.70 | +4.61 | −1.56 | +4.99 |
| 2016-12-22 | 2016-12-23 | 2017-01-13 | MXN −50 BRL +50 ZAR +50 IDR −50 | +3.02 | +4.40 | 0.00 | +4.71 |
| 2017-12-21 | 2017-12-22 | 2018-01-12 | MXN +50 BRL +50 INR −50 IDR −50 | +1.87 | +2.33 | 0.00 | +2.45 |
| 2018-12-20 | 2018-12-21 | 2019-01-15 | MXN +50 BRL −25 ZAR +50 INR −25 IDR −50 | +1.18 | +3.22 | 0.00 | +3.32 |
| 2019-12-23 | 2019-12-24 | 2020-01-15 | MXN +50 BRL −50 ZAR +50 IDR −50 | −0.39 | −0.23 | −1.13 | −0.11 |
| 2020-12-22 | 2020-12-23 | 2021-01-15 | MXN +50 BRL −50 ZAR −50 INR +50 | +4.40 | +3.68 | 0.00 | +3.77 |
| 2021-12-22 | 2021-12-23 | 2022-01-14 | MXN +50 BRL +50 ZAR −50 IDR −50 | +1.35 | +1.61 | −0.01 | +1.84 |
| 2022-12-22 | 2022-12-23 | 2023-01-13 | MXN +50 BRL +50 INR −50 IDR −50 | −0.33 | −0.36 | −3.04 | +0.01 |
| 2023-12-21 | 2023-12-22 | 2024-01-12 | MXN +50 BRL +50 INR −50 IDR −50 | +0.50 | +0.65 | −0.41 | +0.95 |
| 2024-12-23 | 2024-12-24 | 2025-01-15 | MXN +50 BRL +50 INR −50 IDR −50 | +0.53 | +1.71 | −1.33 | +2.01 |
| 2025-12-23 | 2025-12-24 | 2026-01-15 | MXN +50 BRL +50 INR −50 IDR −50 | +1.55 | +2.98 | −0.46 | +3.36 |
