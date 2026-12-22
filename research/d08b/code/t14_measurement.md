[D08 scan evidence](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t14_measurement.md) · [Frozen rule 5](../rules.md) · [All verdicts](../verdicts.md) · [Variant register](i6/variants.csv)

## 6. ES holiday iron fly · C

**Pass on the short fly.** The three holdout windows required 149.9 bp of credit on average, against 117.3 bp on matched dates. The 2018 rally and 2024 selloff each consumed a continuous 2% wing even after allowing for the 10:05 entry clock. Without the four firm prices, profitability is unknown.

**21 Dec vendor close.** [March ES](../code/i6/current.csv) was 7,414.75, up 5.11% in five sessions and below its 7,524 50-day mean. RV20 was 26.28 versus 12.41 vol. With unchanged history, even the minimum possible 23 Dec RV of 20.85 exceeds the maximum trailing median of 12.54. Settlement verification matters given zero reported volume on 137 of 273 deferred observations. The generic series rolls in this window and gives a floor of 22.16.

- **Pricing and crowd.** VIX9D 14.83 versus VIX 17.00 suggests some holiday calm is priced. Neither prices this fly. Leveraged funds were net short 176,284 S&P contracts but at the 99.7th percentile of three-year net positioning on 16 Dec, released 18 Dec and stale by five days. That leaves little evidence of a crowded futures short.
- **Decision.** Recheck the March settlement series on 23 Dec. Stand down at or below the RV threshold. At 10:05 New York on 24 Dec require the 31 Dec close expiry, the nearest strike (ties down), the narrowest symmetric listed wings at least 2% out, simultaneous firm quotes and a positive credit. The cash session closes at 13:00 that day. Flatten deliveries immediately at expiry.

**Measurement.** Zero strict trades. Historical four-leg prices and delivery-specific signals are incomplete. The historical [March-labelled archive](../code/i6/march_coverage.csv) has at most 78 pre-signal marks per delivery against 273 required. D08’s generic ES series supplies 9 high-RV proxies in 2000–25, with 16 low and one missing state. Use the next US equity session’s close to the last December close. Continuous ATM and exactly 2% wings imply a debit of min(absolute terminal move, 200 bp). The inside-wing frequency is a price diagnostic. A win rate and net return are unobservable. The t-statistic tests mean debit against zero on disjoint windows. The original scan saw the holdout.

| ES high RV | n | Inside wings | Median bp | Mean bp | t |
|---|---:|---:|---:|---:|---:|
| Fit · 2007–17 | 6 | 83.3% | 101.5 | 116.6 | 4.17 |
| Holdout · 2018, 2021, 2024 | 3 | 33.3% | 200.0 | 149.9 | 2.99 |
| All high RV | 9 | 66.7% | 126.3 | 127.7 | 5.37 |
| Remove best · 2017 | 8 | 62.5% | 160.2 | 138.5 | 5.78 |

![Required winged ES credit by event and uncertainty in the entry price](../charts/i6.png)

**Clock check.** The [quarter-hour ranges](../code/i6/timing.csv) put the holdout mean at 140.2–146.7 bp using a separate continuous ES tape. At the 21 Dec close that historical hurdle scales to **104–109 ES points** before costs against an ideal 148.3-point wing. The listed package remains unpriced. The 2024 move cleared 2% by as little as 4.7 bp, so actual strike rounding matters. 2008, 2018 and 2024 tie at the daily cap, each contributing 17.4% of total required credit. A unique worst P&L year needs actual premiums.

| Mean required bp | n | Event | Matched | Shuffled | Matched p | Shuffled p | Selected p |
|---|---:|---:|---:|---:|---:|---:|---:|
| ES high RV | 9 | 127.7 | 131.4 | 117.1 | 0.409 | 0.679 | 0.985 |
| ES low RV comparator | 16 | 64.8 | 100.4 | 110.6 | 0.002 | 0.002 | 0.018 |
| SPX close · pre-2000 | 22 | 111.1 | 106.6 | 115.2 | 0.648 | 0.374 | 0.774 |
| NDX close · pre-2000 | 7 | 144.8 | 146.0 | 145.3 | 0.487 | 0.480 | 0.864 |
| SPX close · 2000–25 | 9 | 126.0 | 133.8 | 125.7 | 0.327 | 0.511 | 0.930 |
| NDX close · 2000–25 | 10 | 144.6 | 147.8 | 139.6 | 0.416 | 0.579 | 0.966 |

- **Nulls.** Same regime and session count, 8–17 controls per primary event by entry weekday, month and prior 50-day trend. Shuffles preserve event year. Each of 1,000 shuffles reselects within era. [BH includes all 18 tests](../code/i6/variants.csv) across seven original-era variants including cash opens, seven holdouts and four earlier transfers. The low-RV comparator accounts for much of the apparent seasonal calm. Its 64.8 bp supplies no evidence on the premium collected. SPX’s pre-2000 open equals the prior close in 14/18 cases, so rely on the close-clock transfer.
- **[Sensitivity](../code/i6/robustness.csv).** Mean bp (n) by decade from the 2000s are 197 (2) / 101 (5) / 125 (2). Positive versus non-positive prior week gives 95 (5) / 169 (4). Above versus at or below the 50-day mean gives 96 (5) / 168 (4). The positive week and below-average level give conflicting reads.
- **Economics.** For strike K and width W the required package credit is min(absolute expiry gap to K, W) plus net costs. Sell the straddle at bids and buy wings at offers. Maximum gain is credit, maximum loss W less credit before fees. Historical spreads, fees, financing and delivery slippage are missing. Monthly option studies support two-sided jump risk but leave the holiday credit unanswered.
- **Grade change.** C is the ceiling without executable premiums. Upgrade only on fresh fixed-delivery trades with positive net results, both nulls and BH surviving.

**Sources wanted.** Historical March settlements, 10:05 firm four-leg books, expiry listings, financing and flattening costs. Yahoo ESH26 returned 404. Dukascopy returned partial 503s. Cboe, Federal Reserve, SSRN and NBER full text requests returned 403. [Receipts](../code/i6/sources.csv) · [Event ledger](../code/i6/events.csv) · [Methods and exclusions](../code/i6/README.md) · [All nulls](../code/i6/nulls.csv)
