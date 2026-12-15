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

## Additional official source files

The NBER download host is outside the workspace allowlist. Its published [railroad share prices](https://data.nber.org/databases/macrohistory/rectdata/11/m11005.dat) and [consol yields](https://data.nber.org/databases/macrohistory/rectdata/13/m13019.dat) are useful cross-checks of the corresponding NBER releases available via FRED. No data from the blocked host were retrieved here.

FRED graph downloads returned HTTP 503 during collection. Published FRED observation tables supply an alternative source for this snapshot. Unmodified CSVs with their series headers would let the next run use the download format. The following links are intended for an authorized public-source refresh. Restricted ICE and Moody’s histories should stay in a local input folder, outside the public repository.

| Purpose | Direct download |
|---|---|
| Monthly Treasury balance, receipts and outlays | [MTSDS133FMS.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MTSDS133FMS) · [MTSR133FMS.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MTSR133FMS) · [MTSO133FMS.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MTSO133FMS) |
| Nominal GDP | [GDP.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDP) |
| Fiscal-year balance and GDP | [FYFSD.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=FYFSD) · [FYGDP.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=FYGDP) |
| IG and HY option-adjusted spreads, local only | [BAMLC0A0CM.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLC0A0CM) · [BAMLH0A0HYM2.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2) |
| Long investment-grade yield series, local only | [DBAA.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DBAA) · [DAAA.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DAAA) · [BAA.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAA) · [AAA.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=AAA) |
| Funding reference rates | [SOFR.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=SOFR) · [IOER.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=IOER) · [IORB.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=IORB) · [SOFR90DAYAVG.csv](https://fred.stlouisfed.org/graph/fredgraph.csv?id=SOFR90DAYAVG) |
| ALFRED release calendars | [release_dates_363.txt](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=363) · [release_dates_53.txt](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=53) |

Official publishers can revise history or change its publicly visible span. A later source file must retain its actual retrieval date.
