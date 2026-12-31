# Topic 1 coverage

| Item | Status | Evidence or limit |
|---|---|---|
| 1.01 · Freeze, timing and cost | done | [Pre-outcome protocol](../rules_frozen.md). Trigger close, next-session race, one case per record, 5 bp round trip applied to event and ordinary returns. |
| 1.02 · S&P closes since 1950 | done | [Cases](../cases/t01_cases.csv). Nine resolved, 24 Dec 2026 open. Full-history record and fresh-1950 sensitivity both reported. |
| 1.03 · S&P daily high/low rebuild | partial | [Coverage](../cases/t01_coverage.csv). Strict non-flat highs and lows start 2 Jan 1962 with later interruptions. Full vendor-range sensitivity separately labelled. Stooq returned a verification challenge. |
| 1.04 · Original nine, omissions and failure | partial | [Dated reconstruction](../notes/t01_evidence.md). Count, 1957 exception and 24 Dec trigger match. The original chart roster is outside the allowed sources. Exact identities and omissions remain unverified. |
| 1.05 · Record, first low, bounce, second low, entry and both distances | done | [Case ledger](../cases/t01_cases.csv) includes dates, levels, qualification, undercut and strict distances. [Funnel](../cases/t01_funnel.csv) includes non-triggers. |
| 1.06 · Barrier order, duration and worst fall | done | [Race fields](../cases/t01_cases.csv) cover elapsed sessions and days, adverse move from entry, unresolved paths and records already breached at signal. |
| 1.07 · Forward 1, 3, 6 and 12 months, year split | done | [Returns](../cases/t01_cases.csv) at 21, 63, 126 and 252 sessions gross and net, plus [annual legs](../cases/t01_year_legs.csv). Incomplete endpoints stay blank. |
| 1.08 · A driftless and B historical log drift and volatility | done | [Definitions and estimates](../notes/t01_evidence.md). Per-case drift fit ends on the signal close. |
| 1.09 · C same barriers and raw two-distance matches | done | [Case estimates](../cases/t01_cases.csv). Replay exact barriers, also match both observed distances within 2 pp on all dates and ordinary dates. Separate as-of columns. |
| 1.10 · D matching non-pattern corrections | done | [Control ledger](../cases/t01_correction_controls.csv). Match within 2 pp above the trough. The 1954 start has no match, shown with bounds. Distinct cycle counts and equal-cycle comparison included. |
| 1.11 · Expected wins and chance of ≥8 of 9 | done | [Poisson-binomial tails](../cases/t01_tests.csv). Matched coverage, support bounds and 21-session moving-block resampling, no artificial ninth observation. |
| 1.12 · S&P 1928–49 | done | [Signal-year strata](../cases/t01_specs.csv). No closing trigger in that period. The 1929 cycle carries to July 1954. Early intraday data unavailable as flagged in 1.03. |
| 1.13 · Nasdaq Composite, Dow, DAX, Nikkei, FTSE 100, KOSPI and Hang Seng | done | [Coverage](../cases/t01_coverage.csv) gives unequal history and missing sessions. Each uses its own observed record. [Extended Dow closes](../cases/dow_history.csv) from Dec 1927, high/low from Jan 1992. [Clusters](../cases/t01_clusters.csv) keep first signal within 63 US sessions. |
| 1.14 · Neighbouring 8%, 12%, 15% falls and 38%, 62% bounces | done | [Specifications](../cases/t01_specs.csv) and [tails](../cases/t01_tests.csv) cover all single-threshold moves and multiplicity. |
| 1.15 · Before/after 2010, 50/200, prior week/month, VIX, Fed | done | [Race splits](../cases/t01_splits.csv) and [holding periods](../cases/t01_forward.csv) include n, comparators and unknown states. |
| 1.16 · Current distances, odds, 22–30 December checks and Q1 clock | done | [30 Dec](../cases/t01_today.csv), [common close audit](../cases/common_close_audit.csv) and [prospective dates](../cases/t01_prospective.csv). High/low state still awaits an undercut. [Q1 distance replay and open paths](../notes/q1_barriers.md). |
| 1.17 · Grade, 2–63-session relevance and chart | done | [Evidence](../notes/t01_evidence.md) and [chart](../charts/t01_race.png). Grade D, thin history, no case for a fresh long from the pattern. |
| 1.18 · Monitoring and market context, supplementary | done | [Identical starts](../cases/q1_monitoring_counts.csv), [forward marks](../cases/q1_forward_marks.csv) and [flat-volatility sensitivity](../notes/q1_barriers.md). Price proxy only. No change to the frozen historical tests. |
