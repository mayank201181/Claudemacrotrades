# 04 · CFTC crowding, trend and publication lag

[Scan](../stands_out.md) · [State splits and nearest observations](t04_states.md) · [Event ledger](t04_events.csv) · [December reports](t04_reports.csv) · [Report sources](t04_sources.csv) · [Market sources](market_sources.csv)

## The two extremes as of the 18 December 2026 New York close

Both underlyings fell from 17 November to 15 December, the close before the 16 December positions. Each row conditions on a four-week decline ending at the **preceding** close. Median % changes run 7, 14 and 28 calendar days from the indicated entry. Counts in parentheses apply to every horizon unless printed separately. The last column waits for the first observed session **strictly after** the public release date. All tail rows here start from Tuesday observations. The middle-rank comparison uses all available observation dates with the same prior price direction.

| Market | Weekly rank or run | Position close +1 / 2 / 4w | Down at 4w | 4w middle 50% | After release +1 / 2 / 4w |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nasdaq-100 | Rank ≥95 | +1.01 / +0.53 / +0.95 (18) | 9/18 | −3.68 to +4.04 (18) | −0.26 / +1.81 / +0.66 (18) |
| Nasdaq-100 | Rank ≥95, week 1 | +1.01 / +0.44 / +2.60 (10) | 4/10 | −2.24 to +7.70 (10) | −1.76 / +2.57 / −2.27 (10) |
| Nasdaq-100 | 5 < rank < 95 | +0.59 (227) / +1.35 (226) / +2.30 (224) | 76/224 | −1.62 to +5.26 (224) | +0.78 (226) / +1.25 (225) / +2.11 (223) |
| EUR | Rank ≤5 | −0.26 (49) / −0.57 (48) / −1.30 (47) | 31/47 | −2.53 to +0.90 (47) | −0.14 (48) / −0.26 (47) / −1.37 (46) |
| EUR | Rank ≤5, week 3 | −0.31 / +0.35 / +0.01 (7) | 3/7 | −1.37 to +0.96 (7) | +0.33 / +0.17 / −0.83 (7) |
| EUR | 5 < rank < 95 | −0.01 (375) / −0.02 (375) / −0.12 (374) | 196/374 | −1.21 to +1.32 (374) | +0.03 (375) / +0.06 (375) / −0.09 (374) |

The CFTC posted the 8, 14 and 16 December 2026 snapshots on 11, 16 and 18 December, respectively. Its [schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm) now pairs Monday positions with Wednesday releases and Wednesday positions with Friday releases at 15:30 New York. The three dated futures-only reports for 16 December all show changes from 14 December. There was no 15 December observation. The latest data available that Tuesday covered 8 December. With one reading per week, the 16 December snapshot replaces 14 December in the rank and run length.

## What followed every extreme by prior price direction

The first column of outcomes starts at the **actual position-date close**. Each price trend runs from 28 calendar days before the preceding close to that close. The last three columns show the number of distinct runs represented among completed four-week returns, what happened four weeks after a first extreme in a run, and the four-week move starting one session after release across all such reports. A run lasts while the same contract remains in the same tail in successive weeks, even if the price trend changes. A new run can still overlap an earlier return window.

