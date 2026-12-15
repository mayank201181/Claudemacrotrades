# Foreign flows into US equity funds

**A68 · 15 December 2026, Singapore · DESCRIPTIVE ONLY**

## PRIOR RESEARCH

**The literature supports two competing channels.** New foreign subscriptions can support the destination currency. After foreign stocks outperform, existing investors may sell some gains and repatriate the proceeds. [Hau and Rey](https://www.nber.org/papers/w9398) and [Camanho, Hau and Rey](https://doi.org/10.1093/rfs/hhac023) establish why both can coexist. [Froot and co-authors](https://doi.org/10.1016/S0304-405X%2800%2900084-2) document persistent flows that chase past returns. We can skip proving that the mechanism exists. We still need to establish which way causation runs and what remains after publication.

**The closest public FX test differs in construction.** [EPFR](https://isimarkets.com/quants-corner/fund-flows-as-currency-allocator-predicting-the-fall-of-the-dollar/) ranked G10 currencies on four weeks of subscriptions relative to assets in multi-market funds. It reports outperformance through 2019. Its inputs are proprietary. I found no open replication that establishes a dollar cutoff for this offshore basket. [IMF work on nowcasting](https://doi.org/10.5089/9781513554495.001) gives a separate reason to test whether flows help anticipate official data, even with no currency forecast value.

**The FX amount remains unobserved.** [BIS research](https://www.bis.org/publications/bulletin-123-investment-funds-de-facto-currency-risk-exposure) finds time-varying equity hedge ratios. Creations can settle in kind and the investor may hold dollars already. [MUFG](https://www.mufgresearch.com/fx/fx-weekly-23-march-2026/) reports that Japanese investment trusts bought ¥21.2tn of foreign equities in the 26 months after NISA expansion versus ¥8.5tn over the preceding 26 months. Those totals span destinations and account types. Fixed weekly thresholds therefore face both a coverage problem and a structural break. See [prior_research.csv](prior_research.csv) for the evidence and its limits.

## Decision

Keep this as a way to read the week. Give it **zero weight in a DXY entry, exit or position size**. A strong month for subscriptions can coexist with a weak last week. The four-week average ranks at the 89th percentile, even after the latest week's outflow at the 4th percentile. The one-week forecast improvement vanishes on dates where the signal and all delayed alternatives can compete. The first plausibly tradable full week has higher forecast error.

That verdict applies to the **observable slice**. The 43 dedicated mandates cover $72.60bn, about 4.54% of the supplied $1.6tn benchmark. Irish UCITS account for 93.8% of unhedged assets. The study cannot reject a signal in the missing 95% or identify the ultimate buyers. A stronger test would require broader subscriptions with timestamped first disclosures and a new prospective sample.

| Through 14 Dec 2026 | Unhedged US, $bn | Hedged US, $bn | US mandates, $bn | Global gross, $bn | Global US share, $bn |
|---|---:|---:|---:|---:|---:|
| Japan | 4.296 | 0.613 | 4.908 | 2.510 | 1.576 |
| Irish UCITS | 64.831 | 2.859 | 67.690 | 50.359 | 34.100 |
| Covered | 69.127 | 3.471 | 72.598 | 52.869 | 35.676 |

Totals use unrounded figures. Hedged classes are 4.78% of US mandates, 12.48% in Japan and 4.22% in Europe. For assets the global column uses the latest known November weights at the study date. Historical flows apply weights only from the first-use dates. Korea, Taiwan, Canada, Australia and other markets including Hong Kong have no qualified daily USD series. A missing row never means zero demand.

### Last complete Friday

| Week ending 11 Dec 2026 | Flow, $m | Percentile | z | Four-week mean, $m | Mean percentile | Mean z |
|---|---:|---:|---:|---:|---:|---:|
| Japan | +11.0 | 74.0 | +0.44 | +21.4 | 91.3 | +1.63 |
| Europe | −174.3 | 3.9 | −1.21 | +222.4 | 89.1 | +1.10 |
| Unhedged | −163.4 | 3.7 | −1.16 | +243.8 | 89.1 | +1.16 |
| Hedged | −23.1 | 10.8 | −0.58 | +7.3 | 66.3 | +0.14 |
| Global US share | +126.1 | 73.5 | +0.22 | +278.6 | 89.3 | +1.50 |

The last four unhedged weeks were +236, +280, +623 and −163 million dollars. All four were below the reference $900m cutoff. That cutoff captured 132 of 139 paired weeks in the recent window. It has little power to distinguish weeks in this universe. On 14 December the daily flow was +$29.6m, around the 77th percentile.

## Design lock and comparability

[Definitions](definitions.md) were hashed before inspecting DXY outcomes on 15 December at 10:44 SGT. SHA-256 is `1179b1f22d5a484e8a90f843ea16c72016c0768241e2133025a883c5a8bbf04a`. Seed 20261215. The hash fixes the design. Constituent selection used source availability and field checks. Three further Japanese listings confirmed after the sample lock stay out. Five global classes are a separate descriptive panel. Additional historical country weights for that panel were collated after the lead tests. They enter none of the tested forecasts or headline totals.

The benchmark is the supplied account of Nomura FX Insights, “USD: Relationship with US foreign equity flows”, 15 December 2026. Its Bloomberg constituent history, exact calendar, hedge mix and outlier rule were unavailable. The comparison below applies the stated rules to a different basket. The coincidence of 139 paired observations does not establish identical dates. From 5 April 2024 to 11 December 2026 there are 141 Friday labels. Missing exact NY FX on two Christmas weeks removes two pairs. From 15 July 2016 there are 544 weekly labels, 535 usable totals and 534 paired changes. The first label has no preceding index close in this panel.

## Replication on the same week

| Question | Nomura, supplied | Covered funds, Apr 2024 onward | Longest panel |
|---|---|---|---|
| DXY down when flow < $0.9bn | 30/50, 60.0%, p=.203 | 63/132, 47.7%, p=.664 | 243/527, 46.1%, p=.081 |
| DXY up when flow > $3.1bn | 12/19, 63.2%, p=.359 | No qualifying weeks | No qualifying weeks |
| Four-week mean vs DXY level | Tracks qualitatively | r=.402, n=133 | r=.275, n=505 |
| 26-week regressions | 23 negative slopes out of 113 | 7 nonpositive out of 64 | 118 nonpositive out of 286 |
| Mean zero after positive-slope and outlier filters | +$1.2bn | +$0.067bn, n=55 | +$0.008bn, n=150 |

P-values are our two-sided exact binomial calculations against 50%, including for the two published counts inferred from their rounded percentages. Strict comparisons, flat returns count as misses. Even the largest covered week was $1.454bn. A level correlation can reflect common trends. Same-week weekly flow versus DXY return gives only r=.190 on the 139 observations.

**Thresholds estimated without reading returns.** On the first half take the 50/139 and 120/139 flow quantiles, matching the published tail frequencies. Count direction only on the second half. The early period's nominal scale does not carry forward as the basket grows.

| Calibration and test | Low cutoff, $bn | DXY down in test | High cutoff, $bn | DXY up in test |
|---|---:|---|---:|---|
| Recent 69 / 70 | +0.1115 | 9/26, 34.6%, p=.169 | +0.4717 | 4/8, 50.0%, p=1 |
| Longest 267 / 267 | −0.0078 | 37/79, 46.8%, p=.653 | +0.0850 | 64/127, 50.4%, p=1 |

**No defensible breakeven band.** Fit weekly percentage change on unhedged USD billions with an intercept. The zero is −intercept/slope. Require 26 uninterrupted calendar weeks. Two gaps eliminate 52 of 116 possible recent windows. Across 64 complete windows the mean zero is +$144m, median +$137m and range −$866m to +$3,505m. Across 57 positive slopes alone the mean is +$168m, median +$149m and interquartile range −$189m to +$300m. Apply a 1.5-IQR fence beyond those quartiles to get the comparison in the table. The full history's unfiltered mean is +$27m with a range of −$45.55bn to +$17.44bn. The median conditional on a positive slope is +$9m. Near-zero slopes and sign selection make the ratio unstable. The UI leaves both local cutoffs empty.

Including hedges gives 63/133 down below $0.9bn (47.4%, p=.603), no high weeks, one nonpositive slope out of 64 and a trimmed mean of +$88m. Recent first-half cutoffs of +$124m and +$505m give 10/26 down and 3/7 up. On the long panel the fixed low hit rate is 243/528, the fitted low and high give 39/75 and 71/130, and the trimmed mean is +$16m. The verdict is unchanged.

## Does flow lead DXY?

Use Friday t's flow, SPX return, VIX change and change in the two-year US yield less the simple mean of euro AAA and Japanese yields. This is the available desk subset of G10. The target is the single week ending t+h. Expand from 26 complete training rows, using only target dates through the forecast origin. Score target dates from January 2025. Errors are percentage points of DXY return. Incremental R² is one minus the ratio of forecast error sums of squares to the controls-only model.

| Target | n | RMSE with flow | Controls alone | Incremental R² | Direction hit | Controlled β | HAC p | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| +1 | 100 | 0.9090 | 0.9114 | +0.52% | 55% | +0.510 | .092 | .737 |
| +2 | 100 | 0.8913 | 0.8884 | −0.66% | 45% | +0.099 | .722 | .961 |
| +4 | 100 | 0.8604 | 0.8563 | −0.95% | 39% | +0.025 | .913 | .961 |

The full model's one-week RMSE gain is about **0.24 basis points**. Direction refers to the whole model. β is the ex-post controlled slope on the scored weeks in percentage points per $bn. Bartlett HAC with four calendar lags is used for its p-value. Coefficients for the actual forecasts use expanding training data only. A T+1 release can arrive after part of the next week's return has elapsed. With final-vintage histories even this small gain is optimistic as a trading estimate.

### Matched placebos

Every comparison uses identical training and scoring eligibility for real flow, 999 shuffled sequences and 999 shifts drawn with replacement from 26 through 52 weeks. A draw uses one entire lagged sequence without wrapping. Missing any of the 27 possible delays removes a row for all models. Christmas gaps therefore remove long runs. The +1 matched target dates run from 10 January 2025 to 26 June 2026. The smaller sample omits the latest rates episode.

| Target | n | Matched incremental R² | Shuffles at least as good | Delays at least as good | Distinct delays at least as good |
|---|---:|---:|---:|---:|---:|
| +1 | 50 | −4.04% | 960/999, 96.1% | 743/999, 74.4% | 20/27 |
| +2 | 50 | −2.26% | 855/999, 85.6% | 497/999, 49.7% | 14/27 |
| +4 | 50 | −1.14% | 692/999, 69.3% | 342/999, 34.2% | 9/27 |

The one-week matched RMSE is 1.1976 against 1.1741. Count ties as beats and add one to both numerator and denominator for inference. Primary placebo p-values are .961 and .744. Even the matched positive slope's unadjusted p=.016 becomes q=.368, while its forecasts worsen. Including hedges gives +0.15% full and −3.82% matched at +1. Then 955/999 shuffles and 704/999 delays match or win.

The predeclared grid reports 77 rows including missing cells. Benjamini–Hochberg adjusts all 24 finite lead and placebo p-values across horizons, baskets and samples. No cell clears both placebo gates with incremental forecast value. The independent QR implementation agreed on 142 deterministic figures across 26 rows within 3.5 × 10⁻¹² using the same weekly input. Independent draws gave .966 and .749. There is no independent source reconstruction, time-stamped vintage backtest, regime-block correction, SPA or deflated Sharpe test. No allocation rule is proposed.

## What else could explain the results?

**Performance chasing.** Four weekly lags each of SPX and DXY jointly explain 2.07% of flow variation over 509 weeks. The SPX block has p=.308 and the DXY block p=.250. This gives little evidence of systematic chasing over those horizons. It leaves same-day responses and price impact unresolved.

| Contemporaneous split | n | Flow vs DXY return r | Fitted zero, $bn |
|---|---:|---:|---:|
| SPX up | 297 | .084 | +0.555 |
| SPX down | 215 | .107 | −0.445 |
| Both down | 76 | .268 | +0.767 |
| Both up | 134 | .001 | −401.188 |
| Opposite | 299 | .006 | +2.132 |
| SPX down, USD up | 139 | .025 | −9.279 |
| SPX up, USD down | 160 | .109 | +2.162 |
| Large spread move aligned with USD | 117 | .046 | −0.674 |
| Remaining spread sample | 188 | .102 | +0.172 |
| Weeks ending 18 Sep to 11 Dec 2026 | 13 | .157 | −1.424 |

The implausible both-up zero shows how division by a small slope can mislead. These splits condition on contemporaneous outcomes, so they cannot provide ex-ante filters. Rates weeks require the absolute spread change to meet or exceed its prior 52-week median and move with DXY. From 11 September to 11 December DXY rose 6.45%, SPX fell 7.72%, the spread widened 23.64bp and cumulative unhedged buying was $1.975bn. The breakeven changes sign under the rates filter. The spread is an observed rates proxy and does not measure the probability of a Fed hike.

**November.** The covered basket added $27m and $114m on 6 and 9 November (76th and 95th daily percentiles), then $93m and $267m on 24 and 25 November (93rd and 99th). Same-date SPX returns were +0.32%, +2.35%, −0.50% and −0.25%. The second pair fits a dip-buying account. Asia valuations, creation orders and later settlement dates make any claim about intraday intent unsafe.

**Origin currencies.** Japan versus USDJPY is r=−.077 contemporaneously and −.061 next week (534 each). The signs run against a simple local-currency selling story. Europe versus EURUSD is −.074 and −.064 (543 each). The sign is consistent with selling euros, but Irish domicile says little about the funding currency. USDKRW, USDTWD, USDCAD and AUDUSD have zero eligible origin pairs. No substitution of market turnover or custody changes.

## Official flows and TIC nowcast

| Comparison | n | Correlation | Same sign |
|---|---:|---:|---:|
| Japan vs MOF foreign equities and funds, weekly | 534 | .051 | 51.5% |
| Unhedged total vs first TIC, monthly | 98 | .309 | 56.1% |
| Same dates vs revised TIC | 98 | .319 | 53.1% |
| All available months vs revised TIC | 113 | .321 | 52.2% |

MOF's largest absolute misses were 10 July 2020 (proxy −$0.6m vs −$34.03bn), 2 May 2025 (+$26.3m vs +$17.63bn) and 1 May 2026 (+$21.7m vs −$15.44bn). The official population covers destinations and institutions absent here. In July 2020 deposit takers sold ¥4,787.8bn while trust managers bought ¥650.1bn. In May 2025 all sectors sold ¥423.7bn while managers bought ¥398.7bn. In May 2026 banks' trust accounts sold ¥3,383.9bn against managers' +¥614.6bn. Those monthly offsets illustrate the scope problem. They cannot identify an individual week's cause. Korean settlement and custody data remain unverified.

The largest first-print TIC misses were June 2026 (+$1.44bn vs +$181.4bn), June 2025 (−$0.28bn vs +$163.1bn) and August 2026 (+$0.20bn vs +$153.9bn). The corresponding revised private-sector purchases alone were $145.7bn, $118.0bn and $127.9bn. Direct investors, foreign official accounts, purchases of US fund shares and custody channels all sit outside this narrow measure. These differences do not identify which investors drove each miss.

| First-release target from 2025 | n | RMSE, flow / last published | MAE, flow / last published |
|---|---:|---:|---:|
| Month-end, $bn | 20 | 82.33 / 94.64 | 63.93 / 83.17 |
| Day 15, $bn | 21 | 79.45 / 89.23 | 63.04 / 75.93 |

Month-end RMSE improves by 13.0% relative to the last release. An intercept can capture mean reversion against that weak benchmark. With 20 scored months and substantial residual error, this merits monitoring only. The study did not test incremental value versus a rolling mean. [Methods and sources](methods.md) give release cutoffs, revisions, cash-flow conventions, calendar exceptions and provenance.
