# G1 and G6 independent challenge

**All 37 entries survive with the qualifications below.** Three draft gaps were corrected in G6 at `f86847b`. The scan now ages while open, the VIX badge waits for its regular cut, and fallback bars require matching hourly metadata. G1 at `502506f` also distinguishes a primary tie from no change. Both were compared with `6ca027b`. No private histories or authenticated services were used.

## G1 · Technicals and Trend

The [C05 ledger](../../g1/carryover.csv) contains each earlier ID once with its original severity. Of 38, 33 are fixed. TA04 recurred in the new overview. F13 has bounded quiet-hour carry, R03 preserves the upper-middle ER observation, R05 retains protected TM1 clocks and TA07 lacks complete vintage evidence. These are separate dispositions. The historical C05 study was not repeated.

| ID | Challenge and decision |
|---|---|
| G1-01 | A correct final timestamp could conceal historical shifts. The independent 52-week hourly fixture found two missing or wrong closes plus 626 extra labels on main. All 1,560 expected bars passed after the fix. A half-hour equity candle still lands on the later boundary. Fixture counts differ from the [observed tapes](../../g1/h4_main.json). |
| G1-02 | Previous-session SET is eligible before the bell and late after it in the fixed replay. The safeguard detects a wholly missed session. It cannot certify the final intraday print of an otherwise populated day. |
| G1-03 | With the shared calendar loaded and weekly selected over a daily card, all 122 weekly dates were wrong. All 97 intraday rows lacked UTC ends. Both counts fall to zero on identical inputs. [Digest replay](../../g1/spot.json) uses the full universe and corrected SET status. |
| G1-04 | A suspended tab can miss a clock event. After four hours the resumed Technicals table retained 97 rows and Trend still had its three filters on main. Both clear on the fixes. [UI replay](../../g1/ui_fix.json) separately covers refresh and failed requests. |
| G1-05 | The fixture pairs a late daily row with a current intraday bar and tests an equivalent futures alias. Only the current GOLD row survives agreement filtering. The five aliases follow the [documented ID map](../../../../docs/ta_summary.md). |
| G1-06 | The source counts neutral flags, including contraction. A latest opposing state can suppress an older flag, with no permanent cancellation rule. The selected four-hour denominator drops from 140 to 109 by excluding Rates. Repeated proxies are disclosed. |
| G1-07 | An artificial event two sessions back yields 24 eligible markets and one stale row. Main reports zero above a 20-row list. The draft reports 24 and still limits the display to 20. A separate pair of transitions from up and down into a primary tie both generated notices but blank cells on main. Both cells now show Flat. An unchanged control stays blank. A two-session window containing a short flip still scores +3. |
| G1-08 | A tie between two genuine directional episodes used to count as a second flip. Only one survives. The arithmetic bp spread from zero is allowed. The zero-valued FX denominator is still withheld. No claim of a live tie. |
| G1-09 | An offline 403 previously triggered three attempts and exported the synthetic exception detail. The draft stops on the first refusal. The verified JPY alias is explicitly retained. No evidence of an actual disclosure. |
| G1-10 | Body width alone misses the failure. [Cell and row tests](../../g1/mobile_fix.json) measure the inner wrappers and preserve all 54 TL1 rows. The old TM1 table was already usable. |
| G1-11 | The fixed lookback is an explicit study convention. The difference between observed FX and equity bar counts warrants a label. It does not justify changing published votes. |
| G1-12 | Retain the calendar-year comparator as a proposal. C05 E2 covers model flip distances. Here the question is how much calendar time the intraday vote actually spans. Require a dated anniversary observation and a tolerance. |
| G1-13 | Retain the family-dependence proposal. Omitting one family can reverse 14 of 118 fresh directional daily totals and 9 of 121 weekly totals. Including ties gives 26 and 36. This checks the entire eligible release before UI filters. C05 E3 tracks class breadth. |
| G1-14 | Retain as a lineage proposal. Two retained cards do not establish a same-date historical revision. A row date or a build ID alone cannot reconstruct the historical candle mix. |
| G1-15 | [Two scans](../../follow/peers.csv) agree on all dates and flags but differ on 11 peer scores. The earlier edition matches every Trend import. This is a timing disclosure. |
| G1-16 | [All 28 Trend imports](../../follow/render.json) used the year label. CFTC corrections alone do not change the Trend detail. The sparse NKY sample spans 271 weeks. |
| G1-17 | The [observed release](../../g7/actual.json) followed both Trend builds. The producer flag was valid when written. Six post-release checks now date the warning on every detail and no pre-release comparison warns. |

## G6 · Drivers, laggards and flows

**The five FX discrepancies have a verifiable difference in starting dates.** Each INR and IDR model publishes all five preceding joint fits plus its latest date. The missing 10 and 14 December sessions cannot be explained by factor gaps. USDSGD and USDCAD fits independently establish every required factor on those dates in the same build. The full set of five prior fits also rules out a skipped deficient fit in this interval.

The [date proof](fx_window.json) puts the five-close start on 4 December. The weekday scan uses 8 December and can carry only as far back as 7 December. The same two missing sessions bound the longer starts at 12 November and 15 September or earlier. The scan cannot start earlier than 13 November and 16 September. All six windows differ, including the INR monthly near-match. Only five differences exceed rounding tolerance. Neither unrounded returns nor the exact contribution of possible vendor revisions can be reconstructed.

