# Public inputs and unavailable sources

**14 Dec 2026, 23:53 UTC.** The public [history branch](https://github.com/mayank201181/Claudemacrotrades/tree/codex-inputs/history) was read at [129a27a53f0e](https://github.com/mayank201181/Claudemacrotrades/tree/129a27a53f0e26708a1ac8dec02e5ee4936073f6/history). The [source register](https://github.com/mayank201181/Claudemacrotrades/blob/129a27a53f0e26708a1ac8dec02e5ee4936073f6/history/README.md) describes the staged files. See [every requested URL](source_requests.csv) and [actual daily coverage](phase1/wide/coverage.csv).

## Staged for this release

- `JSTdatasetR6.dta`
- `shiller_ie.xls`
- `a-millennium-of-macroeconomic-data-for-the-uk.xlsx`

JST release 6 is the Stata file. It has noncommercial and attribution conditions. See [terms and citation](phase2/jst_sources.md). The Yale workbook is historical. The [valuation notes](valuation_notes.md) identify the later source. Staged data files remain outside this research branch.

## Highest-impact gaps

- **FX.** Investing.com and RBNZ are `source_blocked` and excluded. A replacement for a missing Asian or EM pair must supply hourly or finer spot quotes with a verifiable timestamp convention. A local reference price, NDF or monthly BIS series cannot supply the New York close. See [FX continuity](phase1/fx_continuity.md) and [hourly coverage](phase1/fx_continuity_hourly.csv).
- **Rates.** The Bundesbank daily API is outside the cloud allowlist. The historical UK curve ZIP and a named-tenor BoE request were refused during the original collection. UK par and spot yields are separate. RBA F2 provides no 30-year constant maturity. See [curve sources](curves_notes.md).
- **Earlier markets.** An official table, citation or catalogue is listed where no independently verified file URL exists. An interpolated nineteenth-century price, an unlicensed chart or a central parity is insufficient to replace an observed close. See [investment gaps](phase4/boom_gaps.csv).
- **Desk.** Branch histories and publication lags determine which inputs can be compared. [Screen receipts](phase5/desk_state.md) and [older sources](phase5/flow_sources.csv) use different clocks.

## How a new capture reads the files

Use unmodified, public publisher files in the private work directory under `staged/history/`. Files with compatible names in the public history branch are read there automatically. A repository URL here records a request or citation. It is not a request to upload restricted data.
Direct economic data downloads returned HTTP 503 in the initial environment. The initial build read published FRED and ALFRED table text preserved from the public search index. The fresh loader uses the 38 official export and calendar URLs below. 14 require a fresh snapshot. The other 24 are dated historical comparisons, which `--prior` can carry over with verified hashes. A failed required live request stops the economic build. It does not silently update a reference date.
The private credit series have separate terms. Keep ICE and Moody’s downloads local. Only derived matches and the corresponding SPX comparisons enter the public chart book. See [credit conventions](credit_notes.md).

## Economic releases

|Series or file|Endpoint|Status and scope|
|---|---|---|
|CPIAUCNS.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCNS)|Indexed public table · macro_extra|
|FYFSD.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=FYFSD)|Indexed public table · fiscal|
|FYGDP.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=FYGDP)|Indexed public table · fiscal|
|GDP.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDP)|Indexed public table · fiscal|
|INDPRO.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=INDPRO)|Indexed public table · long_activity|
|IORB.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=IORB)|Indexed public table · funding|
|MTSDS133FMS.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MTSDS133FMS)|Indexed public table · fiscal|
|MTSO133FMS.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MTSO133FMS)|Indexed public table · fiscal|
|MTSR133FMS.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MTSR133FMS)|Indexed public table · fiscal|
|SOFR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=SOFR)|Indexed public table · funding|
|SOFR90DAYAVG.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=SOFR90DAYAVG)|Indexed public table · funding|
|UNRATE.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE)|Indexed public table · long_activity|
|release_dates_363.txt|[Publisher](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=363)|Indexed public table · fiscal|
|release_dates_53.txt|[Publisher](https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=53)|Indexed public table · fiscal|

## Historical releases

