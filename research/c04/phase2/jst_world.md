# Annual US comparisons against the JST archive

**[Open the offline chartbook](jst_world.html)** or use the phone charts below. Download the HTML to use its selector. Tap a dated line to isolate a history and choose **Zoom forward** for its continuation. The [match table](jst_world.csv) links every historical row to its chart key and PNG.

The dark line covers 2020–2025. It uses the last five complete US calendar-year moves. The first move ends in 2021. No partial 2026 figure enters. Year labels identify reference years. Each point is 12 months from the preceding point. The shaded path continues for three observed years after each historical match.

|US series|Last calendar year|Five years|Global book|US-only book|
|---|---:|---:|---|---|
|Equity total return|+15.31%|+98.58%|[Open](jst_world.html#jst_world_equity_global) · [PNG](jst_world_equity_global.png)|[Open](jst_world.html#jst_world_equity_us) · [PNG](jst_world_equity_us.png)|
|Long government yield|+8.33 bp|+339.75 bp|[Open](jst_world.html#jst_world_yield_global) · [PNG](jst_world_yield_global.png)|[Open](jst_world.html#jst_world_yield_us) · [PNG](jst_world_yield_us.png)|
|Long minus short yield|+101.42 bp|-43.92 bp|[Open](jst_world.html#jst_world_slope_global) · [PNG](jst_world_slope_global.png)|[Open](jst_world.html#jst_world_slope_us) · [PNG](jst_world_slope_us.png)|

## How the matches were chosen

- Each comparison ranks five annual changes by their root mean squared difference from the US sequence. The equity distance uses percentage points of annual nominal total return. The government yield and curve distances use basis points of annual change. Starting rate levels, currencies and inflation are unconstrained.
- Global includes the US. The US-only search ranks its own pool separately. The same US history may reappear. Within each page, take the four closest paths whose entire displayed spans share no calendar year, even across countries. Exact ties sort by earlier match year, then country code.
- All displayed years must be available and must precede the current US baseline year. Equity paths cannot cross an index restart. The search requires a complete three-year follow-up, so breaks and recent episodes reduce coverage. The distance uses only the five moves through the match.
- The equity chart divides each nominal total-return index by its match value and subtracts one, shown in percent. Rate charts subtract the match level. At +12, +24 and +36 months the numbers are cumulative historical changes from the match. There are no monthly data between adjacent annual dots.
- Horizons overlap across separate pages. Annual histories span different monetary systems, inflation rates, market structures and instruments. These comparisons measure resemblance only. They provide no tested forecast or probability.

## US source checks

- **Equities.** [Robert Shiller’s archived workbook](https://raw.githubusercontent.com/datasets/s-and-p-500/90342ecb7cca73d1379e16b746304c8b84d79c01/archive/shiller.xls) was published 2026-12-06T20:14:50+00:00. Divide December’s average nominal price plus its trailing annual dividend by the previous December’s average price, then subtract one. Compound these annual gross factors. This convention credits dividends annually and uses December averages instead of exchange closes.
- **A break in the US archive.** That convention matches 144 annual JST observations from 1872 to 2015. For 2016–2020, the 5 JST returns instead match the same formula using annual mean prices and dividends. Both reconciliations agree within 0.00001 percentage points. This is an empirical reconciliation. All US equity comparisons exclude the second convention, including in continuations. Other countries retain JST’s local nominal returns and national measurement conventions.
- **Yields and curve.** The [Federal Reserve H.15](https://www.federalreserve.gov/releases/h15/) comparator averages 12 monthly nominal Treasury 10-year yields, and subtracts the average effective federal funds rate for the slope. Over 1991–2020, the maximum absolute differences against US JST were 0.000333 bp for the long yield and 0.833 bp for the short rate. The JST long and short instruments vary in maturity and issuer.

## Reading the rows

Each row links to its chart. Distance is in percentage points for equities and basis points for rates. The final three columns use the move unit stated on each row.

|Chart|Rank|Country|Start – match|Through|Distance|Unit|+12m|+24m|+36m|
|---|---:|---|---|---:|---:|---|---:|---:|---:|
|[Equity · Global](jst_world_equity_global.png)|1|Sweden|2009–2014|2017|2.59|%|+10.19|+20.85|+33.95|
|[Equity · Global](jst_world_equity_global.png)|2|USA|1960–1965|1968|6.56|%|-8.21|+10.85|+27.45|
|[Equity · Global](jst_world_equity_global.png)|3|USA|1918–1923|1926|7.57|%|+25.26|+61.02|+83.24|
|[Equity · Global](jst_world_equity_global.png)|4|UK|1988–1993|1996|8.15|%|-5.95|+15.70|+33.99|
|[Equity · US only](jst_world_equity_us.png)|1|USA|1960–1965|1968|6.56|%|-8.21|+10.85|+27.45|
|[Equity · US only](jst_world_equity_us.png)|2|USA|1918–1923|1926|7.57|%|+25.26|+61.02|+83.24|
|[Equity · US only](jst_world_equity_us.png)|3|USA|1979–1984|1987|8.16|%|+30.82|+62.11|+62.90|
|[Equity · US only](jst_world_equity_us.png)|4|USA|1988–1993|1996|9.01|%|+0.52|+38.76|+71.17|
|[Yield · Global](jst_world_yield_global.png)|1|Ireland|1967–1972|1975|33.37|bp|+167.23|+563.74|+497.44|
|[Yield · Global](jst_world_yield_global.png)|2|Italy|1987–1992|1995|33.49|bp|-208.08|-274.75|-106.25|
|[Yield · Global](jst_world_yield_global.png)|3|Norway|1954–1959|1962|37.73|bp|-3.00|+3.00|+34.00|
|[Yield · Global](jst_world_yield_global.png)|4|Germany|1913–1918|1921|45.97|bp|+42.40|+0.80|-26.90|
|[Yield · US only](jst_world_yield_us.png)|1|USA|1971–1976|1979|51.87|bp|-19.17|+79.92|+183.17|
|[Yield · US only](jst_world_yield_us.png)|2|USA|1953–1958|1961|68.81|bp|+101.75|+80.08|+56.67|
|[Yield · US only](jst_world_yield_us.png)|3|USA|1915–1920|1923|73.18|bp|-71.42|-72.50|-99.50|
|[Yield · US only](jst_world_yield_us.png)|4|USA|1904–1909|1912|74.51|bp|+7.67|+11.00|+51.58|
|[Slope · Global](jst_world_slope_global.png)|1|Italy|1977–1982|1985|17.14|bp|-37.29|-54.54|-77.65|
|[Slope · Global](jst_world_slope_global.png)|2|Japan|1894–1899|1902|35.73|bp|-174.39|-111.10|+123.53|
|[Slope · Global](jst_world_slope_global.png)|3|France|1949–1954|1957|42.38|bp|+22.65|+40.00|-112.56|
|[Slope · Global](jst_world_slope_global.png)|4|Norway|1995–2000|2003|56.89|bp|-72.58|-49.33|+38.17|
|[Slope · US only](jst_world_slope_us.png)|1|USA|1986–1991|1994|60.03|bp|+132.17|+68.50|+70.17|
|[Slope · US only](jst_world_slope_us.png)|2|USA|2009–2014|2017|83.11|bp|-44.50|-99.92|-112.08|
|[Slope · US only](jst_world_slope_us.png)|3|USA|1966–1971|1974|88.22|bp|+28.08|-338.67|-444.25|
|[Slope · US only](jst_world_slope_us.png)|4|USA|1883–1888|1891|94.00|bp|-201.58|-319.50|-77.67|

## Attribution and terms

[JST Macrohistory Database R6](https://www.macrohistory.net/database/), adapted by C04 under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). **Noncommercial research only.** Source levels remain private. Changes include the filters in [JST sources and citations](jst_sources.md), separate US measurement checks, rebasing and ranking. The charts and derived JST comparisons retain the same noncommercial share-alike terms. Credit Jordà, Schularick and Taylor (2017), Jordà, Knoll, Kuvshinov, Schularick and Taylor (2019), and Jordà, Richter, Schularick and Taylor (2021).