| Market | Rank | Prior 4w | Position +1 / 2 / 4w | Up at 4w | Runs at 4w | First week +4w | After release +4w |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nasdaq-100 | ≤5 | Fell | +1.36 / +1.76 / +2.50 (28) | 21/28 | 10 | +3.83 (10) | +2.63 (28) |
| Nasdaq-100 | ≤5 | Rose | +0.86 / +2.03 / +4.06 (42) | 33/42 | 18 | +4.81 (14) | +2.20 (42) |
| Nasdaq-100 | ≥95 | Fell | +1.01 / +0.53 / +0.95 (18) | 9/18 | 12 | +2.60 (10) | +0.66 (18) |
| Nasdaq-100 | ≥95 | Rose | +0.98 / +1.44 / +0.80 (24) | 15/24 | 7 | +3.26 (7) | +0.47 (24) |
| DXY | ≤5 | Fell | +0.21 / +0.08 / +0.09 (26) | 13/26 | 10 | +0.49 (5) | +0.08 (26) |
| DXY | ≤5 | Rose | −0.11 / +0.07 / +0.36 (37) | 19/37 | 17 | +1.02 (14) | +0.31 (37) |
| DXY | ≥95 | Fell | −0.07 / −0.13 / +0.11 (37) | 19/37 | 14 | +0.11 (9) | −0.15 (37) |
| DXY | ≥95 | Rose | −0.45 / −1.60 / −1.39 (21) | 4/21 | 8 | −0.77 (8) | −0.82 (21) |
| EUR | ≤5 | Fell | −0.26 (49) / −0.57 (48) / −1.30 (47) | 16/47 | 15 | −1.73 (15) | −1.37 (46) |
| EUR | ≤5 | Rose | −0.21 / −0.73 / −0.96 (11) | 3/11 | 7 | −0.05 (1) | −1.69 (11) |
| EUR | ≥95 | Fell | +0.26 / +0.19 / +0.58 (13) | 8/13 | 6 | +0.48 (4) | +0.85 (13) |
| EUR | ≥95 | Rose | +0.02 / +0.23 / +0.27 (62) | 33/62 | 17 | −0.44 (16) | +0.15 (62) |
| JPY | ≤5 | Fell | −0.07 / −0.21 / −0.57 (66) | 26/66 | 24 | +0.92 (24) | −0.92 (66) |
| JPY | ≤5 | Rose | −0.21 / −0.14 / +0.82 (11) | 6/11 | 7 | +3.20 (2) | +0.70 (11) |
| JPY | ≥95 | Fell | +0.90 / +0.35 / −0.11 (20) | 10/20 | 8 | +0.42 (3) | −0.74 (20) |
| JPY | ≥95 | Rose | −0.30 / −0.08 / +0.10 (44) | 23/44 | 14 | −0.76 (13) | +0.29 (44) |
| GBP | ≤5 | Fell | +0.40 / +0.91 / +1.26 (29) | 21/29 | 11 | +0.52 (10) | +1.06 (29) |
| GBP | ≤5 | Rose | +0.29 / +1.09 / +1.11 (10) | 7/10 | 4 | +2.16 (1) | +0.86 (10) |
| GBP | ≥95 | Fell | −0.35 / −0.44 / −0.38 (31) | 13/31 | 13 | −0.32 (7) | −0.69 (31) |
| GBP | ≥95 | Rose | −0.20 / −0.32 / −0.28 (74) | 30/74 | 18 | −0.24 (15) | −0.44 (74) |
| MXN | ≤5 | Fell | +0.10 / +0.03 / +0.22 (43) | 22/43 | 18 | +0.82 (14) | −0.19 (43) |
| MXN | ≤5 | Rose | +0.36 / +0.40 / +0.04 (27) | 14/27 | 11 | +0.50 (7) | −0.06 (27) |
| MXN | ≥95 | Fell | −0.13 / −0.09 / +0.40 (12) | 7/12 | 5 | +3.81 (1) | +1.27 (12) |
| MXN | ≥95 | Rose | +0.37 / +0.41 / +0.10 (36) | 18/36 | 8 | +1.92 (8) | −0.21 (36) |
| WTI | ≤5 | Fell | −0.43 / −0.06 / −0.85 (57) | 27/57 | 17 | +0.10 (17) | −0.19 (57) |
| WTI | ≤5 | Rose | +1.18 / +5.43 / +4.65 (8) | 6/8 | 6 | +6.60 (3) | +3.01 (8) |
| WTI | ≥95 | Fell | −0.51 / +1.13 / +2.42 (13) | 12/13 | 6 | +6.35 (2) | +2.57 (13) |
| WTI | ≥95 | Rose | +0.76 / +0.17 / +0.68 (51) | 29/51 | 11 | +2.59 (9) | −0.67 (51) |
| Brent | ≤5 | Fell | +1.14 / +1.07 / +2.84 (20) | 12/20 | 8 | +5.98 (3) | +1.35 (20) |
| Brent | ≤5 | Rose | −0.27 / −0.47 / +0.66 (40) | 22/40 | 11 | +1.99 (11) | +1.61 (40) |
| Brent | ≥95 | Fell | −0.91 / +1.23 / −1.19 (35) | 14/35 | 5 | −1.22 (5) | −0.94 (35) |
| Brent | ≥95 | Rose | +0.50 / +0.47 / +1.21 (16) | 10/16 | 5 | +1.75 (1) | +1.67 (16) |
| Gold | ≤5 | Fell | +0.09 / 0.00 / +0.43 (84) | 48/84 | 18 | −0.54 (17) | +0.96 (84) |
| Gold | ≤5 | Rose | +0.25 / +0.38 / +0.13 (21) | 11/21 | 12 | −4.89 (3) | +1.41 (21) |
| Gold | ≥95 | Fell | +0.24 / +0.78 / +1.64 (12) | 9/12 | 5 | −3.29 (3) | +1.32 (12) |
| Gold | ≥95 | Rose | +0.09 / +0.66 / +1.43 (57) | 38/57 | 16 | −2.01 (15) | +1.54 (57) |

