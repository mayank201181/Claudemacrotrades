# Discount lending and market prices · THIN

Through 29 December 2026. See [source and timing notes](t12.md), [daily audit](t12_audit.csv), [all levels, consecutive-session changes and state](t12_paths.csv), [all statistics](t12_stats.csv) and [year splits](t12_turn.csv).

## Hong Kong

D0 is the draw date, inferred for the final two observations. HIBOR fixes before overnight lending, so only +1 and later fixings can capture the overnight news. A calendar label by itself gives no cause.

| ID | D0 | HK$bn | Evidence | Next reversal | Timing or explanation |
|---|---|---|---|---|---|
| H1 | 2018-09-28 | 20.059 | HKMA export | 2018-10-02 | Quarter-end and National Day weekend. Calendar coincidence only. |
| H2 | 2019-11-27 | 10.919 | HKMA export | 2019-11-28 | One day after Alibaba listing (ipo.csv). Share-sale connection possible, unproven. |
| H3 | 2019-12-31 | 13.400 | HKMA export | 2020-01-02 | Quarter-end and year-end. Calendar coincidence only. |
| H4 | 2025-02-18 | 5.500 | HKMA export | 2025-02-19 | Unknown. CLS 20250219#343 reports amount, no specific trigger. |
| H5 | 2026-11-12 | 7.660 | Reported, rounded | — | Unknown. Thursday overnight inferred from Friday morning report. |
| H6 | 2026-12-28 | 35.300 | Reported, rounded | — | Bank payment delay reported, system functioning. Monday overnight per Tuesday morning report. |

### Clock and levels

H = HK fixing calendar, F = New York FX calendar. The HK clock covers HIBOR and both spreads. Each level is in percent or quoted spot. Spreads here are in percentage points. Known uses SOFR published before that HK fixing. Matched uses the same effective date retrospectively. A dash means unavailable.

| ID | Clock | Prior | D0 | +1 | +2 | +5 not caused by the event |
|---|---|---|---|---|---|---|
| H1 | H | 2018-09-27 | 2018-09-28 | 2018-10-02 | 2018-10-03 | 2018-10-08 |
| H1 | F | 2018-09-27 | 2018-09-28 | 2018-10-01 | 2018-10-02 | 2018-10-05 |
| H2 | H | 2019-11-26 | 2019-11-27 | 2019-11-28 | 2019-11-29 | 2019-12-04 |
| H2 | F | 2019-11-26 | 2019-11-27 | 2019-11-28 | 2019-11-29 | 2019-12-04 |
| H3 | H | 2019-12-30 | 2019-12-31 | 2020-01-02 | 2020-01-03 | 2020-01-08 |
| H3 | F | 2019-12-30 | 2019-12-31 | 2020-01-02 | 2020-01-03 | 2020-01-08 |
| H4 | H | 2025-02-17 | 2025-02-18 | 2025-02-19 | 2025-02-20 | 2025-02-25 |
| H4 | F | 2025-02-17 | 2025-02-18 | 2025-02-19 | 2025-02-20 | 2025-02-25 |
| H5 | H | 2026-11-11 | 2026-11-12 | 2026-11-13 | 2026-11-16 | 2026-11-19 |
| H5 | F | 2026-11-11 | 2026-11-12 | 2026-11-13 | 2026-11-16 | 2026-11-19 |
| H6 | H | 2026-12-24 | 2026-12-28 | 2026-12-29 | — | — |
| H6 | F | 2026-12-24 | 2026-12-28 | 2026-12-29 | — | — |

