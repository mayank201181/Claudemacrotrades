# One month by market

[Conclusions](verdict.md) · [Training map](map.csv) · [Cost and margin grid](one_month.csv) · [Current state](snapshot.md)

Each cell reads **upper / lower** in market quotation. Rising yields are upper. The two sides can both touch. All hits use high and low prints over the next 21 sessions, scaled by RV21 or 60-session yield volatility. The one-sided reflection references are **31.73%** at 1× and **4.55%** at 2×. The model gives **50%** finishes beyond conditional on a touch and **2.00** touches per digital.

Use the same starts for the two directions. The date split uses the entry and the end of the window. Each n is a count of overlapping starts in a single market. A dash means no support. † includes clock proxies. SILVER is the future, XAGUSD the additional spot check. The [full grid](tests.csv) includes every horizon, scale, hit count, split, grade, probability and explanation.

## FX

### Through 2018

| Market | n | 1× hit % | 2× hit % | Finish given 1× hit % | 1× ratio | 2× ratio | ±1× DNT % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EURUSD | 4,139 | 33.5 / 31.1 | 6.7 / 7.6 | 53.5 / 50.6 | 1.87 / 1.98 | 2.61 / 2.08 | 37.4 |
| USDJPY | 4,040 | 31.5 / 33.2 | 8.1 / 9.2 | 55.7 / 46.4 | 1.79 / 2.16 | 1.70 / 2.26 | 38.0 |
| GBPUSD | 4,145 | 32.6 / 31.8 | 5.3 / 8.7 | 45.9 / 52.0 | 2.18 / 1.92 | 1.80 / 1.80 | 37.3 |
| USDCHF | 4,121 | 29.3 / 35.2 | 4.0 / 8.2 | 47.9 / 51.2 | 2.09 / 1.95 | 1.92 / 2.05 | 37.6 |
| AUDUSD | 3,935 | 33.4 / 31.8 | 4.7 / 8.7 | 51.8 / 50.5 | 1.93 / 1.98 | 1.89 / 2.01 | 36.9 |
| NZDUSD | 3,616 | 34.7 / 32.4 | 5.2 / 8.7 | 51.0 / 48.5 | 1.96 / 2.06 | 2.97 / 2.23 | 35.0 |
| USDCAD | 4,093 | 30.7 / 30.9 | 6.2 / 4.8 | 50.3 / 46.3 | 1.99 / 2.16 | 1.88 / 1.76 | 39.6 |
| USDSEK | 3,958 | 31.4 / 30.2 | 7.3 / 4.5 | 49.3 / 51.4 | 2.03 / 1.94 | 1.69 / 1.96 | 40.0 |
| USDNOK | 3,937 | 33.2 / 29.9 | 7.6 / 4.9 | 46.9 / 48.3 | 2.13 / 2.07 | 2.10 / 1.94 | 38.1 |
| USDCNH | 1,486 | 29.2 / 31.0 | 11.1 / 15.0 | 57.6 / 66.8 | 1.74 / 1.50 | 1.70 / 1.65 | 42.5 |
| USDKRW † | 1,713 | 25.7 / 26.8 | 3.6 / 5.7 | 42.7 / 38.6 | 2.34 / 2.59 | 2.07 / 3.23 | 49.3 |
| USDINR † | 3,351 | 33.2 / 27.0 | 9.5 / 7.7 | 49.7 / 51.8 | 2.01 / 1.93 | 1.79 / 1.78 | 41.3 |
| USDIDR † | 879 | 33.8 / 23.5 | 10.0 / 7.1 | 56.6 / 44.0 | 1.77 / 2.27 | 1.66 / 7.75 | 45.7 |
| USDTHB † | 2,486 | 22.9 / 26.5 | 6.2 / 7.0 | 50.2 / 45.3 | 1.99 / 2.21 | 1.93 / 1.78 | 53.7 |
| USDSGD | 3,582 | 31.8 / 34.1 | 7.8 / 8.8 | 46.9 / 55.9 | 2.13 / 1.79 | 2.33 / 2.33 | 37.0 |
| USDTWD † | 1,218 | 20.8 / 43.4 | 4.6 / 16.6 | 54.5 / 49.0 | 1.83 / 2.04 | 2.43 / 2.46 | 39.5 |
| USDMYR † | 1,993 | 21.4 / 29.6 | 2.6 / 7.7 | 48.0 / 42.1 | 2.08 / 2.38 | 3.06 / 1.80 | 50.8 |
| USDPHP † | 2,855 | 32.5 / 32.9 | 6.8 / 8.0 | 45.2 / 42.9 | 2.21 / 2.33 | 2.09 / 2.63 | 37.6 |
| USDBRL † | 1,424 | 40.5 / 20.4 | 14.5 / 1.0 | 54.9 / 36.6 | 1.82 / 2.74 | 1.92 / 7.00 | 41.0 |
| USDMXN | 2,771 | 36.5 / 26.8 | 11.5 / 3.6 | 47.9 / 48.5 | 2.09 / 2.06 | 1.99 / 2.30 | 38.8 |
| USDZAR | 3,483 | 40.1 / 26.0 | 12.1 / 2.7 | 49.6 / 39.6 | 2.02 / 2.53 | 2.58 / 3.17 | 36.2 |
| EURJPY | 4,032 | 30.7 / 34.4 | 6.6 / 10.6 | 53.0 / 45.7 | 1.89 / 2.19 | 1.66 / 2.41 | 38.0 |
| AUDJPY | 3,962 | 31.8 / 34.2 | 6.1 / 12.1 | 55.4 / 45.6 | 1.81 / 2.19 | 1.90 / 2.15 | 37.7 |
| EURCHF | 4,056 | 31.0 / 31.8 | 7.4 / 10.3 | 37.5 / 50.9 | 2.67 / 1.96 | 2.59 / 2.08 | 40.6 |
| EURGBP | 4,056 | 33.7 / 30.4 | 7.7 / 4.1 | 45.6 / 48.2 | 2.19 / 2.07 | 2.26 / 2.20 | 37.4 |
| EURNOK | 2,505 | 35.5 / 24.5 | 9.1 / 3.1 | 39.1 / 46.1 | 2.56 / 2.17 | 2.73 / 2.05 | 42.2 |
| EURSEK | 3,594 | 36.4 / 25.7 | 8.9 / 4.0 | 42.1 / 45.6 | 2.38 / 2.19 | 2.99 / 2.03 | 40.5 |

