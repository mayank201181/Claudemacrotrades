## Against consensus

**Consensus beat C02 on holdout MAE and RMSE for all three CPI measures.** The headline win against the naïve basket in [C02](../results.md) did not carry over. For 27 months with quotes by the same two-day cutoff, model and consensus RMSE were **0.186 vs 0.123pp** on headline and **0.209 vs 0.120pp** on core. **Services is too thin to judge in real time** with just one pre-release quote.

**The November headline call is 3.87% against 3.7%** on the [14 December calendars](../results.md#cpi--wednesday-16-december). When C02 was 0.10 to just under 0.20pp above consensus in the holdout, headline printed above consensus **0/7** times, in line four times and below three. At the two-day cutoff the result was **0/5**, with four in line. Across the full archive it was **7/26**, including 12 ties. That leaves seven upside and seven downside surprises. There is little basis for calling a miss in either direction from this gap alone.

[Monthly CPI comparison](holdout.svg) · [Full monthly CSV](monthly.csv) · [Split and threshold tables](scorecard.md) · [Scores](scores.csv) · [Timing tests](timing_sensitivity.csv) · [Replication](code/README.md)

<details>
<summary><strong>View all 34 CPI months with gaps, surprises and pre-release coverage</strong></summary>

![Monthly headline, core and services CPI comparisons](holdout.svg)

</details>

### Holdout from January 2024

Each pair shows **model / consensus** on identical months. Errors are in pp except claimant change in thousands. **Pre** counts months with a timestamped pre-release quote. Other expectations come from later archives. **Exact** compares one-decimal prints. **Direction** requires an unrounded absolute gap of at least 0.05. A print at consensus counts as a miss.

<!-- begin holdout -->
| Target | n | Pre | MAE | RMSE | DM p | Exact | Direction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 34 | 27 | 0.139 / 0.097 | 0.179 / 0.127 | 0.067 | 20.6% / 32.4% | 6/19 (31.6%) |
| Core CPI | 34 | 27 | 0.151 / 0.106 | 0.208 / 0.128 | 0.070 | 32.4% / 20.6% | 11/28 (39.3%) |
| Services CPI | 31 | 1 | 0.213 / 0.155 | 0.304 / 0.205 | 0.184 | 12.9% / 9.7% | 8/27 (29.6%) |
| Regular pay 3m | 33 | 20 | 0.098 / 0.094 | 0.129 / 0.171 | 0.363 | 42.4% / 42.4% | 14/25 (56.0%) |
| LFS unemployment | 33 | 26 | 0.089 / 0.079 | 0.126 / 0.115 | 0.401 | 45.5% / 42.4% | 5/13 (38.5%) |
| Claimant change | 34 | 26 | 15.150 / 17.056 | 24.359 / 28.619 | 0.272 | 0.0% / 0.0% | 22/34 (64.7%) |
<!-- end holdout -->

The unadjusted two-sided DM tests favour consensus on headline and core at 10%. After adjusting across all six targets, both q-values are 0.211. Core matched more one-decimal prints but made larger errors. In April 2025 C02 called 3.10% against a 3.6% consensus and a 3.8% print. Excluding flat surprises leaves 6/12 correct for headline, 11/23 for core and 8/24 for services.

### Larger CPI disagreements

The mean is **actual minus consensus**, including calls in both directions. Gap thresholds use absolute values in pp. Binomial p-values are two-sided against 50%. The 0.20pp samples are too small to establish a directional effect.

<!-- begin gaps -->
| Target | Gap ≥ | n | Hits / n | Flat | Mean surprise | Binomial p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline CPI | 0.10 | 12 | 3/12 (25.0%) | 5 | −0.058 | 0.146 |
| Headline CPI | 0.20 | 1 | 0/1 (0.0%) | 0 | +0.200 | 1.000 |
| Core CPI | 0.10 | 16 | 8/16 (50.0%) | 2 | +0.031 | 1.000 |
| Core CPI | 0.20 | 2 | 0/2 (0.0%) | 1 | +0.100 | 0.500 |
| Services CPI | 0.10 | 17 | 5/17 (29.4%) | 1 | −0.029 | 0.143 |
| Services CPI | 0.20 | 6 | 2/6 (33.3%) | 0 | +0.050 | 0.688 |
<!-- end gaps -->

Core (3.08% vs 2.9%) and services (3.93% vs 3.8%) also sit in the [positive 0.10 to <0.20pp band](current_band.csv). In that band core printed above consensus 5/9 times in the holdout and services 0/4. Consensus had lower headline and core RMSE over 2012–26 with and without May 2020–December 2021.

<details>
<summary><strong>Evidence limits and source conflicts</strong></summary>

- The [locked selection](definitions.md) uses the latest eligible pre-release capture where possible. The full panel has 133 such quotes among 904 paired observations. Most early expectations come from retrospective archives. Git clocks cannot prove the original publication time. The public feeds disclose little about poll membership. The 2024–26 forecasts were already scored against naïve benchmarks. No model was refitted.
- Services has no usable development survey and lacks January 2024 and April–May 2026. Of 31 matched months, 25 use TradingView, four a post-print FinancialJuice wire, one reported consensus and one Myfxbook pre-release snapshot. In April 2024 TradingView gives 5.5% versus 5.4% in a [market preview](https://github.com/kikicat20180901/data_filter/blob/a45469b896d2333d6d598e2b08d1d540b51b061b/news_project/news_data/GBP_20240522.csv#L2). October 2026 Myfxbook moved from 3.9% at the two-day cutoff to 3.8% before release.
- Regular pay beats consensus on holdout RMSE but loses on MAE. A disputed June 2024 expectation accounts for 66% of consensus squared error. Investing.com records 4.6%, TradingView 5.4% and the print was 5.4%. The [early quote for September 2026 pay](https://github.com/QuarkFX/forex-economic-calendar/blob/bb46855a6bddd8fc590b0088d404bf58319dc2ef/output/myfxbook_thisweek.json) was 2.9 with no percent sign. The timing check treats this as 2.9%. It became 3.6% before release. Claimant change loses its RMSE advantage on pre-release observations. Labour series inherit [C02 vintage limits](../definitions.md).
- [Observations](observations.csv) retain disagreements. [Source pins](sources.csv), [release clocks](events.csv), [verification](checks.csv) and the [original ledger receipt](../receipt.json) document the comparison.

</details>

### Sources wanted

An independently timestamped Reuters, Bloomberg or MNI survey history with services medians, contributor counts and cutoff times would be most useful. Direct survey, FT and squawk archives were outside the allowed hosts. Dukascopy and the Bank of England Market Participants Survey pages checked returned HTTP 403. Yahoo Finance search returned 429. The mukuvi/macrodesk archive returned 503 and maxisoft-data/economy-calendar was unavailable. None was used to fill missing months.
