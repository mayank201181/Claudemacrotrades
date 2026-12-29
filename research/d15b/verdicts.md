# D15b confirmation · 29 December 2026

**These three findings were selected from a D15 scan of twelve topics with many splits each.**

- **1. VIX index · C provisional.** Up 29/36, median +1.13 points. Matched starts gave 51.4% against 80.0% at year-end. Accounting for the search takes chance to 7.33%.
- **January VX · D.** In 2004–25 the index rose 17/22 times. Only 9/22 January contracts gained after 0.10 point of cost. The median went from +0.060 gross to −0.040 net.
- **February VX · D.** Net gains in 10/22, median −0.075. The opening premium already exceeded or equalled the eventual index rise in 15 of 17 up years. The 2026 window is still open.

## 1. VIX in the last three US sessions

### 1.1 What prior research establishes

- [Chen, Jiang, Yuan & Zhu](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3404779) find a larger overnight VIX rise across holidays and weekends and a usual decline during trading.
- [Fernandez-Perez et al.](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2884455) find negative intraday drift in VIX and VXO at minute frequency, with VIX rising across weekends.
- [González-Pérez & Guerrero](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2014742) find an evolving, outlier-sensitive Monday effect in VIX with no corresponding S&P return effect.
- [Jones & Shemesh](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1364721) find lower option returns over nontrading intervals, consistent with uneven variance accrual.

These results motivate the calendar test. None establishes a December return on a fixed VX delivery.

### 1.2 How much reached a holder?

The index cannot be bought. The [36 December windows](vix/cases.csv) reproduce all D15 starts and moves. A second VIX history via FRED agrees on 36/36, and an archived Cboe series agrees on its 35 complete pairs, missing 1999. These rechecks use the same underlying index.

| December sample | Higher | Median change | Mean change |
| --- | ---: | ---: | ---: |
| VIX, 1990–2025 | 29/36 | +1.130 | +0.748 |
| VIX, futures years only | 17/22 | +1.090 | +0.687 |
| January VX, gross | 12/22 | +0.060 | +0.068 |
| January VX, net | 9/22 | −0.040 | −0.032 |
| February VX, gross | 11/22 | +0.025 | +0.060 |
| February VX, net | 10/22 | −0.075 | −0.040 |

**The cost assumption determines the sign.** The gross medians are the break-even round-trip costs in VX points. The frozen 0.10 cost exceeds both. Each contract stays fixed throughout, so **roll contributes 0.000**. The basis can still move considerably. Net losses here do not establish an opposite effect.

![Annual changes in VIX and net changes in fixed January and February VX](vix/year_end.png)

**The opening curve already reflected much of the cash move.** Compare every entry premium to the same calendar year's non-case dates with the same contract rank and expiry distance within three days. All entries have 35–56 comparators. Medians of paired differences need not equal differences of medians.

| [Futures less spot](vix/basis.csv), points | Start | Ordinary | Paired excess | End | Start covered cash rise |
| --- | ---: | ---: | ---: | ---: | ---: |
| January | +1.693 | +1.123 | +0.510 | +0.793 | 11/17 |
| February | +2.815 | +1.973 | +0.995 | +2.278 | 15/17 |

The last column counts rising VIX years where the initial premium was at least the subsequent increase. It measures scale. January VX references January's VIX fixing, so its initial premium also incorporates the longer horizon and volatility risk premium.

| [Other evidence](vix/aligned.csv) on the same dates | Higher | Median | Interpretation |
| --- | ---: | ---: | --- |
| [VXO, 1986–89](vix/vxo.csv) | 2/4 | +0.14 pt | Earlier OEX methodology. Mean −0.13. |
| VXN | 16/25 | +0.76 pt | Nasdaq-100 |
| RVX | 13/17 | +0.91 pt | Russell 2000 |
| VSTOXX | 5/5 | +1.405 pt | V2TX. Both US endpoint dates required. |
| VDAX | 3/4 | +1.50 pt | Public secondary history, thin |
| Nikkei VI | 1/1 | +0.69 pt | Only 2023 aligns in the available file. |
| MOVE | 27/36 | +3.15 pt | D15 comparison. Outside the fresh equity group. |
| VIXY adjusted return | 9/15 | +0.521% | Includes product roll and fees |
| VXX Series B adjusted return | 3/8 | −0.856% | Includes product roll and fees |
| S&P 500 price return | 14/36 | −0.162% | Median annualised three-session RV 9.07% |
| Cboe PUT | 15/30 | +0.001% | Monthly put-writing context |
| One-month long variance estimate | 25/36 | +7.58 variance points | Mean −18.16, sensitive to large losses |