### 2019–26

| Market | n | 1× hit % | 2× hit % | Finish given 1× hit % | 1× ratio | 2× ratio | ±1× DNT % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EURUSD | 2,051 | 31.2 / 35.2 | 6.8 / 7.0 | 47.2 / 51.0 | 2.12 / 1.96 | 1.92 / 2.42 | 35.6 |
| USDJPY | 2,051 | 34.0 / 28.2 | 7.2 / 9.2 | 54.0 / 42.9 | 1.85 / 2.33 | 1.62 / 2.52 | 40.6 |
| GBPUSD | 2,051 | 31.7 / 34.0 | 4.2 / 8.9 | 44.8 / 51.7 | 2.23 / 1.93 | 5.06 / 1.83 | 36.8 |
| USDCHF | 2,051 | 30.9 / 33.1 | 5.0 / 9.2 | 45.3 / 53.6 | 2.21 / 1.87 | 1.98 / 2.21 | 38.3 |
| AUDUSD | 2,030 | 30.3 / 34.2 | 3.2 / 7.0 | 44.1 / 49.6 | 2.27 / 2.01 | 1.81 / 2.42 | 37.3 |
| NZDUSD | 2,030 | 30.7 / 36.7 | 3.6 / 8.0 | 46.2 / 53.6 | 2.16 / 1.86 | 2.03 / 1.88 | 34.4 |
| USDCAD | 2,051 | 34.9 / 29.0 | 8.2 / 5.2 | 51.6 / 52.7 | 1.94 / 1.90 | 2.35 / 1.93 | 37.5 |
| USDSEK | 2,051 | 39.1 / 30.7 | 8.8 / 5.9 | 47.8 / 51.6 | 2.09 / 1.94 | 2.59 / 2.11 | 33.4 |
| USDNOK | 2,030 | 36.8 / 30.7 | 8.4 / 5.6 | 48.5 / 51.3 | 2.06 / 1.95 | 1.55 / 2.22 | 34.9 |
| USDCNH | 2,051 | 26.4 / 35.5 | 8.8 / 7.7 | 54.6 / 48.9 | 1.83 / 2.04 | 1.71 / 2.23 | 40.3 |
| USDKRW † | 1,505 | 35.3 / 27.0 | 7.6 / 6.2 | 51.0 / 48.9 | 1.96 / 2.05 | 3.80 / 2.04 | 38.8 |
| USDINR † | 1,535 | 41.0 / 23.9 | 14.5 / 3.6 | 55.2 / 37.9 | 1.81 / 2.64 | 1.74 / 4.31 | 36.8 |
| USDIDR † | 975 | 19.7 / 30.7 | 2.7 / 6.6 | 44.8 / 33.8 | 2.23 / 2.96 | 2.36 / 2.56 | 50.6 |
| USDTHB † | 1,988 | 33.2 / 33.3 | 11.0 / 10.1 | 60.9 / 50.3 | 1.64 / 1.99 | 1.82 / 1.91 | 35.6 |
| USDSGD | 2,051 | 33.6 / 34.0 | 8.2 / 6.8 | 53.2 / 51.5 | 1.88 / 1.94 | 2.13 / 1.99 | 34.3 |
| USDTWD † | 1,307 | 29.1 / 25.7 | 5.6 / 7.8 | 42.6 / 49.1 | 2.35 / 2.04 | 2.21 / 1.79 | 47.1 |
| USDMYR † | 897 | 31.1 / 32.0 | 17.6 / 12.6 | 65.9 / 63.1 | 1.52 / 1.59 | 2.03 / 1.30 | 40.5 |
| USDPHP † | 1,371 | 31.8 / 28.9 | 10.9 / 5.2 | 55.0 / 30.8 | 1.82 / 3.25 | 1.97 / 3.94 | 43.1 |
| USDBRL † | 1,665 | 35.6 / 24.5 | 8.0 / 2.0 | 46.5 / 43.4 | 2.15 / 2.31 | 2.27 / 2.27 | 41.3 |
| USDMXN | 1,986 | 38.2 / 27.9 | 10.6 / 1.9 | 34.4 / 50.8 | 2.90 / 1.97 | 2.66 / 2.11 | 38.0 |
| USDZAR | 1,960 | 34.8 / 24.9 | 8.5 / 3.1 | 49.5 / 48.2 | 2.02 / 2.08 | 2.01 / 3.53 | 41.7 |
| EURJPY | 2,051 | 33.9 / 31.3 | 6.1 / 6.4 | 53.5 / 34.6 | 1.87 / 2.89 | 2.80 / 2.81 | 37.2 |
| AUDJPY | 2,030 | 33.2 / 32.5 | 7.1 / 9.5 | 51.1 / 39.9 | 1.96 / 2.51 | 2.01 / 2.34 | 36.9 |
| EURCHF | 2,051 | 27.7 / 37.1 | 6.3 / 7.2 | 44.3 / 48.8 | 2.26 / 2.05 | 2.74 / 2.04 | 37.7 |
| EURGBP | 2,051 | 31.7 / 26.6 | 8.5 / 4.6 | 38.9 / 49.8 | 2.57 / 2.01 | 2.95 / 2.76 | 44.3 |
| EURNOK | 2,030 | 35.3 / 30.9 | 10.1 / 4.7 | 48.0 / 47.6 | 2.08 / 2.10 | 1.94 / 1.90 | 37.0 |
| EURSEK | 2,051 | 38.3 / 27.8 | 9.0 / 7.1 | 48.9 / 51.5 | 2.05 / 1.94 | 2.10 / 2.16 | 34.8 |

