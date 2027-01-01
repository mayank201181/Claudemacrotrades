# C23 · Completion ledger · 26 December 2026

The [brief](../../astra_tasks/C23_how_long_at_the_extreme_2026-12-26.md), [final addendum](../../astra_tasks/C23_addendum_episodes_and_regime.md) and [26 December data correction](data_correction.md) govern in that order. **Done** includes an explicit replacement by a later instruction. **Partial** identifies coverage or verification limits. Results cover the public [market histories](data_sources.csv) from 1975 where available through 24 December 2026. The [source intervals](source_segments.csv) give actual starts and clock changes.

## Protocol, markets and clocks

| Item | Status | Work and limits |
|---|---|---|
| Earlier desk work and literature | Done | [C13–15 summaries, papers and public code](prior_research.csv). The new variable is time in the area. |
| Freeze before forward returns | Done | [Protocol](frozen.md) and [analysis code](https://github.com/mayank201181/Claudemacrotrades/commit/c9d59794e7fd4b03017cfe95aefc56302177d946) at 10:43 UTC. All rule changes including §8 preceded any outcomes. No earlier exit rule or shorter sample had been run. The later correction followed the original results. |
| Public, dated sources and cut | Done | [Receipts](input_receipts.csv), [calendar checks](calendar_receipts.csv), [CFTC](cftc_sources.csv) and [macro data](regime_sources.csv). No database, private feed or live job used. |
| Desk inventory and eight-year minimum | Partial | At [Technicals 42aca5a](sources.md) 120 of 144 qualify. [24 exclusions](data_sources.csv) include short swap histories, inaccessible benchmarks and an ambiguous MOVE identity. No substitutions to fill those slots. |
| Analogs funds | Done | [50 additional US-listed funds](data_sources.csv), removing duplicate EWZ and credit funds. Split-only range, total-return changes. |
| §6 full sound history plus starts since 2000 | Done | [170 qualifying histories](sources.md), 42 starting in 1975 and 108 before 2000. Start and feed accompany counts by row or shared source key. [Rarity](rarity.csv), [horizons](horizons.md), [evidence](evidence_scan.md) and [groups](card_groups.md) show both windows. |
| §6 London fixes and futures | Done | Gold PM and silver noon from 2 January 1975, excluding silver on 5 February 1983, then 30 August 2000 Yahoo fronts. [Overlap](metals.md) distinguishes means and medians. Separate spot histories from 2003 and 2014. |
| Other long sources, gaps and joins | Done | [Fed, ECB, Treasury, EIA and other sources](source_segments.csv). Only a checked price range can warm across a switch. Stays, returns and indicator seeds restart. [Source limits](sources.md) include unavailable earlier spot hours. |
| Yahoo timestamps, blank and repeated closes | Done | [Market checks](source_quality.csv). New York conversion for daily futures. Verified hourly FX closes bypass weekend labels. Remove stale invalid records, retain genuine ties. No invented sessions. |
| Last 252 observations against calendars | Partial | [All markets checked](calendar_audit.csv). All six futures reconcile 252/252. Of 170 eligible histories, 163 reconcile exactly. [Exceptions](evidence_sources.md) for five FX pairs, the Euro Stoxx proxy calendar and an Australian yield date. Six histories without a 24 December close are withheld. |
| Futures roll treatment | Partial | [Contract checks](roll_checks.csv) validate the latest six switches. Older expiries are estimated. [Dated correction](data_correction.md) supersedes the original metal adjustment. Brent, WTI and gas still have roll risk. |
| Native units and scale | Done | [Arithmetic returns](code/panel.py) in % or bp. SD of 60 daily changes through entry times √h. No invented σ for missing scales. [Independent move check](history_checks.csv). |
| Five windows, both zone widths and sides | Done | [Main](rarity.csv) and [sensitivity](sensitivity_rarity.csv.gz) cover 63 to 1,260 closes, outer 5% and 10%, highs and lows separately. |
| §§1, 6 and 7 age, gaps and termination | Done | [Daily code](code/stay.py) starts at the first hit. Three consecutive closes strictly beyond the moving margin confirm the last inside close. Intervening breaks count toward age. §7 explicitly replaces `sessions_in_area` with `closes_outside`. |
| §7 main, check and references | Done | 0.5 ATR [main](stays.csv), 1 ATR [complete descriptive repeat](one_atr), zero as reference, unbroken and 25% endings [compared](sensitivity.csv.gz). Only 0.5 ATR enters inference. |
| §7 real ATR and stand-in | Done | [Calibration](atr_calibration.csv) uses simple ATR14 or 14 absolute changes times the post-2005 median ratio. [Rates family](rates_atr.csv) supplies close-only rates and curves. [FX checks](sources.md), proxy flags and [real-only stress](stress.csv). Calibration is retrospective. |
| Single-case entry and clustering | Done | First eligible close per bucket, signal or threshold. [Month counts and effective size](tests.csv), [joint month uncertainty](primary.csv) and [dollar month votes](currency_months.csv.gz). |

## What happened

| Item | Status | Work and limits |
|---|---|---|
| A1 count, median, 90th, records, dates by market | Done | [Rarity](rarity.csv) has one row per market, side and window, 1,700 rows per margin. Separate elapsed and first-eligible milestones at 21, 41 and 45. [All stay dates](stays.csv) include censoring. |
| A1 classes and silver | Done | [Class counts](class_rarity.csv) and [gold and silver](metals.md), spot and futures separately. In the 1975 London → Yahoo silver history, 38 completed low stays lasted at least 20 sessions, 19 at least 41. |
| A2 exits, confirmation and hazard | Done | [Exit rates](age_exits.csv) at 5, 10, 20 and 60, [hazard by bucket](hazard.csv) and [per-market exposures](market_hazard.csv.gz). [Further records and sizes](market_exits.csv.gz) use the running record at entry. |
| A3 distance from the record and lasting turn | Done | [After 20 and 60 sessions](after_end.csv), [markets](market_after_end.csv.gz) and [case flags](stays.csv). A lasting turn needs 60 subsequent sessions with no stricter extreme. |
| B original age buckets | Done | [B_bucket](tests.csv) covers 1–5, 6–10, 11–20, 21–40, 41+ and 21+. The requested day 45 versus day 1 contrast supersedes the original headline. |
| §2 survivors at days 1, 5, 10, 20 and 45 | Done | [Both margins and eras](horizons.md). One observation per stay that actually reaches each threshold, at the first eligible inside close. No survival requirement imposed on day one. |
| §2 odds, sizes by side, expected move and worst tenth | Done | [Distributions](bounce.csv.gz) at 2, 5, 10, 20 and 60, [native units by market](market_bounce.csv.gz), signed averages, median and mean by outcome, flats, tail, [best and worst paths](tests.csv). No mixing of bp and percentages. |
| §2 first hit, new record and end | Done | [Barrier shares](bounce.csv.gz) for equal ten-session volatility distances, neither hit, fresh record, last inside and confirmation. Closing observations only. |
| §2 ordinary, matched and day-count comparisons | Done | [Market controls](market_controls.csv.gz), [weighted pooled results](bounce.csv.gz) and exact card-age [benchmarks](card_groups.md). An off-zone day has no stay end. Counts with a valid match appear separately. |
| §2 currencies and 60% hint | Done | [NY close versus fixings](fx_clock.csv.gz), [dated cases](fx_dates.csv.gz), [USD month votes](currency_months.csv.gz). The [verdict](verdict.md) shows both ends, 1975 and 2000 windows, NY-only and both eras. |
| C trigger 1 versus 2 | Done | [Paired 21+ dates](primary_dates.csv.gz) and [contrasts](primary.csv). [All triggers](tests.csv) at 11+ and 21+, simultaneous, neither, no waiting, common-stay and live-break scans, ten-session failures. A common-stay subset is retrospective. |
| D RSI and MACD durations | Done | [Indicator definitions](frozen.md), [separate clocks](tests.csv) with two-day breaks, four age bands, exclusive and joint extremes and five-day triggers. MACD needs actual high/low history. Missing observations stay unknown. |
| D overlap and incremental comparisons | Done | [Both directions of overlap](overlap.csv), [same-age differences](evidence_scan.md) and [class stresses](scan_stress.csv.gz). |
| E seasonality | Done | [Past-only 10- and 20-session windows](evidence_sources.md) separately, support, opposition and the combined condition. [Independent audit](code/audit/recheck_primary_e.py) on both margins. |
| E analogs | Done | [Five prior non-overlapping blocks](code/evidence.py) per eligible query, 120 plus 60 sessions, strict unanimity and separate directions. |
| E momentum | Done | [Evidence scan](evidence_scan.md) compares improving 20-session change and signed 20/100 average gap at the same age. |
| E positioning | Partial | [Legacy futures](cftc_sources.csv) from 2000 cover 49 markets through 42 mappings. Only 40 current ranks. [Release exceptions and timing](evidence_sources.md) use dated observations and some inferred publication days. Earlier vintages and missing contracts are unavailable. |
| E volatility and narrowing | Done | [Separate conditions](tests.csv) for high and low realised volatility and compression during the stay. |
| E related markets | Done | [Counts, alone and in company](tests.csv) on a lagged [peer clock](evidence_sources.md). Multiple instruments can share an underlying. Regional close times are approximate. |
| E singles and pairs | Done | [Occurrences, observed complements and conditional results](tests.csv), first day and later first-hit scans. Only distinct evidence families enter pairs. No triples. |
| Historical information set | Partial | [Clock audit](evidence_sources.md). Earlier observations, session lags and known release exceptions are enforced. Public archives contain backcasts and revisions. An original vintage at every past cut cannot be guaranteed. |

## Statistical checks, screens and delivery

| Item | Status | Work and limits |
|---|---|---|
| Eighteen primary tests, two eras and FDR | Done | [18 results](primary.csv), [periods](periods.csv), 2015/2016 split and 10% Benjamini–Hochberg cut. No discovery. All other contrasts are descriptive. |
| Common timing placebo | Done | [2,000 rotations](placebo.csv.gz) shared across markets and contrasts. All 36,000 results independently reindexed in [verification](code/verify_results.py). |
| Pooling and exclusions | Done | [Class estimates](stress.csv) with fixed partial pooling, drop the best two years, one class at a time, crosses, futures and proxy ranges. [Secondary stresses](scan_stress.csv.gz) remain descriptive. |
| Grades and contrary evidence | Done | [All 18](verdict.md) and one explanation for each C and D with the positive indication, failing number and remaining qualification. Grades use the original gates. |
| Sparse observations | Done | [Main](thin.csv.gz) and [check](one_atr/thin.csv.gz) list market cells with 2–9 cases, every date, signed subsequent moves and binomial context. No inference from selected thin groups. |
| Today screen and market facts | Done | [JSON](today.json) includes 81 flagged markets among 164 fresh ones, five ranges, rank, age, oscillators, average crossing, seasonality, analogs, CFTC, volatility and peers. [Card index](card_index.md) gives both margins. |
| §4 earlier dates and relatives | Done | [Half ATR](card_dates.md) and [one ATR](one_atr/card_dates.md) include qualifying prior cases, or five longest when none qualify. Relatives appear separately when available. [Ten hand checks](card_checks.md) plus the reported silver example. |
| §5 shorter group | Done | [Two groups](card_groups.md) in `groups` and `groups_class` for each active age. Signed 2, 5 and 10 sessions from both the last inside close and observable confirmation. Median, mean and worst in native units. |
| §5 reached group | Done | [Main](card_groups.md) and [check](one_atr/card_groups.md), moves from entry, subsequent extreme, conditional path odds separate from rarity and every case where fewer than five qualified. |
| §§5–7 desk checks | Partial | [Dated reconciliation](metals.md). Present ages and outside counts agree. Removing ties reproduces the standalone silver count. Earlier warm-up explains the one-ATR proxy gold check. Several longer totals and quoted overlap medians still differ. No rule was fitted to a target. |
| §7 rarity gate | Done | [17 of 81](cards.md) pass the frozen 80% strictly-shorter rule. Every card carries `interesting` and one reason. No outcomes enter it. |
| §§3 and 8 inputs | Done | [Five-close volatility and dollar tags](evidence_sources.md), VXO before 1990, supplied [our dollar basket](../c23_inputs/README.md) unchanged, DXY alongside, 2s10s below zero, 0–50 inclusive or above 50. Slope over 63 sessions is descriptive. §8 replaces §3. |
| §8 comparison, missing values and joint dates | Done | [Case tags](regime_cases.csv.gz), [every basket disagreement](dollar_case_differences.csv.gz), [unfiltered and single filters](regime_views.csv.gz) and joint lists in [JSON](today.json). Shorter cases tagged at their own anchors. Per active market age and class ages 10, 20 and 45. Missing readings counted, fewer than ten marked. No regime tests. |
| Top ten and silver | Done | [Short copy](cards.md) includes spot silver in the ten and futures separately. [Silver detail](silver.md) distinguishes rarity, conditional moves and conflicting evidence. |
| Post-freeze metals correction | Done | [Dated record](data_correction.md), [raw and adjusted moves and scales](metals_move_check.csv.gz), both margins rebuilt with raw front metals including carry. [Unchanged dates, counts and flags](implementation.md) checked against the original. |
| Brent gaps and switch recount | Done | [All switches](switch_nights.csv), [31 removed gaps over 3%](brent_switches.csv) from Yahoo since 2007 and four class-only card warnings. [Independent OHLC check](code/audit/check_rolls.py). Small differences with the desk switch tally remain documented. |
| Before and after tests | Done | [All 18 together](primary_before_after.md), [full numerical comparison](primary_before_after.csv), the earlier [main](before_correction/primary.csv) and [wider](before_correction/one_atr_primary.csv) estimates retained. Exactly one grade changed, from D to C. |
| Daily function and reproducibility | Done | [Pure function](code/stay.py), [unit tests](code/test_stay.py), [build](code/rebuild.sh), [independent audits](code/audit/run.sh) and [instructions](README.md). The original input snapshot is required for a byte-exact replay. |
| Required documents, data and three charts | Done | [Five-line lead](verdict.md), [freeze](frozen.md), [rarity](rarity.csv), [stay ledger without levels](stays.csv), [scans](tests.csv), [screen](today.json), [cards](cards.md), this ledger and [digest](codex_research.json). [Metals](01_metals.png) · [Paths](02_paths.png) · [FX](03_dollar_pairs.png). |
| Scope | Done | Research files only under `research/c23/` on `astra/c23-time-at-extreme-20261226`. One draft for review. No changes to main, data branches, dashboard or database. |
