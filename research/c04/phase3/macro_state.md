# Which months had a similar economy?

**2023-10 is the closest full-state comparison.** In the 5 matched months, SPX at +1 month was 4/5 up, median +0.94% (−6.94% to +8.92%). By +3 months it was 3/5 up, median +4.25% (−13.97% to +15.54%). For the Nasdaq 100 over three months the result was 3/5 up, median +6.26% (−17.01% to +18.93%).

**What does not fit** · Earnings YoY and CAPE account for 81% of the squared distance to 2023-10. The 10Y real yield and CAPE sit at percentiles 99.6 and 99.6 of the 263 complete comparison months. A close rank can still leave a large economic difference.

**Changing the comparison** · Omitting earnings and CAPE retains 5 of 5 dates. Comparing percentile gaps retains 3. Using first-edition activity, unemployment and prices puts 2018-09 first. The longer industrial-cycle comparison starts with 2000-12, and the longer inflation and valuation comparison starts with 2001-01.

[Market overlays](macro_paths.html) · [State variable overlays](macro_signatures.html) · [The two nearest states in economic units](macro_contrast.md) · [Selected months and backdrops](months.csv) · [Each mismatch](differences.csv) · [Every forward move](outcomes.csv) · [Distributions](distributions.csv) · [Search all months](search.csv.gz)

The cutoff is 14 December 2026, 23:53 UTC. The last point on the current line is either the latest traded close or the last available reference month. The live month is partial. Earlier matches are calendar month-ends, independent of season. The historical prices continue for six months.

![Full macro state and US stocks](charts/FULL-SPX.png)

## Same inputs, different outcomes

Each column measures the change from the close in the matched month. A trough includes the starting close. The final column shows the two largest contributors to the mismatch at that date.