### Separating direction from the two tails

**2× walls, full history with a valid drift estimate.** Points of probability. The three fitted components add to the predicted upper minus lower probability. The residual is observed less predicted. The last two columns compare the average of the two wall probabilities and the two-tailed terminal frequency with their respective drift-adjusted references. Each grade tests the residual direction only. Full fits include the carry proxy. An available constant and trend fit supplies the remaining non-FX observations.

| Market | Full fits / n | Observed | Constant | Carry | Trend | Residual | Mean tail hit gap | Terminal gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EURUSD | 6,078 / 6,078 | -0.7 | +2.1 | 0.0 | 0.0 | -2.8 B | +2.4 | +2.0 |
| USDJPY | 4,152 / 4,152 | -1.6 | -1.7 | +0.5 | +0.3 | -0.8 D | +4.1 | +4.4 |
| GBPUSD | 6,078 / 6,078 | -4.0 | +1.0 | +0.5 | +0.1 | -5.6 B | +2.2 | +2.8 |
| USDCHF | 6,054 / 6,054 | -4.2 | -3.4 | +0.5 | +0.1 | -1.4 B | +1.7 | +2.1 |
| AUDUSD | 5,796 / 5,796 | -4.3 | +3.1 | -0.4 | -0.4 | -6.5 B | +1.4 | +2.2 |
| NZDUSD | 5,308 / 5,308 | -4.6 | +7.4 | -3.5 | 0.0 | -8.6 B | +1.3 | +1.8 |
| USDCAD | 6,023 / 6,023 | +1.9 | -2.0 | -0.1 | 0.0 | +4.0 B | +1.2 | +1.6 |
| USDSEK | 5,980 / 5,980 | +2.9 | -2.1 | +0.2 | +0.2 | +4.6 B | +1.6 | +2.4 |
| USDNOK | 5,938 / 5,938 | +2.8 | -1.4 | +0.1 | -0.1 | +4.1 B | +1.8 | +2.5 |
| USDCNH | 3,224 / 3,224 | +1.4 | +3.7 | -3.4 | -0.3 | +1.4 C | +3.8 | +5.5 |
| USDKRW † | 3,072 / 3,072 | -0.2 | -1.1 | +0.6 | +0.1 | +0.1 D | +1.1 | -0.1 |
| USDINR † | 4,589 / 4,589 | +5.7 | -3.9 | +3.2 | +0.4 | +5.9 B | +3.5 | +5.1 |
| USDIDR † | 1,687 / 1,687 | -1.9 | -2.0 | +6.1 | -0.6 | -5.3 B | +0.9 | +1.4 |
| USDTHB † | 4,066 / 4,066 | 0.0 | -3.7 | -0.4 | -0.1 | +4.2 B | +3.6 | +6.4 |
| USDSGD | 5,234 / 5,234 | +1.0 | -4.1 | -1.1 | +0.4 | +5.8 C | +2.5 | +2.9 |
| USDTWD † | 2,199 / 2,199 | -7.2 | -6.5 | +1.2 | +0.4 | -2.2 D | +3.7 | +4.3 |
| USDMYR † | 2,690 / 2,690 | -1.7 | -8.1 | +5.0 | +0.3 | +1.2 D | +2.9 | +6.3 |
| USDPHP † | 3,971 / 3,971 | +1.7 | -7.1 | +3.9 | -0.2 | +5.0 B | +2.7 | +3.1 |
| USDBRL † | 2,791 / 2,791 | +8.9 | +3.2 | +0.4 | +0.5 | +4.9 B | +0.8 | -0.2 |
| USDMXN | 4,728 / 4,728 | +8.4 | +4.8 | -3.8 | +0.3 | +7.0 B | +2.3 | +1.5 |
| USDZAR | 5,358 / 5,358 | +7.9 | +5.1 | -2.6 | -0.2 | +5.6 B | +1.7 | +1.5 |
| EURJPY | 4,188 / 4,188 | -2.8 | +2.7 | -1.0 | -0.1 | -4.4 B | +3.3 | +3.7 |
| AUDJPY | 4,167 / 4,167 | -3.9 | +7.5 | -3.6 | 0.0 | -7.8 B | +3.6 | +4.5 |
| EURCHF | 5,980 / 5,980 | -2.5 | -18.5 | +16.6 | -0.7 | +0.1 D | +1.4 | +5.0 |
| EURGBP | 6,078 / 6,078 | +3.7 | +1.3 | 0.0 | 0.0 | +2.4 B | +1.5 | +0.3 |
| EURNOK | 4,506 / 4,506 | +5.8 | -1.0 | +0.3 | 0.0 | +6.5 B | +2.1 | +1.5 |
| EURSEK | 5,618 / 5,618 | +3.9 | +2.5 | 0.0 | -0.1 | +1.5 B | +1.9 | +1.2 |