All six fresh equity-volatility medians are positive under the [frozen rule](rules/vix.md). The two liquid US comparisons carry more observations than the four thin series. Their dependence and the one Japanese observation make six positives weak evidence of independent replication. The products cover different vintages and clocks. Adjusted closes cannot isolate roll, so a VIX rise alone does not identify an ETP gain. The variance estimate adds realised variance to the remaining term marked at exit VIX, assuming a flat curve. It reuses VIX and is not a quoted swap or a straddle return.

**Calendar arithmetic does not explain the rise in this model.** At each endpoint count open sessions in the following 30 calendar days and hold variance per session constant. Christmas has already passed and the same weekday closures remain in the two windows in every year. The weekday-holiday contribution is **zero**. Weekend composition alone implies a median **−0.443** points, mean −0.142. Actual less model has median **+1.413** and is positive 30/36. This simple clock ignores half-day weights, option interpolation and variance on closed days. [December and January session counts](vix/aligned.csv) are separate. All measured returns end in December.

### 1.3 Chance after the search

| [200,000 draws per run](vix/chance.csv) | Hits | Expected hits | Raw shuffle | Exact raw | Calendar search | Whole topic |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| VIX | 29/36 | 16.99 | 0.0030% | 0.0041% | 0.215% | **7.333%** |
| January net | 9/22 | 7.52 | 32.01% | 32.19% | 100% | **100%** |
| February net | 10/22 | 7.61 | 19.32% | 19.40% | ≈100% | **100%** |

