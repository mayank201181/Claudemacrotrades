# What moved before and after ISM

Use the [payoff table](tables/market_payoff.csv) for direction and asymmetry, [pricing table](tables/market_pricing.csv) for pre-release drift, [time splits](tables/market_splits.csv) for stability and [event ledger](tables/market_events.csv) for each date. These are descriptive results conditional on the survey rules. Other releases can share the window. Classifying drift with the final lean is retrospective. The archive does not show when the last poll was known, and drift alone cannot identify what investors expected.

<!-- market tables -->
## First-print ridge immediately before release

Each cell gives **mean / median bp (observations)**. A positive sign means a move in the direction associated with the call. Ordinary columns show absolute moves. Only US10Y is in yield bp. All other rows use price bp. A dash means no observations.

| ISM and tape | +30 min | +60 min | Same close | Ordinary 30 min | Ordinary 60 min |
|---|---:|---:|---:|---:|---:|
| Mfg · TY | -1.96 / -1.86 (22) | -2.73 / +0.58 (22) | -2.24 / -1.62 (22) | +12.36 / +8.41 (146) | +13.38 / +9.75 (152) |
| Mfg · US10Y | — | -0.42 / -0.40 (8) | +0.83 / +1.40 (8) | +2.70 / +2.70 (2) | +2.32 / +1.75 (76) |
| Mfg · TU | +0.11 / -0.18 (22) | -0.03 / -0.18 (22) | +0.35 / 0.00 (22) | +2.73 / +1.43 (146) | +2.81 / +1.47 (152) |
| Mfg · DX | -0.06 / +1.80 (22) | -0.79 / +0.53 (22) | -2.35 / -0.27 (22) | +12.75 / +9.99 (144) | +14.06 / +10.31 (144) |
| Mfg · DXY | — | — | — | +15.54 / +12.86 (13) | +13.75 / +11.50 (31) |
| Mfg · SPX | +1.12 / +3.22 (22) | +4.05 / +0.13 (22) | +29.89 / +12.13 (22) | +23.31 / +17.31 (151) | +27.03 / +19.42 (151) |
| Services · TY | +0.54 / 0.00 (19) | +0.87 / +2.37 (19) | +0.40 / +2.60 (19) | +9.58 / +7.54 (143) | +10.96 / +8.42 (149) |
| Services · US10Y | — | -0.03 / +0.62 (6) | -0.46 / -0.94 (6) | +1.15 / +1.15 (2) | +2.10 / +1.40 (63) |
| Services · TU | +0.52 / 0.00 (18) | +0.31 / 0.00 (18) | +0.99 / +0.71 (18) | +2.08 / +1.11 (142) | +2.45 / +1.43 (148) |
| Services · DX | +5.00 / +1.04 (19) | +4.83 / +3.22 (19) | +11.24 / +10.27 (19) | +9.36 / +6.64 (141) | +12.05 / +8.65 (141) |
| Services · DXY | +6.15 / +6.15 (1) | +16.82 / +16.82 (1) | +11.38 / +11.38 (1) | +7.21 / +6.15 (13) | +11.74 / +10.15 (27) |
| Services · SPX | +1.50 / -3.41 (19) | +0.46 / +2.60 (19) | +11.51 / +13.10 (19) | +21.00 / +14.72 (147) | +27.46 / +20.52 (147) |

### How did moves differ when the call was right or wrong?

The conditioning event is whether the ISM surprise matched the forecast direction. This breakdown uses the realized print and cannot be used as a pre-release filter.