## Rates

### Through 2018

| Market | n | 1× hit % | 2× hit % | Finish given 1× hit % | 1× ratio | 2× ratio | ±1× DNT % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| US10Y | 4,244 | 29.1 / 33.5 | 5.9 / 5.5 | 52.1 / 49.8 | 1.92 / 2.01 | 1.68 / 2.39 | — |
| US2Y | 1,399 | 43.6 / 22.2 | 11.6 / 4.9 | 60.7 / 32.2 | 1.65 / 3.11 | 2.35 / 4.53 | — |
| DE10Y | 89 | 14.6 / 28.1 | 0.0 / 3.4 | 46.2 / 36.0 | 2.17 / 2.78 | — / 1.50 | — |
| JP10Y | 0 | — / — | — / — | — / — | — / — | — / — | — |

### 2019–26

| Market | n | 1× hit % | 2× hit % | Finish given 1× hit % | 1× ratio | 2× ratio | ±1× DNT % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| US10Y | 1,713 | 29.1 / 28.0 | 5.9 / 5.9 | 55.2 / 52.1 | 1.81 / 1.92 | 1.68 / 1.80 | — |
| US2Y | 1,334 | 31.5 / 22.9 | 13.5 / 6.2 | 62.6 / 60.8 | 1.60 / 1.65 | 1.80 / 1.30 | — |
| DE10Y | 293 | 29.0 / 20.5 | 10.9 / 0.7 | 58.8 / 40.0 | 1.70 / 2.50 | 2.13 / — | — |
| JP10Y | 162 | 37.7 / 21.6 | 6.2 / 12.3 | 50.8 / 60.0 | 1.97 / 1.67 | 3.33 / 4.00 | — |

### Separating direction from the two tails

**2× walls, full history with a valid drift estimate.** Points of probability. The three fitted components add to the predicted upper minus lower probability. The residual is observed less predicted. The last two columns compare the average of the two wall probabilities and the two-tailed terminal frequency with their respective drift-adjusted references. Each grade tests the residual direction only. Full fits include the carry proxy. An available constant and trend fit supplies the remaining non-FX observations.

| Market | Full fits / n | Observed | Constant | Carry | Trend | Residual | Mean tail hit gap | Terminal gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| US10Y | 5,705 / 5,705 | +0.4 | -2.1 | +0.6 | 0.0 | +1.9 C | +0.8 | +1.5 |
| US2Y | 2,733 / 2,733 | +7.0 | -1.4 | +0.9 | +0.1 | +7.4 B | +4.3 | +4.1 |
| DE10Y | 382 / 382 | +7.1 | +1.1 | +2.5 | +0.1 | +3.4 D | -0.3 | -1.1 |
| JP10Y | 162 / 162 | -6.2 | +0.4 | -2.8 | -1.1 | -2.7 C | +4.4 | -1.5 |

## Equities

### Through 2018

