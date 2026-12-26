# Card checks · 24 December 2026

**The ten original examples and the additional October 2014 silver entry match the rebuilt cards.** After the [26 December correction](data_correction.md) I checked the same ten cases again, without changing the selection. Only the 20-session results in rows 2 and 4 moved. The two silver series use different closes. The current Yahoo futures stay began on 28 October and has 41 sessions in the bottom tenth (LBMA and Yahoo since 1975, proxy used). The Dukascopy spot stay began on 23 October and has 45 (history since 2014). Neither has an intervening close outside.

I checked the first and last matches in the joined silver history, the first gold match, the last match at the wider gold margin, the latest spot silver example and one each for a currency high, a currency low, a yield, a fund and an index. I required observable 20-session moves. The choice did not use the direction or size.

## Ten dates checked by hand

I reconstructed the daily sequence from the [dated market inputs](data_sources.csv) with decimal arithmetic, direct 252-close minima and maxima and a fresh 14-session range calculation. For missing highs and lows I used the [calibrated ratios](atr_calibration.csv). I read through each sequence from the previous clearance to confirmation, counting the sessions from the first hit. I checked the date at age N against the first eligible close and recounted the intervening breaks. The last inside close becomes identifiable only at confirmation.

N is the current age under the indicated rule. The year is the market history start. The feed is the actual [source segment](source_segments.csv) for that case. The margin is half the average true range except in row 4, which uses one full range. † means a proxy was needed at least once. After the last close inside, `x` means beyond the margin and `·` means outside the tenth but within the margin. Three consecutive `x` marks confirm the exit.

| # | History and side | Feed | N | Start | Entry | Last inside | Path to confirmation | Confirmation | Length | Outside |
|---:|---|---|---:|---|---|---|---|---|---:|---:|
| 1 | Silver 1975 low | LBMA† | 41 | 1981-04-01 | 1981-06-02 | 1981-09-03 | `x·xxx` | 1981-09-10 | 106 | 3 |
| 2 | Silver 1975 low | Yahoo SI=F† | 41 | 2018-07-11 | 2018-09-06 | 2018-09-27 | `x·xxx` | 2018-10-04 | 56 | 3 |
| 3 | Gold 1975 low | LBMA† | 9 | 1976-01-13 | 1976-01-23 | 1976-02-17 | `··xxx` | 1976-02-24 | 26 | 5 |
| 4 | Gold 1975 low | Yahoo GC=F† | 45 | 2000-09-26 | 2000-11-29 | 2000-12-01 | `··xxx` | 2000-12-08 | 47 | 6 |
| 5 | Spot silver 2014 low | Dukascopy | 45 | 2018-07-02 | 2018-08-31 | 2018-09-27 | `x·xxx` | 2018-10-04 | 64 | 10 |
| 6 | CAD/CHF 1975 high | Dukascopy | 19 | 2022-04-14 | 2022-05-10 | 2022-05-17 | `xxx` | 2022-05-20 | 24 | 3 |
| 7 | AUD/NOK 1975 low | Fed noon† | 51 | 2001-01-10 | 2001-03-23 | 2001-04-10 | `xxx` | 2001-04-13 | 63 | 3 |
| 8 | US 10Y real yield 2003 high | Treasury† | 6 | 2026-11-12 | 2026-11-19 | 2026-11-19 | `xxx` | 2026-11-24 | 6 | 0 |
| 9 | ASHR 2013 low | Yahoo | 11 | 2026-10-13 | 2026-10-27 | 2026-11-25 | `xxx` | 2026-12-01 | 32 | 2 |
| 10 | FTSE 100 1984 high | Yahoo | 2 | 2026-10-15 | 2026-10-16 | 2026-11-16 | `xxx` | 2026-11-19 | 23 | 13 |

The LBMA observations in rows 1 and 3 are fixings. Row 10 had 13 closes outside, including two successive clearances, without a third until 19 November. Row 8 reached day six on its last qualifying close. Its entry was observable then, while its exit was unknown until the 24th.

## Forward checks from the entry column

Signed moves are percentages except for row 8 in basis points. I checked the next 2, 5, 10 and 20 observed sessions using distribution-adjusted changes for the fund, raw front closes for metals and the quoted change for each other series. At switches, roughly one month of carry stays in a monthly metal front. Positive means a rise on either side.

