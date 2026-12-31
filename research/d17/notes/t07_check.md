# Topic 7 coverage

| Item | Status | Reason and evidence |
|---|---|---|
| 7.01 · Aluminium and copper, 1995–2026 | partial | [Individual CNY contracts](../cases/t07_coverage.csv) include 1995, with gaps and an archive cutoff of 28 Aug 2026. Separate [main contracts](../cases/t07_overlap.csv) cover 5 Jan 2016–30 Dec 2026. No splice. |
| 7.02 · Nickel, zinc and iron ore, 1995–2026 | partial | [CNY individual contracts](../cases/t07_coverage.csv) begin in 2015, 2007 and 2013 respectively. USD nickel ETC from 2008 and USD iron ore futures from 2010 add history. Earlier daily observations unavailable. |
| 7.03 · Six- and 12-month closing lows on 15–31 Dec vs other months | done | [All dates](../cases/t07_events.csv), [first monthly, repeated, 22nd onward, 126/252-session and whole-control-month checks](../cases/t07_splits.csv). Current December ends at the 30 Dec cutoff. |
| 7.04 · Breadth and current state | done | [Daily December signals](../cases/t07_december.csv), [five-name breadth](../cases/t07_breadth.csv) and [30 Dec versus year-to-date and trailing lows](../cases/t07_current.csv). |
| 7.05 · Forward 5, 21 and 42 sessions | done | [All close and next-open paths](../cases/t07_paths.csv) linked to events by path_id. Unknown, censored and unavailable paths retained. |
| 7.06 · Lunar New Year | done | [Calendar](../cases/t07_lunar.csv), last pre-holiday close and [same-metal, same-duration controls](../cases/t07_duration_controls.csv). [Q1 dates](../cases/t07_schedule.csv) are provisional. |
| 7.07 · Split every 31 Dec crossing | done | [Each actual year cut and two legs](../cases/t07_paths.csv). Also split at each entry month-end for the Jan–Nov comparison. [By December episode](../cases/t07_matched.csv). |
| 7.08 · AUDUSD and USDCLP | partial | [Dated entries and exits](../cases/t07_paths.csv). AUD uses H.10 NY noon for pre-1999 signals and NY 17:00 thereafter. USDCLP uses a lagged BIS fixing proxy for older events and a separately dated NY 13:00 hourly mark for 2026 signals. Neither uses Yahoo daily FX date labels. |
| 7.09 · Chinese equities | done | [Shanghai Composite](../cases/t07_shanghai.csv) from 1995, next open after the metal close. Five dated gaps filled and two 2019 blanks retained. All six 12-month historical +21 cases observed. |
| 7.10 · Official manufacturing PMI above and below 50 | partial | [Public dated calendar](../cases/t07_pmi.csv) from Jan 2007, six recent NBS values cross-checked. Exact 50 and unknown separate. The [December release](../notes/pmi.md) was pending at the 30 Dec snapshot and cannot enter earlier signals. |
| 7.11 · Comparable rates, trend, week, month, VIX, Fed and 2010 split | done | [Per-split counts and controls](../cases/t07_splits.csv) and [same-metal controls](../cases/t07_matched.csv), including zero matches. |
| 7.12 · THIN dates and chance | done | [AUD seasonality test](../cases/t07_aud_chance.csv), [All December episodes](../cases/t07_matched.csv), [metal and within-year shuffles](../cases/t07_chance.csv). Exploratory scan with correlated assets and horizons. |
| 7.13 · Data checks, public sources and decision clock | done | [22–30 Dec audit](../cases/t07_audit.csv), [source dates and hashes](../cases/t07_sources.csv), [clocks and sources wanted](../notes/t07_evidence.md#sources-wanted). No return crosses an unresolved blank. |
| 7.14 · Chart and comparison without a trading recommendation | done | [Six observations, exact windows, both year-end legs and bases](../charts/t07_turn.png). |
| 7.15 · Survey refresh before year-end | done | [Release and month-end states](../notes/pmi.md), [case-by-case timing](../cases/pmi_turn_cases.csv) and [remaining +21 legs](../cases/pmi_turn_summary.csv). Only one of six historical December observations had a newer release by the cut. |
