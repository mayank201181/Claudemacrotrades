# C28 · First-passage evidence

**[Read the five-line answer](verdict.md)** · [One month by market](markets.md) · [FX at the last close](snapshot.md) · [Completeness and independent reproduction](completeness.md)

This is a physical-frequency study. The [brief](../../astra_tasks/C28_real_touch_odds_2026-12-27.md) and the [timestamped protocol](frozen.md) define the grid. Dates begin at each market’s first clean observation from 2000. FX, spot bullion and most US markets end on 24 December 2026. Tokyo and Shanghai indices with Friday prints include 25 December. Individual public tapes can end earlier.

## What to open

| File | Reading guide |
| --- | --- |
| [tests.csv](tests.csv) | 48,502 individual comparisons. Read `n`, `early_n` and `late_n` before using any rate. `first` and `last` are entry dates. The unique ID encodes market, question, horizon, distance, side, feature, state, volatility and sampling. |
| [panel.csv](panel.csv) | Prespecified group summaries. Mean within each start date first, then across dates. `n_windows` counts the underlying starts. `n_dates` counts distinct dates. In `earning`, “up” is the earning side. `JPY_cross` contains EURJPY and AUDJPY. `all_JPY` adds USDJPY. `all` and `ex_*` include the broader coverage universe, omitting duplicate spot silver. |
| [map.csv](map.csv) · [model_fit.csv](model_fit.csv) | Each market’s training selections, later observations and unchanged ranking. The fit file uses eight core cells. Blank fit decisions mean the support minimum failed. Individual rows come from the test ledger. |
| [one_month.csv](one_month.csv) | All 21-session one-touch and state cells. `premium_points` is 100 times observed less reference. `margin_kills_points` equals its magnitude. `abs_less_stress` deducts a separate initial delta scenario. This is an undiscounted comparison against an assumed reference. |
| [today.json](today.json) | Last single observed close and clock, both expected moves, absolute barriers, 1× and 2× hit rates. `current` is conditional on the current vol bin only. `by_single_state` shows each alternative separately. `current_source` and `strict_ny17` show the support of the current feed and strict clock. Null indicates unavailable. Always read `n`, including when it is zero. |
| [monitoring.csv.gz](monitoring.csv.gz) | Observed range, hourly and daily fix results for available scales. `paired` uses common complete range and fix windows. `all_fixes` permits close-only periods. `ny17` requires a terminal-hour print throughout. For the 19 strict FX markets use the NY17 comparison to align daily fix samples with primary starts. Paired diagnostics retain broader input tape coverage. |
| [corridor_panel.csv](corridor_panel.csv) · [level_panel.csv](level_panel.csv) · [calm_panel.csv](calm_panel.csv) | Date-weighted displays of the registered corridor, level and calm outcomes. Each paired control follows its case’s date. No extra significance tests. `n_pairs` counts matched episodes. |
| [levels.csv](levels.csv) · [level_dates.csv](level_dates.csv) | First approach, matched and decoy outcomes. The two close distances are signed distances beyond the tested level in entry normal days. For a lower break positive means further down. A blank post-break close denotes no break. `control` and `other_control` are dates. |
| [calm.csv](calm.csv) · [calm_dates.csv](calm_dates.csv) | The nine managed names. `tau` counts sessions to first escape, `move_em` is the first breaking bar’s extreme relative to the initial close in RV21 × √τ units. `overshoot_day` starts at the old range edge. No order assigned to a bar breaking both sides. `iid_repeat` is the chance of ≥2 hits in four independent trials at the same marginal frequency. |
| [thin.csv](thin.csv) | All 3–9 denominators and equally rare successes in bigger samples, for each era and the full comparison. `eligible` lists every eligible date and `event` lists the rare successes. Repeated dates across tests and periods are intentional. `iid_p` is exact binomial context where defined, using the observed reference rate for paired events. `shift_p` belongs to the full cell. Neither turns a short run into proof. |
| [coverage.csv](coverage.csv) · [dates.csv.gz](dates.csv.gz) | Candle and factor counts, floors and round trips. Session-level z, flags and state indicators. For z the normal day uses the **preceding** 21 changes. Variables known by the close may include that close. |
| [FX](paths_FX.csv.gz) · [rates](paths_rates.csv.gz) · [indices](paths_equity.csv.gz) · [commodities](paths_commodity.csv.gz) · [volatility](paths_volatility.csv.gz) | Dimensionless paths by market, start and horizon. `up_em` and `down_em` are nonnegative excursions in baseline expected moves. `finish_em` is signed. `close_*` uses only fixes. Require `has_hl=1` for range analysis and `strict_ny=1` for the 19 strict pairs. These files contain neither raw prices nor absolute strikes. |
| [currency_lock.json](currency_lock.json) · [blind.csv](blind.csv) | Six FX-only SHA-256 hashes pinned before the extension and an independent computation using the captured public files. The final tables retain every FX row first. |
| [prior_research.csv](prior_research.csv) · [codex_research.json](codex_research.json) | Literature, repositories, cost sources and a single headline anchored to the low-volatility USDJPY corridor row. |

## Reading the statistics