| ID | Series | Prior | D0 | +1 | +2 | +5 not caused by the event |
|---|---|---|---|---|---|---|
| H1 | ON | 3.19071 | 3.88214 | 1.22357 | 0.93536 | 1.24643 |
| H1 | 1M | 2.27429 | 2.23071 | 1.97589 | 1.77036 | 1.77000 |
| H1 | 3M | 2.27321 | 2.28357 | 2.23000 | 2.16018 | 2.12857 |
| H1 | ON − known | 1.26071 | 1.96214 | -1.02643 | -1.28464 | -0.93357 |
| H1 | ON − matched | 1.03071 | 1.63214 | -0.97643 | -1.26464 | — |
| H1 | 1M − known | 0.34429 | 0.31071 | -0.27411 | -0.44964 | -0.41000 |
| H1 | 1M − matched | 0.11429 | -0.01929 | -0.22411 | -0.42964 | — |
| H1 | 3M − known | 0.34321 | 0.36357 | -0.02000 | -0.05982 | -0.05143 |
| H1 | 3M − matched | 0.11321 | 0.03357 | 0.03000 | -0.03982 | — |
| H1 | USDHKD | 7.81582 | 7.82851 | 7.82715 | 7.83334 | 7.83494 |
| H2 | ON | 1.59536 | 1.86536 | 2.10643 | 2.22250 | 1.19893 |
| H2 | 1M | 1.99232 | 2.09482 | 2.15101 | 2.18613 | 2.44881 |
| H2 | 3M | 2.32036 | 2.34786 | 2.35607 | 2.35500 | 2.35161 |
| H2 | ON − known | 0.01536 | 0.30536 | 0.56643 | 0.68250 | -0.43107 |
| H2 | ON − matched | 0.05536 | 0.31536 | — | 0.57250 | -0.34107 |
| H2 | 1M − known | 0.41232 | 0.53482 | 0.61101 | 0.64613 | 0.81881 |
| H2 | 1M − matched | 0.45232 | 0.54482 | — | 0.53613 | 0.90881 |
| H2 | 3M − known | 0.74036 | 0.78786 | 0.81607 | 0.81500 | 0.72161 |
| H2 | 3M − matched | 0.78036 | 0.79786 | — | 0.70500 | 0.81161 |
| H2 | USDHKD | 7.82858 | 7.82697 | 7.82681 | 7.82878 | 7.82882 |
| H3 | ON | 2.74357 | 4.56226 | 2.02452 | 1.97155 | 1.90071 |
| H3 | 1M | 2.70750 | 2.66613 | 2.26768 | 2.14214 | 2.08786 |
| H3 | 3M | 2.43304 | 2.42786 | 2.40875 | 2.37393 | 2.33161 |
| H3 | ON − known | 1.22357 | 3.03226 | 0.48452 | 0.42155 | 0.35071 |
| H3 | ON − matched | 1.20357 | 3.01226 | 0.48452 | 0.42155 | 0.35071 |
| H3 | 1M − known | 1.18750 | 1.13613 | 0.72768 | 0.59214 | 0.53786 |
| H3 | 1M − matched | 1.16750 | 1.11613 | 0.72768 | 0.59214 | 0.53786 |
| H3 | 3M − known | 0.91304 | 0.89786 | 0.86875 | 0.82393 | 0.78161 |
| H3 | 3M − matched | 0.89304 | 0.87786 | 0.86875 | 0.82393 | 0.78161 |
| H3 | USDHKD | 7.78752 | 7.79093 | 7.78845 | 7.77818 | 7.77519 |
| H4 | ON | 4.23512 | 4.10143 | 4.14333 | 3.98833 | 2.97488 |
| H4 | 1M | 3.87726 | 3.94964 | 4.06625 | 4.05833 | 3.93827 |
| H4 | 3M | 3.90929 | 3.95762 | 4.02583 | 4.00000 | 4.01250 |
| H4 | ON − known | -0.09488 | -0.22857 | -0.18667 | -0.38167 | -1.36512 |
| H4 | ON − matched | — | -0.26857 | -0.20667 | -0.34167 | -1.35512 |
| H4 | 1M − known | -0.45274 | -0.38036 | -0.26375 | -0.31167 | -0.40173 |
| H4 | 1M − matched | — | -0.42036 | -0.28375 | -0.27167 | -0.39173 |
| H4 | 3M − known | -0.42071 | -0.37238 | -0.30417 | -0.37000 | -0.32750 |
| H4 | 3M − matched | — | -0.41238 | -0.32417 | -0.33000 | -0.31750 |
| H4 | USDHKD | 7.78025 | 7.77486 | 7.77746 | 7.77624 | 7.77378 |
| H5 | ON | 3.10952 | 2.53393 | 2.50024 | 2.34119 | 2.35191 |
| H5 | 1M | 2.59452 | 2.63863 | 2.67714 | 2.66327 | 2.68000 |
| H5 | 3M | 3.15691 | 3.20030 | 3.21107 | 3.22929 | 3.31256 |
| H5 | ON − known | -0.77048 | -1.34607 | -1.38976 | -1.55881 | -1.56809 |
| H5 | ON − matched | — | -1.36607 | -1.39976 | -1.58881 | -1.55809 |
| H5 | 1M − known | -1.28548 | -1.24137 | -1.21286 | -1.23673 | -1.24000 |
| H5 | 1M − matched | — | -1.26137 | -1.22286 | -1.26673 | -1.23000 |
| H5 | 3M − known | -0.72309 | -0.67970 | -0.67893 | -0.67071 | -0.60744 |
| H5 | 3M − matched | — | -0.69970 | -0.68893 | -0.70071 | -0.59744 |
| H5 | USDHKD | 7.84440 | 7.84450 | 7.84520 | 7.84610 | 7.84220 |
| H6 | ON | — | 4.42571 | — | — | — |
| H6 | 1M | 4.05625 | 4.03000 | 3.97393 | — | — |
| H6 | 3M | — | — | — | — | — |
| H6 | ON − known | — | 0.23571 | — | — | — |
| H6 | ON − matched | — | 0.20571 | — | — | — |
| H6 | 1M − known | -0.11375 | -0.16000 | -0.24607 | — | — |
| H6 | 1M − matched | -0.16375 | -0.19000 | — | — | — |
| H6 | 3M − known | — | — | — | — | — |
| H6 | 3M − matched | — | — | — | — | — |
| H6 | USDHKD | 7.83760 | 7.83820 | 7.83690 | — | — |

### Changes by case

Prior fixing or NY 17 close to D0 and each subsequent fixing or close. Rate and spread changes in bp. USDHKD in pips. Columns at right restart at D0. **H3** crosses the turn. A slash separates prior → 31 Dec 2019 and 31 Dec → endpoint. The second leg starts on the D0 fixing or close. No historical outright one-year points were recovered.

