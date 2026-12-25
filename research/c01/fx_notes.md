# FX source audit

193,583 completed sessions across 48 of 48 requested pairs. 48 reach the expected 2026-12-11 New York cut. Dukascopy BID hourly charts supply 47 pairs. Yahoo hourly supplies USDKRW.

## Construction

* The universe comes from `technicals.feeds.assets()`. The 45 G10 pairs preserve the Hybrid quote convention. Add USD/CNH, USD/KRW and USD/SGD.
* `fx_fetch.py` uses the A49 chart request and public Hybrid transport. Each response has a URL, retrieval time and SHA-256 for both the payload and its private gzip copy. `fx.py` validates the bytes and applies the Hybrid quote guard to all Dukascopy hours in time order. Only positive-volume BID hours qualify.
* Yahoo 60-minute bars provide an identity check and possible whole-series fallback. Use a maximum of 730 days. As in A49, reject the native feed if the median absolute same-hour relative discrepancy exceeds 1% across at least 20 observations. If the native path ends more than a week early, use the fallback only if it has a newer complete session. Disable the dashboard's quiet-hour fill.
* `technicals.data.ny_daily` requires every aligned UTC hour in the local 17:00 to 17:00 window, including the first and final opening stamps. A Monday starts on Sunday. Apply `technicals.data.clean(..., fx=True)` to completed sessions only. The data files contain only observed rolls. The study segments each tape at gaps strictly longer than seven calendar days.

## Verification and gaps

* 43 of 48 counts match the A49 coverage ledger at its own per-series endpoint. A matching count alone does not establish identical quotes. The current Hybrid guard quarantines some extreme hours. Yahoo's rolling window can also move the available start date.
* `fx_check.py` reconstructed 1,200 sampled sessions directly from the raw hours using Python zoneinfo, up to 25 per pair with seed 20261214. All four OHLC fields agreed exactly. The replay produced byte-identical session files, cleaning log, source receipts and coverage ledger.
* 49 interruptions exceed seven calendar days across 22 pairs. The table counts elapsed calendar days between accepted session labels. The last column gives the number of accepted bars in the longest uninterrupted segment.
* The Yahoo hourly overlap check was unavailable for NZDSEK. See the coverage ledger for source errors.

## Tail exclusions and differences from A49

The guard can remove genuine extreme observations. A missing roll can shift entry or expiry to the next accepted bar, and a close-based stop cannot observe the missing session. This limits inference about tails. The table shows quarantine dates from the cleaning log and count differences from the A49 snapshot. The columns need not match because a quarantined hour can belong to an already incomplete session.

| Pair | Count change at A49 end | Quarantined sessions | Reason and date span |
|---|---:|---:|---|
| EURCHF | -1 | 1 | range 2015-01-15 |
| EURJPY | -1 | 1 | range 2007-04-02 |
| EURNOK | +0 | 1 | bounds 2011-07-07 |
| USDCHF | -1 | 1 | range 2015-01-15 |
| USDCNH | -18 | 19 | level 2025-03-03 to 2026-01-07 |
| USDKRW | -4 | 0 | Yahoo 730-day window |

## Gaps by pair

| Pair | Gaps >7 days | Largest gap (days) | Longest segment (bars) |
|---|---:|---:|---:|
| AUDCAD | 1 | 11 | 3716 |
| AUDCHF | 1 | 11 | 4702 |
| AUDNZD | 2 | 277 | 4141 |
| CADCHF | 1 | 11 | 4733 |
| CADJPY | 2 | 240 | 5451 |
| CADNOK | 1 | 20 | 596 |
| CHFNOK | 1 | 20 | 596 |
| EURAUD | 3 | 277 | 4163 |
| EURCAD | 1 | 11 | 5028 |
| EURNOK | 1 | 1868 | 4360 |
| GBPAUD | 1 | 11 | 4683 |
| GBPCAD | 1 | 11 | 3492 |
| GBPJPY | 1 | 1830 | 4388 |
| GBPNOK | 1 | 20 | 591 |
| GBPNZD | 1 | 277 | 4094 |
| NOKJPY | 1 | 20 | 591 |
| NOKSEK | 1 | 20 | 594 |
| NZDUSD | 1 | 1831 | 4385 |
| SEKJPY | 1 | 14 | 573 |
| USDCNH | 1 | 27 | 2778 |
| USDJPY | 1 | 277 | 4167 |
| USDKRW | 24 | 30 | 81 |

## Known undercoverage

A separate diagnostic sampled the midpoint month of 4 gaps over 90 days in the first completed download batch. The vendor's binary BID archive can contain records absent from its chart. The diagnostic counts hours with positive volume. It does not replace or splice observations. The backtest retains the A49 chart convention throughout.

| Pair | Archive month | Result |
|---|---|---|
| AUDNZD | [2010-05](https://datafeed.dukascopy.com/datafeed/AUDNZD/2010/04/BID_candles_hour_1.bi5) | 507 hours with volume, 21 complete 24-hour weekday windows |
| CADJPY | [2005-03](https://datafeed.dukascopy.com/datafeed/CADJPY/2005/02/BID_candles_hour_1.bi5) | HTTP 404 Not Found |
| EURAUD | [2006-12](https://datafeed.dukascopy.com/datafeed/EURAUD/2006/11/BID_candles_hour_1.bi5) | HTTP 404 Not Found |
| EURAUD | [2010-05](https://datafeed.dukascopy.com/datafeed/EURAUD/2010/04/BID_candles_hour_1.bi5) | HTTP 404 Not Found |