- The [D15 discovery comparison](https://github.com/mayank201181/Claudemacrotrades/blob/6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac/research/d15/t03_season.csv) is **4,190/8,859** (47.3%) and includes the cases, incomplete 2026 and D15's MOVE availability filter. Without that filter, 1990–2025 gives 4,229/8,959 including cases, or 4,200/8,923 excluding cases. Each random draw uses one eligible three-session window per completed year, equally weighting years.
- A fresh set of draws searches [115 calendar specifications](vix/annual_search.csv) across horizons, eras, assets and both tails. The [4,909 other D15 comparisons](vix/screen_search.csv) add a conservative 7.118 percentage points to the VIX result by summing attainable tail probabilities. Overlapping tests can make that bound loose. A capped 100% means this search cannot distinguish the futures pattern from chance.
- **Why C for the index pending the joint calculation.** The matched and fresh evidence supports the pattern, but 7.333% exceeds the 5% requirement. At this first commit, the three-item BH q lies between 7.33% and 22.00%. A joint pass at 10% would give B. The futures grades stay D because their median net direction reversed. A holder's exposure is to the specific delivery, so even the small raw cash probability does not transfer.

### 1.4 Matched controls

| [Matched subset](vix/match_summary.csv) | Year-end | Matched hit rate | Mean year-end / control, pt |
| --- | ---: | ---: | ---: |
| VIX | 28/35 (80.0%) | 51.4% | +0.695 / −0.020 |
| January net | 8/21 (38.1%) | 40.0% | −0.100 / −0.189 |
| February net | 9/21 (42.9%) | 26.7% | −0.080 / −0.280 |

Controls started no higher within the trailing 63-session range and with a five-session return no higher than the case's. [Five nearest per matched year](vix/matches.csv), with seven days' tenor tolerance for VX. Only 2024 lacked a match after a 46.67% five-session VIX fall. January's apparently better mean than controls still represents a loss, and its hit rate trails by 1.9 percentage points. February beats its controls, but its absolute mean and median remain negative after cost.

### 1.5 Fragility

[Hits / observations and median points](vix/fragility.csv). Futures are net. Two, four and five sessions are sensitivity checks only. Policy dates classify the window without attributing returns to an announcement.

| Start or sample | VIX | January | February |
| --- | ---: | ---: | ---: |
| **Three sessions** | **29/36 · +1.130** | **9/22 · −0.040** | **10/22 · −0.075** |
| Two sessions | 27/36 · +0.735 | 10/22 · −0.021 | 7/22 · −0.095 |
| Four sessions | 30/36 · +1.310 | 9/22 · −0.050 | 10/22 · −0.085 |
| Five sessions | 28/36 · +1.360 | 7/22 · −0.178 | 9/22 · −0.100 |
| Since 2000 | 20/26 · +1.090 | 9/22 · −0.040 | 10/22 · −0.075 |
| Since 2010 | 12/16 · +1.090 | 7/16 · −0.050 | 7/16 · −0.075 |
| Since 2016 | 7/10 · +0.920 | 3/10 · −0.242 | 3/10 · −0.227 |
| Omit 1997 | 29/35 · +1.130 | 9/22 · −0.040 | 10/22 · −0.075 |
| Omit 2008 | 29/35 · +1.130 | 9/21 · −0.010 | 10/21 · −0.050 |
| Omit 2018 | 29/35 · +1.130 | 9/21 · −0.010 | 10/21 · −0.050 |
| Omit all three | 29/33 · +1.250 | 9/20 · −0.005 | 10/20 · −0.020 |
| VIX below 16 | 15/16 · +1.210 | 5/11 · 0.000 | 6/11 · +0.010 |
| Fed or Treasury | 16/20 · +0.985 | 5/15 · −0.100 | 6/15 · −0.210 |
| Fed | 2/2 · +1.240 | 0/1 · −0.385 | 0/1 · −0.405 |
| Treasury | 14/18 · +0.855 | 5/14 · −0.085 | 6/14 · −0.155 |
| Neither identified | 13/16 · +1.320 | 4/7 · +0.450 | 4/7 · +0.150 |

Treasury counts coupon auctions. Fed flags the [1994 conference call](https://www.federalreserve.gov/monetarypolicy/fomchistorical1994.htm) and [2025 minutes release](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm). A low start looks striking for spot but January only broke even at the median below 16. Since 2016 both contracts were net positive just three times in ten.

### 1.6 The path in VX points

[All paths](vix/paths.csv) include the 0.10 round trip at every mark, daily settlements and extremes from the three subsequent daily bars. All 44 contract windows have three high/low records with positive volume. The 14 pre-launch years have no traded path. Daily highs and lows can extend beyond the precise settlement time.

| Net path | Median adverse | Median favourable | Worst | Best | Terminal range |
| --- | ---: | ---: | ---: | ---: | ---: |
| January | −0.435 | +1.015 | −15.14 | +2.80 | −3.31 to +2.10 |
| February | −0.413 | +0.710 | −3.77 | +2.35 | −2.82 to +1.60 |

The January extreme uses the [31 Dec 2008 CFE low](https://cdn.cboe.com/resources/futures/archive/volume-and-price/CFE_F09_VX.csv) of 30.11 against settlement 41.94. Retained as printed, execution unverified. In 2012 the January contract reached +2.80 net but finished −1.90. An intrawindow gain need not survive to the frozen exit.

### 1.7 The open window, 28–31 December 2026

| Instrument | Most recent identified 28 Dec mark | Premium to VIX close | Earlier 28 Dec median premium |
| --- | ---: | ---: | ---: |
| VIX | 15.43 at 16:15:01 New York | — | — |
| January 2027 | 17.86 at 16:00, provisional | +2.43 | +1.472 |
| February 2027 | 18.87 at 16:00, provisional | +3.44 | +2.797 |

- The [Yahoo VIX close](vix/inputs.csv) was 2.90% of the way up its three-month range after an 11.27% five-session fall. The [archived five-minute VX bars](vix/quotes_28.csv) are labelled in New York time using the inferred Madrid source clock. Publication was 21:15:15 UTC. These are asynchronous indications. **Official 28 Dec futures settlements remain unverified.**
- CFE moved the [daily settlement reference](https://cdn.cboe.com/resources/release_notes/2020/Adjustment-of-Daily-Settlement-Time-for-Proprietary-Index-Products-Notice.pdf) to 16:00 New York in October 2020. The five-minute bars carry the same time label but cannot establish the settlement.
- The [CFE check](vix/settlement_check.csv) at 01:44 UTC on 29 Dec ended on 24 Dec at 18.5566 and 19.5977. No stale settlement is used as a current mark. The provisional premia exceed 13/16 and 11/16 of the earlier [28 December observations](vix/dec28.csv), respectively. Six closed dates are blank. This fixed-date comparison differs from starting exactly three sessions before year-end.
