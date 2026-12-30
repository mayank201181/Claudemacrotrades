# C09 | 11,350,976 discovery cells, 20 locked questions

**Freshness matters.** Across the 20 selected questions, median lift falls from +31.4 percentage points at the first eligible onset to +0.2 in other active months. The median for all active observations is +5.4. 9 questions lose their positive sign outside the fresh sample.

**The search can explain the extremes.** The most favourable locked selection p is 0.965. The most favourable stepdown p is 0.585. All BH q-values are 1.00. The discovery odds describe unusually strong historical samples. None of these stresses changes the list or grades.

## Which comparison is informative?

Each lift is in percentage points relative to the month and prior-day phase match. Fresh includes only the first onset surviving the spacing rule. Other active includes both ongoing runs and recurrences suppressed by spacing. Each sample receives its own matched mix. The per-question [table](redteam_b.csv) gives denominators, raw shares and matched shares for all four samples plus the combined active sample. Monthly observations can share future returns and cannot be counted as independent trials.

| ID | Fresh hits | Fresh lift | Other active hits | Other lift | All active lift | Same state | Same transition (free) | State reactivations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 26/29 | +39.1 | 40/67 | +8.9 | +18.1 | +17.0 | +6.4 (11) | 14 |
| Q02 | 24/30 | +30.9 | 99/196 | +4.0 | +7.6 | +22.3 | +7.5 (14) | 21 |
| Q03 | 15/23 | +35.4 | 69/244 | -2.2 | +1.0 | — | — | — |
| Q04 | 21/30 | +28.6 | 44/110 | +0.9 | +6.8 | +26.1 | +18.5 (22) | 11 |
| Q05 | 22/27 | +29.3 | 69/135 | +4.5 | +8.6 | +22.2 | +9.6 (19) | 15 |
| Q06 | 21/25 | +32.0 | 74/145 | +6.1 | +9.9 | — | — | — |
| Q07 | 20/24 | +33.5 | 121/256 | -4.7 | -1.5 | +35.4 | +29.3 (16) | 10 |
| Q08 | 23/25 | +30.2 | 96/160 | +1.4 | +5.3 | +27.0 | +15.6 (17) | 10 |
| Q09 | 17/22 | +32.2 | 74/170 | +5.2 | +8.3 | +25.8 | +20.3 (14) | 10 |
| Q10 | 19/23 | +35.9 | 84/163 | +5.1 | +8.9 | +28.0 | +13.8 (16) | 14 |
| Q11 | 13/13 | +54.5 | 5/18 | -14.0 | +14.7 | +37.2 | +25.5 (9) | 2 |
| Q12 | 14/22 | +36.1 | 67/264 | +0.0 | +2.8 | +37.3 | +23.5 (15) | 7 |
| Q13 | 22/23 | +34.5 | 75/126 | +0.3 | +5.6 | +32.4 | +26.5 (21) | 4 |
| Q14 | 27/30 | +22.1 | 140/208 | +1.2 | +3.8 | +15.6 | +11.1 (24) | 8 |
| Q15 | 13/25 | +26.2 | 45/228 | -6.3 | -3.1 | +24.9 | +14.2 (20) | 4 |
| Q16 | 11/22 | +30.0 | 31/158 | -2.5 | +1.4 | — | — | — |
| Q17 | 14/21 | +37.0 | 75/321 | -4.4 | -1.8 | — | — | — |
| Q18 | 23/28 | +20.9 | 30/50 | -1.9 | +6.3 | +10.3 | +6.0 (14) | 24 |
| Q19 | 25/27 | +28.0 | 163/280 | -4.0 | -1.2 | — | — | — |
| Q20 | 11/17 | +30.6 | 44/167 | -5.5 | -2.1 | +31.7 | +21.7 (15) | 3 |

* Among 368 fresh observations with a state filter, 157 arise when that state switches on while earlier triggers remain valid. Every required leg was already in the window a month earlier and its qualifying print still fits. In 149 cases no leg has a newer qualifying print. Q18 has 24/28 such reactivations.
* For the 15 filtered questions, median lift moves from +30.9 against the full pool to +26.1 within the required state, then +15.6 after also matching last month's state (on, off or unknown). Free counts show anchors with a spare year in the exact stratum. A fixed stratum mechanically contributes zero. Q01 retains only 11/29 free anchors under this last comparison. A state switch need not be fresh macro news.
* A separate inactive comparison removes active months and all potential controls from the same state whose decision-to-terminal intervals touch a case interval. Only anchors with an alternative remain. Its denominator changes and controls can still overlap one another.
* Of 3,466 other active months, 3,327 follow a previous active month and 139 restart too soon. The median lifts are +0.7 and -0.8 respectively. Use the appropriate historic frequency for each type of observation.

## Calendar and horizon sensitivity

The first three columns hold the trigger and direction fixed and vary the forward close. Bold denotes the chosen question. The delay columns shift every assessment, including neutral releases on both legs, then rebuild coverage, onsets and matched controls. Prior state uses one earlier observed session, or one earlier published slope, in the state filter. It tests the assumption that the same-date market state was observable. The target move starts at a strictly later close in every case.

