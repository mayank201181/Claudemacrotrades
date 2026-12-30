# Holiday volatility and January reopens

[Scan](../stands_out.md) · [Prior states and nearest comparisons](t14_states.md) · [Annual observations](t14_events.csv) · [Input receipts](t14_sources.csv) · [Shared marks](market_sources.csv) · [Brent contracts](t05_sources.csv)

## 21 December 2026 snapshot

The final pre-holiday quotes are still ahead. These latest closing marks are for orientation. A dash means no current mark. Short IV is VIX9D. The 20-session RV ratio uses its preceding 252 estimates. CFTC contracts in thousands and three-year net percentiles use the 16 December report released on 18 December. Gold and Brent use managed money, FX and ES use leveraged funds. USDJPY net refers to the yen contract.

| Market | Comparison | IV | Short IV | RV × | Net k | Rank % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EURUSD | 1m ATM | — | — | 1.45 | −79.2 | 0.96 |
| USDJPY | 1m ATM | — | — | 0.53 | −27.7 | 64.01 |
| AUDUSD | AUD IV* | — | — | 1.19 | +20.4 | 67.20 |
| Gold | GVZ* | 27.72 | — | 1.18 | +106.9 | 27.07 |
| Brent | OVX* | 38.70 | — | 0.80 | +1.1 | 14.33 |
| ES | VIX* | 17.00 | 14.83 | 2.19 | −176.3 | 99.68 |

Stars denote proxies. See the instrument notes below. The elevated ES percentile reflects a small short against its own history. The aggregate is still net short.

With two more closes through 23 December, the minimum possible 20-session ES RV is 22.16 vol. Set the two unknown log returns to the mean of the 18 retained observations to minimize the sample variance. The greatest possible trailing median is 12.48, using the latest 251 estimates and one additional observation above all of them. This fixes the high-RV split conditional on unchanged bar histories. In that state, 24–31 December ES RV trailed the prior VIX in 8/9 turns. Their RMS levels were 21.89 / 23.26 vol.

## How much of the variance showed up before New Year?

Each year starts at the last observed close before 24 December. Include each log return ending on an observed session from 24 through 31 December. Holiday RV is the square root of 252 times the mean squared daily log return, in vol points. No zeroes on closed days. The first RV column uses all 2000–25 turns. Everything to its right uses same-date pre-window IV matches only. The final column takes the square root of the equal-year mean of squared annualized volatilities, so large moves carry more weight.

| Asset | All RV median (n) | Paired Dec | n | Daily returns | Median RV/IV | Median RV minus IV | RMS RV / IV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| EURUSD | 6.07 (26) | 2010–2025 | 16 | 4–6 | 0.66 | −2.91 | 5.61 / 8.18 |
| USDJPY | 6.25 (26) | 2010–2020 | 11 | 4–6 | 0.73 | −2.34 | 6.94 / 8.11 |
| AUDUSD | 5.95 (26) | 2000–2020 | 21 | 4–6 | 0.62 | −3.98 | 7.32 / 11.29 |
| Gold | 10.74 (26) | 2008–2025 | 18 | 4–5 | 0.73 | −3.90 | 15.84 / 19.00 |
| Brent | 22.11 (26) | 2007–2025 | 19 | 4–6 | 0.56 | −13.56 | 39.51 / 40.71 |
| ES | 9.12 (26) | 2000–2025 | 26 | 4–5 | 0.57 | −7.06 | 15.64 / 19.84 |

Each entry below counts years when the left quantity fell below the comparator. The SD column uses the sample standard deviation of the same log returns times √252. Elapsed RV uses 365 divided by calendar days from the prior close to the final December close times the sum of squared returns, then takes the square root. Lag IV uses the previous available IV observation within four calendar days, guarding against index closes later than the futures mark. Prior RV uses the same number of daily returns ending at the prior close. The last column covers the next 30 calendar days from that close, including returns ending by day 30 and annualizing the sum of squares by 365/30. It only approximates actual option expiry conventions.

| Asset | RV < IV | SD < IV | Elapsed < IV | RV < lag IV | RV < prior RV | 30d RV < IV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EURUSD | 14/16 | 13/16 | 15/16 | 13/16 | 10/16 | 9/16 |
| USDJPY | 7/11 | 9/11 | 7/11 | 7/11 | 4/11 | 5/11 |
| AUDUSD | 18/21 | 18/21 | 19/21 | 18/21 | 14/21 | 15/21 |
| Gold | 14/18 | 14/18 | 15/18 | 13/18 | 10/18 | 14/18 |
| Brent | 16/19 | 15/19 | 16/19 | 16/19 | 10/19 | 18/19 |
| ES | 24/26 | 23/26 | 24/26 | 24/26 | 17/26 | 22/26 |

## What the front end already discounts

