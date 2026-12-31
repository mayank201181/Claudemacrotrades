# External dates and closes

Fifty shared sessions were drawn without replacement from 2,202 dates on which all nine markets had both marks (2017-01-04 to 2026-12-29). Python Random(62031) drew from sorted dates before testing differences. [Individual differences](prices.csv) are panel minus external. Index differences are relative bp of external close. CMT differences are yield bp. One-day shifts compare the same panel mark with the preceding and following nonmissing external sessions.

A second pass uses every overlapping date for each market separately. The tolerance is 0.01 index point or 0.01 yield bp, with 1e-9 rounding slack. The two missing columns count panel-only and external-only dates between each pair’s common start and end. No date was filled. All difference summaries are absolute bp.

|Market|50 within tolerance|50 median|50 max|Prior median|Next median|Full overlap|Panel only|External only|Full outside tolerance|Full max|Max date¹|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
|N225|50|0.0000|0.0000|59.88|72.52|6608|2|4|3|14.7940|2006-12-27|
|SPX|32|0.0000|0.1955|40.89|60.73|2512|0|0|937|0.2202|2017-01-04|
|NDX|50|0.0000|0.0122|55.32|69.63|6788|1|2|540|244.2604|2001-09-26|
|KOSPI|50|0.0003|0.0005|76.06|60.55|2446|5|0|2|57.9354|2021-05-06|
|DAX|50|0.0002|0.0004|54.54|53.96|2537|0|0|1|16.7382|2022-02-16|
|US2Y|50|0.0000|0.0000|3.00|3.00|6750|0|0|0|0.0000|—|
|US5Y|50|0.0000|0.0000|4.00|4.00|6750|0|0|0|0.0000|—|
|US10Y|50|0.0000|0.0000|4.00|4.00|6750|0|0|0|0.0000|—|
|US30Y|50|0.0000|0.0000|4.00|4.00|5756|0|994|0|0.0000|—|

¹ First maximum when nonzero. FRED supplies index closes and H.15 Treasury yields. Yahoo quote closes use exchange-local dates (Seoul and Berlin). The A sources were Investing for these indices and Treasury for the yields. These are alternate distribution channels and may share the original fixing. This checks alignment and transcription only. It cannot verify release times, intraday ranges, execution, FX cuts, or omitted holidays outside joint coverage.

The 994 additional DGS30 dates run from 2002-02-19 through 2006-02-08. They are inside the [Treasury suspension](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?data=yield&page=7). Keeping that break is appropriate.

NDX differs from FRED by over 1 relative bp on 504 dates from 2000-04-14 through 2007-02-27, including 0 since 2019. As a follow-up, Yahoo has 504 of those dates. Within 0.1 bp it agrees with the panel on 494 and FRED on 4. No prices were substituted.

## Downloads

Fetched 2026-12-31. Reuse cached responses under work/prices to replicate exactly. Public histories can roll forward or revise. Each series link points to the data download. The fingerprint is SHA-256.

- N225 [NIKKEI225](https://fred.stlouisfed.org/graph/fredgraph.csv?id=NIKKEI225) `4dbf85ab20f512788880120b8296d74dee3c04bbf3e4aeb99016a9c69932f2d4`
- SPX [SP500](https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500) `6686c47da520991157b448878908571ee13990fa20b525d1da696994ec4521b4`
- NDX [NASDAQ100](https://fred.stlouisfed.org/graph/fredgraph.csv?id=NASDAQ100) `699f465f44e47e0a04b75fad3c6b36c5c7614e7bc7f23dc4f5e7991d4f78a552`
- KOSPI [KS11](https://query1.finance.yahoo.com/v8/finance/chart/%5EKS11?range=10y&interval=1d) `8ed3f0f53bd360aa26ceb79fd7a1eb5f1cf968c006a620dccca24067dc71803f`
- DAX [GDAXI](https://query1.finance.yahoo.com/v8/finance/chart/%5EGDAXI?range=10y&interval=1d) `477862b59fdccf28c4b98054bde28ca9ef670e1166baf4509867101e0c7abda7`
- US2Y [DGS2](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2) `6ff802f38f37431f585c36846a7d3ad958f4c089228ecb368fa1bdb45fed740c`
- US5Y [DGS5](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS5) `7c90f16b2300c38f8bd8a10f6bb8f5e297d8e3cda6bd62b9d0aad92a740cc97e`
- US10Y [DGS10](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10) `02b5ad9efccf4d4dee30896877eb5717284bd39573d1631a540d7020765322ae`
- US30Y [DGS30](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS30) `48da02ddc659fbd1f70647e825296ff083f41dd625ad4124f56d4f1933593cf3`
- NDX_yahoo [NDX](https://query1.finance.yahoo.com/v8/finance/chart/%5ENDX?period1=946684800&period2=1798675200&interval=1d) `208dc1c652b37b7d1da9c7edac30ccdc234c6d06d25a98097697aec8c65841ce`