| Market | n | 1× hit % | 2× hit % | Finish given 1× hit % | 1× ratio | 2× ratio | ±1× DNT % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SPX | 4,737 | 26.8 / 30.4 | 2.5 / 9.1 | 62.3 / 43.3 | 1.61 / 2.31 | 1.93 / 2.47 | — |
| NDX | 4,737 | 31.2 / 30.5 | 3.0 / 7.7 | 59.8 / 43.3 | 1.67 / 2.31 | 1.67 / 2.54 | — |
| SOX | 4,737 | 29.2 / 30.9 | 2.7 / 7.7 | 56.5 / 46.3 | 1.77 / 2.16 | 2.14 / 2.37 | — |
| N225 | 4,600 | 27.1 / 32.3 | 6.5 / 10.8 | 59.6 / 49.8 | 1.68 / 2.01 | 1.64 / 1.91 | — |
| KOSPI | 4,602 | 30.8 / 33.4 | 4.6 / 10.9 | 59.4 / 46.6 | 1.68 / 2.15 | 1.64 / 2.25 | — |
| TAIEX | 3,860 | 30.3 / 36.9 | 5.9 / 12.4 | 60.9 / 50.2 | 1.64 / 1.99 | 1.80 / 2.18 | — |
| HSI | 4,642 | 32.2 / 32.3 | 5.5 / 9.9 | 56.9 / 51.6 | 1.76 / 1.94 | 1.60 / 2.40 | — |
| HSCEI | 4,642 | 35.7 / 32.2 | 9.2 / 8.3 | 62.8 / 44.9 | 1.59 / 2.23 | 1.70 / 2.37 | — |

### 2019–26

| Market | n | 1× hit % | 2× hit % | Finish given 1× hit % | 1× ratio | 2× ratio | ±1× DNT % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SPX | 1,986 | 35.4 / 30.8 | 2.6 / 10.3 | 60.7 / 39.9 | 1.65 / 2.50 | 1.70 / 2.44 | — |
| NDX | 1,986 | 37.0 / 29.4 | 6.3 / 8.5 | 61.0 / 37.6 | 1.64 / 2.66 | 1.59 / 2.82 | — |
| SOX | 1,965 | 34.7 / 25.9 | 7.3 / 5.4 | 62.9 / 37.2 | 1.59 / 2.69 | 1.79 / 2.59 | — |
| N225 | 1,882 | 34.3 / 25.3 | 8.2 / 6.0 | 63.3 / 44.1 | 1.58 / 2.27 | 1.60 / 2.95 | — |
| KOSPI | 1,853 | 31.2 / 35.3 | 7.4 / 12.1 | 62.5 / 45.3 | 1.60 / 2.21 | 1.50 / 2.06 | — |
| TAIEX | 1,579 | 41.0 / 29.0 | 8.4 / 10.3 | 66.5 / 43.7 | 1.50 / 2.29 | 1.47 / 1.87 | — |
| HSI | 1,944 | 27.4 / 34.6 | 5.0 / 10.8 | 51.1 / 48.9 | 1.96 / 2.05 | 1.51 / 2.22 | — |
| HSCEI | 1,944 | 25.9 / 33.1 | 4.9 / 10.5 | 48.8 / 48.1 | 2.05 / 2.08 | 1.53 / 2.44 | — |

### Separating direction from the two tails

**2× walls, full history with a valid drift estimate.** Points of probability. The three fitted components add to the predicted upper minus lower probability. The residual is observed less predicted. The last two columns compare the average of the two wall probabilities and the two-tailed terminal frequency with their respective drift-adjusted references. Each grade tests the residual direction only. Full fits include the carry proxy. An available constant and trend fit supplies the remaining non-FX observations.

| Market | Full fits / n | Observed | Constant | Carry | Trend | Residual | Mean tail hit gap | Terminal gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SPX | 6,442 / 6,442 | -6.6 | +0.9 | -0.2 | -1.1 | -6.0 A | +0.8 | +1.3 |
| NDX | 6,442 / 6,442 | -3.4 | +3.7 | -2.0 | -1.0 | -4.1 C | +0.8 | +1.4 |
| SOX | 5,857 / 6,421 | -2.9 | +1.4 | -0.6 | -0.3 | -3.4 D | +0.6 | +0.9 |
| N225 | 4,012 / 6,172 | -1.7 | -2.3 | -0.3 | +1.0 | 0.0 D | +3.1 | +4.7 |
| KOSPI | 5,860 / 6,116 | -5.6 | +5.7 | -2.8 | +0.2 | -8.7 B | +3.4 | +4.8 |
| TAIEX | 4,230 / 4,424 | -3.7 | +0.2 | +0.3 | +0.7 | -4.9 C | +3.6 | +5.3 |
| HSI | 6,305 / 6,305 | -4.2 | +0.8 | -0.4 | +0.2 | -4.8 B | +3.0 | +3.8 |
| HSCEI | 4,955 / 6,305 | -1.1 | +2.5 | -0.5 | +0.8 | -4.0 C | +3.2 | +4.7 |

## Commodities

### Through 2018