|Series or file|Endpoint|Status and scope|
|---|---|---|
|INTGSTJPM193N.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=INTGSTJPM193N)|Indexed public table · boom_extra|
|IOER.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=IOER)|Indexed public table · funding|
|IR3TCD01JPM156N.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=IR3TCD01JPM156N)|Indexed public table · boom_extra|
|IR3TTS01CNM156N.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=IR3TTS01CNM156N)|Indexed public table · boom_extra|
|M09028USM474NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M09028USM474NNBR)|Indexed public table · boom_extra|
|M09042GBM155NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M09042GBM155NNBR)|Indexed public table · boom_extra|
|M11005USM293NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M11005USM293NNBR)|Indexed public table · history_us|
|M11016USM052NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M11016USM052NNBR)|Indexed public table · history_us|
|M1123ADEM324NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1123ADEM324NNBR)|Indexed public table · history_us|
|M1202AUSM510NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1202AUSM510NNBR)|Indexed public table · long_activity|
|M13001USM156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M13001USM156NNBR)|Indexed public table · history_us|
|M13002US35620M156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M13002US35620M156NNBR)|Indexed public table · history_us|
|M13007US35620M156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M13007US35620M156NNBR)|Indexed public table · macro_extra|
|M13016GB00LONM156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M13016GB00LONM156NNBR)|Indexed public table · history_us|
|M13019USM156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M13019USM156NNBR)|Indexed public table · history_us|
|M1319AUSM156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1319AUSM156NNBR)|Indexed public table · boom_extra|
|M1329AUSM193NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1329AUSM193NNBR)|Indexed public table · macro_extra|
|M1333AUSM156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1333AUSM156NNBR)|Indexed public table · macro_extra, boom_extra|
|M1341AGB40000M156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1341AGB40000M156NNBR)|Indexed public table · history_us|
|M1341BGB40000M156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1341BGB40000M156NNBR)|Indexed public table · history_us|
|M1341CGB40000M156NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1341CGB40000M156NNBR)|Indexed public table · history_us|
|M14002DEM368NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M14002DEM368NNBR)|Indexed public table · history_us|
|M1404AUSM306NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1404AUSM306NNBR)|Indexed public table · history_us|
|M14074USM027NNBR.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=M14074USM027NNBR)|Indexed public table · boom_extra|

## Credit

