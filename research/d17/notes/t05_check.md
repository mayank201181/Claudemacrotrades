# Topic 5 coverage

| Item | Status | Evidence or limit |
|---|---|---|
| 5.01 · S&P ≥10% below its 12-month high, VIX within ten sessions | done | [Decision clock](../notes/t05_design.md) and [17 correction cycles](../cases/t05_cycles.csv). Strictly lower closes renew the clock. [All candidate dates](../cases/t05_candidates.csv) include subsequent lows. No future bottom used. |
| 5.02 · VIX below 17 and below one-year median | done | [Both first triggers](../cases/t05_cases.csv) and two later repeat signals. [Literal 12 months](../cases/t05_calendar_check.csv) agrees with all nine primary trigger dates. Day-zero, initial level and repeat checks in [alternatives](../cases/t05_alternatives.csv). |
| 5.03 · S&P and VIX at 5, 10, 21 and 63 sessions | done | [Every window](../cases/t05_windows.csv) and [all three bases](../cases/t05_summary.csv). S&P enters next open. VIX change and realised start at the decision close. Pending forward marks stay blank. |
| 5.04 · Realised vs VIX paid | partial | [Volatility and variance gaps](../cases/t05_summary.csv) at each horizon, plus 30 calendar days and the following close. VIX is an implied benchmark. Executable option or variance prices were unavailable. |
| 5.05 · VIX3M/VIX, VVIX, HY, USDJPY and AUDJPY | done | [Cases](../cases/t05_cases.csv), [latest marks](../cases/t05_monitor.csv) and [layer comparisons](../cases/t05_layers.csv). HY lags two NYSE sessions. Unverified historical release times and incomplete early series limit confirmation. |
| 5.06 · S&P, DXY and 10-year vs SMA50, 2s10s and Fed | done | [Each indicator and both majorities](../cases/t05_layers.csv) with complete coverage required for a vote. Treasury data lag one scheduled session to avoid uncertain same-day publication. |
| 5.07 · Standard splits and before/after 2010 | done | [Trend, 5 and 21 sessions, current and prior VIX, Fed and n](../cases/t05_splits.csv). All main panel and layer files also split by era. No sub-17 event before 2010. |
| 5.08 · Year-end split, prospective dates, current marks | done | [December legs](../cases/t05_legs.csv), [leg comparisons](../cases/t05_turns.csv), [as of 30 December](../cases/t05_live.csv) and [scheduled horizons](../cases/t05_windows.csv). |
| 5.09 · Source dating, missing closes and FX | done | [Input dates](../notes/scan_inputs.md), [22–30 December grid](../cases/scan_close_audit.csv) and [policy coverage](../cases/common_close_audit.csv). HY ends 29 December. FX uses NY17. |
| 5.10 · Thin cases, chance, chart, evidence and checks | done | [Study](../notes/t05_evidence.md), [chart](../charts/t05_volatility.png), [within-cycle odds](../cases/t05_within_cycle.csv), [independent verifier](../code/t05_verify.py). All episode results are THIN. |
