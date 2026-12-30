# C09 | Reading and checking the research

**Start with the [16 December snapshot](odds_now.svg), [the three original leads](primary_readout.svg), [the study](study.md) or [the first 15 conditions](leads_for_pm.md) for the prospective questions.** The [odds map](odds_map.md) includes all 20 locked questions, era and regime cuts, miss costs and dated reversals. Its [CSV](odds_map.csv) carries the same order and joins to the [16 December 2026 observations](odds_now.csv) on ID.

## Look up a condition

The [offline reader](lookup_odds.py) needs only Python and the original [map](odds_map.csv) and [snapshot](odds_now.csv) beside the script. It verifies both hashes, joins the two tables by question ID and reads the historical cut without a network connection. It does not require a C08 checkout or market files.

```sh
python -I research/c09/lookup_odds.py --status active
python -I research/c09/lookup_odds.py Q09 --misses
python -I research/c09/lookup_odds.py --market SPX --json
```

* **Table.** With no ID the reader follows snapshot order. `active` includes fresh, continuing and cooldown observations. The displayed frequency uses earlier observations of the same status. Continuing and cooldown months may overlap. Inactive and unknown readings have no current comparison.
* **One question.** An ID shows its coverage, qualifying and latest turns, timing, fresh-episode history, diagnostics and separate era and regime matches. The grade always belongs to the fresh condition. `--misses` adds the US accounts. For example, Q10 shows 81/156 for continuing months and 19/23 for fresh onsets.
* **Structured output.** `--json` returns `questions` with the full original `snapshot` and `map` for each ID. Empty fields are null. In particular, a null `switched_on` means unknown. Use `snapshot.analogue_share` and `snapshot.analogue_matched` together. The fresh US comparison is `map.hit_rate` against `map.matched`. Probabilities are fractions, lift is in percentage points and moves are in percent. `--market` accepts SPX, NDX, RUT or DXY. A valid filter with no match returns an empty array.

## What each file counts

