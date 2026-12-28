# C03 · G10 and Asia event reactions

[PM readout](results.md) · [Daily digest](upcoming.json) · [JSON Schema](upcoming.schema.json) · [All reaction cells](reaction_table.csv) · [Checks](checks.csv) · [Frozen specification](definitions.md)

The historical sample ends **14 December 2026, 23:51:24 UTC**. The daily file has its own `as_of`. Full history includes retrospective consensus proxies. Use the `pre_only` results to see what changes when the release and both archival clocks must line up. The two panels overlap. The upcoming consensus timing class applies to that quote alone. The main forward slopes use the primary panel. Look under `strict_joint` and `strict_pooled` for the separate timing sensitivity.

## Daily run

Run from `research/c03` under Python 3.12 with the packages in [requirements.txt](code/requirements.txt). The default call replaces **only** `upcoming.json` via an atomic rename. It verifies the historical input hashes, reads fitted coefficients and never reopens the test sample.

```sh
python refresh_upcoming.py
```

For a historical calendar check, use `python refresh_upcoming.py --offline --as-of 2026-12-15T01:36:55Z --output /tmp/c03-check.json`. The offline path reads only the pinned calendar and regime snapshots. A live run may acquire fresher dates and survey fields. The live refresh makes bounded public requests. Inspect `feed_status`, `clock_basis`, `status`, `quote_age_hours`, `policy_as_of`, `policy_stale_days`, `vix_as_of` and `vix_stale_days` before quoting. Mid-session retrieval does not turn the current day's uncompleted VIX session into a close.

| Field | Interpretation for a digest |
|---|---|
| `as_of`, `through_utc_exclusive` | A rolling 14 × 24 hour UTC interval. Filter on `release_utc` when present. A date-only entry can overlap a boundary day. Treat `indicative_utc` and `clock_alternatives` as provisional. |
| `events[]` | One row per target. Use `event` and `release_date` as the calendar identity. Retain `simultaneous` and `press_conference_utc`. No second signal for a press conference. |
| `consensus` | In `consensus_unit`, with percentage rates expressed as levels. Numeric zero is a forecast. Null means no verified point. Preserve the provider, capture and timing class. Survey counts and snapshots of market pricing are separate. |
| `surprise_1sd` | In `surprise_unit`. A rate decision surprise is in bp. Zero SD means no dispersion in trailing errors. Zero `scale_nonzero` with positive `scale_n` means every outcome matched its survey. Null means too little usable history. Use `scale_n`, `scale_nonzero` and `scale_last_pair_utc`. |
| `assets[asset].expected_move_1sd` | Exact joint policy × VIX D0 slope for a positive one-SD shock when the current shock scale is positive. Read `joint.n`, `joint.nonzero` and `joint.max_x_weight`. Treat a large weight as concentration risk. |
| `assets[asset].working_move_1sd` | Support filter of at least 12 observations and five nonzero shocks. The first usable bucket wins in the order joint, policy, VIX, pooled. Name `working_regime` and `working_n` when quoting. Never pass a fallback off as joint. |
| `tradable_drift[]` | Only passing cells for this event, including any outside the current state. Require `matches_state` and check `strict_quote_available` for a strict-panel cell. A drift sign is relative to the **observed** D0 move after a nonzero surprise. It supplies no pre-event direction. |

For reported polls, `quote_age_hours` measures time since **capture**. Read the selected provider's `reported_polls[].published_utc` or `published_date` for the age of the original report. A missing publication time is unknown. Market pricing entries follow source order. Select by the latest `published_utc` for the same instrument, never by array position. The last array element may be an older report.

Both move fields are slopes from regressions with intercepts. A one-SD increase in the surprise changes the fitted response by the slope. That can differ substantially from the average observed on an upside miss. Include `working_hit_rate` and `working_max_x_weight`, and look up `mean_pos` and `mean_neg` on the corresponding D0, working-regime row before writing a directional statement.

