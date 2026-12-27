# C44 completion record · 27 December 2026 Singapore time

[Verdict](verdict.md) · [State by spread](energy_state.json) · [Field guide and replay](README.md) · [Frozen plan](frozen.md)

The information cutoff for US energy is the 24 December 2026 close. Each earlier mark retains its own date. “Done” below means the specified calculation or deliverable exists, including negative findings. “Partial” identifies incomplete inputs or limits on identification. “Not done” identifies an unavailable comparison. The missing cases remain in the denominator of the multiple-testing procedure as rows with p = 1 when a test has no usable observations.

## Research questions

| Item | Status | Evidence and limits |
|---|---|---|
| 1 · Weekly US commercial crude vs season | done | [First issues](physical_sources.md) on 1,300/1,302 weeks. WTI and Brent outright and M1 less M2, M6 and M12. |
| 1 · Cushing vs season | done | 804/1,185 first issues, revised fallback before the usable weekly table. WTI outright and all three calendars. |
| 1 · Gasoline vs season | done | 1,300/1,302 first issues. RB, three calendars and a one-product crack. |
| 1 · Distillate vs season | done | 1,300/1,302 first issues. HO as the diesel proxy, three calendars and its crack. |
| 1 · Henry Hub storage vs season | done | 1,274/1,275 first issues. Outright, three calendars and both winter pairs. Eleven early weeks without usable release dates excluded. |
| 1 · GIE storage vs season | partial | [833 Fridays](external_sources.md), 824 revised and nine earliest accessible captures. TTF outright, three calendars, winter pairs and a separate active ICE check. No long first-publication series. |
| 1 · Singapore | partial | 96 Enterprise Singapore residual-fuel observations, 63 adjacent changes, no five-year reference. Twelve `regional_proxy` checks show the unseasoned alternative separately. |
| 1 · ARA stocks | not done | No free dated history found. The identified source requires a subscription. Synthetic stocks excluded. |
| 1 · Release day, next 1, 5 and 20 sessions | done | [Tests](tests.csv) 1–2280. Separate outright, M1−M2, M1−M6 and M1−M12 responses. [Dates](cases.csv.gz) include entry, exit, known date, direction, z, charge and controls. First-day windows include earlier news. |
| 1 · First issues, revisions and survey | partial | [51,850 dated facts](facts.csv.gz), [counts](coverage.csv), first-issue checks and 224 survey-agreement comparisons. Missing polls stay missing. Historical calendars cannot prove unrevised consensus. Joint releases excluded where ambiguous. |
| 2 · Prior low/high stocks | done | Prior five-year ranks, low and high fifths, crossed with slope. No use of the new observation to place the previous week. |
| 2 · Prior backwardation or contango | done | M1−M2 before an inventory report. For a large spread move the preceding sign is that of the tested spread. See `state` and `carry`. |
| 2 · Crowded vs ordinary managed money | partial | [Publication dates](position_clock.csv) for US futures-only managed money and separate ICE Brent / ESMA checks. Three-year percentile needs 104 releases. Eight US TTF and 41 European fund reports cannot support a Dutch crowding split. |
| 2 · Convexity and counts | done | [Six fixed stock bands](kink.csv), both signs and size bands by era. [Chart 1](01_inventory.png). A Cushing bottom-decile bend with 41 observations. No systematic threshold or fitted breakpoint. |
| 3 · Attacks | done | [Dated C33 and C29 event ledger](news.csv) gives 24 eligible attacks. Separate precision and relief checks. |
| 3 · Closures | done | 14 eligible interruptions. The residual grouping includes other disruptions. |
| 3 · Sanctions | done | Six eligible dates. [Thin cases](thin.csv) include the WTI exact sign comparison of .124 and circular p of .0235 for 3565. Too few for inference. |
| 3 · OPEC | done | 121 unsigned C29 meetings, 12 cuts and 12 increases after timing and deduplication. 12 unusable target records and 36 retrospective C33 records retained as ineligible. No intraday surprise instrument. |
| 3 · Persistence at 5 and 20 | done | [Same-date counts and fractions](paired_shocks.csv), [paths](shock_paths.csv) and [chart 2](02_shocks.png). Both initial changes must clear cost. A separate next-close test covers incremental follow-through. |
| 4 · Gasoline and diesel in shocks | done | RB and HO times 42 less WTI. Paired retention on the identical crude dates. One-product cracks omit yield, location and quality adjustments. |
| 4 · Which leads and why | done | 24 bidirectional lead tests plus two [refinery input checks](tests.csv) for the next complete week. The lead test excludes a simultaneous large crude fall in its restricted sample. The runs series cannot identify the reason for a cut. |
| 5 · Henry Jan−Feb and Mar−Apr | done | Named winter pairs, October–March, reset between winters. [Episode ledger](weather_paths.csv) and [giveback summaries](giveback.csv). Zero qualifying Jan−Feb reversals once the earlier move must exceed cost. |
| 5 · Dutch storage gap and contracts | done | Same low/high seasonal bins on outright, each calendar and both fixed winter pairs. [Contract checks](contract_checks.csv). High-stock history is concentrated after 2018. Deferred marks lack independent volume confirmation. |
| 5 · Size of previous swing and storage interaction | done | NOAA CPC US and three GHCN-D stations, separately dated European reanalysis. Lagged realised HDD, fixed-valid-day forecasts, big and small prior swings, turns by stock band. [Weather methods](external_sources.md). |
| 5 · US forecast reversal and speed | done | 4,168 revisions over identical six valid dates. Earlier paid move and cumulative giveback through 0, 1, 5 and 20. The archive stops on 20 November 2026. |
| 5 · European forecast reversal and speed | partial | Only 29 consecutive-issue revisions in one incomplete GEFS winter. Five paid outright turns at 0 and 1, four at 5, none at 20. No large scaled turns. Realised weather is a separate check. |
| 6 · Brent−WTI against freight and exports | done | BDTI, USG–UKCM Aframax, USG–Thailand VLCC, four-week crude exports. Short named-route samples and assumed publication delays. |
| 6 · TTF−Henry against freight and exports | done | Same-day 17:00 EURUSD conversion, US Gulf–Europe charter earnings, monthly US LNG exports, feedgas and departing capacity. These proxies omit liquefaction and regasification. |
| 6 · Which leg closes the gap | done | [Matched-sample mean contributions](legs.csv.gz) and individual components in [cases](cases.csv.gz), including FX. Both high bases widened on the median. |
| 7 · Yield and breakeven sign | done | WTI, Brent, Henry and TTF jumps against US2, BE5 and BE10 at 0 and delayed 1, 5 and 20, by earlier inflation and equity state. [Chart 3](03_macro.png). |
| 7 · Date regime changes | done | [Prior crossings](regime_dates.csv) and [rolling 20-event sign changes](rolling_regime.csv). Exact zero carries the last sign. These dates are descriptive. |
| 7 · NOK, CAD, INR and JPY | done | Same grid in 17:00 NY log percentages. INR has only 12 WTI and 14 Brent co-moves, with shorter delayed coverage. |
| 8 · Every January by year | done | [486 rows](january.csv) for 2000–26 × 18 instruments, including 354 complete, 71 without a usable early calendar and 61 without an unbroken window. Days 1–2, 3–5, 6–10 and total. Fixed Jan−Feb expires in December. |
| 8 · GSCI and reweighting | partial | C29 scheduled dates and first five-session window vs non-January starts. No verified flow sizes, historical fund weights or attribution to reweighting. |
| 8 · BCOM January comparison | not done | The pinned C29 BCOM file begins on 10 August 2026. No January in scope. The empty tests remain visible. |
| 8 · Tax window | partial | PADD 3 last three available December changes and first three January weeks separately. The regional history has 800 first and 502 revised observations. No taxable holdings or transaction data. |
| 8 · January weather | partial | Prior revisions within four days for Henry. European forecast history begins in November 2026, so no comparable January for TTF. |

