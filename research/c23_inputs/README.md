# Our dollar basket (input for C23)

`dollar_basket.csv`: daily, up = stronger dollar, own scale. It follows the published composition of Bloomberg's dollar index with public exchange rates. It is NOT that index.

- **Weights** (`dollar_basket_weights.csv`, %, each row valid from its date): June 2023 to June 2026 and 2017 to 2020 from Bloomberg's fact sheets and rebalance notices
  ([2026](https://assets.bbhub.io/professional/sites/27/Bloomberg-US-Dollar-Spot-Index-Fact-sheet.pdf), [2024](https://assets.bbhub.io/professional/sites/27/2024-Bloomberg-Dollar-Spot-Index-Rebalance-Announcement.pdf),
  [2020](https://data.bloomberglp.com/professional/sites/10/2020-Bloomberg-Dollar-Spot-Index-Rebalance1.pdf)); 2007 to 2016 read off the chart in the 2020 notice (for 2020 that
  reading is within 0.03 points of the printed weights).
- **Assumptions**: the 2020 weights hold until June 2022; the June 2022 weights were not found, so those of June 2023 are used from July 2022; before 2007 the 2007 weights.
- **Before 1999**: Deutschmark for the euro; a currency joins only once it floats (Australia Dec 1983, Mexico and Taiwan 1995, Korea Dec 1997), the rest scaled up. No yuan before 1999.
- **Rates**: Federal Reserve H.10, noon New York, to 18 Dec 2026; hourly Yahoo quotes at 16:00 New York after that. Onshore yuan stands in for offshore up to 18 Dec 2026.
- **Checks**: monthly changes against those Bloomberg printed for 2005 to June 2024: 234 months, correlation 0.994, typical gap 0.2 points (noon against 16:00).
  Side of the 50-day average, days with five closes on one side: same as DXY on 99% (since 1999) and as fund USDU on 97%.