On the last close before 24 December, take the same day’s 1-week ATM FX mark or 9-day SPX index VIX9D and compare with the 1-month mark. Short RV is calculated from all returns ending in the next 7 or 9 calendar days, using 365/7 or 365/9. The short window can finish before 31 December or reach January. Each table cell uses the years shown. Index histories can contain backfilled values. All comparisons are descriptive, with no execution prices, hedge costs, smile or implied-volatility path.

| Market | Dec years | Days | Median short / 1m IV | Holiday RV < short | Short RV < short | Short RMS RV / IV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EURUSD | 2010–2020 | 7 | 6.55 / 7.52 | 7/11 | 8/11 | 5.44 / 6.88 |
| USDJPY | 2010–2020 | 7 | 6.90 / 7.55 | 6/11 | 6/11 | 6.50 / 6.64 |
| ES | 2011–2025 | 9 | 13.64 / 15.57 | 13/15 | 14/15 | 15.04 / 15.90 |

For ES in 2018 the nine days after 21 Dec delivered 48.25 calendar vol against 33.74 VIX9D. That year supplied 69% of the squared nine-day RV total in 15 Decembers. On the wider 24–31 December session clock the respective RMS levels were 17.67 and 15.90.

**Holiday participation.** From 2000 to 2025, mean daily ES=F volume on 24–31 December was a median 53% of the median across the prior 20 sessions, below that reference in 24/26 turns. The first regular January session printed a median 2.06× that holiday mean (n=26). Early closes and contract rolls affect these totals. Volume measures participation. Depth was unavailable.

## Opening discontinuity and first-session move

January 2001–26. Simple % change from the last December close to the first regular January session open or close, separately. An open means the vendor’s first bar price and can reflect overnight trading after settlement. In FX it is a broker quote. Quantiles use linear interpolation. The largest absolute observation keeps its sign.

| Asset | To | n | Signed p10 / 50 / 90 | Absolute p25 / 50 / 75 / 90 | Abs ≥1% | Largest % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EURUSD | Open | 22 | −0.25 / 0.00 / +0.07 | 0.01 / 0.04 / 0.16 / 0.27 | 0 | −0.49 on 03 Jan 2017 |
| EURUSD | Close | 26 | −0.96 / −0.28 / +0.73 | 0.31 / 0.59 / 0.84 / 1.07 | 4 | +1.54 on 02 Jan 2002 |
| USDJPY | Open | 22 | −0.19 / −0.01 / +0.16 | 0.02 / 0.05 / 0.15 / 0.21 | 0 | −0.31 on 03 Jan 2005 |
| USDJPY | Close | 26 | −0.60 / +0.01 / +0.79 | 0.19 / 0.37 / 0.64 / 0.99 | 3 | −1.84 on 02 Jan 2008 |
| AUDUSD | Open | 22 | −0.18 / 0.00 / +0.24 | 0.03 / 0.08 / 0.18 / 0.29 | 0 | −0.45 on 02 Jan 2014 |
| AUDUSD | Close | 26 | −0.91 / +0.25 / +1.06 | 0.30 / 0.51 / 0.93 / 1.16 | 5 | +1.66 on 04 Jan 2010 |
| Gold | Open | 26 | −0.14 / +0.06 / +0.30 | 0.05 / 0.13 / 0.24 / 0.31 | 0 | +0.78 on 03 Jan 2007 |
| Gold | Close | 26 | −1.30 / +0.45 / +2.40 | 0.35 / 1.07 / 1.99 / 2.40 | 14 | +2.72 on 04 Jan 2021 |
| Brent | Open | 21 | −0.48 / +0.40 / +0.90 | 0.35 / 0.48 / 0.66 / 1.20 | 3 | −3.82 on 02 Jan 2009 |
| Brent | Close | 26 | −2.55 / +0.80 / +4.13 | 1.26 / 1.76 / 2.82 / 4.34 | 20 | +5.53 on 02 Jan 2002 |
| ES | Open | 26 | −0.03 / +0.13 / +0.67 | 0.06 / 0.18 / 0.29 / 0.68 | 2 | +1.78 on 03 Jan 2012 |
| ES | Close | 26 | −1.29 / +0.17 / +2.11 | 0.39 / 0.76 / 1.54 / 2.32 | 10 | +3.24 on 02 Jan 2003 |

Restricting both columns to the same years avoids comparing different eras. Both columns show absolute percentage moves. The last column counts larger moves by the close than at the open.

| Market | Same years n | Open p50 / 90 | Close p50 / 90 | Larger by close |
| --- | ---: | ---: | ---: | ---: |
| EURUSD | 22 | 0.04 / 0.27 | 0.51 / 0.87 | 20 |
| USDJPY | 22 | 0.05 / 0.21 | 0.39 / 0.83 | 19 |
| AUDUSD | 22 | 0.08 / 0.29 | 0.51 / 1.17 | 20 |
| Gold | 26 | 0.13 / 0.31 | 1.07 / 2.40 | 24 |
| Brent | 21 | 0.48 / 1.20 | 1.59 / 4.25 | 17 |
| ES | 26 | 0.18 / 0.68 | 0.76 / 2.32 | 21 |