| Market | n | 1× hit % | 2× hit % | Finish given 1× hit % | 1× ratio | 2× ratio | ±1× DNT % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BRENT | 729 | 43.1 / 25.5 | 12.5 / 8.0 | 66.2 / 54.3 | 1.51 / 1.84 | 1.82 / 1.41 | 32.6 |
| WTI | 4,416 | 34.6 / 32.3 | 5.5 / 8.8 | 53.8 / 57.7 | 1.86 / 1.73 | 2.53 / 2.13 | — |
| NATGAS | 4,055 | 30.0 / 31.5 | 9.2 / 4.3 | 50.9 / 57.7 | 1.97 / 1.73 | 1.93 / 1.60 | — |
| XAUUSD | 3,903 | 37.7 / 29.9 | 9.0 / 6.8 | 56.9 / 47.6 | 1.76 / 2.10 | 1.82 / 2.75 | 34.8 |
| SILVER | 381 | 28.3 / 26.5 | 6.0 / 3.7 | 64.8 / 53.5 | 1.54 / 1.87 | 2.09 / 2.00 | — |
| COPPER | 2,085 | 29.3 / 29.1 | 4.5 / 6.0 | 51.4 / 53.8 | 1.95 / 1.86 | 1.88 / 2.17 | — |
| XAGUSD | 2,244 | 34.8 / 35.4 | 8.9 / 10.1 | 49.5 / 47.9 | 2.02 / 2.09 | 1.65 / 2.10 | — |

### 2019–26

| Market | n | 1× hit % | 2× hit % | Finish given 1× hit % | 1× ratio | 2× ratio | ±1× DNT % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BRENT | 1,968 | 39.0 / 28.6 | 11.2 / 9.2 | 53.0 / 44.8 | 1.89 / 2.23 | 2.14 / 3.37 | 35.8 |
| WTI | 1,988 | 35.0 / 29.7 | 9.7 / 9.9 | 51.1 / 45.4 | 1.96 / 2.20 | 2.27 / 2.81 | — |
| NATGAS | 1,989 | 35.3 / 30.6 | 11.8 / 2.6 | 48.7 / 51.4 | 2.05 / 1.95 | 1.80 / 3.06 | — |
| XAUUSD | 2,040 | 40.2 / 24.5 | 16.3 / 7.7 | 62.0 / 43.4 | 1.61 / 2.30 | 1.76 / 5.10 | 38.6 |
| SILVER | 256 | 44.1 / 36.7 | 17.6 / 10.9 | 54.9 / 50.0 | 1.82 / 2.00 | 1.36 / 3.50 | — |
| COPPER | 1,238 | 31.7 / 23.3 | 11.8 / 5.9 | 56.4 / 48.8 | 1.77 / 2.05 | 2.39 / 1.82 | — |
| XAGUSD | 1,935 | 40.1 / 30.7 | 9.6 / 8.2 | 50.8 / 46.0 | 1.97 / 2.18 | 2.03 / 3.38 | — |

### Separating direction from the two tails

**2× walls, full history with a valid drift estimate.** Points of probability. The three fitted components add to the predicted upper minus lower probability. The residual is observed less predicted. The last two columns compare the average of the two wall probabilities and the two-tailed terminal frequency with their respective drift-adjusted references. Each grade tests the residual direction only. Full fits include the carry proxy. An available constant and trend fit supplies the remaining non-FX observations.

| Market | Full fits / n | Observed | Constant | Carry | Trend | Residual | Mean tail hit gap | Terminal gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BRENT | 331 / 2,504 | +1.7 | +0.3 | +0.1 | +1.2 | +0.1 D | +5.3 | +4.4 |
| WTI | 5,527 / 6,186 | -2.1 | +1.7 | -0.3 | -0.1 | -3.4 B | +3.4 | +2.7 |
| NATGAS | 5,229 / 5,872 | +6.0 | -0.2 | +0.2 | -0.1 | +6.1 A | +2.2 | +3.0 |
| XAUUSD | 5,662 / 5,662 | +4.9 | +2.5 | +2.8 | -0.5 | +0.2 D | +4.3 | +3.9 |
| SILVER | 25 / 637 | +4.1 | +2.9 | 0.0 | -0.5 | +1.7 D | +3.5 | +6.0 |
| COPPER | 0 / 3,148 | +1.3 | +1.9 | 0.0 | +0.2 | -0.8 D | +1.8 | +2.4 |
| XAGUSD | 3,869 / 3,869 | +0.5 | +1.4 | -0.6 | -0.1 | -0.3 D | +4.3 | +4.0 |

## Yield widths in basis points

Median entry width for one 21-session move. The MOVE proxy uses the US composite on every yield. Daily-fix and intraday panels each use their own complete observations. Their sampled and continuous model references differ. For exactly matched starts see [monitoring.csv.gz](monitoring.csv.gz).

