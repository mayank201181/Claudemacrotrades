# All pooled signals · one vote per entry date

Cells read **normal → flagged probability (%) · dates · grade**. The last columns give one-session lifts in percentage points. The [pooled CSV](tables/pooled.csv) adds split samples, class exclusions, calendar checks and failure reasons at each horizon.
Each normal uses the flagged markets’ own eligible histories. A positive point difference alone does not establish predictability. Signals overlap. The main adjustment covers 10,151 comparisons, including the [instrument-level tests](tests.csv). An em dash means no observed comparison.
A clears the 10% timing cut, both periods and matching. B clears two gates. C is descriptive. D reversed. The 250-day rows alter only the target. [Definitions and restrictions](frozen.md).
The own-only comparison below uses own or US news as its base. For a direct comparison, use [the two exclusive arms](tables/own_vs_us.csv). [Announcement-date clustering](tables/announcement_dates.csv) addresses news crossing different markets’ session boundaries.

## 1. Scheduled news

| Signal | 1 session | 3 sessions | 5 sessions | Through 2018 | 2019–26 | Matched | 1d q |
|---|---|---|---|---:|---:|---:|---:|
| US payrolls | 7.09 → 12.30 · 590 · A | 19.10 → 23.30 · 1,213 · A | 29.10 → 33.32 · 1,817 · A | +4.66 | +6.08 | +5.34 | 0.012 |
| US CPI | 7.10 → 9.45 · 526 · A | 19.11 → 20.47 · 1,090 · B | 29.17 → 30.43 · 1,681 · B | +1.34 | +3.96 | +2.41 | 0.012 |
| Fed | 7.04 → 12.14 · 433 · A | 19.03 → 25.06 · 871 · A | 29.05 → 34.47 · 1,305 · A | +4.50 | +6.39 | +5.01 | 0.012 |
| ECB | 7.08 → 11.16 · 254 · A | 19.15 → 23.88 · 529 · A | 29.23 → 33.14 · 789 · A | +3.74 | +4.77 | +4.20 | 0.012 |
| BoJ | 7.14 → 9.86 · 218 · A | 19.31 → 20.50 · 589 · B | 29.44 → 30.25 · 924 · C | +2.53 | +5.13 | +2.71 | 0.083 |
| BoE | 7.00 → 9.31 · 605 · A | 18.96 → 22.21 · 1,294 · A | 29.07 → 32.53 · 1,945 · A | +1.60 | +4.79 | +2.19 | 0.019 |
| RBA | 6.96 → 11.62 · 474 · A | 18.94 → 22.52 · 1,178 · A | 28.94 → 32.17 · 1,817 · A | +5.10 | +3.62 | +4.74 | 0.012 |
| China LPR | 7.03 → 7.89 · 108 · C | 18.82 → 17.24 · 322 · D | 28.63 → 27.00 · 534 · D | — | +0.85 | +0.61 | 0.775 |
| Domestic CPI | 7.12 → 8.75 · 587 · B | 18.85 → 20.38 · 1,326 · B | 28.66 → 29.89 · 1,870 · B | +1.73 | +1.59 | +2.80 | 0.368 |
| Domestic central bank | 6.88 → 11.34 · 1,631 · A | 18.54 → 21.43 · 3,595 · A | 28.40 → 30.20 · 4,832 · A | +4.60 | +4.15 | +4.47 | 0.012 |
| OPEC | 7.06 → 10.56 · 125 · C | 18.51 → 20.41 · 280 · C | 28.11 → 30.26 · 408 · C | -0.71 | +5.33 | +4.44 | 0.362 |
| EIA gas storage | 7.12 → 8.17 · 2,207 · B | 19.07 → 20.05 · 4,472 · B | 29.00 → 29.13 · 5,601 · C | +0.67 | +1.81 | -3.24 | 0.012 |
| Domestic news | 8.46 → 10.90 · 1,705 · C | 20.41 → 21.35 · 3,557 · C | 29.99 → 30.28 · 4,723 · C | +0.55 | +2.26 | +1.71 | 0.886 |
| US news | 7.11 → 10.77 · 1,483 · A | 19.12 → 22.01 · 2,802 · A | 29.15 → 31.65 · 3,864 · A | +2.97 | +4.84 | +4.03 | 0.012 |
| Own-only vs mixed base | 11.25 → 11.39 · 1,338 · C | 20.70 → 20.67 · 1,983 · D | 28.94 → 29.03 · 1,834 · C | +0.41 | -0.47 | -1.16 | 1.000 |

## 2. Flows and holidays