First regular close by date and absolute move in %. The last column uses the larger absolute move to the session high or low from the bar source’s prior close. A settlement can conceal a material intraday excursion. The p90 here depends on just a few sessions.

| Asset | 2 / 3 / 4 / 5 Jan counts | 2 Jan close p50 / 90 | Other close p50 / 90 | High or low p50 / 90 (n) |
| --- | ---: | ---: | ---: | ---: |
| EURUSD | 19 / 4 / 3 / 0 | 0.57 / 1.09 | 0.61 / 0.84 | 0.82 / 1.24 (22) |
| USDJPY | 19 / 4 / 3 / 0 | 0.36 / 1.18 | 0.56 / 0.68 | 0.66 / 1.35 (22) |
| AUDUSD | 19 / 4 / 3 / 0 | 0.39 / 1.01 | 0.64 / 1.51 | 0.87 / 1.58 (22) |
| Gold | 14 / 8 / 3 / 1 | 0.49 / 1.74 | 1.78 / 2.58 | 1.67 / 2.63 (26) |
| Brent | 16 / 6 / 4 / 0 | 1.76 / 3.57 | 1.96 / 4.42 | 2.84 / 5.13 (21) |
| ES | 15 / 8 / 3 / 0 | 0.68 / 2.74 | 0.98 / 1.59 | 1.17 / 2.78 (26) |

## Market clocks and proxy limits

- **FX** uses New York 17:00 session dates, excluding 25 December and 1 January. Through 2004 the close uses the last timed quote in the 16:00 hour. From 2005 the historical outcomes use OANDA. Opening observations start in January 2005, using the timed December 2004 base for that first bar. USDJPY is yen per dollar.

- **Gold** uses GC=F closes. The first-session OHLC check uses a separate gold futures archive with its own December base through January 2025, then GC=F. Generic contract selection can differ. The median absolute difference between the two close returns is 0.69 bp across 26 pairs. On 2 January 2007 GC=F repeats the full prior OHLCV, the February archive lacks a settlement and the CMES calendar flags a national day of mourning. The alternate bar had a range but unchanged close. Using that zero instead of the fresh 3 January close gives p50 / p90 of 0.98 / 2.40% over the same 26 turns.

- **Brent** uses the [topic 5](t05_inputs.py) nearby strip. Each daily return divides the current first contract by its price on the prior day, using the prior second leg when delivery changes. The pre-event state uses quoted CO1. Historical expiry mapping is approximate. Brent05 and Brent16 opening bars from January 2006 have matching prior and current closes. Earlier years lack a paired open. **ES** uses ES=F OHLC. Both ES and GC generic histories can contain roll effects.

- **One-month IV.** EURUSD and USDJPY use explicitly labelled 1MATM observations from the RayOlogy archive. EURUSD uses the Kevin Chang ATM_1M file from January 2016. All 1,423 common dates agree. These are public historical exports with unspecified fixing times. None of the FX sources supplies a live 21 December 2026 quote.

- **Proxy comparisons.** Direct one-month observations have n=0 for AUDUSD, GC, Brent and ES. The AUD currency IV history omits tenor and strike. The checks below compare its companion currency series with labelled ATM tenors over 2010 to June 2021. The 1m match supports the inference for AUD, which remains unverified. GVZ uses GLD options, OVX uses USO options with WTI exposure and VIX uses SPX options. The three 30-day indices differ from single-strike futures IV, with particular basis risk for Brent.

| Companion series | Named quote | Daily n | Correlation | Median abs vol gap |
| --- | ---: | ---: | ---: | ---: |
| EURUSD | EURUSD1WATM | 2988 | 0.9223 | 0.5853 |
| EURUSD | EURUSD1MATM | 2988 | 0.9994 | 0.0250 |
| EURUSD | EURUSD3MATM | 2988 | 0.9731 | 0.3550 |
| USDJPY | USDJPY1WATM | 2988 | 0.9235 | 0.5895 |
| USDJPY | USDJPY1MATM | 2988 | 0.9996 | 0.0275 |
| USDJPY | USDJPY3MATM | 2988 | 0.9688 | 0.4750 |

December conditioning ends at the final close before 24 December. January conditioning ends at the last December close. Comparisons to 21 December 2026 are provisional for both. Refresh after the 23 December and 31 December closes. 2 January is a Saturday in 2027. Use the first regular session expected on Monday 4 January, even where trading begins the prior evening.

The [RBA’s February 2019 review](https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html) identifies thin holiday liquidity and stop-loss orders as potential amplifiers in FX. Its 3 January Asian episode illustrates the mechanism. The 09:36 Sydney move was at 17:36 on 2 January New York time, after the first 17:00 close. ES shows reduced holiday participation. Gold and Brent story unknown.
