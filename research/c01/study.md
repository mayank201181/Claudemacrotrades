# C01 | Does a macro regime improve the same signal?

**NO EDGE under the frozen gate.** 0 PASS and 0 ISOLATED across 36,918 conditional keys. Among 24,759 with holdout observations, median incremental return was **−0.0037 ATR** and the change in stopped net EV was **−0.0042R**. Of 4,163 measured candidates, 75 cleared the economic, count and placebo screens. **None of those cleared Romano–Wolf.**

## PRIOR RESEARCH

**The unresolved question is whether a regime available at entry improves the same signal on the same market after costs.** Evidence for a diversified portfolio or a contemporaneous association cannot establish that increment over 5, 20 or 60 trading days.

- **Regimes.** [Ilmanen, Maloney and Ross](https://www.aqr.com/-/media/AQR/Documents/Journal-Articles/JPM-Exploring-Macro-Economic-Sensitivities.pdf) found style premia less sensitive to macro shocks than asset premia. [The Investment Clock](https://ks3-cn-beijing.ksyun.com/attachment/114caaf9991619a15e81a0a4b590837f) dated growth and inflation turns retrospectively. [Vincenz and Zeissler](https://doi.org/10.3905/jpm.2024.1.589) found out-of-sample gains from some macro tilts in a diversified factor portfolio. Most predictors added little.
- **Price.** The simple lookbacks revisit [time-series persistence](https://research-api.cbs.dk/ws/portalfiles/portal/58851003/time_series_momentum_lasse_heje.pdf), [frequency effects](https://www.naaim.org/wp-content/uploads/2013/10/00S_Momentum_Strategies_in_Futures_Markets_Nick_Baltas.pdf), [diversified trend](https://www.aqr.com/-/media/AQR/Documents/Insights/Journal-Article/AQR-JPM-Fall-2017.pdf) and [weekly reversal](https://scholarbank.nus.edu.sg/entities/publication/0501208f-8abc-4a18-b263-ad6bfc903a29). The single-market stop, next-open fill and unconditional comparator change the test.
- **Carry.** [Brunnermeier, Nagel and Pedersen](https://www.nber.org/system/files/working_papers/w14473/w14473.pdf) found crash exposure. [Menkhoff et al.](https://faculty.washington.edu/ss1110/IF/Sarno%20JF%20Carry%20Trade%20(1).pdf) linked returns to unexpected FX volatility. Neither establishes that a known VIX bucket improves a policy-rate sign.
- **Positioning.** [Mogford and Pain](https://www.bankofengland.co.uk/-/media/boe/files/quarterly-bulletin/2006/the-information-content-of-aggregate-data-on-financial-futures-positions.pdf) found little systematic lead. [Tornell and Yuan](https://onlinelibrary.wiley.com/doi/10.1002/fut.20511) found predictive peaks and troughs, but their dating procedure uses episode endpoints. [Dreesmann, Herberger and Charifzadeh](https://doi.org/10.1504/ijfmd.2023.129093) found isolated gains without a portfolio Sharpe advantage. Two public backtests in the register use different trader groups and report uneven results.
- **Desk record.** [A49](../../technicals/family_results.csv) recorded 0 PASS under its [own payoff and gates](../../technicals/definitions.md). The [A58 protocol](../../astra_tasks/A58_trend_momentum_states.md) and [verification summary](../../STATUS.md) document the separate trend-state test and lack of tradable edge. C01 reuses the headline specification. Neither earlier grid was rerun.
- **Inference.** White and Hansen address selecting the strongest model. Romano–Wolf tests individual hypotheses jointly. Benjamini–Hochberg concerns false discoveries. Bailey–López de Prado and Harvey–Liu–Zhu explain why one attractive statistic after a large search is weak evidence.

[Source register](prior_research.csv) · 26 works with samples, access limits and comparisons. Bessembinder and Chan (1992) examine macro predictors. Bessembinder's separate paper examines hedging pressure. I could not verify a COT paper by the cited Dreesmann, Hoffmann and Sauer combination or by Hoffmann and Sauer together.

*Source audit, 14 December 2026 UTC. Exa returned 173 results in 34 searches (142 distinct URLs). 44 distinct URLs were opened, including all primary and supporting links in the register. Access records distinguish articles, abstracts, mirrors and repository documentation. Counts refer to links, not independent studies.*

## Holdout results

The primary estimate is the return of the conditioned signal minus the same signal over all eligible dates. A positive trade expectancy alone can reflect the unconditional signal. A positive increment alone can still leave a loss.

| Family | Δ ATR 5d | Δ ATR 20d | Δ ATR 60d | Unconditional net R, 5 / 20 / 60d | Candidates observed | WATCH | PASS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| TSMOM | −0.0005 | −0.0086 | −0.0149 | −0.026 / −0.024 / −0.124 | 1,207 | 188 | 0 |
| 5/35 states | +0.0001 | −0.0066 | −0.0093 | −0.006 / −0.024 / −0.097 | 2,006 | 558 | 0 |
| FX carry | −0.0009 | −0.0153 | −0.0616 | +0.010 / +0.030 / +0.038 | 231 | 10 | 0 |
| 5-day reversal | +0.0002 | +0.0039 | +0.0139 | −0.018 / −0.018 / −0.069 | 472 | 99 | 0 |
| CFTC positioning | −0.0147 | −0.0369 | −0.0446 | −0.010 / +0.052 / +0.027 | 247 | 68 | 0 |

Each horizon column is a median of **within-key differences** in net unstopped returns. The R column reports the median stopped expectancy for the standalone, unconditioned keys. These different endpoints cannot be subtracted. All observed cells count once in their respective medians, including class pools. The trial counts are in [medians.csv](medians.csv), down to family, variant, class and horizon. No portfolio return is implied.

- **Reversal had small positive median increments at all three horizons.** The median unconditioned stopped EV was negative at all three. Conditional stopped EV remained negative at −0.021R, −0.025R, −0.087R in horizon order.
- **Carry had the clearest absolute versus incremental distinction.** Unconditional medians were positive across horizons. Conditioning failed to improve the median forward outcome at any horizon. This measures spot response to the rate differential and excludes forward points.
- **5/35 accounts for 558 of 923 WATCH labels.** Those counts are correlated across buckets and horizons. Only 481 of all WATCH keys improved the unstopped return in each of the three splits, and 76 had fewer than 30 holdout entries. WATCH is a sign and median check, with no familywise discovery claim.

### How much survived selection?

| Sample | Measured | Mean return, ATR | Matched mean, ATR | Δ ATR | Net EV, R | Δ EV, R |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| IS · All keys | 26,550 | +0.0285 | +0.0326 | 0.0000 | +0.0051 | 0.0000 |
| IS · Conditional | 25,314 | +0.0283 | +0.0326 | 0.0000 | +0.0042 | −0.0024 |
| IS · Locked candidates | 4,865 | +0.1895 | +0.0880 | +0.0827 | +0.1069 | +0.0556 |
| Validation · All keys | 27,285 | −0.0472 | −0.0434 | 0.0000 | −0.0427 | 0.0000 |
| Validation · Conditional | 26,037 | −0.0474 | −0.0434 | −0.0001 | −0.0431 | −0.0017 |
| Validation · Locked candidates | 4,865 | +0.1760 | +0.0448 | +0.1186 | +0.1020 | +0.0839 |
| Holdout · All keys | 26,202 | −0.0230 | −0.0143 | 0.0000 | −0.0368 | 0.0000 |
| Holdout · Conditional | 24,759 | −0.0241 | −0.0143 | −0.0037 | −0.0377 | −0.0042 |
| Holdout · Locked candidates | 4,163 | +0.0013 | +0.0083 | −0.0036 | −0.0294 | −0.0010 |

Table entries are medians of cell estimates. The matched control uses the same underlying instruments, side rules and horizon as the cell. The median of paired differences can differ from the difference of medians. The full grid includes unconditional rows, where Δ is identically zero. The candidates were selected on both development samples. The decline to −0.0294R in the holdout is the relevant comparison. 702 candidates had no eligible holdout observations. They could not qualify.

### Does any partition add information?

| Partition | Observed | n ≥ 30 | Δ ATR | Δ net R | RW < .10 | q < .10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| US growth | 2,775 | 2,669 | −0.0006 | −0.0011 | 7 | 0 |
| OECD growth | 1,218 | 1,116 | −0.0106 | −0.0094 | 0 | 0 |
| US inflation | 2,886 | 2,850 | +0.0049 | −0.0003 | 4 | 0 |
| US quadrant | 5,424 | 4,917 | −0.0070 | −0.0077 | 26 | 0 |
| OECD quadrant | 2,421 | 2,109 | −0.0563 | −0.0417 | 17 | 0 |
| Fed | 4,266 | 3,922 | −0.0033 | −0.0047 | 23 | 0 |
| Dollar | 2,883 | 2,853 | −0.0004 | +0.0003 | 5 | 0 |
| VIX | 2,886 | 2,868 | +0.0007 | +0.0004 | 1 | 0 |

The US and OECD quadrants are separate growth × US CPI splits. The OECD aggregate stopped updating near the start of the holdout. Its small early subsample is compared with the full unconditional history by construction. This invites calendar-composition effects. The class pools use paired constituent sets within a split, but membership can change over time.

### Why no finding clears the gate

| Cumulative gate | Remaining | Condition alone among candidates |
| --- | ---: | ---: |
| IS and validation net EV > 0 | 4,865 | 4,865 |
| Observed in holdout | 4,163 | 4,163 |
| Holdout net EV > 0 | 1,778 | 1,778 |
| Positive Δ ATR | 1,386 | 2,055 |
| At least 30 entries | 1,290 | 3,877 |
| Both placebos above 95th percentile | 75 | 94 |
| Romano–Wolf p < .10 | 0 | 4 |
| BH q < .10 | 0 | 0 |
| Signed deflated Sharpe > 0 | 0 | 0 |
| Pool breadth if applicable | 0 | 4,720 |

- **No candidate passed both the regime placebo and Romano–Wolf.** The 4 candidates that passed RW on Δ alone all missed the regime-label placebo's 95th percentile. Their highest percentile was 94.65. The 75 that met both placebo hurdles and the preceding gates all failed RW. The result therefore does not depend on the interpretation of a positive deflated Sharpe.
- **The group tests look stronger than the individual candidates.** Of 83 conditioned keys below .10 on RW across the full holdout grid, 36 had fewer than 30 entries. Hansen SPA rejected at .10 in 17 of 17 class × family groups. In 9 of those groups a maximizing key had fewer than 30 trades. These are group maxima over absolute controls and incremental tests, without the candidate screen. They do not identify which model generalizes. A singleton's centered bucket influence is zero even though its matched control can vary, so sparse studentized maxima can be misleading. See [SPA](spa.csv) and [sparse-sample audit](redteam_sparse.csv).
- **BH also lacked resolution.** The smallest holdout q was 0.1150. The plus-one Monte Carlo p floor was 1/1,001. 336 keys hit it. At that p, a rank of at least 387 is needed for q below .10 with 38,676 trials. Higher ranks at larger p also failed. Small samples with effective counts below 30 contributed 68.8% of the cross-trial Sharpe dispersion used for deflation. This is evidence against declaring a robust edge under these gates. It cannot establish that the true effect is exactly zero.
- The 1,443 measured unconditional controls had median net EV of −0.0236R. Of those, 1 passed RW on net stopped EV and 0 passed BH. The [candidate audit](redteam_candidates.csv.gz) gives the failed gates for every locked candidate.

## Labels and denominator

| Class | Conditional keys | All splits | Never observed | Candidates | PASS | ISOLATED | WATCH | REGIME-ONLY | NO EDGE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FX | 26,712 | 14,876 | 5,787 | 3,297 | 0 | 0 | 591 | 1,164 | 24,957 |
| Equities | 4,473 | 3,633 | 0 | 1,035 | 0 | 0 | 209 | 339 | 3,925 |
| Rates | 3,465 | 960 | 2,331 | 202 | 0 | 0 | 32 | 46 | 3,387 |
| Commodities | 2,268 | 1,836 | 0 | 331 | 0 | 0 | 91 | 173 | 2,004 |
| ALL | 36,918 | 21,305 | 8,118 | 4,865 | 0 | 0 | 923 | 1,722 | 34,273 |

Of the 34,273 NO EDGE keys, **18,900 had observations in all three splits**. 8,118 had none in any split. The latter are explicit coverage failures. All counts include pooled keys. Unavailable histories have no economic interpretation. [Label detail](labels.csv.gz) preserves measured split count and [counts](label_counts.csv) separate unobserved from partially observed keys.

- PASS requires the positive IS and validation screen and the full holdout gate above. A market PASS without a confirming class PASS is ISOLATED. Class confirmation requires two or more members. A one-member pool cannot corroborate its constituent.
- WATCH requires positive stopped EV in all three splits and both holdout placebo percentiles above 50, falling short of PASS. REGIME-ONLY describes a unique bucket × split meeting positive EV and increment, 30 entries and both 95th percentiles within an otherwise observed regime partition. Higher labels take precedence. Remaining conditional rows are NO EDGE. BASELINE identifies the separate controls.

## Protocol and data

- **38,676 trials per split** = 36,918 conditional keys + 1,758 unconditional controls. The total includes 2,442 pooled keys and every empty key. 116,028 cell × split rows. The same hypotheses were measured three times. No additional directions, regime intersections or tuned parameters. [Frozen definitions](definitions.md) · [Grid](grid.csv) · [Manifest](manifest.json).
- Cutoff **2026-12-14T14:50:24+00:00**. The latest complete US and FX session was 2026-12-11 and Asian closes run to 2026-12-14. Observed histories begin 2000-01-03 or later. 60 of 65 series had OHLC, 59 supplied holdout observations. [Coverage](coverage.csv) includes actual bounds, split counts, long gaps and A49 comparisons. [Cleaning](cleaning.csv) counts exclusions and retained large moves.
- IS through 2014 determines the common orientation for each 5/35 state, asset and horizon. Explicitly signed momentum, reversal, carry and positioning rules keep their mandated sign. The 2015–2021 validation tier is recorded, with all positive IS and validation pairs admitted to the candidate file. Locked holdout from 2022 through the cutoff. No expiry crosses a boundary. Signal history can cross one.
- Each asset uses its own close and backward UTC release joins. Growth uses first-available OECD editions and a full publication month lag. CPI uses headline NSA releases and exact month offsets. A Fed hold is an unchanged decision. DXY and VIX are admitted at 17:00 New York. Old CLI editions generally have month precision. Historical Fed intraday times sometimes use 16:00 New York as a conservative proxy. [Macro evidence](macro_notes.md).
- G10 rates and KRW use official or BIS rates, with announcement timing from public records including [InterestRateDecision.com](https://interestratedecision.com/). [Policy evidence](policy_notes.md). Positioning uses direct non-commercial futures only, 156 consecutive report weeks, available on the next trading date after release. Scheduled holidays, shutdowns and revisions are reflected where documented. [CFTC](cot_notes.md) · [contract list](contracts.csv).
- Next accepted open through close at 5, 20 or 60 observed sessions. Wilder ATR20 is fixed at t. The stopped trade exits at the first close through 1.5 ATR, with actual overshoot. A rise in yield is positive. Changes are reported in bp for yields and percentage points otherwise. The A33 round trip applies once to 53 mapped instruments. 12 other inventory rows use the documented A49 ATR fallback where tradable. No carry accrual, dividends, roll adjustment or financing correction. [Cost map](../../technicals/a33_cost_map.csv).
- Each cell has 1,000 regime permutations in 63-session blocks and 1,000 matched random-date sets without replacement, preserving direction counts by volatility tercile. Overlap is handled with a synchronized stationary bootstrap on weekday influences with mean block 63. RW and BH use all keys within each split. DSR uses 38,676 trials and the signed score above zero. Both z and its CDF are reported. All inputs to the statistics are pre-cost or post-cost as specified in [definitions](definitions.md).

## Verification and files

**7/7 checks passed.** The definitions and candidate receipts predate their first outcomes. One holdout launch, no rerun. The two raw builds used separate input trees, separate development simulations and separate holdout aggregation of the same immutable payoff tape. Each independent estimator rebuilt all 923 WATCH keys plus 25 random keys, 946 distinct holdout keys. The maximum discrepancy in the replica comparison was 4.26e-14. The red team ran 79 checks, including a gate challenge for every candidate.

- [Checks](checks.csv) · [Rebuild hashes](rebuild.csv) · [Replications](comparison.csv) · [Statistical audit](stat_checks.csv) · [Timing traces](clock_audit.csv) · [Red-team findings](redteam_notes.md).
- Full [IS](cells_is.csv.gz) and [validation](cells_validation.csv.gz) tables, [IS orientation](directions.csv), [precommitted candidates](candidates.csv) and [candidate holdout results](cells_holdout.csv.gz) with paired controls. Only the requested aggregate summaries and exact current lookups expose additional holdout statistics. [Reading guide and replay commands](README.md).
- [Current regimes](current_regime.csv) and [current signal base rates](current_signals.csv) are separate information-only exports. Optional desk data were used solely to check current availability. No desk-derived input entered a test.

## UNFINISHED and limits

- **No remaining grid job.** Missing observations remain missing. Only US10Y supplied genuine yield OHLC. AU10Y, JP10Y, UK10Y, US2Y have close-only states. DE10Y lacked an eligible benchmark. Rates have no independent class breadth. Investing.com and RBNZ are `source_blocked`. [Yield sources](yields_notes.md).
- The strict FX roll leaves USDKRW below the volatility warm-up. Long interruptions reset all price windows. The inherited range guard quarantined the 2015-01-15 session on EURCHF and USDCHF. Moves over missing sessions, roughly simultaneous FX close and next open, an assumed DXY final-print clock and stitched commodity contracts limit the fill and tail interpretation. [FX exceptions](fx_notes.md).
- No comparable CNH or SGD policy target. JPY policy gaps and an unverified late NZD update stay missing. 7 of 23 direct CFTC contracts never supplied 156 consecutive observations. The regulator has no complete historical release list. Earlier delays and some publication times remain estimates. Later silent source corrections cannot be ruled out.
- Downloaded public source files stay outside Git. The [source hashes](sources.csv.gz) identify the snapshot. Replaying retained bytes is deterministic. A new public download can reflect upstream revisions or a shifted hourly window.
