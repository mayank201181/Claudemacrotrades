# Hong Kong cash reopening

## What was known before Monday

The [calendars](t4_calendar.csv) put the last Hong Kong session at 09:30–12:00 HKT on Thursday 24 Dec 2026 and the next at 09:30–16:00 on Monday 28 Dec. Friday was the only closed weekday, with the mainland open and the US closed. The [22–25 Dec checks](t4_tail.csv) separate closures from missing values. The scheduled HSCEI opening print and the 28, 29 and 30 Dec closes remain unknown.

| Instrument | Start → end, December 2026 | First mark | Last mark | Change |
|---|---|---:|---:|---:|
| FXI | 24th 09:30 → 13:00 NY | 31.71 | 31.77 | +0.19% |
| KWEB | 24th 09:30 → 13:00 NY | 22.55 | 22.57 | +0.09% |
| SOX | 24th 09:30 → 13:00 NY | 9,789.19 | 9,743.25 | −0.47% |
| CSI 300 | 24th 15:00 → 25th 15:00 HKT | 3,929.4973 | 3,902.8423 | −0.68% |
| USD/CNH | 24th 12:10 → 25th 16:00 HKT | 6.68644 | 6.68405 | −0.036% |

The US session ran from 22:30 HKT on the 24th to 02:00 HKT on the 25th. There was no US cash return for the 25th US date. The mainland comparison omits 12:00–15:00 HKT on the 24th because its starting mark is that day's mainland close. The FX reading is provisional. A 17:00 NY close on the 25th was unavailable.

## How much of FXI's move reached HSCEI?

The proxy assumes a 1% FXI move implies a 1% HSCEI gap in the same direction. Their baskets differ. The fraction delivered is the sum of HSCEI percentage changes multiplied by the sign of each FXI move, divided by the sum of absolute FXI percentage moves. Reversals subtract. Large episodes carry more weight and a ratio above 100% is possible. These are observed ratios, with no fitted forecast.

All HSCEI changes start at the last HK close before the break and run to the stated print. FXI runs from the first US cash open after that HK close to the last US cash close before HK reopens. Figures give percent delivered (n) from 2005 to 24 Dec 2026.

| Endpoint | Late December | All qualifying closures | All comparable intervals |
|---|---:|---:|---:|
| Reopening open | 72.7 (16) | 80.8 (65) | 74.4 (5,177) |
| Reopening close | 102.8 (16) | 107.5 (65) | 77.9 (5,178) |
| Following close | 130.7 (16) | 141.8 (65) | 80.2 (5,157) |
| Second following close | 146.8 (16) | 131.6 (65) | 83.0 (5,138) |

Among openings in FXI's direction, the first close kept that direction on 9/12 late-December occasions, 43/51 qualifying closures and 2,935/3,923 comparable intervals. Preserving or extending the entire opening gap was rarer at 6/12, 27/51 and 2,030/3,923. A later close can finish in FXI's direction even if the open went the other way.

## Reading the tables

- [Every closure](t4_events.csv) uses consecutive XHKG sessions. Count Monday–Friday dates strictly between them and require a US or Shanghai cash session on a closed weekday. Fifty breaks had two weekdays and 15 had three. Late December means the last pre-break session was 20–31 Dec. Weekends and partial trading days do not count as closed weekdays. The last row is the pending exception. Calendar sources are exchange_calendars 4.13.4 (XHKG, XNYS, XSHG) and holidays 0.110 (HK).
- [HSCEI responses](t4_responses.csv) report percent changes from the pre-break close to the next open (gap), that session's close (D0), then the next two session closes (D1, D2). All qualifying outcomes finish by year-end. The wider comparison includes all consecutive HK sessions with observed endpoints and that same within-year horizon.
- [Market comparisons](t4_signals.csv) compare each nonzero move with those four returns, separately for rising and falling markets and for either sign. A match uses equal signs except for USD/CNH, where a fall corresponds to rising HSCEI. FX returns retain their quoted sign. Only FXI serves as the implied gap. Other ratios show relative move sizes. The holiday and all columns give the same measures for all qualifying breaks and all comparable intervals with that market available. A missing or flat indication never supplies a direction.
- [Timestamped marks](t4_marks.csv) use HKT throughout. US instruments start at the first available US regular-session open after the HK close. The initial US opening gap may reflect trading while Hong Kong was open and is excluded. Include every subsequent US gap. This captures the first closed weekday’s US opening gap whenever the US also traded on the last HK session date. ETFs include between-session distributions via the change in Yahoo's adjusted-to-close ratio. FXI and SOX cover all 65 breaks. KWEB begins 1 Aug 2013 with 40 breaks, one flat.
- CSI 300 runs from the last mainland close on or before the final HK session date to the last mainland close strictly before reopening. Since 8 Apr 2005, 39 valid pairs exist. Two breaks preceded the series and Shanghai was shut throughout 24 others. The same clock restricts the all-interval sample to 117 pairs.
- USD/CNH uses completed intraday bars in HKT, avoiding Yahoo daily FX date labels. From Feb 2011 through Nov 2026 use OANDA UTC bar starts plus one minute. For Dec 2026 use Yahoo UTC starts plus five minutes, with both current endpoints verified on one-minute bars. Exclude returns spanning the provider change. Use the first mark within an hour from the scheduled HK close plus ten minutes, then the last mark in the hour ending 30 minutes before the next HK open. There are 44 observed pairs, 17 before history and four missing starts (21 Apr 2011, 5 Apr and 28 Sep 2012, 8 Feb 2013).

## Pre-event state and provenance

[Splits](t4_splits.csv) use C12 HSCEI 5/21-session returns to the last HK close, above vs at/below 50/200-session means, and 20-session realized volatility divided by the median over the preceding 252 observations. US Treasury 2y moves (bp) use 5/21 observations to the last US date strictly before that HK close. No CFTC TFF leveraged-funds contract for HSCEI was found. The [five nearest states](t4_nearest.csv) use equal weights for these four groups and distances standardized over 65 qualifying events. The target is the 24 Dec state only. [Turn splits](t4_turn.csv) divide crossing lookbacks at the last available close by 31 Dec.

The [source log](t4_sources.csv) includes URLs, fetch times and hashes. Yahoo exchange-date bars end 24 Dec for HSCEI, FXI, KWEB and SOX. A public HSCEI archive supplied the missing 19 Mar 2012 close of 11,036.10. Its open remains unknown and affects only the wider gap comparison. Of 5,376 overlapping closes, only 25 Aug 2016 differed by more than 0.005, with Yahoo 9,515.36 retained against 9,504.78. CSI 300 uses Baostock through 24 Dec and Yahoo on 25 Dec after checking the prior close. Treasury and H.15 end 24 Dec, with 23 Dec the last usable rate for the HK state.

**Sources wanted.** Stooq's HSCEI history returned 404. A verified 19 Mar 2012 opening print and four missing early offshore yuan endpoints would complete those comparisons.