| ISM and tape | Right 30 | Wrong 30 | Tie 30 | Right 60 | Wrong 60 | Tie 60 |
|---|---:|---:|---:|---:|---:|---:|
| Mfg · TY | +5.09 / +5.02 (12) | -9.78 / -7.68 (8) | -12.96 / -12.96 (2) | +4.43 / +3.76 (12) | -8.88 / -8.42 (8) | -21.07 / -21.07 (2) |
| Mfg · US10Y | — | — | — | +0.69 / +0.86 (3) | -1.08 / -1.10 (5) | — |
| Mfg · TU | +0.92 / +0.72 (12) | -0.63 / -0.72 (8) | -1.79 / -1.79 (2) | +0.67 / +0.18 (12) | -0.27 / -0.35 (8) | -3.23 / -3.23 (2) |
| Mfg · DX | +6.26 / +6.57 (12) | -8.36 / -4.55 (8) | -4.74 / -4.74 (2) | +4.40 / +2.13 (12) | -6.48 / -0.25 (8) | -9.20 / -9.20 (2) |
| Mfg · SPX | +2.19 / +2.41 (12) | +0.02 / +3.22 (8) | -0.88 / -0.88 (2) | +2.71 / +3.52 (12) | +10.38 / -2.64 (8) | -13.19 / -13.19 (2) |
| Services · TY | +2.27 / -0.65 (12) | -2.42 / 0.00 (7) | — | +0.77 / -0.02 (12) | +1.04 / +2.42 (7) | — |
| Services · US10Y | — | — | — | +0.35 / +0.54 (3) | -0.40 / +0.80 (3) | — |
| Services · TU | +1.01 / 0.00 (11) | -0.25 / 0.00 (7) | — | +0.64 / 0.00 (11) | -0.20 / 0.00 (7) | — |
| Services · DX | +10.91 / +5.45 (12) | -5.14 / -8.17 (7) | — | +11.37 / +4.10 (12) | -6.38 / -6.74 (7) | — |
| Services · DXY | +6.15 / +6.15 (1) | — | — | +16.82 / +16.82 (1) | — | — |
| Services · SPX | -0.90 / +0.60 (12) | +5.60 / -5.90 (7) | — | -2.67 / +3.64 (12) | +5.84 / -6.78 (7) | — |

### Was the move already in the price?

The fraction counts drifts in the direction of the call. Compare the response to ISM after positive drift (priced) and after flat or negative drift (unpriced). The two-session limit leaves too few services drifts for an inference.

| ISM and tape | Aligned | Drift | Priced 30 | Unpriced 30 | Priced 60 | Unpriced 60 |
|---|---:|---:|---:|---:|---:|---:|
| Mfg · TY | 9/17 | -0.08 / +2.80 (17) | +0.20 / +1.25 (9) | -4.37 / -5.01 (8) | -2.00 / +4.99 (9) | -2.97 / -1.12 (8) |
| Mfg · TU | 8/17 | +0.04 / 0.00 (17) | +0.75 / +0.36 (8) | -0.36 / -0.72 (9) | +0.78 / +0.55 (8) | -0.56 / 0.00 (9) |
| Mfg · DX | 12/17 | +14.06 / +13.24 (17) | +3.13 / +4.20 (12) | -12.66 / -8.07 (5) | +6.01 / +4.60 (12) | -11.61 / -1.25 (5) |
| Mfg · SPX | 11/18 | +24.07 / +18.40 (18) | +1.26 / +2.91 (11) | +0.02 / -6.64 (7) | +11.36 / +6.69 (11) | -10.26 / -9.76 (7) |
| Services · TY | 1/1 | +17.77 / +17.77 (1) | 0.00 / 0.00 (1) | — | +2.37 / +2.37 (1) | — |
| Services · TU | 1/1 | +2.12 / +2.12 (1) | -0.35 / -0.35 (1) | — | 0.00 / 0.00 (1) | — |
| Services · DX | 1/1 | +43.90 / +43.90 (1) | +5.53 / +5.53 (1) | — | +4.98 / +4.98 (1) | — |
| Services · SPX | 0/1 | -87.24 / -87.24 (1) | — | +10.25 / +10.25 (1) | — | +49.97 / +49.97 (1) |

## Services sensitivity using the model’s own forecast SD

The alternative uses half the past SD of the model forecast as its threshold. The primary tables above use half the past SD of the ISM surprise. The alternative called the correct side on **72/120** releases and **34/51** since 2019. Prices, timing and the treatment of exact prints are unchanged. Every cell below is mean / median aligned bp (observations).