## State, markets and safeguards

| Item | Status | Evidence and limits |
|---|---|---|
| [energy_state.json](energy_state.json) · every spread | done | All 26 entries have units, contract months, individual observation dates, source, status, horizon fields, grade and one plain sentence. Each estimate points to its dated trial when a band exists. |
| Today’s mark | partial | 23 marks on 24 December. TTF M1−M6 last 27 November, M1−M12 last 28 May and Mar−Apr last 26 February 2026. No usable June, December or April 2027 deferred leg. The pinned archive lacks these pairs and direct requests for TTFM27, TTFZ27 and TTFJ27 returned HTTP 404. Stale marks and histories are separate from null current values. |
| Seasonal place, like dates, 5 and 20 vs normal | partial | 24 dated bands including three at older marks. RB and HO M1−M6 have 40 peers each from two years, below the three-year minimum. Their ranks and comparisons are null. High and low mean outer fifths. Repeats within 19 sessions suppressed. |
| [today.json](today.json) | done | Market dates and z, latest available physical inputs and managed money with observation, publication and age. No intraday quotes. |
| Prior work before design | done | [17 comparisons](prior_research.csv). Initial review committed at [e0527c1](https://github.com/mayank201181/Claudemacrotrades/commit/e0527c171d081035caabd4fa8f987340cef72d5e). The Gulf Coast tax study was added before the freeze. The agreement column completed after replay. |
| Public sources only and reuse | done | [4,335 receipts](receipts.csv.gz) captured 26 December UTC. Public sources and `codex-inputs` at `7347b50`. [Pinned readers](README.md) include main, C13, C18, C31, C32, C33 and C29 data or methods. Earlier draft branches read only. [Contracts](energy_sources.md), [market clocks](markets/market_sources.md), [US issues](physical_sources.md) and [external data](external_sources.md) document units and exceptions. |
| At least 55 daily OHLC markets from 2000 or first clean date | done | [All 56 requested labels](markets.csv). Across requested and supplemental distinct markets, 61 have at least 100 candles including partial sessions, 58 still qualify excluding them. This excludes nine alternate rate ranges, all spreads and the separate Dutch venue. Coverage varies. [Standardised daily changes](market_z.csv.gz) replace raw bars in Git. |
| Dollar FX | partial | EUR JPY GBP CHF AUD NZD CAD SEK NOK CNH KRW INR IDR THB SGD TWD MYR PHP BRL MXN ZAR all included. Some EM bars are incomplete. MYR has only four partial ranges, and INR has 509 closes including 237 cross-derived. Never infer extremes from a cross. |
| Government yields in bp | partial | US 2/5/10/30, Germany 2/10, UK 10, Japan 10 and Australia 10. Official curves supply closes only. Parallel benchmark and CBOE series supply 34,060 candles for inspection. No grafting highs/lows onto the official series. |
| Equity indices | done | S&P 500, Nasdaq 100, Russell 2000, Euro Stoxx 50, DAX, FTSE 100, Nikkei, TOPIX, KOSPI, TAIEX, Hang Seng, HSCEI, CSI 300, Nifty, STI, ASX 200, JCI and Bovespa. 13 supplementary indices. Early Euro Stoxx and TOPIX histories have closes only. |
| Energy, metals and volatility | done | Brent, WTI, Henry Hub, TTF, gold, silver, copper and VIX. Added RB and HO. Use OHL only where valid with the selected close. [Source overlaps](market_checks.csv). |
| FX date labelling | done | [Lead and lag checks](fx_check.csv) against OANDA or Fed/ECB references with common dates. Of 20 testable Yahoo daily close series, six aligned best a weekday earlier through 2018, all 20 thereafter. No daily CNH sample. All 21 later hourly reconstructions align best on the printed day. 17:00 New York used, with daylight saving. Official fixings check the date only. |
| Futures switches removed | done | [10,193 switch rows](roll_days.csv). 7,894 same-contract bridges, 1,401 missing increments and 898 omitted metal changes. Estimated metal dates may discard real price moves. No carry across an unbridged switch. |
| Which closes first and when data were known | partial | Per-market venue, local time, January/July UTC and release conventions in [markets](markets.csv). Article, issue and position clocks enter separately. Signals defined by closing prices wait an extra close. Ambiguous UTC bins deferred. Exact historical vendor timestamps, holiday publication times and unrevised vintages are unavailable for some series. Initial co-moves cannot establish intraday order. |
| Normal day, big day and floors | done | 1.2533 × mean absolute move over 21 **prior** sessions. Large if absolute z ≥ 2. Per-market floors and cost assumptions in [markets](markets.csv) and [specification](frozen.md). [Binding counts](normal_counts.csv) by period. Distinct weekly error and forecast scales. |
| Freeze of plan and code | done | [bf1be49](https://github.com/mayank201181/Claudemacrotrades/commit/bf1be493d1e5897844b2a06d5e9e4426683eda19) at 23:55:58 UTC on 26 December, before real outcomes. Earlier work covered acquisition, input validation and simulated cases. Post-freeze decimal correction disclosed below. No threshold, cost, date, hypothesis or grade rule chosen using results. |
| Through 2018 vs 2019–26 | done | 295,318 earlier and 218,576 later case rows across tests. Same rules, no window ending in a different era from its anchor. Earlier research extends into the later period, which limits true out-of-sample independence. |
| Cluster by date | done | Unique `id,date`. The broad transmission check averages within class, then weights classes equally and counts the date once. A date can enter different hypotheses. Overlapping dates remain dependent. |
| Chance controls | done | [2,000 common nonzero weekday rotations](shifts.csv), seed 20261227, whole grid of 6,065. Two-sided rank p, empty draws count against rejection, one Benjamini–Hochberg adjustment at 10%. 214 q passes, 211 in the expected direction. Maximum statistic reported separately. |
| Remove best two years | done | `best_two` and `drop_best` by test from total oriented net outcome with ordinary medians recomputed. Empty results stay blank. |
| Remove 2008 and 2020 | done | Separate joint deletion, `drop_crises_n` and `drop_crises` for each comparison. |
| Drop each asset class | done | [Energy, FX, rates, equity, metals and volatility](class_cut.csv). Recalculate q on survivors, rebuild the date panel omitting each class, and keep the full-panel reference. Removing energy leaves two panels and one q pass in the wrong direction. |
| Matched controls | done | Same era, calendar quarter, lagged five-session sign and volatility bucket. All own anchors excluded. Minimum five donors per event. Physical runs use calendar only. Donors are retrospective comparisons. |
| Round trips by market | done | [Cost sources and floors](frozen.md) include C31, C32 and pysystemtrade. [Liquidity context](markets/market_sources.md). `rt` is the base allowance, `cost` includes switches. Each case and summary carries a hurdle. Runs have no monetary charge. Costs are scenarios. |
| Grades and C/D explanations | done | 50 A, 96 B, 3,896 C, 2,023 D. Every C and D has `looked_good`, `broke` and `support`. The ten-date gate overrides direction. No grading of unobserved prices as flat. |
| Thin cases | done | [10,259 rows](thin.csv), 1,677 test/sample cells across 1,249 IDs with 3–9 cases in total or an era. Dates, outcomes, charges, exact two-sided binomial p against ordinary net frequency and full-test rotation p. 161 trigger z fields are blank when a scale does not exist. Repeated samples and serial dependence rule out treating them as proofs. |

## Blind replication and differences

A separate agent received the raw public files, the five quantities to compute and their definitions. It used a separate context and did not read the first code. Its [independent program](independent.py) decodes EIA workbooks, named delivery histories, expiries and Yahoo captures using `Decimal`. It does not import the first implementation. The [comparison](reconcile.py) was written after receiving the answer. Changes use USD/MMBtu, with a median estimated charge of .036 at five sessions and .072 at twenty.

| Headline quantity | Initial replay | Independent | Published | Published less independent |
|---|---:|---:|---:|---:|
| 3104 complete dates at 5 | 59 | 59 | 59 | 0 |
| 3104 median gross spread change at 5 | −.092 | −.092 | −.092 | 0 |
| 3105 complete dates at 20 | 49 | 49 | 49 | 0 |
| 3105 median gross spread change at 20 | −.215 | −.215 | −.215 | 0 |
| 3105 ordinary median at 20 | −.018 | −.018 | −.018 | 0 |

- All 66 [trigger dates](independent_dates.csv), 59 and 49 complete windows, their entry and exit dates, ordinary counts of 6,385 and 5,809, period medians, roll charges and corrected hit flags agree. Ordinary five-session change was −.006. The 24 December fixed Jan−Feb checks also agree at +.319 USD/MMBtu and −.031 EUR/MWh respectively. The Henry rank was 56 of 67 below, or 83.58%. Independent stdout SHA-256 `bb080962d1dd5f5c64d84ba69dffb90a776cc0ca5c5e0a269c76cf80e6701df2`.
- **Extra discrepancy found by the blind calculation.** A signal dated 11 November 2019 ran from 12 to 19 November. The spread fell .036, exactly its .036 charge. Binary subtraction left a positive residual of about 2.78 × 10⁻¹⁷. The initial replay counted 39 wins at five sessions. The independent result was 38 wins and one tie. The published count is 38 of 59. At twenty sessions 35 of 49 cleared cost in both versions.
- [Correction b4571a8](https://github.com/mayank201181/Claudemacrotrades/commit/b4571a809ab1fb03acdeea2bdc0386a3d38a5929) applies the existing 12-place precision to quoted changes, costs, ranks and zero comparisons across the grid. The strict positive and nonzero rules are unchanged. Base hits fell from 32.5294% to 32.1378% at five sessions and 36.9771% to 36.9082% at twenty. Five-session q changed from .03259 to .03242. Twenty-session q remained .07286.
- [Before and after](numerical_audit.csv.gz) records differences on 4,774 IDs across selected fields, including 3,534 changes to p and 918 to q. Removing false nonzero or above-cost triggers changed n in 54 persistence and eight giveback tests. Total case rows went from 514,006 to 513,894. Thin rows went from 10,223 to 10,259. Of 72 changed grades, 70 went D to C, 65 with a final median of zero. Test 3420 went C to D (33 to 31 dates), and 3981 went B to C (176 to 174 dates). All 50 As survived. No parameter was reselected.

## Delivery and limits

| Item | Status | Evidence and limits |
|---|---|---|
| Fetch and task digest | done | Fetched `origin/main` first. Base `9f754c6833c9bcc7757b4d2305b2474f30efedec`. The task was checked again on refreshed main at `9c165ac`. Both copies had SHA-256 `736d342a7c0913e17b381e1bbbb2adb2f252327483976e47eac096be6567e2b6`. |
| Time and coordination | done | Started 26 December 2026 at 23:06 UTC. Fewer than 40 agents. Completed within the seven-hour window ending 27 December 06:06 UTC. |
| Independent check | done | Five headline differences above, plus the extra tie, all dates and numerical correction. Independent source committed as [8ef88d2](https://github.com/mayank201181/Claudemacrotrades/commit/8ef88d2bd960fd6d76e5af57587270c22ea1a37c). |
| Five-line answer, trading relevance and length | done | [verdict.md](verdict.md) starts with five answer lines and stays below 200. The historical contrasts, current positioning and contrary observations are included. No trade advice. |
| Frozen plan, prior work and completeness | done | [frozen.md](frozen.md), [prior_research.csv](prior_research.csv) and this itemised ledger. |
| All tests and thin files | done | [tests.csv](tests.csv) and [thin.csv](thin.csv). Price changes and diagnostics only. Raw price histories remain outside the repository. |
| Current files and research headline | done | [today.json](today.json), [energy_state.json](energy_state.json), and one nine-field [codex_research.json](codex_research.json). Base rate is the ordinary probability of narrowing beyond costs for trial 3105. |
| Three charts | done | [Inventory sensitivity](01_inventory.png), [paired retention](02_shocks.png), [macro by inflation state](03_macro.png). Sources and counts in the plots or adjacent ledgers. |
| Code, tests and replication | done | [Commands](README.md), [dependencies](requirements.txt), 62 tests passed. [Audit](audit.py) reconciled 513,894 rows. Two runs from separate input copies and Python environments matched byte-for-byte on all 33 generated files including both post-run comparison ledgers. A fresh external download may differ after a revision or expiry. |
| Draft-only delivery | done | One draft PR from `astra/c44-energy-curves-20261227` targeting `main`, files confined to `research/c44/`. No main or data-branch push, ready action, merge, SQL, login or key request. |
