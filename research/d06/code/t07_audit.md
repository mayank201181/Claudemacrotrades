# Holiday FX ranges · Calendar, barrier and quote audit

[Scan](../stands_out.md) · [All distributions](t07_distribution.csv) · [Event ledger](t07_events.csv) · [State splits and nearest dates](t07_states.md) · [Minute and story sources](t07_sources.csv) · [Daily and FXCM sources](market_sources.csv)

## Three intraday touches, all inside at the close

Three of 25 pair-years crossed a wing during the three sessions. None closed outside on 24 Dec. The sample contains only **five distinct years** with both 21 and 24 Dec quoted and three intervening sessions, from 2005 through 2025. The five pairs share the same macro days. All times below are New York, with 17:00 the cutoff on each date. First touch is the opening timestamp of the first one-minute bar crossing the threshold. The count includes every qualifying minute and any repeat visits.

| Pair | Wing from 21 Dec close | First touch NY | Touch minutes | Peak % | Peak / ATR20 | 24 Dec close % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| USDCAD | Lower | 2009-12-23 07:57 | 1111 | −1.62 | 1.33 | −1.15 |
| AUDUSD | Upper | 2015-12-24 02:56 | 37 | +1.26 | 1.05 | +1.06 |
| AUDUSD | Upper | 2021-12-23 04:40 | 495 | +1.37 | 1.52 | +0.98 |

In 2026, Monday 21 Dec 17:00 to Thursday 24 Dec 17:00 is Tuesday 22 Dec 06:00 to Friday 25 Dec 06:00 in Singapore. The historical marks do not measure a London fix, a 10:00 NY expiry, executable bid/ask or compliance with barrier observation terms.

## How much do the calendar choices change the result?

Cells show **upper / lower touches (n)**. The threshold is +1.2% or −1.2% from each observed start. None touched both. The samples overlap. Do not add the counts.

| 17:00 NY rule | EURUSD | USDJPY | AUDUSD | USDCAD | USDSGD |
| --- | ---: | ---: | ---: | ---: | ---: |
| 21–24 Dec | 0 / 0 (5) | 0 / 0 (5) | 2 / 0 (5) | 0 / 1 (5) | 0 / 0 (5) |
| Final 15 min | 0 / 0 (4) | 0 / 0 (4) | 1 / 0 (4) | 0 / 1 (4) | 0 / 0 (4) |
| Mon–Thu | 0 / 0 (3) | 0 / 0 (3) | 1 / 0 (3) | 0 / 1 (3) | 0 / 0 (3) |
| By 24 Dec | 1 / 0 (21) | 1 / 1 (21) | 4 / 0 (21) | 0 / 2 (21) | 0 / 1 (21) |
| 3 sessions | 2 / 0 (21) | 2 / 1 (21) | 5 / 0 (21) | 1 / 3 (21) | 0 / 1 (21) |

- **21–24 Dec** requires all three post-entry sessions on 22, 23 and 24 Dec. The last quote by 17:00 counts, including a short Christmas Eve.
- **Final 15 min** requires a one-minute bar starting at 16:45 or later on both endpoints. This excludes 2015 for every pair. The AUDUSD touch that year preceded the last quoted minute at 13:59. USDSGD’s 21 Dec 2009 entry bar started at 16:45.
- **Mon–Thu** keeps the same weekdays as 2026 in 2009, 2015 and 2020. The other exact years, 2010 and 2021, ran Tuesday to Friday.
- **By 24 Dec** starts at the last close before 22 Dec and ends at the last close on or before 24 Dec. It spans one, two and three sessions in six, seven and eight years respectively.
- **3 sessions** takes the same start, then exactly three observed sessions. It can include a weekend gap and finish on 26 or 27 Dec. Five of the 15 pair-year hits came in 2008.

### Distribution over three observed sessions in every year

Last close before 22 Dec to the third subsequent observed close, 2005–25. All times 17:00 NY. Each column gives the 25th / 50th / 75th percentile and maximum across 21 years.

