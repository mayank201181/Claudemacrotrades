# C24 · Completion and verification

[Verdict](verdict.md) · [Protocol](frozen.md) · [Reproduction](README.md) · [Tests](tests.csv) · [24 December snapshot](today.json)

**Scope.** The [task](../../astra_tasks/C24_big_day_odds_2026-12-26.md) on fetched main `c662d83` matched SHA-256 `4493fd218ffe16d5b18b364170bac5ba0ab8ab6520abe447e6a5d57d6e1f615b`. [Freeze 0f92f60](https://github.com/mayank201181/Claudemacrotrades/commit/0f92f60eec2024d0c23302396074322ea190d324) at 16:47:03 UTC on 26 December 2026 precedes the first calculation. It contains the protocol, first implementation, tests, price-free input ledgers and literature scan. Only the comparison column in the literature file was reserved for the results.

“Partial” marks missing history, imperfect clocks, rule proxies or missing direct prices. Unavailable observations do not count as evidence of an effect. All grades and rankings refer to the defined sample.

| Requested item | Status | Evidence and remaining limit |
|---|---|---|
| Public-only research and loader reuse | Done | The [market sources](markets.md) use main, C18 and C23 public readers. [Advance dates](schedule.md) reuse C14 and dated issuer and vendor records. The public input branch contributes historical checks. No SQL, private data or credentials. |
| Earlier papers and code first | Done | [14 papers, repositories and earlier studies](prior_research.csv), with scope and comparison. Two NBER papers were read from indexed records and abstracts. |
| At least 55 markets since 2000 or first clean history | Done | All 56 named targets plus SOX, 322,230 main price sessions before label requirements. [Source spans](coverage.csv) include 40,295 separately excluded FX fixes. See [FX scope](fx_scope.csv) for main start dates. |
| Daily OHLC | Partial | 265,439 complete target candles. US2Y, DE2Y, DE10Y, GB10Y, JP10Y, AU10Y, USDIDR and USDMYR have closes only. Coverage is intermittent elsewhere. No invented highs or lows. [Segments](market_segments.csv) |
| FX at 17:00 New York | Partial | All cuts at 17:00, 93,906 terminal rows. Four as-of pairs use 2,815 older same-session quotes. [Age distribution](fx_asof.csv). Uninterrupted direct/cross runs allow 96 next-session labels on INR, 84 on PHP, zero on MYR and IDR. [Alternative windows](tables/fx_windows.csv) |
| Independent Yahoo date test | Done | [Errors by lag](fx_clock.csv). 18 pairs fit the previous-day reference, BRL and MXN same-day, no Yahoo daily CNH history. No Yahoo daily FX candle enters estimation. [Source details](markets.md) |
| Futures roll jumps and affected dates | Done | [1,979 switches](roll_days.csv), 729 incoming-leg comparisons, 1,250 omitted. All switches checked against the tape. The realised switch day can differ from the pre-announced rule. Omission reduces power. |
| Ordering and no look-ahead | Partial | [Winter, summer and actual UTC cuts](market_clocks.csv), [last public states and periods](tables/clocks.csv), publication lags and the [IV clock audit](options.md). Historical vendor dissemination and exceptional exchange closures are not all independently timestamped. |
| Big-day definition, floors and 1/3/5 sessions | Done | [Fixed scale](frozen.md), [costs and floors](tables/costs.csv), binding counts in [clocks](tables/clocks.csv), [observations](tables/observations.csv.gz) and [base rates](tables/base.csv). An incomplete forward path is unknown. |
| 1a. US payrolls, CPI and Fed | Partial | [Advance ledger](schedule.csv), known by the third preceding local session and by the origin, expiry of superseded notices enforced. Payrolls sparse before 2006, CPI from 2006, Fed from 2002. [Event-date clustering](tables/announcement_dates.csv) |
| 1b. ECB, BoJ, BoE, RBA, China LPR | Partial | BoE and RBA reach 2000. 77 early ECB rule dates, 75 archival matches, both misses retained. BoJ has holes after 2015. LPR has no pre-2019 period. [ECB pins](ecb_rule.csv) and [coverage](schedule_coverage.csv) |
| 1c. Domestic CPI, domestic central banks and own versus US | Partial | Mostly 2023–26 local CPI. Earlier domestic decisions vary by country. [Direct comparison](tables/own_vs_us.csv) excludes simultaneous windows. Separate own and US tests include them. |
| 1d. OPEC and EIA gas storage | Partial | OPEC coverage is patchy, especially 2011–16. Gas uses the public regular day and dated exceptions from 2002. [Sources](schedule_sources.csv). [Retrospective dates](schedule_archive.csv) are a separate diagnostic. |
| 2a. Month, quarter and year ends | Done | Local planned session grids. Calendar and endpoint-alignment checks in [tests](tests.csv). |
| 2b. Monthly and quarterly option expiries and futures rolls | Partial | US expiry and ten additional equity-market calendars, commodity expiries and financial roll conventions. No security-level historical open-interest calendar. [Rules](frozen.md) |
| 2c. MSCI effective dates and Treasury refundings | Done | 76 MSCI quarterly reviews from 2008, 108 dated 10-year and 89 30-year refundings. No assumption of issuance through the 30-year suspension. |
| 2d. Reopening, Golden Week and Lunar New Year | Done | Local gap, Japan and China separately, lunar week and first session back. Reconstructed calendars can miss exceptional holidays. |
| 3. Tight range, inside week, RV low and long scale | Done | Primary 21 and 250 comparisons and [same-start contrasts](tables/sensitivity.csv). Full-range week requires high/low observations. A separate close-only test covers the wider universe. |
| 4. Big in past 1/3/5, high RV | Done | Separate prior-hit windows and top-decile 21-day RMS, tested at every horizon. |
| 5. Price extremes, 21-session z and CFTC | Partial | Both price features throughout eligible history. [CFTC release ledger](cot_releases.csv) has 389 corroborated or notice dates and 1,006 estimated clocks. 27 contract mappings, two too short for a tail. The release-only and documented-clock comparisons are separate. |
| 6. Neighbours | Done | US 2y, 10y and either for FX, SOX to KOSPI and TAIEX, Brent to INR and NOK, copper to AUD and CNH to Asian FX. A signal expires at the next target cut. |
| 7a. IV prices, embedded information and costs | Partial | [Index coverage](options_coverage.csv) spans 16 targets. [Matched IV](tables/matched_iv.csv), [same-sample model](tables/iv_increment.csv), [tenor check](tables/tenor_check.csv), and [long and short after costs](tables/implied.csv). Only EVZ and CNH1M for bilateral FX. MOVE is a basket, 222 values are from an unconfirmed extension. ETF and tenor basis remain. |
| 7b. One-day premium closest to the question | Partial | [Same-close SPX strip](tables/spx_strip.csv). 701 hourly VIX1D marks, 58/58 matches to overlapping five-minute marks. The index is a strip proxy and the bucket can end just before the bell. The later official close is kept separate. No executable straddle history. |
| Pooled expanding model and calibration | Done | Annual refits 2005–26. [Brier and marginal gains](tables/brier.csv), [bins](tables/calibration.csv), [fit dates](tables/fits.csv), [coefficients](tables/coefficients.csv), [yearly results](tables/model_years.csv), [stress scores](tables/model_stress.csv) and [IV comparison](tables/iv_increment.csv). |
| Direction when forecast odds rose | Done | [Whole-window and first-hit signs](tables/direction.csv), both vs half and own drift. Net directional outcomes by market with single and double costs. First-hit results condition on something unknowable at entry. |
| Three signals by market | Partial | [Market table](by_market.md). All 504 slots for 56 markets × 3 horizons. 450 have market-specific ranks. IDR, INR, KRW, MYR, PHP and TWD lack early New York coverage, so 54 slots have labelled pooled references. |
| Five markets by event and watched non-responders | Partial | [Event table](by_event.md) and [all horizons](tables/by_event.csv). 85 of 90 event/horizon lists have five ranks. LPR started too late, OPEC and year-end have at most 19 early one-session dates per market. The fixed watch lists remain visible. No later ranks substituted. |
| 24 December snapshot, drivers, normal and holiday flag | Done | [56 records](today.json), [compact view](tables/snapshot.csv) and [top and bottom ten](verdict.md#five-session-snapshot). 49 closes on 24 Dec, five on 23 Dec, GB10Y on 17 Dec and AU10Y on 16 Dec. The last two forecast windows had already ended by 24 Dec. 55 flags for holiday thinning. |
| Freeze before outcomes and separation of periods | Done | [Protocol](frozen.md) and code at `0f92f60`. No tuning or re-estimation of parameters in response to results. Rankings fixed through 2018, later predictions refit mechanically only on earlier resolved observations. |
| Clustering, placebos and multiplicity | Done | Equal weight per date. 2,000 within-year and 2,000 global circular draws using common offsets across markets. One primary BH adjustment over 10,151 contrasts, q ≤ 10%. Global adjustment separate. [News-date sensitivity](tables/announcement_dates.csv) also combines different entry dates for one announcement. |
| Drop top two years, 2008 and 2020, and each class | Done | [All contrasts](tests.csv) include `best_two`, `drop_best`, `drop_crises`, five `no_*` contrasts and remaining counts. Removing the only contributing class leaves no contrast. Model checks rescore existing forecasts. |
| Round trips with sources | Done | [56 cost budgets](tables/costs.csv). Named source context and explicit assumptions beside instrument outcomes, plus double-cost sensitivity. These are stress budgets. Actual historical bid/offer, size and strike data are unavailable. |
| A–D grades and plain-language failures | Done | [Tests](tests.csv) gives all three gates and 7,026 C/D explanations in `what_looked_good`, `what_broke` and `what_remains`. [Reader](reader.html) expands the odds rows. A relative net gain can coexist with a negative payoff. |
| Three to nine observations | Done | [6,561 dated paths](thin.csv) across 1,104 overlapping small cells. Includes 653 primary, five direction, 379 IV-matched, 64 US-only and three matched-clock cells. Binomial reference and two-sided chance, plus full timing p where available. A separate [64-row coverage check](tables/tenor_thin.csv) has no event hypothesis. |
| Five-line lead, length, tables and three charts | Done | [Verdict](verdict.md), [all pooled signals](signals.md), [odds](charts/odds.png), [premium comparison](charts/strip.png), [forecast error](charts/skill.png) and [research record](codex_research.json). |
| Code, tests, dated sources and no raw series | Done | [Reproduction guide](README.md) and [code](code/). Normalised outcomes, calendar inputs, counts, model summaries and source receipts only. No raw price history or position series. |
| Independent raw-data check | Done | Separate implementation, eight comparisons below, [all 192 differences](tables/blind_differences.csv) including both periods. |
| Process and delivery | Done | One coordinator and four specialist agents in total. Work within six hours on 26 December UTC. Single draft from `astra/c24-big-day-odds-20261226` into main. All files under `research/c24/`. No advice, SQL, ready action, merge or writes to main or data branches. |

## Independent raw-file replication

The independent analyst worked from the definitions and three raw response files for SPX, US10Y and VIX1D, with no access to the first code or results. The two analyses share the public advance-appointment and coverage ledgers. Independence applies to extraction, date assignment, return, event and premium arithmetic. Errors in a shared vendor response or issuer ledger could survive both. [Method](blind.md) · [Script](code/blind.py) · [Independent results](tables/blind.csv) · [Reconciliation](code/audit.py)

| Quantity | First run | Blind | First minus blind |
|---|---:|---:|---:|
| SPX one session | 509/6,763 | 509/6,763 | 0 hits |
| SPX five sessions | 2,017/6,755 | 2,017/6,755 | 0 hits |
| US10Y payrolls | 43/254 | 43/254 | 0 hits |
| SPX Fed | 20/199 | 20/199 | 0 hits |
| SPX RV low, 21-day scale | 22/134 | 22/134 | 0 hits |
| SPX RV low, 250-day scale | 1/134 | 1/134 | 0 hits |
| SPX US news, one-day premium on 89 closes | 86.199151 bp | 86.199151 bp | +1.96 × 10⁻⁸ bp |
| SPX payrolls, one-day long net on 33 closes | −1.153297 bp | −1.153297 bp | +1.05 × 10⁻⁹ bp |

All 192 comparable counts agree. Absolute discrepancies from printed precision are below 5 × 10⁻¹⁰ in probability and 4.2 × 10⁻⁸ bp in premium or payoff. Empty difference fields denote inapplicable statistics or components absent from the corresponding export. Seven Easter payroll windows resolve on Monday. The cash-bell VIX1D sample excludes one absent closing bucket, one missing planned session and the unresolved final origin.

## What followed the freeze

- Filled the comparison column of the literature review. No change to the protocol, input ledgers, original code, estimators, hypotheses, test family, dates, costs or grades.
- Added independent replication, reconciliation and release checks. Expanded diagnostic subsamples in the thin ledger without adding any hypothesis to the search. The original 3,949 rows cover every qualifying primary and direction cell.
- Added reading copies, report, charts from the locked chart code and a self-contained HTML viewer. Where two names refer to the same domestic policy announcement the reading copy collapses aliases. This affects eight of 168 lists. [Original ranks](tables/by_market.csv) retain both labels. All replacements follow the same pre-2019 sort.

## Replay and release checks

- Ran the estimators again in a clean archive of `0f92f60`, with a fresh working directory, the same input bars and IV/CFTC observations, and a different Python hash seed. SHA-256 agreed on all 29 comparisons. These comprise 23 tables, the three chart files, tests, forecast JSON and the original 3,949 thin rows plus the header.
- Ran the independent raw calculation and the additional presentation steps on that replay. All 39 generated files agreed byte for byte, including the complete thin ledger, the two lookup pages and the offline reader. This verifies determinism on the captured inputs. Live archives can revise their history.
- 51 pre-freeze Python tests and nine [published-file tests](code/release_test.py) passed. [Full validation](code/validate.py) checks 322,230 origins, the 10,151 comparisons, 6,561 thin rows, 7,556 pricing summaries and all 56 forecasts. The [offline reader test](code/reader_test.cjs) passed at widths of 390 and 1,360 pixels, including pricing details, stale-window labels and CSV export.