| ID | Series | D0 | +1 | +2 | +5 not caused by the event | D0 → +1 | D0 → +2 | D0 → +5 not caused by the event |
|---|---|---|---|---|---|---|---|---|
| H1 | ON | +69.143 | -196.714 | -225.535 | -194.428 | -265.857 | -294.678 | -263.571 |
| H1 | 1M | -4.358 | -29.840 | -50.393 | -50.429 | -25.482 | -46.035 | -46.071 |
| H1 | 3M | +1.036 | -4.321 | -11.303 | -14.464 | -5.357 | -12.339 | -15.500 |
| H1 | ON − known | +70.143 | -228.714 | -254.535 | -219.428 | -298.857 | -324.678 | -289.571 |
| H1 | ON − matched | +60.143 | -200.714 | -229.535 | — | -260.857 | -289.678 | — |
| H1 | 1M − known | -3.358 | -61.840 | -79.393 | -75.429 | -58.482 | -76.035 | -72.071 |
| H1 | 1M − matched | -13.358 | -33.840 | -54.393 | — | -20.482 | -41.035 | — |
| H1 | 3M − known | +2.036 | -36.321 | -40.303 | -39.464 | -38.357 | -42.339 | -41.500 |
| H1 | 3M − matched | -7.964 | -8.321 | -15.303 | — | -0.357 | -7.339 | — |
| H1 | USDHKD | +126.900 | +113.300 | +175.200 | +191.200 | -13.600 | +48.300 | +64.300 |
| H2 | ON | +27.000 | +51.107 | +62.714 | -39.643 | +24.107 | +35.714 | -66.643 |
| H2 | 1M | +10.250 | +15.869 | +19.381 | +45.649 | +5.619 | +9.131 | +35.399 |
| H2 | 3M | +2.750 | +3.571 | +3.464 | +3.125 | +0.821 | +0.714 | +0.375 |
| H2 | ON − known | +29.000 | +55.107 | +66.714 | -44.643 | +26.107 | +37.714 | -73.643 |
| H2 | ON − matched | +26.000 | — | — | — | — | — | — |
| H2 | 1M − known | +12.250 | +19.869 | +23.381 | +40.649 | +7.619 | +11.131 | +28.399 |
| H2 | 1M − matched | +9.250 | — | — | — | — | — | — |
| H2 | 3M − known | +4.750 | +7.571 | +7.464 | -1.875 | +2.821 | +2.714 | -6.625 |
| H2 | 3M − matched | +1.750 | — | — | — | — | — | — |
| H2 | USDHKD | -16.100 | -17.700 | +2.000 | +2.400 | -1.600 | +18.100 | +18.500 |
| H3 | ON | +181.869 | +181.869 / -253.774 | +181.869 / -259.071 | +181.869 / -266.155 | -253.774 | -259.071 | -266.155 |
| H3 | 1M | -4.137 | -4.137 / -39.845 | -4.137 / -52.399 | -4.137 / -57.827 | -39.845 | -52.399 | -57.827 |
| H3 | 3M | -0.518 | -0.518 / -1.911 | -0.518 / -5.393 | -0.518 / -9.625 | -1.911 | -5.393 | -9.625 |
| H3 | ON − known | +180.869 | +180.869 / -254.774 | +180.869 / -261.071 | +180.869 / -268.155 | -254.774 | -261.071 | -268.155 |
| H3 | ON − matched | +180.869 | +180.869 / -252.774 | +180.869 / -259.071 | +180.869 / -266.155 | -252.774 | -259.071 | -266.155 |
| H3 | 1M − known | -5.137 | -5.137 / -40.845 | -5.137 / -54.399 | -5.137 / -59.827 | -40.845 | -54.399 | -59.827 |
| H3 | 1M − matched | -5.137 | -5.137 / -38.845 | -5.137 / -52.399 | -5.137 / -57.827 | -38.845 | -52.399 | -57.827 |
| H3 | 3M − known | -1.518 | -1.518 / -2.911 | -1.518 / -7.393 | -1.518 / -11.625 | -2.911 | -7.393 | -11.625 |
| H3 | 3M − matched | -1.518 | -1.518 / -0.911 | -1.518 / -5.393 | -1.518 / -9.625 | -0.911 | -5.393 | -9.625 |
| H3 | USDHKD | +34.100 | +34.100 / -24.800 | +34.100 / -127.500 | +34.100 / -157.400 | -24.800 | -127.500 | -157.400 |
| H4 | ON | -13.369 | -9.179 | -24.679 | -126.024 | +4.190 | -11.310 | -112.655 |
| H4 | 1M | +7.238 | +18.899 | +18.107 | +6.101 | +11.661 | +10.869 | -1.137 |
| H4 | 3M | +4.833 | +11.654 | +9.071 | +10.321 | +6.821 | +4.238 | +5.488 |
| H4 | ON − known | -13.369 | -9.179 | -28.679 | -127.024 | +4.190 | -15.310 | -113.655 |
| H4 | ON − matched | — | — | — | — | +6.190 | -7.310 | -108.655 |
| H4 | 1M − known | +7.238 | +18.899 | +14.107 | +5.101 | +11.661 | +6.869 | -2.137 |
| H4 | 1M − matched | — | — | — | — | +13.661 | +14.869 | +2.863 |
| H4 | 3M − known | +4.833 | +11.654 | +5.071 | +9.321 | +6.821 | +0.238 | +4.488 |
| H4 | 3M − matched | — | — | — | — | +8.821 | +8.238 | +9.488 |
| H4 | USDHKD | -53.900 | -27.900 | -40.100 | -64.700 | +26.000 | +13.800 | -10.800 |
| H5 | ON | -57.559 | -60.928 | -76.833 | -75.761 | -3.369 | -19.274 | -18.202 |
| H5 | 1M | +4.411 | +8.262 | +6.875 | +8.548 | +3.851 | +2.464 | +4.137 |
| H5 | 3M | +4.339 | +5.416 | +7.238 | +15.565 | +1.077 | +2.899 | +11.226 |
| H5 | ON − known | -57.559 | -61.928 | -78.833 | -79.761 | -4.369 | -21.274 | -22.202 |
| H5 | ON − matched | — | — | — | — | -3.369 | -22.274 | -19.202 |
| H5 | 1M − known | +4.411 | +7.262 | +4.875 | +4.548 | +2.851 | +0.464 | +0.137 |
| H5 | 1M − matched | — | — | — | — | +3.851 | -0.536 | +3.137 |
| H5 | 3M − known | +4.339 | +4.416 | +5.238 | +11.565 | +0.077 | +0.899 | +7.226 |
| H5 | 3M − matched | — | — | — | — | +1.077 | -0.101 | +10.226 |
| H5 | USDHKD | +1.001 | +8.001 | +16.999 | -22.001 | +7.000 | +15.998 | -23.003 |
| H6 | ON | — | — | — | — | — | — | — |
| H6 | 1M | -2.625 | -8.232 | — | — | -5.607 | — | — |
| H6 | 3M | — | — | — | — | — | — | — |
| H6 | ON − known | — | — | — | — | — | — | — |
| H6 | ON − matched | — | — | — | — | — | — | — |
| H6 | 1M − known | -4.625 | -13.232 | — | — | -8.607 | — | — |
| H6 | 1M − matched | -2.625 | — | — | — | — | — | — |
| H6 | 3M − known | — | — | — | — | — | — | — |
| H6 | 3M − matched | — | — | — | — | — | — | — |
| H6 | USDHKD | +5.999 | -7.000 | — | — | -12.999 | — | — |