| ID | 21 | 63 | 126 | +1 day | +7 days | +30 days | Prior state | Latest sign | Local flag missing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | +21.8 | **+39.1** | +23.8 | +39.1 | +39.1 | +29.3 | +31.9 | +28.2 | 29/29 |
| Q02 | **+30.9** | +22.1 | +3.1 | +29.6 | +29.6 | +26.9 | +20.5 | +35.7 | 19/30 |
| Q03 | +10.0 | **+35.4** | +13.3 | +35.4 | +35.4 | +20.2 | — | +33.0 | 23/23 |
| Q04 | **+28.6** | +18.6 | +3.9 | +28.6 | +28.6 | +7.2 | +28.8 | +21.7 | 0/30 |
| Q05 | **+29.3** | +20.6 | +16.4 | +29.3 | +29.3 | +24.7 | +23.4 | +27.8 | 17/27 |
| Q06 | +4.8 | +24.1 | **+32.0** | +29.3 | +30.6 | +22.7 | — | +33.5 | 25/25 |
| Q07 | **+33.5** | +20.8 | +6.8 | +31.8 | +10.4 | +13.2 | +22.6 | +29.0 | 24/24 |
| Q08 | **+30.2** | +11.6 | +8.8 | +29.2 | +29.9 | +23.8 | +22.0 | +26.2 | 25/25 |
| Q09 | **+32.2** | +11.1 | +4.0 | +32.2 | +32.3 | +29.4 | +21.0 | +35.2 | 11/22 |
| Q10 | **+35.9** | +33.9 | +18.9 | +35.9 | +35.9 | +26.2 | +25.5 | +24.7 | 0/23 |
| Q11 | **+54.5** | +7.4 | +23.6 | +17.3 | +48.5 | +23.4 | +49.2 | +52.6 | 13/13 |
| Q12 | -11.4 | +12.0 | **+36.1** | +36.1 | +36.1 | +23.9 | +27.7 | +19.4 | 0/22 |
| Q13 | **+34.5** | +25.3 | +18.0 | +34.5 | +34.5 | +6.9 | +34.5 | +33.9 | 23/23 |
| Q14 | +6.5 | **+22.1** | +11.7 | +22.1 | +22.1 | +12.1 | +15.7 | +19.5 | 17/30 |
| Q15 | +12.4 | +8.4 | **+26.2** | +26.2 | +26.2 | +26.3 | +18.9 | +18.7 | 25/25 |
| Q16 | +0.7 | +21.0 | **+30.0** | +30.3 | +30.3 | +14.4 | — | +16.3 | 22/22 |
| Q17 | +4.9 | +18.4 | **+37.0** | +18.8 | +14.4 | +10.3 | — | +21.8 | 0/21 |
| Q18 | **+20.9** | +5.8 | +9.1 | +20.9 | +20.9 | +9.8 | +19.2 | +17.5 | 0/28 |
| Q19 | +10.9 | **+28.0** | +12.9 | +25.7 | +28.8 | +19.5 | — | +16.8 | 0/27 |
| Q20 | +14.9 | +23.9 | **+30.6** | +17.6 | +22.0 | +9.2 | +25.1 | +19.3 | 17/17 |

* 20/20 lifts peak at the selected horizon. Q12 even reverses sign at 21 sessions. This is within-sample horizon choice. The three horizons share start dates.
* Q11's 13/13 falls to 8/12 with one extra day, retaining six dates. Five of the original dates lose the required report count and two lose a signed trigger. A week changes the calendar again. Q17 loses ten qualifying dates after one day. Fixed day windows, month ends and spacing make the response to delay discontinuous. These checks cannot establish that a historical release was late.
* In 81 cases an opposite assessment occurred later within the window on at least one leg. The original rule keeps any qualifying turn. Latest sign requires the most recent nonzero turn on each leg to agree and re-forms the episodes.
* The last column counts cases where at least one assigned release lacks its local input quality flag. It is a measurement warning. It cannot test whether the first print would have changed sign. The Philadelphia Fed and manufacturing hours histories are revised. BCI is lagged and revised. ISM history extensions use archive proxies. The Sahm series is a retrospective reconstruction. Earlier claims and permits history uses revised prefixes. A positive flag can also reflect a convention such as month end plus seven days for Baa.
* Q02, Q05 and Q14 require an upturn in claims growth after undoing the sign reversal. Q03 concerns the annual change in manufacturing hours. Q04 means narrowing Baa. Q15 requires a downturn in the Sahm measure. Q01 and Q13 are turns in annual changes in survey indices. Q10 crosses below the prior 36-month mean of the three-month change in IP growth. The annual growth rate was still positive at 21/23 qualifying prints, and the change itself at 2/23.
* DXY's daily close has no verified intraday ordering against the US equity close here. The prior-session test stresses that alignment. Q17 uses matured SPX and DXY joint incidence and Q19 uses a product of marginal SPX and NDX frequencies. Both summaries overlap heavily through time and can encode existing equity trends. Their inputs end before the decision.

