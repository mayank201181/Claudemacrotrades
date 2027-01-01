# Which daily observations enter C23

**170 of 194 instruments qualify.** The panel covers 1,446,281 market dates through 24 December 2026. Of those, 733,366 have usable native highs and lows. The main history starts in 1975 for 42 instruments. Another 66 start before 2000. All 170 span eight years or more.

[Market ledger](data_sources.csv) · [Source intervals and overlaps](source_segments.csv) · [Quality screens](source_quality.csv) · [Yield calibration](rates_atr.csv) · [Contract checks](roll_checks.csv) · [Request receipts](input_receipts.csv)

## Coverage and timing

- The Technicals inventory at [42aca5a](https://github.com/mayank201181/Claudemacrotrades/tree/42aca5a51022c8baa44376c2bfb3ae48fcd24445/assets) has 144 files and 144 matching index entries. Of these, 120 qualify. The [Analogs catalogue](../../analogs/markets.py) adds 50 US-listed funds after removing the credit funds LQD and HYG and the duplicate EWZ. Coverage includes 75 FX instruments, 55 funds, 15 equity indices, 10 yields, eight commodity series, four curves and three volatility indices. Area groups follow economic exposure. A US-listed country fund still closes in the US.
- **164 have a 24 December observation.** DAX and BOVESPA last traded on 23 December. The ECB AAA curves end on 23 December. The latest Bank of England nominal curve is dated 17 December and the RBA F2 weekly release reaches 16 December. Never carry these forward. All dates refer to the instrument's market session. Source clocks are broad regional cutoffs. They cannot establish the exact historical release time of every official fixing.
- We use actual dated observations. We drop blanks, duplicate timestamps and identifiable stale marks, including unchanged flat exchange bars with no volume. An active candle or a repeated published fixing can be genuine. There are 23,574 adjacent equal closes. Dollar rates with a sustained flat history restart after the last run of at least 60 identical fixings. That affects CNY, MYR, THB and INR inside the study period. TWD restarts after a 31-day interruption in 1991. Each trim appears in the ledger.
- The 252 intervals in the [source table](source_segments.csv) mark changes of provider, observation cut or a long suspension. The same market can supply range history across a checked source change. Episode clocks and forward moves stop at that boundary. The volatility estimator requires 60 new changes. A gap above 30 calendar days also resets the range. Only the US 30Y and its two slopes have such a gap, from February 2002 to February 2006.
- Overlap columns report all available same-date comparisons between suppliers, including dates outside the selected segment. Gaps are absolute percentages of the earlier supplier's reading, or absolute bp differences for yields. A close and a fixing can differ materially even on the same calendar date. A small median gap supports the units and identity only.

## Metals and energy

The [London archive](https://github.com/unbalancedparentheses/forex-centuries/tree/a6ba656e060e0b3a7fb3176d52de5a8bfe7b9c74/data/sources/lbma) starts in 1968. Use USD gold PM and silver noon fixings from 2 January 1975 through 29 August 2000. Drop silver's Saturday 5 February 1983. Both Yahoo futures series start on 30 August 2000. These long histories answer a question about the metal across two different trading conventions.

| Market | Earlier fixing dates used | Overlap with front | Median gap | Mean gap | 95th percentile gap |
|---|---:|---:|---:|---:|---:|
| Gold | 6,444 | 6,228 | 0.304% | 0.444% | 1.330% |
| Silver | 6,485 | 6,276 | 0.800% | 1.101% | 3.153% |

The desk's 0.5% and 1.1% estimates are closer to the **means**. The comparison uses matched dates through 25 February 2026 and the raw futures close. The [pinned archive and file hashes](code/source_segments.py) fix the inputs.

Separately, NY spot BID history reaches 5 May 2003 for gold and 25 July 2014 for silver. Earlier hourly archive calls failed. Stooq offered a browser page and Yahoo had no matching spot-metal daily symbol. The 17:00 New York hour is primary. A short metal session needs at least 18 active hours and a final hour ending between 13:00 and 16:00 New York. This includes 24 December 2026. These data are dealer bids, and some shortened sessions can reflect source outages.

**Futures ranges use the unadjusted front.** After the [dated data correction](data_correction.md), gold, silver and copper moves and volatility also use the raw front. About a month of carry remains at a monthly switch. The original adjustment survives as a check. Brent, WTI and gas retain additive adjustment. On those paths we remove the estimated spread at a planned change of contract, carrying the cumulative offset back over earlier observations. The final anchor cancels in a price difference. This also works through the negative WTI settlement in April 2020. Spot and London fixings carry no roll.

| Start and source of adjustment | Same-day EIA pair | Earlier EIA pair within 7 days | Estimated open link |
|---|---:|---:|---:|
| 1985 WTI · EIA / Yahoo | 451 | 20 | 33 |
| 1994 gas · EIA / Yahoo | 346 | 17 | 32 |
| 2000 gold · Yahoo check | 0 | 0 | 269 |
| 2000 silver · Yahoo check | 0 | 0 | 315 |
| 2000 copper · Yahoo check | 0 | 0 | 315 |
| 2007 Brent · Yahoo | 0 | 0 | 232 |

- EIA contract 1 starts when paired contract history is available, 2 January 1985 for WTI and 13 January 1994 for gas. Yahoo supplies the front from 8 April 2024 after EIA's 5 April cutoff. During the EIA interval, use Yahoo bounds only where the closes agree within about half a tick and the official settlement lies inside them. Same-day median absolute gaps are below 0.001% for each front.
- The [calendar rules](code/sources.py) use planned US business holidays. [WTI and gas](../../analogs/markets.py) expire three business days before the adjusted 25th and next month's first day respectively. For SI, HG and early GC, the incoming leg starts on the penultimate business day each month. From May 2020 GC uses the last business day of January, March, May, July and November. Brent uses the earlier midmonth rule through 2015, then month-end with a December adjustment.
- For the adjusted paths outside the EIA pair history, link the previous close to the new open. [All 31 Brent gaps above 3%](brent_switches.csv) from Yahoo since 2007 carry warnings on affected card comparisons. This omits the entire switch-night move, including any genuine overnight shock. Calendar approximation, unreported early rolls and sparse trading can leave residual jumps. The [latest switch check](roll_checks.csv) matches all four daily prices and volume against each dated contract for all 100 observed contract sessions from the inferred switches through 24 December. This verifies six recent examples. Earlier expired contracts were unavailable, so these are estimates throughout the longer tape.

**On 24 December the Yahoo headline quote differs from the historical close.** For silver and copper the generic headers name March 2027 while the daily rows match December 2026. The header stands 77.55 bp higher for silver and 107.24 bp higher for copper. Brent and gas headers are 284.14 bp and 926.25 bp lower respectively. We use the consistent dated history, including for the current reading. The owner may see a different quote on a screen already displaying a more liquid delivery.

## Currencies

- The 74 pairs comprise 24 dollar pairs and 50 crosses. DXY is the separate 75th FX series. For 67 pairs the latest cut is 17:00 New York. Seven use the ECB reference rate through the end of the sample, EURINR, USDBRL, USDCNY, USDIDR, USDINR, USDMYR and USDPHP.
- Historical prefixes use Federal Reserve H.10 noon New York rates, some available since 1971, and ECB euro reference fixings where needed. Two currencies can be divided only at the same fixing. Switch to a new basis on the first date within 0.5% in the first 60 common readings. The ECB BRL observation of 11 February 2000 differs by more than 15% from H.10 and is omitted on both affected pairs.
- We build New York sessions from actual hourly bars. This avoids Yahoo's weekend daily date problem. Sunday evening belongs to Monday, a Friday close belongs to Friday, and New York DST sets the required terminal hour. We use Dukascopy BID or, for EURBRL, EURKRW, USDKRW, USDTHB and USDTWD, Yahoo hourly currency bars. Omit a date without a valid terminal hour. An incomplete session can supply a close but no bounds. Missing intervals are never filled with a prior quote.
- A missing direct dollar quote or one more than 50 bp from same-hour parity requires at least three distinct currency paths within 15 bp of their median to replace it. Use the actual path closest to the median, preferring an agreeing EUR path for CNH. This restores 7 January 2026 on USDCNH. For non-dollar crosses, same-feed legs can supply a missing direct quote or replace a gap above 50 bp. On EURHUF and USDHUF disagreements use direct EURHUF as anchor, avoiding reciprocal substitution on 18 March 2015, 8 November 2016 and 14 July 2017.
- The [parity check](source_quality.csv) finds no gap above 50 bp across 501,471 same-cut three-leg observations on 49 crosses. Some agree by construction. EURKRW has no common three-leg source cut. A derived close is an indicative parity, with bid-side asymmetry and possible timing differences within the hour. **No high or low is inferred from legs.**
- Currencies require all 24 hourly observations for a native daily candle. Remove both bounds on a one-hour wick more than 2% beyond the open and close and more than 25 bp beyond the previous hourly extreme. Among the last 252 sessions per FX instrument the largest remaining combined extension outside the prior/current close interval is 2.461% of their midpoint, on USDZAR on 9 March 2026.

## Yields, funds and index identities

- All yields and slopes are in bp. US nominal Treasury par rates use Fed H.15 before 1990. H.15 republishes the same series, with zero mean absolute differences on 9,249 overlapping dates, or 8,255 including the 30Y pause. This checks transcription. Subtract the shorter yield from the longer on common dates, and the 10Y TIPS yield from the nominal 10Y for T10YIE. Each of these four identities is checked after serialization.
- The Japanese 10Y uses Ministry of Finance observations, Australia uses RBA F2 and the UK uses a semiannual par rate from the Bank of England nominal spot curve. EU2Y and EU10Y are ECB AAA zero-coupon yields. These definitions distinguish fitted curves from individual bond yields.
- For the exit-margin stand-in only, calibrate the Rates and Curve family on 5Y, 10Y and 30Y Yahoo yield-index candles. The median same-day discrepancy from Treasury is 0.7, 0.7 and 0.5 bp respectively. Each supplies 4,771 valid 14-session ratios from 2006. The [median across the three](rates_atr.csv) is **1.71097867** times mean absolute daily change. This is a proxy for a slope's intraday range. We never subtract leg extrema. Full-sample calibration is descriptive and could not have been known in the earliest years.
- Funds use split-adjusted closes without reinvestment for the range, and distribution-adjusted values for moves. Cash indices use the provider's index convention, including the DAX performance index. Preserve Analogs' start floors on N225, ASX200 and SMH to avoid early calendar, benchmark and unit breaks.
- **24 exclusions** are individually listed. CSI300, FTXIN9, SET and HSTECH produced at most one Yahoo snapshot on a maximum-history recheck. The China Securities Index archive was inaccessible. HSTECH also has less than eight years of live history. Yahoo's MOVE symbol named a Northern Trust iBoxx instrument. The Bundesbank and MNB hosts were unavailable for DE2Y, DE10Y and HUF5YIRS. The [continuous DTCC archive](../../technicals/sdr_feed.py) starts on 3 December 2024, too short for 15 further swaps and the USD 5Y spread.

## Reproduction and limits

Use the repository's Python environment. The work directory must be outside the checkout. The first run accesses public endpoints. Replays from the same scratch cache verify response hashes.

```sh
git fetch --depth=1 origin 42aca5a51022c8baa44376c2bfb3ae48fcd24445
export C23_WORK=/workspace/scratch/c23
python research/c23/code/sources.py --prefetch
python research/c23/code/source_checks.py --check-contracts
python -m unittest discover -s research/c23/code -p test_sources.py
```

[Request receipts](input_receipts.csv) record UTC timestamps and SHA-256 for successful source requests used in the build or snapshot checks. The market ledger records normalized tape hashes. Vendor revisions, Yahoo's moving hourly window and expiration of dated contracts can prevent exact recovery from live feeds. The optional contract check requires those dated symbols. The remaining checks work on the normalized tapes.

[Quality screens](code/source_checks.py) count outsized one-day changes and near reversals using trailing dispersion. They flag 751 large observations and 132 reversals, with possible overlap. These include genuine events such as the January 2015 CHF break. They trigger review only. No winsorization or blanket removal follows from these screens. Individual historical prints remain subject to vendor error.
