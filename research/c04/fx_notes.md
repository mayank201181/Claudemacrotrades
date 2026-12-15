# Spot FX data audit

* 45,432 complete rolls in 9 of 9 pairs. 8 reach 2026-12-14 at 17:00 New York (22:00 UTC). The first clean session is 2003-05-05.
* Dukascopy BID supplied 8 histories. Yahoo hourly supplied 1 (USDKRW). No Yahoo daily FX, carried hours, synthetic crosses, or cross-provider stitching.
* The longest uninterrupted segment falls short of 252 bars for USDKRW. 3 pairs contain 26 gaps exceeding seven calendar days. Method availability must be checked per pair and date.

## Construction and limits

[Source code](code/fx_source.py) uses the pinned C01 fx_fetch and fx.construct directly for AUDJPY, AUDUSD, EURGBP, EURUSD, GBPUSD, USDCAD, USDCNH, USDJPY, USDKRW from the A49 Hybrid inventory. Retrieval can follow the observation cutoff. The builder rejects every hourly bar ending after that cutoff. DXY follows the separate index clock.

C01 pages backwards through [Dukascopy](https://freeserv.dukascopy.com/) hourly BID data, applies the chronological Hybrid quote guard and requires positive volume. The independent same-pair [Yahoo](https://query1.finance.yahoo.com/) comparison uses only 60-minute bars within 730 days, with quiet-hour filling disabled. A median absolute matched relative discrepancy above 1% over at least 20 hours disqualifies the native chart. The entire hourly fallback can replace an absent feed or one ending more than a week early only if it supplies a newer complete session. The feed choice is a snapshot-level quality control. Historical venue selection and quoted highs or lows can change in a new vendor snapshot.

A49 technicals.data.ny_daily requires 24 distinct aligned hours in [17:00, 17:00) America/New_York, including both endpoint hours. Monday starts on Sunday. A49 clean(..., fx=True) checks OHLC, nonzero range, prior-price bounds and repeated closes. Genuine dislocations can be removed by the quote guard. Short gaps can alter elapsed time to the next observed bar.

## Verification

* 63 payloads with SHA-256 checks on both the response and its gzip. Retrieval ran from 2026-12-14 23:55 to 2026-12-15 00:07 UTC. Per-pair receipt digests also bind timestamps, URLs and provider status. New snapshots have distinct cutoff directories. Replays read only the captured bytes.
* Seed 20261215. C01's independent fx_check reconstructed 225 sampled sessions directly from raw hourly payloads with Python zoneinfo. All four fields matched exactly. Every normalized cut was checked against the weekday label and local 17:00.
* On 25 seeded Friday cuts, rebuilding daily sessions from only the selected provider's completed hours reproduced every OHLC observation through the cut. One second earlier the Friday roll was absent in every case. This test conditions on the provider chosen for the snapshot.
* 8 of 9 counts match C01 at each earlier endpoint. A count match does not establish price equality. Moving hourly history windows and gaps in the provider's chart can change counts.
* 8 of 8 native pairs have at least 20 overlapping hours for the independent comparison.

## Short, gapped, stale or quarantined histories

The final column measures the change in session count through C01's last observed date. The quarantine count includes hours from rolls already incomplete for another reason, counted once per affected session.

| Pair | Last roll | Status | Bars | Longest segment | Gaps >7d | Quarantines | Δ C01 |
|---|---|---|---:|---:|---:|---:|---:|
| USDCNH | 2026-12-14 | fresh | 3,017 | 2,778 | 1 | 19 | +0 |
| USDJPY | 2026-12-14 | fresh | 5,899 | 4,168 | 1 | 0 | +0 |
| USDKRW | 2026-12-11 | stale by 3d | 175 | 80 | 24 | 0 | -1 |

## USDKRW availability

* [2026-11 BID hourly archive](https://datafeed.dukascopy.com/datafeed/USDKRW/2026/10/BID_candles_hour_1.bi5) returned HTTP 429.
* Access check stopped at that response. This leaves the binary archive unverified. The native chart returned no usable hours and Yahoo's A49 comparison window is capped at 730 calendar days. A longer direct history of complete NY rolls could not be established from these sources.

## Whole-series substitutions

The A49 fallback replaces the entire native tape. A zero native count means the chart supplied no complete 24-hour sessions.

| Pair | Native rolls | Native last | Yahoo rolls | Yahoo last |
|---|---:|---|---:|---|
| USDKRW | 0 | — | 175 | 2026-12-11 |
