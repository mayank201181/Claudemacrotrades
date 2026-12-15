# What followed earlier investment booms?

**Dating the cycle matters.** With the published milestones, local market outcomes over the next year were 4 of 7 higher, median +0.41%. Using the month whose prior price path looked most like SPX gives 4 of 7 higher, median +5.17%. The sign changes in 2 of 7 comparisons. The nearest paths run from 24 months before to 56 months after the published markers.

**Two different warnings.** The telecom comparison was weak from both 2000-03 and 2000-10. The corresponding Nasdaq 100 changes over a year were −64.23% and −58.42%. In Japan the price match was 24 months before the Nikkei high. The year from the price match returned +39.86%, versus −38.72% from the high. Only the operating and financing comparisons address how far investment has progressed.

[Spending and financing overlays](capex_charts.md) · [Comparison of spending stages](capex_comparison.md) · [Current company cash flows](ai_spend.md) · [Historical evidence](history_notes.md) · [Policy and political time](event_time.md)

[Monthly market book](boom_paths.html) · [Daily market book](boom_sessions.html) · [Closest month within each boom](boom_stage.html) · [All source markers](boom_anchors.csv)

As of 14 December 2026, 23:53 UTC. There are 8 distinct business stories and 7 main equity windows. GM and RCA share a Dow comparison. The US rail period uses a sector index. Telecoms use the Nasdaq 100. Shale uses an exploration and production fund. The others use broad local stock markets. These are deliberately selected cases, including several peaks known only in hindsight. A simple count puts very different risks in the same column.

## The price match versus the milestone

The price match uses SPX today as the common reference. Each linked chart shows both historical dates against that reference. Negative offsets put the price match earlier in the cycle. Moves are in local currency.

|Historical comparison|Marker|Closest month|Offset|Eligible months|+1 month from closest|+12 from closest|+12 from marker|
|---|---|---|---:|---:|---:|---:|---:|
|[Britain · rail](boom_charts/stage_UK_RAIL.png)|1845-08|1847-02|+18|120|−2.59%|−13.50%|+0.41%|
|[US · rail](boom_charts/stage_US_RAIL.png)|1871-12|1871-11|-1|264|+1.97%|+5.17%|+5.90%|
|[US · power and autos](boom_charts/stage_US_POWER_AUTO.png)|1928-03|1926-05|-22|120|+6.70%|+20.59%|+44.76%|
|[Japan · property](boom_charts/stage_JP_PROPERTY.png)|1989-12|1987-12|-24|60|+9.99%|+39.86%|−38.72%|
|[US · telecoms](boom_charts/stage_US_TELECOM.png)|2000-03|2000-10|+7|96|−23.63%|−58.42%|−64.23%|
|[China · infrastructure](boom_charts/stage_CN_INFRA.png)|2008-11|2013-07|+56|60|+5.25%|+10.42%|+70.77%|
|[US · shale](boom_charts/stage_US_SHALE.png)|2014-11|2014-09|-2|72|−11.56%|−52.29%|−27.31%|

![Different stages of the same boom](boom_charts/stage_JP_PROPERTY.png)

For each dated cycle, compare the SPX path over the last twelve monthly changes with every eligible twelve-month equity path inside its historical span. Rebase at the match and divide each path by the sample standard deviation of its own twelve monthly percentage changes. Minimize the root mean square gap across the thirteen points. Require complete data for the following 36 months and use the earlier date to break an exact tie. Daily inputs use an actual close in the partial current month. That final stub differs from a full calendar month.

The [search file](boom_stage_search.csv) includes all requested months. [The chosen months](boom_stage.csv) give the span and the distances. The programme announcement in China predates the build-out window. The [other markets](boom_stage_outcomes.csv) inherit the equity match unchanged. A gap in a security’s earlier history shortens its comparison or removes that market.

## At the documented milestones

