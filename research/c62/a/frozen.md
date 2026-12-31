# C62 | Part A registration

The registered question is whether a fresh daily turn pays more WITH the weekly signal than AGAINST it. No outcome was run before sealing this file and the implementation. The companion `freeze.sha256` covers this document, the code inventory and inputs. Presentation code is separate. The price panel is fixed at its READY digest.

## Observations and information

* Use the 53 requested markets as quoted, in seven classes, from the first available day since 2000. The as-of cut is 31 December 2026 at 08:44 UTC. Each instrument ends on its own last retrieved completed observation. A gap over 30 calendar days begins a new history. Never fill forward between sessions. Retain the negative WTI observation.
* Cash indices use local trading dates. Yield closes are percent levels, with changes multiplied by 100 for bp. Spot and cash commodity series avoid contract rolls. OHLC equals the fixing wherever basis is close. Daily, weekly and path extrema there use closing marks. See coverage.csv for dates, stale tails, calendars and source clocks. Physical assessments and official curves are dated to observation. Public releases can lag. Interpret as a historical price comparison, without assuming execution on a public release. Also remove rates, energy and copper together and delay the entry by three extra sessions at the middle horizon.
* FX uses the last positive-volume hourly bid ending at 17:00 New York including DST, or a simultaneous indicative cross if marked. Only complete 24-hour sessions with a non-flat range use hourly extremes. Missing early histories and six unsupported pairs use clearly labelled Investing daily closes with unverified cut. No Yahoo daily price enters. Diagnostics compare same-date and prior-session absolute relative differences in bp, with separate hourly comparisons. Repeat with at least 1,000 consecutive verified NY clocks through t for any FX member, and separately only this FX sample.
* Work within the instrument at its own clock. No contemporaneous cross-asset price enters a signal. The dollar regime uses only earlier dates. The FX residual uses other instruments at future dates only on the outcome side.

## Signals

D is the observed daily bar. Weeks are Saturday through Friday, labelled Friday. Use all observed sessions in nonempty weeks, including the first. W-last is the latest Friday-ended week available at t, including Friday itself at its close. If Friday is missing the shortened week enters at the first print of the next week. W-now appends just the current week's OHLC through t to the preceding completed weeks. Each interim value starts from the last completed recursion. A Friday close cannot enter Thursday's state. These conventions adapt the pack's technicals/data.py weekly bars to irregular public histories.

* Trend is sign of SMA5 minus SMA35 on frame closes, ignoring rounding noise at 11 decimal places. Daily secondary trend is SMA20 minus SMA100 by sign. The slow daily proxy is SMA25 minus SMA175.
* Desk momentum starts at bar 35 from zero. Apply the priority order of trendlabels.compute. Strictly below prior five lows gives −2 and above prior five highs gives +2. Below or above SMA5 by more than b times the simple 20-bar mean true range gives −1 or +1. Within the band, −2 softens to −1 above the mean and +2 to +1 below it. Otherwise retain the state. b is 0.5 for FX and 0.25 elsewhere. Use the sign for direction. MACD histogram (12,26,9) and Wilder RSI14 minus 50 by sign are secondary from bar 35.
* Technical vote sums signed study states in the supplied indicators.evaluate catalogue, counting neutral as zero. Preserve net size and use its sign. Wait for 253 daily or 200 weekly bars. Pending readings implement the same formulas with an uncommitted final bar. No discretion over included studies.
* A turn requires a nonzero sign opposite the last nonzero sign and absent on all of the previous three observed bars. Three prior bars must be available. Ties do not turn. Greedily keep the first and suppress the following four sessions per instrument and signal definition. A zero judge is in neither arm. WITH is positive turn times judge, AGAINST negative. Ages in states_today are elapsed daily sessions since the displayed sign last changed, zero on the change, separate from event thinning. Default WITH_AGAINST uses current D momentum vs W-last trend.
* Verify all state and event columns by rebuilding every observed prefix at 25 panel dates sampled without replacement using NumPy default_rng(62025). Also compare running weeks against independent completed-bar calculations at cutoffs with over 1,000 observations.

## Endpoints and pooling

Let U be 1.2533 times the arithmetic mean of the 21 absolute one-session changes ending at t−1. Require positive U. For h in 5, 20, 60 sessions in order, the outcome is turn sign times (close at t+1+h less close at t+1) divided by U. No square-root scaling. Keep an event only with a complete horizon in the segment and same era. Report through 2018 and 2019–2026 separately and pooled. Nothing is selected on the later period.

| IDs | D event | W-last judge | Statistic |
|---|---|---|---|
| P1–P3 | desk momentum | trend | WITH less AGAINST |
| P4–P6 | desk momentum | momentum | same |
| P7–P9 | vote | vote | same |