## Check the date convention

The first set below takes Tuesday origins with exact Tuesday endpoints 7, 14 or 28 days later and preserves the preceding-close trend. The second keeps the full sample and instead measures price direction over the 28 calendar days **through** the position close. Both show median % moves from the position close with n.

| Market | Rank | Price | Exact Tuesdays +1 / 2 / 4w | Trend through position close +1 / 2 / 4w |
| --- | ---: | ---: | ---: | ---: |
| Nasdaq-100 | ≤5 | Fell | +1.36 / +1.76 / +2.50 (28) | +1.42 / +1.98 / +2.52 (29) |
| Nasdaq-100 | ≤5 | Rose | +0.86 / +2.03 / +4.06 (42) | +0.70 / +1.79 / +3.84 (41) |
| Nasdaq-100 | ≥95 | Fell | +1.01 / +0.53 / +0.95 (18) | +1.06 / +0.12 / −0.34 (19) |
| Nasdaq-100 | ≥95 | Rose | +1.06 / +1.65 / +0.82 (23) | +0.91 / +1.65 / +0.82 (23) |
| DXY | ≤5 | Fell | +0.21 / +0.08 / +0.09 (26) | +0.18 / +0.28 / +0.49 (28) |
| DXY | ≤5 | Rose | −0.18 / +0.05 / +0.39 (36) | −0.10 / +0.02 / −0.52 (35) |
| DXY | ≥95 | Fell | −0.07 / −0.13 / +0.11 (37) | −0.09 / −0.18 / −0.21 (36) |
| DXY | ≥95 | Rose | −0.45 / −1.60 / −1.39 (21) | −0.39 / −0.65 / −1.32 (22) |
| EUR | ≤5 | Fell | −0.26 (49) / −0.57 (48) / −1.30 (47) | −0.28 (50) / −0.62 (49) / −1.43 (48) |
| EUR | ≤5 | Rose | −0.21 / −0.73 / −0.96 (11) | 0.00 / −0.24 / −0.17 (10) |
| EUR | ≥95 | Fell | +0.26 / +0.19 / +0.58 (13) | +0.28 / +0.33 / +0.70 (12) |
| EUR | ≥95 | Rose | +0.01 / +0.22 / +0.23 (61) | +0.01 / +0.22 / +0.31 (63) |
| JPY | ≤5 | Fell | 0.00 (63) / −0.11 (62) / −0.37 (63) | −0.11 / −0.21 / −0.57 (66) |
| JPY | ≤5 | Rose | −0.21 / −0.14 / +0.82 (11) | −0.04 / −0.14 / −0.16 (11) |
| JPY | ≥95 | Fell | +0.90 / +0.35 / −0.11 (20) | +0.14 / +0.30 / −0.39 (23) |
| JPY | ≥95 | Rose | −0.30 / −0.08 / +0.10 (44) | −0.02 / +0.06 / +0.13 (41) |
| GBP | ≤5 | Fell | +0.40 / +0.91 / +1.26 (29) | +0.45 / +1.01 / +1.92 (29) |
| GBP | ≤5 | Rose | +0.29 / +1.09 / +1.11 (10) | −0.58 / +1.00 / −0.02 (10) |
| GBP | ≥95 | Fell | −0.35 / −0.44 / −0.38 (31) | −0.36 / −0.48 / −0.47 (33) |
| GBP | ≥95 | Rose | −0.20 (70) / −0.35 (70) / −0.26 (71) | −0.20 / −0.13 / −0.25 (72) |
| MXN | ≤5 | Fell | +0.10 / +0.03 / +0.22 (43) | −0.02 / +0.18 / −0.09 (42) |
| MXN | ≤5 | Rose | +0.36 / +0.40 / +0.04 (27) | +0.43 / +0.33 / +0.33 (28) |
| MXN | ≥95 | Fell | −0.13 / −0.09 / +0.40 (12) | +0.40 / −0.19 / +0.45 (11) |
| MXN | ≥95 | Rose | +0.25 / +0.40 / −0.03 (35) | +0.21 / +0.43 / +0.22 (37) |
| WTI | ≤5 | Fell | −0.55 (54) / −0.06 (55) / −0.85 (55) | +0.68 / +0.30 / +0.25 (57) |
| WTI | ≤5 | Rose | +2.72 (7) / +6.66 (6) / +6.60 (7) | −1.68 / −1.89 / −3.49 (8) |
| WTI | ≥95 | Fell | −0.51 / +1.13 / +2.42 (13) | +0.64 / +1.20 / +2.04 (8) |
| WTI | ≥95 | Rose | +0.76 / +0.17 / +0.68 (51) | +0.61 / +0.31 / +1.08 (56) |
| Brent | ≤5 | Fell | +1.23 / +1.33 / +2.63 (19) | +1.05 / +1.33 / +2.63 (19) |
| Brent | ≤5 | Rose | −0.27 / −0.47 / +0.66 (40) | −0.48 / −0.42 / +0.41 (41) |
| Brent | ≥95 | Fell | −0.91 / +1.23 / −1.19 (35) | +0.37 / +1.30 / −1.19 (39) |
| Brent | ≥95 | Rose | +0.50 / +0.47 / +1.21 (16) | −1.19 / −0.47 / +1.17 (12) |
| Gold | ≤5 | Fell | +0.09 / 0.00 / +0.43 (84) | +0.09 / −0.14 / +0.48 (79) |
| Gold | ≤5 | Rose | +0.25 / +0.38 / +0.13 (21) | +0.18 / +0.45 / +0.25 (26) |
| Gold | ≥95 | Fell | +0.24 / +0.78 / +1.64 (12) | +0.49 / +1.43 / +3.33 (8) |
| Gold | ≥95 | Rose | +0.09 / +0.66 / +1.43 (57) | −0.10 / +0.51 / +0.92 (61) |

