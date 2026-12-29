# D15b confirmation · 29 December 2026

**These three findings were selected from a D15 scan of twelve topics with many splits each. None passes the 10% false-discovery test.**

- **1. VIX index · C.** VIX rose in 29/36 year-ends, median +1.13 points. The matched comparison was 80.0% versus 51.4%. The search-adjusted bound reached 7.33%.
- **January VX · D.** In 2004–25 the index rose 17/22 times. January gained 9/22 after 0.10 point of cost. The median went from +0.060 gross to −0.040 net.
- **February VX · D.** Net gains in 10/22, median −0.075. The opening premium covered 15 of 17 index rises. The 2026 window remains open.

- **2. USDJPY · C.** After a ≥50k payroll miss and a first-hour fall, USDJPY rose from 09:30 to 17:00 New York on 26/43 dates versus 17/48 ordinary releases. Matched cases led 23/38 to 9/38.
- **At 09:35**, a one-pip spread left 24/43 positive, mean +6.6 pips and median +5.3. The worst close was −79.4 pips.
- **The three yen crosses agree.** Earlier USDJPY dates weaken the claim, with 17/31 recoveries versus 13/17 ordinary. The search takes the raw 0.995% to 100%.

- **3. Gold · C.** From the release close to the second following close gold rose after 37/50 misses versus 49/103 ordinary releases, median +34.9 bp on misses. Matched cases led 33/44 to 20/44.
- **Holding one delivery fixed** gave 29/41 rises versus 40/86 ordinary on modern dates. In 2000–06 it gave 16/37 versus 12/27, with a −21.4 bp median on misses.
- **Recent gains exceeded same-year drift.** The raw 0.320% reached 100% after the payroll search. A second price source checks the measurement but shares the payroll shocks.

## Joint result

| [Primary outcome](joint_chance.csv) | Shuffles per run | Fixed rule | Exact check | After topic search | BH q | 10% FDR |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| VIX up | 200,000 | 0.0030% | 0.0041% | 7.333% bound | 22.00% | Fail |
| USDJPY up | 20,000 | 0.995% | 1.064% | 100% | 100% | Fail |
| Gold up | 20,000 | 0.320% | 0.315% | 100% | 100% | Fail |

- Under the [frozen rules](rules/inference.md), all three primary directions agreed with their specified fresh comparison and beat matched controls. Each failed two separate requirements, search p below 5% and Benjamini–Hochberg q at or below 10%. January and February each reversed on median net points. They are separate exposures within item 1 and do not add hypotheses to the three-item adjustment.
- The VIX figure combines a calendar shuffle with a conservative bound for other screens. For payrolls the [D15 search](payroll_search.csv) has 103,171 nonconstant directional comparisons and 95,769 distinct combinations of eligible dates, ranks and outcomes. The two payroll questions share the same search. Both reached 100% because every reshuffle found some result that extreme. This says nothing about the probability of losing money.
- These calculations allow for recorded choices within topics. They cannot capture all discretion in picking three findings from twelve topics. Other instruments on the same dates share the original shocks. Earlier dates are the clearest separate test for payrolls. The longer D15 windows enter only as background for the search adjustment. No payroll outcome extends beyond the second following session.

[Coverage and gaps](completeness.md) · [Reproduction and commit order](code/README.md) · [Machine-readable verdicts](codex_research.json)

## 1. VIX in the last three US sessions

### 1.1 What prior research establishes

- [Chen, Jiang, Yuan & Zhu](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3404779) find a larger overnight VIX rise across holidays and weekends and a usual decline during trading.
- [Fernandez-Perez et al.](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2884455) find negative intraday drift in VIX and VXO at minute frequency, with VIX rising across weekends.
- [González-Pérez & Guerrero](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2014742) find an evolving, outlier-sensitive Monday effect in VIX with no corresponding S&P return effect.
- [Jones & Shemesh](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1364721) find lower option returns over nontrading intervals, consistent with uneven variance accrual.

These results motivate the calendar test. None establishes a December return on a fixed VX delivery.

### 1.2 How much reached a holder?

The index cannot be bought. The [36 December windows](vix/cases.csv) reproduce all D15 starts and moves. A second VIX history via a FRED archive agrees on 36/36, and an archived Cboe series agrees on its 35 complete pairs, missing 1999. These rechecks use the same underlying index.

| December sample | Higher | Median change | Mean change |
| --- | ---: | ---: | ---: |
| VIX, 1990–2025 | 29/36 | +1.130 | +0.748 |
| VIX, futures years only | 17/22 | +1.090 | +0.687 |
| January VX, gross | 12/22 | +0.060 | +0.068 |
| January VX, net | 9/22 | −0.040 | −0.032 |
| February VX, gross | 11/22 | +0.025 | +0.060 |
| February VX, net | 10/22 | −0.075 | −0.040 |

