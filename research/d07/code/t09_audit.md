# USDINR · what would let the breakout qualify?

[Scan](../stands_out.md) · [C12 splits and nearest dates](t09_states.md) · [Sources](t09_sources.csv) · [Signal ledger](t09_events.csv)

## Friday 18 December 2026

At 17:00 New York, USDINR was 92.295. Both rules failed on both clocks. Compare the observed mark with the maximum over the **previous** 20 observations. Annualise the sample standard deviation of 20 daily log returns ending on the signal by multiplying by √252, then express it in percent. It must be strictly below the interpolated 25th percentile of the previous 252 such RV estimates. The prior high excludes the current mark. Ties fail.

| Rule | Previous 20 | High | Current RV | Previous 252 RV estimates | 25th pct |
| --- | ---: | ---: | ---: | ---: | ---: |
| Closing marks | 19 Nov 2026 → 17 Dec 2026 | 93.2900 | 6.320% | 16 Dec 2025 → 17 Dec 2026 | 4.230% |
| Intraday highs | 20 Nov 2026 → 17 Dec 2026 | 93.2900 | 5.564% | 29 Dec 2025 → 17 Dec 2026 | 3.979% |

The main series uses US Federal Reserve H.10 noon New York **reference rates as close proxies** through 11 Dec, then the last Yahoo hourly indications ending 15:00, 17:00, 15:00, 16:00 and 17:00 New York on 14–18 Dec. A later H.10 replacement of that week can change the result. The second rule uses only Yahoo hourly bars aggregated by the weekday session ending at 17:00 New York. It compares the last observed hourly close by that cut with the maximum recorded intraday high of the prior 20 sessions. Neither source guarantees a tradeable Indian close.

## The first possible signal is six marks away

Hold the 18 Dec history fixed. At horizon h, **20 − h** known returns survive. The final price must exceed the highest surviving mark from the prior 20. Holding the sum of new log returns fixed, equal new returns minimise squared deviations. Set that common return to the larger of the surviving returns’ mean and log(remaining high ÷ spot) ÷ h. This gives a lower bound on breakout RV. The true test requires strictly clearing the high. Higher intervening highs can only make that harder.

For each h separately, the previous 252-estimate window contains 253 − h known values and h − 1 future RV estimates. Rank the latter above all known values for the largest possible lower-quartile threshold. The cap is the same at all six horizons within each clock. In [each example path](t09_bounds.csv) the price moves in equal log steps to one paisa above the remaining high, with no higher intervening print. Those paths attain the caps on both clocks. The first feasible examples are at +6.

To reproduce the bound from the table of inputs, let S and Q be the sum of the fixed log returns and the sum of their squares. With a equal to the chosen per-step return, the RV floor in percent is `100 × √(252 × [Q + h × a² − (S + h × a)² / 20] / 19)`. The 25th percentile cap weights the 63rd and 64th lowest known RV values by 25% and 75%.

| Marks | Known returns | Mark high | RV floor | Cutoff cap | Intraday high | RV floor | Cutoff cap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| +1 | 19 | 92.99 | 6.4956% | 4.2299% | 93.1975 | 6.5322% | 3.9794% |
| +2 | 18 | 92.99 | 6.1357% | 4.2299% | 93.1975 | 6.0324% | 3.9794% |
| +3 | 17 | 92.99 | 6.0335% | 4.2299% | 93.1975 | 5.1448% | 3.9794% |
| +4 | 16 | 92.99 | 5.3087% | 4.2299% | 93.1975 | 4.9993% | 3.9794% |
| +5 | 15 | 92.99 | 4.3958% | 4.2299% | 93.1975 | 4.4936% | 3.9794% |
| +6 | 14 | 92.98 | 3.3652% | 4.2299% | 93.1975 | 3.4375% | 3.9794% |

Both high thresholds for the next mark drop as the oldest high rolls off. The main series still has the 27 Nov mark of 92.99 in its window through +5. The horizon counts new observations after the 18 Dec cut. Holiday calendars may differ.

## Forward outcomes