|Cycle|Market|Close or reference|+1 month|+3|+6|+12|+24|+36|Worst level vs start, 12m|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
|[Britain · rail](#UK_RAIL)|[British shares](boom_charts/UK_RAIL.png)|1845-08-31|−0.33%|−8.55%|−2.36%|+0.41%|−9.20%|−20.60%|−8.55%|
|[US · rail](#US_RAIL)|[US rail shares](boom_charts/US_RAIL.png)|1871-12-31|+2.20%|+6.02%|+7.68%|+5.90%|−7.49%|−5.51%|+0.00%|
|[US · power and autos](#US_POWER_AUTO)|[Dow incl. predecessor](boom_charts/US_POWER_AUTO.png)|1928-03-31|−0.81%|−1.31%|+12.22%|+44.76%|+34.10%|−19.21%|−1.31%|
|[US · radio](#US_RADIO)|[Dow incl. predecessor](boom_charts/US_RADIO.png)|1928-03-31|−0.81%|−1.31%|+12.22%|+44.76%|+34.10%|−19.21%|−1.31%|
|[Japan · property](#JP_PROPERTY)|[Nikkei 225](boom_charts/JP_PROPERTY.png)|1989-12-29|−4.44%|−22.96%|−17.92%|−38.72%|−40.94%|−56.51%|−46.08%|
|[US · telecoms](#US_TELECOM)|[Nasdaq 100](boom_charts/US_TELECOM.png)|2000-03-31|−14.20%|−14.42%|−18.81%|−64.23%|−66.97%|−76.84%|−64.23%|
|[China · infrastructure](#CN_INFRA)|[Shanghai Composite](boom_charts/CN_INFRA.png)|2008-11-28|−2.69%|+11.31%|+40.71%|+70.77%|+50.72%|+24.70%|−2.69%|
|[US · shale](#US_SHALE)|[US oil producers](boom_charts/US_SHALE.png)|2014-11-28|−6.30%|−0.53%|−3.03%|−27.31%|−17.91%|−30.07%|−35.71%|

[Earlier booms against current SPX](boom_charts/cross-1.png) · [Later booms against current SPX](boom_charts/cross-2.png) · [All marker outcomes](boom_outcomes.csv)

## The first weeks

For a day-specific announcement or high, use the first close strictly after the named date. An event without a time can occur after that market has closed. A month, quarter or year marker uses the final close in the period. The monthly table above instead uses the end or average of the milestone month, so it can capture a different starting level. Gaps in the daily history are never filled with monthly estimates.

|Cycle|Market|Matched close|+5 sessions|+10|+20|+30|+60|Trough through +60|
|---|---|---|---:|---:|---:|---:|---:|---:|
|US · power and autos|[DOW](boom_sessions.html#US_POWER_AUTO-DOW-d1)|1928-03-06|+1.91%|+2.27%|+5.64%|+6.33%|+6.13%|−1.02%|
|US · power and autos|[SPX](boom_sessions.html#US_POWER_AUTO-SPX-d1)|1928-03-06|+1.41%|+4.47%|+7.64%|+10.47%|+13.19%|−0.51%|
|Japan · property|[N225](boom_sessions.html#JP_PROPERTY-N225-d1)|1990-01-04|−1.40%|−4.85%|−2.75%|−3.85%|−25.71%|−27.67%|
|Japan · property|[SPX](boom_sessions.html#JP_PROPERTY-SPX-d1)|1990-01-02|−2.80%|−5.27%|−10.21%|−7.97%|−4.92%|−10.21%|
|US · telecoms|[NDX](boom_sessions.html#US_TELECOM-NDX-d1)|2000-03-31|−2.42%|−27.06%|−12.92%|−20.14%|−15.89%|−31.25%|
|US · telecoms|[SPX](boom_sessions.html#US_TELECOM-SPX-d1)|2000-03-31|+1.19%|−9.48%|−2.02%|−3.08%|−3.21%|−9.48%|
|China · infrastructure|[SHCOMP](boom_sessions.html#CN_INFRA-SHCOMP-d1)|2008-11-10|+8.30%|+1.19%|+11.52%|+6.02%|+20.59%|−2.88%|
|China · infrastructure|[SPX](boom_sessions.html#CN_INFRA-SPX-d1)|2008-11-10|−7.45%|−7.33%|−3.32%|−6.10%|−5.51%|−18.14%|
|US · shale|[XOP](boom_sessions.html#US_SHALE-XOP-d1)|2014-11-28|−5.78%|−14.00%|−4.80%|−16.09%|+0.90%|−16.70%|
|US · shale|[SPX](boom_sessions.html#US_SHALE-SPX-d1)|2014-11-28|+0.38%|−3.15%|+1.11%|−2.15%|+2.09%|−4.59%|

A local market and SPX on the same event can move in opposite directions. Do not transfer a sector outcome to the broad US index. [All daily continuations](boom_daily.csv).

## Equities, credit, rates and currencies

Rows show changes from the main marker. Each link opens the first page for that market. Use Next when more than five markers are available. The final column identifies the series used for the current comparison.

<a id="US_TELECOM"></a>

### US telecoms and dotcom

**1999–2000 incumbent network expansion.** Both moved from spending a little over three fifths of operating cash flow to about nine tenths. Amazon alone spent more than it generated, at 127.9% of operating cash flow. SBC’s capex rose 27.4% as operating cash fell 13.7%. The buyers’ capex and operating cash both rose (+86.6% and +26.1%).

[2000-03 · Nasdaq telecom index boom endpoint](https://www.richmondfed.org/~/media/richmondfedorg/publications/research/economic_quarterly/2003/fall/pdf/wolman.pdf). The nearest price month was [2000-10](boom_charts/stage_US_TELECOM.png). [Equity chart with the other markers](boom_charts/US_TELECOM.png).

|Historical series|Measure|+1 month|+3|+6|+12|+36|Present comparator|
|---|---|---:|---:|---:|---:|---:|---|
|[Nasdaq 100](boom_paths.html#US_TELECOM-NDX-1)|Equity|−14.20%|−14.42%|−18.81%|−64.23%|−76.84%|Nasdaq 100|
|[S&P 500](boom_paths.html#US_TELECOM-SPX-1)|US stocks|−3.08%|−2.93%|−4.14%|−22.57%|−43.40%|S&P 500|
|[Philadelphia semis](boom_paths.html#US_TELECOM-SOX-1)|Semis|−0.87%|−3.50%|−27.95%|−53.88%|−74.93%|Philadelphia semis|
|[US banks](boom_paths.html#US_TELECOM-BKX-1)|Banks|−4.39%|−7.89%|+11.61%|+7.91%|−11.06%|US banks|
|[GZ corporate spread](boom_paths.html#US_TELECOM-GZ_SPREAD-1)|Credit|+16.0 bp|+34.0 bp|+72.7 bp|+77.7 bp|+73.4 bp|GZ corporate spread|
|[Excess bond premium](boom_paths.html#US_TELECOM-EBP-1)|Risk premium|+15.9 bp|+38.8 bp|+72.6 bp|+70.3 bp|−26.5 bp|Excess bond premium|
|[Paper less short US government](boom_paths.html#US_TELECOM-CP_GOV-1)|Funding|+15.0 bp|+56.0 bp|+13.0 bp|+5.0 bp|−26.0 bp|Paper less short US government|
|[US 10Y](boom_paths.html#US_TELECOM-US10Y-1)|Rates|+20.0 bp|+0.0 bp|−23.0 bp|−110.0 bp|−220.0 bp|US 10Y|
|[US 2s10s](boom_paths.html#US_TELECOM-US2Y10Y-1)|Curve|+2.0 bp|+12.0 bp|+29.0 bp|+122.0 bp|+279.0 bp|US 2s10s|
|[US Dollar Index](boom_paths.html#US_TELECOM-DXY-1)|FX|+4.46%|+1.33%|+7.41%|+11.31%|−6.05%|US Dollar Index|
|[VIX](boom_paths.html#US_TELECOM-VIX-1)|Implied vol|+2.09 vol pts|−4.57 vol pts|−3.54 vol pts|+4.53 vol pts|+5.04 vol pts|VIX|
|[Shiller CAPE](boom_paths.html#US_TELECOM-CAPE-1)|Valuation|+0.31 turns|−0.44 turns|−1.32 turns|−10.89 turns|−21.91 turns|Shiller CAPE|
|[US index earnings](boom_paths.html#US_TELECOM-EARN-1)|Earnings|+0.63%|+1.90%|+5.40%|−10.81%|−40.49%|US index earnings|

<a id="US_SHALE"></a>

### US shale

**2013–14 investment near the limits of operating cash.** EOG and the four buyers each used over nine tenths of operating cash on investment. The buyers still had USD 61.5bn left. EOG was exposed to a common oil price and well depletion. Its 2015 ratio hit 139.44% even as dollar additions fell. The current buyers have rising cash generation in aggregate and several sources of operating income.

[2014-11-27 · OPEC leaves output target unchanged](https://www.opec.org/pr-detail/84-27-nov-2014.html). The nearest price month was [2014-09](boom_charts/stage_US_SHALE.png). [Equity chart with the other markers](boom_charts/US_SHALE.png).

|Historical series|Measure|+1 month|+3|+6|+12|+36|Present comparator|
|---|---|---:|---:|---:|---:|---:|---|
|[US oil producers](boom_paths.html#US_SHALE-XOP-1)|Equity|−6.30%|−0.53%|−3.03%|−27.31%|−30.07%|US oil producers|
|[S&P 500](boom_paths.html#US_SHALE-SPX-1)|US stocks|−0.42%|+1.79%|+1.93%|+0.62%|+28.05%|S&P 500|
|[US energy](boom_paths.html#US_SHALE-XLE-1)|Energy|−0.83%|−1.00%|−1.79%|−14.78%|−13.43%|US energy|
|[WTI adjusted](boom_paths.html#US_SHALE-WTI-1)|Oil|−20.33%|−26.40%|−15.60%|−46.73%|−52.28%|WTI adjusted|
|[Brent front](boom_paths.html#US_SHALE-BRENT-1)|Brent|−18.28%|−10.79%|−6.54%|−36.41%|−9.38%|Brent front|
|[GZ corporate spread](boom_paths.html#US_SHALE-GZ_SPREAD-1)|Credit|+9.2 bp|−7.4 bp|+1.3 bp|+42.3 bp|−63.5 bp|GZ corporate spread|
|[Excess bond premium](boom_paths.html#US_SHALE-EBP-1)|Risk premium|+2.0 bp|−35.9 bp|−1.1 bp|+45.1 bp|−18.7 bp|Excess bond premium|
|[Paper less short US government](boom_paths.html#US_SHALE-CP_GOV-1)|Funding|+1.0 bp|+2.0 bp|+2.0 bp|+7.0 bp|−2.0 bp|Paper less short US government|
|[US HY fund price](boom_paths.html#US_SHALE-HYG-1)|HY price|−1.68%|+0.81%|−0.24%|−8.87%|−3.68%|US HY fund price|
|[US IG fund price](boom_paths.html#US_SHALE-LQD-1)|IG price|−0.57%|+1.42%|−1.52%|−3.48%|+0.48%|US IG fund price|
|[US 10Y](boom_paths.html#US_SHALE-US10Y-1)|Rates|−1.0 bp|−18.0 bp|−6.0 bp|+3.0 bp|+24.0 bp|US 10Y|
|[US 2s10s](boom_paths.html#US_SHALE-US2Y10Y-1)|Curve|−21.0 bp|−34.0 bp|−20.0 bp|−44.0 bp|−107.0 bp|US 2s10s|
|[US Dollar Index](boom_paths.html#US_SHALE-DXY-1)|FX|+2.16%|+7.80%|+9.68%|+13.37%|+5.26%|US Dollar Index|
|[Shiller CAPE](boom_paths.html#US_SHALE-CAPE-1)|Valuation|+0.19 turns|+0.39 turns|+0.20 turns|−0.38 turns|+4.69 turns|Shiller CAPE|
|[US index earnings](boom_paths.html#US_SHALE-EARN-1)|Earnings|−1.18%|−3.15%|−6.93%|−15.09%|+5.24%|US index earnings|

<a id="UK_RAIL"></a>

### British railways

**1845–47 commitments turning into cash demands.** Large commitments preceded cash payments. The buyers disclose USD 1,015.8bn of uncommenced lease payments. Rail investors owed calls on partly paid shares. Buyers today sign multi-year leases, some conditional. The obligation falls on a different party.

[1845-08-08 · British rail price high](https://mpra.ub.uni-muenchen.de/21821/1/MPRA_paper_21821.pdf). The nearest price month was [1847-02](boom_charts/stage_UK_RAIL.png). [Equity chart with the other markers](boom_charts/UK_RAIL.png).

|Historical series|Measure|+1 month|+3|+6|+12|+36|Present comparator|
|---|---|---:|---:|---:|---:|---:|---|
|[British shares](boom_paths.html#UK_RAIL-BOE_SHARES_M-1)|Equity|−0.33%|−8.55%|−2.36%|+0.41%|−20.60%|FTSE 100|
|[Bill less Bank Rate](boom_paths.html#UK_RAIL-UK_DISC_BANK_M-1)|Funding|−25.0 bp|−41.7 bp|+100.0 bp|−16.9 bp|−100.0 bp|Paper less short US government|
|[Consol yield](boom_paths.html#UK_RAIL-BOE_CONSOL_M-1)|Rates|+2.7 bp|+17.2 bp|+7.9 bp|+8.8 bp|+42.8 bp|UK 10Y|
|[Bank Rate](boom_paths.html#UK_RAIL-BOE_BANK_M-1)|Policy|+0.0 bp|+100.0 bp|+100.0 bp|+50.0 bp|+100.0 bp|Bank Rate|
|[GBP/USD](boom_paths.html#UK_RAIL-GBPUSD_M-1)|FX|−0.72%|−0.60%|−1.04%|−1.70%|−0.45%|GBP/USD|

Historical British shares vs FTSE 100. No isolated railway portfolio here. Prime bill discount less Bank Rate vs US financial paper less bills. Different currencies and benchmarks. Consols vs 10Y gilt. Duration and tax treatment differ. Month-end Bank Rate and predecessor settings.

<a id="US_POWER_AUTO"></a>

### US electrification and autos

**1928–30 network expansion alongside widespread adoption.** Large infrastructure budgets coexisted with very different results at users and suppliers. Today buyer operating profit grew 20.5% and supplier NVIDIA’s grew 117.1%, with different fiscal ends. Electric motors already supplied 78.42% of US factory drive capacity in 1929. The buyer filings give no equivalent measure of AI adoption or use.

[1928-03-05 · Start of GM acceleration week](https://www.rose-hulman.edu/%7Ebremmer/EMGT/paper/white.pdf). The nearest price month was [1926-05](boom_charts/stage_US_POWER_AUTO.png). [Equity chart with the other markers](boom_charts/US_POWER_AUTO.png).

|Historical series|Measure|+1 month|+3|+6|+12|+36|Present comparator|
|---|---|---:|---:|---:|---:|---:|---|
|[Dow incl. predecessor](boom_paths.html#US_POWER_AUTO-DOW-1)|Equity|−0.81%|−1.31%|+12.22%|+44.76%|−19.21%|Dow incl. predecessor|
|[US equity composite](boom_paths.html#US_POWER_AUTO-SHILLER-1)|US average|+6.30%|+4.22%|+16.00%|+39.34%|−3.95%|US equity composite|
|[S&P 500](boom_paths.html#US_POWER_AUTO-SPX-1)|US stocks|+2.44%|−0.73%|+9.65%|+32.42%|−13.43%|S&P 500|
|[Rail credit gap](boom_paths.html#US_POWER_AUTO-US_RAIL_GOV_M-1)|Credit|−1.0 bp|+4.0 bp|−6.0 bp|−18.0 bp|+1.0 bp|GZ corporate spread|
|[Adjusted rail gap](boom_paths.html#US_POWER_AUTO-RAIL_GOV-1)|Credit check|−0.8 bp|+4.7 bp|−4.3 bp|−18.8 bp|−8.7 bp|GZ corporate spread|
|[Paper less short US government](boom_paths.html#US_POWER_AUTO-CP_GOV-1)|Funding|−23.0 bp|−12.0 bp|+10.0 bp|+17.0 bp|+23.0 bp|Paper less short US government|
|[US long Treasuries](boom_paths.html#US_POWER_AUTO-US_LONG_M-1)|Rates|+3.0 bp|+12.0 bp|+29.0 bp|+57.0 bp|+10.0 bp|US 10Y|
|[Call money](boom_paths.html#US_POWER_AUTO-USH_CALL_M-1)|Money market|+61.0 bp|+185.0 bp|+279.0 bp|+463.0 bp|−292.0 bp|Effective funds|
|[USD in sterling](boom_paths.html#US_POWER_AUTO-USDGBP_M-1)|FX|−0.04%|+0.00%|+0.60%|+0.56%|+0.45%|USD in sterling|
|[Shiller CAPE](boom_paths.html#US_POWER_AUTO-CAPE-1)|Valuation|+1.31 turns|+0.97 turns|+3.06 turns|+7.73 turns|−1.36 turns|Shiller CAPE|
|[US index earnings](boom_paths.html#US_POWER_AUTO-EARN-1)|Earnings|+1.95%|+5.78%|+11.47%|+22.18%|−25.23%|US index earnings|

Rail bond yield less callable Treasuries vs modern US corporate spread. Tax and term effects differ. Alternative drift-adjusted historical yield gap. Callable Treasuries vs current US constant maturity. Call money vs effective fed funds. Collateral differs. The rail yield gap is a period credit proxy. The short US government leg switches to longer certificates for the first three months after the marker. That distorts both paper comparisons. The initial S&P series supplies just 2 monthly changes and 44 daily changes for volatility, so give more weight to the longer Dow path.

<a id="US_RADIO"></a>

### US radio and RCA

**1928–29 adoption with uneven conversion to profit.** Growth in sales and profits can diverge within a technology cycle. Meta sales rose 27.5% while its operating profit fell 3.1%. RCA reported a decline in profit during its expansion. The four buyers’ combined operating profit grew 20.5% and supplier NVIDIA’s grew 117.1%. One buyer’s decline does not establish a sector-wide earnings reversal.

[1928-03-05 · Start of RCA acceleration week, shared with GM](https://www.rose-hulman.edu/%7Ebremmer/EMGT/paper/white.pdf). The nearest price month was [1926-05](boom_charts/stage_US_POWER_AUTO.png). [Equity chart with the other markers](boom_charts/US_RADIO.png).

|Historical series|Measure|+1 month|+3|+6|+12|+36|Present comparator|
|---|---|---:|---:|---:|---:|---:|---|
|[Dow incl. predecessor](boom_paths.html#US_RADIO-DOW-1)|Equity|−0.81%|−1.31%|+12.22%|+44.76%|−19.21%|Dow incl. predecessor|
|[US equity composite](boom_paths.html#US_RADIO-SHILLER-1)|US average|+6.30%|+4.22%|+16.00%|+39.34%|−3.95%|US equity composite|
|[S&P 500](boom_paths.html#US_RADIO-SPX-1)|US stocks|+2.44%|−0.73%|+9.65%|+32.42%|−13.43%|S&P 500|
|[Rail credit gap](boom_paths.html#US_RADIO-US_RAIL_GOV_M-1)|Credit|−1.0 bp|+4.0 bp|−6.0 bp|−18.0 bp|+1.0 bp|GZ corporate spread|
|[Adjusted rail gap](boom_paths.html#US_RADIO-RAIL_GOV-1)|Credit check|−0.8 bp|+4.7 bp|−4.3 bp|−18.8 bp|−8.7 bp|GZ corporate spread|
|[Paper less short US government](boom_paths.html#US_RADIO-CP_GOV-1)|Funding|−23.0 bp|−12.0 bp|+10.0 bp|+17.0 bp|+23.0 bp|Paper less short US government|
|[US long Treasuries](boom_paths.html#US_RADIO-US_LONG_M-1)|Rates|+3.0 bp|+12.0 bp|+29.0 bp|+57.0 bp|+10.0 bp|US 10Y|
|[Call money](boom_paths.html#US_RADIO-USH_CALL_M-1)|Money market|+61.0 bp|+185.0 bp|+279.0 bp|+463.0 bp|−292.0 bp|Effective funds|
|[USD in sterling](boom_paths.html#US_RADIO-USDGBP_M-1)|FX|−0.04%|+0.00%|+0.60%|+0.56%|+0.45%|USD in sterling|
|[Shiller CAPE](boom_paths.html#US_RADIO-CAPE-1)|Valuation|+1.31 turns|+0.97 turns|+3.06 turns|+7.73 turns|−1.36 turns|Shiller CAPE|
|[US index earnings](boom_paths.html#US_RADIO-EARN-1)|Earnings|+1.95%|+5.78%|+11.47%|+22.18%|−25.23%|US index earnings|

Rail bond yield less callable Treasuries vs modern US corporate spread. Tax and term effects differ. Alternative drift-adjusted historical yield gap. Callable Treasuries vs current US constant maturity. Call money vs effective fed funds. Collateral differs. The rail yield gap is a period credit proxy. The short US government leg switches to longer certificates for the first three months after the marker. That distorts both paper comparisons. The initial S&P series supplies just 2 monthly changes and 44 daily changes for volatility, so give more weight to the longer Dow path.

<a id="CN_INFRA"></a>

### China infrastructure

**2009–10 rapid investment and contractor profit growth.** Suppliers can see strong earnings even as prices lag. NVIDIA’s operating profit grew 117.1%. Among buyers, Amazon’s share price rose 13.5% against operating profit growth of 37.0%. China’s central government planned to provide 29.5% of a stimulus program. A state-led package and local borrowing give no timing rule for private buyers’ procurement decisions.

[2008-11-09 · Stimulus announced](http://www.mof.gov.cn/zhengwuxinxi/caijingshidian/xinhuanet/200811/t20081110_88926.htm). The nearest price month was [2013-07](boom_charts/stage_CN_INFRA.png). [Equity chart with the other markers](boom_charts/CN_INFRA.png).

|Historical series|Measure|+1 month|+3|+6|+12|+36|Present comparator|
|---|---|---:|---:|---:|---:|---:|---|
|[Shanghai Composite](boom_paths.html#CN_INFRA-SHCOMP-1)|Equity|−2.69%|+11.31%|+40.71%|+70.77%|+24.70%|Shanghai Composite|
|[China enterprises](boom_paths.html#CN_INFRA-HSCEI-1)|Offshore|+9.49%|−4.23%|+44.69%|+80.10%|+31.93%|China enterprises|
|[China 3M interbank](boom_paths.html#CN_INFRA-CN3M_IB_M-1)|Funding|−165.0 bp|−246.0 bp|−241.0 bp|−147.0 bp|+218.0 bp|China 3M interbank|
|[Seven-day repo](boom_paths.html#CN_INFRA-CN_REPO7_M-1)|Funding check|−115.0 bp|−171.0 bp|−171.0 bp|−122.0 bp|+113.0 bp|China 3M interbank|
|[China 1Y loan rate](boom_paths.html#CN_INFRA-CN1Y_LOAN_M-1)|Rates|−27.0 bp|−27.0 bp|−27.0 bp|−27.0 bp|+98.0 bp|China 1Y loan rate|
|[USD/CNY](boom_paths.html#CN_INFRA-USDCNY_M-1)|FX|−0.17%|+0.07%|−0.10%|−0.11%|−6.70%|USD/CNY|
|[S&P 500](boom_paths.html#CN_INFRA-SPX-1)|US stocks|+0.78%|−17.98%|+2.56%|+22.25%|+39.13%|S&P 500|
|[Copper front](boom_paths.html#CN_INFRA-COPPER-1)|Industrial metals|−14.07%|−6.01%|+35.36%|+93.93%|+119.46%|Copper front|
|[AUD/USD](boom_paths.html#CN_INFRA-AUDUSD-1)|Australia|+7.32%|−2.42%|+22.37%|+40.00%|+57.17%|AUD/USD|
|[US Dollar Index](boom_paths.html#CN_INFRA-DXY-1)|Dollar|−6.02%|+1.72%|−7.04%|−13.45%|−9.40%|US Dollar Index|
|[GZ corporate spread](boom_paths.html#CN_INFRA-GZ_SPREAD-1)|Credit|−18.4 bp|−164.6 bp|−303.3 bp|−498.8 bp|−484.7 bp|GZ corporate spread|
|[US 10Y](boom_paths.html#CN_INFRA-US10Y-1)|US rates|−68.0 bp|+9.0 bp|+54.0 bp|+28.0 bp|−85.0 bp|US 10Y|

Historical secured seven-day repo vs current three-month interbank. Different tenor and collateral. The rate comparator is a loan benchmark. The three-month rate is a funding measure. A clean onshore long government series was absent for the announcement month. The GZ spread in this table measures US corporate credit. USD/CNY is a period-end reference, independent of offshore CNH.

<a id="US_RAIL"></a>

### US railroads

**1869–71 heavy construction before funding stress.** Large physical expansion coincided with demand for external funds. Net borrowing across today’s four buyers reached USD 269.7bn. Northern Pacific depended on a bond underwriter with exposure to unsold debt. Cash generation already exceeds purchases at three of the four current companies.

[1871 · Postwar construction peak in ICC series](https://www.ltadvisors.net/Info/research/1873cycle.pdf). The nearest price month was [1871-11](boom_charts/stage_US_RAIL.png). [Equity chart with the other markers](boom_charts/US_RAIL.png).

|Historical series|Measure|+1 month|+3|+6|+12|+36|Present comparator|
|---|---|---:|---:|---:|---:|---:|---|
|[US rail shares](boom_paths.html#US_RAIL-USH_RAIL_SHARES_M-1)|Equity|+2.20%|+6.02%|+7.68%|+5.90%|−5.51%|US transports|
|[US equity composite](boom_paths.html#US_RAIL-SHILLER-1)|US average|+2.53%|+6.33%|+8.23%|+6.96%|−4.22%|US equity composite|
|[US rail bonds](boom_paths.html#US_RAIL-USH_RAIL_BONDS_M-1)|Credit|+3.02%|+2.38%|+3.34%|+1.43%|+11.45%|US IG fund price|
|[Long rail yield](boom_paths.html#US_RAIL-US_RAIL_RAW_M-1)|Bond yield|−23.0 bp|−18.0 bp|−23.0 bp|−5.0 bp|−45.0 bp|10Y plus GZ|
|[Paper less rail yield](boom_paths.html#US_RAIL-US_CP_RAIL_M-1)|Funding|−141.0 bp|−114.0 bp|−371.0 bp|+94.0 bp|−349.0 bp|Paper less credit yield|
|[US long yield](boom_paths.html#US_RAIL-LONG-1)|Rates|+0.0 bp|+4.0 bp|+9.0 bp|+20.0 bp|−26.0 bp|US long yield|
|[Call money](boom_paths.html#US_RAIL-USH_CALL_M-1)|Money market|−147.0 bp|−181.0 bp|−575.0 bp|+981.0 bp|−645.0 bp|Effective funds|
|[USD in sterling](boom_paths.html#US_RAIL-USDGBP_M-1)|FX|−0.05%|+0.07%|−4.11%|−2.63%|−2.65%|USD in sterling|
|[British shares](boom_paths.html#US_RAIL-BOE_SHARES_M-1)|London only|+4.50%|+5.69%|+5.69%|+3.99%|+2.12%|FTSE 100|
|[Consol yield](boom_paths.html#US_RAIL-BOE_CONSOL_M-1)|London rates|+0.8 bp|+1.2 bp|+0.4 bp|+2.7 bp|+3.1 bp|UK 10Y|

US railroad shares vs Dow transports. Sector mix differs. Rail bond price vs LQD price. Includes interest rate exposure. Long rail yield vs Treasury plus GZ spread. Maturity and instruments differ. Paper less rail yield vs AA paper less synthetic corporate yield. Mixed maturities. Call money vs effective fed funds. British shares in the capital-exporting market. No inference on US railway returns. Overseas funding backdrop. Historical consols vs 10Y gilt. US railway equity observations are missing at 1850-09-20, 1840. Sterling and London assets provide external context only.

<a id="JP_PROPERTY"></a>

### Japan property

**1985–89 credit expansion with an accounting caveat.** Accounting choices affect comparisons of market multiples. Today’s group net income grew 61.6% against operating profit growth of 20.5%, with large investment marks in reported earnings. Japan’s bank exposure to real estate rose as lenders took land as collateral. The buyer filings measure corporate cash flows and cannot establish a similar banking-system exposure.

[1989-12-29 · Nikkei 225 peak](https://www2.boj.or.jp/archive/en/announcements/press/koen_2010/ko1008a.htm). The nearest price month was [1987-12](boom_charts/stage_JP_PROPERTY.png). [Equity chart with the other markers](boom_charts/JP_PROPERTY.png).

|Historical series|Measure|+1 month|+3|+6|+12|+36|Present comparator|
|---|---|---:|---:|---:|---:|---:|---|
|[Nikkei 225](boom_paths.html#JP_PROPERTY-N225-1)|Equity|−4.44%|−22.96%|−17.92%|−38.72%|−56.51%|Nikkei 225|
|[Japan CD less bill](boom_paths.html#JP_PROPERTY-JP_CD_TBILL_M-1)|Funding|−30.7 bp|+15.3 bp|−89.2 bp|−35.4 bp|−249.5 bp|Paper less short US government|
|[Japan 10Y](boom_paths.html#JP_PROPERTY-JP10Y-1)|Rates|+76.0 bp|+120.0 bp|+108.8 bp|+100.3 bp|−64.6 bp|Japan 10Y|
|[Japan call rate](boom_paths.html#JP_PROPERTY-JP_CALL_M-1)|Money market|+13.3 bp|+36.9 bp|+91.7 bp|+178.2 bp|−255.3 bp|Japan call rate|
|[BoJ discount rate](boom_paths.html#JP_PROPERTY-JP_DISCOUNT_M-1)|Policy proxy|+0.0 bp|+100.0 bp|+100.0 bp|+175.0 bp|−100.0 bp|Japan call rate|
|[USD/JPY](boom_paths.html#JP_PROPERTY-USDJPY_M-1)|FX|+0.52%|+9.68%|+5.99%|−5.54%|−13.13%|USD/JPY|
|[S&P 500](boom_paths.html#JP_PROPERTY-SPX-1)|US stocks|−6.88%|−3.81%|+1.31%|−6.56%|+23.29%|S&P 500|
|[GZ corporate spread](boom_paths.html#JP_PROPERTY-GZ_SPREAD-1)|Credit|−10.5 bp|−11.6 bp|−29.4 bp|+1.0 bp|−12.9 bp|GZ corporate spread|
|[US 10Y](boom_paths.html#JP_PROPERTY-US10Y-1)|US rates|+50.0 bp|+72.0 bp|+50.0 bp|+15.0 bp|−123.0 bp|US 10Y|
|[US Dollar Index](boom_paths.html#JP_PROPERTY-DXY-1)|Dollar|−0.86%|+0.51%|−2.21%|−10.88%|−0.91%|US Dollar Index|

Japan bank CD less bill vs US AA financial paper less bill. Historical tenors vary. Historical discount rate vs current call money. This switch limits comparability. Japan CD less bill measures bank funding. The GZ corporate spread is a separate US comparison.

## Reading the clocks

- The 42 marker records are sourced in [the evidence ledger](boom_anchors.csv). Only one marker per story enters the main comparison. Other dates describe the sequence within that story. The main line label on a chart identifies the comparison anchor. Several months can be shared across the plotted paths.
- The first book aligns to the marker month, including the last month of a reported quarter or year. A calendar month for an annual high would be false precision. Treat December as a plotting convention. The monthly source dates identify the reference period end. A month-end close may already reflect events later in the same month. For Shanghai, exchange holidays beyond the ordinary seven-day cutoff require an independent check of the last XSHG session. This admits no fabricated closes.
- One chart month equals one calendar period for monthly data. In the daily book the x coordinate is actual elapsed days divided by 365.2425 / 12, with zero at the matched close. The displayed change is relative to that close. The CSV standard-deviation units divide by a single-period sample standard deviation, using up to 24 prior monthly changes or 60 prior daily changes. The equity stage search uses exactly 12 monthly changes. Some companion series start later. All dated paths retain the available lead-in.
- Historical shares, funds and credit prices are in local units. Rates and spreads use positive bp for a rise. A positive USD/JPY or USD/CNY change means weaker local currency. USD in sterling is GBP per dollar. The [BIS currency series](boom_inputs.csv) use monthly references. All daily currency pairs use 17:00 New York. No pre-digital quote is presented as a daily New York bar.
- The long paper series changes instrument and maturity. [Credit segments](../phase3/credit_segments.csv) identify the boundaries. The later GZ spread and excess bond premium use Federal Reserve staff calculations, [Favara, Gilchrist, Lewis and Zakrajšek](https://doi.org/10.17016/2380-7172.1836). These are revised US measures. Fund price changes include duration and exclude distributions. Call money and prime paper measure different risks.
- The books contain 110 monthly market pages, 82 price-stage pages and 42 session pages. Open the downloaded HTML locally, select the series and tap the dated legend to isolate a path. The chart map gives the plot position. Gaps stay absent.

[Monthly map](boom_chart_map.csv) · [Stage map](boom_stage_map.csv) · [Session map](boom_daily_map.csv) · [Unavailable windows](boom_gaps.csv) · [Supplementary source register](boom_inputs.csv) · [Long histories and definitions](../phase2/history.md) · [US credit sources](../phase3/macro_inputs.csv)
