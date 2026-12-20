# Mexico · Separate the joint move from the closing high

[Scan](../stands_out.md) · [Dates and outcomes](t09_dates.csv) · [FX clocks](t09_clocks.csv) · [Intraday sources](t09_sources.csv) · [Market sources](market_sources.csv) · [C12 splits](t09_states.md)

## What was observable on 18 December

USDMXN closed at 20.1080 at 17:00 NY, above the prior 52-week closing maximum of 20.0030. It rose 1.00% from 17 Dec, equivalent to −0.99% for MXN in USD. The S&P/BMV IPC rose 2.40% in local currency to 69,837.42. The equity close precedes the FX cut.

**Both reference dates are 17 Dec.** Over the last 5 / 21 closes, USDMXN moved −0.47% / +5.54% and stocks moved −1.88% / −1.38%. USDMXN was above both its 50- and 200-session means. The IPC was below its 50 and above its 200. USDMXN 20-day RV was 1.22× its trailing median. The only other case with a falling USDMXN week and rising month was 20 Oct 2008. Its 8.83× RV makes it a poor match.

CFTC leveraged funds (CME code 095741) held a net long of 52,756 MXN futures as of Monday 14 Dec, published 16 Dec. The 16 Dec observation released Friday 18 Dec was +13,509 contracts. Only the earlier report was available at Thursday’s close. There is no matching equity-index TFF series. For the US 2y control, use the last available CMT mark by the NY 17:00 pre-close. Lag US controls one US calendar day for noon and Mexican cash marks to avoid uncertainty over same-day publication.

## How much the clock matters

Medians in %, each cell **+5 / +20**, from the signal-day close to each market’s own fifth and twentieth subsequent closes. In the delayed row enter at the first subsequent close and hold for another five or twenty sessions, ending at +6 or +21. No carry, dividends, bid/ask or financing. In the NY 17 sample MXN rose in 3/6 at +5 and 3/5 at +20. IPC rose in 4/6 and 3/5. Small samples and opposite signs on either side of the central observations make the +5 FX median unstable.

| Filter | n | MXN % | USDMXN % | MEXBOL % |
| --- | ---: | ---: | ---: | ---: |
| NY 17 · all | 6 / 5 | −1.52 / +0.57 | +1.58 / −0.57 | +0.60 / +3.19 |
| NY 17 · 52w closing high | 1 / 0 | +0.38 / — | −0.38 / — | +0.99 / — |
| NY 17 · multi-print signals since 2005 | 4 / 3 | −3.57 / −1.44 | +3.70 / +1.46 | +0.17 / −2.88 |
| NY 17 · delayed entry | 6 / 5 | +0.36 / +1.23 | −0.35 / −1.22 | +0.86 / +3.70 |
| Daily labels incl. Nov 2003 | 7 / 6 | −0.67 / −0.23 | +0.67 / +0.23 | +0.21 / +1.02 |
| H.10 noon · all | 17 / 16 | −0.16 / −0.84 | +0.16 / +0.85 | +0.73 / +5.12 |
| H.10 noon · 52w high | 4 / 3 | +0.71 / +4.12 | −0.70 / −3.96 | +0.96 / +8.07 |

For the 25 Nov 2026 signal, the fifth close fell on 2 Dec for both markets. The common FX history changes source on that date. The peso gained 0.38% on the combined series, 0.34% using OANDA throughout and 0.28% using Yahoo throughout. Only 17 FX and 17 IPC closes followed by the cutoff.

## NY close candidates

Require IPC up at least 2% and MXN in USD down at least 0.8%, both from the same previous trading date. Test the exact reciprocal FX move, 100 × (prior USDMXN / current USDMXN − 1). Taking USDMXN up at least 0.8% instead produces the same NY dates here. Both markets are observed on the same date at different times. A closing high requires a USDMXN close above every available close in the preceding 364 calendar days, with a full year of history. Using the prior 252 marks gives identical labels on the candidates. Intraday spikes do not enter this test.