|Month|Distance|SPX +1|+3|+6|6m trough|NDX +3|US 10Y +3|Largest gaps|
|---|---:|---:|---:|---:|---:|---:|---:|---|
|[2023-10](macro_paths.html#FULL-SPX)|0.696|+8.92%|+15.54%|+20.07%|+0.00%|+18.93%|−89.0 bp|Earnings YoY, CAPE|
|[2018-09](macro_paths.html#FULL-SPX)|0.749|−6.94%|−13.97%|−2.73%|−13.97%|−17.01%|−36.0 bp|US 10Y TIPS yield, CAPE|
|[2017-07](macro_paths.html#FULL-SPX)|1.080|+0.05%|+4.25%|+14.31%|+0.00%|+6.26%|+8.0 bp|DXY change, 6m, US 10Y TIPS yield|
|[2006-02](macro_paths.html#FULL-SPX)|1.115|+1.11%|−0.83%|+1.81%|−0.83%|−5.45%|+57.0 bp|Fed change, 6m, CAPE|
|[2004-08](macro_paths.html#FULL-SPX)|1.193|+0.94%|+6.30%|+9.00%|+0.00%|+14.82%|+23.0 bp|CAPE, Earnings YoY|

Across this set the largest three-month difference is between 2018-09 (−13.97%) and 2023-10 (+15.54%). The label on a match describes the policy and business cycle around it. Landmarks marked “later” are subsequent events, included only as retrospective context. It cannot establish what caused the move.

## What made the first month similar?

The reference column identifies the latest input. A percentile compares it with the eligible full-state months. The final column gives that field’s contribution to squared distance.

|Input|Reference|Now|Percentile|2023-10|Gap share|
|---|---|---:|---:|---:|---:|
|[Industrial output YoY](macro_signatures.html#FULL-ip)|2026-10-31|1.66%|47|−0.08%|3.3%|
|[US CLI change, 3m](macro_signatures.html#FULL-us_cli)|2026-10-01|0.14 pts|56|0.36 pts|0.8%|
|[G7 CLI change, 3m](macro_signatures.html#FULL-g7_cli)|2026-10-01|0.17 pts|60|0.19 pts|0.0%|
|[CPI-U NSA YoY](macro_signatures.html#FULL-cpi)|2026-11-30|3.68%|83|3.70%|0.0%|
|[Change in CPI YoY, 6m](macro_signatures.html#FULL-delta_cpi)|2026-11-30|−0.57 pp|28|−1.29 pp|4.4%|
|[Unemployment](macro_signatures.html#FULL-jobless)|2026-11-30|4.00%|19|3.70%|0.5%|
|[Fed target upper bound](macro_signatures.html#FULL-fed)|2026-12-10|4.25%|81|5.50%|6.4%|
|[Fed change, 6m](macro_signatures.html#FULL-delta_fed)|2026-12-10|0.50 pp|81|0.50 pp|0.0%|
|[US 10Y TIPS yield](macro_signatures.html#FULL-tips)|2026-12-11|2.79%|100|2.46%|0.9%|
|[US 10Y less 2Y](macro_signatures.html#FULL-slope)|2026-12-14|14.0 bp|18|−19.0 bp|0.8%|
|[AA financial CP less bill](macro_signatures.html#FULL-paper)|2026-12-11|12.0 bp|37|10.0 bp|0.6%|
|[Federal deficit / GDP](macro_signatures.html#FULL-fiscal)|2026-11-30|6.58%|69|6.28%|0.2%|
|[CAPE](macro_signatures.html#FULL-cape)|2026-11-30|38.37 x|100|29.80 x|38.7%|
|[Earnings YoY](macro_signatures.html#FULL-eps)|2026-09-30|25.62%|81|−4.46%|42.4%|
|[DXY change, 6m](macro_signatures.html#FULL-usd)|2026-12-14|6.18%|87|4.91%|0.6%|
|[WTI change, 6m](macro_signatures.html#FULL-oil)|2026-12-14|3.01%|48|6.85%|0.3%|

[CAPE](charts/state-FULL-cape.png) · [Earnings](charts/state-FULL-eps.png) · [Real rates](charts/state-FULL-tips.png) · [Fed direction](charts/state-FULL-delta_fed.png) · [Inflation](charts/state-FULL-cpi.png) · [Oil](charts/state-FULL-oil.png)

## Other markets on the same dates

Medians in local market units. The second number counts positive changes. A higher yield or wider spread counts as up. No replacement month is inserted when coverage is shorter.

|Market|+1 month|+3 months|+6 months|Range at +3|
|---|---:|---:|---:|---|
|[Nasdaq 100](macro_paths.html#FULL-NDX)|+1.98% · 4/5|+6.26% · 3/5|+10.40% · 3/5|−17.01% to +18.93%|
|[Philadelphia semis](macro_paths.html#FULL-SOX)|+2.69% · 3/5|+14.24% · 3/5|+17.85% · 4/5|−15.48% to +32.50%|
|[S&P 500 equal weight](macro_paths.html#FULL-SPXEW)|−1.14% · 1/3|+2.61% · 2/3|+12.09% · 2/3|−15.04% to +15.05%|
|[Russell 2000](macro_paths.html#FULL-RUT)|+4.56% · 3/5|+5.43% · 3/5|+10.51% · 3/5|−20.51% to +17.15%|
|[US banks](macro_paths.html#FULL-BKX)|−1.59% · 1/5|+2.19% · 4/5|+3.74% · 4/5|−18.19% to +29.53%|
|[Nikkei 225](macro_paths.html#FULL-N225)|−1.40% · 2/5|−1.65% · 2/5|+5.94% · 3/5|−17.02% to +17.59%|
|[Hang Seng](macro_paths.html#FULL-HSI)|−0.41% · 2/5|−0.38% · 2/5|+9.26% · 5/5|−9.51% to +9.41%|
|[Taiwan weighted](macro_paths.html#FULL-TAIEX)|+1.39% · 4/5|+3.51% · 4/5|+6.49% · 4/5|−11.62% to +11.80%|
|[KOSPI](macro_paths.html#FULL-KOSPI)|−0.87% · 2/5|+5.02% · 3/5|+6.82% · 3/5|−12.89% to +9.62%|
|[EM shares](macro_paths.html#FULL-EEM)|+2.35% · 4/5|+4.60% · 3/5|+11.69% · 4/5|−8.99% to +20.97%|
|[Euro Stoxx 50](macro_paths.html#FULL-SX5E)|−0.81% · 1/3|+6.51% · 2/3|+4.64% · 2/3|−12.14% to +14.46%|
|[DAX performance](macro_paths.html#FULL-DAX)|+2.85% · 3/5|+9.00% · 3/5|+8.84% · 4/5|−13.78% to +14.13%|
|[US Dollar Index](macro_paths.html#FULL-DXY)|−0.42% · 1/5|−3.18% · 2/5|−4.02% · 1/5|−8.01% to +1.82%|
|[USD/JPY](macro_paths.html#FULL-USDJPY)|−0.26% · 2/5|−3.12% · 1/5|−0.97% · 2/5|−5.59% to +3.07%|
|[AUD/USD](macro_paths.html#FULL-AUDUSD)|−0.69% · 2/5|+1.33% · 3/5|+2.15% · 4/5|−4.32% to +9.81%|
|[US 10Y](macro_paths.html#FULL-US10Y)|+1.0 bp · 3/5|+8.0 bp · 3/5|+19.0 bp · 3/5|−89.0 bp to +57.0 bp|
|[US 2s10s](macro_paths.html#FULL-US2Y10Y)|−17.0 bp · 2/5|−9.0 bp · 1/5|−16.0 bp · 1/5|−38.0 bp to +22.0 bp|
|[GZ corporate spread](macro_paths.html#FULL-GZ_SPREAD)|−2.9 bp · 2/5|−9.2 bp · 1/5|−23.2 bp · 2/5|−32.7 bp to +64.6 bp|
|[Excess bond premium](macro_paths.html#FULL-EBP)|−8.6 bp · 2/5|−6.5 bp · 1/5|−25.2 bp · 2/5|−29.5 bp to +52.4 bp|
|[AA CP less 3M bill](macro_paths.html#FULL-CP_BILL)|+8.0 bp · 4/4|+3.5 bp · 2/4|+2.0 bp · 2/4|−4.0 bp to +18.0 bp|
|[VIX](macro_paths.html#FULL-VIX)|−0.95 vol pts · 2/5|−0.08 vol pts · 2/5|−0.03 vol pts · 2/5|−3.79 vol pts to +13.30 vol pts|
|[WTI adjusted](macro_paths.html#FULL-WTI)|−6.23% · 2/5|+6.60% · 3/5|+4.34% · 4/5|−39.89% to +17.50%|
|[Gold front](macro_paths.html#FULL-GOLD_FUT)|+2.20% · 5/5|+7.28% · 5/5|+8.52% · 5/5|+0.03% to +14.41%|
|[Copper front](macro_paths.html#FULL-COPPER)|+6.61% · 4/5|+7.17% · 4/5|+17.10% · 5/5|−5.71% to +70.05%|

[Nasdaq](charts/FULL-NDX.png) · [Semiconductors](charts/FULL-SOX.png) · [Japan](charts/FULL-N225.png) · [Hong Kong](charts/FULL-HSI.png) · [10Y](charts/FULL-US10Y.png) · [Corporate spread](charts/FULL-GZ_SPREAD.png)

## How the dates change with the information set

All rows show price changes from the matched month in the named US stock series. The first date is the nearest, followed by the other four in distance order. Click a name for its dated chart. SPX uses the last close. SHILLER uses monthly averages.

|Comparison|First eligible state|Eligible|Ranked dates|Series|+1 median and up|+3|+6|
|---|---|---:|---|---|---:|---:|---:|
|[Full macro state](charts/FULL-SPX.png)|2003-01|263|2023-10, 2018-09, 2017-07, 2006-02, 2004-08|SPX|+0.94% · 4/5|+4.25% · 3/5|+9.00% · 4/5|
|[Same inputs, percentile gaps](charts/RANK-SPX.png)|2003-01|263|2023-10, 2022-10, 2018-09, 2025-03, 2006-02|SPX|+1.11% · 3/5|+5.28% · 3/5|+7.68% · 4/5|
|[Corporate spread and risk premium](charts/CORPORATE-SPX.png)|2003-01|263|2023-10, 2018-09, 2017-07, 2006-02, 2004-08|SPX|+0.94% · 4/5|+4.25% · 3/5|+9.00% · 4/5|
|[Without valuation or earnings](charts/EX_VAL-SPX.png)|2003-01|263|2023-10, 2018-09, 2004-08, 2006-02, 2017-07|SPX|+0.94% · 4/5|+4.25% · 3/5|+9.00% · 4/5|
|[First-edition activity and prices](charts/RELEASE-SPX.png)|2003-01|263|2018-09, 2004-08, 2006-10, 2005-10, 2024-04|SPX|+1.65% · 4/5|+6.05% · 4/5|+8.58% · 4/5|
|[Postwar cycle](charts/CYCLE-SPX.png)|1955-03|841|1957-10, 2019-04, 2017-12, 2024-07, 2001-03|SPX|+2.28% · 4/5|+1.56% · 4/5|+3.11% · 4/5|
|[Production, prices and finance](charts/INDUSTRY-SPX.png)|1925-01|1203|2000-12, 2024-04, 2018-10, 2025-04, 2003-10|SPX|+3.46% · 5/5|+7.65% · 3/5|+8.63% · 4/5|
|[Inflation and valuation](charts/LONG-SPX.png)|1881-02|1713|2001-01, 2025-01, 2018-10, 1999-11, 2017-08|SPX|+1.79% · 3/5|−1.62% · 1/5|+4.95% · 4/5|
|[Earnings yield and long rate](charts/YIELDS-SPX.png)|1871-04|1849|2001-03, 1998-12, 2023-11, 2025-02, 1993-11|SPX|+4.10% · 4/5|+4.65% · 4/5|+8.49% · 3/5|
|[Before the production series](charts/EARLY-SHILLER.png)|1881-02|451|1899-03, 1902-10, 1905-08, 1895-11, 1906-09|SHILLER|−2.99% · 2/5|−1.89% · 1/5|−4.14% · 1/5|
|[Industry before effective funds](charts/PRE_FEDFUNDS-SHILLER.png)|1925-01|356|1936-04, 1934-08, 1926-03, 1928-10, 1930-05|SHILLER|−2.79% · 1/5|+2.54% · 4/5|+12.79% · 3/5|

The 55 selections in these comparisons reduce to 37 distinct months. Adjacent months and reused episodes make even that count too large as a measure of independent evidence. The two oldest subsets deliberately explore earlier markets. Their distances use the full historical scales of their parent rows.

## Interpretation and construction

- Compare each month since 1871-01. A missing feature removes that month from the relevant comparison. The search table records every missing field, era exclusion and overlap. The shortest description uses only the long yield and earnings yield. Comparable full histories start much later.
- Standardize each historical-minus-current difference by its eligible interquartile range divided by 1.349. Use the population standard deviation if that range vanishes. Average squared gaps inside each economic block, average blocks equally, then take the square root. Fields, units, scales and weights appear in [the current state](state_now.csv). The percentile comparison uses empirical midranks between zero and one. Round 2s10s to nine decimal places in bp to preserve ties when subtracting yields. Distances across different inputs and metrics are not comparable.
- Rank ascending, favor the earlier month on a tie and keep endpoints at least 12 months apart. The matched month plus the six-month continuation must precede the first point of the current twelve-month path, including the last completed Shiller reference month. Apply an additional exclusion to older reporting calendars. Spacing limits repetition. The paths themselves can share observations.
- The partial month uses the most recent eligible close. For six-month market changes, compare with the last close on or before the same day six months earlier. Earlier month-ends compare with month-ends. Maturities, local holidays and the age of a release differ. The ordinary monthly path uses the last observed close, at least ten observations and at most seven days of staleness. H.15 daily quotes use observation dates. Their historical release times remain uncertain. The paper comparison allows five observations and ten days. The current partial month has no minimum count.
- US and G7 leading indicators use the first OECD edition in the C01 or equivalent release ledger. The first-edition label applies to activity, prices and labour only. The panel uses OECD production, prices and the unemployment gap. The main panel uses the latest revised production with two months of lag, unemployment with one, and BLS non-seasonally-adjusted CPI with the C01 release clock where available. A missing comparison base stays missing. For corrected CPI releases, recover the first reading from the C01 six-month change plus the original six-month base until the correction. Shiller supplies an older price index before the official sample.
- Policy is the effective Fed target or upper bound, and its six-month change. The long postwar panel uses monthly effective funds and 10Y less 3M bill with a full intervening month. TIPS are observed real yields. Older real-rate comparisons subtract trailing inflation from the nominal long yield. CAPE has a one-month lag. Earnings and earnings yield have three months. Historical earnings include interpolation. The fiscal balance uses the [Treasury release proxy and GDP rule](fiscal_sources.md).
- The short credit measure compares AA financial paper with bills. The industrial and postwar histories use the percentile of the historical paper premium versus the previous sixty months, at least 59 present, with a one-month lag. [Instrument changes](credit_segments.csv) can affect the rank. The [corporate comparison](charts/state-CORPORATE-ebp.png) adds a corporate spread and the excess bond premium within the credit block. These are monthly, revised staff estimates with a one-month lag, from the Board of Governors, [Favara, Gilchrist, Lewis and Zakrajšek](https://doi.org/10.17016/2380-7172.1836).
- The history before production is the inflation and valuation panel restricted to dates before 12-month industrial growth first enters. The pre-funds comparison similarly restricts the industry panel. Both apply the same scaling as the unrestricted comparison. Revised inputs, approximate lags and retrospective backdrop labels make these descriptive comparisons.
- Path moves are local percentages, yield or spread basis points, multiple turns or volatility points. No currency conversion. The SD columns divide each change by the sample standard deviation of the preceding twelve monthly changes at the match. A trough or high is relative to the anchor. Drawdown and run-up use ordered peak–trough pairs. A missing continuation removes only that market, preserving original rank.

The books contain 509 market overlays and 112 state overlays. Download each HTML and open locally. Each line shows its starting date and date of comparison. The chart map rank is a display slot. The label and the rank in the outcomes table keep the original state rank even if a market is missing. The state book charts changes in the inputs available to the reconstruction, which may differ from the dates they describe. Blank intervals mark absent measurements.

[Independent audit](checks.csv) · [Search scope](panels.csv) · [Market chart map](chart_map.csv) · [State chart map](signature_map.csv) · [Gaps by market](unavailable.csv) · [State gaps](signature_gaps.csv) · [Published inputs](release_sources.csv) · [Release coverage](release_coverage.csv) · [Additional credit and CPI data](macro_inputs.csv) · [Input receipts](macro_sources.csv) · [Long history sources](../phase2/history.md) · [Money market sources](../phase5/funding.md)