| Tape | All 30 | Right 30 | Wrong 30 | All 60 | Right 60 | Wrong 60 |
|---|---:|---:|---:|---:|---:|---:|
| TY | +0.89 / +1.48 (117) | +5.48 / +4.67 (71) | -6.20 / -5.88 (46) | +2.37 / +3.55 (120) | +6.75 / +6.13 (72) | -4.20 / -5.61 (48) |
| TU | +0.26 / 0.00 (115) | +1.39 / +0.72 (70) | -1.49 / -0.71 (45) | +0.46 / +0.18 (118) | +1.56 / +0.72 (71) | -1.21 / -0.71 (47) |
| DX | +0.83 / +0.56 (116) | +4.83 / +3.58 (70) | -5.26 / -4.32 (46) | +1.30 / -0.26 (116) | +5.35 / +3.16 (70) | -4.86 / -6.82 (46) |
| SPX | +3.85 / +0.43 (118) | +8.29 / +7.00 (71) | -2.86 / -5.04 (47) | +5.76 / +3.32 (118) | +10.08 / +7.11 (71) | -0.78 / +0.53 (47) |
| US10Y | 0.00 / 0.00 (1) | 0.00 / 0.00 (1) | — | +0.42 / +0.60 (51) | +1.10 / +0.96 (34) | -0.92 / -0.80 (17) |
| DXY | +5.40 / +5.89 (7) | +7.39 / +6.02 (6) | -6.56 / -6.56 (1) | +0.95 / -2.17 (14) | +8.41 / +10.53 (9) | -12.48 / -7.92 (5) |

Late covers 2019–26. The 60-minute comparison excludes 2020 and 2021 from that period. All close and both drift columns cover 2010–26. Only 03 June 2021 has any regional drift under the two-session limit.

| Tape | All close | Late 30 | Late 60 | Late close | Late 60 ex 2020–21 | From final regional | From manufacturing |
|---|---:|---:|---:|---:|---:|---:|---:|
| TY | +3.20 / +2.73 (120) | +1.52 / +1.86 (48) | +2.82 / +3.85 (51) | +5.98 / +2.56 (51) | +2.07 / +0.71 (36) | +17.77 / +17.77 (1) | — |
| TU | +0.99 / +0.18 (118) | +0.19 / +0.35 (48) | +0.44 / +0.36 (51) | +1.71 / +0.35 (51) | +0.45 / 0.00 (36) | +2.12 / +2.12 (1) | — |
| DX | +4.01 / +2.31 (116) | +0.03 / +1.10 (47) | +1.00 / 0.00 (47) | +4.19 / +6.26 (47) | +2.62 / +2.03 (32) | +43.90 / +43.90 (1) | — |
| SPX | -5.58 / -0.18 (118) | +7.47 / +9.58 (51) | +9.32 / +4.82 (51) | -6.45 / -0.23 (51) | -0.94 / +3.27 (36) | -87.24 / -87.24 (1) | +66.35 / +66.35 (2) |
| US10Y | +0.80 / +0.54 (49) | 0.00 / 0.00 (1) | +0.42 / +0.60 (51) | +0.80 / +0.54 (49) | +0.28 / +0.17 (36) | — | — |
| DXY | +11.60 / +8.92 (14) | +5.40 / +5.89 (7) | +0.95 / -2.17 (14) | +11.60 / +8.92 (14) | +0.95 / -2.17 (14) | — | — |

See [alternative payoffs](tables/market_payoff_forecast.csv), [drift](tables/market_pricing_forecast.csv) and [time splits](tables/market_splits_forecast.csv) for both sectors, all five rules and all available vintages. [Single-date sensitivity](tables/market_influence.csv) reports the effect of omitting the best or worst day for each first-print ridge horizon under both gates.

## Timed observations before conditioning on a call

Counts per 204 releases in each sector. The manufacturing anchor applies only to services.

