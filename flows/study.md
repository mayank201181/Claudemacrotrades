# Foreign flows into US equity funds

**A68 follow-up 1 · 15 December 2026, Singapore · DESCRIPTIVE ONLY**

## PRIOR RESEARCH

**The literature supports two competing channels.** New foreign subscriptions can support the destination currency. After foreign stocks outperform, existing investors may sell some gains and repatriate the proceeds. [Hau and Rey](https://www.nber.org/papers/w9398) and [Camanho, Hau and Rey](https://doi.org/10.1093/rfs/hhac023) establish why both can coexist. [Froot and co-authors](https://doi.org/10.1016/S0304-405X%2800%2900084-2) document persistent flows that chase past returns. We can skip proving that the mechanism exists. We still need to establish which way causation runs and what remains after publication.

**The closest public FX test differs in construction.** [EPFR](https://isimarkets.com/quants-corner/fund-flows-as-currency-allocator-predicting-the-fall-of-the-dollar/) ranked G10 currencies on four weeks of subscriptions relative to assets in multi-market funds. It reports outperformance through 2019. Its inputs are proprietary. I found no open replication that establishes a dollar cutoff for this offshore basket. [IMF work on nowcasting](https://doi.org/10.5089/9781513554495.001) gives a separate reason to test whether flows help anticipate official data, even with no currency forecast value.

**The FX amount remains unobserved.** [BIS research](https://www.bis.org/publications/bulletin-123-investment-funds-de-facto-currency-risk-exposure) finds time-varying equity hedge ratios. Creations can settle in kind and the investor may hold dollars already. [MUFG](https://www.mufgresearch.com/fx/fx-weekly-23-march-2026/) reports that Japanese investment trusts bought ¥21.2tn of foreign equities in the 26 months after NISA expansion versus ¥8.5tn over the preceding 26 months. Those totals span destinations and account types. Fixed weekly thresholds therefore face both a coverage problem and a structural break. See [prior_research.csv](prior_research.csv) for the evidence and its limits.

## Result

**DESCRIPTIVE ONLY.** No lead clears the predeclared gate. The widest observable panel covers **$92.31bn, 5.77%** of the supplied $1.6tn comparator. This tests a narrow Japanese and European sample. It cannot establish or refute the result for Nomura’s much broader universe. Data through 14 December 2026, last completed week 11 December. “Broad” means the full observed two-origin research panel.

| US-only AUM in USD bn | Japan | Europe | Total | Unhedged | Hedged | Hedge share | % of $1.6tn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Previously covered | 4.91 | 67.69 | 72.60 | 69.13 | 3.47 | 4.78% | 4.54% |
| Repeatable sources | 16.80 | 68.07 | 84.87 | 80.79 | 4.08 | 4.81% | 5.30% |
| All eligible history | 24.25 | 68.07 | 92.31 | 88.23 | 4.08 | 4.42% | 5.77% |

The 81 dedicated US share classes have 65 unhedged and 16 hedged histories. In Japan those assets are $23.39bn and $0.86bn respectively. In Europe they are $64.85bn and $3.22bn. Ten additional global classes have $56.20bn gross and $37.56bn of US exposure using weights available on 14 December. Both headline flows and the coverage numerator exclude global funds. Other origins remain unmeasured. No scaling to the benchmark.

One previously downloaded Japan history can enter the historical grid only. Its absence from refreshes explains why the Drivers replay differs. The week of 11 December shows −$0.102bn and a four-week average of +$0.310bn in research, compared with −$0.15bn and +$0.27bn on the repeatable panel. For 6–9 and 24–25 November the observable broad unhedged sums were +$0.154bn and +$0.379bn. Valuation labels do not identify order times or buyer intent.

We registered 41 optional MUFG histories. The local robots requests returned 403, so no direct inception downloads were attempted after refusal. The runner remains untested. Thirteen third-party asset series lack paired verified NAVs. No extrapolation or forward capture enters the study. The daily UCITS pilot uses SPY5 and SPYL, which already have full histories. Further classes await permission or suitable paired data. See [methods](methods.md).

## Design and matching

[Original rules](definitions.md) SHA-256 `1179b1f22d5a484e8a90f843ea16c72016c0768241e2133025a883c5a8bbf04a`. [Follow-up rules](definitions_followup.md) SHA-256 `73e6f68e5867783c9c2244df041e9eda252d701003f7f0e89761f7c5ed50c7f8`. Locked constituent file SHA-256 `b586c36b2fd6360c6933c4dca6edeb343a34646c1a3406ddd70febaa7c45b454`. Seed 20261215. We locked definitions and the panel before examining new results. This reuses the 2025–26 holdout from the first study. It is a retrospective walk-forward with latest issuer files. No point-in-time release archive was available. A separate implementation checked all 175 rows against 1,203 numerical comparisons.

DX-Y.NYB on the Drivers clock matches the former Macrosights source on 2,622 common daily prices and all 527 comparable weekly returns. Maximum change on comparable returns was 0 bp, with no sign changes. Eight missing required closes remain blank. Four were from April 2024 onward. That leaves 137 of 141 recent weekly levels, 133 weekly returns and 131 observations paired with flows. A missing price removes both adjacent returns. A missing FX conversion also removes that flow week. Strict 26-consecutive-week windows are particularly sensitive to these gaps. We never bridge a missing observation or use a different vendor to plug it.

## 3(a) Same-week DXY

Nomura reported 30/50 down below $0.9bn, 12/19 up above $3.1bn and $1.2bn breakeven after filtering. Entries below show successes/observations, direction hit rate and two-sided exact binomial p against 50%. The first half determines the 50/139 and 120/139 flow quantiles with no use of returns to optimise thresholds. The second half alone scores those fitted cutoffs. All cash amounts are in USD bn.
### Unhedged

| Panel | Below 0.9 | Above 3.1 | Fit low / high | Test low | Test high |
|---|---:|---:|---:|---:|---:|
| Broad Apr 2024+ | 59/125 · 47.2% · 0.592 | n = 0 | 0.189 / 0.546 | 8/23 · 34.8% · 0.210 | 3/7 · 42.9% · 1.000 |
| Broad 2016+ | 234/512 · 45.7% · 0.057 | n = 0 | -0.011 / 0.087 | 27/61 · 44.3% · 0.443 | 76/141 · 53.9% · 0.400 |
| Japan Apr 2024+ | 61/131 · 46.6% · 0.485 | n = 0 | 0.074 / 0.151 | 16/36 · 44.4% · 0.618 | 1/1 · 100.0% · 1.000 |
| Japan 2019+ | 178/395 · 45.1% · 0.056 | n = 0 | -0.001 / 0.025 | 6/14 · 42.9% · 0.791 | 73/145 · 50.3% · 1.000 |

### Including hedged US mandates

| Panel | Below 0.9 | Above 3.1 | Fit low / high | Test low | Test high |
|---|---:|---:|---:|---:|---:|
| Broad Apr 2024+ | 59/125 · 47.2% · 0.592 | n = 0 | 0.213 / 0.591 | 12/28 · 42.9% · 0.572 | 2/5 · 40.0% · 1.000 |
| Broad 2016+ | 234/512 · 45.7% · 0.057 | n = 0 | -0.008 / 0.093 | 29/64 · 45.3% · 0.532 | 78/142 · 54.9% · 0.275 |
| Japan Apr 2024+ | 61/131 · 46.6% · 0.485 | n = 0 | 0.079 / 0.148 | 18/38 · 47.4% · 0.871 | 3/3 · 100.0% · 0.250 |
| Japan 2019+ | 178/395 · 45.1% · 0.056 | n = 0 | -0.001 / 0.045 | 9/23 · 39.1% · 0.405 | 65/113 · 57.5% · 0.132 |

### 26-week breakeven estimates

| Panel | N | Slope ≤0 | Raw mean | Positive median | Positive mean | Kept | Trimmed mean | 4w vs DXY level r |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Broad Apr 2024+ | 14 | 3 | 0.256 | 0.403 | 0.713 | 9 | 0.436 | 0.464 |
| Broad 2016+ | 181 | 83 | 1.538 | -0.003 | 1.732 | 85 | -0.003 | 0.335 |
| Broad Apr 2024+ + hedges | 14 | 1 | 0.823 | 0.434 | 0.932 | 11 | 0.551 | 0.448 |
| Broad 2016+ + hedges | 181 | 77 | 0.509 | 0.006 | 0.624 | 91 | 0.025 | 0.329 |
| Japan Apr 2024+ | 14 | 14 | 0.025 | — | — | 0 | — | 0.547 |
| Japan 2019+ | 129 | 113 | -0.009 | -0.058 | -0.428 | 12 | -0.035 | 0.377 |
| Japan Apr 2024+ + hedges | 14 | 10 | 0.160 | 0.287 | 0.295 | 4 | 0.295 | 0.585 |
| Japan 2019+ + hedges | 129 | 76 | 0.014 | -0.018 | -0.056 | 45 | -0.008 | 0.328 |

The last column compares a smoothed flow to an index level. It cannot establish a lead. The trimmed column drops nonpositive slopes and applies a 1.5 IQR filter. The recent broad result rests on nine overlapping windows. All 14 recent Japan slopes are nonpositive. No desk breakeven band is supported.

## 3(b), (e), (g) Controlled forecasts and placebos

Each target is the **single weekly return** ending at the stated offset. Controls are t-week S&P return, VIX point change and the change in US two-year yield less the euro AAA/Japan two-year average. Primary USDJPY uses the US–Japan spread. Expanding fits require 26 past complete cases with targets known by t. The sample starts in 2016 for broad and 2019 for Japan. Spread controls start in 2020. Score target weeks from 2025. Friday’s full information may be published later, making the +1 horizon partly elapsed.

ΔR² = 1 − forecast MSE with flow / controls-only MSE. Hit is directional accuracy of the augmented model. β gives percentage points of target return per $1bn of flow fitted on scored rows, with calendar HAC(4) p. The final three columns compare the same model on common dates with 999 shuffled histories and 999 lags drawn from 26–52 weeks without wrapping. Shown are matched ΔR² and the fractions beating or tying the real signal. There are only 27 distinct lags. Christmas gaps plus the lag requirement concentrate matched observations earlier in the holdout. Each row uses the same dates for its two competing forecasts.
### Unhedged

| Panel / target / offset | n | Hit | RMSE % flow / control | ΔR² | β | p | Matched n | Matched ΔR² | Shuffled | Delayed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Broad DXY t+1 | 92 | 52.2% | 0.9274 / 0.9274 | 0.01% | 0.482 | 0.159 | 46 | -4.11% | 95.8% | 82.0% |
| Broad DXY t+2 | 92 | 43.5% | 0.9035 / 0.9009 | -0.58% | 0.097 | 0.772 | 44 | -1.68% | 79.2% | 61.0% |
| Broad DXY t+4 | 92 | 39.1% | 0.8718 / 0.8673 | -1.04% | 0.052 | 0.826 | 42 | -1.20% | 68.5% | 42.1% |
| Japan DXY t+1 | 92 | 51.1% | 0.9278 / 0.9274 | -0.09% | -1.294 | 0.264 | 46 | 2.58% | 4.9% | 7.0% |
| Japan DXY t+2 | 92 | 51.1% | 0.8956 / 0.9009 | 1.17% | -3.185 | 0.011 | 44 | 2.90% | 3.6% | 25.0% |
| Japan DXY t+4 | 92 | 41.3% | 0.8713 / 0.8673 | -0.91% | -0.916 | 0.523 | 42 | 0.94% | 15.6% | 18.4% |
| Japan USDJPY t+1 | 100 | 56.0% | 1.1219 / 1.1198 | -0.37% | -1.479 | 0.441 | 50 | 2.17% | 7.3% | 22.2% |
| Japan USDJPY t+2 | 100 | 55.0% | 1.1026 / 1.1114 | 1.57% | -2.481 | 0.045 | 50 | -1.59% | 75.9% | 58.8% |
| Japan USDJPY t+3 | 100 | 51.0% | 1.0846 / 1.1030 | 3.31% | -3.382 | 0.039 | 50 | 2.74% | 5.5% | 15.3% |
| Japan USDJPY t+4 | 100 | 49.0% | 1.0903 / 1.0984 | 1.47% | -3.248 | 0.133 | 50 | 2.61% | 5.1% | 6.9% |
| Japan USDJPY (desk) t+1 | 100 | 55.0% | 1.1324 / 1.1311 | -0.23% | -1.131 | 0.566 | 50 | 2.65% | 5.1% | 22.2% |
| Japan USDJPY (desk) t+2 | 100 | 50.0% | 1.1068 / 1.1150 | 1.46% | -2.575 | 0.046 | 50 | -1.45% | 73.9% | 54.4% |
| Japan USDJPY (desk) t+3 | 100 | 50.0% | 1.0849 / 1.1063 | 3.84% | -3.341 | 0.041 | 50 | 3.06% | 4.2% | 15.3% |
| Japan USDJPY (desk) t+4 | 100 | 50.0% | 1.0887 / 1.0975 | 1.60% | -3.506 | 0.101 | 50 | 3.12% | 3.7% | 3.1% |

### Including hedges

| Panel / target / offset | n | Hit | RMSE % flow / control | ΔR² | β | p | Matched n | Matched ΔR² | Shuffled | Delayed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Broad DXY t+1 | 92 | 51.1% | 0.9284 / 0.9274 | -0.21% | 0.334 | 0.294 | 46 | -3.78% | 94.9% | 74.5% |
| Broad DXY t+2 | 92 | 45.7% | 0.9032 / 0.9009 | -0.52% | 0.056 | 0.863 | 44 | -1.65% | 79.0% | 55.6% |
| Broad DXY t+4 | 92 | 38.0% | 0.8723 / 0.8673 | -1.14% | 0.018 | 0.938 | 42 | -1.64% | 75.9% | 41.8% |
| Japan DXY t+1 | 92 | 53.3% | 0.9294 / 0.9274 | -0.43% | -0.957 | 0.396 | 46 | 0.53% | 21.8% | 33.2% |
| Japan DXY t+2 | 92 | 48.9% | 0.8995 / 0.9009 | 0.30% | -2.718 | 0.030 | 44 | 2.24% | 7.4% | 33.5% |
| Japan DXY t+4 | 92 | 42.4% | 0.8701 / 0.8673 | -0.64% | -1.624 | 0.236 | 42 | -1.48% | 72.3% | 44.4% |
| Japan USDJPY t+1 | 100 | 50.0% | 1.1279 / 1.1198 | -1.44% | -1.267 | 0.414 | 50 | -1.54% | 75.3% | 62.4% |
| Japan USDJPY t+2 | 100 | 57.0% | 1.1100 / 1.1114 | 0.26% | -1.835 | 0.096 | 50 | -2.57% | 85.6% | 64.4% |
| Japan USDJPY t+3 | 100 | 52.0% | 1.0853 / 1.1030 | 3.19% | -2.926 | 0.081 | 50 | 1.91% | 7.9% | 18.8% |
| Japan USDJPY t+4 | 100 | 48.0% | 1.0899 / 1.0984 | 1.55% | -3.434 | 0.112 | 50 | 2.19% | 5.9% | 8.0% |
| Japan USDJPY (desk) t+1 | 100 | 48.0% | 1.1391 / 1.1311 | -1.42% | -0.963 | 0.543 | 50 | -1.45% | 75.6% | 62.4% |
| Japan USDJPY (desk) t+2 | 100 | 55.0% | 1.1133 / 1.1150 | 0.30% | -1.900 | 0.090 | 50 | -2.29% | 83.4% | 64.4% |
| Japan USDJPY (desk) t+3 | 100 | 51.0% | 1.0862 / 1.1063 | 3.61% | -2.878 | 0.088 | 50 | 2.35% | 6.5% | 18.8% |
| Japan USDJPY (desk) t+4 | 100 | 45.0% | 1.0885 / 1.0975 | 1.62% | -3.660 | 0.087 | 50 | 2.46% | 5.1% | 8.0% |

No controlled coefficient or placebo comparison passed the pooled Benjamini–Hochberg correction across 112 tests. The minimum q was 0.252. The broad +1 effect on full observations was +0.009% in incremental R², falling to −4.11% on matched dates. Japanese USDJPY coefficients were negative at all four offsets. At +4 the alternative desk control specification has low unadjusted placebo fractions but the direction is negative and adjusted evidence fails. Adding hedged funds leaves the decision unchanged.

### Per-currency alignment

| Origin and sample | Quote | n same / +1 | r same | r +1 |
|---|---:|---:|---:|---:|
| Japan 2016+ | USDJPY | 534 / 534 | -0.043 | -0.024 |
| Europe 2016+ | EURUSD | 543 / 543 | -0.074 | -0.064 |
| Korea 2016+ | USDKRW | 0 / 0 | — | — |
| Taiwan 2016+ | USDTWD | 0 / 0 | — | — |
| Canada 2016+ | USDCAD | 0 / 0 | — | — |
| Australia 2016+ | AUDUSD | 0 / 0 | — | — |
| Japan 2019+ | USDJPY | 409 / 408 | -0.050 | -0.030 |

The bilateral checks above use raw quote direction. A rise in EURUSD is a weaker dollar. The Japanese series is compared with USDJPY, where a rise is a stronger dollar. A zero count means no eligible origin series.

## 3(c) Reverse causality

Joint OLS of weekly flows on the previous four SPX and DXY weekly returns. The block tests do not establish that most flows chase either instrument.

| Panel | Block | n | Lag 1 | Lag 2 | Lag 3 | Lag 4 | Joint p | Model R² |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Broad | SPX | 477 | 0.0067 | -0.0023 | 0.0031 | 0.0036 | 0.408 | 1.8% |
| Broad | DXY | 477 | 0.0050 | -0.0045 | 0.0123 | 0.0264 | 0.237 | 1.8% |
| Japan | SPX | 373 | -0.0027 | -0.0022 | -0.0008 | -0.0003 | 0.191 | 2.6% |
| Japan | DXY | 373 | -0.0051 | -0.0036 | 0.0001 | 0.0017 | 0.363 | 2.6% |

## 3(d) Contemporaneous regimes

Rates-dominant weeks require the absolute spread move to meet the trailing 52-week median and its sign to match DXY. Splitting on the outcome makes these descriptive. A negative slope or one near zero makes its zero crossing unusable. That includes the broad rates-dominant sample. The mid-September subsample is too small for a stable 26-week estimate.

| Week type | Broad n | β | Zero crossing | Japan n | β | Zero crossing |
|---|---:|---:|---:|---:|---:|---:|
| SPX up | 286 | 0.1827 | 0.920 | 221 | -0.7626 | -0.201 |
| SPX down | 212 | 0.3755 | -0.592 | 174 | -1.8686 | 0.206 |
| both down | 75 | 0.7857 | 0.884 | 56 | -1.4334 | -0.374 |
| both up | 131 | -0.0558 | 10.240 | 97 | -0.1430 | 4.159 |
| opposite | 289 | -0.0218 | -2.237 | 240 | -0.9040 | -0.005 |
| SPX down USD up | 137 | 0.0459 | -16.050 | 118 | -0.1221 | 6.167 |
| SPX up USD down | 152 | 0.2548 | 3.103 | 122 | -1.1959 | -0.629 |
| rates | 114 | -0.0003 | 628.412 | 114 | -1.8742 | 0.145 |
| other | 179 | 0.1991 | 0.190 | 179 | -1.3878 | 0.044 |
| from Sep18 | 13 | 0.2824 | -1.489 | 13 | 1.5298 | -0.227 |

## 3(f) Official comparisons and nowcasts

Use first releases of TIC net purchases of US corporate shares. Japan MOF measures resident purchases of foreign equities and fund shares across destinations. The Japanese MOF check uses only the Japan component of each sample. US-equity TIC remains an all-foreign target in both samples.

| Panel | Official | n | r | Same sign | Largest absolute miss, proxy / official USD bn |
|---|---:|---:|---:|---:|---:|
| Broad | MOF | 534 | 0.053 | 53.9% | 2020-07-10 · 0.012 / -34.034 |
| Broad | KSD | 0 | — | — | Unavailable |
| Broad | TIC | 98 | 0.331 | 56.1% | 2026-06-30 · 1.767 / 181.400 |
| Japan | MOF | 408 | 0.130 | 57.1% | 2020-07-10 · 0.012 / -34.034 |
| Japan | TIC | 87 | 0.311 | 64.4% | 2026-06-30 · 0.467 / 181.400 |

Using all revised TIC observations gives r = 0.326 and 53.1% sign agreement on 113 broad months. Japan gives 0.245 and 63.2% on 87 months. The largest Japan weekly mismatches were 10 July 2020 (+$0.012bn against −$34.03bn), 2 May 2025 (+$0.070bn against +$17.63bn) and 1 May 2026 (+$0.036bn against −$15.44bn). MOF also covers destinations and institutions absent here. In July 2020 deposit takers sold ¥4,787.8bn while trust managers bought ¥650.1bn. In May 2025 all sectors sold ¥423.7bn while managers bought ¥398.7bn. In May 2026 banks' trust accounts sold ¥3,383.9bn against managers' +¥614.6bn. Those monthly offsets illustrate the scope problem. They cannot identify an individual week's cause. Korean settlement and custody data remain unverified.

The largest broad TIC misses were June 2026 (+$1.77bn against +$181.4bn), June 2025 (−$0.16bn against +$163.1bn) and August 2026 (+$0.51bn against +$153.9bn). The corresponding revised private-sector purchases alone were $145.7bn, $118.0bn and $127.9bn. Direct securities, US-domiciled vehicles and foreign official purchases are outside this sample. We cannot attribute the residuals to individual buyers.

### Walk-forward TIC errors in USD bn

| Panel | Cutoff | n | RMSE flow | RMSE last | MAE flow | MAE last |
|---|---:|---:|---:|---:|---:|---:|
| Broad | Month-end | 20 | 81.52 | 94.64 | 63.99 | 83.17 |
| Broad | Day 15 | 21 | 77.59 | 89.23 | 60.94 | 75.93 |
| Japan | Month-end | 20 | 81.26 | 94.64 | 67.63 | 83.17 |
| Japan | Day 15 | 21 | 77.58 | 89.23 | 66.93 | 75.93 |

The fitted nowcast beats last published value on these observations. The comparison is short, the errors are large and it does not test exchange-rate predictability. See [methods](methods.md) for the availability rules, revisions and source links.
