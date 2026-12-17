# G4 supplement · 155 initially unverified calculations

**38 more calculations reconcile to external inputs or a separate GDP denominator. Fifty further rows pass internal identities.** The [first-pass ledger](../../g4/ledger.csv) remains intact. Join [results](results.csv) on country/indicator and day. A successful check here does not reclassify a blocked original source.

| Result | Rows | What the test established |
| --- | ---: | --- |
| `external_inputs` | 23 | Independent replay of three dated two-year yields less BIS policy, 16 stock/GDP ratios, two transaction-based and one stock-based credit impulse, and Swiss central-bank asset momentum. |
| `public_plus_feed` | 15 | Quarter-end dashboard broad-money growth less nominal GDP growth rebuilt from OECD or ECB observations. The public headline itself is an input. |
| `identity_only` | 50 | Thirteen stock/GDP ratios, eight credit impulses and 29 momentum readings can be reconstructed from other public fields. Inputs overlap between identities. Agreement cannot establish the underlying national releases. |
| `unresolved` | 67 | Two historical two-year yields, three monthly Bund means, 30 stock ratios, 27 momentum windows, four GDP growth comparisons and one credit impulse need additional comparable inputs. |

## What could have broken these checks

- **Dates.** For the euro area, Japan and the UK both rate observations must be present on the spread date. Germany and Canada still lack the historical two-year observation. The OECD ten-year monthly series differs from the required average of the German daily benchmark in all three comparisons. Substituting it would create spurious differences.
- **Levels and growth.** Use domestic-currency, current-price GDP flows with the mapped seasonal convention. Sum four consecutive quarters through the observation date. A one-quarter carry is admissible. New Zealand uses the preceding quarter. The ECB area code is checked against its fixed-composition codelist. Reported quarterly excess uses same-quarter nominal growth, distinct from the trailing sum. Compare signed transactions over consecutive 12-month windows for the euro area and UK, and second differences of the stock for the US.
- **Identities.** A ratio multiplied by its contemporaneous trailing GDP restores a stock for checking another series. Alternatively, let `x` be log monthly stock growth and `y` log annual growth. Then `x[t] - x[t-12] = y[t] - y[t-1]`. The mean of the previous 60 monthly changes equals the sum of the five non-overlapping annual changes divided by 60. The two identities eliminate the unknown raw levels from the one-sided seasonal calculation. The test requires an unbroken panel and a compatible adjustment. Published annual growth may be rounded or revised on another basis. Brazil explicitly distinguishes first-release growth from revised historical stocks.
- **Precision and falsification.** Use the G4 absolute tolerance of 0.00005001 in the displayed unit, tightened to 0.00001 for annual growth chains. Round the two-year spread to two decimals in bp first. Every successful match is rerun with the target moved by one unit and must fail. Two hundred seeded synthetic histories test that eliminating levels produces the same seasonal estimate, and perturbing the annual input breaks it. No mismatched or non-equivalent alternative is classified as a dashboard error.
- **Coverage.** `panel_size` gives the input window for each calculation. For identities this counts the chart inputs or monthly panel, excluding auxiliary GDP. A control can record a failed direct method alongside a successful identity. The blocked-host and alternative list in [G4](../../g4/blocked.csv) still applies.

## Reproduce

Follow the [G4 cache procedure](../../g4/README.md), then run from the research checkout.

```sh
python research/c06/challenge/public_legs/check.py --fetch
python research/c06/challenge/public_legs/check.py
```

[Supplementary sources](sources.csv) record agency URL, retrieval time and hash. Original historical rate and monetary inputs use the G4 source map and [feed receipts](../../g4/feed_checks.csv). Cache reuse verifies response digests. Fresh downloads may reflect revisions.