### Direction versus all days

Five past draw dates H1–H5. Starts at the prior fixing or close. Windows end at D0, +1, +2 or +5 on that series. Up means strictly positive. Each median and count is alongside all eligible dates for that window. All changes in bp or FX pips. Tail is the simple one-sided binomial probability in the direction observed. [Underlying dates and exclusions](t12_stats.csv) also include the 28 December case where available, and D0 starts.

| Series | End | Up | All up | Median | All median | Tail |
|---|---|---|---|---|---|---|
| ON | D0 | 3/5 | 2199/5392 | +27.000 | 0 | 33.1% |
| ON | +1 | 1/5 | 2267/5388 | -60.928 | 0 | 30.2% |
| ON | +2 | 1/5 | 2324/5384 | -76.833 | 0 | 28.5% |
| ON | +5 not caused by the event | 0/5 | 2354/5372 | -84.286 | 0 | 5.6% |
| 1M | D0 | 3/5 | 2372/5412 | +4.411 | 0 | 38.5% |
| 1M | +1 | 3/5 | 2459/5408 | +8.262 | 0 | 41.6% |
| 1M | +2 | 3/5 | 2463/5404 | +6.875 | 0 | 41.8% |
| 1M | +5 not caused by the event | 3/5 | 2502/5392 | +6.101 | 0 | 43.3% |
| 3M | D0 | 4/5 | 2429/5392 | +2.750 | 0 | 13.2% |
| 3M | +1 | 3/5 | 2475/5388 | +3.571 | 0 | 42.4% |
| 3M | +2 | 3/5 | 2505/5384 | +3.464 | 0 | 43.5% |
| 3M | +5 not caused by the event | 3/5 | 2527/5372 | +3.125 | 0 | 44.5% |
| ON − known | D0 | 3/5 | 1053/2124 | +29.000 | 0 | 49.2% |
| ON − known | +1 | 1/5 | 1042/2120 | -61.928 | -0.032 | 19.8% |
| ON − known | +2 | 1/5 | 1053/2116 | -78.833 | -0.007 | 19.0% |
| ON − known | +5 not caused by the event | 0/5 | 1039/2104 | -87.286 | -0.030 | 3.3% |
| ON − matched | D0 | 3/3 | 966/1979 | +60.143 | -0.036 | 11.6% |
| ON − matched | +1 | 0/2 | 906/1902 | -136.310 | -0.128 | 27.4% |
| ON − matched | +2 | 0/2 | 897/1826 | -153.869 | -0.071 | 25.9% |
| ON − matched | +5 not caused by the event | 0/1 | 770/1600 | -85.286 | -0.104 | 51.9% |
| 1M − known | D0 | 3/5 | 1031/2144 | +4.411 | -0.042 | 46.4% |
| 1M − known | +1 | 3/5 | 1045/2140 | +7.262 | -0.036 | 47.8% |
| 1M − known | +2 | 3/5 | 1042/2136 | +4.875 | -0.071 | 47.7% |
| 1M − known | +5 not caused by the event | 3/5 | 1052/2124 | +4.548 | -0.071 | 49.1% |
| 1M − matched | D0 | 1/3 | 954/1998 | -5.137 | -0.053 | 53.4% |
| 1M − matched | +1 | 0/2 | 919/1921 | -38.911 | -0.095 | 27.2% |
| 1M − matched | +2 | 0/2 | 871/1844 | -55.965 | -0.167 | 27.8% |
| 1M − matched | +5 not caused by the event | 0/1 | 744/1615 | -62.964 | -0.756 | 53.9% |
| 3M − known | D0 | 4/5 | 1086/2124 | +4.339 | +0.038 | 20.2% |
| 3M − known | +1 | 3/5 | 1058/2120 | +4.416 | 0 | 49.8% |
| 3M − known | +2 | 3/5 | 1064/2116 | +5.071 | +0.036 | 50.5% |
| 3M − known | +5 not caused by the event | 2/5 | 1050/2104 | -1.875 | 0 | 50.2% |
| 3M − matched | D0 | 1/3 | 992/1979 | -1.518 | +0.010 | 49.8% |
| 3M − matched | +1 | 0/2 | 949/1902 | -5.375 | 0 | 25.1% |
| 3M − matched | +2 | 0/2 | 883/1826 | -11.107 | -0.071 | 26.7% |
| 3M − matched | +5 not caused by the event | 0/1 | 783/1600 | -11.143 | -0.071 | 51.1% |
| USDHKD | D0 | 3/5 | 2940/5699 | +1.001 | +0.400 | 53.0% |
| USDHKD | +1 | 3/5 | 2986/5695 | +8.001 | +0.700 | 54.6% |
| USDHKD | +2 | 3/5 | 2992/5691 | +2.000 | +0.800 | 54.8% |
| USDHKD | +5 not caused by the event | 2/5 | 2953/5681 | -22.001 | +0.900 | 46.3% |