Medians in percent from the signal mark to **+5 / +20** subsequent observations (n for both). Positive means a weaker rupee. The long sample screens 2 Feb 1999–18 Dec 2026 after a 2 Jan 1998 start. The intraday series screens 8 Jan–18 Dec 2026 after a 24 Dec 2024 start. Each counts its own observed calendar. The first signal in each run follows a day that did not qualify. Spacing takes the earliest signal then skips every date through its +20 mark and repeats before splitting by auctions. [Means, medians, quartiles, direction counts and crossed groups](t09_groups.csv)

| Filter | Closing marks | Intraday highs |
| --- | ---: | ---: |
| All | +0.01 / 0.00 (189) | +0.06 / −0.98 (8) |
| First in a run | 0.00 / −0.03 (124) | +0.06 / −0.87 (6) |
| Spaced | +0.02 / −0.01 (66) | +0.40 / −0.38 (2) |
| Any matched | −0.03 / −0.18 (106) | +0.06 / −0.98 (8) |
| No match | +0.06 / +0.14 (83) | — / — (0) |
| Injection only | −0.19 / −0.37 (27) | +0.48 / −0.66 (4) |
| Absorption only | 0.00 / −0.14 (42) | −0.70 / −1.42 (4) |
| Both | +0.15 / +0.43 (37) | — / — (0) |
| Spaced · No match | +0.01 / +0.07 (33) | — / — (0) |
| Spaced · Injection only | −0.18 / −0.37 (9) | +1.07 / −0.17 (1) |
| Spaced · Absorption only | +0.06 / +0.13 (8) | −0.28 / −0.59 (1) |
| Spaced · Both | +0.19 / +0.28 (16) | — / — (0) |

**Prior trend** uses the last observed mark before each signal. A means above and B at or below, in 50-day then 200-day order. Both 18 Dec states were BB. All 8 intraday-high signals had AA, so that series has no comparable BB event.

In the closing-mark sample, the +20 median was flat across 189 signals, but the mean was +0.35%. The middle half ran from −0.78% to +1.21%. A fade would have carried meaningful upside risk in USDINR.

| 50 / 200 | Closing marks | Intraday highs |
| --- | ---: | ---: |
| AA | +0.03 / +0.05 (145) | +0.06 / −0.98 (8) |
| AB | −0.19 / −0.66 (23) | — / — (0) |
| BA | +0.12 / −0.05 (7) | — / — (0) |
| BB | +0.10 / −0.10 (14) | — / — (0) |

The [standard comparison](t09_states.md) uses US 2y. The two alternative rows below use the FBIL government bond 2y semiannual par yield for the closing-mark sample. Measure changes over the last 5 and 21 local marks through the pre-signal valuation date, subject to a five-calendar-day staleness limit. Exact publication times are unavailable. The daily archive starts 7 Feb 2023. The two public histories coincide on 19 Oct 2026. At 18 Dec, its 5- and 21-observation changes were −23 bp from 10 Dec 2026 and −5 bp from 16 Nov 2026. The 2010–26 CFTC futures-only TFF files yielded no matching rupee contract.

| Alternative split | Yield rose | Flat or fell | Missing |
| --- | ---: | ---: | ---: |
| India 2y, 5 marks | −0.08 / −0.17 (19) | +0.01 / +0.05 (21) | 149 |
| India 2y, 21 marks | −0.01 / −0.10 (20) | −0.01 / −0.02 (19) | 150 |

## Auction records

Use **D−7 to D−1 calendar days** on the dated Indian releases, excluding the signal date. This clock uses the reported auction results, independent of cash settlement, maturity or any later net liquidity measure. A positive allotment on a named term, special or variable-rate repo, open-market purchase or USD buy/sell auction counts as injection. A positive variable-rate reverse repo or open-market sale counts as absorption. A two-sided auction or awards in both directions within the week count as both. Exclude routine fixed-rate facilities, generic LAF reports, advance notices and zero awards. A week with no match can include other RBI activity, including FX intervention.

The [release ledger](t09_auctions.csv) covers only windows needed by a signal or Friday’s reference. The public transcript mirror provides untruncated annual title indexes from 1999 through 17 Dec 2026. The release text dates agree with the indexed dates for the matched results. The sample includes 296 distinct reports after matching 5 additional cutoff releases to detailed results. Of these reports, 288 have positive awards and 8 show zero or nil. Notices 5592, 6671 and 6681 confirm the side of four older OMO results. Security-level cutoffs reconcile to totals where both releases were available. The ledger reports gross rupee allotments or OMO face values in crore and swaps in USD billions. No cash amounts are netted across instruments. The original PDFs and completeness of the third-party archive could not be independently verified. A title screen can miss differently labelled operations.