- Rates and effects are fractions except for fields explicitly in points, percent, bp or ratios. An empty denominator is unknown. A measured zero with a positive denominator is an observation. `overlap` uses every eligible date. `nonoverlap` uses a fixed phase every h observed sessions within a segment. `close_` prefixes identify separate yield fix tests.
- `touch` uses starts. `finish` uses **only hits** as its denominator. `starts` and `digital_rate` preserve the unconditional digital. The ratio divides hits by strict finishes. `dnt` requires no touch of either wall. `state` and `dnt_state` apply a single feature. Month codes denote entry month.
- `rv21` and `rv60` are trailing sample SDs. `blend` and `blend60` combine the corresponding variance with 252-session variance in equal weights. `iv`, `iv_3M` and `move_iv` use the dated scales described in the [factor audit](factor_notes.md). Annual quoted scales are divided by √252. Price histories and IV histories can have quite different spans.
- `real` is the observed statistic. `model` is the analytical reference, drift prediction or first paired control. `effect` equals real less model. `match` is a separate same-date peer excess for unconditional rows, a matched state contrast for single factors, or the second decoy comparison for episodes. In `levels` a hold or run is **joint** with the break per approach. See `given_break` for the conditional probability. The five-session break window needs ten sessions of data to observe day +5.
- `side` and `residual_side` compare upper less lower on identical eligible paths. `carry_side` uses earning less paying when the absolute annual differential reaches three percentage points. `tail_after_drift` averages the two side-specific hit excesses. `terminal_tail_after_drift` compares absolute demeaned terminal moves to the normal two-tail probability. These last two are diagnostics. `carry_fit_n` counts starts with all regressors available.
- `p_shift` tests timing with 2,000 shared within-year rotations on a common date grid. Rotating a constant-width hit flag would preserve the mean. The unconditional tests rotate unscaled outcomes relative to dated widths. States and episodes rotate the matched contrast. `p_calibration` tests deviations from the reference with 2,000 common sign draws on calendar half-years. `half95` is the recentered half-width. Dependence can cross block boundaries.
- `p_joint` uses the larger p and the frozen support restrictions. `q` is its Benjamini–Hochberg adjustment within the entire class. `q_shift` ignores the calibration gate. The inference uses every eligible cell, including opposite directions and p=1 for empty cells. The minimum unadjusted p is 1/2,001. Ties at the simulation limit and dependence between adjacent barriers preclude interpreting the count of A cells as independent signals.
- `cut`, `holds` and `beats` are the three gates. `beats` requires directional confirmation on adequate matched support. It does not demand a separate significant matched p. `drop_two` gives the largest annual contributions to the full-sample direction. `ex_best` and `ex_08_20` are **remaining effects**, with excluded end years also removed from individual tests. Group checks omit entry years. `why` explains every C and D.
- Assumed round trips are notional bp by market in `coverage.csv` and next to the relevant observations. `rt_stress_points` translates them to payout points using the initial slope of the Gaussian reference. A finish row averages stress on the touched subset. `digital_rt_points` uses all starts. For an event without a cash-option mapping, only the underlying bp assumption applies. See the [cost sources and formulas](frozen.md#luck-matching-and-cost).

## Reproduction

Use the checkout containing this study. The tested environment used Linux, Python 3.12.14, g++ 14.2 with C++17, standard time-zone data and the packages in [requirements.txt](code/requirements.txt). The price loaders also import public code in this repository. The study scripts use a scratch directory outside Git. They require no account or database.

**Check the shared release without any source downloads.** The audit checks the six hashes, both sample periods, primary counts, adjusted probabilities and independent figures against the published standardized paths.

```sh
python research/c28/code/release_audit.py
```

**Rebuild from public captures.** Use an external `C28_WORK` for raw, normalized and intermediate files. This run used `/workspace/scratch/c28`. The first pass of each loader consumes the public downloads and caches their bytes. For a new fetch use a disposable checkout and compare the regenerated receipt hashes against the committed ones before relying on the result.

```sh
export C28_WORK=/workspace/scratch/c28
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python research/c28/code/fx_sources.py
python research/c28/code/fx_test.py --verify
python research/c28/code/other_sources.py --verify
python research/c28/code/other_test.py
python research/c28/code/factor_data.py
python research/c28/code/factor_test.py
python research/c28/code/distributions.py
python research/c28/code/checks.py --only-inputs
python research/c28/code/test_research.py -v
python research/c28/code/study.py fx
python research/c28/code/study.py extension
python research/c28/code/blind.py
python research/c28/code/reader.py
python research/c28/code/charts.py
python research/c28/code/checks.py
python research/c28/code/release_audit.py
```

- `study.py all` runs the two stages in order. The extension checks the currency hashes between families. `study.py combine` only repackages saved families and reconstructs the pooled diagnostics. The separate blind computation reads raw public H1 and daily responses with the standard library, independently of the main loader.
- The [FX](fx_sources.md), [other-market](other_sources.md) and [option and policy](factor_notes.md) notes describe timestamp alignment, source handoffs, blank histories and reproduction limits. `factor_data.py --offline` enforces an existing cache. Yahoo’s moving hourly window, expired contracts and revised public histories can prevent a later byte-for-byte download. The repository contains dated receipts and normalized evidence so the released counts remain auditable without those downloads.
