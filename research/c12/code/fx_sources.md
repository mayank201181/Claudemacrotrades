# FX construction and reconciliation

**Information cutoff 17 Dec 2026 11:42:03 UTC. Last common mark 16 Dec at 17:00 America/New_York.** The [input manifest](fx_sources.csv) gives feed URLs, original UTC retrieval times and SHA-256. [Selected series](fx_series.csv) pins normalized closes separately from changing file metadata. The [early archive](early_sources.md) extends the D03 record and tests the labels. [Release prices](releases_sources.md) use a separate native clock where indicated.

## Market closes

- **D03 convention.** Use the pinned OANDA-labelled daily bars in the [D03 code](https://github.com/mayank201181/Claudemacrotrades/blob/fec9c1401242a424afb595fbbfead5579ceaf48c/research/d03/code/t1_hikes.py), from 7 May 2002 for GBP, EUR, JPY and AUD, 8 May for CAD and 24 Sep for NZD. Check each open falls at 17:00 New York. Assign close to the following local calendar date, filtering to weekdays. Use USD per home throughout, including reciprocals of USD/JPY and USD/CAD. A negative JPY return means yen weakness. For a GBP/EUR return divide GBP/USD by EUR/USD at both endpoints.
- **Tail.** Use Yahoo hourly bars starting precisely at 16:00 NY to reach the 17:00 cut from 2 through 16 Dec 2026. All six have all eleven weekdays. Across the seven or eight [overlapping closes](fx_overlap.csv) per pair through 10 or 11 Dec the maximum absolute gap from the labelled daily close is 3.90 bp, calculated as 10,000 × |daily / hourly − 1| before inversion. Intrabar staleness remains possible. The feeds need not quote the same side.
- **US.** D03 uses Yahoo DX-Y.NYB daily close. Date by New York weekday. Retain that proxy and use the same date convention for the five-observation USD control, with a separate 1998–99 warm-up verified on the 2000 overlap. A daily index print has no certified 17:00 clock. The duplicate DXY weekly field is excluded for Fed fits and distances. No DXY price is carried into a missing day 0.
- **Earlier marks.** Use the last available minute in the hour ending 17:00 NY in [verified early histories](early_coverage.csv), only on dates missing from the D03 feeds. Among 1,816 decisions, 179 start on these marks, 173 on the early daily proxy, 1,246 on later broker days, three on December hourly prices and 215 on DXY. The 5-observation run-up spans at most ten calendar days in this panel. In the order pre / D0 / +1 / +5, 2 / 2 / 5 / 5 decision endpoints have a recorded minute lag over five minutes. The `fx_*early_note` fields carry those lags. Fed H.10 noon is a control only for policy events.
- **Window.** Start at the last close strictly before the release. Day 0 must be observed on the first subsequent NY weekday cut, skipping a coincident close. Count +1 and +5 in subsequent observed sessions. Always take 100 × (endpoint / start − 1) in percent. See [definitions](../definitions.md) for elapsed limits. The six additional C03 markets take their own native fix, with the same simple return transform. For these rows `ny_day0` is only a NY reference date. The actual endpoints are in `fx_*_date` and `c03_*_utc`.

## What the clock can change

The [hour-by-hour comparisons](early_overlap.csv) put the 2002–04 winter daily quotes closer to 16:00 NY in every pair-year. Preserve those observations as D03 proxies. For a sensitivity check use the **same** pre date and five-observation start date, then the **same** D0, +1 and +5 dates, but replace both marks with independent last-minute prices in the hour ending 17:00 NY. This changes provider as well as clock. No alternative mark enters the main results.

| On 173 decisions with an early D03 daily pre mark | Run-up positive | D0 down | +1 down | +5 down |
|---|---:|---:|---:|---:|
| Classifications changed | 3/173 | 2/173 | 4/173 | 1/173 |
| Of which in original D03 ≥70% screen | 0/14 | 0/14 | 0/14 | 0/14 |

[Paired labels and returns](clock_audit.csv) · [Recalculation](clock_audit.py). The alternate records include a small number of last-minute gaps. The session label alone cannot establish tradability at the boundary.

## D03 reconciliation

Use the [original ledger](https://github.com/mayank201181/Claudemacrotrades/blob/fec9c1401242a424afb595fbbfead5579ceaf48c/research/d03/code/t1_events.csv) at `fec9c1401242a424afb595fbbfead5579ceaf48c`, SHA-256 `17a13bd176c88554d9defb1555cfd2f017d02a87247c54bb23970a3c169a2881`. Match bank and local announcement date. The [audit](d03_audit.csv) retains all 230 rows, including three Canadian hikes before fixed announcements. All 227 scheduled hikes match date and size.

- D03 selected 173. Its own 17:00 convention produced 163 returns from the last pre-decision mark through D0 and one and five subsequent observed sessions. Each of the 489 values matches C12 within 0.000000005 percentage point. Original OANDA history is too short for the week before the 8 May 2002 RBA announcement. Thus 162 enter the original week split. Reconstructed FX adds the ten early missing windows and this one prior week.
- On 19 RBNZ hikes including 11 original passes, the original local pricing date was later than C12’s strict prior NY date. Retain `d03_*` values only for replication. Neither regressions nor nearest cases use those fields. When C12 reprices all hikes, 173 again qualify but only 158 names coincide. The UK change adds 10 Jun and 5 Aug 2004 and drops 5 Jul 2007 because older OIS replaces a bank liability proxy. See [pricing limitations](rates_sources.md).
- **UK +1.** Classify by five observed GBP/USD closes through the last pre-decision 17:00 NY close. From that close through one observed session after D0, the 15 D03 one-month OIS hikes give 6/6 vs 6/9 GBP/USD declines, up vs down week. D03 all proxies give 9/10 vs 6/11. Add 10 Feb 2000 using the expanded FX series and retain D03 prices to get 10/11 vs 6/11. Repricing with C12 gives 9/11 vs 7/12. None gives 10/11 vs 5/9. The [comparison tables](../tables.md#hikes-and-surprises) keep the denominators separate.
- **Releases.** The common C12 +1 window is missing for nine US Good Friday prints, two Japanese CPI entries on 25 Dec 2015, and Indian CPI on 14 Dec 2026. The last source has no subsequent native fixing. Another four rows lack +5 by the cut. Comparing the last strictly pre-release mark through one observed session after the first later mark, switching between C03’s native and C12’s seven-market clocks changes down vs non-down on 279/2,725 common indicators, 203/1,924 distinct country-times. Same-clock indicators can share a move. See [series counts](../releases.md#reaction-clock-check).

## Sources wanted

A documented session clock for the earliest OANDA single prices and the ICE dollar index sampled exactly at 17:00 NY would sharpen the comparison. The [early-source log](early_sources.md#sources-wanted) lists unavailable archives. For the 10/11 vs 5/9 claim, a dated list of the 20 meetings and the original week and pricing rules would identify the exact selection difference.