| Signal | 1 session | 3 sessions | 5 sessions | Through 2018 | 2019–26 | Matched | 1d q |
|---|---|---|---|---:|---:|---:|---:|
| Month end | 7.04 → 7.03 · 510 · D | 18.91 → 20.52 · 1,322 · B | 28.86 → 30.71 · 2,078 · A | -0.44 | +0.95 | +0.01 | 1.000 |
| Quarter end | 7.03 → 5.47 · 163 · D | 18.93 → 18.57 · 455 · D | 28.89 → 30.18 · 699 · B | -1.07 | -2.60 | -1.91 | 0.496 |
| US monthly expiry | 7.03 → 7.09 · 700 · C | 18.97 → 17.78 · 1,391 · D | 28.96 → 27.90 · 2,122 · D | +0.66 | -1.37 | -1.07 | 0.994 |
| US quarterly expiry | 7.01 → 7.64 · 232 · C | 18.96 → 19.50 · 455 · C | 28.98 → 30.64 · 681 · B | +0.76 | +0.33 | -0.35 | 0.816 |
| Futures roll | 6.56 → 6.22 · 1,004 · D | 17.93 → 17.12 · 2,716 · D | 27.65 → 26.79 · 3,942 · D | -0.52 | +0.18 | -0.28 | 0.916 |
| MSCI effective date | 7.11 → 6.91 · 102 · D | 19.01 → 22.42 · 281 · B | 28.93 → 29.85 · 465 · C | -0.85 | +0.71 | -0.27 | 0.996 |
| 10y refunding | 7.00 → 7.34 · 223 · B | 18.92 → 20.43 · 456 · B | 28.94 → 29.75 · 537 · B | +0.08 | +0.95 | +0.53 | 0.905 |
| 30y refunding | 7.00 → 9.54 · 186 · B | 18.91 → 20.32 · 382 · B | 28.93 → 29.61 · 525 · C | +0.64 | +5.74 | +2.05 | 0.108 |
| Post-holiday reopening | 6.98 → 12.06 · 2,170 · A | 18.86 → 23.29 · 4,330 · A | 28.79 → 32.52 · 5,642 · A | +4.82 | +5.64 | +5.39 | 0.012 |
| Japan Golden Week | 6.96 → 8.36 · 166 · B | 18.74 → 20.33 · 235 · B | 28.62 → 29.32 · 304 · C | +1.52 | +1.12 | +1.17 | 0.434 |
| China Golden Week | 6.96 → 9.10 · 175 · B | 18.93 → 21.61 · 243 · B | 28.95 → 31.98 · 304 · B | +0.46 | +5.90 | +2.30 | 0.182 |
| Lunar New Year | 7.03 → 10.41 · 210 · A | 19.07 → 22.93 · 290 · B | 29.05 → 31.01 · 342 · C | +1.86 | +6.85 | +3.51 | 0.050 |
| Year end | 7.03 → 5.17 · 54 · D | 18.93 → 20.14 · 155 · B | 28.90 → 33.58 · 209 · B | -2.30 | -0.59 | -2.27 | 0.720 |
| Local monthly expiry | 7.17 → 8.46 · 1,775 · B | 19.36 → 20.93 · 4,252 · A | 29.37 → 31.12 · 5,558 · A | +1.63 | +0.54 | +1.56 | 0.136 |
| Local quarterly expiry | 7.17 → 8.75 · 594 · B | 19.36 → 22.58 · 1,419 · A | 29.36 → 33.14 · 1,844 · A | +1.52 | +1.76 | +1.47 | 0.387 |
| Session before roll | 6.80 → 6.05 · 1,309 · D | 18.18 → 17.03 · 2,864 · D | 27.84 → 26.84 · 4,067 · D | -0.98 | -0.25 | -0.96 | 0.572 |

## 3. Quiet conditions

| Signal | 1 session | 3 sessions | 5 sessions | Through 2018 | 2019–26 | Matched | 1d q |
|---|---|---|---|---:|---:|---:|---:|
| Bottom-decile range | 7.05 → 10.01 · 5,617 · A | 19.04 → 25.93 · 5,606 · A | 29.10 → 38.06 · 5,594 · A | +2.82 | +3.20 | +2.33 | 0.012 |
| Bottom-decile range · 250d | 6.88 → 3.99 · 5,617 · D | 17.37 → 10.98 · 5,606 · D | 25.35 → 16.70 · 5,594 · D | -2.72 | -3.16 | +0.27 | 0.019 |
| Inside week | 6.96 → 6.09 · 1,611 · D | 18.84 → 18.34 · 1,587 · D | 28.77 → 28.99 · 1,563 · C | -0.82 | -1.02 | -0.92 | 0.402 |
| Inside week · 250d | 6.81 → 6.24 · 1,561 · D | 17.23 → 17.02 · 1,539 · D | 25.12 → 26.50 · 1,516 · B | -0.37 | -1.01 | -0.86 | 0.711 |
| One-year RV low | 7.03 → 15.37 · 2,742 · A | 18.99 → 37.64 · 2,728 · A | 29.03 → 53.58 · 2,716 · A | +8.75 | +7.41 | +6.72 | 0.012 |
| One-year RV low · 250d | 6.84 → 2.69 · 2,742 · D | 17.31 → 7.24 · 2,728 · D | 25.28 → 11.33 · 2,716 · D | -4.12 | -4.22 | -0.12 | 0.012 |