From 7 May 2002 through 18 Dec 2026, 5,995 sessions had matching previous dates and 206 cleared the equity hurdle. Eight daily labels cleared both hurdles, including 18 Dec. All eight had matching prior dates. Applying the [C12 last-hour rule](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/early_sources.md) to both sides of the FX signal removes one date. The last available one-minute quote starts at 15:59 NY on both 11 and 12 Nov 2003. The 20 Sep 2002 and 4 Jun 2003 quotes started at 16:48 and 16:58 respectively, each the only print in its daily bar. The earliest date qualified as a high at H.10 noon but has less than a year of NY 17 history. The full signal comes after the equity close. D0 IPC exposure assumes a fill before FX confirmation.

D0 changes start at the prior close. All other changes start at D0 and end five or twenty subsequent observed closes later, in %. Every endpoint date is in the ledger. For example, the fifth FX close after 24 Apr 2009 fell on 1 May and the fifth local equity close on 4 May. An em dash denotes an unfinished horizon.

| D0 | FX | 52w high | MXN D0 | IPC D0 | MXN +5 / +20 | USDMXN +5 / +20 | IPC +5 / +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2002-09-20 | Single print | unknown | −1.01 | +2.55 | +1.00 / +3.08 | −0.99 / −2.99 | +0.21 / +3.19 |
| 2003-06-04 | Single print | no | −2.85 | +2.24 | +0.18 / +0.57 | −0.17 / −0.57 | +1.31 / +3.98 |
| 2003-11-12 | 15:59, excluded | no | −1.24 | +2.08 | −0.67 / −1.02 | +0.67 / +1.03 | −2.20 / −1.15 |
| 2008-10-20 | NY 17 | no | −1.35 | +2.33 | −3.96 / −1.44 | +4.12 / +1.46 | −18.74 / −8.42 |
| 2009-04-24 | NY 17 | no | −1.22 | +3.45 | −3.22 / +1.15 | +3.33 / −1.14 | +1.91 / +7.16 |
| 2024-06-04 | NY 17 | no | −0.95 | +3.24 | −3.92 / −2.14 | +4.08 / +2.18 | −0.66 / −2.88 |
| 2026-11-25 | NY 17 | yes | −0.95 | +2.99 | +0.38 / — | −0.38 / — | +0.99 / — |
| 2026-12-18 | NY 17 | yes | −0.99 | +2.40 | — / — | — / — | — / — |

The [clock ledger](t09_clocks.csv) checks the OANDA daily close against the last archived minute before 17:00 NY. It reports the bar start and the difference between each provider and the selected quote in return bp. Yahoo’s 16:00 hourly bar ends at 17:00. Early single prints verify the last available mark only. USDMXN RV and trend use the shared daily history, which includes earlier winter approximations. The published Dukascopy metadata dates its first hourly MXN quote to March 2007.

## Nearest pre-states with five closes available

Separate C12 rankings by asset, with the 17 Dec 2026 state as reference. Outcomes in % run from signal close through the fifth or twentieth subsequent close. These ranks include the recent high because only +5 is required. The [full-window ranking](t09_states.md) requires both outcomes. The FX ranking has only two earlier TFF observations, so the positioning scale is particularly fragile.

| # | FX signal | Distance | USDMXN +5 | +20 | IPC signal | Distance | IPC +5 | +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2009-04-24 | 0.89 | +3.33 | −1.14 | 2026-11-25 | 0.98 | +0.99 | — |
| 2 | 2002-09-20 | 1.14 | −0.99 | −2.99 | 2003-06-04 | 1.04 | +1.31 | +3.98 |
| 3 | 2008-10-20 | 1.14 | +4.12 | +1.46 | 2002-09-20 | 1.26 | +0.21 | +3.19 |
| 4 | 2003-06-04 | 1.44 | −0.17 | −0.57 | 2008-10-20 | 1.31 | −18.74 | −8.42 |
| 5 | 2024-06-04 | 5.02 | +4.08 | +2.18 | 2009-04-24 | 1.33 | +1.91 | +7.16 |
| 6 | 2026-11-25 | 5.39 | −0.38 | — | 2024-06-04 | 1.45 | −0.66 | −2.88 |

