# C02b · Paired comparisons

[Takeaways](results.md) · [Month by month](monthly.csv) · [CPI holdout](holdout.svg) · [All primary numbers](scores.csv) · [Timing and source tests](timing_sensitivity.csv)

Read each pair as **model / consensus**. MAE, RMSE and surprise are in percentage points, except claimant change in thousands. **Pre** is the number of selected pre-release quotes. DM is positive when C02 has lower squared error. All p-values are two-sided. Exact is the percentage matching the print to one decimal.

Direction uses an absolute unrounded gap ≥ 0.05. The two larger cutoffs below are also inclusive. A flat print relative to consensus counts as a miss. Mean surprise is signed actual minus consensus. A dash means undefined. Every n counts matched reference months.

The exclusion removes May 2020 through December 2021. April 2020 stays in both samples. That month claimant change printed +856.5k versus +675.0k expected. The two holdout windows coincide and appear separately in the CSV.

## Holdout by snapshot time

CPI only has pre-release quotes for part of the period. The same-lead rows match the December forecast horizon, 16:06 UTC two calendar days before CPI and one before labour. The latest quotes can be minutes from release. The full historical archive comparison uses the same backfile priorities for all months. All five alternative panels appear in [timing_sensitivity.csv](timing_sensitivity.csv).

### Same lead as C02

| Target | n | Pre | MAE | RMSE | DM | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 27 | 27 | 0.143 / 0.093 | 0.186 / 0.123 | −1.81 | 0.081 | 18.5% / 37.0% | 5/17 (29.4%) |
| Core CPI | 27 | 27 | 0.154 / 0.100 | 0.209 / 0.120 | −1.58 | 0.127 | 29.6% / 22.2% | 8/20 (40.0%) |
| Services CPI | 1 | 1 | 0.162 / 0.200 | 0.162 / 0.200 | — | — | 0.0% / 0.0% | — |
| Regular pay 3m | 19 | 19 | 0.054 / 0.100 | 0.072 / 0.176 | 1.46 | 0.161 | 57.9% / 47.4% | 9/13 (69.2%) |
| LFS unemployment | 26 | 26 | 0.084 / 0.077 | 0.120 / 0.107 | −0.92 | 0.366 | 42.3% / 38.5% | 4/10 (40.0%) |
| Claimant change | 25 | 25 | 12.877 / 12.076 | 15.910 / 15.635 | −0.14 | 0.891 | 0.0% / 0.0% | 14/25 (56.0%) |

### Latest before release

| Target | n | Pre | MAE | RMSE | DM | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 27 | 27 | 0.143 / 0.096 | 0.186 / 0.131 | −1.69 | 0.103 | 18.5% / 37.0% | 5/17 (29.4%) |
| Core CPI | 27 | 27 | 0.154 / 0.104 | 0.209 / 0.125 | −1.57 | 0.128 | 29.6% / 22.2% | 8/21 (38.1%) |
| Services CPI | 1 | 1 | 0.162 / 0.100 | 0.162 / 0.100 | — | — | 0.0% / 0.0% | 0/1 (0.0%) |
| Regular pay 3m | 20 | 20 | 0.054 / 0.070 | 0.071 / 0.100 | 2.32 | 0.032 | 60.0% / 45.0% | 9/13 (69.2%) |
| LFS unemployment | 26 | 26 | 0.084 / 0.073 | 0.120 / 0.106 | −1.05 | 0.303 | 42.3% / 42.3% | 3/9 (33.3%) |
| Claimant change | 26 | 26 | 12.953 / 12.408 | 15.870 / 15.688 | −0.11 | 0.915 | 0.0% / 0.0% | 16/26 (61.5%) |

### Historical archives

| Target | n | Pre | MAE | RMSE | DM | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 34 | 0 | 0.139 / 0.103 | 0.179 / 0.132 | −1.87 | 0.070 | 20.6% / 29.4% | 7/19 (36.8%) |
| Core CPI | 34 | 0 | 0.151 / 0.100 | 0.208 / 0.126 | −1.90 | 0.066 | 32.4% / 26.5% | 9/25 (36.0%) |
| Services CPI | 31 | 0 | 0.213 / 0.155 | 0.304 / 0.205 | −1.36 | 0.184 | 12.9% / 9.7% | 8/27 (29.6%) |
| Regular pay 3m | 33 | 0 | 0.098 / 0.091 | 0.129 / 0.171 | 0.90 | 0.375 | 42.4% / 45.5% | 13/24 (54.2%) |
| LFS unemployment | 33 | 0 | 0.089 / 0.079 | 0.126 / 0.115 | −0.82 | 0.417 | 45.5% / 42.4% | 6/15 (40.0%) |
| Claimant change | 34 | 0 | 15.150 / 17.115 | 24.359 / 28.636 | 1.12 | 0.269 | 0.0% / 0.0% | 22/34 (64.7%) |