### Did both next marks extend the D0 move?

A nonflat move from the prior mark to D0 sets the sign. Both +1 and +2 must finish strictly farther from the prior mark than D0 with the same sign. Those two marks need not be monotone. D0 morning HIBOR already reflects conditions before the draw. All-day denominators require nonflat D0 and a complete path.

| Series | Group | Extended | All | Tail | Dates |
|---|---|---|---|---|---|
| ON | past only | 2/5 | 1692/4597 | 60.57% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 1M | past only | 5/5 | 2301/4856 | 2.39% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 1M | daily file only | 4/4 | 2301/4856 | 5.04% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 |
| 1M | quarter end | 2/2 | 45/81 | 30.86% | 2018-09-28 2019-12-31 |
| 1M | other than quarter end | 3/3 | 2256/4775 | 10.55% | 2019-11-27 2025-02-18 2026-11-12 |
| 1M | D0 up | 3/3 | 1110/2368 | 10.30% | 2019-11-27 2025-02-18 2026-11-12 |
| 1M | D0 down | 2/2 | 1191/2488 | 22.92% | 2018-09-28 2019-12-31 |
| 1M | ma50 above | 3/3 | 1218/2484 | 11.79% | 2018-09-28 2019-11-27 2019-12-31 |
| 1M | ma50 below | 2/2 | 1037/2295 | 20.42% | 2025-02-18 2026-11-12 |
| 3M | past only | 4/5 | 2245/4782 | 15.17% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| ON − known | past only | 2/5 | 845/2096 | 67.71% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| ON − matched | past only | 0/2 | 728/1813 | 35.81% | 2018-09-28 2019-12-31 |
| 1M − known | past only | 5/5 | 1120/2111 | 4.20% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 1M − matched | past only | 2/2 | 947/1825 | 26.93% | 2018-09-28 2019-12-31 |
| 3M − known | past only | 4/5 | 1080/2078 | 21.31% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 3M − matched | past only | 2/2 | 893/1792 | 24.83% | 2018-09-28 2019-12-31 |
| USDHKD | past only | 1/5 | 1994/5621 | 41.93% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |

### Cumulative sign and daily increments

Same five prior observations, same all-day basis. Cumulative means both changes from D−1 to +1 and +2 have the D−1 → D0 sign. Beyond D0 requires the signed move to be greater at +1 and +2 than at D0. Daily means **both** individual increments D0 → +1 and +1 → +2 match the D−1 → D0 sign. Strict inequalities throughout.

