# Topic 8 coverage

| Item | Status | Evidence or limit |
|---|---|---|
| 8.01 · S&P 1950–2026 December drawdown and recovery | done | [All 77 Decembers](../cases/t08_calendar.csv). Running high including November close, ≥5% fall and a final close above the trough. Eleven complete events. The 2026 observation remains provisional. |
| 8.02 · January first two weeks and year split | done | [Every case](../cases/t08_events.csv) and [all years](../cases/t08_paths.csv) include separate November-end to year-end and January legs. Sessions 1–5, 1–10, 6–10 and literal through 14 January. |
| 8.03 · S&P market outcome | done | [Comparisons](../cases/t08_tests.csv). January 1951–2026 covers all 76 outcomes for each clock. |
| 8.04 · Small vs large | done | French SMB for all 76 January windows and separate shorter Russell 2000 − 1000 and S&P 600 − 500 [checks](../cases/t08_tests.csv). |
| 8.05 · Calendar-year losers vs winners | partial | [Annual sorts](../cases/t08_baskets.csv). Dated S&P membership from 1996, six THIN events. Missing securities and ticker reuse bias coverage. The separate daily inverse momentum factor spans all 76 year-ends and skips the latest month. |
| 8.06 · Equal vs cap weight | partial | [Index and ETF pairs](../cases/t08_paths.csv). Equal-weight index from December 2006, December 2018 incomplete. RSP − SPY from May 2003 includes all three recent events. |
| 8.07 · VIX | partial | [Volatility-point changes](../cases/t08_events.csv) from 1990 with six measurable January events. The prior available session supplies the VIX regime. |
| 8.08 · Funds catching up vs deferred tax selling | done | [Story unknown](../notes/t08_evidence.md). Relative gains do not establish either flow or tax motive. |
| 8.09 · Clocks, no look-ahead and current state | done | [Design](../notes/t08_design.md) and [scheduled dates](../cases/t08_prospective.csv). Idealized decision close. No 2026 year-end sort or score. |
| 8.10 · Standard splits and eras | done | [Counts and matched bases](../cases/t08_splits.csv) for trend, prior 5/21 sessions, lagged VIX, Fed and pre/post-2010, including unknown states. |
| 8.11 · Bases, THIN flags and chance | done | [180 comparisons](../cases/t08_tests.csv) with exact two-sided count probabilities and Bonferroni across five rules, nine outcomes and four windows. |
| 8.12 · Dated sources and blank checks | done | [Receipts](../cases/t08_sources.csv), [22–30 Dec](../cases/t08_audit.csv), [stocks](../cases/t08_stock_sources.csv) and [rates](../cases/common_close_audit.csv). French series end April 2026. Incomplete windows stay unknown. |
| 8.13 · Chart, reproducibility and gaps | done | [Chart](../charts/t08_reversal.png), [verification](../code/t08_verify.py) and [Sources wanted](../notes/t08_evidence.md#sources-wanted). Descriptive scan. |