## Independent H.10 noon screen

The Federal Reserve H.10 series runs through 11 Dec, stale by 7 days. Screen 2 Jan 1998 through that date, using 1996–97 only for the FX warm-up. Of 6,568 observations with matching previous dates, 316 cleared the IPC hurdle. Seventeen cleared both. The quote-direction shortcut would add 28 Aug 1998. Four of the six historical NY 17 signals also pass at noon. Noon FX is known before the cash close and holiday schedules differ. These windows describe a separate set of events and cannot fill 18 Dec. The C12 reference remains the 17 Dec NY close.

D0 compares each market’s prior mark to its mark on the event date. Changes in % run from then through the fifth and twentieth subsequent H.10 noon fixes and IPC cash closes respectively.

| D0 | FX | 52w high | MXN D0 | IPC D0 | MXN +5 / +20 | USDMXN +5 / +20 | IPC +5 / +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1998-01-12 | Noon | no | −2.53 | +3.06 | +0.97 / −2.36 | −0.96 / +2.42 | +1.85 / +0.75 |
| 1999-05-26 | Noon | no | −1.22 | +3.26 | +0.08 / +2.06 | −0.08 / −2.02 | −3.88 / +0.34 |
| 2000-06-08 | Noon | yes | −1.17 | +2.03 | +0.54 / +4.12 | −0.54 / −3.96 | +3.12 / +14.79 |
| 2000-12-21 | Noon | no | −1.56 | +2.11 | −0.34 / −1.87 | +0.34 / +1.91 | +5.80 / +17.38 |
| 2001-01-03 | Noon | no | −1.24 | +5.41 | +0.22 / +1.06 | −0.22 / −1.05 | −0.73 / +10.92 |
| 2002-07-24 | Noon | no | −0.95 | +2.00 | −0.97 / −0.85 | +0.98 / +0.86 | +0.19 / +4.28 |
| 2002-09-20 | Noon | yes | −1.75 | +2.55 | +0.88 / +3.09 | −0.87 / −2.99 | +0.21 / +3.19 |
| 2003-06-04 | Noon | no | −1.13 | +2.24 | −2.17 / −0.84 | +2.21 / +0.84 | +1.31 / +3.98 |
| 2008-11-13 | Noon | no | −1.47 | +4.81 | −2.00 / −1.77 | +2.04 / +1.81 | −7.40 / +6.80 |
| 2009-03-23 | Noon | no | −0.93 | +5.08 | −0.76 / +7.08 | +0.77 / −6.61 | −4.01 / +5.57 |
| 2011-08-09 | Noon | no | −1.35 | +2.02 | +0.78 / −1.01 | −0.77 / +1.02 | +4.84 / +6.35 |
| 2011-10-18 | Noon | no | −0.98 | +2.60 | −0.16 / −1.25 | +0.16 / +1.27 | +0.80 / +4.85 |
| 2020-03-04 | Noon | no | −1.04 | +2.20 | −7.88 / −20.12 | +8.56 / +25.19 | −10.89 / −22.61 |
| 2023-11-30 | Noon | no | −1.00 | +2.40 | −0.34 / +2.82 | +0.34 / −2.74 | +0.73 / +5.40 |
| 2024-06-04 | Noon | no | −1.57 | +3.24 | −3.13 / −1.41 | +3.23 / +1.43 | −0.66 / −2.88 |
| 2025-04-09 | Noon | yes | −1.12 | +4.39 | +4.91 / +6.95 | −4.68 / −6.50 | +0.93 / +8.07 |
| 2026-11-25 | Noon | yes | −1.26 | +2.99 | −0.09 / — | +0.09 / — | +0.99 / — |
