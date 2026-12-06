# Reproducing the A55 feed comparisons

The FX sample spans 5 December 2024 to 4 December 2026. The official archive contained data through 27 November 2026 when the inputs were frozen. Each spot comparison uses a quote dated 12:00 New York on the federal calendar, in the same base/quote direction as the Federal Reserve H.10 series. The adapters check the two active Dukascopy sides or the exact Yahoo FX instrument and an active hour. The latter supplies an indicative opening quote with unspecified side. The measure is the absolute difference in basis points of spot, computed as 10,000 × |bridge / H.10 − 1|. Pooled quantiles give each matched currency-day equal weight.

Run from the repository root using the existing technicals Python environment. Point the input and output directories outside Git.

```bash
python -m astra_results.a55.fx_overlap --private /private/a55-inputs --output /tmp/a55-fx-diagnostics
python -m tests.technicals.a55_yield_reference --private /private/a55-yields
python -m scripts.freshness --all --as-of 2026-12-06T08:00:00+08:00 --out /tmp/a55-freshness.json
```

The FX archive contains `official/SYMBOL.json` as a date-to-H.10-value mapping and `quotes/SYMBOL_SIDE_START_END.json` with private hourly quote files. The side is BID, ASK or Y. Each file has a `rows` array of timestamp in UTC milliseconds, open, high, low, close and volume. Yahoo files also have provider `meta` for pair identity. The driver applies the production filters and uses seed 20261206 to sample ten distinct NY dates uniformly, followed by one eligible currency on each. Only aggregate errors and those ten absolute errors are written. The private inputs preserve reproducibility when public intraday history rolls off the vendor. For a comparably licensed new window, pass `--live --start YYYY-MM-DD --end YYYY-MM-DD` and configure provider permissions through the same `H10_BRIDGE_SOURCES` setting as the production adapter. Availability varies by provider and quote currency.

The yield screen compares the distinct local market observations against the matching Investing benchmark close and measures the absolute gap in basis points of yield. Percentage-point inputs are multiplied by 100. It selects one common date per instrument plus one preselected repeated instrument, with ten distinct dates and seed 20261206. The individual US five-year note uses the actual FedInvest clean price, matched by issue date and CUSIP against the TreasuryDirect auctions feed. Re-evaluations use the same selected date. Missing prices, German noon versus closing conventions, and alternatives that exceed the desk tolerance stay visible in the results. Each underlying publisher, its schedule, and terms are recorded in [prior_research.csv](prior_research.csv).