| Pair | Peak % | Peak / ATR20 |
| --- | ---: | ---: |
| EURUSD | 0.52 / 0.64 / 0.75 / 1.79 | 0.61 / 0.73 / 1.02 / 2.17 |
| USDJPY | 0.41 / 0.76 / 1.07 / 2.28 | 0.53 / 0.89 / 1.05 / 3.43 |
| AUDUSD | 0.68 / 0.88 / 1.08 / 1.60 | 0.60 / 0.73 / 1.09 / 2.76 |
| USDCAD | 0.52 / 0.82 / 1.02 / 1.62 | 0.71 / 1.03 / 1.33 / 2.45 |
| USDSGD | 0.33 / 0.42 / 0.55 / 1.44 | 0.76 / 0.93 / 1.31 / 2.68 |

### Exact observation windows

Each cell gives **peak % / ATR units**. The wings apply to intraday highs and lows on or after the opening of 22 Dec’s session, through the last quote by 17:00 on 24 Dec. The denominator is fixed at the 21 Dec NY close.

| Year | EURUSD | USDJPY | AUDUSD | USDCAD | USDSGD |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2009 | 0.99 / 0.97 | 0.76 / 0.53 | 0.91 / 0.60 | 1.62 / 1.33 | 0.42 / 1.04 |
| 2010 | 0.62 / 0.50 | 1.06 / 1.17 | 0.88 / 0.73 | 1.18 / 1.29 | 1.09 / 1.59 |
| 2015 | 0.64 / 0.62 | 0.77 / 0.99 | 1.26 / 1.05 | 1.02 / 1.34 | 0.35 / 0.54 |
| 2020 | 0.75 / 1.24 | 0.41 / 0.85 | 0.92 / 1.12 | 0.58 / 0.96 | 0.39 / 1.03 |
| 2021 | 0.53 / 0.82 | 0.37 / 0.57 | 1.37 / 1.52 | 1.00 / 1.46 | 0.62 / 1.60 |

### Entry and end dates in the wider samples

The five pairs share the dates. The last column gives the pairs that touched in the full three sessions, including any move after Christmas Eve.

| Start NY | By 24 Dec | Sessions | Third close | 1.2% touches to third close |
| --- | ---: | ---: | ---: | ---: |
| 2005-12-21 | 2005-12-23 | 2 | 2005-12-26 | — |
| 2006-12-21 | 2006-12-22 | 1 | 2006-12-27 | — |
| 2007-12-21 | 2007-12-24 | 1 | 2007-12-27 | EURUSD upper, AUDUSD upper, USDCAD lower |
| 2008-12-19 | 2008-12-24 | 3 | 2008-12-24 | EURUSD upper, USDJPY upper, AUDUSD upper, USDCAD lower, USDSGD lower |
| 2009-12-21 | 2009-12-24 | 3 | 2009-12-24 | USDCAD lower |
| 2010-12-21 | 2010-12-24 | 3 | 2010-12-24 | — |
| 2011-12-21 | 2011-12-23 | 2 | 2011-12-26 | — |
| 2012-12-21 | 2012-12-24 | 1 | 2012-12-27 | USDJPY upper |
| 2013-12-20 | 2013-12-24 | 2 | 2013-12-26 | — |
| 2014-12-19 | 2014-12-24 | 3 | 2014-12-24 | — |
| 2015-12-21 | 2015-12-24 | 3 | 2015-12-24 | AUDUSD upper |
| 2016-12-21 | 2016-12-23 | 2 | 2016-12-27 | USDCAD upper |
| 2017-12-21 | 2017-12-22 | 1 | 2017-12-27 | — |
| 2018-12-21 | 2018-12-24 | 1 | 2018-12-27 | — |
| 2019-12-20 | 2019-12-24 | 2 | 2019-12-26 | — |
| 2020-12-21 | 2020-12-24 | 3 | 2020-12-24 | — |
| 2021-12-21 | 2021-12-24 | 3 | 2021-12-24 | AUDUSD upper |
| 2022-12-21 | 2022-12-23 | 2 | 2022-12-27 | — |
| 2023-12-21 | 2023-12-22 | 1 | 2023-12-27 | — |
| 2024-12-20 | 2024-12-24 | 2 | 2024-12-26 | — |
| 2025-12-19 | 2025-12-24 | 3 | 2025-12-24 | USDJPY lower, AUDUSD upper |