| ISM and tape | Regional drift | Start 5 min later | From manufacturing | +30 min | +60 min | Close |
|---|---:|---:|---:|---:|---:|---:|
| Mfg · TY | 165 | 165 | 0 | 196 | 202 | 202 |
| Mfg · US10Y | 5 | 2 | 0 | 2 | 95 | 92 |
| Mfg · TU | 165 | 164 | 0 | 196 | 202 | 202 |
| Mfg · DX | 163 | 163 | 0 | 194 | 194 | 194 |
| Mfg · DXY | 10 | 9 | 0 | 13 | 32 | 32 |
| Mfg · SPX | 179 | 179 | 0 | 201 | 201 | 201 |
| Services · TY | 1 | 1 | 0 | 197 | 203 | 203 |
| Services · US10Y | 0 | 0 | 0 | 2 | 95 | 92 |
| Services · TU | 1 | 1 | 0 | 195 | 201 | 201 |
| Services · DX | 1 | 1 | 0 | 195 | 195 | 195 |
| Services · DXY | 0 | 0 | 0 | 15 | 32 | 32 |
| Services · SPX | 1 | 1 | 2 | 201 | 201 | 201 |
<!-- end market tables -->

## Reading the columns

- Each row is for **one** series, vintage, rule and asset. `first` uses first prints. Every `revised` result uses a model or input set that permits revised regional histories. The market study uses the final pre-release information set. Event months identify the survey period. The clock and year split use the release date.
- One yield bp is 0.01 percentage points. One price bp is a simple 0.01% change in that tape. TU and TY are futures **price** bp. Neither measures yield bp. TY also has 1/64 point ticks in the event ledger. There is no conversion from ticks to yield using an assumed duration.
- `raw` keeps the market sign. `abs` measures move size. `aligned` multiplies by the forecast side and by −1 for the two Treasury futures. On an upside call, a rise in yields, a fall in Treasury futures, a stronger dollar or a higher S&P 500 therefore scores positively. The equity sign assumes growth dominates discounting. All amounts are gross per observed release, without costs. Zero changes count separately.
- `right`, `wrong` and `tie` partition the calls by realized surprise, independent of price direction. A tie means the release met the poll. `ordinary` is all releases with an absolute surprise below one past SD. `lean ordinary` restricts that group to calls, so a signed comparison is possible. `no lean` requires an available forecast inside the band. A missing model carries no direction. The three unsigned baselines report raw and absolute moves.
- `priced` means strictly positive aligned drift into ISM. `unpriced` includes zero. Both require a valid start and finish. `both` pools these two groups. Missing drifts are never treated as zero. Empty subsets are omitted in the pricing and split files. Each horizon has its own denominator.

## Clocks and instruments

All timestamps use New York daylight-saving rules. A pre-release mark is the close of the last complete bar ending at the release boundary, excluding the release interval. Require an uninterrupted hour of bars thereafter, including a valid pre-bar. No interpolation. Hourly bars supply +60 only. The same-session close is measured from that same pre-bar. A missing close does not remove valid intraday marks.

| Label | Instrument and timing | Source and limitation |
|---|---|---|
| TY | CBOT 10y futures, 5 min or hourly, 15:00 NY | D12b archive, Chicago end labels shifted back five minutes to bar opens through 10 Apr 2026, then Yahoo ZN=F. |
| TU | CBOT 2y futures, 5 min or hourly, 15:00 NY | Same archive and clock as TY through 10 Apr 2026, then Yahoo ZT=F. No intraday cash 2y assumed. |
| DX | US Dollar Index futures, 5 min, 15:00 NY | D12b companion archive through 10 Apr 2026, NY end labels. 15:00 is the end of its quoted regular session. Futures basis can differ from cash. |
| US10Y | Cash Treasury yield, hourly to 17:00 NY or 5 min to 15:00 NY | D12b TradingView from Jan 2019 to Sep 2026, then Yahoo ^TNX from 29 Oct 2026. No bars joined across providers within a path. |
| DXY | Cash index, 5, 15 or 60 min, daily index close | D12 DX-Y.NYB. Hourly history begins in Mar 2024. Use the finest complete path where a dated archive is available. |
| SPX | S&P 500 cash, 5 min, daily index close | D12 index bars first, then complete blocks of five 1 min index bars where D12 has no path. Extension starts 4 Jan 2010. No ETF or CFD splice. |

