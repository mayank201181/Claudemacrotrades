# C25  |  Completion record

The [task](../../astra_tasks/C25_after_a_big_move_2026-12-26.md) was read from fetched `origin/main` at `c662d83d9041e178af0f8ae5adc6648f755cfc6a`. SHA-256 matched `100242c66c47c99662571ffb0a4cf3600a17a3b29cb22c5486c05881666973e5`. All times below are UTC. **Partial** means an observable proxy or a gap in public coverage. No missing opening, high or low was estimated.

| Item | Status | What was delivered and what remains limited |
|---|---|---|
| 1 · Direction | Done | [All four horizons](horizons.md) and [full tables](directions.csv.gz) include same, fade, unchanged, mean and median N. Split by both signs and [2,3), [3,4), 4+. Controls are same-market, same sign, similar prior volatility and earlier in the same period. |
| 1 · Two entries | Partial | Close and next open separately, same exits, [overnight decomposition](entry_gap.csv.gz). Six requested yields have no public opening series. Incomplete observations stay blank. |
| 2 · Three barriers | Done | [Paths](paths.csv.gz) cover ten complete sessions, conditional medians, two competing races, gaps, ambiguous and neither. 17,371 requested native paths on 4,933 distinct dates. |
| 2 · Bounds | Partial | [Discrete closing-grid estimates](fixing_paths.csv.gz) for fixings and proxies. There is no intraday ordering on those dates. Daily ranges also miss the unobserved post-settlement stub. |
| 2 · Walk | Done | Event-specific distances, zero drift, prior scale, open gap, conditional time and two-sided exit probabilities. Second comparison with subsequent squared moves only in hindsight. Discrete walk for closing grids. |
| 3a · Subsequent versus prior RV | Done | [5, 10 and 21 sessions](volatility.csv.gz) against the preceding 21, shock excluded. Yield bp, percent elsewhere. The percentage measure is blank through a nonpositive base or endpoint. |
| 3b · Implied comparison | Partial | [13 marks](iv_coverage.csv) including VIX, VXN, RVX, MOVE, OVX, GVZ and EVZ. Exact-date data only. EVZ stops 11 Mar 2025. No other continuous free pair-specific FX volatility index was verified. Several underliers are ETFs. MOVE is a basket. |
| 3 · Rich or cheap | Done | Both sides of the IV gap after explicit cost buffers, tail losses, squared-ratio gaps and ordinary-day controls. Separate available-at-entry and later marks. [Three alternate benchmarks](alternate_iv.csv). These are volatility comparisons without option execution assumptions. |
| 4i · Scheduled | Done | US plus home releases, decisions, inventories and gas storage from the [dated list](calendar_events.csv) using public-by timestamps. 15,906 positive schedule records. |
| 4ii · No scheduled | Partial | Negative requires covered issuers. It means no event on the monitored list. [Coverage](calendar_notes.md) varies across countries and years. |
| 4iii · Official | Done | 863 action records, including rate and MAS band changes. Undisclosed intervention cannot be identified. |
| 4iv · Shared or alone | Done | At least five **other** aligned large moves versus no other large move among at least five observable peers. Later peer data excluded. Sparse cohorts, notably rates, can have neither label. |
| 4v · Extreme and trend | Done | Strict prior 252-close breakout and agreement versus the prior 50-session change tested separately. |
| 4vi · Calendar | Partial | Month- and quarter-end, rule-based expiry and thin-session calendar proxies. Individual option books, unscheduled holidays and exceptional expiry changes are not observable from the calendar. |
| 4vii · Finish | Done | Last 10% of directional range versus giving back at least half. Future closing ranges cannot inform an earlier settlement. |
| 5 · Regime and trend | Done | [State contrasts](conditions.md) cover VIX, MOVE, EVZ, synchronised G10 dollar realised volatility against preceding one-year medians, and trend. One moderator at a time. |
| 5 · Carry | Partial | [Prior published policy-rate signs](carry_states.csv), with a lagged overnight proxy for SGD. Offshore forwards, cross-currency basis and NDF carry are unavailable. |
| 6 · Managed FX | Partial | [Pair-level fade rates](verdict.md#managed-currencies-against-floaters) for all nine names, five with qualifying NY closes. Free and G10 comparisons, overlapping dates and mixed histories. [Common ECB fixing](common_fixing.csv) for seven managed versus five free. Association cannot establish who dealt. |
| Then · Market lines | Done | [One row per market](markets.md), both signs and both clocks, n and grade on the preselected five-session mean. [Details](markets.csv) include the late result even if it reverses. |
| Then · Five warnings | Done | [Ranked early losses](donts.csv), five distinct names fixed using only the early sample. Holdout reversals retained. |
| Then · Same-size loss | Done | [Excursions](losses.csv.gz) for one unit per N, gross and net median, 90th percentile, mean worst tenth and maximum on both sides. |
| Today · Five sessions | Partial | [All 67 histories](today.json) screened through their last observations. 332 of 335 slots scorable. Three BRL slots lack an uninterrupted warm-up. AU10, UK10, JP10 and BRL lag their reference calendars by 8, 7, 1 and 1 days. |
| Today · Cases and odds | Done | USDCNH, JCI and supplemental MXX. Dates, z, type, cost, nearest cases and outcomes at both entries, ten-session rates, sample and current-distance walks. [Two-feed CNH check](current_fx_check.csv). |
| Inputs · Public only | Done | 272 response digests verified across [calendar](calendar_sources.csv), [cash](cash_sources.csv), [curves](curves_sources.csv) and [FX](fx_sources.csv). Includes pinned public `codex-inputs`. No private position, portfolio or terminal data. |
| Inputs · Reuse | Done | [Reproduction notes](README.md) identify public loaders from main and C18, C19, C20 and C23 draft work. |
| Prior scan | Done | [18 entries](prior_research.csv) with links, findings, samples and comparisons. First commit `08bc687`. The comparison column was completed after the estimates. |
| Markets · Count and start | Done | [437,849 observations](years.csv) from 2000 or first clean date in all 56 requested markets plus 11 explicitly separate indices. 57 have native OHLC history. The requested native pool has 46, with 18,136 shocks. No substitutes enter the primary pool. |
| Markets · Named coverage | Partial | 17 native FX pairs, 3 native yield indices, all 18 equities, 7 energy/metals and VIX. US2, DE2, DE10, UK10, JP10 and AU10 have official closing marks only. INR, IDR, MYR and PHP use dated fixes and then limited-hour quotes. |
| Dates · FX | Partial | [17:00 NY construction](fx_notes.md) and [independent comparison](fx_dating.csv). All 20 testable daily labels in 2019–26 aligned best with the preceding weekday. CNH had insufficient Yahoo daily observations. All 21 hourly reconstructions aligned on the same weekday, including the four limited-hour proxies. |
| Dates · Futures | Done | [1,304 switches](rolls.csv). 564 simultaneous second settlements, 5 verified dated legs, 695 entire gaps omitted and 40 breaks. Removing the full gap also removes genuine overnight risk. Exact vendor switching dates can differ. |
| Dates · Clock order | Done | [Ordered cutoffs](cutoffs.md), [clock variations](clocks.csv) and event-level observation and publication stamps. TTF settlement time is a working assumption. Delayed curves are historical references. |
| Normal day | Done | 433,709 scorable observations. The floor binds 2,231 times, including the Dec 24 CNH shock. Formula, units and floor by market in [protocol](frozen.md) and [coverage](coverage.csv). |
| Freeze | Done | The first study run followed the protocol and code commit `aa4965f20d706fc35a746e5a1505a345840ecb9e`. Repairs below. |
| Luck · Periods and clustering | Done | Early and 2019–26 estimates plus pooled diagnostics. Exits spanning the boundary are censored. Equal market weights within a date, then equal dates. 30,425 events including all references and supplements on 6,072 dates. |
| Luck · Placebo and cut | Done | 2,000 [common calendars](rotations.csv.gz) applied to both entries and both matched legs across 30 statistics. [Hypotheses](tests.csv) include raw and adjusted probabilities. Of 65,430 rows, 49,127 qualified for the joint early cut, 7,002 had q ≤ 10% and 4,547 earned A. No late selection. |
| Luck · Deletions | Done | [Eight deletions](stresses.csv.gz) per test (523,440 rows), the two most helpful years, 2008 with 2020 and each of six classes. Recomputed weighted medians. No observations after deletion means blank. |
| Costs | Done | [Per-market charges](coverage.csv) follow the named A33 map and range fallback with stated rate, VIX and IV scenarios. Next to payoffs, with double costs for direction. These are stress assumptions. |
| Grades | Done | [Every grade](tests.csv) includes the three check flags and each of 34,301 C and 15,911 D rows has a numerical explanation and residual evidence. |
| Thin cases | Done | [14,767 cells with 3–9 cases](thin.csv) give 85,774 rows with date, z, realised outcome, controls where available and unpaired shift probability. Exact sign diagnostic where applicable. No discovery status. |
| Reader and output | Done | [Verdict](verdict.md) begins with five lines and stays under 200. [Research record](codex_research.json), [direction](01-direction.png), [touch](02-touches.png) and [volatility](03-volatility.png) charts, code and tests. No recommendation. |
| Independent agent | Done | Seven headline figures in each of three windows from raw data. See the reconciliation below. |
| Scope and limits | Done | One coordinator and four helpers across the work, within the six-hour limit. One draft on `astra/c25-after-big-move-20261226` targeting `main`. Only `research/c25/`. No readiness change, merge, main or data push, SQL, key or login request. |

## Independent reconstruction

A separate agent received only the measurement instructions and the three public chart archives, with no access to the study implementation or estimates in its task context. Its [standalone script](independent.py) uses scalar arithmetic, local dates, a separate calendar filter and date buckets. It read 6,786 sessions for each of SPX, NDX and RUT, 3 Jan 2000 through 24 Dec 2026. The common raw source remains a shared risk. The exercise checks implementation. It does not provide a second vendor sample.

[Reconciliation](reconcile.py) reruns the frozen US downside summaries and checks the rounded public exports too. Differences below are **study less independent**, before CSV rounding. Each metric has zero date and market-count disagreement. [All 21 comparisons at full precision](independent_check.csv).

| Measure | Study | Independent | Δ pooled | Δ through 2018 | Δ 2019–26 |
|---|---:|---:|---:|---:|---:|
| Signed N at +5 from close | −0.502162907 | −0.502162907 | 0 | 0 | +5.55e−17 |
| Signed N at +5 from open | −0.421720582 | −0.421720582 | +1.11e−16 | +1.67e−16 | −5.55e−17 |
| Full retrace | 0.600158353 | 0.600158353 | +3.33e−16 | 0 | −1.11e−16 |
| Another N down | 0.739113222 | 0.739113222 | +5.55e−16 | −3.33e−16 | 0 |
| Half retrace | 0.785827395 | 0.785827395 | +6.66e−16 | −3.33e−16 | +1.11e−16 |
| Next 21 / preceding 21 RV | 1.443226408 | 1.443226408 | +4.44e−16 | +4.44e−16 | +2.22e−16 |
| Full retrace walk | 0.419531867 | 0.419531867 | −5.55e−17 | −1.11e−16 | −1.11e−16 |

The first five metrics and walk use 757 observations on 421 dates, with 531 on 295 early dates and 226 on 126 later dates. RV uses 752 on 419 dates, split 528 on 294 and 224 on 125. The largest difference is floating-point summation noise of 6.66 × 10⁻¹⁶.

## Change log and checks

- The first run stopped at the supplementary synchronous fixing comparison. `6a68756` passes its existing ECB publication time to the common measurement function, matching the frozen panel reader. It adds one regression test. No threshold, source, ranking, membership, formula or grade changed.
- The only later change to a frozen chart is explanatory text for the count and charge legend on chart 1. The independent calculation, receipt and CNH checks, export verifier and Markdown views do not set any estimate or hypothesis.
- A wording correction distinguishes 172 C rows whose q cleared the cut in the wrong direction from a q above 10%, and spells out missing control evidence. The regression for this distinction brings the suite to 49 tests. A full replay using the saved rotations changed 316 explanation strings (172 sign disagreements and 144 missing comparisons). Every other field in all 65,430 test rows was identical. All other exported tables, the screen and figures matched byte for byte.
- All 49 tests and [the documented checks](README.md#reproduce) passed, including the input digests, zero-shift recovery, probability families, clock order, thin cases, paths, fees, censoring and three-period reconstruction. The verifier independently recalculates the research headline, the three live cohorts, their walk probabilities and their nearest-case returns from the case export.
