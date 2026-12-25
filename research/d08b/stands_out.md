# D08b · What was priced before the signals

[Original ranked scan](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/stands_out.md) · [Frozen rules](rules.md) · [Confirmation results](verdicts.md)

**The US data land before the provisional EM entry and the yen decision.** Four [calendar snapshots](code/context_sources.csv) agreed on +0.2% m/m core PCE for 23 December at 21:30 Singapore. The January/February fed funds spread implied a **21.24 bp step** at the 27 January meeting under a flat effective-rate basis. A soft print can squeeze duration shorts and unwind dollar longs at the same time. A hot print risks a sell-off in the higher-beta EM longs.

The [21 December strip](code/pricing.csv) uses January 95.835 and February 95.650, an 18.5 bp rate spread multiplied by 31/27. Both contracts traded in the hour ending 16:00 New York. The next hour ended at the same marks, but the new February download reported zero volume in that hour. The step assumes no change in the effective-rate basis. A basis change would move the estimate.

## Decision times in Singapore

These are the clocks in the [frozen rules](rules.md). Each entry remains conditional on the official calendar, required prices and any existing position in that rule. Dates through 21 December refer to the local market date.

| Singapore | Market clock | What matters |
| --- | --- | --- |
| 23 Dec 00:00 | 22 Dec 16:00 London | Provisional [EM rank](code/i2/clock.csv) if Jakarta is closed on 24 Dec. Recheck effective rates, especially the MXN–IDR tie. |
| Verify ICE time | 22 Dec ICE settlement | [March Brent](code/i1/clock.csv) is the candidate short. Official 21 Dec Feb–Mar at or below 2.00 kills it. March–April is already below 2.00. |
| 23 Dec 04:30 | 22 Dec 15:30 New York | [10y](code/t16_states.md) only if flat after skipping the 1 Dec signal. An announced early close moves the cut to 02:00 Singapore. |
| 23 Dec 21:30 | 23 Dec 08:30 New York | [Core PCE](code/pricing.csv) is due after the provisional rank, 2½ hours before EM execution. The frozen rank does not refresh on the data. |
| 24 Dec 00:00 | 23 Dec 16:00 London | Provisional [EM entry](code/t18_carry.md) with all simultaneous forward and NDF legs required. |
| 24 Dec 06:00 | 23 Dec 17:00 New York | Recheck [USDJPY](code/i3/scenarios.csv) above both means and at or below the RV median. |
| 24 Dec 23:05 | 24 Dec 10:05 New York | [March ES](code/t14_measurement.md) needs high RV at the final pre-24 Dec settlement and a listed, executable four-leg credit. |
| 25 Dec 06:00 | 24 Dec 17:00 New York | Conditional [USDJPY entry](code/t10_states.md) if this is the next tradable close. |
| 28 Dec 23:00 | 28 Dec 16:00 Frankfurt | Conditional [Bund entry](code/t09_evidence.md) if D0 is confirmed as 17 Dec. Require borrow and keep the entry issue. |

## Positioning at the last report

| Exposure | Futures net | 3y percentile | What would hurt |
| --- | ---: | ---: | --- |
| NYMEX Brent | +1,139 | 14.3 | A supply squeeze. The long is already light and this series cannot locate ICE March risk. |
| WTI | −645 | 6.1 | Short covering into a disruption could swamp a curve signal. |
| BRL / ZAR | +8,861 / −1,775 | 76.1 / 27.1 | The BRL long is the crowded half. A ZAR short squeeze would help the basket. |
| MXN | +13,509 | 31.5 | A peso rebound hurts the short. Comparable INR and IDR contracts are missing. |
| JPY | −27,749 | 64.0 | Yen buying can hurt USDJPY. The short is modest relative to its own history. |
| US 10y | −2,539,222 | 1.6 | A rally hurts outright shorts. Cash-futures basis hedges can inflate this count. |
| E-mini S&P | −176,284 | 99.7 | Net remains short, unusually little by historical standards. These data do not measure short gamma. |

[Recomputed CFTC positions](code/positioning.csv) · [Dated sources](code/context_sources.csv). Futures only, 16 December, released 18 December, five days old at the 21 December close. Crude uses managed money. Financial futures use leveraged funds. Ranks use the latest weekly observation over three years, 157 reports including the current one, half weight on ties. There is no comparable Bund-versus-swap position measure. These are crowding indicators, separate from the rule filters.

**Sources wanted.** Direct Cboe VIX and VIX9D history requests on 22 December redirected to cdn-api.cboe.com outside the permitted list. A separate check of the original [Yahoo closes](code/context_sources.csv) reproduced VIX9D 14.83 and VIX 17.00 on 21 December. The [D08 curve comparison](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t14_measurement.md) measures index volatility at other maturities. Neither index prices the holiday ES package.