## Holdout · January 2024 onward

### All eligible months

| Target | n | Pre | MAE | RMSE | DM | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 34 | 27 | 0.139 / 0.097 | 0.179 / 0.127 | −1.89 | 0.067 | 20.6% / 32.4% | 6/19 (31.6%) |
| Core CPI | 34 | 27 | 0.151 / 0.106 | 0.208 / 0.128 | −1.87 | 0.070 | 32.4% / 20.6% | 11/28 (39.3%) |
| Services CPI | 31 | 1 | 0.213 / 0.155 | 0.304 / 0.205 | −1.36 | 0.184 | 12.9% / 9.7% | 8/27 (29.6%) |
| Regular pay 3m | 33 | 20 | 0.098 / 0.094 | 0.129 / 0.171 | 0.92 | 0.363 | 42.4% / 42.4% | 14/25 (56.0%) |
| LFS unemployment | 33 | 26 | 0.089 / 0.079 | 0.126 / 0.115 | −0.85 | 0.401 | 45.5% / 42.4% | 5/13 (38.5%) |
| Claimant change | 34 | 26 | 15.150 / 17.056 | 24.359 / 28.619 | 1.12 | 0.272 | 0.0% / 0.0% | 22/34 (64.7%) |

| Target | Gap ≥ | n | Hits / n | Flat | Mean surprise | Binomial p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 0.10 | 12 | 3/12 (25.0%) | 5 | −0.058 | 0.146 |
| Headline CPI | 0.20 | 1 | 0/1 (0.0%) | 0 | +0.200 | 1.000 |
| Core CPI | 0.10 | 16 | 8/16 (50.0%) | 2 | +0.031 | 1.000 |
| Core CPI | 0.20 | 2 | 0/2 (0.0%) | 1 | +0.100 | 0.500 |
| Services CPI | 0.10 | 17 | 5/17 (29.4%) | 1 | −0.029 | 0.143 |
| Services CPI | 0.20 | 6 | 2/6 (33.3%) | 0 | +0.050 | 0.688 |
| Regular pay 3m | 0.10 | 16 | 11/16 (68.8%) | 5 | +0.069 | 0.210 |
| Regular pay 3m | 0.20 | 5 | 3/5 (60.0%) | 2 | +0.220 | 1.000 |
| LFS unemployment | 0.10 | 2 | 0/2 (0.0%) | 1 | +0.100 | 0.500 |
| LFS unemployment | 0.20 | 0 | — | 0 | — | — |
| Claimant change | 0.10 | 34 | 22/34 (64.7%) | 0 | +3.109 | 0.121 |
| Claimant change | 0.20 | 34 | 22/34 (64.7%) | 0 | +3.109 | 0.121 |

### Excluding the pandemic window

| Target | n | Pre | MAE | RMSE | DM | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 34 | 27 | 0.139 / 0.097 | 0.179 / 0.127 | −1.89 | 0.067 | 20.6% / 32.4% | 6/19 (31.6%) |
| Core CPI | 34 | 27 | 0.151 / 0.106 | 0.208 / 0.128 | −1.87 | 0.070 | 32.4% / 20.6% | 11/28 (39.3%) |
| Services CPI | 31 | 1 | 0.213 / 0.155 | 0.304 / 0.205 | −1.36 | 0.184 | 12.9% / 9.7% | 8/27 (29.6%) |
| Regular pay 3m | 33 | 20 | 0.098 / 0.094 | 0.129 / 0.171 | 0.92 | 0.363 | 42.4% / 42.4% | 14/25 (56.0%) |
| LFS unemployment | 33 | 26 | 0.089 / 0.079 | 0.126 / 0.115 | −0.85 | 0.401 | 45.5% / 42.4% | 5/13 (38.5%) |
| Claimant change | 34 | 26 | 15.150 / 17.056 | 24.359 / 28.619 | 1.12 | 0.272 | 0.0% / 0.0% | 22/34 (64.7%) |

