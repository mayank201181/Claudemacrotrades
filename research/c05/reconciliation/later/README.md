# Second A51 cutoff

**0/42 latest short signs disagree.** Bar dates differ for 15, down from 28 in the [incident comparison](../README.md). Only 24 pairs of observations are both current and on the same date. Among those, 0 signs differ.

The [second unpatched A51 snapshot](https://github.com/mayank201181/Claudemacrotrades/tree/6febfd8c92593f47a8dee07c807fedef4a30c249) at 2026-12-14T23:51:10.452105+00:00 follows the unchanged [TL1 release](https://github.com/mayank201181/Claudemacrotrades/tree/56112c9f0bab07ff4cffe1b75776beaf8fac30f3) at 2026-12-14T23:47:24+00:00. The [incident snapshot](https://github.com/mayank201181/Claudemacrotrades/tree/e45a674ba0ea5776791c3fcd9a7f1a564c99bf84) was sampled at 2026-12-14T22:10:34.311753+00:00. All three cutoffs remain separate. The later build had 141/142 fast signs and 141/142 slow signs. Across builds 0 fast and 0 slow signs changed.

- Different latest dates occur on BRENT, COPPER, DXY, GOLD_FUT, KOSPI, NATGAS, NIFTY, SILVER_FUT, SX5E, USDBRL, USDIDR, USDINR, USDKRW, USDTWD, WTI. Pairs on the same stale date are ASX200, EU10Y, JP10Y.
- [States](states.csv) covers the full A51 roster, with the actual A51 and TL1 labels, public TM1 replay and independently recomputed A58 formula where recoverable. A58 implied by A51 is a separate algebraic proxy. The [input ledger](inputs.csv) pins the selected history, dates, bar count and digest. The [paired date review](../../feed_review/README.md) explains the two regressions.
- `later_status` is the A51 release status. `sessions_behind` and `A51_status` reproduce the lag and reason from its accompanying `freshness.json` on the Singapore clock (`lag_as_of`). The two deadlines differ on 13 release-current rows. The current-pair count requires both sources to be timely and the dates to agree.
- Every advancing FX endpoint (60) matched the later card's rounded RSI14, both SMA directions and both durations. Every shared historical close matched the first reconstruction. The corrected state histories also contain earlier observations (AUDCNH +1, USDCNH +13). Comparing sample sizes across cutoffs must account for these dates. For the two regressions (ASX200, SX5E) the calculation stops at the earlier bar in the second build.
- Of 142 rows, 117 recovered histories match the reported date and SMA directions. Date gaps affect DAX, and 24 lack sufficient history. Among 80 rows with unchanged dates, 16 endpoint checks differ on RSI or age despite matching trend signs. These captures cannot establish exact historical data vintages. A blank denotes a check without a usable input.
- [Attribution](attribution.csv) assigns 1,095/19,854 short-versus-fast disagreements to the TL1 buffer alone (1,037), differing closes alone (57) or both (1). They offset on 156 other dates. The denominator grew from 19,828 to 19,854 through 13 newly aligned FX closes and 13 additional historical matches.

## Two-year overlap

[Pairwise fractions for each market](disagreement.csv) use exact common observations in (2024-12-14, 2026-12-14]. [Totals](totals.csv) pool asset dates and count each TM1 model once. See the [method](../README.md#reading-the-evidence) for instrument proxies, retained observations and sign conventions. M is the TM1 public replica oriented to yield or quote, P and S are TL1 primary and short, F and L are A51 5/35 and 50/200, A is the A58 5/35 formula. Historical readings are reconstructions. No authenticated TM1 rows were read.

| Pair | Markets | Differences / common dates | Share |
|---|---:|---:|---:|
| M / P | 38 | 4,972 / 18,499 | 26.88% |
| M / S | 38 | 6,817 / 18,499 | 36.85% |
| M / F | 37 | 6,599 / 17,518 | 37.67% |
| M / L | 37 | 5,343 / 16,894 | 31.63% |
| M / A | 37 | 6,599 / 17,518 | 37.67% |
| P / S | 42 | 5,808 / 21,238 | 27.35% |
| P / F | 41 | 5,796 / 19,854 | 29.19% |
| P / L | 41 | 4,531 / 19,050 | 23.78% |
| P / A | 41 | 5,796 / 19,854 | 29.19% |
| S / F | 41 | 1,095 / 19,854 | 5.52% |
| S / L | 41 | 7,654 / 19,050 | 40.18% |
| S / A | 41 | 1,095 / 19,854 | 5.52% |
| F / L | 118 | 21,584 / 53,977 | 39.99% |
| F / A | 118 | 0 / 57,564 | 0.00% |
| L / A | 118 | 21,584 / 53,977 | 39.99% |

## Reproduce

Use the [original cache](../README.md#reproduce) and [fresh-v2 hourly replay](../../freshness/reproduce.md). From this directory, point T at pinned main, C at the cache, D at the original release directories and B at the later Technicals checkout from [receipt.json](receipt.json). The runner rejects any snapshot with different index or label content. A replay requires access to the captured public histories. No network access is used by this script.

```sh
python compare_later.py --repo "$T" --cache "$C" --data "$D" --later "$B" --out .
```