## Reading the ledger

- The sample begins 4 January 2011, the first full year after the [CFTC released the historical TFF files](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm). Brent first has a full three years on 10 February 2015. Data stop 18 December 2026. The last mature weekly origins are 8 December for one week, 1 December for two and 17 November for four.
- Among 1,185 market observations with a one-week return, 1,173 were Tuesdays and 12 were holiday Mondays. No extreme lacks an origin. The Nasdaq-100 middle group omits 30 October 2012, which has no cash close. If a lookback start or forward endpoint falls on a closed day, the last close up to four days earlier applies. The forward rule affected 4, 5 and 2 market observations at one, two and four weeks. No endpoint after the cutoff is used.
- The first six markets use TFF leveraged funds. The last three use disaggregated managed money. Net is futures-only longs less shorts. The rank is 100 × (count below + half the ties) / 157 over (position date minus three calendar years, position date]. CFTC release dates follow the reconstructed C12 publication calendar, also used as a proxy for managed money. Historical revisions and delays limit first-print precision.
- The DXY series uses the venue daily mark. The [hourly comparison](t06_spreads.md#new-york-clocks) supports treating it as earlier than the 15:30 NY CFTC release. Standard states therefore use only reports and US 2y controls through the prior day.
- Nasdaq uses CME Mini 209742 against the cash index for consistency. The CFTC [announced on 5 May 2023](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm) that the broader 20974+ report includes e-micros. Its 16 December 2026 rank also clears the threshold at p97.77 of 157. Its printed net change exceeds the change between displayed levels by one contract. Only levels enter the rank. DXY is the ICE dollar contract against its cash index. FX returns are dollars per unit of currency, including reciprocal USDJPY and USDMXN. Commodities use nearby unadjusted futures with roll gaps. Brent refers to NYMEX Last Day 06765T. ICE Brent positioning can differ.
- In [the ledger](t04_events.csv), `event_rank` is the eventual print for `event`, released on `posted`. `report`, `released`, `net` and `pctile` describe the earlier print available by `pre`. Its age is `pos_age_days`, including stale observations through reporting gaps. `episode` is the Monday of the run's opening week. `pre4_pct` and `at4_pct` refer to the preceding-close and position-close trends. `post_entry` is the first trading date after publication.
- The [state tables](t04_states.md) rank seven earlier cases per contract and tail against the 15 December close. They use only the prior C12 state. A reference under an inactive tail is a comparison for the same price setup.
