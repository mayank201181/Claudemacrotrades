# FX calendar and data audit

**DESCRIPTIVE · 2026-12-16 cut.** 350 confirmed extremes across 16 of 18 targets. 4 use supplemental closes in the move, reversal or volatility history. Lack of an event can reflect limited history.

- [C01 reconstruction](https://github.com/mayank201181/Claudemacrotrades/blob/c6cfd84df28b3c2a50497035727c343dff599985/research/c01/fx.py) replays 105 archived public hourly responses, including empty responses and the CNY check. It checks both payload and compressed hashes. The native quote guard runs in time order. A same-hour median absolute difference over 1% on 20 or more matched observations rejects the native source. If the native series ends more than seven days early or is empty, a newer Yahoo hourly series can replace it. These checks are specific to the vendor snapshot.
- 68,857 complete 24-hour rolls and 1,054 separately marked closing-hour observations. Each spot close must come from the hour ending at 17:00 New York. Yahoo quotes are indicative. Thin markets can close locally hours earlier. An unchanged, flat closing hour is insufficient for a supplemental observation. The five thin pairs are listed below. No synthetic quotes, delayed fixings or missing-hour fills.
- DXY spans 1971-01-04 to 2026-12-15 (stale by 1 day). The early segment is a vendor reconstruction. C04 requires the previous close of the exchange index to agree with its closing window when the daily field is unavailable. No Yahoo daily currency candle enters any pair.
- The earliest accepted onshore CNY observation was 2025-01-08, later than the first offshore observation (2014-04-23). It cannot extend CNH. Empty native responses for several Asian pairs leave the rolling 730-day Yahoo hourly window. The separate Dukascopy binary archive returned HTTP 429 on the KRW probe, as in [C04](https://github.com/mayank201181/Claudemacrotrades/blob/08c2989f3e15f18dacade5fdb538ee58a260e86b/research/c04/fx_notes.md). The public chart service supplied the other histories.

## Thin-market coverage

| Pair | Complete | Additional | Adjacent weekdays | Last close | Age | Confirmed turns |
|---|---:|---:|---:|---|---|---:|
| USDKRW | 175 | 324 | 481 | 2026-12-15 | stale by 1 day | 2 |
| USDTWD | 302 | 198 | 481 | 2026-12-15 | stale by 1 day | 0 |
| USDINR | 22 | 211 | 170 | 2026-12-07 | stale by 9 days | 1 |
| USDIDR | 0 | 109 | 34 | 2026-12-07 | stale by 9 days | 0 |
| USDTHB | 454 | 212 | 646 | 2026-12-15 | stale by 1 day | 1 |

Insufficient consecutive weekday returns to estimate risk for USDIDR.
No qualifying confirmed turn for USDTWD.

## Checks and omissions

- The pinned C01 raw-hour audit exactly reproduced 397 complete spot sessions. A separate comparison checked 1,054 additional closes against the source bytes. Each event close matched the archived response at its source URL. Every event passed the prior-risk, excursion, time limit and first-reversal checks. Truncated histories gave the same sequence at up to three random confirmations per pair and excluded the corresponding reversal one day earlier.
- [Coverage](fx_coverage.csv) counts 82,820 common primary dates with the pinned C04 packed history. 0 log moves between consecutive matched dates fell outside the rounding bound. The SHA-256 binds the dated input closes and supplemental flags. C01 and each primary input retain their own clocks. No attempt is made to restore quarantined extremes, which can understate tail exposure.
- The range check excluded EURJPY on 2007-04-02.
- The range check excluded USDCHF on 2015-01-15.
- The level check excluded 19 sessions for USDCNH from 2025-03-03 through 2026-01-07.
- USDJPY has a 277-calendar-day gap between observed closes.
- NZDUSD has a 1,831-calendar-day gap between observed closes.
- USDTHB has a 2,629-calendar-day gap between observed closes.

## Additional local currencies

Only the matched local-market comparisons can use USDBRL, USDCLP, USDHKD, USDMXN, USDNOK, USDPHP, USDSEK, USDZAR. The C04 archive supplies rebased histories for the available G10 and EM crosses. Other currencies use the same hourly checks, including the observed final-hour supplement. Separate provider epochs require more than 14 calendar days between them. A minimum of 20 closes applies to these context-only inputs.
Excluded for sparse closing-hour coverage — USDMYR (6), USDVND (1).

## Replay

Run `python research/c08/fx_data.py --fetch` from the repository root with the [pinned revisions](revisions.json) available locally and the C01 dependencies. Use `--replay` with the captured private cache to recheck the bytes offline. A later download can differ as the hourly window rolls forward or vendors revise history.