**The cost assumption determines the sign.** The gross medians are the break-even round-trip costs in VX points. The frozen 0.10 cost exceeds both. Each contract stays fixed throughout, so **roll contributes 0.000**. The basis can still move considerably. A holder paying less than those break-even amounts would see a positive historical median. The two D grades are cost-sensitive and do not establish an opposite effect.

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

All six fresh equity-volatility medians are positive under the [frozen rule](rules/vix.md). The two liquid US comparisons carry more observations than the four thin series. Their dependence and the one Japanese observation make six positives weak evidence of independent replication. VIXY and VXX cover different vintages and clocks. Adjusted closes cannot isolate roll, so a VIX rise alone does not identify an ETP gain. The variance estimate adds realised variance to the remaining term marked at exit VIX, assuming a flat curve. It reuses VIX and is not a quoted swap or a straddle return.

**Calendar arithmetic does not explain the rise in this model.** At each endpoint count open sessions in the following 30 calendar days and hold variance per session constant. Christmas has already passed and the same weekday closures remain in the two windows in every year. The weekday-holiday contribution is **zero**. Weekend composition alone implies a median **−0.443** points, mean −0.142. Actual less model has median **+1.413** and is positive 30/36. This simple clock ignores half-day weights, option interpolation and variance on closed days. [December and January session counts](vix/aligned.csv) are separate. All measured returns end in December.

### 1.3 Chance after the search

| [200,000 draws per run](vix/chance.csv) | Hits | Expected hits | Raw shuffle | Exact raw | Calendar search | Whole topic |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| VIX | 29/36 | 16.99 | 0.0030% | 0.0041% | 0.215% | **7.333%** |
| January net | 9/22 | 7.52 | 32.01% | 32.19% | 100% | **100%** |
| February net | 10/22 | 7.61 | 19.32% | 19.40% | ≈100% | **100%** |