| Series | Definition | Matches | All | Tail | Dates |
|---|---|---|---|---|---|
| ON | beyond D0 | 2/5 | 1692/4597 | 60.57% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| ON | cumulative sign | 3/5 | 2910/4597 | 60.37% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| ON | daily sign | 2/5 | 1111/4597 | 34.96% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 1M | beyond D0 | 5/5 | 2301/4856 | 2.39% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 1M | cumulative sign | 5/5 | 3411/4856 | 17.10% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 1M | daily sign | 3/5 | 1721/4856 | 24.21% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 3M | beyond D0 | 4/5 | 2245/4782 | 15.17% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 3M | cumulative sign | 4/5 | 3354/4782 | 53.11% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 3M | daily sign | 2/5 | 1708/4782 | 58.53% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| ON − known | beyond D0 | 2/5 | 845/2096 | 67.71% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| ON − known | cumulative sign | 3/5 | 1337/2096 | 59.46% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| ON − known | daily sign | 2/5 | 597/2096 | 44.04% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| ON − matched | beyond D0 | 0/2 | 728/1813 | 35.81% | 2018-09-28 2019-12-31 |
| ON − matched | cumulative sign | 0/2 | 1165/1813 | 12.77% | 2018-09-28 2019-12-31 |
| ON − matched | daily sign | 0/2 | 498/1813 | 52.61% | 2018-09-28 2019-12-31 |
| 1M − known | beyond D0 | 5/5 | 1120/2111 | 4.20% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 1M − known | cumulative sign | 5/5 | 1527/2111 | 19.80% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 1M − known | daily sign | 3/5 | 891/2111 | 35.62% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 1M − matched | beyond D0 | 2/2 | 947/1825 | 26.93% | 2018-09-28 2019-12-31 |
| 1M − matched | cumulative sign | 2/2 | 1299/1825 | 50.66% | 2018-09-28 2019-12-31 |
| 1M − matched | daily sign | 2/2 | 730/1825 | 16.00% | 2018-09-28 2019-12-31 |
| 3M − known | beyond D0 | 4/5 | 1080/2078 | 21.31% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 3M − known | cumulative sign | 4/5 | 1494/2078 | 56.76% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 3M − known | daily sign | 2/5 | 838/2078 | 67.69% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| 3M − matched | beyond D0 | 2/2 | 893/1792 | 24.83% | 2018-09-28 2019-12-31 |
| 3M − matched | cumulative sign | 2/2 | 1248/1792 | 48.50% | 2018-09-28 2019-12-31 |
| 3M − matched | daily sign | 2/2 | 671/1792 | 14.02% | 2018-09-28 2019-12-31 |
| USDHKD | beyond D0 | 1/5 | 1994/5621 | 41.93% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| USDHKD | cumulative sign | 3/5 | 3509/5621 | 61.99% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |
| USDHKD | daily sign | 1/5 | 1273/5621 | 68.23% | 2018-09-28 2019-11-27 2019-12-31 2025-02-18 2026-11-12 |

## Operational comparisons

The date is the incident or report anchor, not necessarily the first failed payment. The two most comparable bank settlement cases are A1 and A6. A9 was a retail payment outage. System failures, access outages and articles with uncertain onset are listed separately in [the dated register](t12_analogues.csv).

| ID | Anchor | Institution | Type | Evidence or limit |
|---|---|---|---|---|
| A1 | 1985-11-21 | Bank of New York | bank settlement | Treasury clearance failure, USD22.6bn overnight discount loan |
| A2 | 2016-12-08 | BNY Mellon | report only | Payments technology incident, onset not resolved |
| A3 | 2018-08-30 | Australia | system | Power failure affected RBA payments |
| A4 | 2021-02-24 | Fedwire | system | US payment services interrupted, restored the same day |
| A5 | 2021-08-10 | ECB | report only | ECB payments interruption, onset not resolved |
| A6 | 2021-09-30 | Mizuho | bank settlement | 387 FX remittances delayed. JGB 2y substitutes for overnight. |
| A7 | 2021-11-24 | DBS | report only | Two-day technology outage. Report date only. |
| A8 | 2023-08-28 | OCBC | access | Morning interruption to multiple banking services |
| A9 | 2023-10-14 | DBS and Citi | retail payments | Data-centre cooling malfunction disrupted payments and ATMs on Saturday |
| A10 | 2023-11-10 | ICBC US | report only | Manual settlement during ransomware incident. Report date only. |
| A11 | 2024-07-18 | UK CHAPS | system | CHAPS restored after systems failure |
| A12 | 2026-07-06 | ECB T2 | system | Payment system resumed after brief interruption |
| A13 | 2026-12-28 | Standard Chartered SG | access | Online access problem, no identified wholesale delay |

### Changes and persistence

Each series starts from its previous observation and ends at the first session on or after the anchor, then +1 and +2. D0 can encompass pre-failure trading. A1 uses H.10 New York noon. All other FX use 17 New York. Rates use local effective dates, except the Japanese two-year close. Rates in bp and FX in pips. Last column says whether a nonzero D0 move kept the same sign and at least half its initial magnitude at **both** +1 and +2. A zero D0 counts as no.

