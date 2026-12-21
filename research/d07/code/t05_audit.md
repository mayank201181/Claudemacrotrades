# 05 · Oil, export attacks and the EIA calendar

[Scan](../stands_out.md) · [Rebuild](t05.py) · [Data checks](t05_inputs.py) · [Receipts](t05_sources.csv) · [Complete C12 splits](t05_states.md)

## Mark the delivery month first

[Market inputs](market_sources.csv) · [Named contract checks](t05_sources.csv) · [CFTC calendar and positions](t04_reports.csv)

From 3 through 18 December 2026 each generic daily close matched the first named contract in all 12 observations. Prices are USD/bbl on 18 December. The five-session change is 11–18 December, same delivery on both dates. A mechanical switch compares Friday’s next delivery with Friday’s nearby price assuming no market move. It makes no prediction about roll timing.

| Asset | Nearby | 18 Dec | 5 days | Next | 18 Dec | 5 days | Flat switch |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| WTI | CLF27.NYM | 81.25 | +5.25% | CLG27.NYM | 80.69 | +5.41% | −0.69% |
| Brent | BZG27.NYM | 90.02 | +6.19% | BZH27.NYM | 87.80 | +5.73% | −2.47% |

The WTI February–March spread moved from **+0.68** on 11 December to **+0.53** on 15 December. It was **+0.53** at the 16 December close despite the draw and **+0.78** by 18 December. The 18 December March leg was **79.91** (CLH27.NYM). All are USD/bbl from the same daily close series.

At the Friday oil close, WTI managed money net was **-7,675** contracts at the **5.41** percentile. That uses the 14 Dec snapshot released on 16 Dec. After the oil mark, the 16 Dec report posted on 18 Dec put net at **-645** and rank at **6.05**. Both ranks use 157 observations. The latest net is close to flat even though the three-year rank is low. The WTI contract is NYMEX 067651. The separate Brent managed-money control is NYMEX 06765T. Both control series use the conservative prior-day publication gate described in the [shared conventions](README.md).

## EIA releases around Christmas

