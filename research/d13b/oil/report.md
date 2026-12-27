## 1 · Brent after a weekend attack report | C

### 1. Prior research

- [EIA, 23 Sep 2019](https://www.eia.gov/todayinenergy/detail.php?id=41413) documented the decade’s largest Monday crude price increase after Abqaiq and Tuesday’s retreat as Saudi restoration plans emerged.
- [EIA, 31 Jan 2020](https://www.eia.gov/todayinenergy/detail.php?id=42675) traced the ICE opening trade to $71.57 and the fall to $67 within 23 minutes. The Iraq military operation without a physical outage also saw an early spike and reversal.
- [EIA, 11 May 2021](https://www.eia.gov/todayinenergy/detail.php?id=47917) found Colonial’s main lines still shut Monday, with refined-product inventories and alternative supply buffering the disruption.
- [EIA, 19 Nov 2026](https://www.eia.gov/todayinenergy/detail.php?id=68485) linked the retreat in Brent to recovering Middle East flows. Changing inventories and shipments complicate a comparison of separate headlines from one conflict.

None tests this exact Sunday-to-Tuesday threshold.

### 2. Fresh evidence and the opening price

The [78 dated weekends](attacks.csv) come from [D13’s sourced ledger](https://github.com/mayank201181/Claudemacrotrades/blob/5205a4d9ca2bd47aacc48511af12c3b03ad902cf/research/d13/detail/oil_sources.md). A report can be a claim or an attempted attack. Only 37 have a precise publication clock, so a control means no report found. Day-only archives and the arrival of UKMTO coverage in 2026 limit comparability.

**The first trade changes a famous hit.** The [daily Brent futures archive](https://raw.githubusercontent.com/abdoulayebalde-bit/exchange-rate-forecast/63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv) gives $60.22 on Friday 13 Sep 2019 and $64.55 on Tuesday 17 Sep. D13’s $67 daily open implies 63.9% kept. The EIA’s $71.57 ICE open implies **38.1%**, a miss. The separate archived quote of $68.776 came two hours after reopening. On 10 Aug 2026 the 18:00 New York bar instead adds a hit, at +1.47% versus +0.01% on the daily series. These are changes in both eligibility and outcome.

![Tuesday retention by opening price source](opening.svg)

Use Friday’s settlement proxy to the Sunday opening mark. A hit requires Tuesday’s price change from Friday divided by the signed gap to be at least 0.5. The revised series uses the EIA ICE observation and contemporaneous Brent futures closes in 2019, then Sunday 18:00 NY bar opens wherever available, otherwise the daily open. Before 2012 the daily source is the [Brent archive](https://raw.githubusercontent.com/abdoulayebalde-bit/exchange-rate-forecast/63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv), later Yahoo NYMEX BZ. The screen compatibility test also requires positive opening-hour volume, an open within the daily range and all three closes inside their respective 14:00 NY bars. A timestamp on an hourly bar cannot certify the first ICE trade. [Opening audit](opening_check.csv) · [Eligible prices and controls](eligible_gaps.csv)

| Evidence | Report hits | No report | What survives |
|---|---:|---:|---|
| D13 Brent after grouping | 8/9 | 17/45 | 9/10 vs 26/55 including reports before grouping |
| Revised Brent | 8/10 | 15/40 | Hourly alone 4/5 vs 2/5. With volume and compatible ranges 3/4 vs 2/4 |
| **Named WTI**, first trade minute | **6/9** | **15/29** | Exactly 18:00 NY gives 4/7 vs 15/29. EIA-era only 2/3 vs 10/19 |
| **NY heating oil**, $/gal | **6/8** | **7/17** | Strict hour check weakens to 2/3 vs 2/2. Single January 2027 delivery 3/3 vs 0/1 |
| **Down gaps after peace reports** | **1/2** | **28/55** | No mirror advantage. January’s fall reversed, June’s held |
| **Weekday attacks**, D+2 | **5/6** | **72.4%** | Mean of the six corresponding hour-specific control rates. At D+1, 6/6. Unweighted comparator bars 213/303 at D+1 and 225/303 at D+2 |

- **Three of four tests agree**, with common headline exposure. [WTI first trades and settlement checks](../wti.md) · [Named contract ledger](../wti_named.csv) · [Tape sources](../wti_sources.csv). D13’s continuous WTI after grouping gives 9/12 vs 22/42. February and March 2027 WTI held fixed through the hourly archive give 2/4 vs 1/3 and 4/5 vs 0/3 respectively. Neither earns a vote. [Historical front-month audit](wti_deliveries.csv)
- [Peace ledger](ceasefires.csv) combines C33 announcements with Saturday declarations and agreements in 2005–26 news archives. Of 43 weekends, only 26 Jan 2026 after the Syrian extension and 15 Jun after the Iran agreement qualified. January’s hourly gap failed the delivery compatibility check. June had a simultaneous attack report. Even including [May progress](https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/d3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/events/2026/05-23.html.gz) and [August’s cancelled strike](https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/d3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/events/2026/08-01.html.gz) leaves 1/2. A holder cannot assume a diplomatic headline produces the opposite path.
- [Weekday ledger](weekday_reports.csv) takes the first 2026 UKMTO tanker or Hormuz attack warning between Mon–Thu 14:30 NY and next 09:00. Measure from the previous settlement to 18:00 or the next full hourly bar after the report, whichever comes later. Of 51 nights, six rose at least 1% with a usable D+2. Reports can lag attacks. [Controls](weekday_comparators.csv) repeat nights at different hours, so 303 is a bar count. The 23 July case kept 232% at D+1 then crossed through the prior settlement by D+2.

### 3. Chance

| Test | One-sided chance or adjustment |
|---|---:|
| 100,000 reassignments of the report label across 54 eligible weekends, 9 labels | 0.631% |
| Exact hypergeometric check | 0.628% |
| Without grouping / within the two eras / revised opening marks | 0.319% / 0.804% / 1.889% |
| 20,000 shared date shuffles across 427 oil comparisons, either tail | **80.221%** |
| Full D13 topic, second 100,000-draw p of 0.640% times 4,490 directional checks, capped at 1 | **100%** |

The 20 July 2026 hit follows 13 July and counts only once. Other Gulf weekends can still be related. The joint simulation compares the smallest hypergeometric tail across [Brent and WTI choices](search_family.csv) with the fixed tail, preserving label counts and shared date rankings across horizons, size cuts, directions and splits. The broader Bonferroni bound allows both tails for 2,245 nonempty, non-census comparisons in D13’s split and quote tables, including Asian assets. The bound saturating at one is not a probability that the hypothesis is false. Even the narrower joint result misses 5%. The full figure fails the three-test 10% false-discovery check. [Exact results](stats.json) · [Design](design.md)

### 4. Matched controls

| Opening mark | Before 2026, reports / matches | 2026, reports / matches | Distinct controls by period |
|---|---:|---:|---:|
| [Daily](matched.csv) | 3/3 vs 1/3 | 4/5 vs 1/5 | 3 / 4 |
| [Revised](matched_dated.csv) | 3/3 vs 1/3 | **5/6 vs 5/6** | 3 / 2 |

Nearest non-report gap in the same era, with replacement. Compare log gap, prior five-close percentage change and log OVX before Friday, each within 1.5 pooled standard deviations. Abqaiq fails the gap caliper on both clocks. The daily rule passes. With revised marks, five of six 2026 cases match the same 11 May weekend. Earlier years still favour retention, but the recent data cannot separate the headline from the prevailing market. Some five-close inputs span roll dates, flagged in the ledgers.

### 5. Fragility

D13 clock, grouped. Each cell gives **half / full** signed gap retained as two hit counts with their own denominators. Friday is background only. [Both clocks and all comparator counts](fragility.csv)

| Minimum rise | Monday | Tuesday | Wednesday | Friday, background |
|---:|---:|---:|---:|---:|
| 0.50% | 8/13 · 3/13 | 9/13 · 7/13 | 5/12 · 3/12 | 5/9 · 3/9 |
| 0.75% | 7/10 · 3/10 | 8/10 · 6/10 | 4/9 · 3/9 | 4/7 · 2/7 |
| **1.00%** | 7/9 · 3/9 | **8/9 · 6/9** | 4/8 · 3/8 | 4/7 · 2/7 |
| 1.50% | 6/8 · 3/8 | 7/8 · 5/8 | 3/7 · 2/7 | 4/7 · 2/7 |
| 2.00% | 4/6 · 3/6 | 5/6 · 4/6 | 3/6 · 2/6 | 3/6 · 2/6 |
| 3.00% | 2/2 · 1/2 | 2/2 · 1/2 | 1/2 · 1/2 | 2/2 · 1/2 |

Tuesday’s 8/9 falls to 4/8 by Wednesday as both marks and eligibility change. Even at Tuesday, only 6/9 preserved the entire daily gap. A half-gap hit can leave the holder below the reopening price.

### 6. How much could move against a holder?

Revised opening to Tuesday, USD/bbl with multiples of the preceding 20-session average high–low range in parentheses. Daily highs and lows include the rest of Tuesday’s session, so these are envelopes. [Paths for all report weekends and products](paths.csv) also give excursions from the prior settlement, and separate observed hourly extrema through 14:00 NY plus settlement where covered. Weekday hourly paths start at the measurement bar and avoid including pre-warning extremes from the daily bar.

| Monday | Gap | Tuesday kept | Adverse $ (ranges) | Favourable $ (ranges) |
|---|---:|---:|---:|---:|
| 2009-01-05 | 2.75% | 281% | −1.89 (−0.47) | +4.01 (0.99) |
| 2010-02-08 | 1.11% | 330% | −1.15 (−0.50) | +2.11 (0.92) |
| 2014-10-20 | 1.99% | 100% | −1.81 (−0.90) | +0.46 (0.23) |
| 2019-09-16 | 18.85% | **38%** | −8.02 (−4.71) | +0.38 (0.22) |
| 2026-04-20 | 6.45% | 139% | −3.44 (−0.43) | +4.94 (0.62) |
| 2026-06-08 | 2.92% | **−60%** | −6.22 (−1.41) | +2.24 (0.51) |
| 2026-06-29 | 1.67% | 78% | −1.32 (−0.32) | +0.34 (0.08) |
| 2026-07-13 | 3.64% | 315% | −1.50 (−0.42) | +8.76 (2.45) |
| 2026-07-20, linked | 2.92% | 113% | −4.53 (−1.34) | +1.30 (0.39) |
| 2026-08-10 | 1.47% | 436% | −1.44 (−0.30) | +5.25 (1.11) |
| 2026-09-14 | 3.19% | 124% | −3.13 (−0.87) | +1.83 (0.51) |

**Rolls.** Scored paths have zero scheduled roll contribution. The [C33 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba/research/c33/roll_days.csv) excludes switches. Heating oil also excludes month changes and the final five quoted days of each month. A hidden provider change is still possible. For the excluded 30 Nov Brent weekend the raw −$0.65 includes a −$5.22 roll, leaving +$4.57 excluding the switch. The excluded 21 Dec WTI move of +$3.09 includes −$0.27 of roll. [All excluded attack bridges](excluded_rolls.csv) leave missing simultaneous contracts blank. No scored event crosses year-end. The prior week for 5 Jan 2009 was +24.53% through 31 Dec and +2.90% thereafter. The paths ledger splits year-crossing lead-ins.

### 7. Christmas weekend, as checked 27 Dec 2026 at 01:36 UTC

[Yahoo daily closes by delivery](christmas.csv), **24 Dec settlement proxies**. These are NYMEX futures. Official ICE settlement and first ICE trade require separate verification.

| Contract | Close | Exact +1% | First whole cent at or above |
|---|---:|---:|---:|
| Brent BZG27, February | $90.80/bbl | **$91.708** | **$91.71** |
| Brent BZH27, March | $88.22/bbl | $89.1022 | $89.11 |
| WTI CLG27 / CLH27 | $80.93 / $80.03 per bbl | — | — |
| Heating oil HOF27 / HOG27 | $3.1600 / $3.1708 per gal | — | — |

**Christmas Friday had no settlement.** Thursday’s benchmark is a holiday comparison outside the frozen rule. Sunday 18:00 New York is 23:00 UTC on 27 Dec, 07:00 Singapore on 28 Dec. No opening or retention outcome exists yet.

| UTC | Dated public evidence | Status |
|---|---|---|
| 24 Dec 19:12 | [Maritime archive](https://raw.githubusercontent.com/iMariner/maritime-security-tracker/004fad2f07ae5917c945209418bc9f3eec03f76d/data/incidents.json) records IMO-listed AL TARF and FEI JING damage, following earlier Gulf of Oman and Hormuz incidents. | Archive clock, not evidence of fresh strikes after settlement. UKMTO 267 separately corrected an initial tanker report to a tug. |
| 25 Dec 15:02:24 | [UKMTO 270-26](https://raw.githubusercontent.com/sjbe/hormuz-incident-log/354ae200f2aa276b3eee4b1ae08039e9e8d14624/data/incidents.json), following an incident recorded at 14:58. A third party reported a tanker hit 66 nautical miles northeast of Al Jubail. Fire out, crew safe, no environmental impact reported. | **Single account** relayed by UKMTO. No second side or documented interruption found. |
| 25 Dec, hour unknown | [Yemen digest](https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/d3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/events/2026/12-25.html.gz) cites Al Jazeera and AFP on a vessel unloading fuel struck at Ras Isa. | Separate incident, vessel class and independent corroboration unresolved. [26 Dec digest](https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/d3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/events/2026/12-26.html.gz) yielded no matching update. |

The latest archived UKMTO record is 270. A gap in the archive cannot establish that shipping has been quiet. [Public source receipts](sources.csv)
