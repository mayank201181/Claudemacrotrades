# D17 · Coverage and data gaps

The table links each requirement to the underlying evidence. A partial row names the missing input or unverified inference.

| Item | Status | Evidence or limit |
|---|---|---|
| G.01 · Task digest and branch | done | Main `817e782`, byte-verified [brief](../../astra_tasks/D17_daily_2026-12-31.md). The [freeze](rules_frozen.md) is the first commit, `130efe1`. |
| G.02 · First-wave priority | done | Topics 1–3 completed and committed as the first result set. Later topics use separate commits. |
| G.03 · Source scope and end dates | done | [Public receipts](cases/common_sources.csv), [first and last dates](cases/common_coverage.csv) and each topic’s supplement. FINRA is pinned to `55fe615` on codex-inputs. |
| G.04 · 22–30 Dec grid, weekends and missing marks | done | [Calendar audit](cases/common_close_audit.csv), [terminal timestamps](cases/common_terminal_checks.csv), [unresolved older gaps](cases/common_missing_sessions.csv). Missing marks never become flat returns. Additional clocks have topic-level checks. |
| G.05 · FX day and publisher timing | done | [FX and regime clock](notes/common.md). Broker 17:00 New York session ends and separate intraday bars. Macro publication gaps are identified by topic. |
| G.06 · Forward calendar and turn convention | done | [Reference dates](cases/forward_clock.csv), with the 31 Dec 2026 close pending. Event ledgers below link to annual legs. |
| G.07 · Counts, controls and conditioning | done | Event and comparison denominators are in the topic tables and split CSVs, with missing statuses retained. Pooled index estimates use equal market weights. |
| G.08 · Reproduction and verification | done | [Independent checks](code/verify_priority.py) and the topic-level scripts reprice outcomes, validate dates and reconcile year turns. |
| 1.01 · Freeze, timing and cost | done | [Pre-outcome protocol](rules_frozen.md). Trigger close, next-session race, one case per record, 5 bp round trip applied to event and ordinary returns. |
| 1.02 · S&P closes since 1950 | done | [Cases](cases/t01_cases.csv). Nine resolved, 24 Dec 2026 open. Full-history record and fresh-1950 sensitivity both reported. |
| 1.03 · S&P daily high/low rebuild | partial | [Coverage](cases/t01_coverage.csv). Strict non-flat highs and lows start 2 Jan 1962 with later interruptions. Full vendor-range sensitivity separately labelled. Stooq returned a verification challenge. |
| 1.04 · Original nine, omissions and failure | partial | [Dated reconstruction](notes/t01_evidence.md). Count, 1957 exception and 24 Dec trigger match. The original chart roster is outside the allowed sources. Exact identities and omissions remain unverified. |
| 1.05 · Record, first low, bounce, second low, entry and both distances | done | [Case ledger](cases/t01_cases.csv) includes dates, levels, qualification, undercut and strict distances. [Funnel](cases/t01_funnel.csv) includes non-triggers. |
| 1.06 · Barrier order, duration and worst fall | done | [Race fields](cases/t01_cases.csv) cover elapsed sessions and days, adverse move from entry, unresolved paths and records already breached at signal. |
| 1.07 · Forward 1, 3, 6 and 12 months, year split | done | [Returns](cases/t01_cases.csv) at 21, 63, 126 and 252 sessions gross and net, plus [annual legs](cases/t01_year_legs.csv). Incomplete endpoints stay blank. |
| 1.08 · A driftless and B historical log drift and volatility | done | [Definitions and estimates](notes/t01_evidence.md). Per-case drift fit ends on the signal close. |
| 1.09 · C same barriers and raw two-distance matches | done | [Case estimates](cases/t01_cases.csv). Replay exact barriers, also match both observed distances within 2 pp on all dates and ordinary dates. Separate as-of columns. |
| 1.10 · D matching non-pattern corrections | done | [Control ledger](cases/t01_correction_controls.csv). Match within 2 pp above the trough. The 1954 start has no match, shown with bounds. Distinct cycle counts and equal-cycle comparison included. |
| 1.11 · Expected wins and chance of ≥8 of 9 | done | [Poisson-binomial tails](cases/t01_tests.csv). Matched coverage, support bounds and 21-session moving-block resampling, no artificial ninth observation. |
| 1.12 · S&P 1928–49 | done | [Signal-year strata](cases/t01_specs.csv). No closing trigger in that period. The 1929 cycle carries to July 1954. Early intraday data unavailable as flagged in 1.03. |
| 1.13 · Nasdaq Composite, Dow, DAX, Nikkei, FTSE 100, KOSPI and Hang Seng | done | [Coverage](cases/t01_coverage.csv) gives unequal history and missing sessions. Each uses its own observed record. [Clusters](cases/t01_clusters.csv) keep first signal within 63 US sessions. |
| 1.14 · Neighbouring 8%, 12%, 15% falls and 38%, 62% bounces | done | [Specifications](cases/t01_specs.csv) and [tails](cases/t01_tests.csv) cover all single-threshold moves and multiplicity. |
| 1.15 · Before/after 2010, 50/200, prior week/month, VIX, Fed | done | [Race splits](cases/t01_splits.csv) and [holding periods](cases/t01_forward.csv) include n, comparators and unknown states. |
| 1.16 · Current distances, odds, 22–30 December checks and Q1 clock | done | [30 Dec](cases/t01_today.csv), [common close audit](cases/common_close_audit.csv) and [prospective dates](cases/t01_prospective.csv). High/low state still awaits an undercut. |
| 1.17 · Grade, 2–63-session relevance and chart | done | [Evidence](notes/t01_evidence.md) and [chart](charts/t01_race.png). Grade D, thin history, no case for a fresh long from the pattern. |
| 2.01 · Freeze, rule definitions, publication clock | done | First commit 130efe1. Closing entries except listed gaps at the opening print and full-session US futures at the next open. See [exceptions](notes/t02_evidence.md). |
| 2.02 · Six equity markets, six transfer markets | done | [Calendar and eligible coverage](cases/t02_coverage.csv), NY17 for FX, currency futures for gaps. Front series carry roll risk. |
| 2.03 · 2, 5, 10, 21, 63 sessions after costs against same trend | done | [Market tests](cases/t02_tests.csv) and [equal-market results](cases/t02_pools.csv). Empty cells explicit. Hourly limits below. |
| 2.04 · First pullback and rally after fresh 20- and 252-session closing extremes | done | Both arms, prior two-session low or high and three-session sensitivity. [Signal code](code/t02_signals.py). |
| 2.05 · Two and three strong closes, both signs, next day and common holds | done | Top and bottom 10% and 15% sensitivities. [Counts](cases/t02_rule_coverage.csv). |
| 2.06 · Last-hour alignment, from when, all holds | partial | [Quarter-hour and hourly coverage](cases/t02_hour_sources.csv), [FX extension](cases/t02_fx_hour_sources.csv). 59 cash sessions leave no +63 outcomes. Missing holiday endpoints and earlier snapshots are unknown. |
| 2.07 · 0.5, 1, 1.5 ATR up/down gaps, same day and week | done | Reported non-US index opens and listed futures. [Nikkei execution checks](cases/t02_tokyo_source.csv) show opening-print sensitivity. No fill guarantee. |
| 2.08 · NR7 break, size and direction separately | done | Absolute and signed forward moves, both signs and NR6. Absolute movement is a volatility diagnostic. No implied premium input. |
| 2.09 · New 20-session intraday high, bottom quartile close vs other highs | done | Short with bottom 20% sensitivity. The brief specifies the daily high, with no separate timestamp restriction. |
| 2.10 · Every case by date, controls, missing states and latest readings | done | [Twelve dated case ledgers](notes/t02_evidence.md#event-files), [latest](cases/t02_latest.csv), [22–30 December checks](cases/common_close_audit.csv). |
| 2.11 · Standard splits, n and pre/post 2010 | done | [Split cells](cases/t02_splits.csv) re-match ordinary dates within each bucket. Zero and unknown cells explicit. |
| 2.12 · Window through 31 December and from that close | done | [Dated path legs](cases/t02_turns.csv) and [re-matched aggregates](cases/t02_yearlegs.csv), inclusive of matched crossers. |
| 2.13 · Chance, neighbouring parameters, all variants, multiplicity | done | 2,490 market plus 404 pooled attempts. Common half-year sign resampling with exact small-block tails and fine simulation near the cutoff. Execution checks are supplemental. |
| 2.14 · Grades, chart, interpretation over 2 days to 3 months | done | [Setup grades](notes/t02_evidence.md), [timing chart](charts/t02_execution.png), [independent calculations](code/t02_verify.py). |
| 3.01 · FINRA debits / M2 and unit check | done | [359 months](cases/t03_inputs.csv), Jan 1997–Nov 2026. USD millions / (1,000 × USD billions), multiplied by 100 for percent. |
| 3.02 · NYSE before 1997 | partial | [Fed Table 1.36](cases/t03_legacy.csv) includes 1993–95 year-ends and Jan–Sep 1996. NYSE [below FINRA in all 69 overlapping months](cases/credit_overlap.csv), Feb 2003–Oct 2008. No continuous 12-month early panel or valid splice. |
| 3.03 · 2000, 2007 and current peak dates, latest value and direction | done | [Retrospective peaks and current observation](notes/t03_method.md#levels-and-the-two-peaks). Two earlier peaks are two cases. |
| 3.04 · Publication lag and timeliness | partial | [335 dated H.6 releases](cases/t03_inputs.csv) and 12 M2 observations per release. FINRA timestamps and vintage file unavailable. Next month-end entry plus guarded 21-day sensitivity, with the 31 Dec close pending. |
| 3.05 · S&P explanatory power in levels and 12-month moves | done | [OLS with intercept](cases/t03_regressions.csv) for the full revised sample and the archive, with both eras. |
| 3.06 · First ratio falls of 5%, 10%, 15% from the 12-month high | done | [Monthly state](cases/t03_monthly.csv) and [dated events](cases/t03_cases.csv), rearm on exit only. |
| 3.07 · S&P-only controls and incremental information | done | Monthly price crossing at the same lag and at entry, [index-state comparisons](cases/t03_incremental.csv) and [matched estimates](cases/t03_tests.csv). |
| 3.08 · Debt growth minus index growth | done | YoY percentage-point spread and first zero down-crossings in the monthly and case files. |
| 3.09 · Top 5% known then | partial | Prior-only 95th percentile after 24 observations, all [months and runs](cases/t03_monthly.csv). Real-time M2 inputs from 1999. Historical FINRA revisions unverified. |
| 3.10 · Every 1/3/6/12-month return and worst fall | done | [Each dated opportunity](cases/t03_windows.csv) and [each case](cases/t03_cases.csv), 21/63/126/252 sessions. Worst fall from entry and running drawdown. Incomplete observations flagged. |
| 3.11 · Year-turn attribution | done | [Every leg](cases/t03_legs.csv) at the last December close and [conditional and ordinary means](cases/t03_turn_summary.csv) by part. |
| 3.12 · Regimes, eras and comparable base rates | done | [Split n and ordinary n](cases/t03_splits.csv) for 50/200, prior 5 and 21 sessions, VIX, Fed and pre-2010 vs later. |
| 3.13 · Chance, threshold neighbours, costs and multiple testing | done | [168 rule, clock and horizon combinations](cases/t03_tests.csv), six tests each. Block shuffles and circular shifts, Bonferroni, 5 bp per round trip. [Influence](cases/t03_influence.csv) is descriptive. |
| 3.14 · Late December daily blanks and monthly update dates | done | [22–30 Dec audit](cases/t03_audit.csv) and [shared series](cases/common_close_audit.csv). S&P and VIX through 30 Dec. Both monthly inputs end in November. |
| 3.15 · Grade, practical use, chart and sources wanted | done | [D for the sell signal](notes/t03_method.md), [chart](charts/t03_margin.png) and [source limits](notes/t03_method.md#sources-wanted). |