## Which pre-entry conditions matter to the comparison?

The table uses the last close before 22 Dec to three sessions later, 2005–25. Each split gives **either-wing hits / n**. Realised volatility is the trailing 20-session annualised log volatility divided by its prior 252-estimate median. The 18 Dec 2026 NY reference is provisional.

| Pair | 18 Dec RV ratio | Above 1× | At or below 1× | Median 24 Dec activity, exact 5 |
| --- | ---: | ---: | ---: | ---: |
| EURUSD | 1.47× | 2/11 | 0/10 | 37% |
| USDJPY | 0.53× | 1/12 | 2/9 | 59% |
| AUDUSD | 1.16× | 4/8 | 1/13 | 52% |
| USDCAD | 1.22× | 2/8 | 2/13 | 67% |
| USDSGD | 0.81× | 1/11 | 0/10 | 47% |

Activity is the 24 Dec OANDA volume field divided by its 20-session median through the 21 Dec entry. The field proxies broker quote activity. A shortened trading day can reduce it mechanically. Neither turnover nor executable depth is observed. [Aramonte and Eren, BIS Quarterly Review, 5 Mar 2019](https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress) link year-end illiquidity to dealer inventory management and reporting dates. This is a possible mechanism across all five pairs. It does not predict the sign of any move.

## Quote checks

The [OANDA daily files](market_sources.csv) label each bar at 17:00 NY on its opening date. The next NY calendar date is its close. One-minute observations are assigned to their corresponding session. The high, low, last price and volume exactly reconcile on all 420 entry and subsequent pair-session bars in the three-session samples. This checks aggregation within the same broker archive. Every minute timestamp is the start of the quoted minute, so 16:59 is the minute ending at 17:00. Reported lags count minutes from the bar start to the cutoff. No missing minutes are interpolated.

Secondary checks cover all three hits and four non-hits, using only bar **closes** from each secondary archive’s own 21 Dec mark through 24 Dec 17:00 NY. All three hits also crossed on these coarser observations. An early last quote limits confirmation of a non-hit. These targeted checks cannot establish a separate hit frequency.

| Year | Pair | Other archive | Last 24 Dec bar start NY | OANDA wing | Other signed peak % |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2009 | AUDUSD | FXCM M1 | 12:59 | Inside | −0.875 |
| 2009 | USDCAD | FXCM M1 | 12:59 | Lower | −1.621 |
| 2010 | AUDUSD | FXCM M1 | 16:59 | Inside | +0.823 |
| 2010 | USDCAD | FXCM M1 | 16:59 | Inside | −1.142 |
| 2015 | AUDUSD | FXCM M1 | 12:59 | Upper | +1.300 |
| 2015 | USDCAD | FXCM M1 | 12:59 | Inside | −1.045 |
| 2021 | AUDUSD | Yuan H1 | 16:00 | Upper | +1.345 |

The C12 FXCM QHS4 reader uses UTC one-minute bars. The public Yuan AUDUSD hourly CSV uses UTC opening timestamps and does not identify its contributing venue. Each control is confined to the three calendar sessions. The broker could quote a different side, use different spreads or stop early. No independent quote series is assumed for the other observations.

## Formulas and interpretation

- Let S be the entry close and H/L the highest high and lowest low in the subsequent sessions. Peak is 100 × max(H − S, S − L) / S in percent, or max(H − S, S − L) / ATR20 in range units. An entry-session spike before the close cannot count. The upper and lower tests are H ≥ 1.012 S and L ≤ 0.988 S. No rounding precedes the comparisons.
- ATR20 is the simple average of true ranges for the 20 sessions up to and including entry. True range is max(high, previous close) − min(low, previous close). Quantiles use linear interpolation. The 2005–25 calendar excludes the 25 Dec and 1 Jan placeholder bars consistently with the shared price history. Post-holiday gaps can still cross a threshold.
- The [C12 tables](t07_states.md) show three windows per pair, retaining each observation once per window. In [split data](t07_splits.csv), filter on outcome **wing** for upper hits (up), lower hits (down) and neither (flat). +1 and −1 are direction codes. Use the counts for hit frequencies. The 2y control uses US Treasury marks. A direct leveraged-funds SGD series is absent.
