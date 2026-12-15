# US federal deficit relative to nominal GDP

A positive ratio denotes a deficit. Values are percentages of GDP. Changes are percentage points. These are **revised descriptive histories**. The reference dates printed on charts cannot stand in for vintage estimates.

|Series|First reference|Last reference|Observations|Latest|
|---|---|---|---:|---:|
|Treasury, rolling 12 months|1981-09|2026-11|543|6.579%|
|OMB, fiscal years|FY1930|FY2025|96|5.855%|

At the 2026-12-14T23:53:42+00:00 cutoff, the latest monthly balance carries the FRED update 2026-12-10T20:04:00+00:00. Its trailing deficit is $2,121.54 billion against $32,247.01 billion of nominal GDP through 2026-09-30. The denominator comes from the GDP snapshot updated 2026-11-25T13:57:00+00:00. GDP can lag the monthly numerator.

## Construction and timing

- **Monthly**. Negate the sum of 12 consecutive Treasury balances in USD millions and divide by 1,000 for billions. Divide by the arithmetic mean of the four latest eligible quarterly BEA nominal GDP levels in USD billions at seasonally adjusted annual rates, then multiply by 100. Internal gaps total 0 months. Each monthly balance agrees with receipts less outlays within USD 1 million of rounding. No interpolation.
- **Treasury release clock**. Pair ALFRED dates in order starting with the 2015-10 reference month. This handles a delayed release and two publications in one month. ALFRED dates can reflect first FRED availability or a revision. The private ledger uses midnight Chicago time after each release date unless the latest reference has a matching FRED update timestamp. The earlier 409 observations have an assumed following month-end release. All of these are timing proxies. The values themselves incorporate subsequent revisions.
- **GDP clock**. A quarter becomes eligible on the first ALFRED GDP release at least 24 calendar days after quarter-end. Only releases through the Treasury reference month-end enter. This rule skips early corrections and can defer an early advance print. The GDP calendar alone cannot identify first estimates.
- **Fiscal years**. Negate OMB's fiscal balance in millions and divide by OMB's fiscal GDP in billions on the identical fiscal year-end, with the same unit conversion. The OMB inputs begin in different years and end at 2026-09-30 and 2025-09-30. The matched ratio stops at their common end. The June-to-September transition quarter in 1976 has no separate annual observation. Annual labels identify the year of the fiscal end. No publication-date interpretation. FRED's [precomputed ratio](https://fred.stlouisfed.org/data/FYFSGDA188S) uses calendar-year GDP.
- **Reconciliation**. The annual and monthly versions remain separate. At common fiscal ends the maximum absolute difference in their deficit numerators is $21.036 billion. The underlying balances differ even before assigning GDP. The private ledger records the discrepancies.

## Public inputs

The direct CSV and ALFRED text requests returned HTTP 503 in this capture. Complete indexed public tables supplied the values and calendars. The adapter checks series identities, units, endpoints, continuity and the monthly fiscal identity. It records source hashes and update times outside the repository. To refresh, use the public downloads below, naming FRED files by series code with a CSV extension and ALFRED calendars by release code with a TXT extension. Keep them in the private history staging folder. An unchanged private capture remains an old reading.

|Input|Reference span|Rows|Table|Refresh|
|---|---|---:|---|---|
|MTSDS133FMS|1980-10-01 to 2026-11-01|554|[Source](https://fred.stlouisfed.org/data/MTSDS133FMS)|[Download](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MTSDS133FMS)|
|MTSR133FMS|1980-10-01 to 2026-11-01|554|[Source](https://fred.stlouisfed.org/data/MTSR133FMS)|[Download](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MTSR133FMS)|
|MTSO133FMS|1980-10-01 to 2026-11-01|554|[Source](https://fred.stlouisfed.org/data/MTSO133FMS)|[Download](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MTSO133FMS)|
|GDP|1947-01-01 to 2026-07-01|319|[Source](https://fred.stlouisfed.org/data/GDP)|[Download](https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDP)|
|FYFSD|1901-06-30 to 2026-09-30|126|[Source](https://fred.stlouisfed.org/data/FYFSD)|[Download](https://fred.stlouisfed.org/graph/fredgraph.csv?id=FYFSD)|
|FYGDP|1930-06-30 to 2025-09-30|96|[Source](https://fred.stlouisfed.org/data/FYGDP)|[Download](https://fred.stlouisfed.org/graph/fredgraph.csv?id=FYGDP)|
|release_dates_363|2015-11-12 to 2026-12-10|134|[Source](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=363)|[Download](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=363)|
|release_dates_53|1947-07-20 to 2026-11-25|866|[Source](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=53)|[Download](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=53)|