## Cycles and sparse eras

An exposure runs from the oldest admissible publication through the horizon close. The [NBER chronology](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) is used after the fact from the peak month through the trough month, clipped at the discovery boundary. Drop affected cases and controls, preserve all other episode dates, then rematch. GFC covers December 2007 to June 2009 and pandemic February to April 2020. An empty group supplies no evidence.

| ID | Era n, pre-2000 / 2000–17 / 2018+ | GFC hits | Pandemic hits | Omit both | Weakest single omission | Omit all recessions |
|---|---:|---:|---:|---:|---|---:|
| Q01 | 15 / 8 / 6 | 2/2 | 1/1 | +37.9 | 1980-01, +38.0 | +39.1 |
| Q02 | 16 / 7 / 6 | — | — | +31.3 | 1973-11, +29.0 | +26.0 |
| Q03 | 8 / 9 / 5 | 1/1 | 1/1 | +32.1 | 2020-02, +33.9 | +30.6 |
| Q04 | 9 / 15 / 6 | 2/3 | 0/1 | +31.1 | 2001-03, +27.6 | +28.7 |
| Q05 | 15 / 7 / 4 | 1/1 | — | +29.1 | 1973-11, +26.7 | +25.0 |
| Q06 | 12 / 7 / 6 | 1/1 | 1/1 | +28.9 | 2007-12, +28.9 | +26.4 |
| Q07 | 15 / 5 / 4 | 1/1 | 0/1 | +35.7 | 2007-12, +31.4 | +39.4 |
| Q08 | 9 / 10 / 5 | 1/1 | 1/1 | +30.0 | 2001-03, +28.0 | +25.2 |
| Q09 | 11 / 8 / 3 | 2/2 | 1/1 | +28.3 | 2007-12, +29.8 | +27.6 |
| Q10 | 11 / 6 / 6 | 1/1 | — | +37.4 | 2001-03, +34.4 | +38.4 |
| Q11 | 8 / 3 / 2 | 2/2 | — | +54.7 | 1980-01, +53.9 | +57.7 |
| Q12 | 8 / 10 / 3 | 1/1 | 1/1 | +33.9 | 2020-02, +34.0 | +35.8 |
| Q13 | 11 / 8 / 4 | — | — | +33.4 | 1973-11, +32.6 | +29.3 |
| Q14 | 15 / 8 / 5 | — | 1/1 | +20.9 | 1973-11, +20.6 | +18.7 |
| Q15 | 9 / 12 / 4 | 0/1 | 1/2 | +30.6 | 2001-03, +23.5 | +29.9 |
| Q16 | 3 / 11 / 7 | 2/2 | 1/2 | +25.2 | 2007-12, +26.0 | +23.8 |
| Q17 | 10 / 7 / 4 | 1/1 | 1/1 | +35.0 | 2020-02, +34.8 | +33.5 |
| Q18 | 13 / 11 / 4 | 1/2 | — | +21.8 | 1990-07, +18.9 | +18.3 |
| Q19 | 10 / 12 / 5 | 0/1 | 2/2 | +30.3 | 2001-03, +26.9 | +29.6 |
| Q20 | 7 / 7 / 3 | 2/2 | — | +27.1 | 2007-12, +26.0 | +23.3 |

Every locked lift stays positive after excluding both crises. But 11 questions have fewer than five episodes in at least one era. A single successful case changed to a miss can erase a positive era for Q07, Q09, Q11, Q14, Q16, Q18. This calculation also reduces the exact control probability in the affected stratum, since cases belong to the pool. Era counts censor paths crossing the era end.

## Shared observations and selection

* The 486 question-episodes occupy 318 decision dates and 75 common 270-day blocks. 324 have overlapping entry-to-terminal exposure on the same ticker with another question. 138 overlap a question with opposite direction, sometimes at a different horizon. 33 have such a conflict on their start date. Counts are observations, so each member of a pair counts separately. The initial and continuing claims questions Q02 and Q05 share 16 of the smaller sample's 27 dates, just below the 60% exclusion cap. Their frequencies cannot be combined as independent evidence.
* The frozen order started with 1,717,424 eligible positive forward rows and reached rank 308 to fill 20 slots. Rebuilding the same 1,000 release rotations and, where applicable, 12-month state permutations independently reproduces the marginal exceedances and rankable counts. State p-values range from 0.001 to 0.009. All 1,000 state shuffles qualify for each filtered row. They vary the state while holding releases and returns fixed. They do not repeat the search and cannot validate a chosen filter.
* The highest locked score is 0.308 after shrinking by n/(n+10). The median shifted grid maximum is 0.328. The full selection p compares against this maximum distribution across both retrospective and prospective questions. The utility order additionally rewards persistence and transfer comparability. Even with those preferences, the discovery odds will tend to overstate repeatability.

The [audit code](redteam_b.py) independently rebuilt the signed comparison, month and phase weights, marginal rotations, state permutations, and the filters at the historical decision dates. It used only the locked US questions. No transfer, live flag or other candidate entered this review.
