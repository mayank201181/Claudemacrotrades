# How the event definitions affect the comparison

Through 2026-12-14. The Fed first-hike row includes 2 restarts among 8 SPX comparisons. The ECB deposit rate can rise during a corridor change. An inaugural address can also lead to a match under a different president.

[Original comparisons](event_time.md) · [Window flags](event_cautions.csv) · [Original observations](event_time.csv) · [All overlays](event_paths.html)

## Sensitivity of the SPX medians

Each row uses elapsed calendar days. The sensitivity removes observations without replacing them. The last five columns give median percentage moves over observed sessions. These are descriptive counts. Fewer than five disjoint observations warrant narrative treatment only. Page numbers open the original overlays, including excluded rows.

| Clock | Pages | Original n | Original +20 | Retained | n | +5 | +10 | +20 | +30 | +60 |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Fed first hike | [1](event_paths.html#Fed-first_hike-policy-elapsed_days-SPX-1) [2](event_paths.html#Fed-first_hike-policy-elapsed_days-SPX-2) | 8 | +1.20% | Direction reversed | 6 | +0.42% | +1.63% | +1.49% | +5.40% | +6.03% |
| ECB first hike | [1](event_paths.html#ECB-first_hike-policy-elapsed_days-SPX-1) [2](event_paths.html#ECB-first_hike-policy-elapsed_days-SPX-2) | 6 | +0.91% | No corridor anchors | 5 | -2.26% | +2.27% | -0.56% | -0.83% | +1.05% |
| ECB hawkish | [1](event_paths.html#ECB-hawkish-policy-elapsed_days-SPX-1) | 5 | +2.38% | No corridor anchors | 4 | -1.16% | +2.29% | +0.91% | -0.50% | +2.20% |
| ECB first cut | [1](event_paths.html#ECB-first_cut-policy-elapsed_days-SPX-1) [2](event_paths.html#ECB-first_cut-policy-elapsed_days-SPX-2) | 10 | +0.62% | No corridor anchors | 9 | -0.30% | +0.80% | +0.81% | +1.76% | +2.25% |
| ECB first cut | [1](event_paths.html#ECB-first_cut-policy-elapsed_days-SPX-1) [2](event_paths.html#ECB-first_cut-policy-elapsed_days-SPX-2) | 10 | +0.62% | Also remove dependent starts | 8 | -0.29% | +0.67% | +1.01% | +2.23% | +2.68% |
| Repeat address | [1](event_paths.html#US-inauguration-return-elapsed_days-SPX-1) [2](event_paths.html#US-inauguration-return-elapsed_days-SPX-2) | 9 | +4.61% | Same president at match | 7 | +0.64% | +2.44% | +4.61% | +3.43% | +6.18% |
| First address | [1](event_paths.html#US-inauguration-first-elapsed_days-SPX-1) [2](event_paths.html#US-inauguration-first-elapsed_days-SPX-2) [3](event_paths.html#US-inauguration-first-elapsed_days-SPX-3) | 14 | +3.58% | Different president a year earlier | 12 | +0.43% | +1.20% | +3.58% | +4.02% | +5.73% |
| Tariff increase | [1](event_paths.html#US-tariff-increase-elapsed_days-SPX-1) | 5 | +0.67% | Disjoint 60-session windows | 3 | -2.12% | -1.33% | +0.67% | -0.84% | +7.98% |
| BoC first cut | [1](event_paths.html#BoC-first_cut-policy-elapsed_days-SPX-1) [2](event_paths.html#BoC-first_cut-policy-elapsed_days-SPX-2) | 6 | +2.58% | Ended before reference event | 5 | -1.24% | -0.74% | +2.06% | +3.93% | +5.87% |
| Fed first cut | [1](event_paths.html#Fed-first_cut-policy-elapsed_days-SPX-1) [2](event_paths.html#Fed-first_cut-policy-elapsed_days-SPX-2) | 8 | +0.27% | Ended before reference event | 7 | +0.75% | +0.26% | -0.90% | -0.64% | +2.44% |

## Which cycle is running?

A reversal changes the sign of the previous move. A restart continues the same direction after at least 180 calendar days without a move. Both qualify as a first move under the original rule. The run begins with the earliest observed move of the current sign since a reversal or data reset. A prior cut clock continues to age after hikes resume. Effective dates can lag announcements.

| Bank | Latest change | Run began | Latest first hike | Latest first cut | Record through |
|---|---|---|---|---|---|
| Fed | 2026-12-10 · hike | 2026-09-17 | 2026-09-17 · reversal | 2025-09-18 · restart | [2026-12-14](https://www.federalreserve.gov/monetarypolicy/openmarket.htm) |
| ECB | 2026-09-16 · hike | 2026-06-17 | 2026-06-17 · reversal | 2024-06-12 · reversal | [2026-12-14](https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?format=csvdata) |
| BoE | 2026-11-05 · hike | 2026-11-05 | 2026-11-05 · reversal | 2024-08-01 · reversal | [2026-12-09](https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip) |
| BoJ | 2026-09-24 · hike | 2024-03-21 | 2025-12-22 · restart | — | [2026-12-10](https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip) |
| RBA | 2026-11-04 · hike | 2026-02-04 | 2026-02-04 · reversal | 2025-02-19 · reversal | [2026-12-09](https://www.rba.gov.au/statistics/cash-rate/) |
| BoC | 2026-10-29 · hike | 2026-10-29 | 2026-10-29 · reversal | 2025-09-18 · restart | [2026-12-08](https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip) |

The Fed uses the target or its upper bound. The ECB uses the deposit facility. The BoJ’s first restored target after a gap only seeds its segment, so its first observed rise can precede its first qualifying restart. A dash records insufficient qualifying changes. Where the record ends before the study date, any later decision remains unverified.

These counts show prior SPX matches with an intervening move in the opposite direction by the matched close. A match can already be in a different phase. The denominator is all completed comparisons at the current age. Links open the associated chart pages.

| Bank | First hike | First cut | Hawkish turn |
|---|---:|---:|---:|
| Fed | 0 / 8 · [1](event_paths.html#Fed-first_hike-policy-elapsed_days-SPX-1) [2](event_paths.html#Fed-first_hike-policy-elapsed_days-SPX-2) | 2 / 8 · [1](event_paths.html#Fed-first_cut-policy-elapsed_days-SPX-1) [2](event_paths.html#Fed-first_cut-policy-elapsed_days-SPX-2) | 0 / 6 · [1](event_paths.html#Fed-hawkish-policy-elapsed_days-SPX-1) [2](event_paths.html#Fed-hawkish-policy-elapsed_days-SPX-2) |
| ECB | 2 / 6 · [1](event_paths.html#ECB-first_hike-policy-elapsed_days-SPX-1) [2](event_paths.html#ECB-first_hike-policy-elapsed_days-SPX-2) | 3 / 10 · [1](event_paths.html#ECB-first_cut-policy-elapsed_days-SPX-1) [2](event_paths.html#ECB-first_cut-policy-elapsed_days-SPX-2) | 1 / 5 · [1](event_paths.html#ECB-hawkish-policy-elapsed_days-SPX-1) |
| BoE | 0 / 7 · [1](event_paths.html#BoE-first_hike-policy-elapsed_days-SPX-1) [2](event_paths.html#BoE-first_hike-policy-elapsed_days-SPX-2) | 5 / 8 · [1](event_paths.html#BoE-first_cut-policy-elapsed_days-SPX-1) [2](event_paths.html#BoE-first_cut-policy-elapsed_days-SPX-2) | 0 / 5 · [1](event_paths.html#BoE-hawkish-policy-elapsed_days-SPX-1) |
| BoJ | 0 / 1 · [1](event_paths.html#BoJ-first_hike-policy-elapsed_days-SPX-1) | — | — |
| RBA | 0 / 10 · [1](event_paths.html#RBA-first_hike-policy-elapsed_days-SPX-1) [2](event_paths.html#RBA-first_hike-policy-elapsed_days-SPX-2) | 5 / 10 · [1](event_paths.html#RBA-first_cut-policy-elapsed_days-SPX-1) [2](event_paths.html#RBA-first_cut-policy-elapsed_days-SPX-2) | 0 / 5 · [1](event_paths.html#RBA-hawkish-policy-elapsed_days-SPX-1) |
| BoC | 0 / 9 · [1](event_paths.html#BoC-first_hike-policy-elapsed_days-SPX-1) [2](event_paths.html#BoC-first_hike-policy-elapsed_days-SPX-2) | 2 / 6 · [1](event_paths.html#BoC-first_cut-policy-elapsed_days-SPX-1) [2](event_paths.html#BoC-first_cut-policy-elapsed_days-SPX-2) | 0 / 6 · [1](event_paths.html#BoC-hawkish-policy-elapsed_days-SPX-1) [2](event_paths.html#BoC-hawkish-policy-elapsed_days-SPX-2) |

### Fed pauses and overlapping histories

Each listed Fed date resumed hikes after a long gap. The first-hike and hawkish clocks often reuse exactly the same windows.

- [2016-12-15](event_paths.html#Fed-first_hike-policy-elapsed_days-SPX-1) followed the prior increase on 2015-12-17 by 364 days. The SPX match was 2017-03-13.
- [2017-12-14](event_paths.html#Fed-first_hike-policy-elapsed_days-SPX-1) followed the prior increase on 2017-06-15 by 182 days. The SPX match was 2018-03-12.

A historical match can share dates with the current event path. The sensitivity above drops windows whose final session reaches that path.

- Fed first cut on [2024-09-19](event_paths.html#Fed-first_cut-policy-elapsed_days-SPX-1) matched 2025-12-15 and ran through 2026-03-13. The reference event was 2025-09-18.
- BoC first cut on [2024-06-06](event_paths.html#BoC-first_cut-policy-elapsed_days-SPX-1) matched 2025-08-29 and ran through 2025-11-24. The reference event was 2025-09-18.

### ECB corridor changes

The [fixed rate](https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.MRR_FR.LEV?format=csvdata) and [minimum bid](https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.MRR_MBR.LEV?format=csvdata) series supply the main refinancing rate. A corridor flag requires an unchanged main rate and opposite changes in the deposit and [marginal lending](https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.MLFR.LEV?format=csvdata) rates on the same effective date. A stand-alone deposit move stays in the comparison. A dependent start would fail the reversal or pause rule if mechanical moves were ignored. All classifications keep the original event dates.

| Deposit event | Anchor | Deposit Δ bp | Main Δ bp | Marginal Δ bp | SPX match |
|---|---|---:|---:|---:|---|
| first cut | [1999-01-22](event_paths.html#ECB-first_cut-policy-elapsed_days-SPX-2) | -75 | +0 | +125 | 2001-07-25 |
| first hike | [2008-10-09](event_paths.html#ECB-first_hike-policy-elapsed_days-SPX-1) | +50 | +0 | -50 | 2009-04-07 |
| hawkish | [2008-10-09](event_paths.html#ECB-hawkish-policy-elapsed_days-SPX-1) | +50 | +0 | -50 | 2009-04-07 |

The [2008-11-12](event_paths.html#ECB-first_cut-policy-elapsed_days-SPX-2) first cut depends on the preceding corridor change on 2008-10-09.

## Inaugural addresses and succession

The [US Treasury secretary register](https://home.treasury.gov/about/history/prior-secretaries) identifies the president during each recorded tenure. The check uses the speaker’s surname at the matched close and one year before the address. Uncovered tenure gaps remain unverified. The second check catches an incumbent who previously took office by succession. A repeat address includes consecutive terms and third or later addresses.

- [Franklin D. Roosevelt · 1945-01-20](event_paths.html#US-inauguration-return-elapsed_days-SPX-2) matched 1946-12-13 under Truman.
- [Richard Nixon · 1973-01-20](event_paths.html#US-inauguration-return-elapsed_days-SPX-1) matched 1974-12-13 under Ford.
- [Harry S. Truman · 1949-01-20](event_paths.html#US-inauguration-first-elapsed_days-SPX-3) was already in office a year before giving a first recorded address.
- [Lyndon B. Johnson · 1965-01-20](event_paths.html#US-inauguration-first-elapsed_days-SPX-2) was already in office a year before giving a first recorded address.

The closer political comparison requires an intervening president. The [railway-inclusive Dow predecessor](event_time.md#returning-after-another-president) supplies 1 such earlier comparison. Its constituents and Saturday sessions differ from SPX. [1](event_paths.html#US-inauguration-return-interrupted_days-USH_DOW_D-1)

## Selected tariff increases

The reference is the last selected China duty increase on 2025-04-10. In 4 of 5 historical SPX windows, a later selected increase had already taken effect by the target date. Retaining the earliest completed window, then requiring the next matched close to be strictly after the last retained 60th session, leaves 3. The windows still share broad market shocks. Original pages [1](event_paths.html#US-tariff-increase-elapsed_days-SPX-1).

The selected implementation clock continues through subsequent policy changes. These [later landmarks](../landmarks.csv) distinguish the age of an increase from the age of the current tariff regime.

- [2025-05-14](https://www.piie.com/research/piie-charts/2019/us-china-trade-war-tariffs-date-chart) · US–China tariff reductions take effect
- [2026-02-20](https://www.whitehouse.gov/presidential-actions/2026/02/ending-certain-tariff-actions/) · US orders termination of IEEPA tariffs
- [2026-07-24](https://www.piie.com/research/piie-charts/2019/us-china-trade-war-tariffs-date-chart) · US moves China tariffs to Section 301

## Scope

The flags file retains every SPX row and both interrupted-term Dow alignments. The line column points to the original CSV including its header. The chart ID and slot locate the observation in the offline overlays. Disjoint windows are counted separately for each clock, cohort, asset and alignment. Different rows can describe identical market periods. These sensitivity checks use the published observations without a new forecast or skill test.