## 4. Already volatile

| Signal | 1 session | 3 sessions | 5 sessions | Through 2018 | 2019–26 | Matched | 1d q |
|---|---|---|---|---:|---:|---:|---:|
| Big last session | 7.06 → 8.25 · 5,694 · B | 19.07 → 22.97 · 5,663 · B | 29.13 → 33.67 · 5,648 · B | +0.80 | +2.04 | +1.90 | 0.446 |
| Big in last three | 7.04 → 8.03 · 6,883 · B | 19.03 → 21.64 · 6,872 · B | 29.09 → 32.14 · 6,865 · B | +0.76 | +1.50 | +1.77 | 0.470 |
| Big in last five | 7.03 → 7.76 · 6,967 · B | 19.01 → 20.76 · 6,960 · B | 29.07 → 30.91 · 6,955 · B | +0.55 | +1.15 | +1.04 | 0.507 |
| Top-decile RV | 7.01 → 4.56 · 5,502 · D | 18.93 → 11.74 · 5,473 · D | 28.95 → 17.53 · 5,449 · D | -2.67 | -2.00 | -1.41 | 0.012 |

## 5. Stretched

| Signal | 1 session | 3 sessions | 5 sessions | Through 2018 | 2019–26 | Matched | 1d q |
|---|---|---|---|---:|---:|---:|---:|
| 52-week extreme | 7.05 → 7.72 · 5,697 · B | 19.04 → 21.19 · 5,685 · A | 29.07 → 32.64 · 5,661 · A | +0.30 | +1.42 | +0.20 | 0.219 |
| Stretched 21-day move | 7.10 → 7.97 · 5,795 · B | 19.15 → 20.60 · 5,769 · B | 29.24 → 30.58 · 5,742 · B | +0.66 | +1.28 | +1.87 | 0.413 |
| CFTC low | 7.00 → 5.93 · 1,523 · D | 18.99 → 18.19 · 1,495 · D | 29.08 → 29.19 · 1,466 · C | -1.71 | -0.02 | -0.60 | 0.374 |
| CFTC high | 6.95 → 6.64 · 1,602 · D | 18.96 → 19.40 · 1,567 · B | 29.12 → 29.86 · 1,548 · B | -0.20 | -0.48 | +0.51 | 0.930 |
| CFTC tail | 7.00 → 6.41 · 2,173 · D | 19.03 → 18.99 · 2,131 · D | 29.18 → 29.47 · 2,100 · C | -0.69 | -0.33 | +0.17 | 0.662 |

## 6. Neighbours

| Signal | 1 session | 3 sessions | 5 sessions | Through 2018 | 2019–26 | Matched | 1d q |
|---|---|---|---|---:|---:|---:|---:|
| Big US 2y move | 6.89 → 7.41 · 512 · B | 18.72 → 19.46 · 512 · B | 28.80 → 29.39 · 510 · C | +0.30 | +1.03 | +0.96 | 0.728 |
| Big US 10y move | 6.82 → 8.73 · 416 · A | 18.66 → 20.86 · 416 · B | 28.77 → 30.66 · 416 · B | +0.72 | +4.72 | +2.23 | 0.030 |
| Big SOX move | 7.28 → 9.89 · 445 · B | 20.04 → 23.42 · 444 · B | 30.41 → 34.91 · 444 · B | +1.06 | +6.00 | +3.48 | 0.102 |
| Big Brent move | 6.64 → 8.07 · 384 · B | 18.46 → 21.09 · 384 · C | 28.65 → 31.28 · 382 · C | +0.85 | +2.60 | +1.30 | 0.660 |
| Big copper move | 6.70 → 8.28 · 459 · B | 18.02 → 17.86 · 459 · D | 27.93 → 28.10 · 459 · C | +1.01 | +2.89 | +1.35 | 0.578 |
| Big CNH move | 7.22 → 10.23 · 302 · A | 19.58 → 22.13 · 302 · B | 29.97 → 32.52 · 302 · B | +2.99 | +2.99 | +3.42 | 0.030 |
| Big US rates move | 6.84 → 7.96 · 889 · A | 18.71 → 20.07 · 889 · B | 28.80 → 30.01 · 887 · B | +0.44 | +2.67 | +1.66 | 0.062 |

## 7. Option prices

A probability lift and an option payoff answer different questions. [Premium comparisons](tables/implied.csv) are instrument-specific. Prices in yield bp and price bp cannot be pooled. See the [cash-close SPX comparison](tables/spx_strip.csv), [forecasts with IV](tables/iv_increment.csv) and [timing limits](options.md).
