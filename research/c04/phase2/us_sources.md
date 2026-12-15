# Dow, long gold series and NBER Macrohistory

**16 histories.** Daily dates refer to closes. Annual and monthly dates label the first day of each period. Publication can be later. The price columns retain quoted levels in native units. The % flag indicates how to calculate a move. Rates are in basis points.

## The linked Dow

Williamson’s adjusted single Dow Jones Average covers 1885-05-02 through 1896-10-06. It includes railways. The archive first uses the industrial average on **1896-10-07**. This is the provider’s link date. The first industrial series ends on 1914-07-30. The next observation is 1914-12-12. Price returns exclude dividends. Historical Saturdays remain in session counts. Gaps exceeding seven calendar days run from 1914-07-30 to 1914-12-12, 1933-03-03 to 1933-03-15.

Use [Yahoo ^DJI](https://query1.finance.yahoo.com/v8/finance/chart/%5EDJI?period1=0&period2=1797292800&interval=1d) from 1992-01-02 onward. Across 7,028 shared closes the median absolute discrepancy relative to Yahoo is 0.00023 bp. The largest is 4.59% on 2002-09-25. Using the full Yahoo segment avoids carrying archive date errors into the overlap. The older observations retain the [archive’s adjustments](https://raw.githubusercontent.com/fja05680/dow-sp500-100-years/52a1ddd481fc947e511f709896d4f2b3fb49fb0e/DJA-orig.csv) without further rescaling. [MeasuringWorth methodology](https://www.measuringworth.com/datasets/DJA/DowSource.htm) gives the historical index changes.

## Gold

[London GBP](https://raw.githubusercontent.com/olddatasets/gold-spot-downloader/c55498585692993c99cbeaec16c78ef1a2033912/data/backfill/measuringworth_london_latest.csv) uses the sterling segment of a public MeasuringWorth archive. It includes long pegs and wartime quotes. The later dollar segment stays separate. The statutory British gold-content schedule is excluded because it measures a legal parity.

The [USD archive](https://raw.githubusercontent.com/datasets/gold-prices/fa0bfa2add4966067bf82499f24807c8bbb0d3d5/README.md) combines Timothy Green’s annual averages and the [World Bank Pink Sheet](https://www.worldbank.org/en/research/commodity-markets). Before 1960 the archive repeats each annual price twelve times. The monthly file here begins in 1960. The archive’s annual file skips that year, so its annual figure here is the arithmetic mean of the twelve published months. Other years use the archive’s annual series. Fixed prices can produce long runs of zero volatility.

| History | First | Last | Observations |
|---|---|---|---:|
| [USH_DOW_D](https://raw.githubusercontent.com/fja05680/dow-sp500-100-years/52a1ddd481fc947e511f709896d4f2b3fb49fb0e/DJA-orig.csv) | 1885-05-02 | 2026-12-14 | 38,633 |
| [USH_GOLD_GBP_A](https://raw.githubusercontent.com/olddatasets/gold-spot-downloader/c55498585692993c99cbeaec16c78ef1a2033912/data/backfill/measuringworth_london_latest.csv) | 1718-01-01 | 1949-01-01 | 232 |
| [USH_GOLD_USD_A](https://raw.githubusercontent.com/datasets/gold-prices/fa0bfa2add4966067bf82499f24807c8bbb0d3d5/data/annual.csv) | 1833-01-01 | 2025-01-01 | 193 |
| [USH_GOLD_USD_M](https://raw.githubusercontent.com/datasets/gold-prices/fa0bfa2add4966067bf82499f24807c8bbb0d3d5/data/monthly.csv) | 1960-01-01 | 2026-11-01 | 803 |

## NBER monthly securities, rates and exchange

Source links open St. Louis Fed tables. Each notes link gives the original NBER definition. The three consol segments overlap and remain distinct. The Bank of England workbook supplies the longer sterling–dollar series separately.

| Series | First | Last | N | Original units | Notes |
|---|---|---|---:|---|---|
| [USH_RAIL_SHARES_M](https://fred.stlouisfed.org/data/M11005USM293NNBR) | 1857-01 | 1937-01 | 957 | Dollars per Share | [m11005](https://fred.stlouisfed.org/series/M11005USM293NNBR) |
| [USH_RAIL_BONDS_M](https://fred.stlouisfed.org/data/M11016USM052NNBR) | 1857-01 | 1937-01 | 956 | Dollars | [m11016](https://fred.stlouisfed.org/series/M11016USM052NNBR) |
| [USH_DE_SHARES_M](https://fred.stlouisfed.org/data/M1123ADEM324NNBR) | 1870-01 | 1913-12 | 528 | Index 1913=100 | [m11023a](https://fred.stlouisfed.org/series/M1123ADEM324NNBR) |
| [USH_CALL_M](https://fred.stlouisfed.org/data/M13001USM156NNBR) | 1857-01 | 1970-11 | 1,366 | Percent | [m13001](https://fred.stlouisfed.org/series/M13001USM156NNBR) |
| [USH_CP_M](https://fred.stlouisfed.org/data/M13002US35620M156NNBR) | 1857-01 | 1971-12 | 1,380 | Percent | [m13002](https://fred.stlouisfed.org/series/M13002US35620M156NNBR) |
| [USH_GB_DISCOUNT_M](https://fred.stlouisfed.org/data/M13016GB00LONM156NNBR) | 1824-01 | 1939-11 | 1,391 | Percent | [m13016](https://fred.stlouisfed.org/series/M13016GB00LONM156NNBR) |
| [USH_RAIL_YIELD_M](https://fred.stlouisfed.org/data/M13019USM156NNBR) | 1857-01 | 1937-01 | 961 | Percent | [m13019](https://fred.stlouisfed.org/series/M13019USM156NNBR) |
| [USH_GB_CONSOLA_M](https://fred.stlouisfed.org/data/M1341AGB40000M156NNBR) | 1840-01 | 1852-12 | 156 | Percent | [m13041a](https://fred.stlouisfed.org/series/M1341AGB40000M156NNBR) |
| [USH_GB_CONSOLB_M](https://fred.stlouisfed.org/data/M1341BGB40000M156NNBR) | 1852-01 | 1888-12 | 444 | Percent | [m13041b](https://fred.stlouisfed.org/series/M1341BGB40000M156NNBR) |
| [USH_GB_CONSOLC_M](https://fred.stlouisfed.org/data/M1341CGB40000M156NNBR) | 1888-03 | 1938-12 | 606 | Percent | [m13041c](https://fred.stlouisfed.org/series/M1341CGB40000M156NNBR) |
| [USH_USDMARK_M](https://fred.stlouisfed.org/data/M14002DEM368NNBR) | 1887-03 | 1914-07 | 329 | Marks per 100 Dollars | [m14002](https://fred.stlouisfed.org/series/M14002DEM368NNBR) |
| [USH_USDFRANC_M](https://fred.stlouisfed.org/data/M1404AUSM306NNBR) | 1876-01 | 1914-07 | 461 | Francs per Dollar | [m14004a](https://fred.stlouisfed.org/series/M1404AUSM306NNBR) |

### Interpretation and exclusions

The source’s blanks remain gaps. Missing months cannot count as observed returns. The bond price is mechanically related to the yield. Counting the two as independent would double-count a single market.

- **RAIL_SHARES** NBER flags its early unweighted splice as unreliable. Keep the weighted segment. Excluded 1855-01 through 1856-12.
- **RAIL_BONDS** NBER inverts the yield. This is a derived price, with a suspected print error omitted. Excluded 1887-06.
- **DE_SHARES** Representative shares, then a broader weighted index.
- **CALL** Renewal rate then going rate. One suspected decimal shift omitted. Excluded 1963-02.
- **CP** Maturities change from prime short bills to four-to-six-month paper.
- **GB_DISCOUNT** First-class bills, then three-month bankers' bills or nearest available.
- **RAIL_YIELD** High-grade railroad yield adjusted for economic drift by the source.
- **GB_CONSOLA** Annual Register. Separate source segment.
- **GB_CONSOLB** Statistical Abstract for the United Kingdom. Separate source segment.
- **GB_CONSOLC** Coupon changes within this segment. Overlapping source segments remain separate.
- **USDMARK** Berlin sight-draft averages. Legacy mark quote per 100 USD.
- **USDFRANC** Bankers' francs per USD. Posted then actual rates. NBER's two interpolations omitted. Excluded 1882-01, 1884-01.

The suspect bond observation is below one fifth of both adjacent months, whose values differ by less than 2%. The suspect call rate is exactly ten times both neighbours. Neither value was corrected by hand. NBER identifies the unreliable share-price splice and the two interpolated Paris exchange quotes in its series notes.

## Reproduction

Run [history_us.py](../code/history_us.py) with --raw, --target and --cutoff. Add --fetch on the first download. Sources and digests are written to sources_us.csv beside coverage_us.csv in the private working directory. The Dow download depends on the cutoff. The two historical GitHub archives and the gold compilation are pinned.

The cloud session could not fetch NBER chapters directly (HTTP 403). The separate data.nber.org host was outside the network allowlist. Two direct FRED table requests returned HTTP 503. This build reads public FRED tables indexed by Exa. Their headings, complete date grids and original values were checked before exclusions.

On a clean machine the script requests FRED’s official CSV for each series. To replay privately, place the FRED CSV named by its series ID in the raw directory or staged/history. The reader also accepts the indexed public FRED table at index/{series ID}_0.txt or an equivalent NBER rectangular year–month–value file named for the indicator. A changed canonical SHA-256 stops the build for review. No NBER raw file was needed here.
