# C05 · Technicals and Trend audit

**The post-close scanner missed the FX roll across both FX groups.** The collector excluded its final required hour, the warm cache could preserve that omission, and a single fresh market cleared the release. In a later public-input replay with the fixes, **64/82** affected markets had the expected session. The others lacked verified observations. Read the actual bar date before treating two labels as independent confirmation.

**38 baseline findings** · 0 critical, 9 high, 21 medium, 8 low. [Issue ledger with locations, evidence and PRs](audit_findings.csv). 34 items have code or display changes. The other 4 cover incomplete FX hours, a protected TM1 convention, the preserved ER median and unresolved source vintages. High severity means a path to publishing an incorrect, future or stale observation or preventing a valid release. Some paths required a controlled fixture.

- **Proposal only.** Use TL1 20/100 for the primary regime and its buffered 5/35 for the short regime once the close is verified. Keep A51 raw 5/35 for an unbuffered cross and 50/200 for the slow horizon. A58 adds no separate fast vote. TM1 stays on its existing mandate and consumers.
- **Source cuts** · 2026-12-14 22:10:34 UTC · 2026-12-14 23:51:10 UTC · TL1 2026-12-14 23:47:24 UTC. [Pinned inputs and clock ledger](reconciliation/later/receipt.json). Code references in the CSV use [original main](https://github.com/mayank201181/Claudemacrotrades/tree/eed500e1b9c5bb4d12012614fe01866e47274f96). The [assembled test receipt](verification/receipt.json) records its own base and replay cutoff. Seed `20261215`.
- **Scope.** Derived comparisons only, with public observations and offline service fixtures. No claim of an edge. No changes to live TM1, other digest jobs, private services or data branches. [Prior art](prior_art.md) · [Reproduction](verification/README.md) · [Frozen grid](definitions.md).

## Incident and freshness

At 17:10:34 New York, **90 of 142 A49 rows were stale**. Friday 2026-12-11 actually appears on **101** rows. Of those, 87 were behind and 14 were current on their source clocks. Another 3 were older, 3 unavailable and 35 dated 2026-12-14. The public commit followed at 2026-12-14 22:20:34 UTC. A51 retained the two German cards and counted 92 stale.

The [cursor probe](freshness/receipts.json) requested the same instrument with two end times. The 16:00:00 NY backward cursor stopped at the hour beginning 15:00:00. Moving it to 16:59:59 returned the hour beginning 16:00:00 with positive volume. The endpoint is exclusive. This later probe proves the boundary behavior. It cannot identify the instant when the original provider first offered every bar. TL1 used a different hourly feed and coverage rule. A later date alone does not establish identical candles.

| Cohort | Roster | Original current | Later unpatched current | Patched replay current |
|---|---:|---:|---:|---:|
| FX G10 | 46 | 0 | 45 | 46 |
| FX Asia/EM | 30 | 0 | 15 | 15 |
| Front futures | 6 | 0 | 0 | 3 |

The [second unpatched release](feed_review/README.md) advanced 60 dates and regressed 2 (ASX200, SX5E). It left DXY and all front futures behind. Replaying later blank-field masks reproduced both cash-index reversals. A warm repair now requires a verified candle with the same instrument, source, date and nonblank fields. A complete revision still replaces it.

- [#502](https://github.com/mayank201181/Claudemacrotrades/pull/502) waits for the post-cut quote window, requests the complete hour, refreshes mutable heads, excludes unfinished cached hours and retries missing cohorts. An entirely late cohort stops the release. A lone index or ETF cannot clear the spot or front-contract gate. A49 and A51 carry row dates and session ages. Their existing desk date and UTC capture remain distinct.
- At 2026-12-15 00:21:00 UTC, the 15 [incomplete FX paths](freshness/fx_gaps.csv) still lacked part of the Sunday opening. TL1 preserves the stated thin-pair convention and discloses the last observed hour. The summary excludes those early closes from same-session driver flags. Verified hourly futures remain provisional until settlement. BRENT, COPPER, SILVER_FUT were withheld. [Session ledger](freshness/sessions.csv) · [Full source review](freshness/README.md).
- **Japan follow-up.** The MOF file ended on 2026-12-11 at 2026-12-15 00:24:38 UTC. It reached 2026-12-14 by 2026-12-15 01:24:27 UTC. Replacing just that file in the [matched-leg check](freshness/mof-followup.json) advanced both US–Japan spreads from 1 session behind to 0. The earlier replay keeps its original vintage. [#506](https://github.com/mayank201181/Claudemacrotrades/pull/506) adds paired weekday catch-ups after late Japanese releases and after the Asia cash run.

| Instrument | Last verified at the incident | Cause and disposition |
|---|---|---|
| DE2Y and DE10Y | 2026-12-03 retained | Native request refused. Midday BBSSY has a different fixing. `source_blocked`. US–DE unavailable. |
| MYR5Y | unavailable | DTCC request failed. The cloud probe was refused. Insufficient depth is possible and unconfirmed. `source_blocked`. |
| AU10Y | 2026-12-09 | RBA F2 stopped there. `source_blocked` for a later matching observation. |
| UK10Y | 2026-12-10 | BoE series lag. The newer workbook lacks the required short node for an exact par conversion. `source_blocked`. |
| JGB10Y | 2026-12-11 | Later official file verified, as above. |
| EUR AAA 2Y and 10Y | 2026-12-11 | ECB zero-coupon curve lag. `source_blocked` at the [last check](freshness/official-followup.json). |

## Independent replication

The public snapshots have no parent history. Each historical calculation below uses a truncated set of re-acquired observations. Only the separate snapshot checks compare directly with published fields. Missing source history, holiday assumptions, vendor revisions and retained bars matter. [Methods and limitations](replication/README.md).

| Check | Coverage | Result |
|---|---|---|
| A49 and A51 on identical bars | 552 rule-direction-timeframe rows and 23 studies. 117 daily and 103 weekly series × 60 observations across 6 groups | 25/22,261,200 checks differed, all in A49 tie handling. 0 missingness differences. [Per-field maxima](replication/max_diffs.csv). |
| Direct A49/A51 snapshot | 109 daily and 102 weekly histories with matching dates | 1,979/351,857 differences including 528 missingness differences. [By field type](replication/by_group.csv). |
| Shards, mirrors, frozen statistics, units and suppression | 142 assets | 0/828,991 differences. [Breakdown](replication/static_checks.csv). |
| TL1 prefix replay | 42 markets, 2,520 session cutoffs | All labels matched. Maximum numeric error 6.35e-14. [Per-field maxima](reconciliation/tl1_diffs.csv). |
| Direct TL1 release | 1,260 dated state entries plus the last rows, reversals and report | No directional difference. 39 differences in ER, ER history length or spread in ATR. [Exceptions](reconciliation/tl1_exceptions.csv). |
| TM1 public-input kernel | 38 markets, 67 dated runs | 0/364,021 field mismatches at 1e-09 tolerance. [Maxima](reconciliation/tm1_fields.csv) · [missing areas](reconciliation/tm1_coverage.json). Private production rows are unobserved. |

**Direct exceptions.** A51 state differences (3 daily, 2 weekly), current flag and net differences were confined to AU10Y and JP10Y. Maximum net gap was 1 family. A49 marker, age or transition discrepancies affected the four US par yields. The recovered histories are official close-only series. A retained mixed history could explain the differences. The available releases cannot prove the cause. [Directional exceptions](replication/direction_exceptions.csv). Counts include dependent fields and missingness, so they do not measure a frequency of incorrect market calls.

- [Source reconstruction](replication/sources.json) checked 7,020 daily observations. [Weekly reconstruction](replication/coverage.csv) matched 37,330 dated candles. Synthetic [holiday and later close-only cases](replication/calendar_fixed.json) exposed a valid Friday label rejected on Thursday and an incomplete historical week reappearing after a later close-only bar. Both have regression tests.
- An up quote means base appreciation. A higher yield is positive in TL1 and Technicals. Reverse the TM1 rate sign because it models the bond direction. TL1 par yields use percentage points, Technicals uses basis points. The A49 Wilder ATR20, study-specific A51 Wilder measures and arithmetic TL1 ATR20 differ by design. Close-only TL1 ranges use absolute changes. [Scale, inversion and daylight saving probes](replication/calendar.json).
- [Futures roll checks](replication/futures_rolls.csv) covered 6 contracts × 60 sessions. Strip and incoming-leg signs differed on BRENT, NATGAS, GOLD_FUT. Only WTI, GOLD_FUT had a confirmed outgoing delivery. Keep the unadjusted series marked roll-sensitive. A generic daily timestamp cannot establish contract identity. [Hourly overlap](replication/overlap.csv) · [delivery guard](replication/guard.csv).
- [No silent history rewrite](reconciliation/stress.json). TL1 now chooses a range or close-only rule at each bar. The published upper-middle ER convention for even samples is preserved. Archive failures produce diagnostics, malformed modern MOF dates fail validation, and public failures omit provider text. [Treasury bandwidth check](feed_review/checks.json) found 148 differing whole-bp ranks across 20,555 windows before correction, 0 after, with 0 squeeze threshold changes.

## Reconciliation

At the later cutoff, TL1 short and A51 fast disagreed on **0/42** latest signs. The dates differed on 15 and only **24** pairs were both current and on the same date. [Each asset's state](reconciliation/later/states.csv) · [pairwise disagreement by asset](reconciliation/later/disagreement.csv) · [observed inputs](reconciliation/later/inputs.csv) · [all pairs](reconciliation/later/totals.csv).

Use the interval (2024-12-14, 2026-12-14] and intersect exact session dates after warm-up. Counts are pooled matched asset-days. Effective overlap can be shorter than two years. Neutral versus directional counts as a difference.

| Pair | Matched markets | Disagreements / common dates |
|---|---:|---:|
| TL1 short / A51 5/35 | 41 | 1,095/19,854 (5.52%) |
| A51 5/35 / A58 formula | 118 | 0/57,564 (0.00%) |
| TM1 / TL1 primary | 38 | 4,972/18,499 (26.88%) |
| TM1 / TL1 short | 38 | 6,817/18,499 (36.85%) |
| TL1 primary / TL1 short | 42 | 5,808/21,238 (27.35%) |
| A51 5/35 / A51 50/200 | 118 | 21,584/53,977 (39.99%) |

- Of the TL1 short versus A51 fast differences, 1,037 were due to the ATR buffer alone, 57 to bars alone and 1 to both. These effects offset on 156 other dates. Both use arithmetic averages. [Attribution](reconciliation/later/attribution.csv).
- TM1 adds a neutral band, log averaging, time-series momentum and channels. It can use different hours, ETFs in place of futures, alternative source tickers and bond-price direction. The comparison normalizes signs. The protected production clock and fallback overrides cannot be inferred from public observations. [Model and data counterfactuals](reconciliation/README.md#where-disagreements-come-from) · [second cutoff](reconciliation/later/README.md).
- A58 is a reconstruction of the requested SMA rule. The historical run archive is unavailable. 24 rows lack enough recoverable history and DAX stops earlier. A formula implied by A51 is identified separately and excluded from historical counts.

## Release checks

At **2026-12-15 00:21:00 UTC**, the replay emitted 150 unique rows, comprising **100 fresh**, 3 partial, 26 stale and 21 unavailable. Of the fresh dates, 2 mark an early thin FX print. Public re-acquisition lacks part of the normal sealed history. These counts describe the test capture. A stale, missing or unmatched observation never receives a fabricated comparison.

| Area | Independent checks on the assembled output |
|---|---|
| Shared input | 142 A51 identities, 53 Trend labels and 150 rows. 88 current confluence joins. [Lineage](redteam/lineage/README.md) checked 3,066 fields, 28 contract signs and 21 peer mappings. All 79,298 whole-bp extension and volatility ranks matched the integer reference. |
| Flip proxy | [Next-close verification](replication/e2/README.md) used 10,200 cutoffs and 866 chart boundaries. The skipped month in 12–1 delays the effect of the next close. Only distances are exposed. No inference of actual holdings. |
| Breadth and currencies | 6 groups, 14 currencies. [Checks](verification/breadth.json) cover 724 current and 544 common-date fields, with signed crosses and matched members. |
| Ratio rows | [Public-source checks](verification/ratios.json) reproduced 11/12 inputs. The two existing slopes and VIX keep their identities. US–DE is blocked. SPX/UTEN uses adjusted ETF returns. Cross-market ratios align by session date and retain local close-time differences. |
| Driver residuals | [Independent QR replay](redteam/driver/README.md) checked 98 FX and index targets. 77 had both horizons. The captured Drivers release predates the new fit archive. All 154 shown observations use **labelled pre-window refits**, with 4 more masked for early closes. Missing histories and stale drivers produce no flag. |
| Context only | [SHA-256 receipt](definitions.sha256.json) frozen at 2026-12-14 23:57:17 UTC. [Replication](redteam/context.json) checked 2,004 cells, 861 eligible and 1,143 marked *too few*, with 861,000 resamples. [Exact ties](redteam/context_ties.json) explain 6 historical tercile changes between native TL1 arithmetic and whole-bp E1, 0 current. No selection by outcome. **A58/C01 found no tradable edge.** |
| Changes | [Event replay](verification/changes.json) checked 9 event types over 42 × 60 sessions. The text held 66/66 events and all asset rows in **11,559 UTF-8 bytes**. When crowded, the count identifies any omitted tail. JSON keeps the full list. |
| Technicals studies | [Independent ranks](verification/study_ranks.json) matched 3,864 percentiles within display precision and 574 new study flags. Exact rational ranks identified split ties on US2Y30Y, US30Y. [Correction](verification/band_ties.json) reduced 243 disagreements in 26,685 windows to 0, with 0 tail-class changes. Original A51 cells stay unchanged. |

### Readability and tests

- [Phone and desktop checks](ui/README.md) used local Chromium, simulated service responses and public-derived data. At 390 px, the largest Trend table overflow dropped from 52 to 0 px. Visible TL1 dates rose from 0/42 to 53/53. Delayed names in current notices fell from 1 to 0. The [Singapore-midnight check](ui/ny_clocks.json) covers US winter and summer closes. The private chart comparison rejects wrong build or timeframe and measures the last valid print. No authenticated integration was exercised.
- [Verified suites](verification/receipt.json) · focused Technicals/TL1 plus related timing tests **117 → 182**. Broader Python checks **972 → 1,144**, plus 19 subtests each. Node **280 → 286** plus 7 standalone runs per checkout. The focused tests are a subset. No SQL or authenticated tests ran.
- **Unrelated failure preserved.** `scripts/exa_sweep/tests/test_cb_feeds.py:253` expects a 19-call cap. The existing prompt allows 20. It failed in both checkouts. The other 17 assembled standalone Python files exited successfully.
- [Reproduction and review order](verification/README.md). The [workflow checks](verification/jobs.json) cover only the two authorized jobs. The [unchanged bundle and deskpack readers](verification/consumers.json) accepted both file sets. The local build used a matching, locally generated Technicals companion because the captured data branch predates it. Nothing was published to a live data branch. The five downstream readers can consume the same artifact after deployment. Editing those consumers was outside scope.
