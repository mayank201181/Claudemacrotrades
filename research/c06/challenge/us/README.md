# US releases behind the intermediary

**25 of 45 displayed US rows with a blocked FRED input agreed against agency documents at the comparable precision.** A further row, business inventories, caught up between the two public editions. These are checks on the corresponding data and dates. The original mapped endpoint remains classified as `source_blocked`.

The [results](checks.csv) cover 32 distinct dashboard rows from [20 public agency documents](sources.csv). Several rows describe the same quantity with a different display date. Cross-checks of these rows are correlated. The other 13 lacked a direct like-for-like test.

| Decision | Rows | How to read it |
| --- | ---: | --- |
| Same period and value at the shown precision | 24 | Includes differences and annual growth rebuilt from current and prior-year observations, BLS household and establishment surveys, claims, trade, saving, sales and housing. First or last day of a month both identify that reference month. Weeks require the date. |
| Same after reannualising | 1 | The BEA prints annualised real GDP growth. Compounding four copies of the dashboard quarterly growth agrees to one decimal. |
| Later edition matched | 1 | The 15:30 UTC edition still showed September inventories. The 17:47 UTC edition agreed with Census October growth, released on the same day as the builds. This is an intraday refresh gap. |
| Different seasonal adjustment | 2 | Annual PPI and rent rounded to the same figure on unlike bases. Both are excluded from the match count. |
| Missing comparable denominator | 2 | The Census manufacturers’ table gives the prior October unadjusted. The dashboard needs adjusted orders. |
| Year unconfirmed | 1 | The Chicago Fed figure and week ending agree. The text omits the year. |
| Different vintages possible | 1 | October permit growth exceeded the preliminary Census growth by 0.1411 pp. The [schedule](https://www.census.gov/construction/bps/schedule.html) separates the 18 November preliminary release from the [25 November revision](https://www.census.gov/construction/bps/current.html). The revised workbook value could not be checked. This does not establish an error. |

## Reproduction

Run the shared snapshot and the second Countries replay described in [G4](../../g4/README.md). Pass the Exa public retrieval function to `fetchAll` in [fetch.mjs](fetch.mjs) and save each result outside Git at `C06_CACHE/agency/<key>.md`. Then run `python research/c06/challenge/us/check.py` from the audit checkout. The script uses the agency headers, reference months, sign and table units. The decimals column denotes the rounding of both inputs, so −2 on the trade balance means the nearest hundred million USD. The source manifest records the requested text limit, UTC cache-write time and SHA-256. Agency pages that roll to a later publication require a fresh comparison. An indexed release can corroborate a print without proving access from the scheduled job.
