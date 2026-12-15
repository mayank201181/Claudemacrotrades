# Public source availability

The refresh checks the public [history staging folder](https://github.com/mayank201181/Claudemacrotrades/tree/codex-inputs/history). Only public data and identified sources are eligible. No raw market histories enter the research branch.

## Available from staging

At input revision `129a27a53f0e26708a1ac8dec02e5ee4936073f6` the [source ledger](https://github.com/mayank201181/Claudemacrotrades/blob/129a27a53f0e26708a1ac8dec02e5ee4936073f6/history/README.md) identifies Shiller’s workbook, Jordà–Schularick–Taylor release 6 and the Bank of England millennium workbook. The JST file is Stata format. Its usage terms are documented in that ledger.

## Missing direct data

The Bundesbank API host is outside the environment allowlist. These are daily references rather than exchange closes. Keep that distinction when interpreting cross-market differences.

|Series|Requested file|
|---|---|
|DE 2Y|[Bundesbank CSV](https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A610.000000WT0202.A?format=csv)|
|DE 5Y|[Bundesbank CSV](https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A620.000000WT0505.A?format=csv)|
|DE 10Y|[Bundesbank CSV](https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A630.000000WT1010.A?format=csv)|
|DE 30Y|[Bundesbank CSV](https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A640.000000WT3030.A?format=csv)|

Investing.com and RBNZ are `source_blocked` and excluded. The [USDKRW hourly archive coverage check](https://datafeed.dukascopy.com/datafeed/USDKRW/2026/10/BID_candles_hour_1.bi5) stopped at HTTP 429. See [FX notes](fx_notes.md).

## Additional curve files

The following official BoE requests returned HTTP 403. Staging either file would extend the tenors available in [curve coverage](curves_notes.md).

- [glcnominalddata.zip](https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcnominalddata.zip) supplies the historical UK nominal curve.
- [boe_uk_named.csv](https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01%2FJan%2F1990&Dateto=14%2FDec%2F2026&SeriesCodes=IUDSNPY%2CIUDSNZC%2CIUDMNZC&CSVF=TN&UsingCodes=Y) covers three individual series.

The corresponding Bundesbank file names are `DE2Y.csv`, `DE5Y.csv`, `DE10Y.csv` and `DE30Y.csv` with their full BBSSY headers.