|Series or file|Endpoint|Status and scope|
|---|---|---|
|BAMLC0A0CM.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLC0A0CM)|Local only · Do not put the series in a public staging branch.|
|BAMLH0A0HYM2.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2)|Local only · Do not put the series in a public staging branch.|
|DBAA.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DBAA)|Local only · Do not put the series in a public staging branch.|
|DAAA.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DAAA)|Local only · Do not put the series in a public staging branch.|
|BAA.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAA)|Local only · Do not put the series in a public staging branch.|
|AAA.csv|[Publisher](https://fred.stlouisfed.org/graph/fredgraph.csv?id=AAA)|Local only · Do not put the series in a public staging branch.|

## Yield curves

|Series or file|Endpoint|Status and scope|
|---|---|---|
|DE2Y.csv|[Publisher](https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A610.000000WT0202.A?format=csv)|outside_allowlist · Bundesbank midday reference.|
|DE5Y.csv|[Publisher](https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A620.000000WT0505.A?format=csv)|outside_allowlist · Bundesbank midday reference.|
|DE10Y.csv|[Publisher](https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A630.000000WT1010.A?format=csv)|outside_allowlist · Bundesbank midday reference.|
|DE30Y.csv|[Publisher](https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A640.000000WT3030.A?format=csv)|outside_allowlist · Bundesbank midday reference.|
|glcnominalddata.zip|[Publisher](https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcnominalddata.zip)|HTTP 403 during initial collection · Official Bank of England daily history. Continuous zero-coupon yields.|
|latest-yield-curve-data.zip|[Publisher](https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/latest-yield-curve-data.zip)|Short rolling file · Supplies published recent zero-coupon nodes only.|
|UK10Y.csv|[Publisher](https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01%2FJan%2F1980&Dateto=31%2FDec%2F1994&SeriesCodes=IUDMNPY&CSVF=TN&UsingCodes=Y)|Archive windows · One staged file must cover the full series and retain the published DATE and IUDMNPY columns.|
|UK10Y.csv|[Publisher](https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01%2FJan%2F1995&Dateto=31%2FDec%2F2009&SeriesCodes=IUDMNPY&CSVF=TN&UsingCodes=Y)|Archive windows · One staged file must cover the full series and retain the published DATE and IUDMNPY columns.|
|UK10Y.csv|[Publisher](https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01%2FJan%2F2000&Dateto=14%2FDec%2F2026&SeriesCodes=IUDMNPY&CSVF=TN&UsingCodes=Y)|Archive windows · One staged file must cover the full series and retain the published DATE and IUDMNPY columns.|

## Archive research

|Series or file|Endpoint|Status and scope|
|---|---|---|
|nyse_indexes.csv|[Publisher](https://williamgoetzmann.com/new-york-stock-exchange/data/nyse_indexes.csv)|outside_allowlist · NYSE price appreciation, 1815–1925. Goetzmann, Ibbotson and Peng (2001), updated file. Broad share index including rail and financial stocks. Exclude the old 2015 vintage because of transcription errors. Published indexes bridge gaps. The 2021 version also bridges thin months. Check reuse terms, inspect quote counts and flag interpolated links before use.|
|GIP_NYSE_RAIL_M|[Publisher](https://som.yale.edu/centers/international-center-for-finance/data/historical-financial-research-data/new-york-exchange)|outside_allowlist · Canonical Yale ICF file listing. Seek unfilled quotations for consecutive months in common railroad stock. Keep gaps, exclude scrip and preferred shares. Disclosure of underlying security data not requested.|
|STKDATM.ZIP|[Publisher](https://www.billschwert.com/mstock.htm)|license_restricted · Author restricts onward sharing and requires permission for commercial use. No download or use.|
|WEBER_RAIL_Q|[Publisher](https://researchdatabase.minneapolisfed.org/concern/datasets/6969z0838?locale=en)|outside_window_frequency · Minneapolis Fed, Weber, Railroad Stock Prices 1834–1845. Quarterly, ends before the land grant.|
|NBER_RAIL_M|[Publisher](https://fred.stlouisfed.org/series/M11005USM293NNBR)|outside_window_quality · NBER flags the unreliable unweighted 1855–56 splice. Existing weighted history starts January 1857.|
|PV_RAIL_M|[Publisher](https://www.nber.org/system/files/working_papers/w11876/w11876.pdf)|http_403_reference_only · Pástor and Veronesi, NBER working paper 11876, section 5.2.2. Rail and nonrail matched indexes constructed from the Yale data, with up to three missing months interpolated. Before 1848 no month had more than five rail stocks with valid returns. No verified standalone public monthly file.|
|c0606.pdf|[Publisher](https://www.nber.org/system/files/chapters/c0606/c0606.pdf)|HTTP 403 · Research reference only.|
|h0103.pdf|[Publisher](https://www.nber.org/system/files/working_papers/h0103/h0103.pdf)|HTTP 403 · Research reference only.|
|w11876|[Publisher](https://www.nber.org/papers/w11876)|HTTP 403 · Research reference only.|
|w21856|[Publisher](https://www.nber.org/papers/w21856)|HTTP 403 · Research reference only.|
|Spot intraday list|[Publisher](https://api.figshare.com/v2/articles/21430539)|ProxyError · Archive manifest unavailable. Neither instruments nor hours verified.|
|USDKRW|[Publisher](https://datafeed.dukascopy.com/datafeed/USDKRW/2026/10/BID_candles_hour_1.bi5)|HTTP 429 · Hourly coverage probe. No alternative fixing replaces the NY close.|
|boe_uk_named.csv|[Publisher](https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01%2FJan%2F1990&Dateto=14%2FDec%2F2026&SeriesCodes=IUDSNPY%2CIUDSNZC%2CIUDMNZC&CSVF=TN&UsingCodes=Y)|HTTP 403 · Par and zero-coupon yields kept separate.|
|NBER|[Publisher](https://data.nber.org/databases/macrohistory/rectdata/11/m11005.dat)|outside_allowlist · Optional cross-check of published tables.|
|NBER|[Publisher](https://data.nber.org/databases/macrohistory/rectdata/13/m13019.dat)|outside_allowlist · Optional cross-check of published tables.|

## Investment gaps

|Series or file|Endpoint|Status and scope|
|---|---|---|
|US_1850_RATES|[Publisher](https://fred.stlouisfed.org/release?rid=264)|outside_window · Weekly US and state bond series begin after the land grant. No extrapolation.|
|US_1870S_BANKS|[Publisher](https://fred.stlouisfed.org/series/M14046US35620M156NNBR)|sparse · Four or five bank reports per year in the 1870s. Insufficient for continuous monthly paths.|
|NBER_RATES|[Publisher](https://www.nber.org/research/data/nber-macrohistory-xiii-interest-rates)|http_403 · Direct chapter inventory denied. No alternative request to this source.|
|NBER_BANKS|[Publisher](https://www.nber.org/research/data/nber-macrohistory-xiv-money-and-banking)|http_403 · Direct chapter inventory denied. No alternative request to this source.|
|CN_GOV_YIELDS|[Publisher](https://www.rba.gov.au/publications/rdp/2019/2019-11/rdp-2019-11-supplementary-information.zip)|publisher_withheld · RDP 2019-11 readme withholds government yields for copyright. Only public workbook inputs used.|
|USDCNY_PARITY_M|[Publisher](https://iftp.chinamoney.com.cn/english/bmkcpr/)|outside_allowlist · CFETS USD/CNY central parity. BIS period-end yuan is a separate reference rate.|
|CN10Y_PRE_M|[Publisher](https://indices.chinabond.com.cn/cbweb-czb-web/czb/bzcxsmDown)|outside_allowlist · MOF-China government yield curve. Historical monthly coverage unverified.|
|CN_TBILL_CHECK|[Publisher](https://fred.stlouisfed.org/data/IR3TTS01CNM156N.txt)|rejected · Matches the three-month interbank rate in all 317 common months within 0.01 bp. Cannot identify an independent sovereign series.|

## Desk gaps

|Series or file|Endpoint|Status and scope|
|---|---|---|
|DESK_SEASONALS|[Publisher](https://api.github.com/repos/mayank201181/Claudemacrotrades/git/trees/hybrid-data?recursive=1)|no eligible directional seasonality table found · Screened public eligible listing names and sampled summary fields only.|
|HYBRID_SEASONALS|[Publisher](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/6acd6c9f9dc092e0fa0da10dcde3b03e3c8c9ae7/hybrid.json)|no directional calendar conditioning · Pattern windows measure rolling months [1, 3]|
|IN_EQ_FLOW|[Publisher](https://www.nseindia.in/api/fiidiiTradeReact)|insufficient branch history · 1 historical rows, status ok as of 2026-12-14. Need dated foreign net cash purchases with publication receipts.|
|KR_EQ_FLOW|[Publisher](https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd?bld=dbms/MDC/MAIN/MDCMAIN00103_en)|insufficient branch history · 0 historical rows, status retained as of 2026-11-27. Need dated foreign net cash purchases with publication receipts.|
|TECHNICALS|[Publisher](https://api.github.com/repos/mayank201181/Claudemacrotrades/commits?sha=technicals-data&until=2026-12-14T23%3A53%3A42Z&per_page=3)|no public commit by cutoff · First reachable commit 2026-12-15T00:00:21Z. Parent count 0.|
|TW_EQ_FLOW|[Publisher](https://www.twse.com.tw/rwd/en/fund/BFI82U?response=json)|insufficient branch history · 1 historical rows, status ok as of 2026-12-14. Need dated foreign net cash purchases with publication receipts.|
|vintage_20160609|[Publisher](https://www.federalreserve.gov/releases/z1/z1-csv-20160617.zip)|archive 404 · Use revised values marked by vintage flag only where available|
|vintage_20230908|[Publisher](https://www.federalreserve.gov/releases/z1/20230908/z1_csv_files.zip)|no matching quarterly FU fields · Use revised rows only, marked in the ledger|

## Missing daily history

|Series or file|Endpoint|Status and scope|
|---|---|---|
|CHINEXT|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/399006.SZ?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 422 · HTTPError 422|
|CSI300|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/000300.SS?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · HTTPError 404|
|DJUSSW|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EDJUSSW?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 422 · HTTPError 422|
|GSO|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EGSO?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|HSTECH|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/HSTECH.HK?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 422 · HTTPError 404|
|IPSA|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIPSA?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 422|
|KOSPI200|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EKS200?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|MERVAL|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EMERV?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|PSEI|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/PSEI.PS?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · HTTPError 404|
|SET|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESET.BK?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SPCOMM|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-50?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SPDISCRET|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-25?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SPENERGY|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-10?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|SPFINANCE|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-40?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SPHEALTH|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-35?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SPINDUSTRIAL|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-20?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SPMATERIALS|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-15?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SPSTAPLES|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-30?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SPTECH|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-45?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SPUTIL|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-55?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|SSE50|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/000016.SS?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 422 · HTTPError 422|
|SX7E|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESX7E?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|TA125|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/TA125.TA?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|TASI|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ETASI.SR?interval=1d&period1=-2208988800&period2=1797292800)|No clean daily observations · Snapshot without daily history|
|WIG20|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EWIG20?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|CSI300|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/399300.SZ?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 422 · HTTPError 404|
|HSTECH|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EHSTECH?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|IPSA|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIPSA.SN?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 422|
|PSEI|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EPSEI?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|WIG20|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/WIG20.WA?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 422 · HTTPError 404|
|CSI300|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ECSI300?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|HSTECH|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/HSTECH.HI?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|IPSA|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/SPIPSA.SN?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 422 · HTTPError 422|
|WIG20|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/WIG20P.WA?interval=1d&period1=-2208988800&period2=1797292800)|HTTPError 404 · HTTPError 404|
|AETF|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/AETF.PS?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 404 · HTTPError 404|
|DJUSEN|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EDJUSEN?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|DJUSFN|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EDJUSFN?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|No clean daily observations · Less than 250 usable observations|
|DJUSTC|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EDJUSTC?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|DJUSUT|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EDJUSUT?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|FMETF|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/FMETF.PS?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 404 · HTTPError 404|
|IXC|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXC?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|IXE|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXE?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|IXI|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXI?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|No clean daily observations · Review price scale before using this instrument|
|IXM|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXM?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|IXR|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXR?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|IXRE|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXRE?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|IXT|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXT?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|IXU|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXU?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|IXV|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXV?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|IXY|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5EIXY?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|SPENERGYTR|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-10TR?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
|SPTECHTR|[Publisher](https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500-45TR?interval=1d&period1=-2208988800&period2=1797292800&events=splits)|HTTPError 422 · HTTPError 422|
