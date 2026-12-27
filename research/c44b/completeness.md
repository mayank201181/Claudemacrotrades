# C44b · Completion record

**Seven tests executed in order. No A.** The independent decade failed its after-cost matched condition. [Verdict](verdict.md) · [Brief](../../astra_tasks/C44b_gas_front_confirm_2026-12-27.md) · [How to reproduce](README.md)

## Numbered tests

| Item | Status | Evidence and limits |
|---|---|---|
| 1a · New 1990–99 data first, M1–M4 | done | The named NYMEX archive begins 5 April 1990. The [first result](first.json) contains only this test. 33 triggers, one broken history and 32 outcomes. 30 have five controls. The failure is in line one. |
| 1b · Same M1–M4 in C44 years | done | [Tests](tests.csv) and [periods](by_period.csv) include 62 dates, 40 early and 22 late, using the same named chain as 1a. The archive permits the additional predeclared M1–M6 check in the 1990s, 36 complete dates. |
| 1c · Verify rank and expiry identity | done | [Checks](contract_checks.csv) report every overlap count, tolerance and calendar exception. Early EIA coverage starts around 1994. The IDC calendar and the paper differ for May and November 1994 and January 2011. No outcome-based deletions. |
| 2a · Replicate C44 tests 3104 and 3105 | done | [Cases](cases.csv) reproduce all 59 and 49 completed signals and their entry and exit dates. Comparison to [original dated results](https://github.com/mayank201181/Claudemacrotrades/blob/5a693ce6734ee1bcabd1a7440bfb7a39dab3663f/research/c44/cases.csv.gz) gives maximum absolute z difference below 5×10⁻⁹, monetary differences below $0.000000001 and zero cost differences. Original gross sign reversed to express narrowing. |
| 2b · Exact months, premium, five other-year controls | done | [Donors](donors.csv.gz), [variants](matching.csv) and [periods](by_period.csv) include the literal no-fall and no-rise controls and the frozen quiet baseline. Differences are paired first. Show gross, event-only and symmetric costs. |
| 2c · Coverage of all trigger matches | partial | [Attrition](attrition.csv) retains insufficient matches. Four of 49 complete falls lack five quiet controls in the same era, on 28 June 2000, 30 January 2014 and 23 and 30 August 2022. Three of 72 rises lack a full set. Neither missing donors nor missing paths are imputed. |
| 2d · Large rise and era comparison | done | 72 complete rises, 69 matched at 20 sessions. [The first chart](01_matches.png) and [matching](matching.csv) separate the two eras. The five-session comparison and original broad match are also retained. |
| 3a · Keep actual entry deliveries, pre-expiry or 20 sessions | done | [63 completed fixed pairs](cases.csv). Two had no holding day before expiry and one is open. [48 common dates](common_fixed.csv) isolate the sample change. The shorter holding time prevents a pure roll attribution. |
| 3b · January, February and March against April | done | [Front-at-entry and own-pair tests](tests.csv), plus [all unexpired date attempts](winter_dates.csv) and [summaries](winter_response.csv). Counts after the year-conversion correction are below. |
| 4a · Exclude 2022 | done | [Robustness](robustness.csv) retains 38 complete events. Refit controls without the deleted year. |
| 4b · Exclude best three episodes | done | [Groups](episodes.csv) 4, 6 and 22 lead by both first net and sum of nets. Exclude all 13 affiliated dates. Separate combined and sequential cuts are included. |
| 4c · One entry per episode | done | Transitive overlap joins 49 completed dates into 28 groups. The original count agrees. [T4_first](tests.csv) uses only the first entry in each group. Touching at one endpoint does not merge groups. |
| 5a · Loss path, season, 20 / 50 / 100¢ | done | [Risk](risk.csv), [daily path](paths.csv) and [seasons](seasons.csv) contain gross and net payoffs, median, mean, worst, peak dates, threshold days, any touch, adverse first, before any gain, and recoveries. First 19 closes and terminal day distinguished. Calendar and delivery seasons, with period splits. |
| 5b · Ten worst weather, storage, freeze-off histories | done | [Case review](tail_cases.md) covers all ten drawdowns and the five additional worst finishes. [Physical observations](tail_inputs.csv), [release history](releases.csv) and [98 issue-to-case links](report_index.csv) separate public prints from retrospective explanations. AGA reconstructed separately for 2000. |
| 5c · Historical forecast, consensus and production evidence | partial | Realized weather covers all 15 dates. Earlier matching forecast vintages, poll coverage and basin-level outages are incomplete. No inference of zero disruption from silence. See the 31 October 2019 poll conflict. The case review names verifiable freeze-offs and separates warnings. |
| 6a · 17 December 2026 through the last close | done | [Current state](today.json) includes the trigger, entry, 24 December close, age, signed fractions, same-age changes and costs. The [CME schedule](https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/christmas-holiday-settlement-times-2026.pdf) confirms 13:30 ET. The December fraction has a negative denominator. |
| 6b · Every December date and available path | done | [December chart](03_december.png), [dated ledger](december_paths.csv) and [case table](december.md) show all 15 including the open observation, broken paths and last verified values. |
| 6c · Full December payoff coverage | partial | Nine of 14 historical dates have complete paths. Five lose an intermediate mark or same-delivery link in 2002–06. Four of these already showed gains. The latest case has four post-entry closes. These observations are excluded from the 20-day median. |
| 6d · Speculation and stocks then and now | done | [Snapshot history](december_context.csv) timestamps position and inventory vintages. [December notes](december.md) show AGA stocks, legacy noncommercial positions, managed money where public, the 2025 delayed reports, and the latest Reuters and WSJ poll checks. The calendar field is blank for the latest forecast. Early CFTC publication times are estimated. |
| 7a · TTF | done | [T7_TTF](tests.csv), 34 complete dates, 24 matched. No completed pre-2019 trigger, three calendar-gap exclusions, last linked pair 27 November 2026. TG is a proxy with limited depth information. |
| 7b · WTI | done | 98 complete, 98 matched. Midnight UTC bins take an extra weekday before the signal becomes eligible. |
| 7c · Brent | done | 81 complete, 81 matched. Matched q .087 but later gross and net medians are negative. |
| 7d · Gasoline | done | 77 completed RBOB dates, 74 matched. Gross direction reversed. Both legs converted to barrels. |
| 7e · Diesel | done | 43 complete, 43 matched. NY Harbor heating oil and successor ULSD series. Predecessor specifications limit comparability. |
| 7f · Same rule, daily clusters | done | [Cluster file](date_clusters.csv) has 333 completed peer events on 306 distinct dates, 382 including Henry on 349 dates. Signals, cap, costs, orientation and eligibility fixed in advance. |
| Useful answer and no trade advice | done | The [opening lines](verdict.md) give the decision, what accounts for it, the principal loss mechanism and the latest observation. No transaction or recommendation. |

## Shared rules

| Item | Status | Evidence and limits |
|---|---|---|
| Coordination and stop | done | One coordinator and one separate blind calculator. Work began 27 December 2026 at 00:49 UTC and finished within seven hours. No scheduled work. |
| Fetch and checksum | done | Fetched main at `ecc1753ee0d3d39d0b78de53627b1b713c975e37`. Git blob content and working file both hash to `6a626b0e60d5d3c983cbac4a2f2e82ef3f11cf46892f3c3d62fcb5dda269a98c`. Rechecked after main advanced to `0511aba`. No task or loader change. |
| Earlier papers and repositories first | done | [Survey](prior_research.csv) committed before measurement. Only the result-comparison field changed after scoring. |
| Public data, dated sources, reuse | done | [Receipts](receipts.csv.gz) contain 1,502 HTTP or public-calendar file records and 15 pinned Git records. [Other references](case_sources.csv) cover interpretive checks. [Adapter](sources.py) reuses main, C32 and C44 with the C33 release clock and `codex-inputs`. No credentials, SQL or private portfolio. |
| Markets only where needed | done | Six energy markets. No unrelated 55-market build. No FX or yields were required. |
| Dates, roll and release clocks | done | [Clock notes](sources.md), [coverage](coverage.csv) and [2,349 switch and reset entries](roll_days.csv). [CL, NG, HO and RB](https://www.cmegroup.com/trading/energy/files/NYMEX_Energy_Futures_Daily_Settlement_Procedure.pdf) normally finish at 14:30 ET. [ICE tables](https://status.ice.com/publicdocs/futures/Designated_Settlement_Periods_Volume_Thresholds.pdf) place European Dutch gas first and Brent near US settlement at 19:30 London. Daylight-saving transitions can change the overlap. Use delayed, completed windows. No cross-market same-session prediction. Yahoo FX date test inapplicable. |
| Exact vintage and intraday ordering | partial | No verified minute for each historical Eikon or TG mark. [NYMEX rule 1159](https://www.cmegroup.com/rulebook/NYMEX/11/1159.pdf) sets a 17:00 London expiry cutoff. That does not establish the ordinary daily settlement timestamp. Published venue windows cannot certify a vendor timestamp. CFTC archives and economic calendars can revise. These uncertainties cannot enter signal direction. No positions or physical variables drive a signal. |
| Normal, large move and floors | done | [Scale and clocks](frozen.md) use 1.2533 × mean absolute change over 21 prior measured sessions within 49 days, magnitude at least 2, strictly positive prior premium. [Floors and counts](coverage.csv) include stale observations. |
| Freeze before results | done | The complete original protocol, implementation, figures, tests, independent reader and dependency list were committed and pushed before computing the first result. Subsequent execution corrections are itemized below. |
| No tuning or choice on 2019–26 | done | No change to triggers, market universe, cost, membership definitions, grading, shift seed or control rules. The 2019–26 split is a stability check in the searched history. |
| Split dates | done | [Earlier and later](by_period.csv) use disjoint trigger-to-exit windows. The fresh pre-2000 rows are in [tests](tests.csv) as a third, separate block. No cross-era donor or payoff. |
| Placebo shifts, clustering and multiplicity | done | [Draws](shifts.csv.gz) store 2,000 common offset vectors, statistics and valid counts. [Results](tests.csv) retain two-sided p, q and maximum-statistic p. The 10% BH family covers all 21 × 2 primary claims. Five raw and two matched ranks pass. Calendar dates each have one vote in the peer pool. |
| Drop best two years | done | [All stress tests](robustness.csv) include the best two by total net for each row and period when available. For T2_fall these are 2022 and 2003. Recalculate matches and ordinary baselines. |
| Drop 2008 and 2020 | done | Both jointly and individually in each applicable sample. A year outside the sample has no effect. |
| Drop each class | done | [Class deletions](class_cut.csv) include gas, crude, products and each market. Dropping energy removes every hypothesis. The empty family is explicit. Recompute the remaining pool and false-discovery adjustment. |
| Cost per market | done | [Named sources and assumptions](sources.md) give estimated base costs and roll increments. Gross payoffs have costs and net in the ledgers. The estimates cannot establish historical fills. |
| A–D grades, explanations | done | [Tests](tests.csv) retain all three checks. [Reasons by row](grade_notes.md) cover all 16 Cs, two Ds and three Bs in plain terms. |
| Thin cases | done | [Thin](thin.csv) contains 154 observation rows across 29 single-market primary, period and diagnostic samples with 3–9 outcomes. Each gives the dates, z, gross, cost, net, exact binomial p and circular p. Repeated dates across cuts are intentional. Conditional stress tests provide no extra discoveries. |
| Independent calculation before delivery | done | See the five comparisons and additional reconciliation below. The second agent used a separate implementation and did not read the main study code. |
| PM presentation | done | The first five lines state the failure, what survives, concentration, tail and current context. Positive raw performance is kept distinct from evidence on the shock. |

## Freeze and implementation history

Times are UTC on 27 December 2026. The original definition file is byte-identical to the first commit containing it. The checksum register describes the implementation at each commit, with earlier versions retained in Git.

| Time | Commit | What happened |
|---|---|---|
| 00:54:17 | [62ac065](https://github.com/mayank201181/Claudemacrotrades/commit/62ac065d2e46cdb808acaaaf706b91c441b078e6) | Prior survey, agreement column pending. |
| 01:19:04 | [b9428fa](https://github.com/mayank201181/Claudemacrotrades/commit/b9428fa81b0a876c0d45164d00ce3b3964afaf54) | [Original manifest](https://github.com/mayank201181/Claudemacrotrades/blob/b9428fa81b0a876c0d45164d00ce3b3964afaf54/research/c44b/freeze.sha256) committed and pushed to the requested branch before scoring. Initial work used source structure, availability and artificial data. |
| 01:19:22 | [17df992](https://github.com/mayank201181/Claudemacrotrades/commit/17df992825405ebf2c174fb5eb5b059a7758fab1) | [First outcome alone](https://github.com/mayank201181/Claudemacrotrades/blob/17df992825405ebf2c174fb5eb5b059a7758fab1/research/c44b/first.json). No later comparison had been scored. |
| 01:20:43 | [a0ff279](https://github.com/mayank201181/Claudemacrotrades/commit/a0ff2795ba7cc2450eb4f699a56e67c6b5c168f8) | The physical report reader stopped at task 5. Its glob included the EIA supplement index. Restrict it to dated issues. No outcome change. |
| 01:25:33 | [54d3ac0](https://github.com/mayank201181/Claudemacrotrades/commit/54d3ac03539a4d9f2516ad11a2a43647757b4795) | The coverage audit found a repeated 2000 delivery year in the winter pairs. Pandas 2.2.3 treated an Index-valued year as a repeated field. Reproduced on three artificial pairs, converted years to arrays at both construction sites and committed before rerunning. All 15 synthetic tests then passed. |

The year correction applies the originally specified June reset. The invalid pass and corrected 20-session or earlier pre-expiry outcomes are shown together. Winter costs are 4.8¢ per pair throughout. Empty cells had no valid comparison.

| Winter row | Invalid n | Invalid gross, ¢ | Correct n | Correct gross, ¢ | Correct net, ¢ |
|---|---:|---:|---:|---:|---:|
| T3_Jan | 0 | — | 15 | −7.70 | −12.50 |
| T3_Feb | 0 | — | 8 | +2.40 | −2.40 |
| T3_Mar | 0 | — | 1 | +8.40 | +3.60 |
| T3_Jan_own | 0 | — | 130 | +5.60 | +0.80 |
| T3_Feb_own | 0 | — | 146 | +4.90 | +0.10 |
| T3_Mar_own | 3 | +7.60 | 146 | +3.95 | −0.85 |

- The deferred winter response counts also changed from zero each to 53, 59 and 61. A separate direct audit of the raw contract keys, calendar expiries and signed entry-to-exit quotes checked all 509 completed fixed test rows and 173 deferred responses. Maximum gross difference was below $0.000000001.
- All 15 other primary rows retained their counts, dates, gross and net measurements, controls and individual shift probabilities. Family-adjusted q values and maximum-statistic probabilities were recomputed. Only the January-front grade changed, C to D. The headline matched q changed from 1.000 to .999. Its gross q stayed .038.
- Only the manifest identifier in [first.json](first.json) changed with each implementation commit. All result bytes following that field agree with 17df992. SHA-256 of the original manifest was `4ad4e6bec1074fcc799fec05ee03989719f681c85f577e7bc756f6abfe283347`. The delivered [manifest](freeze.sha256) hashes to `d5131ed70781457bafc193cdfeeb66f960fae5e0682bc26166a6520cc780c94e`.
- A new environment installed the pinned requirements, passed dependency and independent synthetic checks, passed 15 study tests and replayed 32 generated files byte for byte using the same cached sources. [Verifier](verify.py) checks time ordering, cost arithmetic, expiry, control identities, complete paths, common offsets, grades, corrections for multiplicity, coverage of thin cases and image integrity.

## Independent raw-data check

The separate agent wrote [independent.py](independent.py) before the first outcome. It reads the contract archive, expiry calendars, EIA spreadsheets and dated Yahoo files directly. The calculation ran after the main comparison was recorded, without reading its implementation or result tables. It tests arithmetic and contract linking on shared sources. It cannot independently authenticate the vendors.

| Five requested headline checks | Main | Independent | Difference |
|---|---:|---:|---:|
| 1990s M1–M4 complete falls | 32 | 32 | 0 |
| 1990s gross median, ¢ | +10.95 | +10.95 | 0 |
| 1990s cost hits | 21 | 21 | 0 |
| M1–M6 paired after cost through 2018, ¢ | −13.75 | −13.75 | 0 |
| M1–M6 paired after cost since 2019, ¢ | +0.70 | +0.70 | 0 |

[135 of 135 aggregates](reconciliation.csv) agree within 10⁻⁹ in their recorded units, including 49 falls, 28 groups, 35 cost hits, 21.5¢ gross, 243.2¢ worst widening and 24 / 7 / 2 threshold touches. The largest absolute difference is about 10⁻¹². [215 of 215 shared event rows](independent_dates.csv) agree on signal, entry, exit, ordered controls, z, gross, cost, net and paired arithmetic. The replica also produced M1–M4 rise diagnostics outside the shared test list. No blind result was used to revise a definition.

## Output checklist

| Item | Status | Evidence |
|---|---|---|
| One draft PR | done | Branch `astra/c44b-gas-front-20261227` targeting `main`. All paths in this PR are under `research/c44b/`. Draft only. |
| No prohibited actions | done | No readiness change, merge, SQL, credentials, external data write or push to another ref. |
| verdict.md | done | [Five-line answer first, fewer than 200 lines](verdict.md). |
| frozen.md | done | [Pre-result definitions and cutoffs](frozen.md). Implementation history above. |
| prior_research.csv | done | [Nine sources](prior_research.csv) with finding, sample and comparison. |
| tests.csv | done | [21 fixed primary rows](tests.csv) with counts, costs, evidence, p, q and grades. |
| thin.csv | done | [Small samples and both chance checks](thin.csv). |
| today.json | done | [Dated state](today.json). Missing survey values remain null. |
| completeness.md | done | This checklist, limits, audit and replication. |
| Chart 1 | done | [Matched premium comparison](01_matches.png). |
| Chart 2 | done | [Settlement loss paths](02_path_risk.png). |
| Chart 3 | done | [Every December trigger](03_december.png). |
| codex_research.json | done | [Standalone nine-field record](codex_research.json). Study dated 27 December. Last price dated 24 December. Base rate is the unconditional fraction that beat cost. |
| Code and tests | done | [Reproduction](README.md), [synthetic tests](test_study.py), [independent checks](independent.py) and [persisted-output audit](verify.py). |
| Dated CSVs and no raw prices | done | Only event changes, differences, derived statistics, dated public context and audit fields are supplied. Local raw caches are ignored. |
