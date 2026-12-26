# C23 | What the gold and silver counts measure

**The silver futures stay is 41 sessions old with every close inside. In the long series 87 of 106 previous stays ended sooner. Of the 19 that lasted this long, nine rose, nine fell and one was unchanged ten sessions later.** The spot count is two comparable stays since 2014. These are different histories.

**[Correction dated 26 December](data_correction.md).** The raw and previously adjusted runs have identical ranges, stays, ages and counts. Restoring the 30 October 2014 fall changes silver's ten-session mean from +0.92% to +0.63% across those 19 cases and from +0.13% to −0.56% across the eight from 2000. The raw metal fronts retain about a month of carry on a monthly switch.

![Past lengths and today's ages](01_metals.png)

## Four weeks at the low

Counts are completed stays, excluding the current spell, with 252 closes, a 10% entry and a 0.5 ATR margin. The second sample keeps starts from 2000. “Proxy” counts completed stays needing an estimated daily range at least once through confirmation. The joined histories use London through 29 August 2000 and Yahoo from 30 August. A stay cannot span that boundary.

| History, start, source | Completed | Proxy | At least 20 / 21 / 41 days | Since 2000 completed | Proxy | At least 20 / 21 / 41 days |
|---|---:|---:|---:|---:|---:|---:|
| Silver 1975, LBMA noon → SI=F | 106 | 103 | 38 / 36 / 19 | 51 | 48 | 13 / 13 / 8 |
| Silver 2014, Dukascopy spot | 22 | 0 | 3 / 3 / 2 | 22 | 0 | 3 / 3 / 2 |
| Gold 1975, LBMA PM → GC=F | 68 | 56 | 37 / 35 / 16 | 26 | 14 | 11 / 11 / 3 |
| Gold 2003, Dukascopy spot | 21 | 6 | 7 / 7 / 2 | 21 | 6 | 7 / 7 / 2 |

The “handful” intuition fits the shorter spot history. In the long silver series even **eight weeks** occurred 19 times. [Every date](stays.csv) and [the full-range check](one_atr/stays.csv) include ages, confirmation dates and whether the prior record held. Use the low side, L = 252, and a nonblank end. The [card history](silver.md) shows the actual age-41 entries.

## Reconciliation with the desk

Desk values below transcribe [the supplied checks, §§5–7](../../astra_tasks/C23_addendum_episodes_and_regime.md). Columns give **finished / shorter than N / reached N**. A dash means the desk did not specify the split. All long histories start in 1975 on the LBMA → Yahoo basis. “Proxy throughout” uses our market-specific multipliers even on days with complete highs and lows. “As used” takes real simple ATR14 wherever all 14 true ranges exist. The zero rule needs no proxy.

| History and exit | N | Desk | Proxy throughout | As used | Present start, age, outside |
|---|---:|---:|---:|---:|---|
| Gold, zero | 45 | 92 / 81 / 11 | 90 / 78 / 12 | 90 / 78 / 12 | Dec 14, 9, 2 |
| Gold, half ATR | 45 | 72 / — / — | 68 / 55 / 13 | 68 / 55 / 13 | Dec 14, 9, 2 |
| Gold, one ATR | 45 | 58 / 44 / 14 | 57 / 43 / 14 | 58 / 45 / 13 | Oct 22, 45, 13 |
| Silver, zero | 40 | 145 / 129 / 16 | 141 / 125 / 16 | 141 / 125 / 16 | Oct 28, 41, 0 |
| Silver, half ATR | 41 | 111 / 92 / 19 | 105 / 85 / 20 | 106 / 87 / 19 | Oct 28, 41, 0 |
| Silver, one ATR | 41 | 93 / 68 / 25 | 88 / 64 / 24 | 88 / 64 / 24 | Oct 28, 41, 0 |

**What can be traced to dates**

- **Standalone SI=F from August 2000, zero margin.** After 252 observed closes, accepting the first in-zone reading gives 52 / 48 / 4 at N = 40. Drop every tied close and it becomes the desk’s **53 / 49 / 4**. The extra one-day case is **4 September 2015**. Ties on 28 January and 5 March move the 252-observation window’s start from 8 September 2014 to 4 September 2014 when removed. Range position shifts from 10.31% to 9.91%. This reproduces the difference, without establishing which data treatment the desk used. Keep valid ties. The four long starts on the standalone basis are 14 May 2012, 12 April 2013, 2 September 2014 and 11 July 2018.
- **Why the since-2000 column differs from standalone Yahoo.** In the joined silver series the five London stays from March to July 2000 remain. A warmed range also sees two long futures starts, 8 February and 20 June 2001. The raw standalone series first observes the latter late in its life, on 30 August 2001. In all, the joined zero-margin series has 63 completions since 2000, six reaching day 40.
- **Gold, zero.** The 11 pre-2000 starts of 45 days or more are present. The longest is 110 days, 30 March to 3 September 1976. Another 47-day case runs 26 September to 1 December 2000, confirmed 6 December. Its entire stay is on GC=F. A cold restart of the range loses that case and four short ones. Allowing London data before 1975 solely to initialise the range adds two short 1975 cases and reproduces the total of 92, with 12 reaching 45.
- **Gold, one ATR.** With that earlier warm-up and proxy throughout, the diagnostic reproduces 58 / 44 / 14. In the study, actual true ranges separate 16 July–23 August and 4 September–10 October 2018. The proxy-only replay merges them into a 62-session stay. The current age jumps from 9 to 45 solely from the wider exit. Thirteen closes were outside. Spot gold’s day 46 on the narrower rule comes from a separate bid series.
- **Silver, half ATR.** The proxy combines 9 November 2015–18 December 2015 and 28 December 2015–22 January 2016 into one 51-session case. Actual ranges split it into 29 and 18. The same split does not occur at one ATR. Silver’s current age is insensitive to the margin because every close has been in the zone.
- **Remaining differences are unresolved.** With an earlier London warm-up and first observable entry, the diagnostic yields 70 gold completions at half ATR and 143, 108 and 91 silver completions at zero, half and one ATR using proxies. A warm-up alone cannot reconcile the full set. The desk gave counts, without its dates, source snapshot or calibrated ratios. No parameter was fitted to match them. The main and check results retain their precommitted starts and eligibility rules.

## Data checks behind the differences

- [LBMA archive](sources.md) from 2 January 1975 with Saturday 5 February 1983 removed from silver. Median absolute gaps to Yahoo were 0.304% over 6,228 common gold dates from 2000 and 0.800% over 6,276 silver dates. Means of 0.444% and 1.101% are closer to the desk’s stated medians.
- [Second Yahoo pull](metals_source_check.csv), explicit daily dates from August 2000. All 6,599 retained GC=F and 6,601 SI=F closes agreed. Seven and six flat untraded marks were excluded respectively. Restoring them alone does not change the primary reference counts. New York dates include both 29 and 30 October 2026. [All six futures calendars](calendar_audit.csv) match 252 of 252 expected sessions. The Yahoo header can display another contract. Use the dated daily row.
- [Calibration](atr_calibration.csv) from paired observations since 2006 gives 1.86463 for gold (3,414 paired windows) and 1.55803 for silver (1,162). A missing usable candle can force 14 proxy windows. SI=F has a close but no usable range on 17 December 2026, so its latest ATR is estimated. GC=F has a real latest ATR. A retrospective multiplier can use information unavailable in the early sample.
- [Reference counts](metals_counts.csv) and [dates](metals_dates.csv.gz) use the frozen checks. [Additional boundary counts](metals_boundary_check.csv) and [dates](metals_boundary_dates.csv.gz) isolate the post-freeze source diagnostics using all nonblank weekday marks. The latter admit the first in-zone observation without prior clearance. They do not feed the tests or cards.