| Yield | Scale | Grid | n | First entry | Last entry | bp | Model % | Hit % | Finish given hit % | Touch stress, pt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| US10Y | RV60 | Range | 5,957 | 2000-03-29 | 2026-11-24 | 23.45 | 31.7 | 29.1 / 31.9 | 53.0 / 50.3 | 0.58 |
| US10Y | RV60 | Daily | 6,668 | 2000-03-29 | 2026-11-24 | 23.59 | 26.3 | 26.0 / 26.2 | 61.5 / 59.7 | 0.58 |
| US10Y | MOVE | Range | 5,338 | 2002-11-14 | 2026-11-24 | 23.18 | 31.7 | 29.2 / 29.1 | 56.1 / 49.7 | 0.54 |
| US10Y | MOVE | Daily | 6,007 | 2002-11-14 | 2026-11-24 | 23.16 | 26.3 | 26.0 / 22.8 | 63.9 / 61.3 | 0.54 |
| US2Y | RV60 | Range | 2,733 | 2013-01-28 | 2024-04-30 | 13.92 | 31.7 | 37.7 / 22.6 | 61.5 / 46.4 | 5.58 |
| US2Y | RV60 | Daily | 6,484 | 2000-03-29 | 2026-11-24 | 19.66 | 26.3 | 26.2 / 21.4 | 67.1 / 63.2 | 4.36 |
| US2Y | MOVE | Range | 2,789 | 2012-10-26 | 2024-04-30 | 19.64 | 31.7 | 21.0 / 13.7 | 63.8 / 47.5 | 3.06 |
| US2Y | MOVE | Daily | 5,943 | 2002-11-14 | 2026-11-24 | 23.18 | 26.3 | 17.8 / 13.5 | 71.1 / 60.4 | 2.69 |
| DE10Y | RV60 | Range | 382 | 2013-08-26 | 2025-06-13 | 19.94 | 31.7 | 25.7 / 22.3 | 57.1 / 38.8 | 0.60 |
| DE10Y | RV60 | Daily | 6,348 | 2000-03-27 | 2026-11-24 | 16.98 | 26.3 | 26.1 / 30.0 | 66.3 / 63.2 | 0.80 |
| DE10Y | MOVE | Range | 502 | 2013-06-03 | 2025-06-13 | 28.28 | 31.7 | 19.9 / 13.9 | 51.0 / 57.1 | 0.45 |
| DE10Y | MOVE | Daily | 5,974 | 2002-11-14 | 2026-11-24 | 23.21 | 26.3 | 17.3 / 15.4 | 63.8 / 63.9 | 0.54 |
| JP10Y | RV60 | Range | 162 | 2024-02-01 | 2024-09-27 | 11.28 | 31.7 | 37.7 / 21.6 | 50.8 / 60.0 | 1.00 |
| JP10Y | RV60 | Daily | 6,265 | 2000-03-31 | 2026-11-25 | 9.50 | 26.3 | 24.7 / 22.4 | 63.7 / 64.0 | 1.70 |
| JP10Y | MOVE | Range | 222 | 2023-11-01 | 2024-09-27 | 30.74 | 31.7 | 0.0 / 8.6 | — / 5.3 | 0.40 |
| JP10Y | MOVE | Daily | 5,793 | 2002-11-14 | 2026-11-25 | 23.17 | 26.3 | 4.4 / 1.8 | 68.1 / 45.8 | 0.54 |

## FX departures fixed by the early sample

Three distinct horizon, distance and side combinations from [map.csv](map.csv), in descending order of absolute error through 2018. The later sample has no role in the order. Each line gives the sessions, barrier, single state, early → later gap in points and grade. RV21 applies unless a blend is specified. The annual blend averages **variances**. The CSV also contains n, date bounds, placebo and robustness checks for every selection. The last column is the eight-cell calibration screen for 10 and 21 sessions, 1× and 2× both ways.