- Drop US manufacturing on 2 Jun 2014, when corrections overlapped the reaction window. Exclude the exceptional archived clocks on 3 Aug 2015 for manufacturing and 5 Mar 2014 for services. No automatic substitution of 10:00.
- `regional` starts immediately before the final exactly timed regional or Chicago release in the input ledger and ends immediately before ISM. `regional_5` starts five minutes later to exclude the first reaction. Services also has a separate same-period manufacturing release anchor, `mfg` and `mfg_5`. An excluded manufacturing date cannot become that anchor.
- Each path touches **at most two sessions including both dates**. Count cash S&P sessions and any additional dated daytime session on the instrument. For US10Y and DXY include the corresponding futures sessions even if the cash tape is missing. An earlier or rounded Chicago timestamp never fills in for an unavailable 09:45 mark. The gap to services often prevents any drift estimate.
- Exclude futures bars without positive volume. Contract IDs and roll adjustments are undocumented. As a sensitivity, omit February, May, August and November regional anchors for Treasury futures and any dollar-futures drift touching March, June, September or December. These broad screens do not prove contract continuity.
- The [clock checks](tables/market_clocks.csv) use midday bars away from the ISM hour, separately for EST and EDT. TY vs ZN replicates D12b’s 0.930 and 0.944 correlations. TU vs ZN gives 0.642 and 0.648. DX vs a separate dollar-index CFD gives 0.951 and 0.955, with a second sign check against inverse euro futures. The CFD is used only to test clocks. Every ±5 and ±60 minute shift performs worse. ZN has 398,572 physical rows against 281,561 in its stale metadata.
- The 1 min SPX end labels match D12 within 0.05 index points on over 99.9% of overlapping midday marks in both clock regimes. Shifting by one minute takes agreement below 6%. Reject sessions where the first open differs from the daily open by more than 0.05 and any constituent close outside the daily range by more than 0.05. The daily index close includes the final closing calculation.

### Remaining gaps within tape dates

- SPX fails the opening check on 3 May 2012 and 1 May 2018. On 4 March 2015 the intraday feed falls below the daily low. TU shows zero volume in the five minutes ending 10:30 NY on 5 August 2013 and 10:15 NY on 5 October 2015.
- The US10Y feeds leave a gap in October 2026. Six otherwise usable events lack the 17:00 close. They are 3 July 2019, 1 March and 1 July 2022, and 3 July in 2023, 2024 and 2025.
- The first complete cash DXY release paths are in April 2024. The 3 July 2024 and 2 February 2026 releases lack a complete path. The separate DX futures series ends in April 2026.

## Extensions checked after the freeze

- [Treasury futures clock checks](tables/market_futures_checks.csv) permit adding Yahoo ZN=F and ZT=F from 11 April 2026. Hourly bars cover May–October announcements, with 5 min paths for November and December. More than 98.9% of regular-session noon, 13:00 and 14:00 marks match the original tape in each daylight regime. Five-minute checks against the hourly bars match all 114 in each series. Coverage for each interval is reported separately.
- The single-date check is an additional descriptive diagnostic. It keeps all calls and thresholds fixed and shows each extreme’s contribution to the mean. Neither the thresholds nor the sample are chosen with this check.
- Futures showed trading during two gaps in cash coverage. The extra session on 2 April 2021 rules out US10Y drift from manufacturing to services. The session on 1 September 2025 rules out drift from Chicago to manufacturing for cash DXY. The S&P 500 was closed on both holidays.
- The 26 December public-source search added three archived cash DXY files. Each has a separate clock check and contributes only complete intervals. The 1 min archive, 30 Sep 2024 to 27 Jun 2025, adds 16 paths. UTC and Eastern labels agree throughout, and 732 of 735 midday hourly marks agree to within 0.001. Its complete 5 min moves correlate at 0.958 and 0.969 against DX in EST and EDT. This shorter clock comparison starts at 11:30 NY to cover more than 2,000 bars in each regime.
- [Two further checks](tables/market_cash_checks.csv) cover July–October 2025 in 5 min bars and February 2026 in 15 min bars. They add seven and one 30 min observations. The July–October series matches all 1,680 off-window hourly marks within 0.001. The February tape matches 350 of 351. Correlations to DX are 0.951 and 0.979 respectively, higher than every shifted control. The August 2025 manufacturing release is absent from the 5 min history. An hourly quote cannot supply that half-hour move.
- The start clock is checked against the [input timing ledger](tables/timing.csv) on every replay. An unverified last clock removes that drift even if a precise older timestamp exists. The market event file records the source of the anchor. No session cap, market sign or signal rule changed.

