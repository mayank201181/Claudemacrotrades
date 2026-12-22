# D08 · Six rules to confirm later

[Back to the ranked scan](stands_out.md)

These rules were selected after seeing the data. No confirmation has been run. Freeze the clocks, thresholds and instruments below. Use executable bid and offer prices, include fees and report skipped observations. Skip the entire trade if any required leg is missing. Ignore new signals until the previous trade in that rule has closed.

## 1. Buy the two higher-rate EM currencies against the two lower-rate ones

- **Signal.** Rank BRL, MXN, ZAR, INR and IDR by effective policy rate less the US target midpoint at 16:00 London one joint business day before entry. Use only announced rates. Assign +50%, +50%, 0%, −50%, −50% from highest to lowest. Within ties, average the occupied weights.
- **Trade.** At 16:00 London on the last joint day by 24 December, trade one-month USD forwards, using NDFs for BRL, IDR and INR. Use USD 100 on each side before netting ties. Unwind the same deliveries at 16:00 on the last joint day by 15 January. Require all five local markets, London and New York to have a business day on each joint date.
- **Compare.** Net USD P&L, worst daily loss and the mark by 8 January against identical 24th-to-15th windows in other months. A seasonal premium must survive forward points and bid–ask. [Currency evidence](code/t18_carry.md)

## 2. Buy USDJPY in a quiet uptrend

- **Signal.** At the last 17:00 New York close strictly before 24 December, require USDJPY above both its 50- and 200-session means and 20-session realised vol at or below its preceding 252-observation median. Both means include the signal close. No BoJ filter.
- **Trade.** Buy at the next tradable 17:00 New York close after the signal. Exit at 17:00 New York on January FX session ten, excluding weekends and 1 January. Include tom-next. No barrier or stop.
- **Compare.** Record the session-five mark and every touch 1% below entry. Compare the session-ten net return with the same setup from each other month’s last pre-24th close. [Yen states](code/t10_states.md)

## 3. Buy US 10y after a round-level crossing in a mixed trend

- **Signal.** Treasury CMT closes at or above 4%, 4.5%, 5% or 5.5% on D from strictly below. Require D−1 below its 50-mark mean and above its 200-mark mean. Include D−1 in both. One signal per day across levels.
- **Trade.** Buy the benchmark 10y Treasury on D+1, sell the same CUSIP at D+20, counting CMT dates. Use 15:30 New York, 13:00 on announced early closes. Include coupons and financing.
- **Compare.** Net P&L per entry DV01 at +12 and +20 against upward yield days with the same trend and no crossing. Restrict both groups to D−1 yields of 3.75–5.75%. Show each level separately given the [4.5% concentration](code/t16_states.md).

## 4. Short the original second Brent contract

- **Signal.** A run starts when ICE M1 minus M2 settles above USD 2/bbl after a close at or below USD 2. End at the first return to or below USD 2. Rolls do not reset the run. Take the first D with quoted M1(D−1) > M1(D−6) and spread(D−1) < spread(D−22).
- **Trade.** Short D’s M2 at the D+1 settlement and buy it back at D+20, counting ICE sessions. Hold the delivery fixed. Skip if it expires before exit.
- **Compare.** Net USD/bbl against first qualifying rallies with a flat or wider spread. Use unadjusted settlements and actual expiry dates. [Original deliveries and roll checks](code/t05_audit.md)

## 5. Sell only the ES holiday window, with wings

- **Signal.** At the last settlement before 24 December, require 20-session realised vol above the preceding 252-observation median. Use the following March ES future throughout. Require listed options expiring at the final regular US close by 31 December.
- **Trade.** At 10:05 New York on the next US equity session, sell the nearest-strike straddle, breaking ties down. Buy equidistant put and call wings at the smallest common width ≥2% of the future. Require simultaneous firm quotes and a net credit. Hold to expiry and immediately flatten any delivered futures.
- **Compare.** Net P&L divided by maximum loss (wing width less credit). Count the contribution of the worst year. Use the actual December premium given the [maturity mismatch with VIX](code/t14_measurement.md).

## 6. Short the Bund against swaps after the annual funding plan

- **Signal.** Use the first official Finanzagentur borrowing outlook in December for the coming year, whether or not it sets a record. D0 is the first joint German bond and EUR swap close at 16:00 Frankfurt strictly after publication.
- **Trade.** At 16:00 on the fifth joint session after D0, short the benchmark 10y Bund and receive fixed on a 10y EUR swap against six-month Euribor. Match DV01 once. Exit the same instruments at 16:00 on session twenty. Require a documented borrow quote.
- **Compare.** Net EUR per entry DV01, including repo specialness, accrued coupons and swap carry, against identical trades after March, June and September quarterly funding updates. [Supply dates and spread changes](code/t09_evidence.md)