| Target | Gap ≥ | n | Hits / n | Flat | Mean surprise | Binomial p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 0.10 | 12 | 3/12 (25.0%) | 5 | −0.058 | 0.146 |
| Headline CPI | 0.20 | 1 | 0/1 (0.0%) | 0 | +0.200 | 1.000 |
| Core CPI | 0.10 | 16 | 8/16 (50.0%) | 2 | +0.031 | 1.000 |
| Core CPI | 0.20 | 2 | 0/2 (0.0%) | 1 | +0.100 | 0.500 |
| Services CPI | 0.10 | 17 | 5/17 (29.4%) | 1 | −0.029 | 0.143 |
| Services CPI | 0.20 | 6 | 2/6 (33.3%) | 0 | +0.050 | 0.688 |
| Regular pay 3m | 0.10 | 16 | 11/16 (68.8%) | 5 | +0.069 | 0.210 |
| Regular pay 3m | 0.20 | 5 | 3/5 (60.0%) | 2 | +0.220 | 1.000 |
| LFS unemployment | 0.10 | 2 | 0/2 (0.0%) | 1 | +0.100 | 0.500 |
| LFS unemployment | 0.20 | 0 | — | 0 | — | — |
| Claimant change | 0.10 | 34 | 22/34 (64.7%) | 0 | +3.109 | 0.121 |
| Claimant change | 0.20 | 34 | 22/34 (64.7%) | 0 | +3.109 | 0.121 |

## Development · 2012–23

### All eligible months

| Target | n | Pre | MAE | RMSE | DM | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 144 | 1 | 0.204 / 0.136 | 0.271 / 0.180 | −3.68 | <0.001 | 14.6% / 25.0% | 31/99 (31.3%) |
| Core CPI | 144 | 1 | 0.207 / 0.156 | 0.273 / 0.205 | −2.91 | 0.004 | 15.3% / 20.1% | 44/105 (41.9%) |
| Services CPI | 0 | 0 | — | — | — | — | — | — |
| Regular pay 3m | 129 | 0 | 0.124 / 0.123 | 0.176 / 0.160 | −0.73 | 0.467 | 31.8% / 24.8% | 66/107 (61.7%) |
| LFS unemployment | 144 | 2 | 0.078 / 0.080 | 0.104 / 0.128 | 0.85 | 0.397 | 43.1% / 41.0% | 23/43 (53.5%) |
| Claimant change | 144 | 2 | 23.428 / 19.655 | 84.066 / 39.902 | −1.00 | 0.319 | 0.7% / 0.0% | 85/143 (59.4%) |

| Target | Gap ≥ | n | Hits / n | Flat | Mean surprise | Binomial p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 0.10 | 69 | 26/69 (37.7%) | 18 | +0.014 | 0.053 |
| Headline CPI | 0.20 | 29 | 11/29 (37.9%) | 5 | +0.021 | 0.265 |
| Core CPI | 0.10 | 76 | 37/76 (48.7%) | 15 | −0.001 | 0.909 |
| Core CPI | 0.20 | 30 | 11/30 (36.7%) | 5 | −0.010 | 0.200 |
| Services CPI | 0.10 | 0 | — | 0 | — | — |
| Services CPI | 0.20 | 0 | — | 0 | — | — |
| Regular pay 3m | 0.10 | 76 | 54/76 (71.1%) | 11 | +0.054 | <0.001 |
| Regular pay 3m | 0.20 | 36 | 31/36 (86.1%) | 2 | +0.056 | <0.001 |
| LFS unemployment | 0.10 | 16 | 9/16 (56.3%) | 2 | −0.156 | 0.804 |
| LFS unemployment | 0.20 | 7 | 5/7 (71.4%) | 0 | −0.314 | 0.453 |
| Claimant change | 0.10 | 143 | 85/143 (59.4%) | 0 | −2.623 | 0.029 |
| Claimant change | 0.20 | 141 | 84/141 (59.6%) | 0 | −2.804 | 0.028 |

### Excluding the pandemic window

| Target | n | Pre | MAE | RMSE | DM | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 124 | 1 | 0.192 / 0.125 | 0.255 / 0.169 | −3.13 | 0.002 | 14.5% / 27.4% | 26/83 (31.3%) |
| Core CPI | 124 | 1 | 0.190 / 0.145 | 0.248 / 0.193 | −2.52 | 0.013 | 15.3% / 21.0% | 39/93 (41.9%) |
| Services CPI | 0 | 0 | — | — | — | — | — | — |
| Regular pay 3m | 109 | 0 | 0.114 / 0.117 | 0.159 / 0.148 | −0.46 | 0.647 | 33.0% / 23.9% | 58/91 (63.7%) |
| LFS unemployment | 124 | 2 | 0.077 / 0.077 | 0.100 / 0.126 | 0.88 | 0.381 | 41.9% / 41.9% | 14/28 (50.0%) |
| Claimant change | 124 | 2 | 17.203 / 12.988 | 76.872 / 25.800 | −0.99 | 0.325 | 0.8% / 0.0% | 69/123 (56.1%) |

