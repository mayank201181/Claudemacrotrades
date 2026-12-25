# 2 · Fade the dollar after a failed high

## What was known before the test

The [paper and code review](prior_research.csv) and [search receipts](literature_receipts.csv) precede this freeze. The search covered the Fed's FEDS Notes and IFDP indexes, NBER, BIS and AQR work on dollar drivers and momentum, and public GitHub READMEs combining DXY, 52-week highs, yields, regression, EURUSD and residuals. Yoldas finds that risk proxies improve the fit of two-year differentials. Jiang, Richmond and Zhang identify non-rate drivers that can persist. The two momentum papers give reason to doubt a reflex fade. The repositories implement related attribution, divergence checks and basket arithmetic. None of the sources reviewed tests the joint high, contribution, day-two filter and early stop below.

[D07 topic 6, fixed revision](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/t06.py) supplied the rule. Its code already embeds some full-scan numbers. No D07 outcome ledger, raw market panel or separate holdout result was opened to choose these specifications. The retrospective split can diagnose instability but cannot undo scan selection.

## Entry and event set

* Use D07's observed DX-Y.NYB daily close series, a proxy near 15:00 New York. At T, require a close **at least** the maximum in [T−364 calendar days, T), a complete year and a strictly positive 21-session simple gain. Keep every hit, including ties and repeats. A D07 run joins consecutive qualifying highs at most 20 DXY sessions apart before the day-two filter.
* Spread in bp = 100 × (US 2y yield in percent − arithmetic mean of EA, Japan, UK and Canada 2y yields in percent). Use D07's original series, splices and independent valuation dates as of each DXY close, maximum age five calendar days, all four foreign legs required, no extra lag. Publication may postdate valuation. This is a reconstruction, with no claim that every close or revision was available to trade in real time.
* Reuse D07 OLS with intercept on overlapping 21-observation simple DXY percentage moves versus 21-observation spread changes in bp. Include valid endpoints in (T−21 sessions minus three calendar years, T−21 sessions], requiring full lookback. Divide **slope × change in spread** by the 21-session percentage gain at T. Require signed contribution strictly below 25%, including negative values, omitting the intercept from the numerator.
* Require daily DXY at T+2 **strictly below T**. An intervening high does not reset T. The primary is **dxy_daily_10**, short from the T+2 daily mark to T+10 with no stop. Use the D07 eligibility boundary 2 March 2004 through 18 December 2026. Include earlier observations separately only where the same instruments and full warm-up can be obtained. No substitution, backfilled missing leg or reduced warm-up.

## Fixed family and execution

Cross the following five series with T+10 and T+20, with and without a stop. These 20 cells are the full inferential family for this item. Keep even unavailable cells. All share the **same daily signal and T+2 entry date**. The later clock tests execution after seeing the signal. Do not re-fit or re-screen at 17:00. Use DXY sessions from T for horizons unless specified.

| Prefix | Direction and marks |
| --- | --- |
| dxy_daily | Short daily DX-Y.NYB at both ends. Same-close entry and exit are benchmark marks and may be optimistic. |
| dxy_ny17 | Short DX-Y.NYB using the actual Yahoo 16:00–17:00 New York hourly close at both ends over the available rolling history. No daily fallback. |
| basket_ny17 | Short the fixed-weight six-FX geometric replica at 17:00 NY. Require all legs from D07-style OANDA bars or dated hourly 16:00–17:00 NY bars. Exclude pre-2005 snapshot history with uncertain clock. Compare common dates against direct hourly marks. |
| eurusd_ny17 | Long EURUSD at 17:00 NY on the same DXY dates, giving time to act on the daily close. |
| eurusd_native | Long EURUSD at 17:00 NY to the D07 asset-native +10 or +20 from T. Retain the common T+2 signal date so the lower daily close is known. |

The [published basket arithmetic](https://github.com/Eric-CYT/macro-watch/blob/96913a3851b7a781ba6cf43302eb4b817446ccb6/README.md) uses 50.14348112 × EURUSD^−0.576 × USDJPY^0.136 × GBPUSD^−0.119 × USDCAD^0.091 × USDSEK^0.042 × USDCHF^0.036. This is indicative spot replication, with basis and rebalancing risk.

* In every stopped cell, exit at the first observed daily DXY close **above the T close** from T+3 through the scheduled exit inclusive, at that date's corresponding series mark. Count even a last-day breach. No intraday trigger, threshold fill, trail or assumed exit at T. Measure stop frequency and overshoot. A 17:00 mark follows the daily trigger. Require complete scheduled marks even for a stop and drop missing actual fills, logging attrition. Do not count open trades as failures.
* Use signed simple returns in percent. Subtract a full quoted spread round trip, half on entry and half on exit. Calibrate per FX leg and clock on the last 20 weekdays through the data cutoff, using the median full relative Dukascopy spread from the final valid tick in the last minute before 15:00 or 17:00 NY. For DXY, use the sum of absolute basket weights times leg spreads at the relevant cut. If fewer than five dates are available for a leg, use that currency's historical quoted mean in [BIS WP 366, table A.1](https://www.bis.org/publications/working-paper-366-currency-momentum-strategies.pdf) and flag it. This is an execution allowance for a spot basket, excluding carry, commissions, slippage and margin. Reward/risk = average net winner divided by absolute average net loser, undefined if either side is absent.
* Apply the common 70/30 chronological split per completed cell, 35-calendar-day Bartlett HAC, two 1,000-draw nulls, global BH and grade rules. Match T's weekday and month on non-signal dates with the identical lower T+2 condition and full pricing window. Apply the same clock, stop and cost on placebo dates. Shuffle over those eligible dates including the events. No search over thresholds, positioning or first hits.
* For C12 use each underlying's own last observed close **before T**, daily DXY for dollar clocks and EURUSD for the long euro, five-session percentage change and 50/200-session arithmetic mean states. Show drop-best-event, decade and state splits and count distinct D07 runs for concentration. Overlapping signals are observations, not independently stackable bets. Quote the latest completed closes and dated futures positioning separately.

## Sources wanted

NBER Working Paper 16942 full PDF returned HTTP 403. The older BIS papers index URL returned HTTP 404. No alternative route was used to retrieve either unavailable resource.