The rolling size window drops expired observations at each refresh. `scale_input_cutoff_utc` is fixed. New outcomes, estimated slopes and drift labels require a separately registered research update. Daily calendar coverage is uneven beyond the publication fortnight. An empty array cannot prove that no release is due. Manually reviewed polls, futures pricing, positioning and the prose report are dated research snapshots.

## Reading the table

The unique CSV key is `event, asset, window, regime`. The header is the schema. Nulls are empty strings, counts can be zero, shares and R² are fractions. Output numbers use 12 significant digits. See [design.py](code/design.py) for every ID and [series.csv](series.csv) for actual tenor, symbol, timezone, local observation convention and the first and last usable dates.

- `primary` pools available survey sources after giving strict quotes priority. `pre_only/` in the regime key identifies strict timing and a separately scaled history. `stratum` is the regime without the prefix. `country` is the release market. `market` is the asset market. US local dollar exposure is DXY.
- `event_n` counts eligible price windows, `n_raw` adds the survey requirement and `n` additionally requires a trailing scale. Nonzero fields count surprises away from consensus. A constant nonzero error still gives no variation. `mean_abs_event` includes unpaired announcements in the primary panel. `mean_abs_at_consensus` is conditional on zero raw surprise.
- `slope_1sd` and `slope_step` are separate intercept regressions. The latter is per `step` units. Each has its own HAC t, R², sample and maximum contribution to centered regressor sum of squares. `hit_rate` compares the realized sign to the fitted response to a nonzero shock. `same_sign_share` ignores the slope. Positive and negative subsets have separate coefficients and averages. Deltas on pooled rows compare two adjacent three-year blocks.
- Rates use bp, VIX points, all other reactions 100 times log price changes. A positive local FX reaction is an appreciation against USD. Positive DXY means dollar strength. The event time can put the first mark on the next trading date. D1, D5 and D20 retain the same pre-event base as D0. Never add the moves of simultaneous targets.
- `DRIFT_1_5` slopes use the unaligned D5 minus D0 change. The drift test instead uses that change multiplied by the D0 sign. `is_` and `oos_` give separate aligned means, extension shares, inference, matched coverage and random-date comparisons. `direction` is fixed in development. Check `label` before interpreting it. `WATCH` fails at least one gate. All other windows are `DESCRIPTIVE`.

## Reproducibility