For 11–17 Dec 2026 there were three 14-day repo allotments on 14, 16 and 17 Dec, respectively **47,797 + 183,708 + 75,004 crore**, or ₹3.065tn gross. The last injection-only signal in the long series occurred on 23 May 2023. That split spans 8 years with qualifying observations. Policy, funding and volatility regimes differ across groups.

## RBI funding through year-end

As of the 18 Dec cut, the four identified December 14-day repos have **₹4.065tn** of scheduled principal reversals over 21–31 Dec. The 8 Dec award sits outside the seven-day historical filter. RBI’s 16 Dec Money Market Operations table, published 17 Dec, also shows the first three amounts and maturities. These are gross amounts before any replacement auctions or offsetting facilities. [Reversal dates and source IDs](t09_reversals.csv)

| Notice | Auction date | Offered ₹ crore | Awarded ₹ crore | Result | Reversal date |
| --- | ---: | ---: | ---: | ---: | ---: |
| 64145 | 2026-12-08 | 100,000 | 100,016 | 64147 | 2026-12-22 |
| 64189 | 2026-12-14 | 50,000 | 47,797 | 64191 | 2026-12-28 |
| 64200 | 2026-12-16 | 200,000 | 183,708 | 64203 | 2026-12-30 |
| 64208 | 2026-12-17 | 75,000 | 75,004 | 64209 | 2026-12-31 |
| 64224 | 2026-12-21 | 100,000 | Pending | — | 2027-01-18 |

A secondary summary of RBI notice 64224 dated 18 Dec at 19:05 IST reports a 28-day auction for Monday 21 Dec at 09:30–10:00 IST (12:00–12:30 SGT). Its ₹1tn notified size would almost cover Tuesday’s reversal if fully allotted. The original notice and size still need confirmation. This plan has no result at the Friday cutoff and is excluded from the historical split. Watch for a replacement of the larger 30 Dec maturity.

## Intraday cross-check

The Yahoo daily file had 244 closes outside its reported range among 5,978 complete bars from 1 Dec 2003 through 18 Dec 2026, so it was excluded. The hourly file has 517 observed sessions from 24 Dec 2024 through 18 Dec 2026. Its last bar ends at 17:00 NY on 341 of them. Median coverage is 19 hourly bars per session. No sessions were observed on 13–14 Jul 2026. Gaps can understate intraday highs. No missing marks are filled. Yahoo limits rolling intraday history. The script verifies the normalised numeric fields and stops if they change or expire.

**All qualifying dates on this clock** use the rate at the indicated hourly bar end in New York. The last two columns show cumulative moves in percent from that mark, with exact exit dates in the signal ledger. The eight observations reduce to two starts after spacing, in January and September 2026.

| Signal | NY end | USDINR | Prior high | RV / p25 % | RBI week | +5 % | +20 % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-01-16 | 17:00 | 90.6620 | 90.4070 | 3.17 / 3.80 | Injection only | +1.07 | −0.17 |
| 2026-01-20 | 17:00 | 91.0690 | 90.9950 | 3.10 / 3.80 | Injection only | +0.41 | −0.51 |
| 2026-01-21 | 17:00 | 91.5000 | 91.0690 | 3.18 / 3.79 | Injection only | +0.55 | −0.81 |
| 2026-01-28 | 17:00 | 92.0000 | 91.9650 | 3.67 / 3.74 | Injection only | −1.79 | −1.25 |
| 2026-09-15 | 17:00 | 95.8490 | 95.7900 | 3.64 / 4.09 | Absorption only | −0.28 | −0.59 |
| 2026-10-01 | 17:00 | 96.3100 | 96.1475 | 3.19 / 4.08 | Absorption only | +0.46 | −1.14 |
| 2026-10-06 | 17:00 | 96.3600 | 96.3300 | 3.04 / 4.08 | Absorption only | −1.12 | −1.69 |
| 2026-10-07 | 16:00 | 96.7600 | 96.4450 | 3.14 / 4.07 | Absorption only | −1.67 | −2.20 |