| Pair | 1 | 2 | 3 | Fits early → later |
| --- | ---: | ---: | ---: | ---: |
| EURUSD | 63d ↓2× trend flat down · +13.3 → +1.1 B | 21d ↓1.5× edge lower · +11.7 → +8.1 B | 63d ↓1.5× trend flat down · +11.4 → +2.1 B | yes → yes |
| USDJPY | 21d ↑0.5× yearend yes · -13.7 → +5.0 D | 63d ↑1× vol high · -13.6 → -4.6 B | 63d ↑0.5× vol high · -11.5 → +6.7 D | yes → no |
| GBPUSD | 21d ↓1× yearend yes · +11.9 → -7.2 D | 63d ↑1× vol high · -11.8 → -5.1 B | 63d ↓1× carry zero negative · -11.7 → +1.8 D | yes → yes |
| USDCHF | 21d ↓1× edge upper · +15.8 → +30.9 B | 10d ↓1× edge upper · +15.0 → +23.7 A | 63d ↓0.5× yearend yes · +13.8 → +9.7 B | yes → yes |
| AUDUSD | 21d ↓2× edge upper · +10.6 → -1.0 D | 63d ↑1× blend · -10.0 → -8.7 B | 63d ↓2× vol low · +10.0 → +3.1 B | yes → yes |
| NZDUSD | 63d ↓1.5× yearend no · +9.6 → +1.1 B | 21d ↑1× vol low · +9.4 → +2.7 B | 63d ↓2× vol low · +9.2 → +2.7 B | yes → no |
| USDCAD | 63d ↑2× yearend yes · +15.5 → +7.5 B | 21d ↑2× edge upper · +14.9 → +7.4 B | 63d ↓1× carry positive · +14.4 → -2.5 D | yes → yes |
| USDSEK | 63d ↓0.5× vol high · -12.9 → -12.0 B | 21d ↑1.5× edge upper · +12.7 → +6.1 B | 21d ↓0.5× yearend yes · +10.4 → +4.3 B | yes → no |
| USDNOK | 10d ↑1× edge lower · +12.0 → +3.7 B | 63d ↓0.5× vol high · -11.3 → -6.4 B | 10d ↑1.5× edge lower · +11.1 → +3.7 B | yes → no |
| USDCNH | 21d ↓0.5× edge middle · -20.5 → -3.1 B | 63d ↑2× blend · +17.9 → +3.4 B | 21d ↓2× trend flat down · +17.9 → +3.1 B | no → no |
| USDKRW † | 63d ↓1× blend · -14.9 → -3.6 B | 21d ↓1× vol high · -13.6 → -8.9 B | 10d ↑0.5× vol high · -13.0 → -4.3 B | no → no |
| USDINR † | 63d ↓0.5× vol high · -19.6 → -30.2 A | 21d ↑1× yearend yes · -16.7 → +11.9 D | 21d ↓0.5× edge lower · -16.3 → -42.1 B | no → no |
| USDIDR † | 21d ↓0.5× trend flat down · -18.8 → -8.6 B | 10d ↑1× edge upper · +17.1 → +3.4 B | 10d ↑1.5× edge upper · +14.8 → +9.5 B | no → no |
| USDTHB † | 21d ↑0.5× vol high · -19.3 → -4.8 B | 10d ↑0.5× vol high · -15.6 → -4.0 B | 63d ↑0.5× trend flat down · -15.0 → -2.8 B | no → no |
| USDSGD | 63d ↓1× vol low · +14.3 → +5.8 B | 63d ↓1.5× edge lower · +13.5 → -12.2 D | 21d ↓2× yearend yes · +12.5 → +9.1 B | yes → yes |
| USDTWD † | 21d ↑0.5× blend · -27.4 → -16.4 B | 10d ↑0.5× blend · -25.9 → -9.9 B | 21d ↓1× vol low · +22.6 → -2.6 D | no → no |
| USDMYR † | 63d ↑0.5× blend · -24.4 → +7.3 D | 21d ↑0.5× blend · -18.3 → -11.2 B | 63d ↑1× trend flat down · -17.5 → +19.9 D | no → no |
| USDPHP † | 63d ↓1× vol high · -17.1 → -26.1 A | 63d ↓0.5× vol high · -15.4 → -12.5 B | 63d ↑1× edge middle · +14.3 → -5.8 D | yes → no |
| USDBRL † | 21d ↓1× blend · -19.9 → -11.1 B | 21d ↑1.5× trend up · +19.7 → +3.7 B | 10d ↓1× vol high · -18.1 → -10.6 B | no → no |
| USDMXN | 63d ↑1.5× vol low · +15.8 → +9.5 B | 63d ↑2× vol low · +14.5 → +9.1 B | 21d ↑1× edge upper · +13.5 → +6.9 B | no → no |
| USDZAR | 63d ↑1× vol low · +19.2 → +11.9 A | 63d ↑0.5× vol low · +18.9 → +12.4 A | 21d ↑1× vol low · +16.2 → +9.4 A | no → no |
| EURJPY | 21d ↓1.5× yearend yes · +17.3 → -3.8 D | 63d ↑2× yearend yes · +14.3 → -4.1 D | 63d ↑1× vol high · -13.6 → -3.9 B | no → yes |
| AUDJPY | 63d ↓2× vol low · +13.0 → +8.1 A | 63d ↓1.5× trend up · +12.9 → +2.1 B | 63d ↑1.5× vol low · +12.2 → +15.2 B | no → no |
| EURCHF | 21d ↓1.5× edge lower · +14.9 → +2.3 B | 21d ↓2× edge lower · +14.0 → -0.7 D | 63d ↓2× vol low · +13.7 → +9.9 A | no → no |
| EURGBP | 21d ↑1.5× yearend yes · +18.3 → -4.5 D | 63d ↓1× vol high · -14.3 → -13.1 B | 21d ↑2× yearend yes · +12.9 → -0.5 D | yes → no |
| EURNOK | 63d ↓1× vol high · -27.8 → -9.4 A | 63d ↓0.5× vol high · -21.5 → -1.2 B | 21d ↓1× vol high · -17.5 → -6.6 B | no → no |
| EURSEK | 10d ↑1.5× edge upper · +18.6 → -1.8 D | 21d ↓0.5× yearend yes · +18.3 → -9.3 D | 63d ↓1× vol high · -16.3 → -16.2 A | no → no |
