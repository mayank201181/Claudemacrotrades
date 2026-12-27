# Chinese official PMI | intraday and close windows

[ForexFactoryScraper archive](https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) · [Calendar check](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/nonus_calendar_tradingview_20261226.csv) · [Every observation](t07_marks.csv) · [Every split](t07_splits.csv) · [Current state](t07_state.csv).

### Measurement

- All 180 manufacturing and 180 non-manufacturing dates from Jan 2012 through 30 Nov 2026. Forex Factory actual less that calendar’s own forecast, standardized after subtracting the mean of earlier surprises and dividing by their sample SD. Expanding history from 2007, minimum 12 prior nonmissing surprises. The first manufacturing survey in the file is in 2009. Non-manufacturing forecasts first appear on 31 Mar 2018 (105 scored raw surprises). Pre-survey dates have no surprise and remain in the all-release base. No private PMI is used.
- Non-manufacturing combines services and construction. The two official releases often coincide. The archive clock can be the data vendor’s first update. The staged TradingView file agrees on all 12 June–November 2026 actuals and their timestamps. Its manufacturing forecasts differ for July, August and October. Its non-manufacturing forecasts are blank. Keep one forecast source throughout. The 31 Dec 2026 calendar entry has no outcome.
- AUDUSD and USDCNH use OANDA completed minutes, endpoint no more than two minutes old and no intervening quote gap over five minutes. Price at t is the last minute ending by t. Closing marks use dealer 17:00 New York through September 2026 and the Yahoo hour ending at 17:00 NY after that. No daily Yahoo FX label is used. No weekend FX bar is substituted.
- Hong Kong opens at many release times. Previous local close to 10:00 or 10:30 is a separate opening comparison. For COMEX, the 01:00–02:00 UTC overlap around a 01:30 release is distinct from a pre-tick response. Yahoo five-minute data cover only the latest weeks. CME iron ore has no intraday bars here. Its price indications often have zero volume. Calendar Sunday placeholders in TIO and Saturday shells in HSCEI are off-session. All weekday blanks remain. COMEX roll crossings are omitted with the C33 roll calendar.
- The domestic contracts use the [Chinese futures archive](https://github.com/liuyan122/cn-market-history/tree/b5b1076d96ead1634c3290612aba16ff29a6dfed/futures), with earlier outright history by open interest. At 09:30 China time use the completed 09:00 bar versus 09:30 and 10:00 bar closes. The last price at 10:30 is from before the 10:15–10:30 break. Bars stamped 10:30 start after it. Available 30-minute records begin March 2024 for ore and November 2024 for copper. Night trading for 28 Dec is excluded. Local main contracts can roll.
- D0 uses the first exchange session on or after the release. Same-date closes are also shown. Both D0 and the subsequent session are capped at release date +2 calendar days. A calendar blank never advances the counter. For year crossings the marked December and January legs appear separately. When 31 Dec is closed, the final December close is the boundary. A zero first leg means the start is that same close.
- C12 states end at the prior market close. AUD leveraged-fund TFF uses 232741 with actual disclosure dates. No direct series on the other instruments. Nearest dates use the 24 or 25 Dec state, a published forecast and completed D0 and next observations. The current state is provisional until the release. [Dates and endpoints](../data/market_dates.csv).

### Same dates across the two copper venues

Cells give Shanghai up/n · COMEX up/n · median Shanghai less COMEX return in percentage points, prior close to D0. The clocks still differ when both dates match. [Pairs](t07_copper.csv).

| Alignment | Beat below 50 | Beat above 50 | Ordinary | All |
|---|---:|---:|---:|---:|
| Same end | 9/12 · 3/12 · +0.48 | 30/49 · 28/49 · -0.23 | 64/128 · 60/128 · -0.03 | 74/142 · 68/142 · -0.05 |
| Same start and end | 8/11 · 3/11 · +0.52 | 28/46 · 25/46 · +0.06 | 62/125 · 58/125 · -0.03 | 71/138 · 65/138 · -0.03 |

### Release comparisons

Cells show **up/n · median return % · median absolute return %** on the stated window. All uses every eligible release for that indicator. Ordinary has absolute standardized surprise below 1, including ordinary-sized beats and misses. THIN whenever n ≤ 10. Dates and directional binomial chances are in the split file. A dash means no observation. The number of common dates can differ across windows.

#### Manufacturing · last completed pre bar to +30 minutes (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 7/12 · +0.02 · 0.07 | 23/42 · +0.01 · 0.08 | 24/56 · -0.02 · 0.08 | 2/5 · -0.02 · 0.05 | 53/112 · -0.01 · 0.07 | 58/121 · -0.01 · 0.07 |
| USDCNH | 6/12 · -0.01 · 0.03 | 16/40 · -0.01 · 0.04 | 24/47 · +0.00 · 0.04 | 4/6 · +0.01 · 0.03 | 48/102 · -0.00 · 0.03 | 51/110 · -0.00 · 0.03 |
| COMEX copper | — | — | — | — | 0/1 · -0.18 · 0.18 | 0/1 · -0.18 · 0.18 |
| Shanghai copper | 1/3 · -0.17 · 0.17 | 3/5 · +0.16 · 0.21 | 1/7 · -0.15 · 0.17 | 1/2 · +0.09 · 0.17 | 5/17 · -0.15 · 0.17 | 5/17 · -0.15 · 0.17 |
| Dalian iron ore | 1/4 · -0.24 · 0.24 | 2/7 · -0.13 · 0.19 | 1/8 · -0.13 · 0.13 | 0/2 · -0.10 · 0.10 | 6/22 · -0.13 · 0.20 | 6/22 · -0.13 · 0.20 |

#### Manufacturing · last completed pre bar to +60 minutes (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 9/12 · +0.07 · 0.08 | 23/42 · +0.02 · 0.11 | 26/55 · -0.01 · 0.09 | 3/5 · +0.02 · 0.05 | 59/111 · +0.01 · 0.10 | 65/120 · +0.02 · 0.10 |
| USDCNH | 4/12 · -0.02 · 0.06 | 14/39 · -0.03 · 0.07 | 19/44 · -0.01 · 0.06 | 3/6 · -0.01 · 0.05 | 38/97 · -0.02 · 0.06 | 41/105 · -0.02 · 0.06 |
| COMEX copper | — | — | — | — | 0/1 · -0.22 · 0.22 | 0/1 · -0.22 · 0.22 |
| Shanghai copper | 1/3 · -0.28 · 0.28 | 2/5 · -0.01 · 0.36 | 2/7 · -0.08 · 0.09 | 1/2 · +0.42 · 0.52 | 5/17 · -0.08 · 0.16 | 5/17 · -0.08 · 0.16 |
| Dalian iron ore | 0/4 · -0.20 · 0.20 | 1/7 · -0.19 · 0.19 | 2/8 · -0.33 · 0.38 | 0/2 · -0.22 · 0.22 | 5/22 · -0.19 · 0.27 | 5/22 · -0.19 · 0.27 |

#### Manufacturing · last intraday pre bar to release-date close (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 7/12 · +0.07 · 0.22 | 19/43 · -0.14 · 0.40 | 23/56 · -0.13 · 0.28 | 2/6 · -0.08 · 0.21 | 52/113 · -0.08 · 0.34 | 56/122 · -0.09 · 0.34 |
| USDCNH | 6/12 · +0.01 · 0.11 | 12/42 · -0.08 · 0.14 | 22/49 · -0.01 · 0.12 | 1/6 · -0.14 · 0.19 | 43/106 · -0.02 · 0.10 | 46/114 · -0.02 · 0.11 |
| COMEX copper | — | — | — | — | 0/1 · -2.68 · 2.68 | 0/1 · -2.68 · 2.68 |
| Shanghai copper | 1/3 · -0.08 · 0.50 | 1/5 · -0.32 · 0.43 | 2/7 · -0.13 · 0.29 | 0/2 · -0.27 · 0.27 | 6/17 · -0.12 · 0.32 | 6/17 · -0.12 · 0.32 |
| Dalian iron ore | 2/4 · -0.10 · 0.43 | 2/7 · -0.32 · 0.43 | 3/8 · -0.32 · 0.40 | 2/2 · +0.25 · 0.25 | 8/22 · -0.27 · 0.40 | 8/22 · -0.27 · 0.40 |

#### Manufacturing · last intraday pre bar to next close, ≤2 calendar days (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 4/12 · -0.43 · 0.63 | 15/32 · -0.06 · 0.60 | 18/45 · -0.08 · 0.52 | 0/4 · -0.27 · 0.27 | 38/92 · -0.08 · 0.56 | 41/97 · -0.08 · 0.57 |
| USDCNH | 7/12 · +0.11 · 0.19 | 10/32 · -0.11 · 0.19 | 20/40 · -0.01 · 0.18 | 2/4 · -0.11 · 0.29 | 41/87 · -0.02 · 0.18 | 43/92 · -0.02 · 0.19 |
| COMEX copper | — | — | — | — | 0/1 · -1.93 · 1.93 | 0/1 · -1.93 · 1.93 |
| Shanghai copper | 2/2 · +0.99 · 0.99 | 2/3 · +0.06 · 0.38 | 0/3 · -0.33 · 0.33 | 0/1 · -0.79 · 0.79 | 5/9 · +0.06 · 0.38 | 5/9 · +0.06 · 0.38 |
| Dalian iron ore | 0/2 · -0.63 · 0.63 | 2/4 · -0.83 · 1.63 | 2/3 · +0.51 · 0.51 | 1/1 · +0.51 · 0.51 | 5/11 · +0.00 · 0.51 | 5/11 · +0.00 · 0.51 |

#### Manufacturing · prior close to same-date close (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 8/12 · +0.16 · 0.26 | 21/43 · -0.01 · 0.42 | 21/56 · -0.14 · 0.34 | 4/6 · +0.12 · 0.28 | 51/113 · -0.09 · 0.36 | 56/122 · -0.09 · 0.36 |
| USDCNH | 5/12 · -0.02 · 0.15 | 11/42 · -0.07 · 0.13 | 28/58 · +0.00 · 0.11 | 1/6 · -0.18 · 0.21 | 45/114 · -0.03 · 0.10 | 49/123 · -0.03 · 0.11 |
| HSCEI | 8/11 · +0.51 · 1.07 | 18/42 · -0.22 · 0.68 | 20/48 · -0.38 · 1.03 | 4/6 · +0.42 · 0.78 | 47/99 · -0.10 · 0.86 | 51/108 · -0.12 · 0.88 |
| COMEX copper | 3/12 · -0.59 · 0.73 | 26/43 · +0.35 · 0.94 | 19/53 · -0.25 · 0.86 | 1/6 · -1.33 · 1.54 | 52/110 · -0.03 · 0.80 | 57/119 · -0.02 · 0.82 |
| CME iron ore | 6/12 · +0.00 · 0.21 | 22/43 · +0.01 · 0.33 | 22/51 · -0.09 · 0.24 | 3/6 · +0.01 · 0.05 | 49/108 · -0.01 · 0.26 | 55/117 · +0.00 · 0.28 |
| Shanghai copper | 8/11 · +0.18 · 0.24 | 23/40 · +0.11 · 0.64 | 18/49 · -0.26 · 0.54 | 2/5 · -0.67 · 0.67 | 49/101 · -0.02 · 0.59 | 55/110 · +0.01 · 0.60 |
| Dalian iron ore | 8/11 · +0.55 · 0.84 | 23/37 · +0.76 · 1.18 | 19/43 · -0.13 · 1.03 | 5/5 · +1.09 · 1.09 | 53/92 · +0.35 · 1.09 | 56/100 · +0.24 · 1.10 |

#### Manufacturing · prior close to first available close on/after release, ≤2 calendar days (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 8/13 · +0.14 · 0.28 | 30/59 · +0.01 · 0.42 | 37/88 · -0.12 · 0.33 | 5/9 · +0.10 · 0.29 | 73/160 · -0.09 · 0.36 | 85/178 · -0.05 · 0.36 |
| USDCNH | 6/13 · -0.01 · 0.11 | 19/57 · -0.06 · 0.13 | 44/88 · +0.00 · 0.14 | 3/9 · -0.17 · 0.18 | 71/158 · -0.01 · 0.11 | 79/176 · -0.01 · 0.12 |
| HSCEI | 10/13 · +0.51 · 1.07 | 31/56 · +0.03 · 0.82 | 37/84 · -0.34 · 1.02 | 5/8 · +0.42 · 1.09 | 80/153 · +0.04 · 0.93 | 89/169 · +0.08 · 0.95 |
| COMEX copper | 3/13 · -0.47 · 0.72 | 36/59 · +0.35 · 0.83 | 32/84 · -0.29 · 0.83 | 1/8 · -1.00 · 1.33 | 72/156 · -0.04 · 0.76 | 84/174 · -0.02 · 0.80 |
| CME iron ore | 6/13 · -0.02 · 0.22 | 28/59 · +0.00 · 0.79 | 31/80 · -0.16 · 0.61 | 4/8 · +0.01 · 0.05 | 63/152 · -0.06 · 0.53 | 73/170 · -0.06 · 0.61 |
| Shanghai copper | 9/12 · +0.21 · 0.43 | 32/53 · +0.13 · 0.61 | 33/78 · -0.13 · 0.62 | 3/8 · -0.53 · 0.60 | 72/144 · +0.01 · 0.61 | 82/158 · +0.06 · 0.61 |
| Dalian iron ore | 8/12 · +0.50 · 0.70 | 30/47 · +0.76 · 1.18 | 28/68 · -0.26 · 1.24 | 7/8 · +1.16 · 1.16 | 69/129 · +0.14 · 1.11 | 76/141 · +0.17 · 1.13 |

#### Manufacturing · prior close to subsequent close, ≤2 calendar days from release (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 5/13 · -0.27 · 0.49 | 22/41 · +0.01 · 0.49 | 25/61 · -0.16 · 0.64 | 0/4 · -0.17 · 0.17 | 52/116 · -0.06 · 0.55 | 57/125 · -0.06 · 0.55 |
| USDCNH | 6/13 · -0.01 · 0.17 | 13/40 · -0.09 · 0.16 | 28/61 · -0.03 · 0.13 | 1/4 · -0.18 · 0.34 | 49/115 · -0.02 · 0.13 | 53/124 · -0.02 · 0.14 |
| HSCEI | 6/11 · +0.34 · 1.43 | 22/34 · +0.68 · 1.08 | 25/50 · -0.01 · 1.76 | 2/4 · -0.37 · 1.78 | 54/96 · +0.38 · 1.44 | 58/103 · +0.34 · 1.44 |
| COMEX copper | 3/13 · -0.40 · 0.60 | 25/39 · +0.46 · 1.09 | 22/59 · -0.58 · 1.38 | 1/4 · -1.47 · 1.47 | 51/113 · -0.21 · 1.09 | 54/121 · -0.22 · 1.09 |
| CME iron ore | 5/13 · -0.79 · 3.88 | 23/39 · +0.66 · 2.87 | 24/57 · -0.67 · 3.83 | 3/4 · +0.60 · 1.92 | 52/111 · -0.36 · 3.58 | 58/119 · -0.21 · 3.58 |
| Shanghai copper | 5/9 · +0.29 · 0.90 | 19/31 · +0.49 · 0.97 | 23/47 · -0.06 · 0.85 | 0/2 · -0.95 · 0.95 | 48/89 · +0.16 · 0.93 | 53/95 · +0.25 · 0.96 |
| Dalian iron ore | 5/9 · +0.48 · 1.12 | 15/26 · +0.77 · 2.14 | 24/42 · +0.43 · 1.86 | 2/2 · +1.51 · 1.51 | 48/78 · +0.62 · 1.72 | 51/84 · +0.62 · 1.95 |

#### Manufacturing · last full hour close 30m before to first full hour close 30m after, copper only (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| COMEX copper | 0/3 · -0.17 · 0.17 | 3/5 · +0.16 · 0.16 | 3/7 · -0.07 · 0.21 | 2/2 · +0.18 · 0.18 | 6/17 · -0.14 · 0.17 | 6/17 · -0.14 · 0.17 |

#### Manufacturing · previous HK close to 10:00 Hong Kong, 09:30 release only (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| HSCEI | — | — | — | — | 1/1 · +0.10 · 0.10 | 1/1 · +0.10 · 0.10 |

#### Manufacturing · previous HK close to 10:30 Hong Kong, 09:30 release only (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| HSCEI | 0/3 · -0.57 · 0.57 | 1/5 · -1.00 · 1.00 | 2/7 · -0.76 · 1.02 | 1/2 · -0.19 · 0.80 | 3/17 · -0.61 · 0.62 | 3/17 · -0.61 · 0.62 |

#### Manufacturing · prior close to final Dec close when first mark is in Jan (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | — | 0/2 · +0.00 · 0.00 | 0/4 · +0.00 · 0.00 | 0/3 · +0.00 · 0.00 | 0/6 · +0.00 · 0.00 | 0/7 · +0.00 · 0.00 |
| USDCNH | — | 0/2 · +0.00 · 0.00 | 0/4 · +0.00 · 0.00 | 0/3 · +0.00 · 0.00 | 0/6 · +0.00 · 0.00 | 0/7 · +0.00 · 0.00 |
| HSCEI | — | 0/2 · +0.00 · 0.00 | 0/4 · +0.00 · 0.00 | 0/2 · +0.00 · 0.00 | 0/6 · +0.00 · 0.00 | 0/7 · +0.00 · 0.00 |
| COMEX copper | — | 0/2 · +0.00 · 0.00 | 0/4 · +0.00 · 0.00 | 0/2 · +0.00 · 0.00 | 0/6 · +0.00 · 0.00 | 0/7 · +0.00 · 0.00 |
| CME iron ore | — | 0/2 · +0.00 · 0.00 | 0/3 · +0.00 · 0.00 | 0/2 · +0.00 · 0.00 | 0/5 · +0.00 · 0.00 | 0/6 · +0.00 · 0.00 |
| Shanghai copper | — | — | 0/4 · +0.00 · 0.00 | 0/3 · +0.00 · 0.00 | 0/5 · +0.00 · 0.00 | 0/5 · +0.00 · 0.00 |
| Dalian iron ore | — | — | 0/4 · +0.00 · 0.00 | 0/3 · +0.00 · 0.00 | 0/5 · +0.00 · 0.00 | 0/5 · +0.00 · 0.00 |

#### Manufacturing · final Dec close to first close in Jan, ≤2 calendar days (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | — | 1/2 · -0.31 · 0.59 | 1/4 · -0.21 · 0.50 | 1/3 · -0.24 · 0.29 | 2/6 · -0.21 · 0.52 | 3/7 · -0.18 · 0.29 |
| USDCNH | — | 1/2 · -0.12 · 0.26 | 2/4 · -0.02 · 0.26 | 2/3 · +0.14 · 0.17 | 3/6 · -0.02 · 0.18 | 3/7 · -0.17 · 0.19 |
| HSCEI | — | 2/2 · +2.59 · 2.59 | 2/4 · -0.15 · 1.33 | 1/2 · +0.70 · 2.37 | 4/6 · +1.43 · 1.92 | 5/7 · +2.17 · 2.17 |
| COMEX copper | — | 1/2 · +1.36 · 1.36 | 1/4 · -0.29 · 0.48 | 0/2 · -0.51 · 0.51 | 1/6 · -0.29 · 0.48 | 2/7 · -0.29 · 0.66 |
| CME iron ore | — | 1/2 · +0.55 · 1.11 | 0/3 · -1.81 · 1.81 | 1/2 · +1.84 · 1.84 | 2/5 · +0.00 · 1.81 | 2/6 · -0.28 · 1.73 |
| Shanghai copper | — | — | 3/4 · +0.31 · 0.66 | 1/3 · -0.40 · 0.40 | 3/5 · +0.06 · 0.57 | 3/5 · +0.06 · 0.57 |
| Dalian iron ore | — | — | 1/4 · -0.73 · 1.68 | 2/3 · +2.26 · 2.26 | 2/5 · -0.44 · 2.26 | 2/5 · -0.44 · 2.26 |

#### Manufacturing · prior close to final Dec close if next close crosses 31 Dec (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | — | 1/3 · +0.00 · 0.32 | 1/4 · +0.00 · 0.08 | 2/4 · -0.10 · 0.33 | 2/6 · +0.00 · 0.23 | 2/7 · +0.00 · 0.15 |
| USDCNH | — | 0/3 · -0.24 · 0.24 | 1/4 · +0.00 · 0.09 | 1/4 · -0.21 · 0.27 | 1/6 · -0.09 · 0.21 | 1/7 · +0.00 · 0.18 |
| HSCEI | — | 0/2 · -0.69 · 0.69 | 2/4 · +0.06 · 0.06 | 2/4 · -0.19 · 0.69 | 2/6 · +0.00 · 0.32 | 2/6 · +0.00 · 0.32 |
| COMEX copper | — | 0/2 · -1.44 · 1.44 | 0/4 · -0.74 · 0.74 | 0/4 · -1.59 · 1.59 | 0/6 · -1.33 · 1.33 | 0/6 · -1.33 · 1.33 |
| CME iron ore | — | 1/2 · +0.01 · 0.01 | 0/3 · +0.00 · 0.00 | 1/4 · +0.00 · 0.01 | 1/5 · +0.00 · 0.00 | 1/5 · +0.00 · 0.00 |
| Shanghai copper | — | 0/1 · -0.73 · 0.73 | 0/2 · -0.34 · 0.34 | 0/2 · -0.70 · 0.70 | 0/3 · -0.67 · 0.67 | 0/3 · -0.67 · 0.67 |
| Dalian iron ore | — | 1/1 · +1.09 · 1.09 | 1/2 · +0.23 · 0.23 | 2/2 · +0.77 · 0.77 | 2/3 · +0.45 · 0.45 | 2/3 · +0.45 · 0.45 |

#### Manufacturing · final Dec close to next close, ≤2 calendar days from release (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | — | 2/3 · +0.32 · 0.37 | 3/4 · +0.24 · 0.53 | 2/4 · -0.06 · 0.35 | 4/6 · +0.24 · 0.35 | 5/7 · +0.25 · 0.37 |
| USDCNH | — | 0/3 · -0.08 · 0.08 | 2/4 · -0.04 · 0.14 | 2/4 · +0.01 · 0.07 | 2/6 · -0.06 · 0.11 | 2/7 · -0.08 · 0.13 |
| HSCEI | — | 2/2 · +2.11 · 2.11 | 1/4 · -2.80 · 3.19 | 2/4 · -0.68 · 2.80 | 3/6 · -0.68 · 2.87 | 3/6 · -0.68 · 2.87 |
| COMEX copper | — | 2/2 · +0.79 · 0.79 | 2/4 · -0.03 · 0.57 | 3/4 · +0.12 · 0.15 | 4/6 · +0.12 · 0.60 | 4/6 · +0.12 · 0.60 |
| CME iron ore | — | 2/2 · +0.59 · 0.59 | 1/3 · -2.27 · 2.69 | 3/4 · +0.59 · 1.92 | 3/5 · +0.04 · 2.27 | 3/5 · +0.04 · 2.27 |
| Shanghai copper | — | 1/1 · +0.16 · 0.16 | 0/2 · -0.68 · 0.68 | 1/2 · -0.25 · 0.41 | 1/3 · -0.66 · 0.66 | 1/3 · -0.66 · 0.66 |
| Dalian iron ore | — | 1/1 · +1.08 · 1.08 | 1/2 · -0.30 · 0.69 | 2/2 · +0.73 · 0.73 | 2/3 · +0.39 · 0.99 | 2/3 · +0.39 · 0.99 |

#### Manufacturing · intraday pre mark to final Dec close if next close crosses 31 Dec (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | — | 1/2 · -0.09 · 0.28 | 0/2 · -0.33 · 0.33 | 1/4 · -0.21 · 0.28 | 1/4 · -0.21 · 0.28 | 1/4 · -0.21 · 0.28 |
| USDCNH | — | 0/2 · -0.23 · 0.23 | 1/2 · +0.15 · 0.25 | 1/4 · -0.14 · 0.23 | 1/4 · -0.14 · 0.23 | 1/4 · -0.14 · 0.23 |
| Shanghai copper | — | — | 0/1 · -0.12 · 0.12 | 0/1 · -0.12 · 0.12 | 0/1 · -0.12 · 0.12 | 0/1 · -0.12 · 0.12 |
| Dalian iron ore | — | — | 1/1 · +0.13 · 0.13 | 1/1 · +0.13 · 0.13 | 1/1 · +0.13 · 0.13 | 1/1 · +0.13 · 0.13 |

#### Manufacturing · final Dec close to subsequent close, ≤2 calendar days (%)

| Market | beat below 50 | beat above 50 | miss | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | — | 1/2 · -0.02 · 0.35 | 1/2 · -0.34 · 0.59 | 2/4 · -0.06 · 0.35 | 2/4 · -0.06 · 0.35 | 2/4 · -0.06 · 0.35 |
| USDCNH | — | 0/2 · -0.06 · 0.06 | 2/2 · +0.09 · 0.09 | 2/4 · +0.01 · 0.07 | 2/4 · +0.01 · 0.07 | 2/4 · +0.01 · 0.07 |
| Shanghai copper | — | — | 0/1 · -0.66 · 0.66 | 0/1 · -0.66 · 0.66 | 0/1 · -0.66 · 0.66 | 0/1 · -0.66 · 0.66 |
| Dalian iron ore | — | — | 1/1 · +0.39 · 0.39 | 1/1 · +0.39 · 0.39 | 1/1 · +0.39 · 0.39 | 1/1 · +0.39 · 0.39 |

#### Non-manufacturing · last completed pre bar to +30 minutes (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 18/34 · +0.01 · 0.06 | 12/35 · -0.02 · 0.06 | 1/3 · -0.02 · 0.08 | 2/5 · -0.02 · 0.05 | 21/56 · -0.03 · 0.06 | 63/126 · -0.00 · 0.07 |
| USDCNH | 15/34 · -0.01 · 0.04 | 20/36 · +0.01 · 0.05 | 0/3 · -0.02 · 0.02 | 4/6 · +0.01 · 0.03 | 23/56 · -0.02 · 0.04 | 54/112 · -0.00 · 0.03 |
| COMEX copper | 0/1 · -0.18 · 0.18 | — | — | — | 0/1 · -0.18 · 0.18 | 0/1 · -0.18 · 0.18 |
| Shanghai copper | 2/8 · -0.11 · 0.21 | 3/8 · -0.09 · 0.17 | 0/1 · -0.29 · 0.29 | 1/2 · +0.09 · 0.17 | 5/17 · -0.15 · 0.17 | 5/17 · -0.15 · 0.17 |
| Dalian iron ore | 2/8 · -0.17 · 0.23 | 3/13 · -0.13 · 0.19 | 1/1 · +0.13 · 0.13 | 0/2 · -0.10 · 0.10 | 6/22 · -0.13 · 0.20 | 6/22 · -0.13 · 0.20 |

#### Non-manufacturing · last completed pre bar to +60 minutes (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 20/34 · +0.04 · 0.07 | 17/35 · -0.00 · 0.09 | 2/3 · +0.02 · 0.02 | 3/5 · +0.02 · 0.05 | 32/56 · +0.02 · 0.08 | 67/125 · +0.01 · 0.09 |
| USDCNH | 10/34 · -0.04 · 0.06 | 19/36 · +0.00 · 0.06 | 0/3 · -0.04 · 0.04 | 3/6 · -0.01 · 0.05 | 19/56 · -0.02 · 0.06 | 42/106 · -0.02 · 0.05 |
| COMEX copper | 0/1 · -0.22 · 0.22 | — | — | — | 0/1 · -0.22 · 0.22 | 0/1 · -0.22 · 0.22 |
| Shanghai copper | 1/8 · -0.13 · 0.22 | 4/8 · -0.00 · 0.23 | 0/1 · -0.08 · 0.08 | 1/2 · +0.42 · 0.52 | 5/17 · -0.08 · 0.16 | 5/17 · -0.08 · 0.16 |
| Dalian iron ore | 1/8 · -0.16 · 0.17 | 3/13 · -0.19 · 0.35 | 1/1 · +0.44 · 0.44 | 0/2 · -0.22 · 0.22 | 5/22 · -0.19 · 0.27 | 5/22 · -0.19 · 0.27 |

#### Non-manufacturing · last intraday pre bar to release-date close (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 14/34 · -0.16 · 0.39 | 15/36 · -0.11 · 0.25 | 2/3 · +0.29 · 0.29 | 2/6 · -0.08 · 0.21 | 26/56 · -0.11 · 0.33 | 62/127 · -0.05 · 0.35 |
| USDCNH | 13/34 · -0.08 · 0.13 | 18/36 · +0.00 · 0.15 | 3/3 · +0.04 · 0.04 | 1/6 · -0.14 · 0.19 | 26/56 · -0.01 · 0.14 | 53/117 · -0.01 · 0.11 |
| COMEX copper | 0/1 · -2.68 · 2.68 | — | — | — | 0/1 · -2.68 · 2.68 | 0/1 · -2.68 · 2.68 |
| Shanghai copper | 3/8 · -0.10 · 0.28 | 3/8 · -0.12 · 0.40 | 0/1 · -0.76 · 0.76 | 0/2 · -0.27 · 0.27 | 6/17 · -0.12 · 0.32 | 6/17 · -0.12 · 0.32 |
| Dalian iron ore | 2/8 · -0.27 · 0.32 | 5/13 · -0.32 · 0.57 | 1/1 · +0.38 · 0.38 | 2/2 · +0.25 · 0.25 | 8/22 · -0.27 · 0.40 | 8/22 · -0.27 · 0.40 |

#### Non-manufacturing · last intraday pre bar to next close, ≤2 calendar days (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 12/28 · -0.06 · 0.46 | 10/29 · -0.18 · 0.61 | 1/1 · +0.52 · 0.52 | 0/4 · -0.27 · 0.27 | 20/44 · -0.08 · 0.50 | 48/102 · -0.05 · 0.61 |
| USDCNH | 14/28 · -0.02 · 0.21 | 16/29 · +0.04 · 0.19 | 1/1 · +0.23 · 0.23 | 2/4 · -0.11 · 0.29 | 23/44 · +0.02 · 0.20 | 42/94 · -0.04 · 0.18 |
| COMEX copper | 0/1 · -1.93 · 1.93 | — | — | — | 0/1 · -1.93 · 1.93 | 0/1 · -1.93 · 1.93 |
| Shanghai copper | 4/6 · +0.13 · 0.58 | 1/3 · -0.29 · 0.33 | — | 0/1 · -0.79 · 0.79 | 5/9 · +0.06 · 0.38 | 5/9 · +0.06 · 0.38 |
| Dalian iron ore | 3/6 · -0.08 · 0.88 | 2/5 · +0.00 · 0.45 | — | 1/1 · +0.51 · 0.51 | 5/11 · +0.00 · 0.51 | 5/11 · +0.00 · 0.51 |

#### Non-manufacturing · prior close to same-date close (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 13/34 · -0.15 · 0.46 | 18/36 · -0.04 · 0.30 | 2/3 · +0.27 · 0.27 | 4/6 · +0.12 · 0.28 | 27/56 · -0.11 · 0.38 | 62/127 · -0.03 · 0.41 |
| USDCNH | 10/34 · -0.07 · 0.14 | 18/36 · +0.00 · 0.16 | 3/3 · +0.16 · 0.16 | 1/6 · -0.18 · 0.21 | 25/56 · -0.03 · 0.14 | 51/126 · -0.03 · 0.11 |
| HSCEI | 17/33 · +0.01 · 0.95 | 16/36 · -0.17 · 0.85 | 1/3 · -0.60 · 0.89 | 4/6 · +0.42 · 0.78 | 25/55 · -0.30 · 0.95 | 59/121 · -0.03 · 0.89 |
| COMEX copper | 17/34 · +0.08 · 1.13 | 14/36 · -0.26 · 0.81 | 0/2 · -0.40 · 0.40 | 1/6 · -1.33 · 1.54 | 24/55 · -0.22 · 0.99 | 56/125 · -0.10 · 0.75 |
| CME iron ore | 15/34 · +0.00 · 0.15 | 19/36 · +0.02 · 0.15 | 2/2 · +0.07 · 0.07 | 3/6 · +0.01 · 0.05 | 31/55 · +0.03 · 0.12 | 61/123 · +0.00 · 0.24 |
| Shanghai copper | 15/31 · -0.02 · 0.54 | 19/36 · +0.07 · 0.46 | 1/3 · -0.79 · 0.82 | 2/5 · -0.67 · 0.67 | 27/56 · -0.02 · 0.56 | 58/114 · +0.06 · 0.61 |
| Dalian iron ore | 20/31 · +0.26 · 1.38 | 19/36 · +0.18 · 0.90 | 1/3 · -0.31 · 1.36 | 5/5 · +1.09 · 1.09 | 33/56 · +0.33 · 1.00 | 57/103 · +0.22 · 1.10 |

#### Non-manufacturing · prior close to first available close on/after release, ≤2 calendar days (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 18/45 · -0.17 · 0.42 | 25/52 · -0.09 · 0.30 | 6/8 · +0.26 · 0.31 | 5/9 · +0.10 · 0.29 | 40/81 · -0.09 · 0.38 | 90/178 · +0.01 · 0.37 |
| USDCNH | 19/45 · -0.04 · 0.15 | 29/52 · +0.02 · 0.17 | 5/8 · +0.11 · 0.14 | 3/9 · -0.17 · 0.18 | 41/81 · +0.01 · 0.14 | 81/177 · -0.01 · 0.12 |
| HSCEI | 23/41 · +0.20 · 0.97 | 24/50 · -0.08 · 0.87 | 6/8 · +0.90 · 1.31 | 5/8 · +0.42 · 1.09 | 42/79 · +0.03 · 0.96 | 86/170 · +0.02 · 0.97 |
| COMEX copper | 21/43 · -0.05 · 1.00 | 22/51 · -0.13 · 0.82 | 4/8 · +0.05 · 0.75 | 1/8 · -1.00 · 1.33 | 38/79 · -0.12 · 0.99 | 78/176 · -0.11 · 0.74 |
| CME iron ore | 18/43 · -0.02 · 0.23 | 26/51 · +0.01 · 0.23 | 5/8 · +0.07 · 0.56 | 4/8 · +0.01 · 0.05 | 42/79 · +0.02 · 0.25 | 82/172 · +0.00 · 0.49 |
| Shanghai copper | 19/42 · -0.03 · 0.60 | 24/48 · +0.02 · 0.53 | 5/7 · +0.27 · 0.74 | 3/8 · -0.53 · 0.60 | 38/77 · -0.01 · 0.57 | 80/161 · -0.01 · 0.62 |
| Dalian iron ore | 27/42 · +0.35 · 1.46 | 27/48 · +0.43 · 1.05 | 3/7 · -0.31 · 2.50 | 7/8 · +1.16 · 1.16 | 46/77 · +0.44 · 1.08 | 79/142 · +0.27 · 1.14 |

#### Non-manufacturing · prior close to subsequent close, ≤2 calendar days from release (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 14/33 · -0.12 · 0.46 | 13/36 · -0.18 · 0.55 | 2/4 · +0.11 · 0.45 | 0/4 · -0.17 · 0.17 | 24/58 · -0.16 · 0.49 | 58/127 · -0.05 · 0.55 |
| USDCNH | 14/33 · -0.04 · 0.17 | 19/36 · +0.05 · 0.14 | 3/4 · +0.26 · 0.26 | 1/4 · -0.18 · 0.34 | 29/58 · +0.01 · 0.17 | 53/126 · -0.03 · 0.14 |
| HSCEI | 16/27 · +0.42 · 1.44 | 19/32 · +0.63 · 1.68 | 2/2 · +1.81 · 1.81 | 2/4 · -0.37 · 1.78 | 27/48 · +0.50 · 1.67 | 61/111 · +0.33 · 1.47 |
| COMEX copper | 15/33 · -0.24 · 1.40 | 12/36 · -0.43 · 0.94 | 1/3 · -1.76 · 1.77 | 1/4 · -1.47 · 1.47 | 21/57 · -0.36 · 1.26 | 52/125 · -0.24 · 0.97 |
| CME iron ore | 16/33 · -0.21 · 2.69 | 19/36 · +0.23 · 3.40 | 2/3 · +6.10 · 6.10 | 3/4 · +0.60 · 1.92 | 29/57 · +0.04 · 3.06 | 64/122 · +0.10 · 3.04 |
| Shanghai copper | 16/25 · +0.75 · 1.19 | 14/27 · +0.16 · 0.84 | 2/3 · +0.31 · 0.85 | 0/2 · -0.95 · 0.95 | 27/44 · +0.36 · 0.98 | 56/98 · +0.18 · 0.91 |
| Dalian iron ore | 16/25 · +0.76 · 1.17 | 18/27 · +0.56 · 2.09 | 2/3 · +7.33 · 7.33 | 2/2 · +1.51 · 1.51 | 31/44 · +0.79 · 1.57 | 56/88 · +0.73 · 1.95 |

#### Non-manufacturing · last full hour close 30m before to first full hour close 30m after, copper only (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| COMEX copper | 3/8 · -0.11 · 0.16 | 2/8 · -0.30 · 0.32 | 1/1 · +0.14 · 0.14 | 2/2 · +0.18 · 0.18 | 6/17 · -0.14 · 0.17 | 6/17 · -0.14 · 0.17 |

#### Non-manufacturing · previous HK close to 10:00 Hong Kong, 09:30 release only (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| HSCEI | 1/1 · +0.10 · 0.10 | — | — | — | 1/1 · +0.10 · 0.10 | 1/1 · +0.10 · 0.10 |

#### Non-manufacturing · previous HK close to 10:30 Hong Kong, 09:30 release only (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| HSCEI | 2/8 · -0.26 · 0.46 | 1/8 · -0.89 · 1.04 | 0/1 · -0.62 · 0.62 | 1/2 · -0.19 · 0.80 | 3/17 · -0.61 · 0.62 | 3/17 · -0.61 · 0.62 |

#### Non-manufacturing · prior close to final Dec close when first mark is in Jan (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | — | 0/2 · +0.00 · 0.00 | — | 0/3 · +0.00 · 0.00 | 0/1 · +0.00 · 0.00 | 0/4 · +0.00 · 0.00 |
| USDCNH | — | 0/2 · +0.00 · 0.00 | — | 0/3 · +0.00 · 0.00 | 0/1 · +0.00 · 0.00 | 0/4 · +0.00 · 0.00 |
| HSCEI | — | 0/1 · +0.00 · 0.00 | — | 0/2 · +0.00 · 0.00 | 0/1 · +0.00 · 0.00 | 0/5 · +0.00 · 0.00 |
| COMEX copper | — | 0/1 · +0.00 · 0.00 | — | 0/2 · +0.00 · 0.00 | 0/1 · +0.00 · 0.00 | 0/5 · +0.00 · 0.00 |
| CME iron ore | — | 0/1 · +0.00 · 0.00 | — | 0/2 · +0.00 · 0.00 | 0/1 · +0.00 · 0.00 | 0/5 · +0.00 · 0.00 |
| Shanghai copper | 0/1 · +0.00 · 0.00 | 0/1 · +0.00 · 0.00 | — | 0/3 · +0.00 · 0.00 | 0/1 · +0.00 · 0.00 | 0/5 · +0.00 · 0.00 |
| Dalian iron ore | 0/1 · +0.00 · 0.00 | 0/1 · +0.00 · 0.00 | — | 0/3 · +0.00 · 0.00 | 0/1 · +0.00 · 0.00 | 0/4 · +0.00 · 0.00 |

#### Non-manufacturing · final Dec close to first close in Jan, ≤2 calendar days (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | — | 0/2 · -0.50 · 0.50 | — | 1/3 · -0.24 · 0.29 | 0/1 · -0.75 · 0.75 | 1/4 · -0.50 · 0.52 |
| USDCNH | — | 2/2 · +0.25 · 0.25 | — | 2/3 · +0.14 · 0.17 | 1/1 · +0.36 · 0.36 | 3/4 · +0.14 · 0.16 |
| HSCEI | — | 0/1 · -1.66 · 1.66 | — | 1/2 · +0.70 · 2.37 | 0/1 · -1.66 · 1.66 | 4/5 · +2.17 · 2.17 |
| COMEX copper | — | 0/1 · -0.30 · 0.30 | — | 0/2 · -0.51 · 0.51 | 0/1 · -0.30 · 0.30 | 1/5 · -0.30 · 0.66 |
| CME iron ore | — | 0/1 · +0.00 · 0.00 | — | 1/2 · +1.84 · 1.84 | 0/1 · +0.00 · 0.00 | 2/5 · +0.00 · 1.65 |
| Shanghai copper | 0/1 · -1.37 · 1.37 | 1/1 · +0.06 · 0.06 | — | 1/3 · -0.40 · 0.40 | 1/1 · +0.06 · 0.06 | 3/5 · +0.06 · 0.57 |
| Dalian iron ore | 0/1 · -1.01 · 1.01 | 1/1 · +2.35 · 2.35 | — | 2/3 · +2.26 · 2.26 | 1/1 · +2.35 · 2.35 | 2/4 · +0.62 · 2.30 |

#### Non-manufacturing · prior close to final Dec close if next close crosses 31 Dec (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 1/3 · -0.34 · 0.34 | 1/1 · +0.32 · 0.32 | — | 2/4 · -0.10 · 0.33 | 0/2 · -0.44 · 0.44 | 2/4 · -0.10 · 0.33 |
| USDCNH | 1/3 · -0.18 · 0.24 | 0/1 · -0.33 · 0.33 | — | 1/4 · -0.21 · 0.27 | 1/2 · +0.03 · 0.27 | 1/4 · -0.21 · 0.27 |
| HSCEI | 2/3 · +0.13 · 0.86 | 0/1 · -0.51 · 0.51 | — | 2/4 · -0.19 · 0.69 | 1/2 · -0.37 · 0.49 | 2/5 · +0.00 · 0.51 |
| COMEX copper | 0/3 · -1.70 · 1.70 | 0/1 · -1.18 · 1.18 | — | 0/4 · -1.59 · 1.59 | 0/2 · -1.59 · 1.59 | 0/5 · -1.47 · 1.47 |
| CME iron ore | 0/3 · +0.00 · 0.00 | 1/1 · +0.01 · 0.01 | — | 1/4 · +0.00 · 0.01 | 0/2 · -0.08 · 0.08 | 1/5 · +0.00 · 0.00 |
| Shanghai copper | 0/1 · -0.67 · 0.67 | 0/1 · -0.73 · 0.73 | — | 0/2 · -0.70 · 0.70 | 0/1 · -0.67 · 0.67 | 0/2 · -0.70 · 0.70 |
| Dalian iron ore | 1/1 · +0.45 · 0.45 | 1/1 · +1.09 · 1.09 | — | 2/2 · +0.77 · 0.77 | 1/1 · +0.45 · 0.45 | 2/2 · +0.77 · 0.77 |

#### Non-manufacturing · final Dec close to next close, ≤2 calendar days from release (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 2/3 · +0.25 · 0.32 | 0/1 · -0.37 · 0.37 | — | 2/4 · -0.06 · 0.35 | 2/2 · +0.29 · 0.29 | 2/4 · -0.06 · 0.35 |
| USDCNH | 2/3 · +0.05 · 0.08 | 0/1 · -0.04 · 0.04 | — | 2/4 · +0.01 · 0.07 | 1/2 · -0.02 · 0.07 | 2/4 · +0.01 · 0.07 |
| HSCEI | 1/3 · -2.73 · 2.86 | 1/1 · +1.37 · 1.37 | — | 2/4 · -0.68 · 2.80 | 1/2 · +0.06 · 2.80 | 3/5 · +1.37 · 2.73 |
| COMEX copper | 2/3 · +0.06 · 0.11 | 1/1 · +1.40 · 1.40 | — | 3/4 · +0.12 · 0.15 | 2/2 · +0.12 · 0.12 | 3/5 · +0.06 · 0.11 |
| CME iron ore | 2/3 · +0.04 · 2.69 | 1/1 · +1.15 · 1.15 | — | 3/4 · +0.59 · 1.92 | 1/2 · -1.43 · 1.47 | 3/5 · +0.04 · 1.15 |
| Shanghai copper | 0/1 · -0.66 · 0.66 | 1/1 · +0.16 · 0.16 | — | 1/2 · -0.25 · 0.41 | 0/1 · -0.66 · 0.66 | 1/2 · -0.25 · 0.41 |
| Dalian iron ore | 1/1 · +0.39 · 0.39 | 1/1 · +1.08 · 1.08 | — | 2/2 · +0.73 · 0.73 | 1/1 · +0.39 · 0.39 | 2/2 · +0.73 · 0.73 |

#### Non-manufacturing · intraday pre mark to final Dec close if next close crosses 31 Dec (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 0/3 · -0.37 · 0.37 | 1/1 · +0.19 · 0.19 | — | 1/4 · -0.21 · 0.28 | 0/2 · -0.49 · 0.49 | 1/4 · -0.21 · 0.28 |
| USDCNH | 1/3 · -0.09 · 0.19 | 0/1 · -0.27 · 0.27 | — | 1/4 · -0.14 · 0.23 | 1/2 · +0.11 · 0.30 | 1/4 · -0.14 · 0.23 |
| Shanghai copper | 0/1 · -0.12 · 0.12 | — | — | 0/1 · -0.12 · 0.12 | 0/1 · -0.12 · 0.12 | 0/1 · -0.12 · 0.12 |
| Dalian iron ore | 1/1 · +0.13 · 0.13 | — | — | 1/1 · +0.13 · 0.13 | 1/1 · +0.13 · 0.13 | 1/1 · +0.13 · 0.13 |

#### Non-manufacturing · final Dec close to subsequent close, ≤2 calendar days (%)

| Market | beat | miss | in line | 30–31 Dec | Ordinary | All |
|---|---:|---:|---:|---:|---:|---:|
| AUDUSD | 2/3 · +0.25 · 0.32 | 0/1 · -0.37 · 0.37 | — | 2/4 · -0.06 · 0.35 | 2/2 · +0.29 · 0.29 | 2/4 · -0.06 · 0.35 |
| USDCNH | 2/3 · +0.05 · 0.08 | 0/1 · -0.04 · 0.04 | — | 2/4 · +0.01 · 0.07 | 1/2 · -0.02 · 0.07 | 2/4 · +0.01 · 0.07 |
| Shanghai copper | 0/1 · -0.66 · 0.66 | — | — | 0/1 · -0.66 · 0.66 | 0/1 · -0.66 · 0.66 | 0/1 · -0.66 · 0.66 |
| Dalian iron ore | 1/1 · +0.39 · 0.39 | — | — | 1/1 · +0.39 · 0.39 | 1/1 · +0.39 · 0.39 | 1/1 · +0.39 · 0.39 |

### Sources wanted

A services-only NBS consensus history, time-stamped pre-release polls, historical HK cash auction data, continuous pre-release metals minutes and named-contract histories. CME TIO returned no intraday timestamps and the FEF symbol returned no usable history.
