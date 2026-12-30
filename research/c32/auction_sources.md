# Auction inputs

The file has **2,235 nominal tenor-dates with cover and 1,176 with a reported or directly computable yield tail**. The counts below precede lookbacks, price matching and horizon censoring. Each row in the input represents one issuer, tenor and local auction day. The study combines simultaneous observations by calendar date as set out in [the freeze](frozen.md).

| Series | First auction | Latest auction in sample | Covers | Tails | First tail |
|---|---|---|---:|---:|---|
| US 10y | 2000-02-09 | 2026-12-08 | 275 | 0 | — |
| US 30y | 2000-02-10 | 2026-12-10 | 228 | 0 | — |
| Japan 10y | 2000-01-12 | 2026-12-03 | 324 | 324 | 2000-01-12 |
| Japan 20y | 2000-01-20 | 2026-12-17 | 299 | 299 | 2000-01-20 |
| Japan 30y | 2000-02-03 | 2026-12-08 | 229 | 205 | 2007-04-17 |
| Japan 40y | 2007-11-06 | 2026-11-25 | 97 | 0 | — |
| Germany 10y | 2000-01-05 | 2026-11-25 | 284 | 0 | — |
| Germany 30y | 2000-01-19 | 2026-11-11 | 151 | 0 | — |
| UK 10y | 2001-05-24 | 2026-12-08 | 221 | 221 | 2001-05-24 |
| UK 30y | 2000-05-24 | 2026-11-10 | 127 | 127 | 2000-05-24 |

## Definitions and sources

- **United States.** [Treasury Fiscal Data export dated 24 November 2026](https://github.com/H1rshM/rm1-treasury-auctions/tree/6ff98955d8affc0f3791134b217555fea369c440/data/raw) through the October sales, then the [Treasury entries in the TradingView calendar staged 26 December](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/us_calendar_tradingview_20261226.csv). All ten overlapping June–October dates and cover ratios matched before adding four observations. Use the published bid-to-cover ratio for fixed nominal notes and bonds including reopenings, within one year of the target remaining maturity. Require announcement before auction day, which excludes same-day issues including 21 June 2019. A reopened bond's original tenor can differ materially from its remaining life. No pre-auction when-issued quotes were authenticated. Both Treasury's median accepted yield and its afternoon constant-maturity rate would give a different statistic.
- **Japan.** [MOF historical workbook](https://www.mof.go.jp/english/policy/jgbs/auction/past_auction_results/Auction_Results_for_JGBs.xls) through October, [byte-identical archive](https://github.com/sanderdayan1982/mesa-macro-fx/blob/0226f784ff4a1f5522657039e4cc2472c3cce04e/logs/jpy/raw/Auction_Results_for_JGBs.xls), then seven main result notices linked from [November](https://www.mof.go.jp/english/policy/jgbs/auction/calendar/2611e.htm) and [December](https://www.mof.go.jp/english/policy/jgbs/auction/calendar/2612e.htm). Competitive bids divided by corresponding accepted bids, excluding separate non-price allotments. Tail in bp equals 100 times the difference in percentage points between yield at the lowest accepted price and yield at the weighted average price. The single-price 40y and early 30y auctions lack the average-price leg. Leave these tails blank.
- **Germany.** [Finance Agency and Bundesbank auction workbook since 1999, archived December 2026](https://github.com/sanderdayan1982/mesa-macro-fx/blob/0226f784ff4a1f5522657039e4cc2472c3cce04e/logs/eur/raw/de_emissionshistorie.xlsx). Use conventional Bunds in the stated 10y or 30y segment, within 15% of target remaining maturity. Include auctions and multi-ISIN tenders, exclude syndications, green bonds, linkers and own-account taps. Workbook note 5 defines cover as total bids over allotted volume. Sum each side across eligible tranches before dividing. This preserves precision and excludes retained supply from the denominator. A line issued as a 30y can reopen with barely 10 years left. The residual maturity filter keeps it out of the 30y observations. Accepted prices alone do not give an exact published yield tail.
- **United Kingdom.** [DMO D2.1A, D1A and D1C, archived 3 November 2026](https://github.com/tbysmll/gilt-auction-monitor/tree/ade30f008a1b7af051c1a079767edada343c42fe/sample_data), with the [December D2.1A refresh](https://github.com/sanderdayan1982/mesa-macro-fx/blob/0226f784ff4a1f5522657039e4cc2472c3cce04e/history/gbp/dmo_gilt_auctions_D21A.csv). Match outstanding and redeemed gilts by exact security name. Include nominal outright sales within 15% of the target remaining maturity, including fixed nominal green gilts. Use the reported auction cover and DMO yield tail in bp. All 346 overlapping eligible auction dates, cover ratios and tails agreed before appending two dates.

**Interpretation.** The UK and Japanese tails describe dispersion at the auction. They cannot identify a surprise versus a pre-auction market quote. Cover follows each issuer's convention. Keep comparisons within tenor and issuer. The German retained share in particular can move cover even when the total submitted is unchanged.

## Timing and independent calendar check

Use the auction date in the issuer's time zone. Each date is treated as a completed day. Issue dates, settlement dates, workbook refreshes and the later Japanese non-price tenders play no part in timing the event. The inputs are historical releases as archived on 26 December 2026 UTC, with a cutoff of 25 December local. No intraday execution time or immutable original vintage is claimed.

The [Forex Factory calendar archive](https://github.com/amedrycki/ForexFactoryScraper/blob/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) used by C19 and C20 gives a secondary check from 2007. The times are modal calendar stamps on common dates, converted from UTC with local daylight saving. Actual release times can vary. The final column compares the second field of the calendar's actual print with issuer cover to the nearest tenth, allowing half a tenth either way.

| Series | Local clock | Calendar entries | Same dates | Within rounding |
|---|---|---:|---:|---:|
| US 10y | 13:01 New York | 233 | 232 | 232 |
| US 30y | 13:01 New York | 221 | 221 | 221 |
| UK 10y | 10:02 London | 199 | 197 | 197 |
| UK 30y | 10:34 London | 98 | 96 | 96 |
| Germany 10y | 11:34 Berlin | 253 | 244 | 244 |
| Germany 30y | 11:34 Berlin | 140 | 137 | 116 |
| Japan 10y | 12:45 Tokyo | 240 | 239 | 238 |
| Japan 30y | 12:35 Tokyo | 205 | 205 | 204 |

- Each of the 21 German 30y differences matches one eligible tranche of a multi-ISIN sale. C32 uses the combined tender.
- Two Japanese ratios differ beyond rounding on 8 January 2013 and 5 September 2019. The calendar also lists 3 April 2009 where the MOF records 2 April. The MOF controls throughout. This calendar lacks comparable 20y and 40y entries.
- Other unmatched dates include different maturity, security and prior-notice conventions. No calendar-only events are inserted by this cross-check.

## Replay

From the repository root, fetch the pinned input commit with `git fetch --depth=1 origin 7347b50e9ea982b251341c058608c93cbc1b2d0a`. Run `python -m research.c32.auctions --work /external/work --parse` using a work directory outside the checkout. The loader reads the C20 calendar pins, uses the issuer HTML table reader used by C17, and verifies file digests. A second download reproduced nine source files byte for byte. All seven MOF notices varied in page markup, so the loader also checks an independent digest of every table cell and heading. All seven tables matched exactly. The work directory contains `auctions/auction_receipts.csv` with UTC retrieval times, URLs, SHA-256 and eligible versus retained observations, `auction_coverage.csv` and `auction_crosscheck.csv`. The redemption reference tables carry no auction dates. No raw quotes are exported to the repository.