| Target | Gap ≥ | n | Hits / n | Flat | Mean surprise | Binomial p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 0.10 | 58 | 21/58 (36.2%) | 17 | +0.014 | 0.048 |
| Headline CPI | 0.20 | 24 | 8/24 (33.3%) | 4 | +0.017 | 0.152 |
| Core CPI | 0.10 | 67 | 33/67 (49.3%) | 14 | −0.022 | 1.000 |
| Core CPI | 0.20 | 26 | 9/26 (34.6%) | 4 | −0.023 | 0.169 |
| Services CPI | 0.10 | 0 | — | 0 | — | — |
| Services CPI | 0.20 | 0 | — | 0 | — | — |
| Regular pay 3m | 0.10 | 63 | 46/63 (73.0%) | 9 | +0.025 | <0.001 |
| Regular pay 3m | 0.20 | 28 | 25/28 (89.3%) | 2 | +0.004 | <0.001 |
| LFS unemployment | 0.10 | 6 | 3/6 (50.0%) | 0 | −0.267 | 1.000 |
| LFS unemployment | 0.20 | 3 | 2/3 (66.7%) | 0 | −0.500 | 1.000 |
| Claimant change | 0.10 | 123 | 69/123 (56.1%) | 0 | −0.658 | 0.207 |
| Claimant change | 0.20 | 121 | 68/121 (56.2%) | 0 | −0.836 | 0.203 |

## Full · January 2012 onward

### All eligible months

| Target | n | Pre | MAE | RMSE | DM | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 178 | 28 | 0.192 / 0.129 | 0.256 / 0.171 | −3.91 | <0.001 | 15.7% / 26.4% | 37/118 (31.4%) |
| Core CPI | 178 | 28 | 0.196 / 0.146 | 0.262 / 0.193 | −3.34 | 0.001 | 18.5% / 20.2% | 55/133 (41.4%) |
| Services CPI | 31 | 1 | 0.213 / 0.155 | 0.304 / 0.205 | −1.36 | 0.184 | 12.9% / 9.7% | 8/27 (29.6%) |
| Regular pay 3m | 162 | 20 | 0.118 / 0.117 | 0.168 / 0.162 | −0.27 | 0.786 | 34.0% / 28.4% | 80/132 (60.6%) |
| LFS unemployment | 177 | 28 | 0.080 / 0.080 | 0.109 / 0.126 | 0.75 | 0.455 | 43.5% / 41.2% | 28/56 (50.0%) |
| Claimant change | 178 | 28 | 21.846 / 19.158 | 76.358 / 38.006 | −0.99 | 0.325 | 0.6% / 0.0% | 107/177 (60.5%) |

| Target | Gap ≥ | n | Hits / n | Flat | Mean surprise | Binomial p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 0.10 | 81 | 29/81 (35.8%) | 23 | +0.004 | 0.014 |
| Headline CPI | 0.20 | 30 | 11/30 (36.7%) | 5 | +0.027 | 0.200 |
| Core CPI | 0.10 | 92 | 45/92 (48.9%) | 17 | +0.004 | 0.917 |
| Core CPI | 0.20 | 32 | 11/32 (34.4%) | 6 | −0.003 | 0.110 |
| Services CPI | 0.10 | 17 | 5/17 (29.4%) | 1 | −0.029 | 0.143 |
| Services CPI | 0.20 | 6 | 2/6 (33.3%) | 0 | +0.050 | 0.688 |
| Regular pay 3m | 0.10 | 92 | 65/92 (70.7%) | 16 | +0.057 | <0.001 |
| Regular pay 3m | 0.20 | 41 | 34/41 (82.9%) | 4 | +0.076 | <0.001 |
| LFS unemployment | 0.10 | 18 | 9/18 (50.0%) | 3 | −0.128 | 1.000 |
| LFS unemployment | 0.20 | 7 | 5/7 (71.4%) | 0 | −0.314 | 0.453 |
| Claimant change | 0.10 | 177 | 107/177 (60.5%) | 0 | −1.522 | 0.007 |
| Claimant change | 0.20 | 175 | 106/175 (60.6%) | 0 | −1.655 | 0.006 |

### Excluding the pandemic window