| ID | Asset | Prior | D0 | +1 | +2 | Δ D0 | Δ +1 | Δ +2 | Held |
|---|---|---|---|---|---|---|---|---|---|
| A1 | FedFunds | 1985-11-20 | 1985-11-21 | 1985-11-22 | 1985-11-25 | -8.000 | -71.000 | -18.000 | yes |
| A1 | USDJPY_noon | 1985-11-20 | 1985-11-21 | 1985-11-22 | 1985-11-25 | -135.000 | -210.000 | -265.000 | yes |
| A2 | FedFunds | 2016-12-07 | 2016-12-08 | 2016-12-09 | 2016-12-12 | 0 | 0 | 0 | no |
| A2 | USDJPY | 2016-12-07 | 2016-12-08 | 2016-12-09 | 2016-12-12 | +27.000 | +156.000 | +126.400 | yes |
| A3 | AONIA | 2018-08-29 | 2018-08-30 | 2018-08-31 | 2018-09-03 | 0 | 0 | 0 | no |
| A3 | AUDUSD | 2018-08-29 | 2018-08-30 | 2018-08-31 | 2018-09-03 | -45.600 | -119.900 | -96.200 | yes |
| A4 | FedFunds | 2021-02-23 | 2021-02-24 | 2021-02-25 | 2021-02-26 | 0 | 0 | 0 | no |
| A4 | USDJPY | 2021-02-23 | 2021-02-24 | 2021-02-25 | 2021-02-26 | +63.400 | +96.300 | +131.700 | yes |
| A5 | ESTR | 2021-08-09 | 2021-08-10 | 2021-08-11 | 2021-08-12 | +0.100 | +0.100 | 0 | no |
| A5 | EURUSD | 2021-08-09 | 2021-08-10 | 2021-08-11 | 2021-08-12 | -15.200 | +3.700 | -6.100 | no |
| A6 | JGB2 | 2021-09-29 | 2021-09-30 | 2021-10-01 | 2021-10-04 | +1.000 | 0 | +0.500 | no |
| A6 | USDJPY | 2021-09-29 | 2021-09-30 | 2021-10-01 | 2021-10-04 | -69.000 | -92.100 | -104.400 | yes |
| A7 | SORA | 2021-11-23 | 2021-11-24 | 2021-11-25 | 2021-11-26 | +2.000 | -0.310 | -0.310 | no |
| A7 | USDSGD | 2021-11-23 | 2021-11-24 | 2021-11-25 | 2021-11-26 | +30.000 | +22.600 | +61.800 | yes |
| A8 | SORA | 2023-08-25 | 2023-08-28 | 2023-08-29 | 2023-08-30 | +6.160 | +18.360 | +7.710 | yes |
| A8 | USDSGD | 2023-08-25 | 2023-08-28 | 2023-08-29 | 2023-08-30 | +1.700 | -60.800 | -60.700 | no |
| A9 | SORA | 2023-10-13 | 2023-10-16 | 2023-10-17 | 2023-10-18 | -3.500 | +2.670 | -1.420 | no |
| A9 | USDSGD | 2023-10-13 | 2023-10-16 | 2023-10-17 | 2023-10-18 | -17.400 | -11.000 | +40.000 | no |
| A10 | FedFunds | 2023-11-09 | 2023-11-10 | 2023-11-13 | 2023-11-14 | 0 | 0 | 0 | no |
| A10 | USDJPY | 2023-11-09 | 2023-11-10 | 2023-11-13 | 2023-11-14 | +19.200 | +37.300 | -96.400 | no |
| A11 | SONIA | 2024-07-17 | 2024-07-18 | 2024-07-19 | 2024-07-22 | 0 | 0 | 0 | no |
| A11 | GBPUSD | 2024-07-17 | 2024-07-18 | 2024-07-19 | 2024-07-22 | -65.000 | -93.500 | -74.800 | yes |
| A12 | ESTR | 2026-07-03 | 2026-07-06 | 2026-07-07 | 2026-07-08 | -0.100 | -0.100 | -0.100 | yes |
| A12 | EURUSD | 2026-07-03 | 2026-07-06 | 2026-07-07 | 2026-07-08 | +3.200 | -26.200 | -21.400 | no |
| A13 | SORA | 2026-12-24 | 2026-12-28 | 2026-12-29 | — | -32.940 | — | — | — |
| A13 | USDSGD | 2026-12-24 | 2026-12-28 | 2026-12-29 | — | +13.601 | +23.501 | — | — |

### Market-specific comparison

Same prior-to-D0 change followed by retention at each of the next two closes, compared with all eligible days in the same instrument. Cases are heterogeneous and too few to interpret small differences. No attribution to a systems failure.

| Series | Retained | All | Tail | Eligible D0 |
|---|---|---|---|---|
| USDJPY | 3/4 | 2890/5691 | 32.4% | 2016-12-08 2021-02-24 2021-09-30 2023-11-10 |
| AUDUSD | 1/1 | 2307/4653 | 49.6% | 2018-08-30 |
| EURUSD | 0/2 | 2933/5691 | 23.5% | 2021-08-10 2026-07-06 |
| USDSGD | 1/3 | 2922/5691 | 48.0% | 2021-11-24 2023-08-28 2023-10-16 |
| GBPUSD | 1/1 | 2960/5691 | 52.0% | 2024-07-18 |
| USDJPY_noon | 1/1 | 5883/11233 | 52.4% | 1985-11-21 |
| FedFunds | 1/4 | 3365/11307 | 65.6% | 1985-11-21 2016-12-08 2021-02-24 2023-11-10 |
| SORA | 1/3 | 2718/5391 | 49.4% | 2021-11-24 2023-08-28 2023-10-16 |
| ESTR | 1/2 | 678/1852 | 59.8% | 2021-08-10 2026-07-06 |
| SONIA | 0/1 | 2258/5552 | 59.3% | 2024-07-18 |
| AONIA | 0/1 | 74/4044 | 98.2% | 2018-08-30 |
| JGB2 | 0/1 | 2446/5378 | 54.5% | 2021-09-30 |

