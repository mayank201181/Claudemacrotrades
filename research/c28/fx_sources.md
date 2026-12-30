# FX and spot bullion input audit

The common cut is 24 December 2026. Of 160,767 dated FX closes across 27 pairs, 118,588 have a quote in the hour ending at 17:00 New York. There are 118,352 such closes with observed daily bounds and 112,935 complete 24-fix grids. Spot gold has 6,050 usable ranges in 6,053 sessions. Spot silver has 4,546 in 4,560 sessions. Counts here describe the input tapes before eligibility, warm-up, forecast or inference filters.

**The main clock limitation is concentrated in eight pairs.** BRL, INR, IDR, KRW, MYR, PHP, THB and TWD have meaningful stretches on local or vendor clocks. Preserve the proxy label and read the strict NY17 result alongside it. For the other 19, the protocol requires NY17 at entry and on every future close. Nine of those 19 still have separate early daily histories for coverage. A thin market can print a narrower range than a liquid market even at the same terminal hour.

## Clock and coverage

- A session contains observed intervals starting at or after the preceding 17:00 and before today's 17:00 in `America/New_York`. Monday begins Sunday evening. Saturday, Sunday, January 1 and December 25 session labels are removed. The terminal UTC hour ends at 21:00 in EDT and 22:00 in EST. No evening-only fragment counts as a new day.
- `NY17` means the last observed quote in the hour ending 17:00, with no assumption of a tick exactly at 17:00. `NYhh_last` is the end of the last occupied hour when that hour ends earlier. A stale close is never carried forward to a later cutoff.
- At the cut, 22 FX pairs have `NY17`. The exceptions are MYR at 05:00, INR at 09:00, IDR and BRL at 12:00, PHP at 16:00 New York. Both spot metals end at 14:00. IDR has too few observations that day to supply an intraday range.
- The daily OHLC uses the first recorded open, highest high, lowest low and final recorded close. Require at least 18 occupied hours for ordinary FX and spot metals, 16 for the Dukascopy THB stream and six for the limited-hours Yahoo H1 feeds. Missing hours can still hide excursions. No linear interpolation or fill is used. Flat, suspect and sparser intervals retain the valid close only for price-change and coverage purposes.
- The separate hourly grid stores the highest and lowest completed **hourly closes**. Require NY17 and all 24 hourly observations for FX or at least 23 for bullion, with usable high and low. IDR and MYR have no complete grids. Empty files carry headers only.
- [Coverage by block](fx_sources.csv) gives dates, endpoint counts, hourly completeness, retained partial ranges and normalized file hashes. `n_sparse_hl` counts displayed intraday ranges with an incomplete fix grid. Changes of feed or gaps over seven calendar days split blocks. Disputed daily openings trigger additional resets. A short block may never furnish a qualifying study window.

## Public sources and handoffs

