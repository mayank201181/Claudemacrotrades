# C51 | Coverage and independent checks

**No grade A.** The complete, frozen family has 18 hypotheses, 54 estimates including both time splits and 864 sensitivity rows. The largest limitation is selection. Of 43 scheduled records outside Norway, only 17 produced a clean first-20-session basket date. Four currencies account for all 17.

**Status key.** Done means the specified search, calculation or file is complete for the stated population. Partial means a source, field or observation is missing or only bounded. Not done means no usable observation could be established. A documented screen with no qualifying schedule is a search result. It does not establish the absence of intervention.

## 1 · The list before prices

| Item | Status | Evidence and limit |
|---|---|---|
| First read the current Swedish decision | Done | [Release](https://www.riksbank.se/sv/press-och-publicerat/nyheter-och-pressmeddelanden/pressmeddelanden/2026/riksbanken-beslutar-att-finansiera-en-del-av-valutareserven-med-valutalan-via-riksgalden/) and [decision, section 1a–c](https://www.riksbank.se/globalassets/media/nyheter--pressmeddelanden/pressmeddelanden/2026/261216-prm-afm/beslut-finansiering-av-valutareserven.pdf). The new USD 8bn and EUR 2bn spot leg is half the foreign borrowing. A separate block replaces existing funding. |
| Prior scan | Done | [23 entries](prior_research.csv) including papers and repositories. Began at `ddef8f52`. The complete list and all columns except the comparisons predate pricing. |
| Every announced programme since 1999 | Partial | [579 frozen records](programmes.csv), 484 with issuer text or a preserved copy. [207 screens](screens.csv) include missing terms and non-qualifying cases. The searches also covered [20,450 BIS speeches in 28 annual files](evidence/bis_archives.csv). Some archives are incomplete. |
| Terms frozen before measuring prices | Done | `9c3b8271bae83ee79a6773c66d7b9944ae4e12ca` holds the design, code and ledger. [Canonical SHA-256](evidence/list.sha256) covers the fields preceding `sample`. Rechecked before and after enrichment. [First complete results](https://github.com/mayank201181/Claudemacrotrades/commit/93d68c1e66514eb31983a58e3a8d9be551c61b2e) precede the supplement. |
| Later discoveries | Partial | [84 supplemental records](archive_programmes.csv) revisit 39 frozen IDs and add 45. [30 further screens](evidence/archive_screens.csv) include suspensions. These were found after pricing, pinned at `ace6863e` and priced separately. None enters the 18 tests, grades or controls. |
| One row, link and terms sentence | Partial | One ID per mandate, schedule, revision or leg. All frozen records have a link and excerpt or source description. The [combined inventory](inventory.csv) has 624 distinct IDs, 565 with issuer texts. Of 59 other cases, 56 have the official Norwegian series. See Russia, Chile and Türkiye below for the other three. Overlapping legs cannot be added. |
| News day and local hour | Partial | 571 dates and 431 nonblank clocks at freeze. The later evidence supplies eight missing datelines. Across both vintages 462 IDs have clock entries including scheduled hours, bounds and proxies. They are labelled in `time_basis`. A recorded day need not establish the exact public dateline. |
| First day, end and horizon | Partial | 577 starts, 564 ends and 513 planned horizons at freeze. Latest evidence gives 621 starts and 608 ends including proxies, terms and reported completions. Israel 2021/2023 and the first regular Turkish funding day in June 2013 remain open. |
| Size, pace and stated motive | Partial | Narrative terms for all 579, numerical `daily_m` on 563. Totals, variable minima, offers, conditional ceilings, estimates and completed amounts are distinguished. Delayed size information is suppressed from earlier states. |
| BIS survey-year spot plus outright forwards | Partial | [Method and source](README.md#reading-the-evidence). At freeze 170 start-year, 167 notice-year and 531 earlier-survey ratios. With later evidence 179, 184 and 567 respectively. Blank for non-survey years, missing instrument splits, missing paces or unavailable conversion. Earlier surveys alone inform the state. |
| Expected or unexpected | Partial | Evidence in `expected`. 80 of 93 scheduled records lack a documented expectation, 11 have earlier indications, one an uncertain poll and one a retrospective forecast. No inference from price direction. |
| Stopped early | Partial | Supersessions, pauses, replacements and source-specific endpoints are recorded where found. 466 frozen rows are unknown, including 328 Norwegian rows with no identified intramonth replacement. Silence does not prove execution. |

### Authority coverage

The numbers below refer to the original [ledger](programmes.csv) and [screens](screens.csv) unless marked later. A scheduled row can still fail the price or timing checks. Country details include the [Norwegian archive](evidence/norway_notes.md), [Latin American inventory](evidence/latam_notes.md) and [subsequent issuer searches](evidence/archive_notes.md).

| Authority or programme | Status | What could be established |
|---|---|---|
| Riksbank 2020–22 | Partial | December 2020 signal, 13 January 2021 terms, 1 February launch confirmed on 1 March. The February 2022 acceleration had an explicit first day. [99 weekly observations](evidence/sweden_weekly_2021_22.csv). Only the second event qualifies. |
| Riksbank September 2023 hedge | Done | Review, signed decision, release, 25 September start and 26 January 2024 completion. Timing and total are verified. Calendar attribution limits appear under test 3. |
| Earlier reserve purchases and Swedish state flows | Partial | [Dossier](evidence/sweden_terms.csv) and 19 screens. Debt Office borrowing in 2009 and 2013, annual benchmarks and retrospective position changes do not fix a first spot trade and pace. |
| Riksbank 2026–28 | Done | `SE2027` is the live holdout. `SE2027Swap` has no assumed spot sign. Stable-market condition and monthly ranges retained. |
| Norges Bank | Partial | 324 regular months, five revisions, March 1999 restart and three funding notices. 269 regular originals and four original revisions. Missing 55 regular pages and one revision use the bank's announcement series. Later 1999 steps are retrospective only. Seven year-end datelines corrected. April 2002 conflict excluded from matching. |
| Swiss National Bank | Done | 13 screens covering the floor, discretionary sales and purchases, gold, liquidity operations and swaps. No advance fixed domestic FX leg recovered. Earliest individual swap allotment terms remain unresolved. |
| Reserve Bank of New Zealand | Done | Five screens. The 2007 build was already under way, the 2023 framework withheld amounts. No dated future NZD obligation established. |
| Reserve Bank of Australia | Done | Eight screens including reserve replenishment, gold, government FX and dollar loans. No dated AUD conversion commitment found. |
| Bank of Israel 2008 onward | Partial | March start and July acceleration verified. The 2013 gas programme gave annual targets. The 2021 USD 30bn envelope and October 2023 sale and swap caps have no verified first trade date. Liquidity facilities screened separately. |
| Czech National Bank | Partial | Five screens. April 2004 discretion, later description of fixed daily sales in 2007–12 and 2021/2023 resumptions. No contemporaneous notice with both daily size and first day recovered. |
| Bank of England and HM Treasury | Done | Nine screens. UK auction dates and quantities are documented. Gold settled in USD, proceeds went into reserve currencies. No compulsory GBP leg identified in those auctions or the reserve financing plans. |
| Brazil | Partial | Five dated swap schedules, 20 screens and the later [2019 offset confirmation](evidence/archive_screens.csv). Cash sales paired with reverse swaps targeted unchanged net exposure. Some early cash notices remain unavailable. |
| Mexico | Partial | 36 records including 20 positive quarterly programmes and eight scheduled cases. Keep the initial rule and first priced quarter distinct. The September 2009 continuation has no explicit first day. [Terms and timing](evidence/latam_status.csv). |
| Chile 2019, 2021, 2022 and other programmes | Partial | 15 records, nine scheduled. Keep 2019 and 2022 caps apart from the first-week USD 200m daily spot offers. The 2021 implementation followed the initial announcement. Later evidence adds the August 2026 cap and the 2009 Treasury mandate. Its 19 March Council date is a proxy for public notice. |
| Colombia | Partial | 15 records, four scheduled. Includes cash, puts and rollover terms. 2008 and 2010 starts are retrospective. The later issuer report verifies the 19 December 2023 USD 1.5bn cap without a first auction day. |
| Peru | Partial | Two screens. Discretionary interbank operations and a 2010 Treasury lead lacked a verifiable prior date and committed amount. |
| Russia | Partial | 100 records at freeze. With 21 additions there are 107 distinct gross monthly schedules, February 2017–February 2022 and January 2023–December 2026 excluding the March–April 2026 pause. Mirroring, suspensions and offsets recorded separately. July 2019 dates and pace use a later CBR table and secondary dateline. |
| Hungary | Done | Three capped conversion or tender facilities and seven screens. The amount depends on take-up. No unconditional flow assumed. |
| Poland | Partial | Four screens plus the March 2022 ministry notice. Historical sales, annual estimates and a preference for market conversion supplied no firm start with an amount. |
| Romania | Partial | Three screens. Managed-float interventions, the CHF debate and a liquidity facility yielded no public commitment with both terms. |
| Türkiye | Partial | 46 records and [dated forward auctions](evidence/turkey_forwards.csv). Later evidence revisits 30 and adds 22. Printed notices correct 2007, 2010 and 2011 dates. The 2004 restart relies on paragraphs 45–46 of the next policy review because the original PDF loses numerical glyphs. |
| India | Done | [47 RBI source records](evidence/rbi_evidence.csv), 14 dated schedules including 13 swaps and one cap. Near and far legs offset. No permanent spot sign inferred. |
| Korean pension swap | Partial | 17 screens include NPS line renewals, increases and hedge permissions. No compulsory first draw with stated size. Two separate BOK auction records. Several older tender attachments were unavailable. |
| Japan GPIF | Done | Four screens cover 2013, 2014, 2020 and 2025. A foreign asset target or effective date does not impose a net JPY sale on a specified day. |
| Extensions beyond the named list | Partial | Iceland's 2025 schedule is in the frozen set. Earlier builds and leads in Argentina, Ukraine and Venezuela are in the screens, without sufficient advance terms. |

## 2 · Four stages

[All windows](stages.csv) give the base, first and final return dates, sign, clock, mark count and failure reason. [Coverage by currency](stage_coverage.csv) reconciles the 93 scheduled records to eligible windows. Count a common entry date once. No inference uses the additional archive cases.

| Item | Status | Measurement or gap |
|---|---|---|
| News session | Partial | 70 of 93 main observations across 69 dates, 65 basket observations across 64 dates. The 23 missing main endpoints include all scheduled CLP, COP, ILS and ISK cases. A full-day move includes time before the news. |
| After the news through the last pre-start close | Partial | 64 genuinely empty waits, 11 missing main endpoints. 18 observations on 17 main dates and 17 on 16 basket dates. The news close is the base. |
| First 20 sessions | Partial | Floor of one usable return and cap at the published end. Five otherwise measurable starts overlap their own news. 24 further main windows miss endpoints. 64 main and 58 basket dates remain. Fixed 20 also shown. |
| Remainder | Partial | 14 empty, ten without an announced end and 16 missing main endpoints. 53 main and 51 basket dates. [Later end dates](reported_ends.csv) are retrospective only. |
| Currency versus main pair | Done | EUR or USD per [frozen map](frozen.md). Positive log bp mean a move in the direction of the programme. Each of 579 records has both portfolios and five windows, including failures. |
| Comparable-currency basket | Done | [Weights](design.py) and [Nordic components](nordic_components.csv). SEK versus ½ EUR and ½ NOK. NOK versus ½ EUR and ½ SEK plus 0.10 Brent cash. FX-only check strips oil. |
| Gross and net bp, normal days, median, mean, right count, path | Done | [Tests](tests.csv), [markets](markets.csv) and [event paths](events.csv) include signed gross and net measures. Worst path includes the initial zero and identifies the adverse date. Worst terminal close is reported separately. Missing marks and intraday moves can conceal larger losses. |
| Later evidence | Done | [840 supplemental windows](archive_stages.csv), [actual-end checks](archive_reported_ends.csv) and [explanatory variables](archive_features.csv) use the same rules. Treat overlaps, caps and gross fiscal targets descriptively. |

## 3 · Sweden in 2023

| Item | Status | Measurement or gap |
|---|---|---|
| Review, announcement and start | Done | [29 June review through 26 January completion](sweden.csv). Includes 21 September news, one waiting session, 25 September first day and the full news-close to start-close interval. Coincident policy news precludes isolation. |
| EUR, USD and NOK month by month | Done | Each comparison has active and whole-month observations, September 2023 through January 2024. Separate the planned midpoint in the timing study from the actual completion date in the case study. |
| Rate differential with Germany | Partial | ECB monthly mean SE minus DE ten-year convergence yields in bp, with a separate daily policy-rate differential against the ECB. Full-month averages are contextual only. The daily Stooq requests returned HTML, and the ECB FM and IRS daily queries returned no matching series. No partial-month daily yield change inferred. |
| World equities | Done | Adjusted close of the US-listed iShares MSCI ACWI ETF on the available equity dates. [Dates and log moves](sweden.csv) identify the underlying interval. |
| Actual sales by month | Partial | [18 weekly observations](evidence/hedge_weekly.csv) from matching Swedish and English issuer exports total USD 8bn and EUR 2bn. [Month boundaries](evidence/hedge_months.csv) give exact EUR and two split weeks of USD. October, November and December USD allocations are bounded. No even allocation assumed. |
| Reconciliation | Partial | [Issuer comparisons](evidence/sweden_aggregates.csv). End-December USD 6.600bn in the weekly file versus 6.7bn in the 2023 report is unexplained. EUR 1.212bn rounds to 1.2bn. The monthly liquidity reports combine debt office and central bank transactions. |

## 4 · Descriptive drivers

The [571 pre-news rows](features.csv) use only the data admissible at the prior close. [Drivers](drivers.csv) gives 646 state and time-split summaries, including unknowns. No regression, search for a threshold or subgroup re-grading.

| Item | Status | Measurement or gap |
|---|---|---|
| Pace relative to turnover | Partial | 76 of 93 scheduled rows have an admissible pre-news ratio. Cut at 0.25% of prior BIS spot plus forwards. Norway change tests use the absolute difference, including a move to zero. |
| Surprise | Partial | No cross-country series of pre-release forecasts. Distinguish flagged intent, individual forecasts, unknowns and retrospective commentary. A change in size alone does not measure a consensus miss. |
| Prior speculative positioning | Partial | [Contract coverage](position_coverage.csv). 80 dated admissible observations, ten on scheduled rows. CFTC Legacy futures-only noncommercial net positions predate the previous close. BRL, MXN and RUB supply the usable series. Neither Nordic currency has an admissible contract here. |
| Prior three-month trend | Partial | Signed 63-session main-pair move through the prior close for 368 announcements, 70 of 93 scheduled. Missing endpoints remain unknown. |
| With or against monetary policy | Done | Change over 90 calendar days in the effective BIS domestic policy rate signed to the programme or Norwegian change. All 93 scheduled rows have the rate state. Does not capture forward guidance or simultaneous surprises. |

## 5 · Norway

| Item | Status | Measurement or gap |
|---|---|---|
| Monthly changes and turns | Done | [Release ledger](evidence/norway_input.csv) gives 323 contiguous priors, 167 changes, 60 starts, turns or changes of at least half among regular notices. Combined study admits 46 regular levels, three revisions and one restart after the original-source and nonzero rules. |
| EURNOK on the day | Partial | [143 of 167 monthly changes](norway.csv) are measurable, 89 through 2018 and 54 later. The first usable Nordic history starts August 2003. Earlier changes have no complete change-and-control observation. Appending the bank's distribution purchases matters from March 2025. |
| EURNOK in the month | Partial | Same 143 events. Full calendar month in the primary study. [Earlier cut](norway_control_cut.csv) stops before the planned next release. Revision-day and remaining-month moves stay separate. Incomplete December 2026 is excluded from full-month outcomes. |
| Matched controls | Done | [Matching results](controls.csv). Five earlier unchanged announcements per event and per primary horizon. 715 day and 715 month controls. Eligible controls end before news and stage, cannot overlap within a set and can be reused across events. |
| Sign, level, zero and size checks | Done | [Breakdowns](norway_groups.csv) include higher, lower, unchanged, new level, change, large changes and original-source pairs. `eur_nok_bp` retains quote direction. A move to zero has a change sign but no level sign. |
| Costs and announcement hour | Partial | 10 bp per round trip. [Budget versus observable spread](sensitivity.csv), [88 original timestamp decompositions](release_hours.csv) and [means](norway_hours.csv). Missing hours, inactive quotes and the corrected December 2017 clock preclude universal coverage. |

## 6 · Today

| Item | Status | Measurement or gap |
|---|---|---|
| EURSEK since 16 December | Done | −126.16 log bp in the quote from the 16 December 2026 NY close through 24 December at 17:00. [Current moves](current.csv) also show decision day and the inclusive seven-session move. |
| USDSEK and NOKSEK | Done | −158 and +48 bp rounded, same six sessions. [Independent quote checks](current_audit.csv) include hourly alternatives. Holiday spread differences are visible. |
| Same elapsed sessions | Done | [Case-level comparisons](elapsed.csv) and [summaries](elapsed_summary.csv). Six after, seven including, by primary pair, basket and common comparators. Only three historical dates were still waiting at six sessions. |
| One-month ATM and 25-delta risk reversal | Not done | No dated free two-sided volatility surface verified for any of the three pairs. [22 source checks](evidence/option_search.csv). All values are explicit nulls. |
| Three-month ATM and 25-delta risk reversal | Not done | Same [coverage gaps](evidence/options.csv). No conversion from realised volatility or from a different currency pair. |
| First weekly sales report | Partial | [Calendar](evidence/calendar.csv). Two-week lag announced. 19 February 2027 at 10:30 Stockholm is an estimate based on the prior Friday convention. Date and hour unconfirmed. |
| Riksbank meetings and releases | Done | All eight 2027 monetary policy meetings and the following decision dates, with the scheduled local decision times. January funding, February FX start and August runoff are distinct. |
| Egetis 29 December | Done | Expected settlement start for the initial tranche, about SEK 4.89bn from accepted shares and consideration. ANI's contingent hedge is disclosed separately. Settlement does not identify a market FX trade. |
| Egetis 22 January | Partial | Expected settlement start for the extension after the 15 January deadline. Additional acceptances and any net FX still outstanding are unknown. |
| Practical conclusion and loss case | Done | [Verdict](verdict.md) gives the stage, magnitude, dependence on the Swedish dates, the relative NOK result, risks and conditions that would change the inference. No trade recommendation. |

## Shared rules

| Item | Status | Check |
|---|---|---|
| Coordination and deadline | Done | Coordinator and four separate research or verification assignments, below 40. Work within the seven-hour limit on 27 December 2026 UTC. The [task](../../astra_tasks/C51_official_fx_programmes_2026-12-27.md) matched the requested SHA-256 `aaab0c3b0a9b50cf634d8cb60fedcea23fc58a979eb117dd85e88928d808b341` on initial and subsequent fetches. |
| Public data and permissions | Done | Environment allowlist and [codex-inputs pin](https://github.com/mayank201181/Claudemacrotrades/tree/7347b50e9ea982b251341c058608c93cbc1b2d0a), plus explicit user approval for named authorities’ original public releases and Egetis filings via Exa. No expansion of the Cloud allowlist, private feeds, login, key or SQL. |
| Dated sources and assumptions | Done | [196 retrieval records](retrievals.csv) give URLs, UTC collection times and SHA-256. The ledger, issuer extracts, sale series and calendar give original documents or archive locators. Calendar proxies, policy dates, analytical lags, assumed costs and estimated dates are labelled. |
| Reuse main and open draft loaders | Done | [Reproduction](README.md#reproduction). Main C13 and technicals clocks. C18, C23, C24 and C25 objects read at fixed revisions without changing branch. |
| Needed markets only | Done | [NY close inventory](coverage.csv) covers 18 currencies used in programmes and peer legs. Also Brent spot, ACWI, relevant sovereign and policy rates. No 55-market build. No prices for unrelated assets. |
| FX closes and Yahoo | Done | DST-aware 17:00 New York throughout. [96 clock comparisons](clocks.csv) at −1, 0, +1 weekdays with a common intersection, median absolute log difference and at least 20 dates to call a closest alignment. The EURUSD, USDNOK and USDSEK Yahoo daily labels all align best to the prior OANDA date. Only verified hourly Yahoo marks are eligible. [Clock table](README.md#clock-audit). |
| Close order and information set | Done | Earlier European sessions, US-listed world equities usually 16:00 NY, then FX 17:00. EIA physical Brent is a same-date outcome reported later, excluded from states and matching. Untimed [reference-rate diagnostics](fix_diagnostic.csv) never enter NY estimates. Signed news-day returns are associations from the prior close. |
| Futures rolls | Done | [Roll log](rolls.csv) has headers only. No futures prices used. CFTC series are counts. Brent is the physical assessment. |
| Normal day, big day and floor | Done | 1.2533 × prior 21 mean absolute one-day returns, no bridging. At most 32 sessions back. 614 of 682 primary tickets have uninterrupted 21-day histories. Uninterrupted-only rerun provided. Absolute z ≥ 2 counts as big. [Floors](costs.csv) of 5 bp for Nordic G10 and 10 elsewhere bind on zero primary tickets. |
| Freeze and no tuning | Done | [Design](frozen.md) committed 08:09:36 UTC. The earliest numerical retrieval logged at 08:10:00 UTC. The original test file reproduces byte for byte. See mechanical changes below. No late-period selection or reassignment of grades. |
| Early and late split | Done | Through 2018 and 2019–24 December 2026, only complete within-period outcomes. Live Swedish decision excluded from all histories. |
| Calendar clustering | Done | 682 event rows. Same entry date receives one vote after averaging coincident observations. The ex-Norway family reuses those tickets. |
| Common circular placebo | Done | 2,000 synchronized shifts, seed 20261227, one integer for all markets, preserving period, direction, duration and budget. Incomplete clusters dropped. A draw retaining fewer than half the dates counts against the hypothesis. No resampling until success. |
| Ten percent false-discovery rule | Done | One-sided plus-one p and Benjamini–Hochberg over all 18, repeated by period. Smallest adjusted p is 0.516 overall, 0.770 early and 0.117 late. |
| Drop best two years | Done | [Sensitivity](sensitivity.csv), by summed date-level score with deterministic tie-breaking. Both removed years identified. |
| Drop 2008 and 2020 | Done | Same table, both removed together. |
| Drop each asset class | Done | FX removal empties the family. Commodity removal strips Brent. Rates and equities supply context only. The full 16 variants yield 864 rows. |
| Matched days and costs | Done | 3,315 earlier matched paths across 667 of 682 event rows. 15 had fewer than three admissible controls and retain no comparison. [Leg budgets and sources](costs.csv), [quoted spreads](spreads.csv), greater-of-quote-or-budget and doubled round trips. Carry excluded. |
| Grade A to D | Done | [Frozen three checks](frozen.md#inference-and-grades). Zero A, two B, four C and twelve D. Each C and D has its own `appeal`, `breaks` and `residual` in [tests.csv](tests.csv). Only the pooled tests receive grades. |
| Thin single-market cases | Done | [2,198 dated rows](thin.csv) for 418 groups of 3–9 dates, reconciled to [markets.csv](markets.csv). Of these, 266 rows in 36 groups belong to the segregated later archive. Each includes date-shift p and fair-coin upper tail. [Pooled lists](cases.csv) also retain the B cases. |
| PM answer and no advice | Done | No-clearance conclusion first. Gross and net outcomes, timing, drawdown, lack of verified consensus and Nordic positioning, and evidence that would overturn the interpretation. |

## Changes after the freeze

No observation was added to the graded population. [Primary output](tests.csv) SHA-256 `8418ed77beedeed5b4691832318e06a625475e5db7b97049542d0ec140bcee4b` is identical to the first run. The release dates, sample rules, normalisation, grades, placebo draws and cost budgets used for those results stayed fixed.

| Item | Status | What changed |
|---|---|---|
| Source fallback | Done | [First-run issues](evidence/first_run_issues.csv) preserve unavailable early Nordic minute history, FRED Brent HTTP 503 and Stooq HTML. EIA physical prices and monthly ECB yields use the fallback paths written before pricing. [Offline log](unavailable.csv) records the missing FRED response as a cache miss. |
| Dukascopy bid and ask | Done | `ASK` silently returned bids. `B` agreed with `BID`. `A` returned distinct asks. Corrected the ask key and cache names and added a guard. 4,423 EURNOK and 5,749 EURSEK spreads. Affected spread evidence and 26 wider-cost sensitivity rows. |
| Release clock | Done | A correction stamped 10:37 was an unreliable initial clock for December 2017. Excluded from the known-hour audit and timestamped controls. Applied the shifted notice consistently to Norwegian overlap checks, removing two overlaps in the delayed-clock month diagnostic. |
| Swedish realised volumes and rate labels | Done | Replaced preliminary residuals with both official weekly exports, calendar bounds and the annual-report comparison. Suppressed full-month government means on partial-month records. Updated the graphic and commentary. These data are outcomes. |
| Survey years | Done | Removed fallback years in descriptive fields. Six missing Russian datelines do not acquire a publication-year share from a first day. Two undated Israeli starts do not acquire a start year from an announcement. |
| Reproduction and verification | Done | Atomic CSV writes protect the input against interruption. Pinned runtime and time-zone dependencies, reporting code, offline audit and regression tests added. [Original vintage](evidence/list.sha256) reverified, as were the earlier comparison fields in [prior research](prior_research.csv). |
| Later issuer archive | Done | [Separate hashes](evidence/archive.sha256). Matched all 97 existing columns in each of 579 records, 1,569 pre-existing market rows and 1,932 pre-existing thin rows to `93d68c1e`. Applied identical percentage rounding to the later evidence in both files. The appendix changes no primary estimate or match. |

## Blind recomputation

A separate agent received the unpriced ledger, the public Norwegian input, frozen definitions and budgets, and raw market files. It had no access to the first implementation or results during the reconstruction. [Independent code](evidence/independent.py) and [its summary](evidence/independent_summary.csv) cover the five requested numbers and an additional control comparison. The audit matched all 305 event windows and 715 individual Norwegian news controls. Differences are saved result less blind calculation, in log bp. The largest absolute difference is 0.0000304 bp. Seven-significant-digit serialization explains all six.

| Headline | Status | Saved bp | Blind bp | Difference bp |
|---|---|---:|---:|---:|
| EURSEK quote, 16 to 24 Dec 2026 close | Done | −126.162800 | −126.1627696123 | −0.0000303877 |
| SEK vs EUR, 22 Sep 2023 to 26 Jan 2024 close | Done | +418.536100 | +418.5360751657 | +0.0000248343 |
| Norway notice, net mean of 143 | Done | −0.9454101 | −0.9454101298707 | +0.0000000299 |
| Norway month, net mean of 143 | Done | −2.463245 | −2.463245352958 | +0.0000003530 |
| Ex-Norway basket first 20, net mean of 17 | Done | +70.23668 | +70.23667785148 | +0.0000021485 |
| Extra check, Norway notice excess | Done | +7.499419 | +7.499418585119 | +0.0000004149 |

## Deliverables

| Required output | Status | Location or check |
|---|---|---|
| `verdict.md` | Done | [Five-line opening and analysis](verdict.md), under 200 lines. |
| `frozen.md` | Done | [Pre-price definitions and cut-offs](frozen.md), unchanged. |
| `prior_research.csv` | Done | [23 sources with comparisons](prior_research.csv). |
| `programmes.csv` | Partial | [Immutable input and enrichment](programmes.csv) plus the labelled [later archive](archive_programmes.csv). See test 1 for inventory and field limitations. |
| `tests.csv` | Done | [54 primary rows](tests.csv). |
| `thin.csv` | Done | [All single-market groups of 3–9 dates](thin.csv). |
| `today.json` | Done | [Holdout, current comparisons and dated calendar](today.json). Missing volatility quotes are null. |
| `completeness.md` | Done | This checklist and signed deviations. |
| Three charts | Done | [Timing](stages.png), [Swedish hedge](sweden.png), [Norwegian controls](norway.png). |
| `codex_research.json` | Done | [All nine fields](codex_research.json). The B and 6/17 matched base rate refer to the 17-date ex-Norway first-20 basket. |
| Code and tests | Done | [Run guide](README.md), [runner](run.py), [audit](audit.py) and [tests](test_c51.py). Fresh pinned environment, offline replay, raw reconciliation and 30 tests passed. The combined file is checked against all 4,992 stage-by-portfolio cells, including exclusion reasons. |
| No raw price series | Done | CSV outputs hold terms, survey denominators, position counts, spreads, rate gaps, date windows and derived outcomes. Raw feeds and intermediate price caches stay outside the checkout. |
| One draft PR, prescribed branch and scope | Done | `astra/c51-official-fx-20261227` against `main`. Only `research/c51/`. No other push destination, ready transition or merge. |
