# Topic 4 coverage

| Item | Status | Evidence or limit |
|---|---|---|
| 4.01 · Frozen definition and D16 reproduction | done | [Protocol](../rules_frozen.md) and [row checks](../cases/t04_replay.csv). Repriced every D16 10y and 30y month including holes. The 56/125 pool contains January. Other starts widened 55/114. |
| 4.02 · Dated events, comparison starts and both year legs | done | [January](../cases/t04_jan10.csv), [all month starts](../cases/t04_cases.csv) and [alternate histories](../cases/t04_alternate_cases.csv). First leg to the December close is zero sessions. Preceding month and final five are separate. |
| 4.03 · Signal timing and payroll calendar | partial | [Clock](../notes/t04_evidence.md#clock-and-reproduction) and [delayed entries](../cases/t04_tests.csv). D16 uses actual release dates. Complete vintage schedules and synchronous swap fixing times are unavailable. Yield-only and unfiltered checks avoid that future payroll condition. |
| 4.04 · Matched controls, chance and variant count | done | [Exact tests](../cases/t04_tests.csv) and [event-year strata](../cases/t04_years.csv). Non-widening and strict narrowing under two shuffles over 54 specifications, 216 tails. [Prior search](../cases/t04_prior_search.csv) counted separately. |
| 4.05 · Pre/post-2010 and standard splits | done | [State counts](../cases/t04_splits.csv) by signal year, moving averages, week, month, VIX, Fed and source with comparison n and explicit unknowns. |
| 4.06 · Neighbours, outliers and stability | done | [S4/S5/S6, yield threshold and average lengths](../cases/t04_tests.csv), [trimming, remove best/worst and leave one year out](../cases/t04_outliers.csv). |
| 4.07 · LIBOR to SOFR | done | [Same-date overlap](../cases/t04_benchmarks.csv), [source disagreement](../cases/t04_overlap.csv) and separate histories. Only one of the 11 D16 events used SOFR. |
| 4.08 · December reversal | done | [Preceding moves](../cases/t04_matched_cases.csv) and [matched results](../cases/t04_matched.csv) for last five and full prior month, same data source and sign. |
| 4.09 · Issuance during the week | partial | [Dated registered tranches](../cases/t04_deal_cases.csv), [first five sessions](../cases/t04_deal_windows.csv) and [headline dates](../cases/t04_issuance.csv). Only two January deal samples, neither meets D16. No continuous syndicate totals or swapped fractions. |
| 4.10 · Transfer to 30y | done | [30y tests](../cases/t04_tests.csv) at S4/S5/S6 and S5 sensitivity excluding Treasury extrapolations. |
| 4.11 · Transfer to 5y | partial | [LIBOR and separate full-day tape checks](../cases/t04_tests.csv). [Workbook audit](../cases/t04_5y_quality.csv) rejects a suspect SOFR column. No comparable 5y SOFR closes for the gated years. |
| 4.12 · Bid-offer and break-even | partial | [Round-trip scenarios](../cases/t04_costs.csv) at 0, 0.25, 0.50 and 1 bp for each test, with controls. Gross narrower P&L gives break-even friction. No firm executable two-leg history. |
| 4.13 · 22–30 Dec, series endpoints and upcoming window | done | [Audit](../cases/t04_audit.csv) and [30 Dec trigger math](../cases/t04_today.csv). [30 Dec futures release](../notes/positioning.md) verified. No usable latest swap level. The 31 Dec entry and 8 Jan exit remain pending. |
| 4.14 · Trading conclusion, grade and chart | done | [Evidence](../notes/t04_evidence.md), [entry comparison](../charts/t04_entry.png) and [verification](../code/t04_verify.py). D, no independent January replication and no multiweek case from this five-day pattern. |