[Capture receipts](fx_receipts.csv) give exact public URLs, retrieval times in UTC and SHA-256 for the bodies used. The code adapts [C23 pagination and reference loaders](https://github.com/mayank201181/Claudemacrotrades/tree/b4c4555ac7683de6496729f564091696234231bc/research/c23/code) and reuses `technicals.feeds` for Yahoo identity and holidays, `hybrid.duka_guard` for basic candle checks and `hybrid.cnh_repair` for binary decoding. All raw and normalized prices stay outside the checkout.

| Segment | Source and role |
| --- | --- |
| DukaH | Dukascopy chart/json3 H1 positive-volume BID. The main source for liquid FX and spot metals. XAU starts 4 August 2003. XAG uses this feed from 28 July 2014. |
| HistData | [Pinned public HistData minute BID files](https://github.com/scottmudge/FX-1-Minute-Data/tree/16790bee09586373165573f30b6c6bb372897e84/2000-Jun2019) aggregated to H1. Early major and cross histories, NZD 2005–09, EURNOK from September 2008 through 2009, USDJPY Jan–Sep 2010, AUDUSD 2007–10, XAG from 4 May 2009 through 25 July 2014. Use the recorded start inside each requested block. |
| DukaBI5 | USDCNH BID hourly binary archive from 27 June 2012 through 21 April 2014. All 23 calendar-month files passed record-count and offset checks. |
| DukaCNH | Direct hourly USDCNH from 22 April 2014. Nineteen entire sessions replaced with verified hourly CNH as detailed below. |
| YahooH | Yahoo hourly FX chart, checked for ticker, quoted currency, granularity and hour boundaries. Eight mixed-clock pairs from 13 March 2024. Suppress flat repeats. THB previously has Dukascopy from 13 February 2017, usually ending 14:00 New York. |
| YahooD and numbered resets | Previous London opening, prior London bar's observed high and low and the new opening as endpoint. `LON00_proxy` is the second opening's date. London midnight falls at 19:00 New York on the preceding date, or 18:00 or 20:00 during DST mismatches. A quote may be delayed in thin markets. |

For BRL only the sustained active part of the discontinued Dukascopy feed, 3 October 2011 through December 2012, is used. Discard every flat BRL hour, even with reported volume. Yahoo daily covers 2003–04, 2007–08 and 2013 onward until the hourly handoff. The other years have long outages or faulty scales. Median BRL raw widths exceeded 300 bp in 2009 and 2010.

The [yearly Yahoo audit](fx_provider_audit.csv) separates provider availability from accepted proxy observations. The KRW proxy starts in 2008 after inconsistent opening levels and missing dates. MYR starts in 2007 after the peg and early wick problems. IDR starts in 2014 following abnormally wide and stale fields, including 89 closes outside the reported bounds in 2011. TWD uses 2006–10 then 2017 onward. Its 2012–15 median raw widths exceed 240 bp each year. INR, PHP and THB start with the December 2003 Yahoo history. Early USDZAR Dukascopy observations have incorrect units before the November 2004 restart. These are source-quality decisions. They can remove genuine stress along with bad observations.

## Independent date tests

[Daily alignment](fx_dates.csv) compares changes in each field with the reference on the preceding, same and next business dates. Log changes are clipped at ±5% **only for this diagnostic**. Business dates are aligned before missing pairs are dropped. Coefficients require at least 30 pairs. Federal Reserve H.10 conversions and ECB EXR are dated reference observations. H.10 is used for the audit only because publication can lag. ECB supplies PHP and IDR checks. There is no onshore CNY substitution.

- The EURUSD Yahoo close tracks the same-date Dukascopy terminal change in 2000–09 at 0.835. In 2011–18 the preceding-date correlation is 0.948 against 0.003 on the same date. Yet the high/low midpoint still aligns on the same date at 0.906. In 2019–26 these three figures are 0.952, 0.043 and 0.969. A blanket one-day shift would move the range to the wrong session.
- The INR Yahoo close versus H.10 also switches from 0.726 same-date in 2000–09 to 0.712 preceding-date in 2011–18. That latter period's INR opening correlates at 0.793 with the preceding fixing date. Early MYR alignment is much weaker. Its 2000–09 opening correlation with the prior fixing is 0.161.
- For the eight mixed histories the hourly last quote correlates most with the **same** official date in every case, from 0.641 for IDR to 0.989 for MYR. IDR's hourly midpoint is ambiguous at 0.535 prior versus 0.541 same. Yahoo's direct CNH hourly close against unrepaired Dukascopy NY17 observations has 0.997 same-date correlation on 695 paired changes. No Yahoo daily CNH history is used.
- All selected daily Yahoo timestamps are midnight Europe/London. The proxy interval combines only the preceding reported high and low with the currently observed opening. The prior opening must lie inside the reported prior range. Include the new opening in the extrema if it exceeds the prior range. Never use the current day's high, low or close at the new opening. Suppress ranges across missing business dates or with a wick over 2% beyond both observed endpoints. Flat repeats are omitted. A midnight proxy makes no claim to the New York close.

The archive [README](https://github.com/scottmudge/FX-1-Minute-Data/blob/16790bee09586373165573f30b6c6bb372897e84/README.md) describes fixed EST. [Hourly alignment](fx_archive_clock.csv) supports local New York wall time for this snapshot. With hourly changes clipped at ±0.5% for this check, same-hour EURUSD correlation after 4 August 2003 is 0.978 EDT and 0.969 EST. In the first overlap, May–July 2003, Dukascopy's next hour correlates at 0.945 and its same hour at 0.053. Use the minute archive through 1 August where available and omit that ambiguous early chart interval in gold. For XAG, 2014 overlap is about 0.995 same-hour in both seasons.

[Early minute checks](fx_minute_clock.csv) give supporting evidence for 2000–03. Mean EURUSD minute width at 08:30 exceeds 07:30 and 09:30 in all eight year-season cells, using a 100 bp cap for this diagnostic. Median final Friday observations are around 16:26–16:30 in both seasons. The archive clock before overlap remains an inference.

## Bad ticks and uncertainty

- Reject malformed, inverted, duplicate or nonpositive observations. Duka candles must have positive volume. The shared guard flags gross spans over 35% for ordinary FX, 60% for bullion or 12% for CNH, along with gross nearby discontinuities. A range-only flag can be rescued by minute evidence. More than a twofold span is rejected outright. A one-hour gap over 1.5 log % on both sides with adjacent endpoints within 1 log % is treated as isolated, using only hours inside that day's session.
- A Dukascopy wick over 2% beyond both hourly endpoints needs two distinct valid active minutes reaching halfway into it or one same-hour minute from the separate archive. Minute data are checked within the flagged hour only. In the standalone archive, flag an unsupported one-minute wick beyond 1%, gross spans above 35% or a minute over twice or under half the session median. Suppress disputed daily bounds and their hourly check. [Exceptions](fx_exceptions.csv) logs sources, dates and supporting counts. Entries can include provider overlap used to validate a clock.
- Both CHF series retain 15 January 2015. Eight USDCHF and nine EURCHF same-feed minutes support the respective large wicks in each flagged hour. The secondary archive does not reach that threshold. Treat the exact extremes as indicative bids. On 24 June and 7 October 2016 GBPUSD has 15 and nine supporting Dukascopy minutes respectively, plus 15 and three from the secondary file.
- For Yahoo daily, flag a new opening over 3 log % away from both the preceding opening and the already available ECB reference, sampled at or before the preceding calendar date with four days' tolerance. Require agreement within 1 log % on two other same-time Yahoo currency routes. A gap over 10 log % from the reference fails outright. No equivalent ECB TWD reference exists. These routes can share bad ticks. Forty-seven disputed openings were omitted. The source suffix advances after an omission.
- CNH replacements use whole observed Yahoo H1 sessions with at least 18 active quotes. Their terminal observations agree within 10 bp with both Dukascopy EURCNH/EURUSD and GBPCNH/GBPUSD. The largest differences are 2.88 and 5.98 bp. Both cross-checks share a publisher. Neither route supplies intraday extrema.
- [Six triangle checks](fx_triangles.csv) use only common NY17 quotes. In 2007–10 the original AUDUSD produced 69 terminal discrepancies beyond 50 bp against AUDJPY and USDJPY. A whole-block switch to the direct minute archive reduced that count to zero. On selected data no terminal difference exceeds 100 bp and no observed cross range extends more than 100 bp outside the broad corresponding leg envelope. Bid spreads and asynchronous last prints remain. No synthetic cross supplies a price.

## Reproduction

Run from the repository root in the study environment. Keep `C28_WORK` outside git. The default is `/workspace/scratch/c28`.

```sh
python research/c28/code/fx_sources.py
python research/c28/code/fx_test.py --verify
```

The first command caches by URL under `raw/fx` and verifies SHA-256 on reuse. It writes `bars` and `hours` under the work directory and regenerates the diagnostic CSVs. The second verified 477 raw downloads and 58 normalized files for this edition and ran 12 offline tests. Omit `--verify` to run only the offline tests. A later retrieval can differ through revisions, rate limits or the rolling Yahoo hourly window. Compare with the committed receipts and normalized hashes before treating a rebuild as the same edition. Exact replay needs a saved capture if a provider no longer serves the historical window.