## Nearest prior cases

C12 distances by series before the most recent event for that series. Return columns use the previous fixing or close to D0, +1 and +2, in bp or pips. H3 again shows two legs around 31 December. The last two columns do not enter the distance. See [target and number qualifying](t12_states.csv), [full rankings](t12_ranking.csv) and [all splits with n](t12_stats.csv).

| Target | Market | Rank | Distance | Prior case | Date | D0 | +1 | +2 |
|---|---|---|---|---|---|---|---|---|
| H6 | 1M | 1 | 0.94 | H1 | 2018-09-28 | -4.358 | -29.840 | -50.393 |
| H6 | 1M | 2 | 1.76 | H3 | 2019-12-31 | -4.137 | -4.137 / -39.845 | -4.137 / -52.399 |
| H6 | 1M | 3 | 1.95 | H2 | 2019-11-27 | +10.250 | +15.869 | +19.381 |
| H6 | 1M | 4 | 2.33 | H4 | 2025-02-18 | +7.238 | +18.899 | +18.107 |
| H6 | 1M | 5 | 2.37 | H5 | 2026-11-12 | +4.411 | +8.262 | +6.875 |
| H6 | 1M − known | 1 | 1.04 | H1 | 2018-09-28 | -3.358 | -61.840 | -79.393 |
| H6 | 1M − known | 2 | 1.66 | H2 | 2019-11-27 | +12.250 | +19.869 | +23.381 |
| H6 | 1M − known | 3 | 1.98 | H4 | 2025-02-18 | +7.238 | +18.899 | +14.107 |
| H6 | 1M − known | 4 | 2.09 | H3 | 2019-12-31 | -5.137 | -5.137 / -40.845 | -5.137 / -54.399 |
| H6 | 1M − known | 5 | 2.49 | H5 | 2026-11-12 | +4.411 | +7.262 | +4.875 |
| H6 | 1M − matched | 1 | 1.04 | H1 | 2018-09-28 | -13.358 | -33.840 | -54.393 |
| H6 | 1M − matched | 2 | 1.66 | H2 | 2019-11-27 | +9.250 | — | — |
| H6 | 1M − matched | 3 | 1.98 | H4 | 2025-02-18 | — | — | — |
| H6 | 1M − matched | 4 | 2.09 | H3 | 2019-12-31 | -5.137 | -5.137 / -38.845 | -5.137 / -52.399 |
| H6 | 1M − matched | 5 | 2.49 | H5 | 2026-11-12 | — | — | — |
| H6 | USDHKD | 1 | 1.05 | H4 | 2025-02-18 | -53.900 | -27.900 | -40.100 |
| H6 | USDHKD | 2 | 1.12 | H2 | 2019-11-27 | -16.100 | -17.700 | +2.000 |
| H6 | USDHKD | 3 | 1.19 | H5 | 2026-11-12 | +1.001 | +8.001 | +16.999 |
| H6 | USDHKD | 4 | 1.70 | H1 | 2018-09-28 | +126.900 | +113.300 | +175.200 |
| H6 | USDHKD | 5 | 1.77 | H3 | 2019-12-31 | +34.100 | +34.100 / -24.800 | +34.100 / -127.500 |
| A10 | USDJPY | 1 | 0.56 | A6 | 2021-09-30 | -69.000 | -92.100 | -104.400 |
| A10 | USDJPY | 2 | 1.47 | A2 | 2016-12-08 | +27.000 | +156.000 | +126.400 |
| A10 | USDJPY | 3 | 1.48 | A4 | 2021-02-24 | +63.400 | +96.300 | +131.700 |
| A13 | USDSGD | 1 | 2.03 | A8 | 2023-08-28 | +1.700 | -60.800 | -60.700 |
| A13 | USDSGD | 2 | 2.13 | A7 | 2021-11-24 | +30.000 | +22.600 | +61.800 |
| A13 | USDSGD | 3 | 2.79 | A9 | 2023-10-16 | -17.400 | -11.000 | +40.000 |
| A10 | FedFunds | 1 | 3.18 | A2 | 2016-12-08 | 0 | 0 | 0 |
| A10 | FedFunds | 2 | 3.95 | A4 | 2021-02-24 | 0 | 0 | 0 |
| A10 | FedFunds | 3 | 4.11 | A1 | 1985-11-21 | -8.000 | -71.000 | -18.000 |
| A13 | SORA | 1 | 7.81 | A8 | 2023-08-28 | +6.160 | +18.360 | +7.710 |
| A13 | SORA | 2 | 8.00 | A9 | 2023-10-16 | -3.500 | +2.670 | -1.420 |
| A13 | SORA | 3 | 8.56 | A7 | 2021-11-24 | +2.000 | -0.310 | -0.310 |
