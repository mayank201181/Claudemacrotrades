# Asia flows scanner

**No edge.** Across all 15 flows, the main list got 157 of 280 first rows right (56.1% against 54.5% normally). Taking the market's usual direction on those same dates also won 157 times. The two choices differed only twice, gaining one win and losing one. The thin list did worse than normal. Keep this as background. A 70% split describes the cases that qualified for attention.

[Task and fixed rule](../astra_tasks/C55_asia_flows_scanner_2026-12-27.md) · [Flow and market clocks](asiaflows_history.md)

## Results after release

| List | Scored | Active weeks | Right | Normal | Excess, 95% interval | Usual direction | Median / mean / worst in usual moves |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Main | 280 | 219 | 56.07% | 54.53% | +1.54 pp [−4.58, +7.87] | 56.07% | +0.151 / +0.099 / −5.529 |
| Thin | 675 | 413 | 53.48% | 55.16% | −1.68 pp [−6.10, +2.70] | 55.70% | +0.101 / −0.007 / −10.905 |

- Currency rows won 68 of 126 (54.0% versus 52.8%). Equity indices won 89 of 153 (58.2% versus 56.0%). Just one yield row qualified. Korean institutional flows account for 153 main rows. Counting rows as independent bets would overstate the information here.
- On the 247 main rows with a completed ordinary-day match, the indicated direction won 55.1% versus 50.2% on matched days. The 95% interval for the difference runs from −4.9 to +15.1 points. The comparison cannot separate a flow effect from noise. Matching controls for the accompanying index or yield move, even for currency rows.
- In 20 of 200 synchronised block shifts the main advantage over normal was at least as large as observed. The simulation refits the rule each time. It preserves common calendar shocks but can break persistence at block boundaries. Neither control establishes an advantage.
- The thin list gave up 15 net wins against the usual direction. The scanner changed the direction 83 times, adding 34 wins and losing 49. The 95% interval on its mean signed move includes zero.
- Comparison made after the run. The brief's first pass had 149 of 272 main rows in 211 weeks, 54.8% versus 54.4% (+0.4 pp, −5.5 to +6.4). It had currencies at 54.0% versus 52.7%, equities at 55.8% versus 55.9%, and 668 thin rows at 53.1% versus 55.1%. Every comparable rate is within three points. We count eight more main rows and seven more thin rows. The brief supplies no row ledger to identify the exact dates behind that difference.

## Decisions made before the replay

- Run the entire experiment first on foreign KOSPI flows and nonresident Japanese bond flows. Then use every flow. Use the public edition and carry at the same commit and History's own tapes. Keep the market inputs in memory.
- A look is one flow, window, market and horizon. Issue on the last end in each release batch, as on the tab. For past cases consider every eligible end, oldest first. A second end in the same batch cannot supply a second outcome. For normal, count each release with at least one complete sum once, including zeros and dates before the size multiple existed.
- Use the release gate in `history.Study`. Enter at the first market close strictly after it and exit two or five market sessions later. Require the outcome's **availability** date to be on or before the decision date, including for the normal rate. Share neither flow slots nor forward returns. Entry at the preceding exit is fine.
- Take the highest of 3x, 2x, 1x reached today with 30 earlier separate cases on this side. Fall back to 1x if none has 30. Do this before testing the hit rate. A failed test at the selected floor ends the look.
- Require 120 normal observations, at least 70% in one direction and at least ten percentage points over its normal frequency. Flats count in both denominators and win neither way. For 30 or more cases require a one-sided exact binomial tail of at most 5%, plus at least 60% and strictly above normal in each chronological half. Give the recent half any extra case. The separate 10–29 list skips the binomial and halves tests.
- Work in History's log percentage moves or yield changes in bp. Reverse the sign of History's local currency return once to quote USD/local. Require a positive mean in the indicated direction and a signed median at least one quarter of the expanding mean absolute move in that look's normal sample. Use the same scale, frozen at issue, to score the subsequent move. The usual-direction comparison takes the more frequent sign at issue, up on ties, on the identical rows.
- Count the first qualifying day per look. Both the flow window and the forward return must clear the last counted case before the next one can count. A change of side, floor or list cannot restart it. Reserve the place even if the outcome later proves missing. Use Monday–Sunday weeks of release across all flows for 2,000 bootstrap resamples, seed 20261227. Report distinct active weeks and 95% percentile intervals. Adjacent weeks may still be related.
- Compare with the frozen earlier ordinary day in `Study.pair` on complete pairs only, using the same indicated direction. Also refit the whole scanner 200 times after shifting outcomes together across flows, markets and horizons. Within each successive 52-week span from Monday 1 January 1900, rotate four 13-week blocks by 1, 2 or 3 blocks, with seed 20261227 plus the trial number from zero. Take the donor move from the same market after the shifted calendar date. Require valid donor and recipient moves. Keep the actual release, entry, exit and availability clocks at the receiving date.
- Separately test all 27 combinations of 65%, 70%, 75% with 20, 30, 50 cases and fixed floors 1x, 2x, 3x. The headline keeps the adaptive floor above. No setting is selected from these results.

