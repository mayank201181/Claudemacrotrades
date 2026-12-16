# World Bank print tables and annual growth identities

**21 current observations and 37 older comparisons agreed within rounding.** This [supplement](checks.csv) uses the published statistical tables. The mapped API remains `source_blocked`. The Euro area aggregate is absent in each of these tables. Regional totals with a different membership are excluded.

| Table | Test | Current | Prior years only |
| --- | --- | ---: | ---: |
| [6.8](https://wdi.worldbank.org/table/6.8) | 2025 net inward direct investment as a share of GDP | 18 | 0 |
| [4.8](https://wdi.worldbank.org/table/4.8) | 2024 trade openness from exports plus imports of goods and services, each as a share of GDP | 3 | 19 |
| [4.4](https://wdi.worldbank.org/table/4.4) | 2023 food, farm raw materials, fuels and ores/metals as a share of merchandise exports | 0 | 18 |

Each printed input contributes up to 0.05 pp to the tolerance. The compact data contribute 0.00005 pp. Japan, New Zealand and the US carry 2024 trade observations. A matching older annual observation cannot establish the current value or exclude a newer release.

**Internal check.** For each common year, divide the gross growth factor for nominal USD GDP by the factor for population. The implied per-capita change agrees on [273 dates across 24 economies and components](identities.csv), including 20 dates on the separate Taiwan source. Checking the exact interval allowed by rounding gives a largest absolute discrepancy of 0.00013271 pp. Adding 1 bp to the displayed per-capita growth fails in all 273 controls. Shared input errors can cancel, so this adds zero publisher checks.

Use [fetch.mjs](fetch.mjs) with the public Exa text reader and save the returned UTF-8 files under `$C06_CACHE/wdi-paper` outside Git. Compare with the [edition hashes](sources.csv) before running `python research/c06/challenge/wdi/check.py`. The live table URLs roll. No access to the underlying API is needed.
