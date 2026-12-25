# US corporate credit

Only the two ICE series measure option-adjusted spreads. FRED limits each to 3 years as of April 2026. The longer Moody’s histories measure investment-grade yield gaps. No high-yield observations were inferred from them.

| ID | Measure | Frequency | First | Last | Observations |
|---|---|---|---|---|---:|
| `USIG` | ICE BofA US investment-grade OAS | Daily | 2023-12-15 | 2026-12-11 | 772 |
| `USHY` | ICE BofA US high-yield OAS | Daily | 2023-12-15 | 2026-12-11 | 773 |
| `BAA10Y` | Moody’s Baa less 10Y Treasury | Daily | 1986-01-02 | 2026-12-10 | 10,235 |
| `BAA20Y` | Moody’s Baa less 20Y Treasury | Daily | 1986-01-02 | 2026-12-10 | 8,546 |
| `BAA_AAA` | Moody’s Baa less Aaa | Daily | 1986-01-02 | 2026-12-10 | 10,271 |
| `BAA10Y_M` | Moody’s Baa less 10Y Treasury | Monthly | 1953-04-30 | 2026-11-30 | 884 |
| `BAA20Y_M` | Moody’s Baa less 20Y Treasury | Monthly | 1953-04-30 | 2026-11-30 | 803 |
| `BAA_AAA_M` | Moody’s Baa less Aaa | Monthly | 1919-01-31 | 2026-11-30 | 1,295 |

The cutoff was 2026-12-14T23:53:42+00:00. A positive change is widening, in basis points. The daily rows trail the final weekday because the public observations available at capture ended earlier. The counts exclude 11 month-end weekend accrual entries from each ICE series. Each weekday or month must have observations on both legs. There is no filling, resampling of daily quotes into monthly observations or splicing of providers.

## History and interpretation

- **ICE Data Indices via FRED.** See the Notes on [ICE BofA US Corporate Index Option-Adjusted Spread](https://fred.stlouisfed.org/data/BAMLC0A0CM) and [ICE BofA US High Yield Index Option-Adjusted Spread](https://fred.stlouisfed.org/data/BAMLH0A0HYM2). ICE uses constituent option-adjusted spreads against the spot Treasury curve and weights by market capitalisation. The effective mix of issuers, ratings and durations changes with index membership. A fixed issuer basket cannot be reconstructed from the published aggregates.
- **Moody’s via FRED.** See the Notes on [Moody's Seasoned Baa Corporate Bond Yield](https://fred.stlouisfed.org/series/DBAA) and [Moody's Seasoned Aaa Corporate Bond Yield](https://fred.stlouisfed.org/series/DAAA), and their monthly counterparts [BAA](https://fred.stlouisfed.org/series/BAA) and [AAA](https://fred.stlouisfed.org/series/AAA). Both grades are investment grade and refer to bonds with maturities of at least 20 years. The 20Y comparison is closer in tenor. Neither Treasury comparison matches duration, adjusts for options or controls for composition. Baa less Aaa adds differences in issuer mix across the two grades.
- **Treasury yields.** [Federal Reserve H.15](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip) supplies constant maturities. The 10Y series follows the definitions of [BAA10Y](https://fred.stlouisfed.org/series/BAA10Y) and [BAA10YM](https://fred.stlouisfed.org/series/BAA10YM). The daily 20Y pair stops after 1986-12-31 and resumes 1993-10-01. The monthly pair also preserves the gap. The Board [discontinued its publication of Moody’s rates](https://www.federalreserve.gov/Releases/h15/h15_technical_qa.htm) on October 11, 2016. All 18,567 overlapping observations in the four independent H.15 and FRED downloads agree.
- **Separate HY sources.** The Board’s [Financial Stability Monitoring, Figure 2](https://www.federalreserve.gov/econresdata/notes/feds-notes/2014/financial-stability-monitoring-accessible-20140804.html) provides fitted near- and far-forward high-yield spreads through 2014-03-31. It names third-party bond data in the source note. The [Board’s disclaimer](https://www.federalreserve.gov/disclaimer.htm) distinguishes third-party content. These forward spreads cannot extend the current ICE OAS series. No distinct open-licence, current US high-yield OAS history was verified.

## Licensing and local refresh

The full and wide scans write a [local credit book](code/local_credit.py) outside the checkout. Open the private work folder’s `local_credit/overlays.html` to inspect the spread itself in daily volatility units or bp with the dated continuations. These charts use exactly the same selected dates as the public SPX comparisons. The local ledger includes the eligible window and method for each display. The private book is excluded from the public manifest and must stay local.

The ICE Notes limit end-of-day values, returns and index statistics to internal use without prior written approval. The Moody’s Notes also restrict redistribution. Keep source files, derived levels and price paths private. These links identify the providers’ terms.

[The builder](code/credit_source.py) accepts a private raw directory, target directory and UTC cutoff. Use `--fetch` for a new snapshot. Its normal inputs are the Board archive and unmodified [FRED graph downloads](https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLC0A0CM) with the series ID after `id=`. If local publisher CSVs are available, point `C04_STAGED_HISTORY` to a private directory with names `BAMLC0A0CM.csv`, `BAMLH0A0HYM2.csv`, `DBAA.csv`, `DAAA.csv`, `BAA.csv` and `AAA.csv`. The code requires a matching series header and dates.

At capture the FRED CSV service returned HTTP 503. Publicly indexed FRED table text supplied the observations. For this optional local input, each file in the raw directory’s `index/` is named `<series>_<offset>.txt` with the FRED table URL, a first page at offset zero and overlapping continuations. The parser checks the published date range, every weekday or month, units and repeated rows. A missing source remains unavailable or, for Moody’s only, falls back to the separately identified historical H.15 release. The working ledger `sources_credit.csv` retains URLs, retrieval details and SHA-256 digests. [The audit](code/credit_verify.py) verifies replay with networking disabled.

Monthly observations use their reference month end. The time fields are descriptive. The date convention is 17:00 New York. Only the latest observation in each indexed FRED series carries its published last-update time. Other release times are approximated at 17:00 on the next weekday, or the same day for daily US Treasuries. For a pair the later timestamp applies. This convention cannot establish historical real-time availability.