[Issue dates and endpoints](t05_calendar.csv) · [Other December sessions](t05_calendar_controls.csv) · [EIA archive](https://www.eia.gov/petroleum/supply/weekly/archive/) · [Release schedule](https://www.eia.gov/petroleum/supply/weekly/schedule.php)

**23 and 30 December 2026** follow the normal Wednesday schedule at **10:30 New York / 23:30 Singapore**. The [16 December update](https://www.eia.gov/dnav/pet/hist/RCLC1d.htm) listed 23 December next. EIA posted no December exceptions as of the scan. A late federal closure notice could alter those times.

**The latest draw coincided with Gulf headlines.** [EIA on 16 December](https://www.eia.gov/petroleum/supply/weekly/archive/2026/2026_12_16/wpsr_2026_12_16.php) reported a 2.074 million barrel weekly commercial draw to 422.481 million for 11 December. That leaves stocks 1.2% below the 427.724 million mean for the Friday nearest 11 December in 2021–25 (n=5). WTI gained 2.97% from the 15 to 16 December close. The [Capital Futures calendar archive](t05_sources.csv) at 14:53 New York on 18 December showed a +0.453 million forecast for the 16 December issue and a blank forecast for 23 December. That is a retrospective comparison.

I matched the 18–31 December calendar window to all 30 issues in 2011–25 and verified each date in its archived edition. 11/30 were outside Wednesday, including Monday 29 December 2025 before the Wednesday 31 December issue. **D0** runs from the preceding observed close to the release-day close, including the overnight move. **Next** runs from that close to the next session. Both show medians and sample sizes. The two prior-week splits use each instrument’s own five-session change through entry. The WTI percentile uses the public managed-money report at entry. The final three control rows use the preceding close to the named day’s close.

| 2011–25 | WTI D0 (n) | Up | WTI Next (n) | Brent D0 (n) | Up | Brent Next (n) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All releases | +0.74% (30) | 21/30 | +0.24% (30) | +0.36% (30) | 20/30 | +0.14% (30) |
| 18–24 Dec | +1.29% (14) | 12/14 | +0.47% (14) | +1.05% (14) | 11/14 | +0.17% (14) |
| 25–31 Dec | +0.18% (16) | 9/16 | +0.06% (16) | +0.13% (16) | 9/16 | +0.05% (16) |
| 18–24 · prior five up | +1.08% (8) | 6/8 | +0.01% (8) | +0.43% (8) | 6/8 | +0.19% (8) |
| 18–24 · prior five down | +1.78% (6) | 6/6 | +0.87% (6) | +1.99% (6) | 5/6 | +0.17% (6) |
| 25–31 · prior five up | +0.18% (12) | 7/12 | +0.09% (12) | +0.27% (12) | 7/12 | +0.05% (12) |
| 25–31 · prior five down | +0.25% (4) | 2/4 | 0.00% (4) | −0.45% (4) | 2/4 | +0.07% (4) |
| 18–24 · WTI rank ≤10 | +2.08% (5) | 5/5 | −0.44% (5) | +1.74% (5) | 5/5 | −0.39% (5) |
| 18–24 · WTI rank ≤10 and prior five up | +1.80% (3) | 3/3 | −0.44% (3) | +0.99% (2) | 2/2 | −0.27% (2) |
| 25–31 · WTI rank ≤10 | −0.91% (5) | 2/5 | −0.17% (5) | −1.58% (5) | 2/5 | −0.03% (5) |
| 25–31 · WTI rank ≤10 and prior five up | −3.16% (3) | 1/3 | −0.17% (3) | −1.58% (3) | 1/3 | −0.03% (3) |
| 18–24 · WTI rank >10 | +0.71% (9) | 7/9 | +0.48% (9) | +0.27% (9) | 6/9 | +0.53% (9) |
| 25–31 · WTI rank >10 | +0.29% (11) | 7/11 | +0.25% (11) | +0.35% (11) | 7/11 | +0.11% (11) |
| 18–24 · Wed | +1.29% (14) | 12/14 | +0.47% (14) | +1.05% (14) | 11/14 | +0.17% (14) |
| 25–31 · Wed | −0.91% (5) | 2/5 | +0.25% (5) | −0.98% (5) | 2/5 | +0.11% (5) |
| 25–31 · other weekdays | +0.29% (11) | 7/11 | −0.06% (11) | +0.18% (11) | 7/11 | −0.02% (11) |
| 22–24 · last three calendar days | +2.32% (4) | 3/4 | +0.82% (4) | +2.00% (4) | 3/4 | +0.80% (4) |
| Commercial draw | +0.80% (22) | 17/22 | +0.36% (22) | +0.39% (22) | 17/22 | +0.17% (22) |
| Commercial build | −0.12% (8) | 4/8 | −0.16% (8) | −0.67% (8) | 3/8 | −0.03% (8) |
| Gulf Coast draw | +0.80% (22) | 18/22 | +0.47% (22) | +0.39% (22) | 17/22 | +0.23% (22) |
| Gulf Coast build | −0.62% (8) | 3/8 | −0.27% (8) | −0.56% (8) | 3/8 | −0.20% (8) |
| 1–17 Dec WPSR | −0.78% (35) | 15/35 | — | −0.66% (35) | 14/35 | — |
| 18–24 Dec other | +0.34% (60) | 38/60 | — | +0.23% (61) | 36/61 | — |
| 25–31 Dec other | +0.18% (45) | 23/45 | — | +0.07% (45) | 24/45 | — |

Only 3 pre-Christmas releases paired a rising WTI price with a bottom-decile net. The weekly price condition needs rechecking at the 22 December close.

### Inventory and liquidity

The original [table 4 issue files](t05_sources.csv) showed weekly commercial crude draws excluding the SPR on **11/14** releases on 18–24 December and **11/16** on 25–31 December. Gulf Coast draws were **11/14** and **11/16**. Draw and build rows label the issue dates retrospectively. The separate forecast table adjusts for the archived estimate. [EIA’s 28 December 2023 discrepancy notice](https://www.eia.gov/petroleum/supply/weekly/archive/2023/2023_12_28/wpsr_2023_12_28.php) explains the prior-week revision. I retained the published difference, which uses a revised base.

**Why draws are plausible.** The [EIA explanation dated 19 February 2013](https://www.eia.gov/todayinenergy/detail.php?id=10031) describes incentives to cut taxable crude stocks ahead of 31 December in parts of Texas and Louisiana. A seasonal draw can accompany routine inventory management. That mechanism alone cannot explain the stronger first week. The median CL=F release-day volume was **0.71×** the prior 20-session median across 30 observations, with 28 below it. Prompt rolls change that measure too. The volume series covers one vendor contract at a time.

### How much did the inventory forecast matter?

I paired [archived calendar forecasts](t05_sources.csv) with the EIA change in millions of barrels. Lower means less stock accumulation or a deeper draw than forecast. Forecast vintages and poll composition are unverified. This split uses the realized print and cannot select trades at the prior close. The XAUUSD Calendar Agent archive covers 2011–25 for crude and gasoline and 2013–25 for distillates. In all three series the EIA difference and the calendar’s reported actual put the surprise on the same side, including on 28 December 2023.

**Timing check.** Subtracting 13 hours from the archive’s December clocks matches every EIA issue date and gives 10:30 NY on all 19 Wednesday releases. The inferred time on 29 December 2025 is 17:00 NY. I keep all issue dates in the calendar tables and chart. For the forecast comparison only, I use the last close before the inferred release through the first following close. That replaces 26→29 December 2025 with 29→30 December for one report. WTI goes from +2.36% to −0.22% and Brent from +2.14% to −0.03%. Across 25–31 December 2011–25, this leaves WTI up 8/16 with a −0.01% median and Brent up 8/16 with a +0.02% median.

| Stocks | Dec | Vs forecast | WTI (n) | Up | Brent (n) | Up |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Crude | 18–24 | Lower | +1.90% (6) | 6/6 | +1.48% (6) | 5/6 |
| Crude | 18–24 | Higher | +0.89% (8) | 6/8 | +0.43% (8) | 6/8 |
| Crude | 25–31 | Lower | +0.34% (9) | 6/9 | +0.35% (9) | 6/9 |
| Crude | 25–31 | Higher | −0.22% (7) | 2/7 | −0.14% (7) | 2/7 |
| Gasoline | 18–24 | Lower | +1.29% (6) | 6/6 | +1.05% (6) | 4/6 |
| Gasoline | 18–24 | Higher | +1.43% (8) | 6/8 | +0.99% (8) | 7/8 |
| Gasoline | 25–31 | Lower | +0.31% (8) | 5/8 | +0.27% (8) | 5/8 |
| Gasoline | 25–31 | Higher | −0.15% (8) | 3/8 | −0.10% (8) | 3/8 |
| Distillates | 18–24 | Lower | +2.08% (7) | 7/7 | +1.74% (7) | 5/7 |
| Distillates | 18–24 | Higher | +1.06% (5) | 3/5 | +0.59% (5) | 4/5 |
| Distillates | 25–31 | Lower | +0.41% (6) | 4/6 | +0.27% (6) | 4/6 |
| Distillates | 25–31 | Higher | −0.81% (8) | 3/8 | −1.09% (8) | 3/8 |

### WTI price checks

Prior close to issue-day close on exactly the same two dates as the main WTI comparison. EIA first and second monthly histories stop in April 2024, so they cover 2011–23 here. The spot series lacks 24 December 2014, a down day in futures. Futures can switch months and spot and futures can use different daily marks.

| Dec days | Series | D0 (n) | Up | Low | High |
| --- | ---: | ---: | ---: | ---: | ---: |
| 18–24 | WTI nearby | +1.29% (14) | 12/14 | −2.24% | +3.76% |
| 18–24 | EIA Cushing spot | +1.42% (13) | 12/13 | −1.49% | +3.99% |
| 18–24 | EIA 1st future | +1.49% (13) | 11/13 | −2.24% | +3.76% |
| 18–24 | EIA 2nd future | +1.66% (13) | 11/13 | −2.19% | +3.67% |
| 25–31 | WTI nearby | +0.18% (16) | 9/16 | −3.35% | +2.36% |
| 25–31 | EIA Cushing spot | +0.15% (16) | 9/16 | −3.41% | +2.28% |
| 25–31 | EIA 1st future | +0.06% (13) | 7/13 | −3.35% | +1.61% |
| 25–31 | EIA 2nd future | +0.08% (13) | 7/13 | −3.19% | +1.56% |

### What I would price

A small February WTI call spread over 23 December avoids the January contract switch. A proposed limit of one-third of strike width risks the debit for twice that amount in maximum net payoff at expiry, before costs. I have no executable option quote. I would skip it if that price is unavailable and close by the issue-date settlement. A build above expectations alongside a weakening February–March spread would remove the reason to hold even that long. The comparison includes price changes before the release.

### Seven closest releases within each week

Distances use the same C12 state blocks as the [full sample](t05_states.md) but standardize within each week. The reference is the 18 December 2026 close. The two live entry states will change before the respective issues.

| Asset | Dec days | D0 (n) | Up | Next (n) | Release dates in distance order |
| --- | ---: | ---: | ---: | ---: | ---: |
| WTI | 18–24 | +1.80% (7) | 7/7 | +0.87% (7) | 2015-12-23, 2022-12-21, 2024-12-18, 2012-12-19, 2021-12-22, 2013-12-18, 2011-12-21 |
| Brent | 18–24 | +0.92% (7) | 6/7 | +0.17% (7) | 2012-12-19, 2024-12-18, 2011-12-21, 2013-12-18, 2019-12-18, 2022-12-21, 2021-12-22 |
| WTI | 25–31 | −0.08% (7) | 3/7 | +0.55% (7) | 2025-12-29, 2025-12-31, 2022-12-29, 2015-12-30, 2012-12-28, 2011-12-29, 2024-12-27 |
| Brent | 25–31 | +0.18% (7) | 4/7 | −0.03% (7) | 2011-12-29, 2024-12-27, 2025-12-29, 2022-12-29, 2025-12-31, 2013-12-27, 2012-12-28 |

[Each comparison with pre-state and outcome](t05_extra_nearest.csv) · [All within-week and WTI-based splits](t05_extra_splits.csv)

## First responses to reports of export attacks

[Individual reports and exclusions](t05_review.csv) · [Dates and archive keys](t05_evidence.csv) · [Event rows and clocks](t05_events.csv) · [Counts and holding tests](t05_conditioning.csv)

The 49 qualifying reports from January 2019 to 18 December 2026 give **46 unique first affected closes**. I merged reports mapping to the same close and retained repeated strikes on later trading days. There are 8 timed observations and 38 dated without an intraday clock. These are selected public reports. Coverage varies sharply across conflicts.

- The base requires an identified export pipeline, an oil terminal at a port or a tanker at anchor or alongside in an oil loading area. Port-area strikes without an identified oil asset or link to oil loading stay outside. Some tankers could have been awaiting other operations. **Abqaiq and Khurais** form the single exception for upstream production and processing. [EIA, 23 September 2019](https://www.eia.gov/todayinenergy/detail.php?id=41413) dates the strike to 14 September and describes how stocks and alternative fields supported exports.
- Added cases are direct targeting claims citing only the attacking side, plus two maritime warnings subsequently classified as attacks. There are 13 additional distinct dates. The 2024 shipping comparison has 14 reported tanker attacks or attempts along the Red Sea, Aden and adjacent routes, including Houthi reports without exact coordinates. [EIA, 11 October 2024](https://www.eia.gov/todayinenergy/detail.php?id=63446) describes the impact on routing. Port, pipeline, transit and refinery incidents carry different implications for deliverable barrels.
- **+1 / +5 / +20** count the first, fifth and twentieth observed Brent closes after the preceding close. Each cumulative return uses the same pre-report close. One flat first close has no direction. **Sign** means the later close is strictly on the same side of entry as +1. **Whole move** means at least the +1 gain or loss remains in that direction. **Unbroken** requires every close through the horizon to stay strictly on that side. Incomplete horizons are left blank.
- WTI buckets are three-year percentiles of reported net managed-money futures at the prior Brent close. The middle band is above 25 through 75 inclusive. The bottom decile is inside the bottom quartile. Prior five is the five-session Brent move through entry. 5/46 public WTI snapshots were over 10 calendar days old, including 3/6 in the up-week bottom-decile comparison.

| Selection | +1 / +5 / +20 % (n) | +1 up | +5 up | Sign +5 | Sign +20 | Whole move +5 | Whole move +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | +0.58 / +0.32 / −1.86 (46) | 28/46 | 25/46 | 28/45 | 28/45 | 23/45 | 22/45 |
| Prior five up | +0.68 / +3.00 / −1.42 (30) | 19/30 | 19/30 | 17/29 | 21/29 | 15/29 | 17/29 |
| Prior five down | +0.22 / −2.12 / −2.81 (16) | 9/16 | 6/16 | 11/16 | 7/16 | 8/16 | 5/16 |
| Prior five flat | — / — / — (0) | — | — | — | — | — | — |
| WTI ≤10 | +0.81 / +0.73 / −1.61 (10) | 7/10 | 6/10 | 7/10 | 7/10 | 6/10 | 7/10 |
| WTI ≤10 · prior up | +0.58 / +3.43 / +5.10 (6) | 4/6 | 4/6 | 4/6 | 6/6 | 4/6 | 6/6 |
| WTI ≤10 · prior down | +1.56 / −0.16 / −2.81 (4) | 3/4 | 2/4 | 3/4 | 1/4 | 2/4 | 1/4 |
| WTI ≤25 | +0.69 / +0.87 / −1.73 (25) | 16/25 | 15/25 | 17/24 | 16/24 | 15/24 | 13/24 |
| WTI ≤25 · prior up | +1.27 / +6.92 / +3.37 (15) | 11/15 | 12/15 | 11/14 | 12/14 | 11/14 | 9/14 |
| WTI ≤25 · prior down | +0.21 / −2.25 / −3.03 (10) | 5/10 | 3/10 | 6/10 | 4/10 | 4/10 | 4/10 |
| WTI 25–75 | +0.16 / −0.11 / −1.91 (20) | 11/20 | 10/20 | 11/20 | 12/20 | 8/20 | 9/20 |
| WTI 25–75 · prior up | +0.25 / −0.41 / −3.11 (15) | 8/15 | 7/15 | 6/15 | 9/15 | 4/15 | 8/15 |
| WTI 25–75 · prior down | +0.07 / +0.19 / +0.48 (5) | 3/5 | 3/5 | 5/5 | 3/5 | 4/5 | 1/5 |
| WTI >75 | +0.38 / −2.57 / −5.29 (1) | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| WTI >75 · prior up | — / — / — (0) | — | — | — | — | — | — |
| WTI >75 · prior down | +0.38 / −2.57 / −5.29 (1) | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |

### Was there anything left after the first move?

The first column runs from the prior close to the first affected close. Next two columns start at that first affected close and end at +5 and +20. Ratios use only a non-flat initial move and an observed endpoint. Up and down directions are determined after the event.

| Brent | Prior → +1 (n) | +1 → +5 (n) | +1 → +20 (n) | Unbroken +5 | Unbroken +20 | Whole +5 | Whole +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | +0.58% (46) | +0.16% (46) | −1.71% (46) | 25/45 | 11/45 | 23/45 | 22/45 |
| First rose | +1.79% (28) | +0.40% (28) | −2.05% (28) | 16/28 | 8/28 | 16/28 | 9/28 |
| First fell | −1.63% (17) | +0.20% (17) | −1.34% (17) | 9/17 | 3/17 | 7/17 | 13/17 |
| Claims and upgrades only | +0.01% (13) | +0.28% (12) | −3.30% (9) | 6/12 | 1/9 | 7/12 | 2/9 |
| 2024 tanker routes | +0.16% (14) | +0.29% (14) | +0.22% (14) | 9/14 | 5/14 | 9/14 | 11/14 |

### Sensitivity to overlapping events and coverage

The same cumulative returns start at the last close before the report. The quiet-period rows require the previous identified direct report’s first close to be at least that many sessions earlier. Other shocks and overlapping wars remain. The one-month row is a calendar check for the +5 window, with no guarantee of a constant delivery month. A flow hit means the captured coverage mentions lower production, a load interruption or a pumping outage, sometimes only after the first report. These labels describe the sample retrospectively.

| Selection | +1 / +5 / +20 % (n) | +1 up | +5 up | Sign +5 | Sign +20 | Whole move +5 | Whole move +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | +0.58 / +0.32 / −1.86 (46) | 28/46 | 25/46 | 28/45 | 28/45 | 23/45 | 22/45 |
| Through 2025 | +0.29 / +0.19 / −2.47 (25) | 15/25 | 13/25 | 16/24 | 12/24 | 13/24 | 10/24 |
| 2026 | +1.27 / +3.62 / −0.79 (21) | 13/21 | 12/21 | 12/21 | 16/21 | 10/21 | 12/21 |
| Colombia | +0.03 / +0.25 / −1.36 (14) | 7/14 | 8/14 | 10/13 | 8/13 | 9/13 | 7/13 |
| Russia and CPC only | +0.77 / −0.66 / −1.86 (20) | 13/20 | 9/20 | 10/20 | 12/20 | 9/20 | 10/20 |
| Gulf producers only | +1.44 / +6.74 / +0.48 (11) | 7/11 | 8/11 | 8/11 | 8/11 | 5/11 | 5/11 |
| Outside Colombia | +1.06 / +0.46 / −1.86 (32) | 21/32 | 17/32 | 18/32 | 20/32 | 14/32 | 15/32 |
| Excluding Abqaiq | +0.47 / +0.31 / −1.99 (45) | 27/45 | 24/45 | 27/44 | 27/44 | 23/44 | 22/44 |
| Lines only | −0.24 / −0.11 / −2.79 (20) | 9/20 | 10/20 | 14/19 | 11/19 | 11/19 | 10/19 |
| Terminals only | +0.93 / +0.34 / −2.75 (17) | 11/17 | 9/17 | 7/17 | 9/17 | 6/17 | 8/17 |
| Anchored or docked only | +4.59 / +9.85 / +4.28 (7) | 6/7 | 5/7 | 6/7 | 7/7 | 6/7 | 4/7 |
| Reported flow hit | +0.38 / +0.59 / −3.11 (21) | 12/21 | 12/21 | 11/21 | 13/21 | 7/21 | 11/21 |
| No same-day hit to flows specified | +0.69 / +0.19 / −0.79 (25) | 16/25 | 13/25 | 17/24 | 15/24 | 16/24 | 11/24 |
| Time available | +2.51 / +9.38 / +3.04 (8) | 5/8 | 5/8 | 8/8 | 8/8 | 6/8 | 5/8 |
| Time or weekend | +0.27 / +3.43 / +0.98 (16) | 9/16 | 10/16 | 15/16 | 15/16 | 12/16 | 10/16 |
| Omit archive quarantine flags | +0.94 / −1.09 / −0.87 (18) | 12/18 | 9/18 | 13/18 | 14/18 | 10/18 | 9/18 |
| WTI snapshot ≤10 days old | +0.68 / +0.19 / −1.73 (41) | 25/41 | 21/41 | 24/40 | 24/40 | 20/40 | 18/40 |
| First after ≥5 sessions | +0.47 / +0.19 / −1.99 (33) | 21/33 | 17/33 | 23/33 | 20/33 | 20/33 | 16/33 |
| First after ≥20 sessions | +0.58 / +1.51 / −0.44 (18) | 12/18 | 11/18 | 13/18 | 12/18 | 11/18 | 10/18 |
| Same month through +5 | +0.77 / +1.00 / −1.14 (38) | 24/38 | 22/38 | 24/38 | 24/38 | 19/38 | 18/38 |
| First close higher | +1.79 / +2.04 / −0.07 (28) | 28/28 | 18/28 | 18/28 | 14/28 | 16/28 | 9/28 |
| First close lower | −1.63 / −2.02 / −3.11 (17) | 0/17 | 7/17 | 10/17 | 14/17 | 7/17 | 13/17 |
| Add claim and alert dates | +0.38 (59) / +0.32 (58) / −1.96 (55) | 35/59 | 31/58 | 36/57 | 30/54 | 30/57 | 24/54 |
| 2024 shipping only | +0.16 / +0.54 / +0.70 (14) | 7/14 | 8/14 | 11/14 | 12/14 | 9/14 | 11/14 |

With WTI in its bottom quartile and Brent up over five sessions, **12/15** were higher at the fifth close. The March and July clusters in 2026 account for 6/15 entries in this comparison.

| Selection | +1 / +5 / +20 % (n) | +1 up | +5 up | Sign +5 | Sign +20 | Whole move +5 | Whole move +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | +1.27 / +6.92 / +3.37 (15) | 11/15 | 12/15 | 11/14 | 12/14 | 11/14 | 9/14 |
| Through 2025 | +0.38 / +3.43 / −1.74 (8) | 5/8 | 6/8 | 6/7 | 5/7 | 6/7 | 5/7 |
| 2026 | +4.59 / +13.00 / +4.28 (7) | 6/7 | 6/7 | 5/7 | 7/7 | 5/7 | 4/7 |
| Outside Colombia | +2.51 / +9.85 / +3.37 (9) | 6/9 | 7/9 | 6/9 | 9/9 | 6/9 | 6/9 |
| WTI snapshot ≤10 days old | +1.89 / +8.75 / +1.92 (12) | 9/12 | 9/12 | 9/11 | 9/11 | 9/11 | 6/11 |
| First after ≥5 sessions | +1.91 / +6.46 / +3.39 (11) | 9/11 | 9/11 | 9/11 | 9/11 | 9/11 | 7/11 |
| First after ≥20 sessions | +2.51 / +6.92 / +6.81 (7) | 7/7 | 6/7 | 6/7 | 6/7 | 6/7 | 5/7 |
| Add claim and alert dates | +0.58 (18) / +6.22 (18) / +0.48 (17) | 12/18 | 14/18 | 13/17 | 13/16 | 13/17 | 10/16 |

### Similarity with WTI positioning instead of Brent positioning

Equal-block C12 distances to the 18 December 2026 reference replace only the three Brent positioning features with WTI managed money. Returns run from the displayed pre-close to the named session. The seven closest comparisons give **+0.59% (7)** at +5, with 4/7 positive. The [standard comparison](t05_states.md) uses Brent’s own NYMEX series. These neighbours can have the opposite prior-week direction. [Full rows](t05_extra_nearest.csv).

| Pre | Asset hit | Prior 5 % | WTI rank | Distance | +1 % | +5 % | +20 % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025-10-31 | Tuapse | −1.32 | 1.59 | 0.50 | −0.28 | −2.21 | −2.87 |
| 2025-09-23 | Novorossiysk | −1.23 | 2.87 | 0.56 | +2.48 | −0.90 | −9.33 |
| 2025-11-13 | Novorossiysk | −0.58 | 1.59 | 0.61 | +2.19 | +0.59 | −2.75 |
| 2025-09-11 | Primorsk | −0.93 | 0.96 | 0.62 | +0.93 | +1.61 | −1.73 |
| 2025-11-28 | CPC Black Sea | +1.02 | 0.32 | 0.68 | −0.05 | +0.87 | −1.99 |
| 2026-01-12 | CPC roadstead | +3.42 | 9.87 | 0.72 | +2.51 | −1.02 | +8.09 |
| 2019-02-12 | Caño Limón | +0.71 | 2.23 | 0.89 | +1.91 | +6.46 | +6.81 |

### Timestamps, flags and a second price history

The clock starts at a located report. W records are dated by publisher day only, assigned to that day’s close or the next observed date on a holiday or weekend. F and U publication times convert to New York. Reports at or after 14:30 NY use that day’s close if available, then the next session for +1. This is a settlement-time proxy. A publication day can lag an attack or include an earlier market move. The evidence file distinguishes context published later. No later report enters the numerical pre-state.

The 11 September 2026 Saudi report dates the strike to 10 September. The report window begins 2026-09-10 and gives **−2.81%** to 2026-09-11. Dating the physical incident one day earlier gives **+6.34%** from 2026-09-09 to 2026-09-10. This sign change is a reason to avoid reading the panels as isolated event effects. With the first affected close instead called D0, cumulative medians from the same entry to D0 plus 1 / 5 / 20 sessions are **+1.52 / −0.67 / −1.30%** (n=46 each). The event file contains both sets of endpoints.

**The 16 December 2026 overlap is material.** The Iraqi government reported strikes targeting contracted tankers. The captured material did not establish loading status. The first Fujairah warning was logged at 10:33 NY, just after the scheduled 10:30 EIA release. It became an attack classification on 17 December. In the expanded sample Brent moved +3.62% from the 15 to 16 December close and +8.24% from the same base to 18 December. Its fifth close is still ahead. These reports establish neither lost loadings nor the cause of the move.

The [alternative nearby chain](t05_matched.csv) matches every required date from entry to +20 through its final 10 July 2026 quote. It shares some holiday marks with the primary series. A different calendar or contract can change the result.

| Horizon | Primary (n) | Alternative (n) | Different signs |
| --- | ---: | ---: | ---: |
| +1 | +0.47% (39) | +0.68% (39) | 1/39 |
| +5 | +0.31% (39) | +0.19% (39) | 2/39 |
| +20 | −1.99% (39) | −1.99% (39) | 0/39 |

### Primary Brent paths

The first column gives the earliest report date in each merged observation. See the [evidence file](t05_evidence.csv) for every exact timestamp available. Returns in the final three columns are percentages from the printed pre-close. The WTI percentile and prior five-session Brent change are measured through that close.

| News | Target | Pre | Prior 5 % | WTI rank | +1 date · % | +5 date · % | +20 date · % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2019-01-05 | Caño Limón | 2019-01-04 | +9.39 | 4.8 | 2019-01-07 · +0.47 | 2019-01-11 · +5.99 | 2019-02-01 · +8.43 |
| 2019-02-13 | Caño Limón | 2019-02-12 | +0.71 | 2.2 | 2019-02-13 · +1.91 | 2019-02-19 · +6.46 | 2019-03-12 · +6.81 |
| 2019-03-14 | Caño Limón | 2019-03-13 | +2.36 | 30.3 | 2019-03-14 · −0.47 | 2019-03-20 · +1.41 | 2019-04-10 · +6.19 |
| 2019-05-14 | Saudi pumping stations | 2019-05-13 | −1.42 | 56.4 | 2019-05-14 · +1.44 | 2019-05-20 · +2.48 | 2019-06-10 · −11.31 |
| 2019-05-22 | Caño Limón | 2019-05-21 | +1.32 | 51.9 | 2019-05-22 · −1.65 | 2019-05-28 · −2.87 | 2019-06-18 · −13.91 |
| 2019-06-08 | Caño Limón | 2019-06-07 | −1.86 | 34.7 | 2019-06-10 · −1.58 | 2019-06-14 · −2.02 | 2019-07-05 · +1.49 |
| 2019-06-25 | Caño Limón | 2019-06-24 | +6.43 | 22.0 | 2019-06-25 · +0.29 | 2019-07-01 · +0.31 | 2019-07-22 · −2.47 |
| 2019-06-28 | Caño Limón | 2019-06-27 | +3.26 | 22.0 | 2019-06-28 · 0.00 | 2019-07-04 · −4.88 | 2019-07-25 · −4.75 |
| 2019-08-10 | Caño Limón | 2019-08-09 | −5.43 | 30.9 | 2019-08-12 · +0.07 | 2019-08-16 · +0.19 | 2019-09-06 · +5.14 |
| 2019-09-12 | Caño Limón | 2019-09-11 | +0.18 | 29.6 | 2019-09-12 · −0.71 | 2019-09-18 · +4.59 | 2019-10-09 · −4.09 |
| 2019-09-14 | Abqaiq and Khurais | 2019-09-13 | −2.14 | 29.6 | 2019-09-16 · +14.61 | 2019-09-20 · +6.74 | 2019-10-11 · +0.48 |
| 2020-02-12 | Caño Limón | 2020-02-11 | +0.09 | 11.1 | 2020-02-12 · +3.30 | 2020-02-18 · +6.92 | 2020-03-10 · −31.09 |
| 2023-03-28 | Caño Limón | 2023-03-27 | +5.87 | 0.3 | 2023-03-28 · +0.68 | 2023-04-03 · +8.72 | 2023-04-25 · +3.39 |
| 2023-04-21 | Caño Limón | 2023-04-20 | −5.80 | 23.2 | 2023-04-21 · +0.69 | 2023-04-27 · −3.37 | 2023-05-18 · −6.46 |
| 2023-05-10 | Druzhba | 2023-05-09 | +2.81 | 2.9 | 2023-05-10 · −1.33 | 2023-05-16 · −3.27 | 2023-06-06 · −1.49 |
| 2024-05-17 | Novorossiysk | 2024-05-16 | −0.73 | 13.1 | 2024-05-17 · +0.85 | 2024-05-23 · −2.29 | 2024-06-13 · −0.62 |
| 2024-09-04 | Caño Limón | 2024-09-03 | −7.29 | 50.6 | 2024-09-04 · −1.42 | 2024-09-10 · −6.18 | 2024-10-01 · −0.26 |
| 2025-01-30 | Ust-Luga | 2025-01-29 | −3.06 | 89.5 | 2025-01-30 · +0.38 | 2025-02-05 · −2.57 | 2025-02-26 · −5.29 |
| 2025-02-17 | CPC pump station | 2025-02-14 | +0.11 | 34.1 | 2025-02-17 · +0.25 | 2025-02-21 · −0.41 | 2025-03-14 · −5.57 |
| 2025-07-14 | Caño Limón | 2025-07-11 | +3.03 | 72.9 | 2025-07-14 · −1.63 | 2025-07-18 · −1.53 | 2025-08-08 · −5.36 |
| 2025-09-12 | Primorsk | 2025-09-11 | −0.93 | 1.0 | 2025-09-12 · +0.93 | 2025-09-18 · +1.61 | 2025-10-09 · −1.73 |
| 2025-09-24 | Novorossiysk | 2025-09-23 | −1.23 | 2.9 | 2025-09-24 · +2.48 | 2025-09-30 · −0.90 | 2025-10-21 · −9.33 |
| 2025-11-02 | Tuapse | 2025-10-31 | −1.32 | 1.6 | 2025-11-03 · −0.28 | 2025-11-07 · −2.21 | 2025-11-28 · −2.87 |
| 2025-11-14 | Novorossiysk | 2025-11-13 | −0.58 | 1.6 | 2025-11-14 · +2.19 | 2025-11-20 · +0.59 | 2025-12-11 · −2.75 |
| 2025-11-29 | CPC Black Sea | 2025-11-28 | +1.02 | 0.3 | 2025-12-01 · −0.05 | 2025-12-05 · +0.87 | 2025-12-29 · −1.99 |
| 2026-01-13 | CPC roadstead | 2026-01-12 | +3.42 | 9.9 | 2026-01-13 · +2.51 | 2026-01-19 · −1.02 | 2026-02-09 · +8.09 |
| 2026-03-03 | Fujairah | 2026-03-02 | +8.74 | 20.7 | 2026-03-03 · +4.71 | 2026-03-09 · +27.30 | 2026-03-30 · +45.07 |
| 2026-03-04 | Iraqi waters | 2026-03-04 | +14.89 | 20.7 | 2026-03-05 · +4.93 | 2026-03-11 · +13.00 | 2026-04-01 · +24.28 |
| 2026-03-11 | Basra | 2026-03-11 | +13.00 | 21.3 | 2026-03-12 · +9.22 | 2026-03-18 · +16.74 | 2026-04-09 · +4.28 |
| 2026-03-14 | Fujairah | 2026-03-13 | +11.27 | 21.3 | 2026-03-16 · −2.84 | 2026-03-20 · +8.77 | 2026-04-13 · −3.66 |
| 2026-03-19 | Yanbu | 2026-03-18 | +16.74 | 33.4 | 2026-03-19 · +1.18 | 2026-03-25 · −4.81 | 2026-04-16 · −7.44 |
| 2026-03-23 | Primorsk | 2026-03-20 | +8.77 | 33.4 | 2026-03-23 · −10.92 | 2026-03-27 · +0.34 | 2026-04-20 · −14.89 |
| 2026-03-25 | Ust-Luga | 2026-03-24 | +1.03 | 36.0 | 2026-03-25 · −2.17 | 2026-03-31 · +13.26 | 2026-04-22 · −2.47 |
| 2026-03-31 | Ust-Luga | 2026-03-30 | +12.85 | 34.7 | 2026-03-31 · +4.94 | 2026-04-07 · −3.11 | 2026-04-28 · −1.35 |
| 2026-04-05 | Primorsk + CPC Black Sea | 2026-04-02 | +0.94 | 34.7 | 2026-04-06 · +0.68 | 2026-04-10 · −12.68 | 2026-05-01 · −0.79 |
| 2026-04-10 | Saudi East–West | 2026-04-09 | −5.18 | 23.2 | 2026-04-10 · −0.75 | 2026-04-16 · +3.62 | 2026-05-07 · +4.32 |
| 2026-04-16 | Tuapse | 2026-04-15 | +0.19 | 27.1 | 2026-04-16 · +4.70 | 2026-04-22 · +7.35 | 2026-05-13 · +11.27 |
| 2026-05-03 | Primorsk + Fujairah | 2026-05-01 | +2.70 | 41.1 | 2026-05-04 · +5.80 | 2026-05-08 · −6.36 | 2026-05-29 · −14.90 |
| 2026-05-23 | Sheskharis | 2026-05-22 | −5.24 | 23.9 | 2026-05-25 · −7.15 | 2026-05-29 · −11.10 | 2026-06-19 · −22.69 |
| 2026-07-17 | Kharg | 2026-07-16 | +10.39 | 18.8 | 2026-07-17 · +4.59 | 2026-07-23 · +19.54 | 2026-08-13 · +3.37 |
| 2026-07-19 | CPC moorings | 2026-07-17 | +15.91 | 18.8 | 2026-07-20 · +1.27 | 2026-07-24 · +9.85 | 2026-08-14 · +0.48 |
| 2026-07-30 | CPC mooring | 2026-07-29 | −3.54 | 19.4 | 2026-07-30 · −1.88 | 2026-08-05 · −12.44 | 2026-08-26 · −3.20 |
| 2026-08-14 | Novorossiysk | 2026-08-13 | +5.55 | 33.4 | 2026-08-14 · +1.67 | 2026-08-20 · +7.71 | 2026-09-11 · +20.14 |
| 2026-09-09 | Novorossiysk fuel oil | 2026-09-08 | +8.21 | 41.7 | 2026-09-09 · +3.36 | 2026-09-15 · +11.06 | 2026-10-06 · +2.72 |
| 2026-09-11 | Saudi East–West | 2026-09-10 | +12.55 | 41.7 | 2026-09-11 · −2.81 | 2026-09-17 · −2.61 | 2026-10-08 · −3.11 |
| 2026-11-09 | Saudi East–West | 2026-11-06 | −16.42 | 13.1 | 2026-11-09 · −5.85 | 2026-11-13 · −2.52 | 2026-12-07 · −8.57 |

## Source selection

The [news screen](t05_inputs.py) combines asset or location terms with physical-action and disruption terms, leaving compact candidate keys in the external cache. The [review](t05_review.csv) contains the manual classifications and selected exclusions. Each key links to the [dated evidence](t05_evidence.csv) and the corresponding [source file](t05_sources.csv). The set is incomplete. The [EIA Colombia profile dated 31 March 2022](https://www.eia.gov/international/analysis/country/COL) cites 42 attacks on Caño Limón in 2019 alone. The selected headlines cover only a fraction of the incidents.

W keys identify the first 12 characters of the v7 article ID. This archive ends in August 2026 and flags some publisher metadata as quarantined. F keys use the FinancialJuice archive’s guid and publication timestamp from July 2026. U keys identify UKMTO warning numbers in the 2026 public incident compilation. Warning 249 uses suffixes a and b for successive updates. E and country keys refer to EIA commentary or country analysis. None of these archives provides a continuous record of barrels lost, restoration times or market expectations. Run `python code/t05.py` after the shared market build.
