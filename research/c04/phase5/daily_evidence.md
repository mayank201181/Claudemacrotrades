# Which comparisons support each outcome?

**Common clock.** Match the latest SPX close on 2026-12-14 to a historical SPX close. There are 12 scheduled NYSE sessions to 2026-12-31 and 31 through 2027-01-29. Each past episode uses that number of observed US closes. This preserves the length of today’s question. The historical endpoints usually differ from calendar month-ends. Only the [seasonal study](seasonal.md) matches the actual month-ends.

For each historical date, take the same or preceding SPX close within five calendar days. Require 60 prior changes, a complete continuation and no overlap with the current 60-session lead-in. Of 822 references, 803 qualify on 619 different dates. [Omissions and reasons](scenario_exclusions.csv) retain 19 others. Monthly comparisons use the calendar month-end as the bridge even when the local market’s last session fell earlier.

**Outcome order in each row** is flat or higher / a smaller loss / much worse. A severe loss is at least one local horizon SD. For each episode this is the sample SD of 60 daily SPX percentage changes ending at the match, times √31. At today’s volatility the distance is 7.44%. The final column reclassifies using a fixed 5% loss for all eras. “Low” is the median minimum close relative to day zero. It includes zero.

[All dates and source figures](scenarios.csv) · [Daily distributions](daily_cases.csv) · [Assumptions and clock](clock.json) · [Historical overlays](scenarios.html) · [Native frequencies](monthly_evidence.md)

## How the selection changes the result

**Reference** takes the 120-session volatility-scaled SPX, six-market basket and Dow paths, the full macro state, and time since a first Fed hike. **Wider** repeats selection from scratch with the additional lenses in the clock file. Within each set, visit all first-ranked dates in listed order, then all second-ranked dates and so on. Event clocks start with the most recent occurrence. Reject dates less than 60 SPX observations from a previously retained date. The wider set contains 16 of the 22 reference dates. “Both signs down” filters the selected dates after spacing. It requires two losses of any size. The sets are not independent.

**Loss screens.** SPX changed −3.29% over five sessions and −7.63% over 20. Raw requires past losses at least as large at both lengths. Scaled divides each episode’s moves by its own trailing daily SD, including today’s for the current hurdle. Both applies all four inequalities before spacing. Each scan separately takes the first qualifying close and skips the next 59 sessions. A 60-session reserve precedes today’s lead-in. The 72 dual matches share 60 dates with Raw and 31 with Scaled. The VIX-era row begins on 1990-01-02, the first observed VIX close. The last 20 years use a calendar cutoff.

