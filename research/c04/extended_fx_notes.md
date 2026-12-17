# Extended spot FX

* 66 additional direct pairs include 38 G10 crosses and USD pairs, plus 28 Asian and other emerging-market pairs. Combined with the 9 core pairs, these cover the full A49 spot inventory. DXY has a separate exchange clock.
* 197,138 clean sessions. 52 tapes reach 2026-12-14 at 17:00 New York, 12 are stale and 2 have no complete session (USDIDR, USDMYR). The first completed bar in this extension is 2003-05-05.
* 1,771 independent reconstructions matched the four price fields exactly, using up to 25 seeded observations plus each endpoint in 68 separate source histories. Seed 20261215.

## Session and source rules

[The adapter](code/extended_fx.py) reuses the C01 hourly readers, chronological Dukascopy quote guard and A49 NY roll and cleaning functions. A completed session requires 24 aligned hourly bars in the half-open interval from 17:00 on the preceding day through 17:00 New York, including both endpoint hours. Monday opens Sunday evening. Each bar uses direct quotes from a single source. There are no synthetic crosses, carried hours, fixings, daily Yahoo FX candles or price interpolation.

Downloaded and reused 343 public responses captured between 2026-12-14 23:55 and 2026-12-15 00:22 UTC. All observation windows stop at the original information cutoff. Both archived and uncompressed SHA-256 hashes are checked on replay.

The preferred source is Dukascopy hourly BID with positive volume. Reject its chart when at least 20 matched hourly closes differ from the same-pair Yahoo series by more than 1% in median absolute relative terms. If missing or more than seven calendar days stale, use a newer complete Yahoo hourly tape capped at 730 days. A separately verified Yahoo symbol can replace the primary Yahoo series only if it contributes more complete sessions without moving the last one earlier. Quote comparisons and feed choice apply to the downloaded snapshot.

## Separate provider histories

The core uses a single provider per pair. This extension retains an older verified BID history only if it ends more than 14 calendar days before the newer provider begins. The atlas resets both paths and volatility estimates at these gaps. Each date belongs to a single provider. No comparison window or subsequent path may span the boundary.

| Pair | BID first | BID last | BID rolls | Yahoo first | Yahoo last | Yahoo rolls | Gap in days |
|---|---|---|---:|---|---|---:|---:|
| EURHUF | 2007-03-19 | 2017-10-06 | 2,017 | 2024-12-17 | 2026-12-11 | 408 | 2,629 |
| USDBRL | 2007-03-14 | 2012-12-26 | 1,019 | 2026-12-02 | 2026-12-02 | 1 | 5,089 |
| USDHUF | 2007-03-14 | 2017-10-09 | 1,809 | 2024-12-17 | 2026-12-11 | 409 | 2,626 |
| USDTHB | 2017-02-14 | 2017-09-28 | 88 | 2024-12-17 | 2026-12-11 | 366 | 2,637 |

## Stale or unavailable tapes

The last segment counts completed rolls following the most recent gap exceeding 14 days. A long earlier history cannot repair a short current segment. Staleness is measured against the expected weekday close, so holidays can contribute.

| Pair | Last roll | Days stale | All rolls | Last segment |
|---|---|---:|---:|---:|
| EURBRL | 2026-12-02 | 12 | 2 | 2 |
| EURHUF | 2026-12-11 | 3 | 2,425 | 408 |
| EURINR | 2026-05-05 | 223 | 46 | 1 |
| EURKRW | 2026-12-11 | 3 | 195 | 85 |
| USDBRL | 2026-12-02 | 12 | 1,020 | 1 |
| USDCNY | 2026-12-10 | 4 | 24 | 4 |
| USDHUF | 2026-12-11 | 3 | 2,218 | 409 |
| USDIDR | unavailable | — | 0 | 0 |
| USDINR | 2026-03-06 | 283 | 22 | 7 |
| USDMYR | unavailable | — | 0 | 0 |
| USDPHP | 2026-12-10 | 4 | 154 | 1 |
| USDTHB | 2026-12-11 | 3 | 454 | 366 |
| USDTRY | 2026-12-11 | 3 | 3,445 | 368 |
| USDTWD | 2026-12-11 | 3 | 302 | 302 |

## Limits on additional history

* The table gives counts for verified, direct hourly Yahoo quote symbols alongside those for the selected Yahoo tape. Aliases share a vendor and cannot provide independent price confirmation.
* [FXCM's public H1 sample](https://github.com/fxcm/MarketData#candledata) and [this HistData instrument list](https://github.com/philipperemy/FX-1-Minute-Data/blob/master/pairs.csv) omit USDIDR and USDMYR. The [Cboe FX product catalogue](https://datashop.cboe.com/fx-top-of-order-book-historical-data) lists its IDR, INR, PHP, KRW and TWD dollar contracts as one-month NDFs. Those contracts are outside this spot universe.
* Stooq presented a browser verification challenge. The independent Dukascopy binary archive had already returned HTTP 429 in the [core data check](fx_notes.md). Neither was pursued. The ordinary public chart endpoint is distinct.

| Pair | Yahoo rolls | Alternate ticker | Alternate rolls |
|---|---:|---|---:|
| USDBRL | 1 | [BRL=X](https://query1.finance.yahoo.com/v8/finance/chart/BRL%3DX?interval=60m&range=730d) | 1 |
| USDCNY | 24 | [CNY=X](https://query1.finance.yahoo.com/v8/finance/chart/CNY%3DX?interval=60m&range=730d) | 24 |
| USDIDR | 0 | [IDR=X](https://query1.finance.yahoo.com/v8/finance/chart/IDR%3DX?interval=60m&range=730d) | 0 |
| USDINR | 22 | [INR=X](https://query1.finance.yahoo.com/v8/finance/chart/INR%3DX?interval=60m&range=730d) | 22 |
| USDMYR | 0 | [MYR=X](https://query1.finance.yahoo.com/v8/finance/chart/MYR%3DX?interval=60m&range=730d) | 0 |
| USDPHP | 154 | [PHP=X](https://query1.finance.yahoo.com/v8/finance/chart/PHP%3DX?interval=60m&range=730d) | 154 |
| USDTWD | 302 | [TWD=X](https://query1.finance.yahoo.com/v8/finance/chart/TWD%3DX?interval=60m&range=730d) | 302 |