| # | +2 sessions | +5 sessions | +10 sessions | +20 sessions |
|---:|---:|---:|---:|---:|
| 1 | 1981-06-04 −4.2939 | 1981-06-09 −2.1947 | 1981-06-16 −3.1489 | 1981-06-30 −20.8015 |
| 2 | 2018-09-10 +0.0284 | 2018-09-13 +0.4831 | 2018-09-20 +0.9947 | 2018-10-04 +3.0906 |
| 3 | 1976-01-27 −2.1318 | 1976-01-30 −0.6589 | 1976-02-06 +1.2403 | 1976-02-20 +2.1318 |
| 4 | 2000-12-01 +0.8634 | 2000-12-06 +2.9655 | 2000-12-13 +0.8258 | 2000-12-28 +1.9895 |
| 5 | 2018-09-04 −2.3870 | 2018-09-07 −2.4836 | 2018-09-14 −3.3874 | 2018-09-28 +0.8555 |
| 6 | 2022-05-12 +0.6089 | 2022-05-17 +1.4798 | 2022-05-24 −2.0520 | 2022-06-07 +1.5623 |
| 7 | 2001-03-27 +0.5740 | 2001-03-30 −0.7024 | 2001-04-06 −0.2055 | 2001-04-20 +3.9405 |
| 8 | 2026-11-23 −9 bp | 2026-11-27 −9 bp | 2026-12-04 +2 bp | 2026-12-18 −4 bp |
| 9 | 2026-10-29 −1.2671 | 2026-11-03 −1.7219 | 2026-11-10 −0.7148 | 2026-11-24 −3.5738 |
| 10 | 2026-10-20 −1.3683 | 2026-10-23 −1.7598 | 2026-10-30 −1.3977 | 2026-11-13 +0.1902 |

Row 2 had +2.9840% and row 4 had +2.7402% under the earlier adjustment at 20 sessions. The [decimal replay](code/audit/hand_examples.py) verifies the raw and adjusted columns using the same dated entry close as denominator.

## Additional check requested on 26 December · 28 October 2014 silver

[Yahoo SI=F, daily New York dates from August 2000](data_sources.csv), within the joined silver history from 1975. The two margins give the same [entry and last inside date](silver.md). The first close was 2 September. Session 41 was 28 October, with two outside closes so far. The stay last closed inside on 17 November, length 55 with three outside closes. On the half-range rule the path to confirmation was `·x·xxx`, on the full range `···xxx`. Both confirmed on 25 November. An estimated range was needed.

The 30 October open was 5.047% below the 29 October close. The estimated switch removed the overnight decline. The corrected percentages below use the change from 17.185 on 28 October divided by that same entry close. Each scaled figure uses its own 60 daily changes through entry and the square root of the horizon.

| Sessions | Endpoint | Raw % | Adjusted check % | Raw σ | Adjusted check σ |
|---:|---|---:|---:|---:|---:|
| 2 | 2014-10-30 | −4.6203 | +0.4364 | −2.9593 | +0.2805 |
| 5 | 2014-11-04 | −7.3203 | −2.2636 | −2.9653 | −0.9201 |
| 10 | 2014-11-11 | −8.8507 | −3.7940 | −2.5352 | −1.0905 |
| 20 | 2014-11-25 | −3.6718 | +1.3849 | −0.7437 | +0.2815 |

The overnight gap changed the sign at two and twenty sessions. [Both paths on every metal date](metals_move_check.csv.gz) include the volatility scales. The [31 Brent switches over 3%](brent_switches.csv) retain the original adjustment. Four cards refer to those windows through their commodity-class comparison. Brent itself had no qualifying flag on 24 December.

## Gaps, ties and publication dates

- In the 1975 LBMA and Yahoo silver history, day 41 fell outside on 2 August 1990 and 28 November 2008. Both stays were still alive. The next qualifying closes, 3 August 1990 and 1 December 2008, were day 42. The ten-session moves from those dates were +7.9569% and +13.2513%.
- The LBMA fixing on 7 November 1990 matched the 24 October entry exactly. That gives 9 up, 9 down and 1 flat at ten sessions across the 19 matches. No completed stay tied today's 41-session length. Ties in length count as reaching the threshold.
- Row 3 predates both VIX and the curve series. Its regime keeps both missing readings. In row 5 the New York spot close could use the 31 August VIX. Our dollar basket, DXY and the curve use 30 August. The basket was below its average while DXY had just crossed. See the observation dates and sources in [today.json](today.json).

## Independent replay

The [independent checks](code/audit) used the same [public histories](input_receipts.csv) from 1975 where available. They recomputed the rolling ranges directly and searched the resulting sequences for three consecutive clearances, separately by source. A second indicator calculation used exponentially weighted averages after the initial simple means and rolling quantiles of lagged observations.

- The screen agreed on all 164 fresh markets. It identified 81 flags, including 19 extreme MACD readings and one extreme RSI. These counts can overlap price flags.
- All 513 active price ages and ranks agreed over the five lookbacks and three margins. The two main margins also matched [the half-range ledger](stays.csv) and [the full-range ledger](one_atr/stays.csv) on 342 current observations and 15,597 historical entries across the full and post-1999 samples.
- The replay checked 62,388 signed move fields including unavailable outcomes, 2,736 rows of conditional outcomes and 1,368 first-hit rows. These are field checks with repeated observations across settings.
- The [regime case file](regime_cases.csv.gz) matched the [view counts](regime_views.csv.gz) at all 362 market settings and 84 class settings. The 20 oscillator settings have no price margin. The 13,380 views include unfiltered, three separate state comparisons and the joint case lists. They are descriptive.
- The overlay replay also matched all 162 calendar comparisons, 405 similar price paths and 162 sets of related markets. Of 28 cards linked to a [CFTC contract](cftc_sources.csv), 23 had a dated rank. Sparse reporting left EUR/JPY, USD/CNH, XLC, XLRE and XLY without one.