## Data and independent check

- [Public edition](https://github.com/mayank201181/Claudemacrotrades/commit/948cf7002893fae78eb02cc4581be2a71729d8e7) built **27 December 2026 at 15:49:28 SGT**. Flows start in May 2004. Each market follows its own start, breaks and release delays. All 15 flows, 12 index or yield tapes and seven currencies loaded. No source was dropped. Japan's resident flows use US market proxies. Destination and hedge details are unavailable.
- [History](../asiaflows/history.py) supplies the public seed and live amounts, index and FX moves, availability dates and ordinary matches. The five H.10 currencies use New York noon before the switch to the 17:00 New York clock. JPY and HKD used Dukascopy bids for the later clock. The other currencies used Yahoo Finance. No return crosses the clock change. These are reconstructed histories with incomplete original vintages. Results exclude costs, carry, tracking and execution.
- The two-flow pilot completed the grid, matched comparison and 200 shifts first. It scored 12/25 main rows in 24 weeks and 71/134 thin rows in 90 weeks. Then the same code covered 56 flow windows, 224 looks per complete edition. A second streaming calculation reconstructed entry and exit from market session dates and checked counts, signs, tails, sizes, episode boundaries and controls. It agreed on all 7,801 qualifying rows across 611,600 release-date looks. Of 962 first rows, seven had no available result. The remaining 955 are in the tables.
- Input SHA-256 for both full calculations was `7a85239ca2a4590bbb9e666d0fda91ca16de48c7ae27dbaa39129d470100498f`. The [driver](../asiaflows/scan_replay.py) hashes the derived study arrays, including dates, sums, sizes, pairs, endpoints, availability and moves. The public branch is rebuilt, vendor history can be revised and hourly observations roll off. A new run can change the digest.

## Reading the tables

Each split partitions its own list. Window labels ending in d or w count flow sessions or weeks. Next always counts market sessions. Right counts positive signed outcomes. Normal averages each row's own prior probability of the indicated direction. Usual is the realised hit rate from choosing the more frequent sign on those same dates. Move statistics use the absolute-move scale available at issue. Worst shows the release date. Whole-week intervals are descriptive, without any correction for looking at many subgroups. A single active week has no interval. The ordinary control compares only completed matches with replacement.

### Main list

281 first rows issued. 1 lacked a complete, available outcome.

| Split | Hits / scored | Weeks | Right % | Normal % | Excess pp [95%] | Usual % | Median | Mean [95%] | Worst (release) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 157 / 280 | 219 | 56.07 | 54.53 | +1.54 [-4.58, +7.87] | 56.07 | +0.151 | +0.099 [-0.047, +0.244] | -5.529 (2025-03-27) |
| Index | 89 / 153 | 132 | 58.17 | 56.00 | +2.17 [-5.55, +10.13] | 58.17 | +0.192 | +0.129 [-0.085, +0.351] | -5.529 (2025-03-27) |
| Yield | 0 / 1 | 1 | 0.00 | 52.30 | -52.30 | 0.00 | -0.442 | -0.442 | -0.442 (2012-12-13) |
| Currency | 68 / 126 | 111 | 53.97 | 52.77 | +1.20 [-8.48, +11.12] | 53.97 | +0.108 | +0.067 [-0.113, +0.248] | -2.837 (2018-06-08) |
| `kr_foreign_kospi` | 12 / 24 | 23 | 50.00 | 52.68 | -2.68 [-22.46, +17.12] | 50.00 | +0.027 | -0.176 [-0.505, +0.139] | -1.965 (2015-04-28) |
| `kr_retail_kospi` | 0 / 1 | 1 | 0.00 | 57.07 | -57.07 | 0.00 | -0.189 | -0.189 | -0.189 (2011-07-26) |
| `kr_inst_kospi` | 85 / 153 | 124 | 55.56 | 53.70 | +1.86 [-6.74, +10.25] | 55.56 | +0.226 | +0.150 [-0.056, +0.356] | -2.837 (2018-06-08) |
| `kr_foreign_kosdaq` | 0 / 0 | 0 | — | — | — | — | — | — | — |
| `kr_res_us_equity` | 0 / 0 | 0 | — | — | — | — | — | — | — |
| `tw_foreign` | 8 / 15 | 10 | 53.33 | 55.39 | -2.05 [-32.04, +23.08] | 53.33 | +0.031 | -0.002 [-0.208, +0.187] | -0.829 (2014-01-17) |
| `hk_southbound` | 1 / 4 | 4 | 25.00 | 52.63 | -27.63 [-52.92, +22.58] | 25.00 | -0.739 | -0.145 [-0.909, +1.213] | -0.993 (2025-01-13) |
| `vn_foreign` | 0 / 0 | 0 | — | — | — | — | — | — | — |
| `ph_foreign` | 0 / 0 | 0 | — | — | — | — | — | — | — |
| `in_fpi_equity` | 0 / 0 | 0 | — | — | — | — | — | — | — |
| `in_fpi_debt` | 5 / 11 | 11 | 45.45 | 55.56 | -10.11 [-37.70, +17.39] | 45.45 | -0.092 | -0.123 [-0.731, +0.388] | -2.606 (2025-04-11) |
| `jp_nonres_equity` | 31 / 48 | 48 | 64.58 | 56.36 | +8.22 [-4.37, +20.78] | 64.58 | +0.430 | +0.307 [+0.008, +0.609] | -2.713 (2018-10-18) |
| `jp_nonres_bonds` | 0 / 1 | 1 | 0.00 | 50.09 | -50.09 | 0.00 | -1.003 | -1.003 | -1.003 (2015-10-01) |
| `jp_res_equity` | 15 / 22 | 22 | 68.18 | 57.82 | +10.36 [-8.38, +28.61] | 68.18 | +0.242 | -0.089 [-0.917, +0.654] | -5.529 (2025-03-27) |
| `jp_res_bonds` | 0 / 1 | 1 | 0.00 | 52.30 | -52.30 | 0.00 | -0.442 | -0.442 | -0.442 (2012-12-13) |
| 1d | 20 / 41 | 37 | 48.78 | 55.56 | -6.78 [-22.84, +8.24] | 48.78 | -0.063 | -0.141 [-0.450, +0.166] | -2.837 (2018-06-08) |
| 5d | 57 / 102 | 95 | 55.88 | 52.15 | +3.73 [-6.42, +13.64] | 55.88 | +0.153 | +0.114 [-0.108, +0.347] | -2.548 (2021-01-22) |
| 20d | 34 / 65 | 52 | 52.31 | 55.26 | -2.96 [-15.07, +9.35] | 52.31 | +0.144 | +0.163 [-0.102, +0.454] | -2.816 (2021-01-22) |
| 60d | 0 / 0 | 0 | — | — | — | — | — | — | — |
| 1w | 0 / 3 | 3 | 0.00 | 52.91 | -52.91 [-56.34, -50.09] | 0.00 | -0.442 | -0.524 [-1.003, -0.125] | -1.003 (2015-10-01) |
| 4w | 46 / 69 | 67 | 66.67 | 56.83 | +9.84 [-1.48, +21.45] | 66.67 | +0.348 | +0.187 [-0.158, +0.479] | -5.529 (2025-03-27) |
| 13w | 0 / 0 | 0 | — | — | — | — | — | — | — |
| Next 2 | 63 / 117 | 110 | 53.85 | 52.27 | +1.58 [-7.50, +10.32] | 53.85 | +0.121 | +0.063 [-0.132, +0.268] | -2.548 (2021-01-22) |
| Next 5 | 94 / 163 | 140 | 57.67 | 56.16 | +1.51 [-6.00, +9.38] | 57.67 | +0.180 | +0.125 [-0.067, +0.313] | -5.529 (2025-03-27) |
| Floor 1x | 82 / 145 | 120 | 56.55 | 55.91 | +0.64 [-7.24, +8.57] | 56.55 | +0.161 | +0.132 [-0.068, +0.329] | -5.529 (2025-03-27) |
| Floor 2x | 71 / 125 | 114 | 56.80 | 53.01 | +3.79 [-5.20, +12.59] | 56.80 | +0.140 | +0.082 [-0.108, +0.280] | -2.606 (2025-04-11) |
| Floor 3x | 4 / 10 | 7 | 40.00 | 53.64 | -13.64 [-44.88, +24.55] | 40.00 | -0.076 | -0.149 [-1.033, +0.782] | -2.837 (2018-06-08) |
| Buying | 107 / 183 | 156 | 58.47 | 54.36 | +4.11 [-3.34, +11.53] | 58.47 | +0.161 | +0.091 [-0.084, +0.260] | -5.529 (2025-03-27) |
| Selling | 50 / 97 | 75 | 51.55 | 54.86 | -3.31 [-13.80, +7.79] | 51.55 | +0.098 | +0.115 [-0.161, +0.411] | -2.837 (2018-06-08) |
| Through 2012 | 5 / 13 | 12 | 38.46 | 54.12 | -15.66 [-38.83, +7.52] | 38.46 | -0.189 | -0.185 [-0.492, +0.091] | -1.514 (2006-04-21) |
| 2013–19 | 87 / 147 | 108 | 59.18 | 54.74 | +4.44 [-4.17, +12.92] | 59.18 | +0.180 | +0.121 [-0.041, +0.280] | -2.837 (2018-06-08) |
| 2020–23 | 38 / 71 | 58 | 53.52 | 54.51 | -0.99 [-12.23, +10.93] | 53.52 | +0.135 | +0.073 [-0.298, +0.453] | -3.464 (2022-06-09) |
| 2024 onwards | 27 / 49 | 41 | 55.10 | 54.06 | +1.04 [-13.63, +15.83] | 55.10 | +0.177 | +0.147 [-0.238, +0.503] | -5.529 (2025-03-27) |

### Thin list

681 first rows issued. 6 lacked a complete, available outcome.

| Split | Hits / scored | Weeks | Right % | Normal % | Excess pp [95%] | Usual % | Median | Mean [95%] | Worst (release) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 361 / 675 | 413 | 53.48 | 55.16 | -1.68 [-6.10, +2.70] | 55.70 | +0.101 | -0.007 [-0.148, +0.130] | -10.905 (2020-03-19) |
| Index | 219 / 395 | 285 | 55.44 | 55.78 | -0.34 [-6.18, +5.10] | 57.72 | +0.120 | +0.000 [-0.180, +0.195] | -10.905 (2020-03-19) |
| Yield | 25 / 51 | 50 | 49.02 | 52.96 | -3.94 [-17.67, +9.37] | 49.02 | +0.000 | +0.208 [-0.236, +0.705] | -2.738 (2026-04-06) |
| Currency | 117 / 229 | 179 | 51.09 | 54.59 | -3.50 [-10.60, +3.49] | 53.71 | +0.049 | -0.068 [-0.274, +0.138] | -10.268 (2022-11-22) |
| `kr_foreign_kospi` | 64 / 116 | 73 | 55.17 | 56.37 | -1.20 [-11.61, +9.06] | 57.76 | +0.102 | +0.106 [-0.231, +0.419] | -8.959 (2008-10-28) |
| `kr_retail_kospi` | 34 / 61 | 51 | 55.74 | 56.76 | -1.02 [-13.37, +11.38] | 57.38 | +0.135 | -0.115 [-0.538, +0.320] | -6.471 (2011-09-21) |
| `kr_inst_kospi` | 55 / 95 | 65 | 57.89 | 56.28 | +1.62 [-9.80, +12.21] | 57.89 | +0.159 | +0.213 [-0.031, +0.448] | -3.239 (2010-11-18) |
| `kr_foreign_kosdaq` | 12 / 37 | 35 | 32.43 | 54.73 | -22.30 [-37.13, -6.09] | 43.24 | -0.421 | -0.310 [-0.690, +0.085] | -3.287 (2013-05-29) |
| `kr_res_us_equity` | 18 / 26 | 15 | 69.23 | 57.00 | +12.23 [-16.09, +34.13] | 69.23 | +0.161 | +0.067 [-0.364, +0.403] | -2.321 (2026-09-10) |
| `tw_foreign` | 36 / 59 | 48 | 61.02 | 55.55 | +5.47 [-8.22, +18.94] | 64.41 | +0.105 | -0.085 [-0.407, +0.213] | -3.457 (2007-11-02) |
| `hk_southbound` | 23 / 43 | 39 | 53.49 | 51.87 | +1.62 [-12.82, +16.56] | 46.51 | +0.225 | -0.457 [-1.221, +0.244] | -10.268 (2022-11-22) |
| `vn_foreign` | 32 / 63 | 46 | 50.79 | 56.46 | -5.67 [-19.80, +10.59] | 58.73 | +0.128 | -0.002 [-0.725, +0.787] | -6.813 (2020-03-31) |
| `ph_foreign` | 3 / 6 | 4 | 50.00 | 56.73 | -6.73 [-58.30, +45.66] | 50.00 | +0.172 | -0.007 [-0.525, +0.532] | -0.816 (2026-10-30) |
| `in_fpi_equity` | 16 / 33 | 23 | 48.48 | 54.96 | -6.48 [-24.01, +9.76] | 48.48 | -0.083 | +0.066 [-0.372, +0.485] | -2.248 (2010-12-01) |
| `in_fpi_debt` | 29 / 49 | 41 | 59.18 | 56.02 | +3.17 [-11.49, +16.06] | 63.27 | +0.265 | +0.538 [-0.015, +1.093] | -2.738 (2026-04-06) |
| `jp_nonres_equity` | 15 / 28 | 26 | 53.57 | 53.64 | -0.07 [-18.69, +18.83] | 64.29 | +0.095 | -0.448 [-1.340, +0.205] | -10.905 (2020-03-19) |
| `jp_nonres_bonds` | 7 / 18 | 18 | 38.89 | 46.01 | -7.12 [-30.25, +16.13] | 50.00 | -0.246 | -0.096 [-0.750, +0.520] | -3.917 (2007-08-09) |
| `jp_res_equity` | 12 / 24 | 24 | 50.00 | 50.44 | -0.44 [-21.63, +20.28] | 41.67 | -0.001 | -0.031 [-0.462, +0.423] | -1.706 (2015-05-14) |
| `jp_res_bonds` | 5 / 17 | 14 | 29.41 | 51.52 | -22.11 [-40.75, -1.48] | 17.65 | -0.900 | -0.551 [-1.305, +0.185] | -3.590 (2007-11-01) |
| 1d | 89 / 152 | 125 | 58.55 | 58.20 | +0.35 [-7.97, +8.44] | 59.21 | +0.232 | +0.077 [-0.251, +0.422] | -10.268 (2022-11-22) |
| 5d | 84 / 160 | 117 | 52.50 | 55.27 | -2.77 [-11.67, +5.38] | 56.25 | +0.064 | -0.021 [-0.281, +0.224] | -5.010 (2020-05-04) |
| 20d | 105 / 182 | 136 | 57.69 | 55.12 | +2.58 [-5.46, +10.69] | 58.79 | +0.117 | +0.083 [-0.145, +0.300] | -8.959 (2008-10-28) |
| 60d | 44 / 94 | 69 | 46.81 | 54.24 | -7.43 [-18.44, +3.43] | 52.13 | -0.051 | -0.041 [-0.390, +0.328] | -5.487 (2020-02-19) |
| 1w | 1 / 10 | 9 | 10.00 | 51.49 | -41.49 [-55.12, -14.68] | 10.00 | -0.741 | -0.850 [-1.646, -0.152] | -3.590 (2007-11-01) |
| 4w | 18 / 34 | 31 | 52.94 | 53.03 | -0.09 [-15.74, +15.28] | 52.94 | +0.086 | -0.115 [-0.558, +0.318] | -3.917 (2007-08-09) |
| 13w | 20 / 43 | 41 | 46.51 | 48.81 | -2.30 [-17.85, +13.09] | 48.84 | -0.160 | -0.278 [-0.925, +0.223] | -10.905 (2020-03-19) |
| Next 2 | 155 / 309 | 254 | 50.16 | 53.56 | -3.40 [-8.71, +2.15] | 51.78 | +0.008 | -0.119 [-0.306, +0.059] | -10.905 (2020-03-19) |
| Next 5 | 206 / 366 | 277 | 56.28 | 56.51 | -0.23 [-6.19, +5.39] | 59.02 | +0.134 | +0.087 [-0.108, +0.283] | -10.268 (2022-11-22) |
| Floor 1x | 361 / 675 | 413 | 53.48 | 55.16 | -1.68 [-6.10, +2.70] | 55.70 | +0.101 | -0.007 [-0.148, +0.130] | -10.905 (2020-03-19) |
| Floor 2x | 0 / 0 | 0 | — | — | — | — | — | — | — |
| Floor 3x | 0 / 0 | 0 | — | — | — | — | — | — | — |
| Buying | 216 / 386 | 268 | 55.96 | 56.01 | -0.05 [-5.64, +5.36] | 54.66 | +0.127 | +0.066 [-0.091, +0.227] | -5.487 (2020-02-19) |
| Selling | 145 / 289 | 205 | 50.17 | 54.03 | -3.86 [-10.31, +2.20] | 57.09 | +0.035 | -0.105 [-0.337, +0.103] | -10.905 (2020-03-19) |
| Through 2012 | 140 / 265 | 158 | 52.83 | 56.16 | -3.33 [-10.20, +3.48] | 55.09 | +0.057 | -0.086 [-0.280, +0.085] | -8.959 (2008-10-28) |
| 2013–19 | 99 / 190 | 112 | 52.11 | 53.30 | -1.20 [-9.51, +7.20] | 53.68 | +0.079 | +0.118 [-0.082, +0.332] | -3.424 (2019-09-02) |
| 2020–23 | 86 / 162 | 106 | 53.09 | 55.60 | -2.52 [-12.38, +6.51] | 56.17 | +0.247 | -0.023 [-0.432, +0.350] | -10.905 (2020-03-19) |
| 2024 onwards | 36 / 58 | 37 | 62.07 | 55.45 | +6.61 [-9.08, +20.15] | 63.79 | +0.163 | -0.014 [-0.425, +0.387] | -5.188 (2026-05-13) |

### Same-date and matched controls

| List and comparison | Pairs | Weeks | Right % | Control % | Difference pp [95%] |
| --- | ---: | ---: | ---: | ---: | ---: |
| Main vs usual direction | 280 | 219 | 56.07 | 56.07 | +0.00 [-1.07, +1.04] |
| Main vs ordinary flows | 247 | 196 | 55.06 | 50.20 | +4.86 [-4.92, +15.06] |
| Thin vs usual direction | 675 | 413 | 53.48 | 55.70 | -2.22 [-5.11, +0.76] |
| Thin vs ordinary flows | 624 | 387 | 53.21 | 55.93 | -2.72 [-8.75, +3.61] |

### Calendar shifts

| List | Measure | Observed | Shift mean | Shift 2.5–97.5% | At least observed / valid |
| --- | --- | ---: | ---: | ---: | ---: |
| Main | Scored rows | 280.00 | 250.50 | 124.00 to 437.23 | 70 / 200 |
| Main | Weeks | 219.00 | 198.52 | 111.95 to 321.08 | 68 / 200 |
| Main | Right % | 56.07 | 52.94 | 45.22 to 59.44 | 39 / 200 |
| Main | Normal % | 54.53 | 55.66 | 54.37 to 57.02 | 186 / 200 |
| Main | Excess pp | 1.54 | -2.72 | -10.18 to 3.37 | 20 / 200 |
| Thin | Scored rows | 675.00 | 665.82 | 536.88 to 799.38 | 92 / 200 |
| Thin | Weeks | 413.00 | 414.88 | 344.00 to 470.00 | 108 / 200 |
| Thin | Right % | 53.48 | 51.34 | 47.82 to 54.72 | 24 / 200 |
| Thin | Normal % | 55.16 | 53.82 | 52.76 to 54.92 | 2 / 200 |
| Thin | Excess pp | -1.68 | -2.48 | -6.19 to 1.28 | 69 / 200 |

### All 27 fixed settings

| Share / minimum / floor | Hits / scored | Weeks | Right % | Normal % | Excess pp [95%] | Usual % | Median | Mean [95%] | Worst (release) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 65% / 20 / 1x | 275 / 491 | 361 | 56.01 | 54.32 | +1.68 [-3.12, +6.07] | 56.82 | +0.149 | +0.070 [-0.057, +0.193] | -8.959 (2008-10-28) |
| 65% / 20 / 2x | 169 / 304 | 231 | 55.59 | 52.27 | +3.32 [-2.45, +9.42] | 58.22 | +0.177 | +0.039 [-0.205, +0.263] | -17.961 (2026-02-26) |
| 65% / 20 / 3x | 16 / 41 | 33 | 39.02 | 53.96 | -14.94 [-31.13, +3.65] | 41.46 | -0.162 | -0.195 [-0.684, +0.321] | -4.480 (2021-01-26) |
| 65% / 30 / 1x | 229 / 405 | 309 | 56.54 | 54.60 | +1.94 [-3.39, +6.90] | 57.78 | +0.171 | +0.077 [-0.048, +0.197] | -3.585 (2016-04-21) |
| 65% / 30 / 2x | 138 / 241 | 187 | 57.26 | 52.35 | +4.91 [-1.66, +11.69] | 56.85 | +0.186 | +0.077 [-0.223, +0.336] | -17.961 (2026-02-26) |
| 65% / 30 / 3x | 9 / 28 | 23 | 32.14 | 54.37 | -22.23 [-40.22, -0.95] | 32.14 | -0.260 | -0.370 [-0.744, +0.025] | -2.837 (2018-06-08) |
| 65% / 50 / 1x | 154 / 261 | 224 | 59.00 | 55.52 | +3.48 [-2.50, +9.59] | 58.24 | +0.198 | +0.096 [-0.050, +0.250] | -3.585 (2016-04-21) |
| 65% / 50 / 2x | 81 / 141 | 108 | 57.45 | 51.80 | +5.65 [-2.62, +14.18] | 56.74 | +0.268 | +0.132 [-0.340, +0.532] | -17.961 (2026-02-26) |
| 65% / 50 / 3x | 5 / 13 | 13 | 38.46 | 55.64 | -17.17 [-40.57, +13.38] | 38.46 | -0.063 | -0.420 [-0.875, -0.032] | -2.005 (2022-11-30) |
| 70% / 20 / 1x | 128 / 231 | 198 | 55.41 | 55.10 | +0.32 [-6.06, +6.83] | 56.28 | +0.120 | +0.104 [-0.105, +0.303] | -8.959 (2008-10-28) |
| 70% / 20 / 2x | 98 / 179 | 154 | 54.75 | 53.01 | +1.74 [-6.33, +9.74] | 57.54 | +0.140 | +0.063 [-0.124, +0.250] | -4.117 (2015-12-22) |
| 70% / 20 / 3x | 11 / 22 | 16 | 50.00 | 53.70 | -3.70 [-29.29, +21.55] | 50.00 | +0.082 | +0.125 [-0.747, +0.948] | -4.480 (2021-01-26) |
| 70% / 30 / 1x | 87 / 152 | 129 | 57.24 | 55.96 | +1.28 [-6.78, +8.85] | 57.24 | +0.163 | +0.164 [-0.018, +0.352] | -3.464 (2022-06-09) |
| 70% / 30 / 2x | 71 / 126 | 115 | 56.35 | 52.99 | +3.36 [-5.45, +12.47] | 56.35 | +0.133 | +0.069 [-0.122, +0.270] | -2.606 (2025-04-11) |
| 70% / 30 / 3x | 4 / 10 | 7 | 40.00 | 53.64 | -13.64 [-44.88, +24.55] | 40.00 | -0.076 | -0.149 [-1.033, +0.782] | -2.837 (2018-06-08) |
| 70% / 50 / 1x | 38 / 62 | 59 | 61.29 | 57.34 | +3.95 [-9.59, +16.17] | 61.29 | +0.161 | +0.091 [-0.240, +0.409] | -3.464 (2022-06-09) |
| 70% / 50 / 2x | 23 / 43 | 43 | 53.49 | 51.07 | +2.42 [-12.04, +18.54] | 53.49 | +0.167 | +0.163 [-0.230, +0.632] | -2.548 (2021-01-22) |
| 70% / 50 / 3x | 1 / 2 | 2 | 50.00 | 56.71 | -6.71 [-56.77, +43.35] | 50.00 | +0.235 | +0.235 [-0.063, +0.532] | -0.063 (2021-04-21) |
| 75% / 20 / 1x | 55 / 102 | 98 | 53.92 | 55.17 | -1.25 [-11.12, +8.68] | 54.90 | +0.092 | +0.048 [-0.231, +0.334] | -6.813 (2020-03-31) |
| 75% / 20 / 2x | 31 / 57 | 47 | 54.39 | 55.03 | -0.65 [-15.35, +12.76] | 54.39 | +0.189 | +0.071 [-0.311, +0.435] | -4.117 (2015-12-22) |
| 75% / 20 / 3x | 1 / 7 | 7 | 14.29 | 54.23 | -39.94 [-54.98, -11.29] | 14.29 | -0.957 | -0.693 [-2.395, +1.373] | -4.480 (2021-01-26) |
| 75% / 30 / 1x | 23 / 41 | 39 | 56.10 | 55.85 | +0.25 [-15.31, +15.08] | 56.10 | +0.144 | +0.089 [-0.191, +0.346] | -2.758 (2018-06-11) |
| 75% / 30 / 2x | 7 / 17 | 17 | 41.18 | 55.16 | -13.99 [-37.19, +9.55] | 41.18 | -0.101 | -0.009 [-0.306, +0.309] | -0.861 (2017-06-08) |
| 75% / 30 / 3x | 0 / 2 | 2 | 0.00 | 52.55 | -52.55 [-52.56, -52.54] | 0.00 | -0.611 | -0.611 [-1.133, -0.090] | -1.133 (2018-06-08) |
| 75% / 50 / 1x | 0 / 1 | 1 | 0.00 | 55.87 | -55.87 | 0.00 | -0.324 | -0.324 | -0.324 (2018-01-18) |
| 75% / 50 / 2x | 0 / 1 | 1 | 0.00 | 51.71 | -51.71 | 0.00 | -0.482 | -0.482 | -0.482 (2020-07-06) |
| 75% / 50 / 3x | 0 / 0 | 0 | — | — | — | — | — | — | — |

## Daily publication and page

The existing [four daily runs](../.github/workflows/asiaflows.yml) keep their schedule and limits. [History](../asiaflows/history.py) keeps the same `Study` objects it used for each successful sheet. After all dated sheets and ranks are checkpointed, [the scanner](../asiaflows/scan.py) replays the primary rule and writes two optional files. The grid and calendar shifts are research only.

- `flows_scan.json` has version 1, the edition’s exact `built_at`, main and thin rows, `looks`, `chance` and the two first-row counts and rates in `record`. A look is a current flow sum with an available market tape and a follow-through length. Each current row carries the flow date and release, window, net USD millions, size, side, chosen floor, market, following sessions, direction, case and hit counts, normal fraction, hits in each half, median, conditional average gain and loss, worst and its release date, and the one-sided tail for ordering. Direction +1 means the displayed market rose. Sizes on the cards are signed in the indicated direction, in ordinary percentages or yield bp. Each percentage is converted from the log move before aggregation.
- No price levels, case tapes or daily market paths go in the two files. At 40,000 bytes the encoder shares the column names in `rowFields` across both row arrays. If the result still reaches 40,000 bytes, neither file is published. A failed scan cannot block the tab or its ranks. Neither scanner file is ever carried forward. The publication step includes them only as a complete pair.
- `chance` estimates the raw thin rows expected by chance for this edition. For every eligible thin look, draw its number of separate cases from its completed normal moves with replacement 8,192 times. Retest both signs, including flats, ten-point advantage, share and size. Add the pass rates across looks before grouping. This is an expected count conditional on the sample sizes, not a probability that a given row is right.
- `flows_scan.txt` takes its opening test rates from `record`, includes today's expected thin count by chance, then gives one sentence per ungrouped row. Thin rows are labelled. An empty scan is one line. The two news writers can read this file once the owner chooses to use it.
- [Asia flows](../site/asiaflows.js) loads [the scanner](../site/asiaflows-scan.js) above the first country, as background. The test result was posted to the owner before the hidden preview switch was removed, 27 December 2026. It checks the build, each publisher’s expiry, flow ID, date, sum, currency and benchmark. An invalid row cannot hide a different valid one. The record stays off the page. With no main rows a single line opens the thin list.
- Main and thin group separately by flow, side, market and direction. Order by smaller binomial tail, then more cases, larger excess over normal and stable row key. The strongest row leads, with the other windows and follow-throughs under **Also**. Show eight groups initially. A mark under a sum reveals the matching row, including folded groups. Tap a row for its flow window at Max, the matching market and next length. Back returns to that row. The sheet shows bands and positive local currency strength. The scanner combines qualifying bands and quotes USD/local.
- The two-flow rehearsal took 12.3 seconds. The full build including market loading took 21.2 seconds, of which the scanner used 0.6 seconds. A separate run of the history command with public carry took 20.5 seconds under its 185-second limit. The tested edition had one main row, zero thin rows and 0.37 expected thin rows by chance. JSON was 633 bytes. The shared view opened the corresponding sheet at 390 and 1280 pixels without a private data request. No scheduled job was run.

## Reproduce

Use the versions in the Asia flows workflow and the dashboard’s Playwright setup. Run these from the repository root. The research driver downloads public inputs once per command and prints aggregate tables. `--revision` accepts a full public data commit if the default edition has aged out.

```sh
python -m asiaflows.scan_replay --pilot --workers 3
python -m asiaflows.scan_replay --workers 3
python -m pytest -q --import-mode=importlib tests/test_asiaflows*.py
```