|Selection|n|Flat/up, down, worse|+5|+20|End|Low|≤ −5%|
|---|---:|---:|---:|---:|---:|---:|---:|
|[Five reference lenses](scenarios.html#CORE-1)|22|16 / 5 / 1|+0.32%|+0.97%|+1.65%|−2.22%|2|
|↳ Before VIX|1|0 / 1 / 0|+2.33%|−4.41%|−2.58%|−4.79%|0|
|↳ VIX era|21|16 / 4 / 1|+0.28%|+0.98%|+1.79%|−2.21%|2|
|↳ Last 20 years|15|12 / 2 / 1|+0.35%|−0.31%|+1.79%|−2.09%|2|
|[Reference · both signs down](scenarios.html#CORE_WEAK-1)|13|10 / 3 / 0|+0.40%|+1.39%|+5.18%|−2.21%|0|
|[Wider selection](scenarios.html#EXTENDED-1)|75|53 / 16 / 6|+0.65%|+2.08%|+1.87%|−1.62%|10|
|↳ Before VIX|21|13 / 5 / 3|+0.64%|+1.26%|+1.68%|−2.43%|4|
|↳ VIX era|54|40 / 11 / 3|+0.82%|+2.59%|+2.32%|−1.25%|6|
|↳ Last 20 years|36|28 / 5 / 3|+0.93%|+2.96%|+1.54%|−1.00%|5|
|[Wider · both signs down](scenarios.html#EXTENDED_WEAK-1)|37|27 / 7 / 3|+1.42%|+3.26%|+3.23%|−0.89%|6|
|[Raw losses](scenarios.html#DROP-1)|80|42 / 23 / 15|+1.45%|+1.43%|+0.61%|−4.49%|19|
|↳ Before VIX|54|30 / 13 / 11|+1.53%|+2.03%|+1.70%|−4.10%|14|
|↳ VIX era|26|12 / 10 / 4|+1.07%|−0.01%|−0.36%|−5.13%|5|
|↳ Last 20 years|17|8 / 7 / 2|+2.09%|−0.23%|−0.03%|−4.57%|3|
|[Volatility-scaled losses](scenarios.html#SHOCK-1)|156|95 / 31 / 30|+0.36%|+1.42%|+2.51%|−2.70%|25|
|↳ Before VIX|102|57 / 21 / 24|−0.08%|+0.99%|+1.17%|−3.30%|19|
|↳ VIX era|54|38 / 10 / 6|+1.17%|+2.68%|+3.64%|−1.79%|6|
|↳ Last 20 years|31|22 / 6 / 3|+1.13%|+3.16%|+3.84%|−2.06%|4|
|[Both loss thresholds](scenarios.html#BOTH-1)|72|42 / 15 / 15|+1.48%|+1.14%|+1.66%|−4.70%|15|
|↳ Before VIX|48|30 / 6 / 12|+1.53%|+1.39%|+2.30%|−4.40%|12|
|↳ VIX era|24|12 / 9 / 3|+1.10%|+0.28%|+0.15%|−5.25%|3|
|↳ Last 20 years|16|8 / 6 / 2|+1.81%|+0.07%|+0.15%|−4.42%|2|

The first link in each family opens its complete date set. The age subsets reuse exactly the same underlying dates and figures. [Membership, return ranges and path lows](daily_cases.csv) include every subset.

## By original selection

Here a row keeps all its source dates before cross-family de-duplication. Counts can overlap within a clock. For the basket the first 20 days below mean 20 US sessions from the selected date. The [basket report](../phase1/basket_now.md) uses 20 common observations across all six legs. [Policy caveats](../phase4/event_cautions.md) include instrument changes, restarts and changes of president. A past divergence is a separate conditional example and may be absent today.

### Market paths and divergence

|Selection|n|Flat/up, down, worse|+5|+20|End|Low|≤ −5%|
|---|---:|---:|---:|---:|---:|---:|---:|
|[SPX · 20 · volatility](scenarios.html#SPX20-1)|5|4 / 0 / 1|+0.64%|+5.76%|+3.23%|−0.95%|0|
|[SPX · 60 · volatility](scenarios.html#SPX60-1)|5|2 / 3 / 0|+3.80%|−1.03%|−2.55%|−5.57%|2|
|[SPX · 120 · volatility](scenarios.html#SPX120-1)|5|3 / 2 / 0|+2.33%|+7.44%|+6.15%|−2.09%|0|
|[SPX · 120 · shape](scenarios.html#SHAPE-1)|5|1 / 2 / 2|+0.28%|−4.58%|−4.31%|−7.02%|2|
|[SPX · 120 · time warp](scenarios.html#DTW-1)|5|3 / 2 / 0|−0.64%|+7.44%|+6.15%|−2.79%|0|
|[SPX · 250 · volatility](scenarios.html#SPX250-1)|5|4 / 1 / 0|−0.16%|+6.75%|+5.65%|−1.52%|0|
|[SPX · turn · volatility](scenarios.html#SPXTURN-1)|5|1 / 2 / 2|−0.08%|−1.93%|−3.21%|−5.66%|2|
|[Six markets · 20 · volatility](scenarios.html#BASKET20-1)|5|3 / 1 / 1|−0.11%|−2.21%|+2.09%|−3.86%|1|
|[Six markets · 60 · volatility](scenarios.html#BASKET60-1)|5|4 / 0 / 1|+0.38%|+3.98%|+5.87%|−3.23%|1|
|[Six markets · 120 · volatility](scenarios.html#BASKET120-1)|5|3 / 1 / 1|+0.35%|−0.31%|+1.79%|−3.02%|1|
|[Six markets · 120 · shape](scenarios.html#BASKETSHAPE-1)|5|3 / 1 / 1|+3.09%|+6.89%|+7.08%|−0.74%|1|
|[Six markets · 120 · time warp](scenarios.html#BASKETDTW-1)|5|3 / 1 / 1|+0.99%|−0.31%|+1.79%|−3.02%|1|
|[Six markets · 250 · volatility](scenarios.html#BASKET250-1)|5|3 / 0 / 2|+0.77%|+1.61%|+2.17%|−4.64%|2|
|[Nasdaq 100 · 120](scenarios.html#NDX120-1)|5|3 / 1 / 1|−0.32%|+3.83%|+0.65%|−4.42%|2|
|[Semis · 120](scenarios.html#SOX120-1)|5|1 / 2 / 2|−0.32%|−5.97%|−5.24%|−10.47%|3|
|[Banks · 120](scenarios.html#BKX120-1)|5|3 / 2 / 0|+2.13%|+4.47%|+1.40%|−0.80%|1|
|[Equal weight · 120](scenarios.html#SPXEW120-1)|5|2 / 1 / 2|+0.97%|−4.74%|−1.87%|−10.78%|2|
|[VIX · 120](scenarios.html#VIX120-1)|5|3 / 2 / 0|+0.48%|+2.44%|+2.96%|−4.10%|0|
|[IG spreads · 120](scenarios.html#USIG120-1)|5|4 / 0 / 1|+3.17%|+5.34%|+7.32%|+0.00%|1|
|[HY spreads · 120](scenarios.html#USHY120-1)|5|5 / 0 / 0|+3.17%|+6.61%|+8.33%|+0.00%|0|
|[ES night vs GBP and EUR](scenarios.html#NIGHT-1)|12|6 / 1 / 5|−0.35%|+0.14%|−1.32%|−7.49%|5|
|[SPX vs GBP and EUR](scenarios.html#DIVERGE-1)|150|99 / 26 / 25|+0.34%|+1.44%|+1.62%|−2.30%|25|

### Long price histories

|Selection|n|Flat/up, down, worse|+5|+20|End|Low|≤ −5%|
|---|---:|---:|---:|---:|---:|---:|---:|
|[Dow · 120](scenarios.html#DOW120-1)|4|2 / 2 / 0|−0.47%|−3.05%|−0.57%|−5.94%|0|
|[Shiller · 12 months](scenarios.html#SHILLER12-1)|4|4 / 0 / 0|+0.13%|+0.68%|+2.85%|−3.08%|0|
|[Dow · 12 months](scenarios.html#DOW12-1)|5|3 / 2 / 0|+0.37%|+2.64%|+1.41%|−1.46%|0|
|[Real equities · 12 months](scenarios.html#REAL12-1)|2|2 / 0 / 0|−0.42%|−0.25%|+1.79%|−3.53%|0|

### Macro states

|Selection|n|Flat/up, down, worse|+5|+20|End|Low|≤ −5%|
|---|---:|---:|---:|---:|---:|---:|---:|
|[Full macro state](scenarios.html#FULL-1)|5|3 / 1 / 1|+0.43%|+0.96%|+0.58%|−0.66%|1|
|[Same inputs, percentile gaps](scenarios.html#RANK-1)|5|4 / 0 / 1|−0.97%|+0.98%|+3.19%|−3.93%|1|
|[Corporate spread and risk premium](scenarios.html#CORPORATE-1)|5|3 / 1 / 1|+0.43%|+0.96%|+0.58%|−0.66%|1|
|[Without valuation or earnings](scenarios.html#EX_VAL-1)|5|3 / 1 / 1|+0.43%|+0.96%|+0.58%|−0.66%|1|
|[First-edition activity and prices](scenarios.html#RELEASE-1)|5|3 / 1 / 1|+1.09%|+1.56%|+3.45%|−0.35%|1|
|[Postwar cycle](scenarios.html#CYCLE-1)|5|3 / 2 / 0|−2.12%|+1.27%|+0.94%|−4.92%|0|
|[Production, prices and finance](scenarios.html#INDUSTRY-1)|5|3 / 1 / 1|+1.12%|+4.05%|+2.32%|−1.62%|1|
|[Inflation and valuation](scenarios.html#LONG-1)|5|2 / 0 / 3|−0.24%|+0.96%|−6.11%|−6.11%|3|
|[Earnings yield and long rate](scenarios.html#YIELDS-1)|5|3 / 1 / 1|+0.39%|+3.56%|+2.31%|−1.39%|1|
|[Industry before effective funds](scenarios.html#PRE_FEDFUNDS-1)|4|2 / 1 / 1|−1.44%|+0.18%|+1.53%|−3.83%|1|

### Policy, political and investment clocks

|Selection|n|Flat/up, down, worse|+5|+20|End|Low|≤ −5%|
|---|---:|---:|---:|---:|---:|---:|---:|
|[Fed · first hike](scenarios.html#FED_HIKE-1)|8|7 / 1 / 0|+0.20%|+1.20%|+4.34%|−2.22%|1|
|[Fed · hawkish](scenarios.html#FED_TURN-1)|6|6 / 0 / 0|+0.42%|+1.49%|+5.45%|−2.22%|0|
|[Fed · first cut](scenarios.html#FED_CUT-1)|8|4 / 3 / 1|+0.83%|+0.27%|−0.48%|−3.42%|1|
|[ECB · first cut](scenarios.html#ECB_CUT-1)|10|6 / 3 / 1|−0.29%|+0.62%|+1.99%|−2.05%|1|
|[ECB · first hike](scenarios.html#ECB_HIKE-1)|6|2 / 3 / 1|−1.16%|+0.91%|−0.63%|−2.31%|1|
|[ECB · hawkish](scenarios.html#ECB_TURN-1)|5|2 / 2 / 1|−0.05%|+2.38%|−0.57%|−1.70%|0|
|[BoE · first hike](scenarios.html#BOE_HIKE-1)|7|4 / 1 / 2|+1.67%|+3.32%|+5.91%|−0.30%|1|
|[BoE · first cut](scenarios.html#BOE_CUT-1)|8|2 / 4 / 2|−0.95%|−1.33%|−1.42%|−7.03%|2|
|[BoE · hawkish](scenarios.html#BOE_TURN-1)|5|5 / 0 / 0|+2.33%|+5.74%|+5.99%|+0.00%|0|
|[BoJ · first hike](scenarios.html#BOJ_HIKE-1)|1|0 / 1 / 0|−1.81%|−3.78%|−3.26%|−6.86%|0|
|[RBA · first cut](scenarios.html#RBA_CUT-1)|10|5 / 4 / 1|−1.39%|+0.90%|+0.68%|−3.93%|1|
|[RBA · first hike](scenarios.html#RBA_HIKE-1)|10|6 / 3 / 1|−0.32%|+2.70%|+4.03%|−2.75%|2|
|[RBA · hawkish](scenarios.html#RBA_TURN-1)|5|4 / 0 / 1|+0.17%|+3.12%|+5.19%|−1.69%|1|
|[BoC · first hike](scenarios.html#BOC_HIKE-1)|9|5 / 3 / 1|+0.59%|+2.19%|+4.40%|−1.66%|2|
|[BoC · hawkish](scenarios.html#BOC_TURN-1)|6|2 / 3 / 1|−0.26%|−1.87%|−3.04%|−4.54%|2|
|[BoC · first cut](scenarios.html#BOC_CUT-1)|6|5 / 0 / 1|−0.36%|+2.58%|+3.45%|−2.20%|1|
|[First inauguration](scenarios.html#FIRST-1)|14|13 / 1 / 0|+0.43%|+3.58%|+4.82%|−1.94%|1|
|[Repeat inauguration](scenarios.html#RETURN-1)|9|8 / 1 / 0|+0.64%|+4.61%|+3.90%|−1.11%|1|
|[Tariff increase](scenarios.html#TARIFF-1)|5|4 / 1 / 0|−1.24%|+0.67%|+0.55%|−2.29%|0|
|[Investment milestones · SPX](scenarios.html#BOOM-1)|4|0 / 3 / 1|−1.21%|−2.67%|−4.14%|−9.84%|2|
|[Investment price dates · SPX](scenarios.html#BOOMPATH-1)|4|3 / 1 / 0|−0.66%|−1.18%|+1.74%|−4.42%|1|

### Calendar on the fixed clock

|Selection|n|Flat/up, down, worse|+5|+20|End|Low|≤ −5%|
|---|---:|---:|---:|---:|---:|---:|---:|
|[Anniversaries · 5d and 20d down](scenarios.html#SEASON-1)|23|15 / 7 / 1|+0.63%|+2.26%|+0.94%|−2.43%|1|

## The paths within each scenario

For **Both loss thresholds**, each of the 72 historical leads uses 20 sessions. The sort is the root mean square gap to today in daily volatility units. The [complete set](case_paths.html#All-1) uses distance alone. The following pages first group by realised outcome, then display the closest leads in each group. Their ordering illustrates the paths. It does not alter the frequencies. Backdrop labels are retrospective.

### Stabilise or rebound

![Stabilise or rebound comparisons](cases/Rebound.png)

|Historical close|Before · 5d|Before · 20d|+5|+20|End|Low|Context|
|---|---:|---:|---:|---:|---:|---:|---|
|[2002-09-24](case_paths.html#Rebound-1)|−6.21%|−13.57%|+3.49%|+8.65%|+12.75%|−5.19%|Fed hold · ECB hold · US expansion · 2001-12-11 · Latest Fed cut [source](https://www.federalreserve.gov/monetarypolicy/openmarket.htm)|
|[1933-10-18](case_paths.html#Rebound-1)|−11.34%|−17.84%|+6.17%|+10.58%|+9.15%|−5.07%|Fed hold (proxy) · pre-ECB · US expansion|
|[1974-04-24](case_paths.html#Rebound-1)|−4.30%|−7.81%|+2.13%|−3.55%|+2.49%|−3.78%|Fed cutting (proxy) · pre-ECB · US recession|
|[1974-12-05](case_paths.html#Rebound-1)|−5.45%|−11.53%|+2.00%|+7.47%|+6.91%|−1.69%|Fed cutting (proxy) · pre-ECB · US recession|
|[2007-08-14](case_paths.html#Rebound-1)|−3.40%|−7.93%|+1.44%|+3.16%|+7.35%|−1.39%|Fed hold · ECB hiking · US expansion · 2007-08-09 · BNP Paribas freezes three funds [source](https://fraser.stlouisfed.org/timeline/financial-crisis)|
|[2007-11-26](case_paths.html#Rebound-2)|−3.53%|−8.34%|+4.63%|+6.34%|+0.93%|−1.21%|Fed cutting · ECB hiking · US expansion · 2007-09-18 · Fed cuts 50 bp amid tighter credit [source](https://www.federalreserve.gov/newsevents/press/monetary/20070918a.htm)|
|[1938-03-23](case_paths.html#Rebound-2)|−7.16%|−15.58%|−12.58%|+3.04%|+5.78%|−13.79%|Fed hold (proxy) · pre-ECB · US recession|
|[1931-12-14](case_paths.html#Rebound-2)|−13.78%|−25.28%|+1.75%|+9.86%|+0.25%|−5.74%|Fed hiking (proxy) · pre-ECB · US recession|
|[1982-03-08](case_paths.html#Rebound-2)|−5.27%|−8.46%|+1.97%|+6.88%|+7.81%|+0.00%|Fed hiking (proxy) · pre-ECB · US recession|
|[2001-03-12](case_paths.html#Rebound-2)|−4.93%|−10.24%|−0.79%|−3.61%|+4.12%|−6.52%|Fed cutting · ECB hiking · US expansion · 2001-01-03 · Fed cuts its target by 50 bp [source](https://www.federalreserve.gov/boarddocs/press/general/2001/20010103/)|
|[2008-06-26](case_paths.html#Rebound-3)|−4.44%|−8.23%|−1.58%|−1.98%|+1.73%|−5.32%|Fed cutting · ECB hold · US recession · 2008-03-14 · Fed approves Bear Stearns financing [source](https://fraser.stlouisfed.org/timeline/financial-crisis)|
|[1948-11-29](case_paths.html#Rebound-3)|−3.40%|−10.74%|+2.97%|+2.70%|+4.80%|−0.27%|Fed hiking (proxy) · pre-ECB · US expansion|
|[1928-06-11](case_paths.html#Rebound-3)|−5.66%|−8.25%|−1.50%|+4.01%|+2.78%|−1.82%|Fed hiking (proxy) · pre-ECB · US expansion|
|[1939-08-21](case_paths.html#Rebound-3)|−6.37%|−9.07%|+1.27%|+17.41%|+15.96%|−1.54%|Fed hold (proxy) · pre-ECB · US expansion · 1939-09-01 · 11d later · Germany invades Poland [source](https://encyclopedia.ushmm.org/content/en/article/world-war-ii-key-dates)|
|[1933-02-16](case_paths.html#Rebound-3)|−7.40%|−11.80%|−3.75%|+1.31%|+4.57%|−9.79%|Fed hold (proxy) · pre-ECB · US recession · 1933-03-06 · 18d later · Roosevelt orders a bank holiday [source](https://www.federalreservehistory.org/essays/bank-holiday-of-1933)|
|[1934-05-07](case_paths.html#Rebound-4)|−6.21%|−9.75%|−3.67%|−0.92%|+2.75%|−4.38%|Fed cutting (proxy) · pre-ECB · US expansion|
|[2001-09-07](case_paths.html#Rebound-4)|−3.83%|−8.25%|−9.32%|+1.07%|+1.73%|−11.05%|Fed cutting · ECB cutting · US recession · 2001-09-11 · 4d later · September 11 attacks in the US [source](https://911memorial.org/sites/default/files/inline-files/What%20Happened%20on%209%3A11_2.pdf)|
|[2026-03-30](case_paths.html#Rebound-4)|−3.61%|−7.82%|+4.31%|+12.53%|+17.35%|+0.00%|Fed cutting · ECB hold · US expansion · 2026-03-11 · IEA agrees emergency oil stock release [source](https://www.iea.org/news/iea-member-countries-to-carry-out-largest-ever-oil-stock-release-amid-market-disruptions-from-middle-east-conflict)|
|[1955-10-11](case_paths.html#Rebound-4)|−4.72%|−8.93%|+2.08%|+9.34%|+11.96%|+0.00%|Fed hiking (proxy) · pre-ECB · US expansion|
|[1939-01-26](case_paths.html#Rebound-4)|−9.92%|−10.27%|+7.37%|+9.54%|+12.49%|+0.00%|Fed hold (proxy) · pre-ECB · US expansion|
|[1997-10-27](case_paths.html#Rebound-5)|−8.23%|−8.01%|+7.07%|+7.95%|+10.58%|+0.00%|Fed hold · pre-ECB · US expansion · 1997-08-14 · Indonesia drops the rupiah band [source](https://www.rba.gov.au/publications/rdp/2001/2001-03/appendix-a.html)|
|[2009-03-03](case_paths.html#Rebound-5)|−9.93%|−15.64%|+3.34%|+14.58%|+24.27%|−2.84%|Fed cutting · ECB cutting · US recession · 2009-03-18 · 15d later · Fed expands asset purchases [source](https://www.federalreserve.gov/newsevents/press/monetary/20090318a.htm)|
|[1948-02-04](case_paths.html#Rebound-5)|−3.38%|−8.08%|−0.86%|+0.79%|+5.00%|−1.14%|Fed hold (proxy) · pre-ECB · US expansion|
|[1957-10-10](case_paths.html#Rebound-5)|−5.05%|−8.61%|−0.76%|−1.88%|+0.54%|−4.83%|Fed hiking (proxy) · pre-ECB · US recession|
|[2024-08-07](case_paths.html#Rebound-5)|−5.85%|−7.71%|+4.92%|+5.84%|+9.67%|+0.00%|Fed hold · ECB cutting · US expansion · 2024-08-05 · TOPIX sell-off in Japan [source](https://www.bis.org/publications/bulletin-90-market-turbulence-and-carry-trade-unwind-august-2024.pdf)|
|[1935-03-12](case_paths.html#Rebound-6)|−3.66%|−9.63%|+1.23%|+9.56%|+15.69%|−1.23%|Fed hold (proxy) · pre-ECB · US expansion|
|[1936-04-29](case_paths.html#Rebound-6)|−8.89%|−9.32%|+4.80%|+6.58%|+9.09%|+0.00%|Fed hold (proxy) · pre-ECB · US expansion|
|[2011-08-04](case_paths.html#Rebound-6)|−7.73%|−11.32%|−2.29%|+0.36%|+0.33%|−6.72%|Fed hold · ECB hiking · US expansion|
|[1960-09-28](case_paths.html#Rebound-6)|−3.83%|−7.67%|+1.73%|+1.09%|+6.46%|−0.53%|Fed cutting (proxy) · pre-ECB · US recession|
|[1950-07-12](case_paths.html#Rebound-6)|−5.28%|−12.36%|+2.90%|+10.31%|+11.38%|−1.13%|Fed hold (proxy) · pre-ECB · US expansion|
|[1941-02-14](case_paths.html#Rebound-7)|−6.48%|−9.58%|+2.41%|+4.72%|+4.51%|+0.00%|Fed hold (proxy) · pre-ECB · US expansion|
|[1965-06-28](case_paths.html#Rebound-7)|−4.06%|−7.71%|+4.15%|+2.78%|+5.55%|+0.00%|Fed hold (proxy) · pre-ECB · US expansion|
|[1979-10-25](case_paths.html#Rebound-7)|−3.48%|−9.26%|+2.57%|+4.67%|+7.67%|−0.13%|Fed hiking (proxy) · pre-ECB · US expansion · 1979-10-06 · Volcker announces reserve targeting [source](https://www.federalreservehistory.org/essays/anti-inflation-measures)|
|[1953-09-14](case_paths.html#Rebound-7)|−3.65%|−7.76%|+0.75%|+3.79%|+6.96%|+0.00%|Fed hold (proxy) · pre-ECB · US recession|
|[1956-05-28](case_paths.html#Rebound-7)|−4.11%|−8.85%|+3.99%|+5.94%|+10.16%|+0.00%|Fed hold (proxy) · pre-ECB · US expansion|
|[2015-08-24](case_paths.html#Rebound-8)|−9.95%|−8.44%|+4.17%|+2.62%|+5.42%|−1.35%|Fed hold · ECB hold · US expansion · 2015-08-11 · PBoC changes the yuan fixing rule [source](https://www.imf.org/external/AM/2015/imfc/statement/eng/chn.pdf)|
|[1970-01-30](case_paths.html#Rebound-8)|−4.87%|−8.58%|+1.54%|+5.52%|+2.67%|+0.00%|Fed hold (proxy) · pre-ECB · US recession|
|[1981-09-08](case_paths.html#Rebound-8)|−3.92%|−10.99%|+1.52%|+1.20%|+1.80%|−4.42%|Fed cutting (proxy) · pre-ECB · US recession|
|[1969-07-29](case_paths.html#Rebound-8)|−4.32%|−8.07%|+4.39%|+5.39%|+5.30%|+0.00%|Fed hiking (proxy) · pre-ECB · US expansion|
|[1978-10-27](case_paths.html#Rebound-8)|−3.43%|−7.75%|+1.68%|+1.48%|+2.11%|−2.22%|Fed hiking (proxy) · pre-ECB · US expansion|
|[1946-09-03](case_paths.html#Rebound-9)|−14.14%|−16.25%|−2.73%|−0.53%|+1.60%|−5.87%|Fed hold (proxy) · pre-ECB · US expansion|
|[1966-05-17](case_paths.html#Rebound-9)|−3.96%|−8.67%|+3.75%|+3.71%|+1.33%|+0.00%|Fed hiking (proxy) · pre-ECB · US expansion|

### Keep falling

![Keep falling comparisons](cases/Continue.png)

|Historical close|Before · 5d|Before · 20d|+5|+20|End|Low|Context|
|---|---:|---:|---:|---:|---:|---:|---|
|[1998-08-27](case_paths.html#Continue-1)|−4.49%|−8.78%|−5.79%|+0.21%|−4.30%|−8.18%|Fed hold · pre-ECB · US expansion · 1998-08-17 · Russia widens the rouble band [source](https://www.rba.gov.au/publications/rdp/2001/2001-03/appendix-a.html)|
|[1942-03-06](case_paths.html#Continue-1)|−5.01%|−9.03%|−1.59%|+0.49%|−4.29%|−5.64%|Fed hold (proxy) · pre-ECB · US expansion · 1941-12-07 · Pearl Harbor attack [source](https://encyclopedia.ushmm.org/content/en/article/world-war-ii-key-dates)|
|[2022-09-16](case_paths.html#Continue-1)|−4.77%|−9.58%|−4.65%|−7.49%|−0.03%|−7.65%|Fed hiking · ECB hiking · US expansion · 2022-09-28 · 12d later · BoE announces temporary gilt purchases [source](https://www.bankofengland.co.uk/news/2022/september/bank-of-england-announces-gilt-market-operation)|
|[2022-04-26](case_paths.html#Continue-1)|−6.43%|−8.75%|+0.01%|−5.60%|−3.77%|−6.57%|Fed hiking · ECB hold · US expansion · 2022-03-16 · Fed raises rates from pandemic lows [source](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220316a.htm)|
|[1937-04-07](case_paths.html#Continue-1)|−5.64%|−8.79%|+2.31%|−1.89%|−3.84%|−7.63%|Fed hold (proxy) · pre-ECB · US expansion|
|[2000-10-11](case_paths.html#Continue-2)|−4.86%|−8.10%|−1.65%|+3.27%|−1.67%|−3.09%|Fed hiking · ECB hiking · US expansion · 2000-05-16 · Latest Fed hike [source](https://www.federalreserve.gov/monetarypolicy/openmarket.htm)|
|[2025-03-11](case_paths.html#Continue-2)|−3.57%|−8.15%|+0.76%|−10.58%|−1.57%|−10.58%|Fed cutting · ECB cutting · US expansion · 2025-02-04 · US increases tariffs on Chinese imports [source](https://www.piie.com/research/piie-charts/2019/us-china-trade-war-tariffs-date-chart)|
|[2010-05-20](case_paths.html#Continue-2)|−7.42%|−11.34%|+2.94%|+4.29%|−4.06%|−4.57%|Fed hold · ECB hold · US expansion · 2010-05-10 · ECB launches Securities Markets Programme [source](https://www.ecb.europa.eu/press/pr/date/2010/html/pr100510.en.html)|
|[1990-08-21](case_paths.html#Continue-2)|−5.17%|−9.54%|−0.16%|−1.63%|−2.85%|−6.49%|Fed cutting · pre-ECB · US recession · 1990-08-02 · Iraq invades Kuwait [source](https://peacekeeping.un.org/sites/default/files/past/unikom/background.html)|
|[2022-01-25](case_paths.html#Continue-2)|−4.82%|−9.07%|+4.36%|−3.01%|−2.22%|−4.26%|Fed hold · ECB hold · US expansion · 2021-11-03 · Fed announces a slower pace of QE [source](https://www.federalreserve.gov/newsevents/pressreleases/monetary20211103a.htm)|
|[1973-11-19](case_paths.html#Continue-3)|−3.57%|−7.74%|−4.97%|−5.93%|−1.80%|−8.49%|Fed cutting (proxy) · pre-ECB · US expansion · 1973-10-19 · Arab oil embargo against the US [source](https://www.federalreservehistory.org/essays/oil-shock-of-1973-74)|
|[1980-03-07](case_paths.html#Continue-3)|−5.95%|−8.07%|−1.38%|−6.28%|−3.25%|−8.12%|Fed hiking (proxy) · pre-ECB · US recession|
|[2018-10-24](case_paths.html#Continue-3)|−5.45%|−8.60%|+2.09%|−0.23%|−0.69%|−0.89%|Fed hiking · ECB hold · US expansion · 2018-07-06 · US and China implement tariff lists [source](https://www.piie.com/sites/default/files/documents/trump-trade-war-timeline.pdf)|
|[1941-10-16](case_paths.html#Continue-3)|−4.01%|−8.50%|+1.98%|−3.13%|−2.30%|−5.32%|Fed hold (proxy) · pre-ECB · US expansion|
|[1966-08-26](case_paths.html#Continue-3)|−4.03%|−8.60%|+1.32%|+1.90%|−1.96%|−4.20%|Fed hiking (proxy) · pre-ECB · US expansion|

### Much worse

![Much worse comparisons](cases/Worse.png)

|Historical close|Before · 5d|Before · 20d|+5|+20|End|Low|Context|
|---|---:|---:|---:|---:|---:|---:|---|
|[2002-06-24](case_paths.html#Worse-1)|−4.19%|−8.41%|−2.42%|−19.65%|−11.68%|−19.65%|Fed hold · ECB hold · US expansion · 2001-12-11 · Latest Fed cut [source](https://www.federalreserve.gov/monetarypolicy/openmarket.htm)|
|[2008-09-29](case_paths.html#Worse-1)|−8.34%|−13.75%|−4.48%|−23.27%|−18.75%|−23.27%|Fed cutting · ECB hiking · US recession · 2008-09-15 · Lehman Brothers files for bankruptcy [source](https://fraser.stlouisfed.org/timeline/financial-crisis)|
|[1932-03-31](case_paths.html#Worse-1)|−7.93%|−16.07%|−11.63%|−17.51%|−23.39%|−23.39%|Fed hold (proxy) · pre-ECB · US recession|
|[1931-09-14](case_paths.html#Worse-1)|−8.95%|−15.33%|−9.67%|−16.53%|−16.78%|−27.11%|Fed hold (proxy) · pre-ECB · US recession|
|[1974-08-14](case_paths.html#Worse-1)|−7.16%|−8.33%|−4.20%|−13.06%|−15.37%|−15.37%|Fed hiking (proxy) · pre-ECB · US recession|
|[1931-04-17](case_paths.html#Worse-2)|−4.43%|−12.66%|−2.80%|−8.20%|−21.17%|−21.17%|Fed cutting (proxy) · pre-ECB · US recession|
|[1937-09-01](case_paths.html#Worse-2)|−5.22%|−8.28%|−4.04%|−11.85%|−31.07%|−31.07%|Fed hold (proxy) · pre-ECB · US recession|
|[1929-10-04](case_paths.html#Worse-2)|−5.35%|−9.99%|+7.36%|−20.14%|−25.76%|−38.36%|Fed hiking (proxy) · pre-ECB · US recession|
|[1930-09-29](case_paths.html#Worse-2)|−6.40%|−11.65%|−1.43%|−5.40%|−12.29%|−17.69%|Fed cutting (proxy) · pre-ECB · US recession|
|[1930-05-05](case_paths.html#Worse-2)|−7.19%|−10.02%|+4.83%|+5.22%|−13.58%|−13.58%|Fed cutting (proxy) · pre-ECB · US recession|
|[1940-05-13](case_paths.html#Worse-3)|−7.88%|−9.82%|−11.88%|−15.21%|−12.24%|−19.08%|Fed hold (proxy) · pre-ECB · US expansion|
|[1987-10-16](case_paths.html#Worse-3)|−9.12%|−10.21%|−12.20%|−13.11%|−17.93%|−20.47%|Fed hiking (proxy) · pre-ECB · US expansion · 1987-10-19 · 3d later · Black Monday equity crash [source](https://www.federalreservehistory.org/essays/stock-market-crash-of-1987)|
|[2020-02-27](case_paths.html#Worse-3)|−11.69%|−9.00%|+1.52%|−11.71%|−7.29%|−24.89%|Fed cutting · ECB cutting · US expansion · 2020-01-31 · UK leaves the EU [source](https://commonslibrary.parliament.uk/research-briefings/cbp-7960/)|
|[1970-04-28](case_paths.html#Worse-3)|−5.99%|−10.44%|−2.08%|−13.68%|−5.97%|−13.68%|Fed cutting (proxy) · pre-ECB · US recession|
|[1962-05-11](case_paths.html#Worse-3)|−5.42%|−7.73%|+1.87%|−7.71%|−16.49%|−16.49%|Fed hiking (proxy) · pre-ECB · US expansion|