| ID | Challenge and decision |
|---|---|
| G6-01 | A redraw-only fix left all five flags visible on idle resume. The revised draft removes them without a click and rechecks rows at UTC midnight. Tests cover exactly 30 hours and the first millisecond beyond, without remounting the other panels. A completely failed refresh preserves the last file. |
| G6-02 | An outlier-only day can no longer move the median date. A second print exactly on the 25 bp boundary keeps the day valid and preserves the raw two-print liquidity count. |
| G6-03 | A complete set of contracts by itself cannot validate a stopped conversion quote. [Synthetic replay](../../g6/adversarial.txt) rejects the missing latest native-period input. No claim about unobserved live prices. |
| G6-04 | Checked summer and winter with both Tokyo and New York. VIX alone and VIX paired with Tokyo also needed the regular US cutoff. The standalone Tokyo badge remains. Shortened-session metadata may differ from the regular fallback. |
| G6-05 | An absent fit and an empty horizon set are both distinct from a zero flag. The [receipt](../../g6/recompute.txt) separates missing, undated and partial cases. Public data cannot establish the exact reason for the missing fit. |
| G6-06 | An earlier valid hourly bar can fill the prior Tokyo gap even when the latest day exists. Three controls reject missing metadata, a wrong symbol and daily cadence. Whether the provider actually offered the absent close remains unknown. |
| G6-07 | [Live-file reconstruction](../../g6/recompute.txt) finds 11 earlier joint endpoints. Only the standalone move and dollar heading need different dates. Paired statistics keep their own endpoint. |
| G6-08 | The 164 weeks are available position dates, an upper bound on complete conversions. The 157-week convention follows pack I. A synthetic extra Monday and a shifted tail expose the original rank issue independently of live coverage. |
| G6-09 | [Concurrent render replay](../../g6/screen.txt) lets the older laggard response finish last. Cached Drivers data now stays on the newer render in both themes. |
| G6-10 | Both exact FX thresholds and both spread signs were included in 15 cases. Only zero spread changes failed on main. Both false tags disappeared. |
| G6-11 | Both closed Fridays in the 52-week fixture rejected Wednesday and accepted the scheduled Thursday. This tests the live FX endpoint. The frozen research study separately describes last-observed regressors. |
| G6-12 | A three-week roll retained old comparisons and the original DXY scale. A deliberately removed interior Friday still blocks both adjacent FX changes and its own index point. |
| G6-13 | Retain as a convention disclosure. Raw peer comparisons and the scaled beta can coexist when labelled. The date proof above rules out direct equality as a valid requirement on all six INR and IDR windows. |
| G6-14 | The two origin report dates are valid. The caption clarifies their relation to the previous completed week. Historical study coverage and the current 80-class panel differ. |
| G6-15 | All 128 sparse six-observation cases including ties now agree with a direct test on integer sums. A real model needs more history, so this helper defect cannot explain missing live fits. |
| G6-16 | Retain the Tokyo comparison proposal. Same-date association is valid for description. A second view using the US information set available at the close must keep common Tokyo observations. |
| G6-17 | Retain the frozen-fit proposal. Rolling betas legitimately include the attributed window. [Independent decomposition](../../g6/models.txt) supports the current arithmetic. A prior fit would isolate the effect of coefficient changes. |
| G6-18 | Retain the peer sensitivity proposal. Ten carried comparisons establish varying endpoint quality. They do not prove a flag would change. A sensitivity check needs an explicit minimum sample. |
| G6-19 | Retain the constant-class comparison. The 41 unavailable histories are optional. Neither the live footprint nor the historical register guarantees coverage for each comparison period. Separate missing vintages from launch and mandate changes. |
| G6-20 | [Both public editions](../../follow/cot_clock.json) contain a CFTC component. Six post-release headline checks withdrew it without dropping an unrelated bit. A delayed manager row alone leaves a current leveraged reading intact. The checks establish the expiry of the input, with no inference on the result of the next conversion. |

## Reproduction

Run in the audit checkout with the public snapshot cache and G1 and G6 sibling checkouts. The cache must include the 23 indicator shards read by [G1 public.py](../../g1/public.py). The screen test uses jsdom under `tests/`. All requests are mocked. The FX check validates the derived inputs against the audit manifest.

```sh
python -B research/c06/challenge/g1g6/edges.py
python -B research/c06/challenge/g1g6/edges.py ../g1 ../g6
python -B research/c06/challenge/g1g6/fx_window.py
node research/c06/challenge/g1g6/screens.cjs ../g1 ../g6
```

Compare with [main](edges_main.json), [fixes](edges_fix.json), [FX dates](fx_window.json) and [screens](screens.json). The G1 amendment passed 308 Python tests with 19 subtests, 18 Node tests and six overview rendering groups. The primary tie regression failed on the preceding draft at `c713d3f`. The G6 amendment passed the focused 50 Python and 21 Node tests, including the pinned public files and the 390 px Chromium checks. The preceding G6 draft passed 50 Python and 19 Node tests. The final COT changes at `af533bb` and `fe49020` passed the [release boundary review](../../follow/README.md). The expanded G6 run passed 101 Python and 27 Node tests.