Vote turns judged by weekly trend and momentum are also reported as secondary to resolve the shorthand “the vote”. No additional primary tests. P10 is weekly momentum following within 20 sessions after a contrary daily turn less matched non-turn days. P11 is 20-session high minus low in U, conflict less agreement. P12 is the probability of touching 2√20 U in the weekly direction within 20 sessions, conflict less agreement. Part B owns those three, lag analysis and the logistic model. Part D owns H4.

Each nonempty calendar week gets one vote within an arm, averaging its markets and dates first. Differences of those means retain unpaired weeks. Report events and distinct weeks. For uncertainty use week scores of centered arm means divided by their respective active-week counts, subtracting on shared weeks, zero on absent weeks. Bartlett HAC with 12 lags accounts for overlapping horizons. Report ±1.96 SE as descriptive bands. The formal luck cut uses shifts.

Round trip in U is the larger of twice the supplied A33 fixed quote charge where present and a level-based stress floor at t. Use 2 bp of absolute level for dollar pairs, 3 for crosses, 10 for Asian FX, MXN, BRL, ZAR and metals, 5 for indices, 15 for energy and 25 for gas. Rates use 1 bp of yield. These floors are assumptions. Publish the mapped charge and assumptions alongside results. No carry, financing, futures basis, hedge trading cost or slippage beyond the scenario. Gross gaps are the registered contrasts, with both arm costs, net means and net gap shown.

## Controls and grading

1. Replace every judge with daily 25/175 at the same turns. Report sign agreement. For the trend comparison, call it “the weekly chart is only a longer average” operationally if at least 90% of signs match and zero lies in the paired 90% increment band at all three horizons. This is a practical comparison, not proof of equality.
2. Match within market and segment, same daily trend, five nearest signed distances (close minus SMA20)/U in consistent units. Search only earlier dates at least 61 sessions back, ties to earlier dates, no weekly or turn requirement. Apply the actual event's sign and label to the mean of those five individually normalized changes. Match costs at their own dates.
3. Report the weekly sign alone on days with neither accepted daily vote nor momentum turn. Sign the change by the weekly judge.
4. Replace W-last by W-now. Report the gap on all eligible turns, label agreement and primary minus control on common support. Repeat excluding Friday for a separate diagnostic.
   
Beat a control only if the common-sample gross increment exceeds 1.645 times its paired HAC SE. Grade A needs a positive gap passing the family cut, positive gaps in both periods and superiority to both 1 and 2. B needs two of those three criteria. D takes precedence for a nonpositive pooled gap or a positive early gap reversing to nonpositive later. C covers the remainder. A grade measures evidence for the contrast, independent of absolute net profitability.

## Luck and secondary descriptions

* Use the 2,000 draws in shifts.csv, default_rng(62000), uniform nonzero whole-week offsets with replacement on the 1,409-week ring beginning Saturday 1 January 2000. Move the entire joint turn and judge tape forward by the same draw for every instrument and test. Preserve weekday, wrap dates on the common ring and skip unavailable destination returns. Keep destination costs, units and periods fixed. Recompute equal-week gross gaps. Zero-shift must reproduce all observed statistics. Two-sided p is (1 + count of absolute shifts at least as extreme)/2,001. Apply Benjamini–Hochberg at 10% to the 12 pooled tests. Until B exists, grade with its three p-values set to one, and give the other bound with three zeros. Period p-values are descriptive only.
* Rerun excluding the two highest gross-gap signal years for each cell, 2008 and 2020, and each asset class in turn. Show class, year and market estimates and the regime splits. High vol means U exceeds its 252-observation rolling median. Price side is relative to SMA200. Dollar direction is 5/35 on cumulative equal-weight USD-signed daily log changes of the nine G10 dollar pairs with at least six verified synchronous marks. Use the last regime strictly before the event date within five calendar days.
* FX residuals subtract entry level times trailing beta times the factor log change from entry to exit. Exclude the target pair, require at least five factor constituents, estimate beta by rolling covariance over variance on 252 observations through t−1 with at least 126 paired returns. Keep original units, signs and costs.
* Report each weekly trend × momentum sign cell with turn direction separate. For trend resumption inspect trend positive, weekly momentum negative and a positive daily turn. Compare first day of unanimous nonzero D and W-last trend, momentum and vote with subsequent unanimous sessions, then require W-now too. No event thinning for this duration comparison.
* Adverse excursion is the largest loss in U from entry close, floored at zero, over t+2 through t+21 inclusive. Use lows on up turns and highs on down turns. Report equal-week means and weighted event percentiles, splitting all-intraday paths from closing or mixed paths. All such splits, variants, stresses and paths are descriptive.

Sealed 2026-12-31T08:58:58.212556+00:00 UTC. SHA256 of code_pre.sha256 is `5d97766da5acc1c3834e141039a8f093e28b238472d4678c50ceed13cb2d57db`. Panel SHA256 is `dd5c8fbb45113409627e409f439040aad6e3a24db53d48ceec65bbb7dab8bff5`. Document digest is detached to avoid self-reference.
