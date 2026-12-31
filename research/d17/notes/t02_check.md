# Topic 2 coverage

| Item | Status | Evidence or limit |
|---|---|---|
| 2.01 · Freeze, rule definitions, publication clock | done | First commit 130efe1. Closing entries except listed gaps at the opening print and full-session US futures at the next open. See [exceptions](../notes/t02_evidence.md). |
| 2.02 · Six equity markets, six transfer markets | done | [Calendar and eligible coverage](../cases/t02_coverage.csv), NY17 for FX, currency futures for gaps. Front series carry roll risk. |
| 2.03 · 2, 5, 10, 21, 63 sessions after costs against same trend | done | [Market tests](../cases/t02_tests.csv) and [equal-market results](../cases/t02_pools.csv). Empty cells explicit. Hourly limits below. |
| 2.04 · First pullback and rally after fresh 20- and 252-session closing extremes | done | Both arms, prior two-session low or high and three-session sensitivity. [Signal code](../code/t02_signals.py). |
| 2.05 · Two and three strong closes, both signs, next day and common holds | done | Top and bottom 10% and 15% sensitivities. [Counts](../cases/t02_rule_coverage.csv). |
| 2.06 · Last-hour alignment, from when, all holds | partial | [Quarter-hour and hourly coverage](../cases/t02_hour_sources.csv), [FX extension](../cases/t02_fx_hour_sources.csv). The 59-session common cash sample lacks +63 outcomes. [Supplemental hours](../cases/t02_earlier_hour_sources.csv) allow +63 on S&P and Nikkei only. Missing holiday endpoints and earlier snapshots are unknown. |
| 2.07 · 0.5, 1, 1.5 ATR up/down gaps, same day and week | done | Reported non-US index opens and listed futures. [Nikkei execution checks](../cases/t02_tokyo_source.csv) show opening-print sensitivity. No fill guarantee. |
| 2.08 · NR7 break, size and direction separately | done | Absolute and signed forward moves, both signs and NR6. Absolute movement is a volatility diagnostic. No implied premium input. |
| 2.09 · New 20-session intraday high, bottom quartile close vs other highs | done | Short with bottom 20% sensitivity. The brief specifies the daily high, with no separate timestamp restriction. |
| 2.10 · Every case by date, controls, missing states and latest readings | done | [Twelve dated case ledgers](../notes/t02_evidence.md#event-files), [latest](../cases/t02_latest.csv), [22–30 December checks](../cases/common_close_audit.csv). |
| 2.11 · Standard splits, n and pre/post 2010 | done | [Split cells](../cases/t02_splits.csv) re-match ordinary dates within each bucket. Zero and unknown cells explicit. |
| 2.12 · Window through 31 December and from that close | done | [Dated path legs](../cases/t02_turns.csv) and [re-matched aggregates](../cases/t02_yearlegs.csv), inclusive of matched crossers. |
| 2.13 · Chance, neighbouring parameters, all variants, multiplicity | done | 2,514 market plus 404 pooled attempts. Common half-year sign resampling with exact small-block tails and fine simulation near the cutoff. Execution checks are supplemental. |
| 2.14 · Grades, chart, interpretation over 2 days to 3 months | done | [Setup grades](../notes/t02_evidence.md), [timing chart](../charts/t02_execution.png), [independent calculations](../code/t02_verify.py). |
