# How crowded are the trades?

**Short euros look crowded against USD. Gold looks ordinary once scaled by open interest.** The cross itself is less extreme. The sterling downside case is an external-balance miss while euro shorts cover. A short squeeze in GBP against USD could point the other way. These four CFTC markets do not measure the whole FX or gold book.

## Futures only · positions on 16 December 2026, available on 18 December

| Contract and category | Net contracts | Open interest | Net / OI | Net percentile | Net / OI percentile |
|---|---:|---:|---:|---:|---:|
| EURGBP leveraged funds | −6,715 | 41,782 | −16.07% | 18.2 | 30.3 |
| EURUSD leveraged funds | −79,224 | 846,693 | −9.36% | 1.0 | 0.3 |
| GBPUSD leveraged funds | +5,188 | 247,536 | +2.10% | 5.4 | 6.1 |
| COMEX gold managed money | +106,910 | 365,321 | +29.26% | 27.1 | 49.4 |

- **Sterling.** The direct cross flipped from +1,254 on 14 December to −6,715 on 16 December. Open interest fell 22.2% between those snapshots and the leveraged spread column fell from 9,174 to zero. Changes around expiry make the gross short increase a poor measure of fresh conviction. EUR and GBP futures against USD have different contract sizes and investor exposures. Adding them to the cross would double count some risk.
- **Gold.** Open interest itself was at the 6.7th percentile. The net long grew by 8,059 contracts versus 8 December but fell by 719 from 14 December. The near-median net share weakens the case that funds must chase an initial rally.
- **Korea.** [KRX foreign cash](korea/state.csv) identifies realized selling. The [18 December KOSPI 200 monthly option record](korea/positioning.csv) had a 1.02 put/call open-interest ratio. Only one of the preceding 252 readings was lower. A ratio of contracts cannot identify the buyer or the sign of dealer exposure. Avoid reading the cash streak as a consensus bet on an equity crash.

## Checks

Use the [CFTC annual files](sources/market.csv.gz) for 2023–26, retrieved 21 December UTC. D07’s [publication history](sources/lineage.csv) and the [weekly report](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf121626.htm) put the Wednesday snapshot on Friday’s tape. D07 applies the financial release calendar to managed money. This is a dated positions check. It introduces no trade filter.

For each contract use all reports strictly after 16 December 2023 through 16 December 2026. Keep Monday 14 December in the ledger for reconciliation. Omit that additional observation in the three-year ranks, as in D07. Each rank uses 157 observations including the last, with half weight for ties. Weekly change compares 16 December with 8 December. Net equals outright longs less outright shorts within the stated category. The denominator is total open interest in that contract across all traders. Positive EURGBP is long EUR versus GBP.

[Summary](positioning.csv) · [All observations and report dates](sources/position_history.csv.gz) · [Rebuild and check against D07](code/positioning.py)
