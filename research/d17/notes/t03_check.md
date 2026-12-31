# Topic 3 coverage

| Item | Status | Evidence or limit |
|---|---|---|
| 3.01 · FINRA debits / M2 and unit check | done | [359 months](../cases/t03_inputs.csv), Jan 1997–Nov 2026. USD millions / (1,000 × USD billions), multiplied by 100 for percent. |
| 3.02 · NYSE before 1997 | partial | [Fed Table 1.36](../cases/t03_legacy.csv) includes 1993–95 year-ends and Jan–Sep 1996. NYSE [below FINRA in all 69 overlapping months](../cases/credit_overlap.csv), Feb 2003–Oct 2008. No continuous 12-month early panel or valid splice. [Interpolated series rejected](../cases/credit_interpolation_check.csv). |
| 3.03 · 2000, 2007 and current peak dates, latest value and direction | done | [Retrospective peaks and current observation](../notes/t03_method.md#levels-and-the-two-peaks). Two earlier peaks are two cases. |
| 3.04 · Publication lag and timeliness | partial | [335 dated H.6 releases](../cases/t03_inputs.csv) and 12 M2 observations per release. FINRA history lacks original timestamps. Next month-end and guarded 21-day tests. [Six publication bounds](../cases/credit_release_bounds.csv) put H.6 last. |
| 3.05 · S&P explanatory power in levels and 12-month moves | done | [OLS with intercept](../cases/t03_regressions.csv) for the full revised sample and the archive, with both eras. |
| 3.06 · First ratio falls of 5%, 10%, 15% from the 12-month high | done | [Monthly state](../cases/t03_monthly.csv) and [dated events](../cases/t03_cases.csv), rearm on exit only. |
| 3.07 · S&P-only controls and incremental information | done | Monthly price crossing at the same lag and at entry, [index-state comparisons](../cases/t03_incremental.csv) and [matched estimates](../cases/t03_tests.csv). |
| 3.08 · Debt growth minus index growth | done | YoY percentage-point spread and first zero down-crossings in the monthly and case files. |
| 3.09 · Top 5% known then | partial | Prior-only 95th percentile after 24 observations, all [months and runs](../cases/t03_monthly.csv). Real-time M2 inputs from 1999. Historical FINRA revisions unverified. |
| 3.10 · Every 1/3/6/12-month return and worst fall | done | [Each dated opportunity](../cases/t03_windows.csv) and [each case](../cases/t03_cases.csv), 21/63/126/252 sessions. Worst fall from entry and running drawdown. Incomplete observations flagged. |
| 3.11 · Year-turn attribution | done | [Every leg](../cases/t03_legs.csv) at the last December close and [conditional and ordinary means](../cases/t03_turn_summary.csv) by part. |
| 3.12 · Regimes, eras and comparable base rates | done | [Split n and ordinary n](../cases/t03_splits.csv) for 50/200, prior 5 and 21 sessions, VIX, Fed and pre-2010 vs later. |
| 3.13 · Chance, threshold neighbours, costs and multiple testing | done | [168 rule, clock and horizon combinations](../cases/t03_tests.csv), six tests each. Block shuffles and circular shifts, Bonferroni, 5 bp per round trip. [Influence](../cases/t03_influence.csv) is descriptive. |
| 3.14 · Late December daily blanks and monthly update dates | done | [22–30 Dec audit](../cases/t03_audit.csv) and [shared series](../cases/common_close_audit.csv). S&P and VIX through 30 Dec. Both monthly inputs end in November. |
| 3.15 · Grade, practical use, chart and sources wanted | done | [D for the sell signal](../notes/t03_method.md), [chart](../charts/t03_margin.png) and [source limits](../notes/t03_method.md#sources-wanted). |
| 3.16 · Latest trade date and guarded-clock sensitivity | done | [12 snapshots](../cases/credit_snapshots.csv), [independent November balance](../cases/credit_latest_check.csv), [22 Dec clock](../cases/credit_live_clock.csv) and [all exclusions](../cases/t03_fast_influence.csv). Earlier FINRA stamps remain uncertain. |