| File | Unit of observation |
|---|---|
| [Three leads](primary_readout.svg), [first-release outcomes](alarm_sequences.csv) | One row per release and market. Y and N identify whether the move had the indicated sign. M means no market window, U no usable match |
| [results.csv](results.csv) | One of three retrospective event questions with the assigned separate sample, original label and retrospective grade |
| [primary.csv](primary.csv), [episodes.csv](episodes.csv) | Full C08 US event test and the representative dates with their assigned publications |
| [Exact A2 counts](primary_counts.csv) | [How often the placebo tail counts a publication twice](replication.md#how-much-of-each-placebo-tail-repeats-a-release). For each possible hit count, the final three columns partition the total into sets reusing a release, sets with distinct releases but close dates, and sets with every gap over 270 days. Read the counts as text or arbitrary-precision integers |
| [Market event checks](event_marks.csv) | [Archived closes on the original dates](replication.md#do-other-archives-support-the-event-dates) for each of the 42 eligible SPX recoveries and 29 DXY peaks. A row is one event in one comparison archive |
| [null_top3.csv](null_top3.csv), [selection.json](selection.json) | C08 screen on each of 1,000 rotations and the observed ranking probabilities |
| [rotation_check.csv](rotation_check.csv), [digests](rotation_check.json) | [Independent comparison](replay_selection.md#every-shifted-comparison) of all C08 shifted period rows and assigned dates, including questions outside the ranking |
| [Shift counts](shift_audit.csv.gz) | [Actual circular displacements](replication.md#how-far-did-the-dates-move) on all 154 original and 5,938 wider-search histories, including both legs of paired conditions |
| [untouched.csv](untouched.csv), [crosscountry.csv](crosscountry.csv) | Each separate US measurement, national result and fixed pool. The label_test flag binds the assigned comparison |
| [forward.csv](forward.csv) | One market and horizon after a fresh US publication. The matched columns describe cases, control columns describe weighted comparison dates |
| [alarm_dates.csv](alarm_dates.csv) | Each first publication, observation status and first following target. The A2 fields locate that target in the original event episodes. The last two columns pair each retrospective release in the chain with its assigned event in the same order |
| [Alarm comparison](alarm_support.csv), [leg by date](alarm_windows.csv.gz), [input calendars](alarm_inputs.csv.gz) | [When the target occurred and became observable](replication.md#when-the-market-window-ended), plus the contribution of calendar hits and false alarms to the same published direction shares |
| [Moves by first publication](alarm_moves.csv), [control signs](alarm_control_signs.csv.gz), [comparison archives](alarm_archives.csv) | [Every A4 window after a first publication](replication.md#which-moves-followed-the-first-publication). Each control links by leg, sessions and release to the original date and weight. Repeated archive checks share windows |
| [sweep_log.csv](sweep_log.csv), [distributions.csv](distributions.csv) | Discovery batch and mode, including nonestimable variants. Batch zero is the overall distribution |
| [matched_exact.csv](matched_exact.csv), [matched_boundary.csv](matched_boundary.csv) | Corrected strict 5% counts, attainable tests and the 453 exact ties. The sealed log includes 140 of these ties from binary rounding. See the [reconciliation](replication.md#the-five-percent-boundary) |
| [matching.csv](matching.csv) | Whether the comparison pools can change the number of hits, with overlap and assignment counts for all 16 batches and the 20 questions. Selected rows also appear in batch totals |
| [Control dates](control_dates.csv.gz), [support](control_support.csv), [by previous state](transition_support.csv) | [What contributes to each matched comparison](replication.md#which-dates-contributed-to-the-lift), including the ten Q09 drawdown entries |
| [Lift by comparison](lift_breakdown.svg), [totals](lift_breakdown.csv), [by date](lift_by_date.csv.gz) | [Contributions to the same 60 US lifts](replication.md#what-was-different-on-the-comparison-dates) from state, turn and repeat status. A separate breakdown uses the onset publication evidence |
| [spacing.csv](spacing.csv) | [Exact counts](replication.md#spacing-of-the-comparison-dates) of matched sets respecting the episode gap and, separately, of sets avoiding the original case dates. The large integers require a text or arbitrary-precision reader |
| [Timing by question](timing_summary.csv), [exact counts](timing_counts.csv) | [Pending results and reuse of original hit dates](replication.md#which-comparison-dates-were-still-open) in the same US placebo sets. Counts use arbitrary-precision integers |
| [vector_check.csv](vector_check.csv), [run digests](draw_check.json) | Defined and missing scores and the largest discrepancy for every batch across the three discovery simulations |
| [Release inputs](release_inputs.csv.gz), [checks](release_check.csv), [coverage gaps](release_gaps.csv) | Dated issues and hashes for 19 US series, results by clock and the individual months that still rely on the C08 archive |
| [Fuel histories](fuel_history.csv) | [First issue, contemporaneous reprints and later workbook](replication.md#q16-and-the-eia-reprints) on the original 415 petroleum assessments. A blank as-of sign indicates incomplete dated coverage |
| [Curve dates](curve_vintages.csv), [ALFRED hashes](curve_inputs.csv.gz), [Board issues](h15_issues.csv) | [Availability by day seven](replication.md#when-the-us-monthly-spreads-were-available) of all seven months behind each US spread assessment. Each sign column checks agreement with the signed assessment, including zeros. A blank leaves it unverified |
| [Spread histories](spread_history.csv), [additional issues](spread_documents.csv) | [How monthly aggregation affects the turn](replication.md#how-much-does-rounding-matter-for-the-curve). The sign columns give the reconstructed direction. The adjacent `_equal` columns count exact matches among seven monthly spreads. Blanks mean an incomplete history |
| [Joint-market history checks](joint_prefix.csv), [receipt](joint_prefix.json) | [One per ordered pair, tenor and starting year](replication.md#could-later-market-data-change-an-earlier-joint-input). Each comparison includes the whole earlier history available at the date of issue |
| [Publication cutoffs](prefix_check.csv), [each signal](prefix_clocks.csv.gz), [receipt](prefix_receipt.json) | [Rebuilding at every release](replication.md#rebuilding-at-every-release) for the 5,763 constructed discovery histories. The 175 inherited C08 histories are identified separately |
| [Inherited records](inherited_check.csv), [additional inputs](inherited_inputs.csv.gz) | [Source coverage for all 175 C08 histories](replication.md#inherited-discovery-records). Three mutually exclusive counts separate full input reconstruction, timing only and signed calendar only |
| [Survey and labour vintages](survey_vintages.csv), [dated uses](survey_uses.csv), [input hashes](survey_inputs.csv.gz) | [Dated signs](replication.md#what-was-visible-in-the-survey-and-labour-data) of six monthly inputs, on their original schedules and again for the exact assigned reference month at each available decision. A blank sign means unverified. A zero means no turn |
| [Factory hours chart](revision_path.svg), [31 assignments](revision_path.csv), [changes](revision_signs.csv.gz), [monthly records](hours_reports.csv), [hashes](revision_editions.csv.gz) | [When the turns appeared](replication.md#when-did-the-missing-turns-appear) in employment and Philadelphia Fed releases. Eight Q03 assignments stayed absent from the scheduled day through the end of the 63 sessions |
| [Saved monthly reports](survey_history.csv.gz), [additional hashes](survey_reports.csv.gz) | [The Q13 turn depends on how historical revisions are handled](replication.md#what-changes-when-reports-are-saved-separately). Two full monthly histories, two calendars, individual issues and an earlier OECD version check the original assessments |
| [Claims dates](claims_audit.csv), [gaps](claims_gaps.csv), [input hashes](claims_issues.csv.gz) | [First prints and revisions](replication.md#when-the-claims-turns-disappear) on 87 Q02, Q05 and Q14 assignments and 254 incomplete histories |
| [Sahm inputs](sahm_history.csv.gz) | [Dated unemployment histories](replication.md#could-the-sahm-input-have-been-calculated) and checks on each of the 25 assignments, including dates before publication of the indicator |
| [Manufacturing timing](ism_timing.csv), [older snapshot](ism_inputs.csv) | [Comparison with the dated calendars and an older Fed data export](replication.md#how-much-of-the-ism-history-can-be-checked). Dated counts exclude dummy times. Calendar agreement checks values even when timestamps are missing |
| [Historical PMI weights](pmi_formula.csv), [documents and hashes](pmi_documents.csv) | [The 2001–07 headline](replication.md#the-2001-07-pmi-history) changed between the 2007 and 2008 archives. The 2001 turn moves by two months |
| [PMI figures](pmi_charts.csv), [assessment signs](pmi_chart_signs.csv) | [Chart histories](replication.md#what-the-fed-plotted) from three Fed supplements. The 1985 and 2001 PMI turns appear earlier in two editions |
| [PMI timeline](pmi_timeline.csv), [UK charts](pmi_uk_charts.csv), [issue hashes](pmi_issue_files.csv) | [Release timing](replication.md#when-the-pmi-could-have-arrived) against 240 dated reports and six Bank of England histories. The first session is a calendar check. Blank publication dates remain unknown |
| [Industrial production months](ip_months.csv), [turns](ip_signs.csv) | [Initial monthly growth](replication.md#two-archives-of-initial-monthly-industrial-production-growth) checked against the first ALFRED issue containing each new observation. L3 and Q12 use the same signed assessment |
| [Fed decisions](fed_statements.csv), [time sources](fed_inputs.csv) | [Publication time and implementation date](replication.md#when-the-us-policy-state-changed) of every eligible US policy change. A blank time means that source supplied no time. Onsets count overlapping questions separately |
| [US states](state_review.csv), [source hashes](market_inputs.csv), [overlap](market_overlap.csv) | [Market archive comparison](replication.md#checking-us-market-states-and-endpoints) for all 683 US month-ends and the partial cut. Binary fields use 1 for true, 0 for false and a blank for unavailable. Each VIX reading identifies its history relative to launch |
| [Endpoint checks](endpoint_audit.csv), [mapped cases](endpoint_uses.csv) | Terminal signs on the original entry and end dates by market and horizon. The case table gives the absolute return difference in percentage points when both providers have both dates |
| [US paths](path_checks.csv.gz), [extra archive hashes](path_files.csv) | [Comparison of every close](replication.md#how-much-do-the-paths-depend-on-the-price-source) on all 486 US onsets. A path may have several comparison archives. The three move gaps are absolute differences in percentage points |
| [Daily 2s10s check](slope_review.csv), [source inventory](slope_inputs.csv.gz) | [Which daily curve observations were documented by the decision date](replication.md#daily-curve-availability) for Q12, Q15 and Q20. Includes the prior date needed to assess a switch |
| [US phase dates](phase_review.csv) | [Inputs behind each match](replication.md#which-phase-set-the-match) at the 63 original US episodes, 137 first alarms and 684 observation dates. Each row is a date, which can have several roles. The final fields describe the vintage comparison only |
| [Overseas phase dates](international_phase.csv.gz) | [Daily control labels](replication.md#matching-outside-the-us) in the 13 other discovery countries and the OECD aggregate, grouped into intervals. Counts use the previous day at each scheduled month-end |
| [Two selection tests](selection_ranks.svg), [directional breakdown](selection_mix.svg), [786 targets](selection_mix.csv) | [Direction of the shifted leaders](replication.md#why-the-search-favours-equity-downside), with identical forward eligibility for both sides of each target |
| [selection_support.csv](selection_support.csv), [selection_limits.csv](selection_limits.csv) | Attainable score ranges with the observed matching margins fixed, across B and for the three B anchors and 20 forward questions |
| [anchor_neighbours.csv](anchor_neighbours.csv), [surface.csv](surface.csv) | Original event neighbourhood cuts and grouped substitute distributions |
| [neighbour_support.csv](neighbour_support.csv), [neighbour_cells.csv](neighbour_cells.csv) | Breadth and shared dates of the three B event neighbourhoods and 20 locked US forward questions. Each summary excludes its selected cell. The constituent file also marks the selected cell |
| [horizon_counts.csv](horizon_counts.csv), [horizon_paths.csv](horizon_paths.csv) | [Observed directions at each horizon](horizon_chart.svg). The 60 original cells keep their own bases and dates. Reversals count only the 485 question–date pairs with three endpoints. Dates without an observed close stay blank |
| [sample_reuse.csv](sample_reuse.csv) | Repeated clocks, episode dates and exact comparison records for the whole grid, each batch and all 23 neighbourhoods |
| [record_identity.csv](record_identity.csv), [leader_identity.csv](leader_identity.csv) | [Exact comparison of all weighted dates and responses](replication.md#how-many-comparisons-were-identical) and shared tests in each of the 1,001 discovery trios |
| [shortlist.csv](shortlist.csv), [holdout.csv](holdout.csv) | The exact discovery lock, then each question's separate comparison. Map rank only changes the display order by grade |
| [holdout_surface.csv](holdout_surface.csv) | Aggregate comparisons for every other cell by family, mode and projection. No unshortlisted individual validation result is released |
| [odds_map.csv](odds_map.csv), [odds_now.csv](odds_now.csv) | A graded question, then its distinct reading at the cut. A blank switched_on is unknown |
| [Permit vintages](permit_audit.csv), [documents](permit_documents.csv) | [Timing and revision checks](replication.md#how-reliable-were-the-permits-turns) for 22 Q09 onsets, the current upturn and subsequent reversal |
| [Permits clock](permit_assessments.csv), [changes](permit_changes.csv), [editions](permit_editions.csv.gz) | [All 318 dated assessments and the December window](replication.md#the-permits-window-at-the-cut). The sign records a trough (+1), peak (−1) or neither (0). Margins are percentage points of annual growth. Blanks indicate no assigned turn or decision |
| [Cut coverage](cut_coverage.csv) | [Why seven readings are unknown](replication.md#the-seven-unknown-readings). The same explanation appears under coverage_detail in the snapshot |
| [release_evidence.csv](release_evidence.csv) | [Evidence for each assigned turn](odds_map.md#could-the-desk-have-seen-the-turn) on the 486 US onsets and 20 cut observations. The source column points to the underlying check |
| [month_end.csv](month_end.csv) | The same 20 release windows aged to 31 December, using only information available at the cut. Category is conditional on observing the required market state, current data and a valid phase. No later market observation enters |
| [flag_history.csv.gz](flag_history.csv.gz), [run_support.csv](run_support.csv) | All 4,192 active US month-ends through November, including 240 without measurable outcomes. The summary separates onsets, continuations and early restarts |
| [repeat_history.csv.gz](repeat_history.csv.gz), [repeat_support.csv](repeat_support.csv) | Which qualifying turns changed since the previous active date, which windows overlapped and how each month contributed to the original lift |
| [question_overlap.csv](question_overlap.csv) | [All 190 pairs](odds_map.md#which-flags-share-the-same-evidence) by joint dates, market windows and shared turn dates. The last four columns concern the exact pair of current statuses when both conditions are active |
| [odds_splits.csv](odds_splits.csv), [odds_moves.csv](odds_moves.csv) | The US samples rematched within era or regime, and raw forward changes by ID |
| [Q09 high VIX](regime_q09.svg), [regime support](regime_support.csv), [cases](regime_cases.csv), [weights](regime_weights.csv) | [Date-level contributions](replication.md#which-regimes-supplied-the-lift) for all 140 existing US regime splits and how their baselines relate to the original match |
| [Equity distributions](equity_paths.svg) | All 107 US question-date pairs for equity downside over 126 sessions. Horizontal position shows the signed move. Vertical offsets only prevent dots from covering one another |
| [odds_comparisons.csv](odds_comparisons.csv), [transfer_markets.csv](transfer_markets.csv) | Pooled comparisons then their country components, including unavailable markets |
| [Timing chart](transfer_timing.svg), [components](transfer_components.csv) | How much of the original geographic lift came from [the same US dates and dated releases](replication.md#where-the-geographic-lift-came-from). Each partition adds to the same total |
| [transfer_dates.csv](transfer_dates.csv) | Every odd-country decision date per locked question, its US timing overlap and its contributions to the two published geographic weights |
| [odds_episodes.csv](odds_episodes.csv) | Each original or transferred onset with decision, release, entry and terminal dates, gross move, control probability and path summary |
| [turn_attribution.csv](turn_attribution.csv) | The prior month, state switch, release age window, qualifying turns and subsequent reversals known at each US decision and at the cut |
| [permit_history.csv](permit_history.csv), [chart](permit_history.svg) | The 22 shared Q09 dates in cells 6663717, 6663719 and 6663721. The three signs compare terminal SPX with the same next-session close. Only the 21-session change is a return in percent |
| [failures.csv](failures.csv), [failure_paths.csv](failure_paths.csv) | Each recorded miss, then the same misses with maximum excursion and concurrent US directions. The 105 US misses also show the [last favourable date, policy changes and trend shifts](replication.md#what-happened-before-a-miss) |
| [failure_context.csv](failure_context.csv) | [Dated Fed accounts](replication.md#reading-the-fed-accounts) for the 99 distinct US windows in the [miss tables](odds_map.md#misses). These describe events retrospectively |

* **Formulas.** Shares and p-values use 0–1. Fields ending in pp are percentage points. The movement unit is a simple percentage change, a basis-point change or volatility points as printed. A positive raw change always means a higher quote. For the direct yen check the quote is USDJPY and the tested direction is inverted. For foreign comparisons the market column of the pooled record identifies the original question. Consult the national table for the actual local instrument.
* **Size and path.** In the map, hit and miss contributions each divide the sum of the corresponding US index changes by the total number of episodes. They add to `move_mean`, the unweighted arithmetic mean. The median opposite excursion on hits and median favourable excursion on misses retain the sign of the raw index move. Both include the starting close, so a path that stayed entirely on the terminal side contributes zero. The two count fields require a strict move across the starting close. No time ordering between extremes is inferred.
* **Reproducing the quartiles.** For all moves and misses, [the original calculation](forward.py) takes the first sorted observation reaching the requested cumulative share and averages it with the next observation at an exact boundary. Matched dates use their comparison weights. For Q09, 25% of 22 is 5.5, so the sixth move gives −6.07%. The [timing fields](detail.py) and supplementary [hit-only ranges](evidence.py) use linear interpolation at zero-based rank `p × (n − 1)`. The two conventions give the same median for equally weighted observations. The [read-only audit](audit_release.py) checks both against the [published episodes](odds_episodes.csv).
* **Independent episodes.** In the forward files n_events counts active eligible month-ends. n_episodes counts retained onsets with coverage, phase and the entire outcome. At the cut the analogue fields use fresh episodes only for fresh readings. Continuing and cooldown rows instead use overlapping months of that same type. Grade always describes the original fresh question. prior_day_phase is the matching label. It is separate from the Fed policy state. A positive quality flag refers to that assessment's constituent clocks and can reflect a publication convention.
* **Aging.** Monthly signals older than 62 days from availability or 125 days from the end of the reference month are stale. Insufficient assessments, missing states and stale required inputs leave the reading unknown. Daily markets can be at most one completed US session behind. Both date and session ages appear in the snapshot. The side fields refer to oriented series. A later opposite turn can be outside the eligible lookback. The separate opposite_in_window field identifies that distinction.
* **Runs.** Month one means an onset or early restart. Count consecutive on-months including the provisional December flag for the current age. The snapshot uses the existing historical sample of the same status. `analogue_runs` counts distinct run starts. `analogue_runs_reaching_age` counts starts with a measured observation at least as old as the current one. `analogue_prior_open` counts dates when the previous measured observation of the same status still had a terminal date strictly ahead. `analogue_current_run` counts measured observations already in today's run. The age and overlap counts describe dependence without conditioning the rate on age. The incomplete month contributes no outcomes.
* **Timing.** The [publication trace](turn_attribution.py) reads signed ledgers and prior month-end states. It takes the market state and staleness flags at the partial month from the snapshot. State codes are 1 for present, 0 absent and −1 unavailable. The unfiltered state is always present. A prior turn still fits if it was already in the window one month earlier and has yet to expire when a market condition switches on. Unchanged means there is no newer qualifying turn on either leg. Since then an opposing print can fall inside the window or be too recent. The snapshot's latest_turn_still_opposite also checks whether a subsequent turn restored the required sign. These flags explain the original onsets and leave the samples and grades fixed.
* **Choice of sample.** Each US market question uses the sign of its own quoted close change. Transfer to other economies is separate from transfer across history. Even countries are the discovery comparison, odd countries determine the grade for all 20 tickers and conditions on this list. Distinct dates and common blocks expose reuse across countries. One-sided exact tails condition on the within-country matching law. The reported 90% ranges use common time blocks and exclude selection uncertainty.
* **Transfer dates.** `odd_shared_us_dates` in the map counts dates. The fields `odd_same_us_date_n`, `odd_same_turns_n`, `odd_within_spacing_n` and `odd_outside_spacing_n` count country observations. The first three are nested. The second uses the same assigned release or exact pair on any US decision for that question. The third considers both earlier and later US decisions, including equality at the prescribed spacing. The final two sum to the full held count. The overlap calculation uses only recorded episodes. It never changes the sample. For one date, divide hits minus summed matched probabilities by the total country count across all dates and multiply by 100 to get the pooled contribution in pp. For the equal-block contribution, replace the denominator by that block's country observation count times the number of blocks. US moves appear only on shared dates.

### Publication fields

The [release check](release_evidence.py) adds seven columns to the historical map **after** grading. The first five `n_release_` counts sum to `n_episodes`. Each US onset counts once, using both legs where required.

* `archive` requires dated support for every turn. This can be an initial issue, a historical vintage as of the scheduled date, a spread reconstructed from available components or a dated report capture. It does not certify a first print for every component.
* `calendar` relies on at least one dated ISM calendar with seven non-placeholder dates and a matching turn. The other leg must also have support. `market` covers Q17 and Q19, whose underlying histories were rebuilt at each publication cutoff.
* `unverified` means at least one leg has incomplete evidence. `absent` takes priority if a dated vintage lacks the required sign. Of eleven such onsets, eight lack that direction anywhere in the fully observed lookback. The `none_in_complete_window` count identifies these. The `older_export_conflict` count records a separate check against a later ISM snapshot. These two extra fields are subsets.

At the cut, `leg1_release_status` and `leg2_release_status` use the same categories, with methods alongside. `no_turn` means the assigned lookback has no qualifying turn on that leg. A blank second leg is inapplicable. The checks describe only the turn, so the date of the latest assessment, staleness, reversals and market state still matter. A dated turn can coexist with an unknown or inactive reading. The original quality flags retain their original meaning.

For Q01, Q11 and Q13 only, `leg1_saved_report_sign` checks that same scheduled Philadelphia Fed assessment using one separately stored ALFRED observation per reference month. A 1 means an upturn, −1 a downturn and 0 neither. Other rows are blank. A disagreement with the full history available on the scheduled date is a warning about revisions. All flags still use the original frozen series.

The first four `n_vix_` columns count US onsets with a wholly prelaunch, mixed, wholly postlaunch or missing 253-close window. They sum to `n_episodes`. The two additional counts identify high readings before launch and classifications that change on the FRED calendar. The latter requires a reading in both archives and agreement when FRED is sampled on the original dates. These fields describe historical coverage only.

## Read-only verification

Run these commands from the root of this draft's checkout. The first two use only Python 3.12 and published files. The audit verifies both source briefs, so a sparse checkout needs `astra_tasks/C09_confirm_top3_turning_point_leads.md` and `astra_tasks/C09_addendum_odds_map.md` alongside `research/c09`. The third command also verifies the historic Git objects named by the seals and decompresses every archive entry. A shallow snapshot without those commits can use the full archive option alone.

```sh
python -I research/c09/audit_release.py
python -I research/c09/lookup_cell.py 45691 92478 328 6663717
python -I research/c09/audit_release.py --full --git
```

The example IDs are the three retrospective anchors and Q09. To rebuild the map tables from released summaries in a disposable copy, run the following with pandas and NumPy. The original snapshot and the discovery event-era table are already published. The commands neither open the validation sample nor change the sealed inputs.

```sh
python research/c09/failure_paths.py
python -I research/c09/turn_attribution.py
python -I research/c09/release_evidence.py
python -I research/c09/control_dates.py
python research/c09/evidence.py
python research/c09/lift_breakdown.py
python research/c09/regime_support.py --write
python research/c09/regime_picture.py --write
python research/c09/repeat_support.py --write
python research/c09/revision_path.py --chart
python research/c09/selection_chart.py
python research/c09/primary_picture.py
python research/c09/transfer_attribution.py
python research/c09/horizon_paths.py
python research/c09/month_end.py
python -I research/c09/odds_chart.py
python research/c09/equity_paths.py
python research/c09/permit_history.py
python research/c09/report_odds.py
```

### Compact archive

[archive.csv](archive.csv) gives both compressed and decoded SHA-256 values and inclusive cell bounds. [sweep.csv.gz](sweep.csv.gz) contains every zero-based ID in order. The aligned [inference files](inference/) add one row per ID in those same bounds. Line one in each stream is the header. The first ID occupies its first data line. Join a plan to its [target](targets.csv) using the menu and the slot equal to cell minus first_cell, as shown by the [standard-library reader](lookup_cell.py). A [signal](signals.csv) identifies the economic source, direction filter and clock. [Later common starts](common_signals.csv) retain the same signal IDs.

* Reconstruct the hit rate as hits divided by n_episodes. matched_ppm is the matched probability rounded to millionths. Minus one is missing. This permits a rounding difference of 0.00005 pp in reconstructed lift. All rankings, corrections and the high-precision published shortlist were computed before compression.
* The adjusted RW p is (1 + rw_ge) / 2,001 and full-grid selection p is (1 + selection_ge) / 1,001. The BH q-value is explicit. The aligned files give the exact marginal tail rounded to seven significant digits, studentised score, deflated score diagnostic, row rotation and state permutation counts, and era masks. The low three bits in each era mask correspond to pre-2000, 2000–17 and 2018 onward. The matched tail for an empty test is one. A missing t does not earn a rejection.
* A row rotation and a full-grid maximum answer different questions. The valid columns count rankable draws of each kind. In a qualifying row, the plus-one fraction of its own exceedances uses all 1,000 draws. An absent state test has no p-value. An unrankable observed row never passes selection. See the [full protocol](grid.md) for sparse cases and the [raw maxima](null_top3_b.csv) for all draws.

### Reproduce discovery without quotes

The independent implementations require only the signed ledgers in this directory and the C08 phase history. They take a filesystem path to a new scratch directory outside Git, use GNU C++17 with zlib and require Python and NumPy. Each reconstruction verifies the phase digest. The following uses the full pinned C08 commit already fetched into Git. Use the exact commit from [the C08 draft](https://github.com/mayank201181/Claudemacrotrades/pull/640). For a shorter check, add `--sample` to replay_full and replay_null for 195 prespecified IDs and stop there.

```sh
export C09_WORK="$(mktemp -d)"
mkdir -p "$C09_WORK/research/c08"
git show 8846f188b0bd13b90871bacee41f002330182bb3:research/c08/phase_changes.csv.gz > "$C09_WORK/research/c08/phase_changes.csv.gz"
python research/c09/replay_full.py --work "$C09_WORK" --private "$C09_WORK/observed"
python research/c09/replay_null.py --work "$C09_WORK" --private "$C09_WORK/null"
python research/c09/replay_blocks.py --work "$C09_WORK" --private "$C09_WORK/blocks"
python research/c09/replay_binary.py --work "$C09_WORK" --private "$C09_WORK/binary"
python research/c09/replay_dates.py --work "$C09_WORK" --private "$C09_WORK/dates"
python research/c09/replay_vectors.py --work "$C09_WORK" --private "$C09_WORK/vectors" --threads 3
python research/c09/audit_archive.py --work "$C09_WORK" --out "$C09_WORK/checked.json"
python research/c09/match_precision.py --work "$C09_WORK" --private "$C09_WORK/exact"
python research/c09/audit_order.py --work "$C09_WORK"
python research/c09/selection_support.py --work "$C09_WORK"
python research/c09/sample_reuse.py --work "$C09_WORK"
python research/c09/record_identity.py --work "$C09_WORK" --private "$C09_WORK/identity"
git show 8846f188b0bd13b90871bacee41f002330182bb3:research/c08/lead_calendar.csv.gz > "$C09_WORK/research/c08/lead_calendar.csv.gz"
python research/c09/shift_audit.py --work "$C09_WORK"
```

After the public replay, `python research/c09/neighbour_support.py --work "$C09_WORK"` rebuilds the two neighbourhood tables from the fixed discovery ledgers. Dates are compared as sets. The Jaccard fraction is the size of the intersection divided by the size of the union with the anchor. The calendar hash covers ascending day offsets from 1900-01-01 encoded as unsigned little-endian 16-bit integers. The event anchors use the B partition, including the shorter US PMI sample.

The [reuse audit](sample_reuse.py) compares clocks within the same series and effective start using the signed ledger hash, fixing sides, any second leg, window, state and target. The matched comparison uses complete bytes for the target ID and all observed days, hits and within-stratum counts. Those counts are population, positives and anchors. Different conditions can have the same observed record and differ under rotation. For neighbourhoods, remove every copy of the selected observation under each grouping before counting alternatives once. Calendar and matched counts omit empty records. For each forward sign pair, the sum of the lifts equals the matched flat rate less the observed flat rate. Neither the number of calendars nor the number of distinct records estimates an independent trial count.

From replay_blocks onward, install pandas and SciPy as well. The checks rebuild the calendar bootstrap, compare all 18 columns per cell against the compressed files, reconstruct strict 5% counts with integer arithmetic and verify the locked order. The full sequence uses about 3 GB of scratch space. It does not need the original production binaries or private inputs. The [comparison record](archive_audit.json) includes the actual release run's file digests and times. Numerical tolerances and ties are covered in the [replication note](replication.md#rebuilding-the-public-archives).

The [binary reconstruction](replay_binary.py) restores the original discovery input and weight files byte for byte from the public ledgers. [Input hashes](engine_inputs.json) are from the staging record saved at 07:14:21 UTC. The [date check](replay_dates.py) replays the same 1,000 matched draws using individual dates. Its [results](matching.csv) distinguish exhausted pools from pools where all dates had the same hit outcome. The expected overlap is in dates per matched set summed over questions. Divide the observed sum by 1,000 for comparable units. The [vector check](replay_vectors.py) also requires OpenMP support. It compares [all defined scores and missing masks](replication.md#every-matching-assignment-and-simulation-score).

The independent [observed replay](replay_full.md) and [rotation replay](replay_null.md) record the private binary stream hashes and tolerances. These reruns reconstruct discovery only. The [replication report](replication.md) covers the deeper staged source checks, numerical differences and diversity limits. [Original red team](redteam.md) · [Forward timing](redteam_b.md) · [Transfer concentration](redteam_transfer.md)

### Test suite

For the public suite keep the existing `hybrid/` package beside `research/` in this checkout. The joint-input tests import its scanner and evolving contract code. The scratch folder below is for the original C08 modules. The two omitted integration checks use the exact original daily DXY, SPX and NDX captures. With those staged, use the full suite without the filter. Neither command invokes the opening.

```sh
export C09_WORK="$(mktemp -d)"
mkdir -p "$C09_WORK/discovery"
git archive 8846f188b0bd13b90871bacee41f002330182bb3 research/c08 | tar -x -C "$C09_WORK"
python -m pytest -q -W error research/c09 -k 'not test_c08_detector_equality and not test_future_endpoints_and_censor'
python research/c09/replay_primary.py
python research/c09/timing_counts.py
python research/c09/run_history.py --check
python research/c09/alarm_dates.py --check
```

The [first-release reconciliation](alarm_dates.py) uses C08 issue dates, target dates and prior-day phases together with the published support mask and the two original results tables. First group same-sign turns, then check phase and continuous coverage of days 30 through 270. The eligible field is the C08 quality flag for the first publication. A missing target outside support is unscored. Repeated alarms inside a chain cannot start a new clock even if they explain a subsequent event.

The [monthly reconstruction](run_history.py) needs only the pinned phase ledger and this draft's signed discovery files. It reproduces all 3,952 measured historical flags, including the comparison pool for each. It forms the runs before checking the future horizon, so an unmeasured month still consumes its spacing. A row of `run_support.csv` counts each measured run once within its status. The same run can contain a fresh observation and several continuations.

## Source history and limits

The [issue-by-issue check](replication.md#rechecking-archived-us-publications) goes back one step further than the signed panels for 19 US sources. It covers every Q09 permit assessment, including both current turns. The Labor Department host was off-list. ALFRED and the pinned C08 calendar cover that history. The [coverage file](release_gaps.csv) identifies every monthly window with an unavailable primary document, including nine uses by Q02, Q05 and Q14.

* **Event dates.** C08 commit 8846f188b0bd13b90871bacee41f002330182bb3 supplies the dated events, confirmation flags, signed lead ledger and prior-day phases. [manifest.json](manifest.json) binds every file and each primary calendar. [calendars.py](calendars.py) wraps the original candidate and alarm functions. [c08_support.json.gz](c08_support.json.gz) contains bit masks, with no market quotes.
* **US macro.** [Release files and hashes](realtime_sources.csv) include ALFRED INDPRO issues, Fed G.17, dated survey captures and regional surveys. [Reconstruction](realtime_inputs.py) retains the first new reference month in each release, allowing two months in a catch-up issue. It skips 28 revision-only vintages and recovers 1,200 first monthly observations. Direct FRED and ALFRED CSV requests returned HTTP 503. The public text reader fetched those same URLs. Receipts hash the parsed CSV with LF endings. ISM and PR Newswire were off the permitted list. The C08 archive, dated source titles and pinned public mirrors supply the headline and survey components. An assumed publication lag cannot establish a first print.
* **National activity and FX.** [OECD clocks](oecd_sources.csv) match the C08 input fingerprints. [External receipts](external_sources.csv) identify the revised OECD BCICP and BIS broad nominal effective indices. [FX receipts](fx_sources.csv) include the C08 exchange, New York close and supplemental-hour checks. DXY ends one day before the cut. Early reconstructions and sparse crosses are identified by their own coverage.
* **Yields.** [The yield register](yield_sources.csv) contains the Fed H.15 monthly archive, the 1y precursor and all local proxy hashes. The German and Canadian publishers were off-list, so the pinned ratesplot exports supply their curves. The BoE endpoint returned 403. Two pinned public extracts agreed over 2,681 common sessions. Japan uses the Ministry of Finance backfill floors and Australia uses RBA F2. The same register identifies the allowed mirrors for the off-list MAS, FBIL, China, Swiss and New Zealand sources. OECD long less short is explicitly identified when used.
* **Equities and cash.** [The source table](cash_sources.csv) identifies endpoint URLs, hashes and last available dates. Of 39 comparable C08 daily frames, 32 match byte for byte. NDX, FTSE, TSX, KLSE, BOVESPA, OMX30 and FTSEMIB use the pinned C04 history plus a tail confirmed on two Yahoo hosts. Their session counts and endpoints agree with C08 but their full frames differ. The original event calendars stay fixed. The NZX50 terminal field is two days stale. SP500TR uses its available sessions from 1988 and retains the two January 1990 anomalies documented in the study.
* **Joint turns.** The [pair ledgers](joint_sources.csv) and [1976 restarts](joint_1976_sources.csv) bind the already-matured, expanding-calibration histories. Each one has its own effective release date. Positive and negative orientations, joint hits, marginal products and differences all enter the original count.

### Original execution order

The analysis ran with Python 3.12.14, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, requests 2.32.3, openpyxl 3.1.5, xlrd 2.0.1, GNU C++ 14.2, zlib, OpenMP and pigz 2.8. The private workspace contains the pinned C08 checkout at research/c08 and inputs outside this repository. Its root is selected by C09_WORK. Raw archives may change or roll off. Exact market and vintage reconstruction needs the original matching captures. The signed public panels support the discovery replay above even when an upstream source changes.

1. [protocol.py](protocol.py) verifies both task hashes, the C08 inputs, the allocation and [UTC](analysis_start.json) [receipts](analysis_start_v2.json). The [cash](cash_inputs.py), [FX](fx_inputs.py), [yield](yield_inputs.py) and [OECD](oecd_inputs.py) loaders have fetch and replay modes. The [US macro loader](realtime_inputs.py) has offline and text-capture modes. [external.py](external.py) checks the external receipts. The raw responses and numerical histories stay outside Git.
2. [selection.py](selection.py) and [primary.py](primary.py) produced the original selection and A2 record. The [first commitment](primary_receipt.json) predates the discovery batches. [joint_inputs.py](joint_inputs.py), [signals.py](signals.py), [folds.py](folds.py) and [grid.py](grid.py) prepared and sealed the exact ledger in [grid.json](grid.json).
3. [panels_b.py](panels_b.py) produced the signed target and state panels. [build_sweep.py](build_sweep.py) serialised inputs. [sweep_run.py](sweep_run.py) ran the [engine](run_grid.cpp) through 16 batches. [corrections.py](corrections.py) and [stepdown.cpp](stepdown.cpp) applied joint inference. [surface.py](surface.py) calculated the descriptive distributions and order. [archive.py](archive.py) created the [archives](archive.csv). [seal_questions.py](seal_questions.py) bound discovery and the 20 IDs before validation.
4. [opening.py](opening.py) was a single-use operation. The [record](opening.json) binds its code and the [closing receipt](opening_receipt.json) binds every output. The [validation plan](validation_plan.md) fixes replacements and missing-data treatment. Reproduction of the published comparisons uses these emitted rows. No new opening or reranking is part of the verification procedure.
5. [anchor_eras.py](anchor_eras.py) supplied discovery event-era cuts. [evidence.py](evidence.py) assigned grades. [snapshot.py](snapshot.py) used the US release and state clocks at the cut without a forward path. [report_odds.py](report_odds.py) rendered the PM tables. [audit_release.py](audit_release.py) checks the final files in place.