| Target | n | Pre | MAE | RMSE | DM | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 158 | 28 | 0.181 / 0.119 | 0.241 / 0.161 | −3.41 | <0.001 | 15.8% / 28.5% | 32/102 (31.4%) |
| Core CPI | 158 | 28 | 0.182 / 0.137 | 0.240 / 0.181 | −3.05 | 0.003 | 19.0% / 20.9% | 50/121 (41.3%) |
| Services CPI | 31 | 1 | 0.213 / 0.155 | 0.304 / 0.205 | −1.36 | 0.184 | 12.9% / 9.7% | 8/27 (29.6%) |
| Regular pay 3m | 142 | 20 | 0.111 / 0.111 | 0.152 / 0.154 | 0.07 | 0.947 | 35.2% / 28.2% | 72/116 (62.1%) |
| LFS unemployment | 157 | 28 | 0.079 / 0.077 | 0.106 / 0.124 | 0.77 | 0.445 | 42.7% / 42.0% | 19/41 (46.3%) |
| Claimant change | 158 | 28 | 16.761 / 13.863 | 69.031 / 26.432 | −0.98 | 0.330 | 0.6% / 0.0% | 91/157 (58.0%) |

| Target | Gap ≥ | n | Hits / n | Flat | Mean surprise | Binomial p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 0.10 | 70 | 24/70 (34.3%) | 22 | +0.001 | 0.012 |
| Headline CPI | 0.20 | 25 | 8/25 (32.0%) | 4 | +0.024 | 0.108 |
| Core CPI | 0.10 | 83 | 41/83 (49.4%) | 16 | −0.012 | 1.000 |
| Core CPI | 0.20 | 28 | 9/28 (32.1%) | 5 | −0.014 | 0.087 |
| Services CPI | 0.10 | 17 | 5/17 (29.4%) | 1 | −0.029 | 0.143 |
| Services CPI | 0.20 | 6 | 2/6 (33.3%) | 0 | +0.050 | 0.688 |
| Regular pay 3m | 0.10 | 79 | 57/79 (72.2%) | 14 | +0.034 | <0.001 |
| Regular pay 3m | 0.20 | 33 | 28/33 (84.8%) | 4 | +0.036 | <0.001 |
| LFS unemployment | 0.10 | 8 | 3/8 (37.5%) | 1 | −0.175 | 0.727 |
| LFS unemployment | 0.20 | 3 | 2/3 (66.7%) | 0 | −0.500 | 1.000 |
| Claimant change | 0.10 | 157 | 91/157 (58.0%) | 0 | +0.158 | 0.055 |
| Claimant change | 0.20 | 155 | 90/155 (58.1%) | 0 | +0.029 | 0.054 |

## Claimant change at wider thresholds

The common numerical thresholds above are tiny for a series in thousands. The table below measures disagreement at 5k, 10k and 20k. See [claimant_thresholds.csv](claimant_thresholds.csv) for flat exclusions.

| Split | Window | Gap ≥ | n | Hits / n | Mean surprise (k) | Binomial p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dev | All | 5k | 66 | 40/66 (60.6%) | −6.48 | 0.109 |
| Dev | All | 10k | 36 | 24/36 (66.7%) | −7.78 | 0.065 |
| Dev | All | 20k | 16 | 13/16 (81.3%) | −20.73 | 0.021 |
| Dev | Ex pandemic | 5k | 51 | 28/51 (54.9%) | −2.54 | 0.576 |
| Dev | Ex pandemic | 10k | 22 | 13/22 (59.1%) | −1.47 | 0.523 |
| Dev | Ex pandemic | 20k | 5 | 4/5 (80.0%) | −6.14 | 0.375 |
| Holdout | All | 5k | 24 | 15/24 (62.5%) | +5.31 | 0.307 |
| Holdout | All | 10k | 7 | 4/7 (57.1%) | −5.93 | 1.000 |
| Holdout | All | 20k | 1 | 1/1 (100.0%) | −71.80 | 1.000 |
| Holdout | Ex pandemic | 5k | 24 | 15/24 (62.5%) | +5.31 | 0.307 |
| Holdout | Ex pandemic | 10k | 7 | 4/7 (57.1%) | −5.93 | 1.000 |
| Holdout | Ex pandemic | 20k | 1 | 1/1 (100.0%) | −71.80 | 1.000 |
| Full | All | 5k | 90 | 55/90 (61.1%) | −3.33 | 0.045 |
| Full | All | 10k | 43 | 28/43 (65.1%) | −7.48 | 0.066 |
| Full | All | 20k | 17 | 14/17 (82.4%) | −23.74 | 0.013 |
| Full | Ex pandemic | 5k | 75 | 43/75 (57.3%) | −0.03 | 0.248 |
| Full | Ex pandemic | 10k | 29 | 17/29 (58.6%) | −2.54 | 0.458 |
| Full | Ex pandemic | 20k | 6 | 5/6 (83.3%) | −17.08 | 0.219 |
