## G5 · Hybrid and Vol

**Verdict.** Vol counted exact Treasury moves as strict breaches and overstated the freshness of ranges. Hybrid's spot-based joint probabilities reconcile. Its scanner dropped standalone extremes and its forward screen overstated coverage.

### Verified errors

- **Treasury XML, 1Y through 15 Dec 2026.** US2Y five-session hits fall from 75 to 66 out of 246 and US10Y from 76 to 71. Replaying seven tenors removes six count errors and 17 incorrect move or RMS ranks across both curves. Terminal breaches exclude equality. Touches include it.
- **Freshness.** Of 10,145 ranked rows, 116 Brent and 40 FXI rows claimed 15 Dec with ranges only to 14 Dec. Brent also reached the brief. Date each measure by its last usable expiry and retry incomplete same-date caches. Yahoo had both complete bars at recheck. Original availability is unknown.
- **DTCC.** Three synthetic prints per supported cross exposed eight inverse keys outside Vol's catalog. All 100 routable pairs now reach the displayed key. Fixtures check both orientations, signed delta, premiums, notionals, prior points and tenor. No archived mark was relabelled. Actual lost print count unknown.
- **Scanner and labels.** KOSPI down / STI 63-session clears Extreme alone at percentile 99.231 and z 2.137. Score 52.5 stays below the 76.9 cutoff. The 1Y selector counted zero Extremes for 36 matches. Vol now separates fixed thresholds from straddle breakevens and labels hourly spot, near-ATM buckets and common-date slopes. No skew is inferred.
- **Hybrid rate thresholds.** At published strikes, 105 of 396 Treasury cells disagreed with integer ticks, including 31 joint counts. [Replay](../challenge/g2g5/thresholds_fixed.json) removes all 105 errors and corrects two of 35 exact 50 bp boundary cases in the regime control. Recalibrated strikes can differ.
- **Consumer checks.** Dates now appear without a swipe on all 85 Hybrid rows. Vol identifies 15 zero-sample ranks. Both readers now date [all 24 and 60 selected rows](../challenge/g2g5/readers_fixed.json) and state range units. The IV mark predates the RV cutoff in two of eight standalone ratios and seven of twenty bundle ratios. Each now has a separate freshness label. The bundle describes the nominal unrelated flags separately from the full test universe.

### Independent challenges

- All 24 spot cells and realised gaps match Gaussian tail calculations. No observed forward cell qualified. US10Y/US2Y matured counts and correlations match across three tenors. All 50 top Fisher flags match published inputs. Fresh histories agree on 9/9 tested flags and 5/9 rounded correlation pairs. Four involving NIFTY or SX5E differ by up to 0.032704. Exact vintages are unavailable.
- Of 952 Vol cells, 111 IV/RV readings and 105 cost/range ratios reconcile. All 700 same-date slopes match. Fifteen older common-date IV slopes pass dates only. SPX/NDX ranges and RMS agree across seven tenors, USDBRL RMS across three. All 63 shared FX coverage records match. Vol uses later verified closes on seven Asian indices. Copper and metals differ by source or instrument.
- RBA and BoE match flagged dates. **source_blocked** covers DTCC, Cboe, Westmetall and Dukascopy. Public medians and synthetic trades cannot recover raw reports. Yahoo confirms the latest VIX only. LME and LBMA references cannot reproduce vendor ranges.

### Ranked additions

1. **Vol, high / M.** Compare weekly curves on matched maturities with expiry span, forward share, dispersion and pool dates, following CME and Cboe.
2. **Hybrid, high / M.** Show paired counts, venue lag sensitivity and family-adjusted significance alongside signed 20 versus prior-250 shifts. The 607 nominal unrelated flags need context.
3. **Medium / M each.** Flag a spread containing its partner. Distinguish six unsupported IV routes from insufficient prints.

Run `check.py`, `market.py`, `fresh.py` and `replay.py CHECKOUT` under `research/c06/g5/`. Compare base and fix with `before.json` and `after.json`. Live histories may revise. The original renderer expected an obsolete details element. Its replacement tests sortable rows and expansion. Both pinned renderers, 293 targeted Python checks and the synthetic/public UI checks pass.