- The [D15 discovery comparison](https://github.com/mayank201181/Claudemacrotrades/blob/6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac/research/d15/t03_season.csv) is **4,190/8,859** (47.3%) and includes the cases, incomplete 2026 and D15's MOVE availability filter. Without that filter, 1990–2025 gives 4,229/8,959 including cases, or 4,200/8,923 excluding cases. Each random draw uses one eligible three-session window per completed year, equally weighting years. Just five of 200,000 draws reached 29 rises. The reported probability adds one to both numerator and denominator.
- A fresh set of draws searches [115 calendar specifications](vix/annual_search.csv) across horizons, eras, assets and both tails. The [4,909 other D15 comparisons](vix/screen_search.csv) add a conservative 7.118 percentage points to the VIX result by summing attainable tail probabilities. Overlapping tests can make that bound loose. A capped 100% means this search cannot distinguish the futures pattern from chance.
- **Why the index grades C.** The raw hit count stands out, and the fresh and matched comparisons agree. The conservative search figure of 7.333% exceeds 5%, and the [joint q of 22.00%](joint_chance.csv) exceeds 10%. A tighter adjustment could move the result. The original index statistic alone gives a holder little information about the change in a specific delivery after cost.

### 1.4 Matched controls

| [Matched subset](vix/match_summary.csv) | Year-end | Matched hit rate | Mean year-end / control, pt |
| --- | ---: | ---: | ---: |
| VIX | 28/35 (80.0%) | 51.4% | +0.695 / −0.020 |
| January net | 8/21 (38.1%) | 40.0% | −0.100 / −0.189 |
| February net | 9/21 (42.9%) | 26.7% | −0.080 / −0.280 |

Controls started no higher within the trailing 63-session range and with a five-session return no higher than the case's. [Five nearest controls](vix/matches.csv) enter each matched year at equal weight, with seven days’ tenor tolerance for VX. Only 2024 lacked a match after a 46.67% five-session VIX fall. January's apparently better mean than controls still represents a loss, and its hit rate trails by 1.9 percentage points. February beats its controls, but its absolute mean and median remain negative after cost.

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

Treasury counts coupon auctions. The Fed dates are the [1994 conference call](https://www.federalreserve.gov/monetarypolicy/fomchistorical1994.htm) and [2025 minutes release](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm). A low start looks striking for spot but January only broke even at the median below 16. Since 2016 both contracts were net positive just three times in ten.

### 1.6 The path in VX points

[All paths](vix/paths.csv) include the 0.10 round trip at every mark, daily settlements and extremes from the three subsequent daily bars. All 44 contract windows have three high/low records with positive volume. The 14 pre-launch years have no traded path. Daily highs and lows can extend beyond the precise settlement time.

| Net path | Median adverse | Median favourable | Worst | Best | Terminal range |
| --- | ---: | ---: | ---: | ---: | ---: |
| January | −0.435 | +1.015 | −15.14 | +2.80 | −3.31 to +2.10 |
| February | −0.413 | +0.710 | −3.77 | +2.35 | −2.82 to +1.60 |

The January extreme uses the [31 Dec 2008 CFE low](https://cdn.cboe.com/resources/futures/archive/volume-and-price/CFE_F09_VX.csv) of 30.11 against settlement 41.94. Retained as printed, execution unverified. In 2012 the January contract reached +2.80 net but finished −1.90. An intrawindow gain need not survive to the frozen exit.

### 1.7 The open window, 28–31 December 2026

All marks below are for **28 December, New York time**. Use the [dated closes](vix/close_28.csv) for the premia. Latest marks are the most recent verified observations for each instrument. No later overnight price was established.

| Instrument | Close or settlement | Latest observed mark | Premium to VIX close | Earlier 28 Dec median premium |
| --- | ---: | ---: | ---: | ---: |
| VIX | 15.43 at 16:15:01 | 15.43 at 16:15:01 | — | — |
| January 2027 VX | 17.8561 at 16:00 | 17.825 at 16:06:45 | +2.4261 | +1.472 |
| February 2027 VX | 18.8672 at 16:00 | 18.825 at 16:06:45 | +3.4372 | +2.797 |

- **At the start**, VIX was 2.90% of the way up its three-month range after an 11.27% five-session fall. The two settlement premia exceeded 13/16 and 11/16 earlier [28 December observations](vix/dec28.csv). Six closed dates are blank. This fixed-date comparison differs from the third session before year-end in some years.
- **Settlement provenance.** The [public mirror](https://github.com/kevincgith/volstrat/blob/f3f9c1a23e045d4b23f91b23970f129701bdfc35/data/raw/vx_contracts.csv) posted at 01:02:27 UTC on 29 December records the two 28 December [CFE daily settlement rows](https://github.com/kevincgith/volstrat/blob/f3f9c1a23e045d4b23f91b23970f129701bdfc35/pipeline/volstrat_pipeline/sources/cfe_vx.py#L126-L163). Direct [contract histories](vix/settlement_check.csv) still ended on 24 December, one US session stale. This is why the 2026 futures cells in the direct history are blank. The mirror matched all 174 January and 149 February overlapping settlements and all 44 historical entry and exit pairs. The 28 December settlements rely on the mirror.
- **Clocks.** The [CFE settlement reference](https://cdn.cboe.com/resources/release_notes/2020/Adjustment-of-Daily-Settlement-Time-for-Proprietary-Index-Products-Notice.pdf) is 16:00 New York. The [16:06:45 capture](https://github.com/Emf2912147/GEX/blob/1e000fc53b14aa14c601185e440f9d07286408ad/history/vix_state.csv) uses [midpoints where quoted](https://github.com/Emf2912147/GEX/blob/1e000fc53b14aa14c601185e440f9d07286408ad/gex_intraday.py#L92-L94). The time is the capture time. Individual exchange tick times and execution prices are unknown. The [Yahoo VIX close](vix/inputs.csv) agrees with a [second timestamped record](https://github.com/markandrewjenkins/vix-swing-strategy/blob/0e7392552ede35172fbb5474c5e8391af5031b6e/vix_intraday_log.csv). The premia use asynchronous closes.
- The first verdict used [provisional five-minute bars](vix/quotes_28.csv) of 17.86 and 18.87. The [publisher's Madrid clock](https://github.com/manumartinb/vix-term-structure/blob/871e9494f1db72abb5c1a24809b407a3f70db087/README.md) put the 22:00 CET labels at 16:00 New York. They remain separate from the subsequent settlement check. The open 2026 window has no influence on any historical grade.

## 2. USDJPY after a weak payroll number

### 2.1 What prior research establishes

- [Andersen et al. (2002)](https://www.nber.org/papers/w8959) find jumps in dollar spot rates including USDJPY on macro surprises, with larger responses to bad news.
- [Faust et al. (2003)](https://www.federalreserve.gov/pubs/ifdp/2003/784/default.htm) link positive real surprises to dollar appreciation and subsequent risk-premium or expected depreciation adjustments. Their test leaves the timing of any give-back open.
- [Chaboud et al. (2004)](https://www.federalreserve.gov/pubs/ifdp/2004/823/ifdp823.htm) find that EBS dollar-yen and euro-dollar prices generally absorb the surprise in minutes, even as payroll trading volume stays high.
- [Andersen et al. (2006)](https://www.federalreserve.gov/pubs/ifdp/2006/871/ifdp871.htm) find dollar appreciation on positive US real shocks and a less consistent inflation response in high-frequency futures.

None establishes a 09:30–17:00 reversal after the specified combination of news and price action.

### 2.2 Fresh evidence and execution

[All 239 payrolls](yen/payrolls.csv) from January 2007 through 4 December 2026 reproduce D15's first hour and remaining session. A first-print miss of at least 50k against Forex Factory's archived forecast occurred 56 times. USDJPY fell in the first hour on 43. The forecast field is a survey proxy. The [D15 roster](https://github.com/mayank201181/Claudemacrotrades/blob/6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac/research/d15/code/t01_calendar.py) uses ALFRED first vintages, corrects the 8 May 2020 print and has no October 2025 release.

Cells give **hits/count and median gross price bp** from the end of the first hour to 17:00 New York. A hit requires a rise after a fall, except for the mirror, which requires a fall after a rise and signs returns accordingly. A partial recovery counts. Only 9/43 regained the pre-release level by the close, as recorded in the [original scan](https://github.com/mayank201181/Claudemacrotrades/blob/6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac/research/d15/codex_research.json). Ordinary means strictly inside ±50k, or exactly on forecast for CPI and ISM. All columns require the same first-hour direction.

| [Test](yen/fresh.csv) | Qualifying surprise | Ordinary | All |
| --- | ---: | ---: | ---: |
| USDJPY, 2007–26 | 26/43 · +7.1 | 17/48 · −8.0 | 49/107 · −1.9 |
| USDJPY, Feb 2000–Dec 2006 | 17/31 · +8.3 | 13/17 · +30.7 | 30/50 · +10.2 |
| USDJPY, 1999–Jan 2000 proxy | 0/1 · −12.1 | 2/3 · +19.1 | 3/7 · −8.8 |
| EURJPY | 22/34 · +13.0 | 27/56 · −2.1 | 68/122 · +4.2 |
| AUDJPY | 21/31 · +16.4 | 27/47 · +2.8 | 65/107 · +8.0 |
| CHFJPY | 20/32 · +12.8 | 28/54 · +4.8 | 69/122 · +4.9 |
| **Pooled, each pair falls first** | **63/97 · +14.8** | **82/157 · +1.6** | **202/351 · +5.3** |
| Pooled, USDJPY falls first | 73/129 · +5.2 | 69/144 · −1.3 | 166/321 · +0.7 |
| USDJPY, ≥50k beat and initial rise | 26/53 · −2.7 | 35/66 · +0.3 | 66/132 · −1.3 |
| USDJPY, headline CPI m/m miss | 29/55 · +3.6 | 23/42 · +2.0 | 63/125 · +1.3 |
| USDJPY, manufacturing ISM miss | 39/67 · +3.2 | 1/3 · −8.6 | 62/114 · +1.5 |

- **Fresh grade passes on the [three yen pairs](yen/crosses.csv).** Each beat its ordinary hit rate. The pooled advantage was 64.9% versus 52.2%. Those 97 observations span just 43 dates, with 85 observations on dates in the USDJPY signal. The shared yen exposure and common release limit the independent evidence.
- **The [earlier USDJPY sample](yen/historical.csv) weakens the claim.** The median was positive, yet the 54.8% recovery rate trailed ordinary payrolls at 76.5% and all releases at 60.0%. An existing holder often saw a rebound in that period even without a large miss. The reported actuals on all 83 dated Bloomberg survey records agree with the Philadelphia Fed first prints. Of these, 79 have both legs. The separate FML forecast proxy has only ten usable dates out of 25, one qualifying. Its consensus provenance is unclear.
- **Historical clocks limit precision.** The [1997](https://github.com/drnuruzzaman/dianur_fx/blob/31380b2137709fdfbcd29c243e3dd562f8b471d6/data/bars/USDJPY.a/1m/1997.csv.gz) and [1998](https://github.com/drnuruzzaman/dianur_fx/blob/31380b2137709fdfbcd29c243e3dd562f8b471d6/data/bars/USDJPY.a/1m/1998.csv.gz) files labelled as minutes each contain 260 observations, one per day. No 1997 consensus was located. From 1999–2004 the Pepperstone clock passes the D15 Fed H.10 noon check in each daylight-saving and standard-time sample. The last active minute in the closing hour substitutes for the close, as early as 16:37 among usable observations. OANDA supplies 2005 onward. [Source URLs and hashes](yen/sources.csv).
- **No general reversal across surprises.** The beat mirror fell only 26/53 times. [CPI and ISM](yen/other_releases.csv) show small positive medians after misses, yet CPI trailed in-line prints and ISM had only three in-line controls. An initial rise or a different weak data release need not produce the same closing move. The first hour starts at 08:30 for CPI and at the archived ISM time, normally 10:00 and 09:45 on 3 August 2015. Two CPI dates lack exact endpoints. The archive ends on 10 November 2026 for CPI and 1 December for ISM.
- **[Delayed execution](yen/execution.csv).** Buying at the mark ending 09:35 and exiting at 17:00, less one pip total spread, left **24 wins, one flat and 18 losses**. Mean +6.63 pips, median +5.3 and sum +285.1 at constant units. Ordinary releases gave 20/48 positive, mean −5.71. All first-hour falls gave 50/107, mean −2.46. The immediate 09:30 calculation after the same spread gave 25/43, mean +6.94 and median +7.1. The calculation uses observed marks and assumes no extra slippage.

### 2.3 Chance after the search

The [20,000 fixed-rule shuffles](payroll_chance.csv) place the 43 miss labels among the 107 eligible first-hour falls. The one-sided probability of at least 26 rises was **0.995%**, against **1.064%** exactly. In a second 20,000 shuffles, **every draw** produced at least one result this extreme across [the payroll search](payroll_search.csv). It tested 95,769 distinct comparisons across five assets, eleven windows, cutoffs, directions and splits.

**Grade C.** The fresh and matched tests pass, yet the search probability of **100%** fails 5% and the [three-item BH q of 100%](joint_chance.csv) fails 10%. This measures how often a search found something as unusual. It gives no estimate of loss probability. The historical bounce survived a five-minute delay, but a holder who was long before the release got back to the starting level only 9/43 times.

### 2.4 Matched payrolls

[38/43 cases matched](yen/matches.csv) on the prior FOMC decision, side of the prior 200-day mean and nearest first-hour fall within 25 price bp. USDJPY rose in **23/38 versus 9/38**, with mean changes of **+8.1 versus −15.0 bp**. Median first-hour distance was 1.1 bp. Controls could include beats as well as ordinary prints. Nine of 64 potential controls lacked a valid prior 200-day mean, leaving 55 eligible. The comparison used 25 unique controls and reused 7 May 2010 five times. Five cases lacked a match, including four first-hour drops over 100 bp. The result has less to say about the largest falls.

### 2.5 Fragility

[Descriptive cuts only](yen/fragility.csv). Same 09:30–17:00 gross convention. The ordinary band changes with each threshold. Dashes mean no eligible release. A tightening phase includes holds after the initial hike until the first cut, or the sample end.

| Cut | Hits/count | Median bp | Ordinary hits/count | All hits/count |
| --- | ---: | ---: | ---: | ---: |
| Frozen 50k | 26/43 | +7.1 | 17/48 | 49/107 |
| 25k | 28/57 | −0.3 | 12/28 | 49/107 |
| 75k | 17/29 | +9.1 | 28/67 | 49/107 |
| 100k | 9/17 | +6.9 | 37/85 | 49/107 |
| Since 2015 | 15/23 | +7.1 | 12/30 | 33/67 |
| Since 2019 | 12/17 | +12.5 | 6/15 | 24/44 |
| Excluding 2021–24 | 22/34 | +7.1 | 14/39 | 40/82 |
| Unemployment below forecast | 14/24 | +4.3 | 1/16 | 17/45 |
| Unemployment above forecast | 4/9 | −7.8 | 7/16 | 13/32 |
| Prior FOMC hike | 1/3 | −7.5 | 2/6 | 3/12 |
| Prior FOMC hold or cut | 25/40 | +7.1 | 15/42 | 46/95 |
| Prior hike in 2015–18 round | 0/2 | −9.9 | 0/2 | 0/5 |
| Prior hike in 2022–23 round | — | — | 2/4 | 2/6 |
| Prior hike in 2026 round | 1/1 | +28.5 | — | 1/1 |
| Phase starting Dec 2015 | 3/6 | −0.2 | 5/13 | 8/22 |
| Phase starting Mar 2022 | 1/2 | −20.2 | 2/7 | 4/12 |
| Phase starting Sep 2026 | 2/2 | +15.0 | — | 2/2 |

The rebound persisted outside 2021–24. A smaller miss erased the positive median. When unemployment also disappointed, only four of nine recovered. A holder facing broad labour-market weakness or a recent hike has little support from these thin subsets.

### 2.6 Path after the signal

The [payroll ledger](yen/payrolls.csv) marks each qualifying row with `case=True`. It records observed worst and best moves net of one pip (¥0.01) for both entries. The 09:35 median adverse move was **−24.0 pips** against a median best of **+20.3**. Observed extremes were **−92.0** on 2 August 2024 and **+130.1** on 5 December 2008. On 2 August the best mark was +30.4 and the close was −79.4.

All 43 delayed entries and exits are available. Only 12 paths have all 445 subsequent minute bars. Missing counts range from zero to 130, median three. Observed highs and lows can understate the range. Every outcome ends on the release date.

![USDJPY one-pip net ranges and closes, 09:35 to 17:00 New York](yen/yen.svg)

### 2.7 Current comparison

[28 December 2026, 17:00 New York](yen/today.csv), Yahoo's 16:00–17:00 bar, **USDJPY 162.690**, 1.89% above its 50-session mean of 159.680 and 2.09% above its 200-session mean of 159.361. The [26 December calendar snapshot](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/us_calendar_tradingview_20261226.csv) shows Friday **8 January 2027, 21:30 Singapore**, with a provisional +70k forecast. **+20k or lower** is a ≥50k miss if that forecast holds. The price condition is unknown until 22:30 Singapore.

## 3. Gold after a payroll miss

### 3.1 Prior research

- [Ittibenjapong (2026)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7774422) found gold up after 12 of 13 misses at 15 minutes, with only 7 up at all three checks through the next day. The study starts before release and uses any miss.
- [Adrangi et al. (2015)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1896315) found that inventories matter for how COMEX gold and silver respond to macroeconomic releases.
- [Hauptfleisch, Putniņš and Lucey (2015)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2606587) found that New York futures usually lead London spot price discovery and that macro announcements change the balance.
- [Caporale, Spagnolo and Spagnolo (2015)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2686554) found that gold and silver differed from other commodities in their average response to macro news, with stronger spillovers after September 2008.

None establishes the specific two-session move starting at the close after a 50k miss.

### 3.2 Fresh dates, other assets and the contract clock

[Payroll ledger](gold/payrolls.csv) · [Earlier releases](gold/earlier_payrolls.csv) · [Summary](gold/summary.csv) · [Dated sources](gold/sources.csv)

A miss is a first print at least 50k below the survey. Ordinary means strictly inside ±50k. The [D15 roster](https://github.com/mayank201181/Claudemacrotrades/blob/6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac/research/d15/t01_events.csv) uses first vintages against Forex Factory, whose poll composition is unverified. Of 239 payroll dates in 2007–26, 216 have complete original paths, including 50 of 56 misses. All cells show **rises / observations and median price bp**, release close to the second following close. Flats remain in the denominator. Samples below ten are thin.

| Series and available releases | Miss | Ordinary | All |
| --- | ---: | ---: | ---: |
| D15 gold, 2007–26 | **37/50 +34.9** | 49/103 −5.3 | 122/216 +14.6 |
| One GC delivery, Feb 2000–Dec 2006, survey median | **16/37 −21.4** | 12/27 −18.6 | 34/76 −18.7 |
| One GC delivery, Jan 1998–Jan 2000, unverified forecast | 1/5 −108.8 | 3/6 +6.2 | 11/20 +42.4 |
| One GC delivery, Jan 2007–Mar 2024, frozen check | **29/41 +22.4** | 40/86 −16.8 | 97/176 +10.4 |
| GC using filed month cycle, after 26 Feb 2010 where quoted | 25/34 +29.4 | 34/65 +0.8 | 83/142 +17.4 |
| Gold ETF GLD, 2007–26 | 34/54 +33.4 | 55/111 −0.9 | 128/232 +12.1 |
| One silver delivery, Jan 2007–Mar 2024 | 29/43 +129.2 | 46/97 −11.6 | 98/191 +10.7 |
| Silver ETF SLV, 2007–26 | 31/54 +51.4 | 57/111 +6.6 | 122/232 +13.0 |
| Gold miners GDX, 2007–26 | 32/54 +54.5 | 45/111 −66.8 | 114/232 −6.4 |

**The genuinely earlier test disappoints.** In 2000–06 gold rose after 43.2% of misses versus 44.4% of ordinary releases. The earlier median move was negative. The 83 dated [Bloomberg medians](https://github.com/raj-rao-rr/BBG-ECO-EXCEL/tree/e7da7237a2a5b96e46aa8d963883172a68f91d87/Output) and the 25 separate [forecast proxies](https://github.com/vojtechbrezna/FML-project-repository_GROUP5_MacroeconomicSurprises/tree/b4b83a1914d5aedfc53c1c71e4fe7f5c05794478) all have actuals matching the Philadelphia Fed first vintages. No usable 1985–97 survey surfaced. A different price source on the modern dates agrees in direction, as required by the [frozen check](rules/gold.md). Those dates share the original shocks. A holder cannot assume the modern hit rate applies across regimes.

![Gold and peers, miss and ordinary release hit rates](gold/gold.png)

- **Mirror.** After a beat of at least 50k gold fell only 27/63 times versus 54/103 ordinary and 94/216 overall. The median was **+14.9 bp**. Fixed GC fell 21/49 versus 45/86 ordinary, GLD 28/67 versus 56/111. The miss result supplies no symmetric downside evidence for holders.
- **[CPI](gold/cpi.csv).** After a below-survey headline monthly CPI, fixed GC rose 36/64 (+39.4 bp) versus 31/68 in line (−25.2) and 95/191 overall (−3.0). GLD rose 40/80 (+4.8) versus 39/86 (−12.9) and 118/236 (+0.4). The futures comparison was positive, but the ETF hit rate equalled its full sample. A soft inflation print gives little independent support. The 238 observations omit November and December 2025. December 2026 comes from the TradingView snapshot.
- **Timing.** D15 uses 13:30 New York spot where available and daily or five-minute gold futures proxies otherwise. It excludes the uncertain 2012–13 spot timestamps. The ETFs use adjusted US equity closes. Different clocks can change the result. From the 4 December 2026 close through 8 December, D15 rose 37.3 bp and February GC rose 36.5 bp while GLD lost 66.3 bp.

**Contract and roll audit.** The [2010 COMEX filing](https://www.cftc.gov/sites/default/files/stellent/groups/public/@rulesandproducts/documents/ifdocs/rul022210comex001.pdf) and [2017 filing](https://www.cftc.gov/filings/orgrules/rule092617comexdcm001.pdf) put the active settlement period at 13:29–13:30 New York for February, April, June, August and December. [October joined in January 2026](https://www.cftc.gov/filings/orgrules/rules12102534239.pdf). The [delivery audit](gold/delivery_audit.csv) checks that cycle separately, with pre-2010 dates labelled as a backcast and month-end cutovers excluded. It identifies 139 archive windows from the filed period plus three dated Yahoo windows in October–December 2026. The generic August 2026 strip matched December GC, while the filed cycle called for October.

The frozen archive check holds its entry delivery through both following closes. **Roll is zero on every measured fixed path.** Its [terminal marks](https://github.com/robcarver17/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/docs/data.md#L702-L711) can be closes or settlements. [23:00 is a placeholder](https://github.com/robcarver17/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/syscore/dateutils.py#L601-L631). Only 1/176 archive paths exactly reproduced all three generic GC daily levels within half a cent. Direction agreed with D15 on 160/173 common windows and 37/40 misses. The median absolute return gap on misses was 5.8 bp. This confirms the direction on a labelled delivery, with no claim to have reconstructed each official settlement.

On the four switched payroll paths the outgoing GC mark at exit is unavailable. For the [archive strip](https://github.com/robcarver17/pysystemtrade/blob/a62269d27707806ba61f516791b71a9cd14cf268/data/futures/multiple_prices_csv/GOLD.csv), measure the roll on the last common mark before the change as 10,000 × (incoming FORWARD − outgoing PRICE) / entry PRICE. The residual follows a rolled position and stays outside the fixed-delivery counts. Times are archive labels.

| Release | Delivery change | Last common mark | Spread $/oz | Strip bp | Roll bp | Strip less roll bp |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 8 Jan 2021 | Feb → Apr | 11 Jan 21:00 | +4.00 | +44.87 | +21.62 | +23.24 |
| 4 Mar 2022 | Apr → Jun | 7 Mar 21:00 | +3.30 | +430.40 | +16.71 | +413.69 |
| 4 Nov 2022 | Dec → Feb | 4 Nov 23:00 | +13.00 | +262.21 | +77.12 | +185.09 |
| 10 Mar 2023 | Apr → Jun | 10 Mar 23:00 | +16.10 | +276.61 | +85.97 | +190.63 |

The same overlap calculation attributes +45.89 and +98.90 bp to GC roll on 11 September 2020 and 12 March 2024 CPI releases. For silver, the ledger's strip less constant-delivery difference is available for five of seven changes. On the remaining two dates, 4 November 2022 and 3 February 2023, prior overlap spreads were +59.75 and +87.11 bp. The latter exceeds the strip's +6.70 bp rise.

**[Same-year drift](gold/annual_drift.csv).** Subtract each year's average complete two-session return before counting positives. No year-end crossing enters the mean. The same-year estimate uses information unavailable at entry. GC stops in March 2024 and spot in November 2026. Terminal years use only the history observed.

| 2019 onward, above same-year mean | Miss | Ordinary | All |
| --- | ---: | ---: | ---: |
| XAU at 13:30, spot-only windows | 14/19 +32.4 | 12/28 −50.6 | 43/85 +5.7 |
| Fixed GC | 8/11 +20.5 | 5/16 −100.9 | 24/50 −20.7 |
| GLD | 14/22 +23.8 | 15/30 −1.2 | 49/92 +14.6 |
| D15 less GC strip average, roll exposed | 15/20 +39.8 | 12/28 −50.3 | 44/86 +5.7 |

Drift alone does not explain the recent results. Across all years with spot coverage, 30/45 misses beat the year's mean versus 40/88 ordinary. In the earlier 2007–18 D15 sample, 20/30 misses had a positive raw move versus 36/75 ordinary.

### 3.3 Chance after the search

The [20,000 shuffles](payroll_chance.csv) place 50 misses among the 216 eligible dates. The probability of at least 37 rises was **0.320%** with the add-one correction, versus an exact **0.315%**. Across [95,769 distinct directional comparisons](payroll_search.csv) covering five assets, eleven windows, cutoffs, groups and splits, all 20,000 searches produced a result at least this unusual. **Search p = 100%, [three-item BH q](joint_chance.csv) = 100%.**

**Grade C.** The fixed-delivery and matched comparisons pass. The search exceeds 5% and the result fails the 10% false-discovery test. The 100% measures how readily the search found *some* extreme cell under shuffled labels. A holder has evidence of a recurring pattern on these dates. The search gives no reliable basis for assigning 74% odds to the next release.

### 3.4 Matched controls

[44 matches](gold/matches.csv) from 50 usable misses gave **33/44 rises (+33.5 bp median)** versus **20/44 (−55.8 bp)** on ordinary releases. The mean paired difference was +51.6 bp. Exact matches used the latest Fed action and the side of the prior 200-day mean. The median gap between the two signed first moves was 5.6 bp in absolute terms. Of 44 pairs, 41 used the first hour and three used the release day. Three cases lacked trend and three lay outside 50 bp. Thirty distinct controls supplied the 44 pairs, including eight uses of 4 March 2016 (−56.6 bp). Reuse concentrates the control losses.

### 3.5 Fragility

[Strict rises / observations and median price bp](gold/summary.csv). Ordinary bands widen with the cutoff. Tightening phases include holds after the first hike through the first cut. The latest-decision rows require that action at the most recent meeting. These are descriptive splits.

| Condition | Miss | Ordinary | All |
| --- | ---: | ---: | ---: |
| ≥25k | 46/69 +32.5 | 29/66 −26.9 | 122/216 +14.6 |
| **≥50k** | **37/50 +34.9** | 49/103 −5.3 | 122/216 +14.6 |
| ≥75k | 27/35 +29.7 | 72/140 +7.5 | 122/216 +14.6 |
| ≥100k | 17/21 +32.5 | 95/174 +13.5 | 122/216 +14.6 |
| Since 2015 | 23/27 +42.5 | 26/55 −6.4 | 73/129 +12.2 |
| Since 2019 | 17/20 +33.5 | 13/28 −29.3 | 49/86 +10.8 |
| Excluding 2021–24 | 28/40 +58.6 | 44/89 −4.1 | 94/172 +14.6 |
| Unemployment below survey | 22/30 +27.6 | 18/37 −4.3 | 55/94 +22.2 |
| Above survey | 10/13 +65.2 | 18/34 +7.5 | 43/69 +19.2 |
| In line | 5/7 +84.6 | 13/32 −26.8 | 24/53 −16.4 |
| Latest hike | 4/5 +65.2 | 4/10 −57.6 | 16/27 +9.4 |
| Latest hold | 29/40 +34.9 | 39/80 −4.8 | 92/165 +14.3 |
| Latest cut | 4/5 +22.6 | 6/13 −4.1 | 14/24 +20.2 |
| 2015–18 hikes only | 2/3 +74.6 | 3/4 +20.7 | 6/10 +2.9 |
| 2022–23 hikes only | 1/1 +21.0 | 1/6 −73.0 | 9/16 +15.2 |
| 2026 hikes only | 1/1 +65.2 | — | 1/1 +65.2 |
| 2015 tightening phase | 5/8 +42.2 | 11/23 −5.3 | 21/41 +0.2 |
| 2022 tightening phase | 2/3 +21.0 | 3/12 −77.0 | 15/29 +8.8 |
| 2026 tightening phase | 2/2 +51.2 | — | 2/3 +37.3 |

The 2015–18 immediate post-hike hit rate trails ordinary releases, 2/3 versus 3/4, despite the larger median. With only one immediate post-hike miss in each later campaign there is little evidence for a distinct hiking-cycle effect.

### 3.6 Path after costs

The [ledger](gold/payrolls.csv) includes adverse, favourable and exit moves for a long position after **2 price bp round trip**. No event window crossed 31 December. The extremes are observed along the path, without an assumption that either could be captured.

| D15 miss sample | Median adverse | Median favourable | Median exit |
| --- | ---: | ---: | ---: |
| All 50, including five close-only bounds | −55.3 | +110.0 | +32.9 |
| 45 with observed spot minutes | −61.5 | +122.4 | +30.5 |

The worst observed adverse move was **−270.6 bp** on 1 February 2008. The best favourable move was **+752.3 bp** on 3 October 2008. All 37 winning exits remained positive at the assumed cost. Four daily proxies and 4 December 2026 have only entry and following-close bounds. For the latter the new five-minute tape differs from D15 by 0.26 bp at the first follow-up and 0.27 bp at the second. Retaining the original return avoids splicing marks. The GLD ledger has next-session highs and lows through the second close for all 54 eligible misses, with median adverse and favourable moves of −56.2 and +95.3 bp.

### 3.7 Current context

- [26 December calendar](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/us_calendar_tradingview_20261226.csv) for **Friday 8 January 2027, 21:30 Singapore**. A +70k forecast puts the inclusive miss boundary at **+20k or lower**. It moves one-for-one with the forecast.
- [28 December, 13:30 New York](gold/current.csv) put February 2027 GC at **$3,603.10/oz**, **6.13% below** the 50-close mean of $3,838.50 and **15.68% below** the 200-close mean of $4,273.05. The means use the generic series on the US equity calendar. The generic daily close was blank. Its completed five-minute bar (1,228 contracts) matched the dated February daily close (65,155 contracts). The gaps differ from the earlier D15 snapshot by under one price bp. No next-session live mark enters this comparison.
