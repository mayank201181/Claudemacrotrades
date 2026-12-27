# Three rules to take to confirmation

These are specifications for later work. The counts come from the 27 December scan. No confirmatory test has been run. A missing required observation leaves the case ungraded. Any path crossing 31 December must show the two legs at the last December close.

## 1. Brent gap retention after a weekend attack report

**What survived the first check.** When the reported Monday-session open was at least 1% above Friday’s close, Brent retained half the gap or more on Tuesday in **9/10** report weekends versus **26/55** all such weekends. THIN. Before 2026 the count was 4/4 versus 18/41. In 2026 it was 5/6 versus 8/14. The first hour is a separate question. On the hourly feed, a ≥1% gap extended by more than Monday’s giveback in 0/6 by Sunday 19:00 New York versus 1/17 comparable gaps. Delayed opens and different delivery months can change membership. [Dates and clocks](detail/t01_tables.md)

- Count one weekend if a dated public wire, maritime authority or operator reports an attack or attempted attack on a tanker, strait traffic, oil pipeline, field or its production equipment strictly after the Friday settlement and before Sunday 18:00 New York. No requirement for subsequent confirmation or lost output. Exclude ambiguous first-publication times and Friday holidays from the primary count.
- Use the nearest NYMEX Brent Last Day contract trading through Tuesday, held fixed. Let F be Friday settlement, O the first positive-volume trade in the Sunday reopening hour, T Tuesday settlement. Require a Monday settlement and no contract switch. The scan used front series and daily opens. The test needs named contracts and actual first trades.
- Admit only O/F − 1 ≥ 0.01. Score one if T − F ≥ 0.5 × (O − F). Compare with every qualifying opening gap under the same hours and contract rule. Report the difference in proportions. A non-positive difference fails the proposed relation.
- Keep a separate count per incident cluster, using the first weekend of any sequence of consecutive qualifying report weekends. This diagnoses dependence without changing the primary score.

## 2. CSI 300 giveback after capacity statements without targets

**Timing is the unresolved variable.** With the main publication convention, **22/31** positive D0 responses surrendered half the gain by +2 versus **577/1,491** all CSI up days. Reassigning recap and date-only records gave 13/26 versus the same base. The expanded ledger gave 24/38. Evening CCTV recaps account for 25 of the 31 main up days. For those recaps alone, the count dropped from 18/25 to 10/22 on their calendar dates, against the same base. [Clock comparison](data/t02_clock_check.csv) · [Cases and timing](detail/t02_notes.md)

- Include the first independently time-stamped public central or provincial government statement explicitly opposing overcapacity in the covered industries. Require no quantity, binding requirement, enforcement action, production ban, shutdown or power rationing in that statement or in any release assigned to the same session. Exclude unverified recaps and day-only records. Collapse by CSI session.
- D0 is the first Shanghai close strictly after publication. At or after 15:00 Beijing, roll to the next local session. P is the previous CSI 300 cash close, C0 the D0 close and C2 the close two Shanghai sessions later. Require C0 > P, a valid intervening C1, and all endpoints.
- Score one when C2 − P ≤ 0.5 × (C0 − P). Compare with all positive CSI close-to-close days using identical data requirements from 2015. The relation fails if the first-publication count does not exceed that base. Keep quota days separate throughout.

## 3. December equity ranks when DXY is above its 50-day mean

**The calendar claim is demanding.** Over 20 local sessions from the last December close, the winning third trailed in **9/10** DXY-high turns versus **13/25** January turns overall and **63/146** DXY-high month-ends. THIN. The corresponding July count was 9/14 versus 12/27 all Julys. Every complete DXY-high January basket had at least one February endpoint. [Membership and missing years](detail/t05_extra.md)

- Freeze the [20 local equity indices](data/t05_current.csv). Use the local-currency benchmark closes as published, with no FX translation. Measure the change from the prior year’s last close to the last December close. Rank available histories descending, break ties by alphabetical asset name and select floor(n/3) names at each end. Freeze the selection before measuring returns.
- Require the last December DXY close strictly above its simple trailing 50-close mean, including that close. A missing item inside the mean invalidates the filter. Require complete price paths on every selected leg, without re-ranking around censoring.
- Score one if the equal-weight return of the top third minus that of the bottom third at each index’s 20th subsequent local close is strictly negative. A February endpoint remains session 20. Separately show session 5 and the earlier of session 20 or the last January close. Neither replaces the primary endpoint.
- Repeat at June-end on trailing 12-month ranks and at every month-end with the same dollar condition. The January-specific claim fails if its reversal frequency does not exceed both control frequencies. Recompute December 2026 membership only at the final marks.