## Other announcements during the window

**Much of the positive services mean coincides with other US events.** Across the alternative rule’s 120 calls the signed TY response at one hour was +2.37 price bp. On the 23 dates with no other listed USD event in the hour it was +1.24, median zero. This changes the sample as well as the news mix. It does not identify a causal effect.

| TY first-hour signed price bp, mean / median (n) | All calls | No simultaneous event | No medium or high event during hour | No other USD event during hour |
|---|---:|---:|---:|---:|
| Manufacturing, primary | −2.73 / +0.58 (22) | +15.07 / +15.07 (2) | −1.38 / +1.16 (19) | +15.07 / +15.07 (2) |
| Services, primary | +0.87 / +2.37 (19) | +3.06 / +5.55 (6) | +2.18 / +2.37 (13) | +1.24 / +1.24 (2) |
| Manufacturing, forecast SD | −0.85 / −1.18 (133) | +8.01 / +8.51 (6) | −1.15 / −1.22 (106) | +12.48 / +14.75 (5) |
| Services, forecast SD | +2.37 / +3.55 (120) | +2.77 / +4.73 (61) | +2.48 / +2.56 (70) | +1.24 / 0.00 (23) |

- [FF’s dated USD calendar](tables/market_overlap_events.csv) places construction spending in 186 manufacturing windows and factory orders in 61 services windows. JOLTS appears in 15 M and nine S windows. These counts are across all 204 release dates per sector, before applying market-data screens.
- The [comparison](tables/market_overlap.csv) covers 30 and 60 minutes for both first-print ridge thresholds. Each window includes the release instant and stops before the exact endpoint, consistent with the last completed bar. A 10:30 announcement enters the one-hour comparison only. FF impact labels and scheduled speeches count. ISM’s own manufacturing prices remain part of the same release. Each column filters the original set independently.
- Coverage is limited to listed USD events in the pinned FF file. A quiet calendar cannot rule out other news. This diagnostic was added after the freeze and does not enter forecasting or model selection.

## Reproduction

[Public receipts](tables/market_sources.csv) give endpoints, retrieval times and byte digests. [Source checks](code/markets_data.py) reuse [D12b](https://github.com/mayank201181/Claudemacrotrades/tree/5d029abea1c24619fb5ced2683fc6d3b383eecb8/research/d12b) and [D12](https://github.com/mayank201181/Claudemacrotrades/tree/4cda3f50f4bffda443337e70f429acc256d8f292/research/d12). The [reconciliation](tables/market_reconciliation.csv) compares coincident marks in their original units after applying the C19 clock exclusions. The [study](code/markets.py) checks counts and total signed moves against right/wrong/tie, early/late and priced/unpriced partitions.

From `research/c19/`, run `python -B code/markets.py --saved` to rebuild the summary CSVs from saved events and predictions. For a cold replay, fetch the two linked Git revisions and run `python -B code/markets.py`. Static files are digest checked. Yahoo can revise or retire rolling data, so the event ledger is the dated fallback. No raw tapes are committed.