The registry at [93ec081](https://github.com/mayank201181/Claudemacrotrades/commit/93ec0813c7034db5bcb2ba0fbe87edf130480a0b) predates scoring. [905b905](https://github.com/mayank201181/Claudemacrotrades/commit/905b905c99764cb05b0eba8a227c3248bfc7c660) locks the ledgers, methods, public registers, normalized source hashes, development output and checks. [9feeef9](https://github.com/mayank201181/Claudemacrotrades/commit/9feeef91eeff7ea164979dfe3d10a3b24540ecaa) records the original holdout and calendar. The small [manifest](manifest.json) remains unchanged. Subsequent hashes belong to [seal.json](seal.json), [receipt.json](receipt.json) and [refresh_receipt.json](refresh_receipt.json).

### Verify the published files without a refit

Use a fresh checkout at the published version. No API key, database or raw-price cache is needed. The verifier reconstructs BH q-values from the saved p-values, checks labels and development fields, compares timing counts, audits the calendar and writes `checks.csv`. The report checker is read-only.

```sh
cd research/c03
CACHE="$(mktemp -d)"
python3.12 -m venv "$CACHE/venv"
. "$CACHE/venv/bin/activate"
python -m pip install -r code/requirements.txt
python code/design.py
python code/verify.py
python code/report.py --check
```

If a daily refresh has replaced `upcoming.json`, the historical PM report still refers to the original. To reconstruct it from a checkout with the publication commit in local history, use the following commands.

```sh
git show 9feeef91eeff7ea164979dfe3d10a3b24540ecaa:research/c03/upcoming.json > "$CACHE/initial.json"
python code/report.py --calendar "$CACHE/initial.json"
```

### Independent historical reproduction

These are instructions for a future independent reproduction. The release itself has one real holdout pass. Never use the daily command to score data. Use the same Python and package versions as the seal, a fresh external scratch directory and a Git checkout. Allow space for the source cache, intermediate files and tests. The original clean download cache used about 700 MB before development. All output except regenerated presentation files stays under `$CACHE`.

```sh
python -u code/build.py prepare --cache "$CACHE"
python -u code/build.py develop --cache "$CACHE" --work "$CACHE/replay" --reproduce
python -u code/build.py holdout --cache "$CACHE" --work "$CACHE/replay" --reproduce
cmp "$CACHE/replay/reaction_table.csv" reaction_table.csv
```

1. `prepare` reads prior releases and survey archives at immutable Git revisions, public publisher files and the hand-checked [source registers](code/supplements.md). It reconstructs the ledgers, policy and price marks, calendar and initial checks. For a populated cache use `--offline`. A second independently prepared directory can be passed to `--compare-cache`. The optional `--live-checks` compares a second price pull and the final VIX window, a check specific to the publication date.
2. `develop` first exercises synthetic panels, including a synthetic full grid. Real development data are limited to pre-2022 marks with endpoints purged at the split. [An independent calculation](code/development_check.py) checks 90 cells, including both units, HAC and signed drift. `development_drift.csv` keeps all 16,448 development tests. The full duplicate development table stays in scratch with its digest in the seal.
3. `holdout` requires matching hashes, a clean run directory and an exclusive start witness. The published run additionally required a committed seal on the named branch. A reproduction is explicitly marked, cannot change the published receipt and must produce the original table hash. A changed historical input is a reconstruction failure. Do not reinterpret it as a new version of the same test.
4. `python code/check_refresh.py --out "$CACHE/proof"` measures a live and offline refresh at a common new timestamp. It leaves the original publication files in place. `python code/report.py` renders the dated narrative from the original calendar, the sealed aggregates and the editorial analysis in the renderer. It never reads price histories.

Some public histories and web pages are mutable. Raw HTML metadata can change without changing the extracted fields. Historical revisions, vanished Git objects, changed vendor histories or unavailable documents can prevent byte-identical reproduction. The build checks pinned immutable inputs and the normalized hashes. [Input checks](input_checks.csv) record the two-cache comparison. Retrieval times, live diagnostics and any newly generated witness are run-specific. The original release contains normalized event rows and small source registers, excluding raw price histories and publisher documents.

## Lineage

| File | Contents |
|---|---|
| [events.csv](events.csv), [coverage.csv](coverage.csv) | UTC and local dates, first-print evidence, selected quote, raw archive, timing test, capture and commit, shock and both prior-only scales. Warm-up records are flagged. |
| [event_sources.csv](event_sources.csv), [US vintages](us_first_prints.csv), [exclusions](excluded_events.csv), [Asia exclusions](asia_archive_exclusions.csv) | Source keys and locators, backfile and vintage audit, unresolved clocks, vendor duplicates and omissions. |
| [timing_audit.csv](timing_audit.csv), [series.csv](series.csv), [regime_snapshot.json](regime_snapshot.json) | Selected pre/post clock examples, all series receipts and the dated policy/VIX fallback. |
| [positioning.csv](positioning.csv), [pricing](code/pricing_evidence.csv), [polls](code/calendar_polls.csv), [additional surveys](code/forward_polls.csv) | Public aggregate context, separate from the reaction study. CFTC TFF futures-only counts are in contracts. Percentiles are on a 0–100 scale. |
| [candidates.csv](candidates.csv), [development_drift.csv](development_drift.csv), [checks.csv](checks.csv) | Frozen grid, untouched development fields, and validation. `INFO` denotes a coverage disclosure and `FAIL` stops publication. |

[Pre-release sources](code/pre_sources.md) · [G10](code/g10_sources.md) · [Asia](code/asia_sources.md) · [Flash HICP](code/flash_sources.md) · [Sovereign yields](code/rates_sources.md) · [FX and equity](code/markets_sources.md) · [Calendar](code/calendar_sources.md) · [Unfilled sources](results.md#sources-wanted)
