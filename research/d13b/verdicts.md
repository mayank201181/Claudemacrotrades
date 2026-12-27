# D13b | Three confirmation tests · 27 December 2026

**These three ideas were selected from a scan of ten topics with many splits each.** The original counts were known before confirmation. The tests below measure how much of that evidence survives.

**1 · Brent | C.** Half the gap held through Tuesday in 8/9 grouped cases. The daily rule beat 2026 matches 4/5 to 1/5, but earlier opening marks leave a 5/6 tie.<br>
Named WTI supports retention at 6/9 against 15/29. The fixed p of 0.63% rises to 80.2% across the two oils and 99.77% in the full replay.<br>
The 24 Dec February Brent close proxy was $90.80. A 1% rise needs $91.71 on tick. Al Jubail and Hormuz tanker claims remain unverified. No Friday settlement.

**2 · TTF | D.** The front fell in 7/9 grouped episodes. The fresh test reversed at 7/20 declines versus 48.1%.<br>
Longer ICE NBP history gives 11/24 versus 48.9%. Holding its delivery fixed gives 12/24 versus 49.4%. Matching favours the rule, but the gas search raises p from 10.24% to 100%.<br>
1 January ends the legacy Russian LNG import exemption. Pipeline deadlines come later. January TTF had already fallen 25.62% in December through the 24th.

**3 · Equity ranks | C.** Winners lagged over 20 local closes in 9/10 strong-dollar years versus 2/10 matched and 13/25 overall. Reconstructed calendars give 14/16 versus 19/32.<br>
Country ETFs barely agreed, 6/13 versus 13/29, and the median spread favoured winners by 1.02 points. The search raised p from 0.295% to 96.225%.<br>
DXY closed at 106.06 on 24 Dec, 2.374 points above its mean. With 28–30 Dec flat, a 31 Dec close of 103.97 switches the rule off and 103.98 leaves it on.

## How much survived the search?

| Rule | Fixed p | Search p | BH q | 10% FDR | Fresh evidence | Beat matches | Grade |
|---|---:|---:|---:|:---:|---|:---:|:---:|
| Brent | 0.631% | 100.000% | 100.000% | No | Agrees | Yes | **C** |
| TTF | 10.239% | 100.000% | 100.000% | No | Reversed | Yes | **D** |
| Equity ranks | 0.295% | 96.225% | 100.000% | No | Agrees | Yes | **C** |

Fixed p tests the specified direction after counting linked cases once. Search p also allows for choices within the original topic. BH q applies Benjamini–Hochberg to the three unrounded search probabilities. It leaves the original selection across ten topics unresolved.

[Frozen rules and grading](protocol.md) · [Full precision](decisions.csv) · [Coverage by test](completeness.md) · [Reproduction](README.md)

## 1 · Brent after a weekend attack report | C

### 1. Prior research

- [EIA, 23 Sep 2019](https://www.eia.gov/todayinenergy/detail.php?id=41413) documented the decade’s largest Monday crude price increase after Abqaiq and Tuesday’s retreat as Saudi restoration plans emerged.
- [EIA, 31 Jan 2020](https://www.eia.gov/todayinenergy/detail.php?id=42675) reported the ICE open at $71.57 and the fall to $67 within 23 minutes. The Iraq military operation without a physical outage also saw an early spike and reversal.
- [EIA, 11 May 2021](https://www.eia.gov/todayinenergy/detail.php?id=47917) found Colonial’s main lines still shut Monday, with refined-product inventories and alternative supply buffering the disruption.
- [EIA, 19 Nov 2026](https://www.eia.gov/todayinenergy/detail.php?id=68485) linked the retreat in Brent to recovering Middle East flows. Changing inventories and shipments complicate a comparison of separate headlines from one conflict.

None tests this exact Sunday-to-Tuesday threshold.

### 2. Fresh evidence and the opening price

The [78 dated weekends](oil/attacks.csv) come from [D13’s sourced ledger](https://github.com/mayank201181/Claudemacrotrades/blob/5205a4d9ca2bd47aacc48511af12c3b03ad902cf/research/d13/detail/oil_sources.md). A report can be a claim or an attempted attack. Only 37 have a precise publication clock, so a control means no report found. Day-only archives and the arrival of UKMTO coverage in 2026 limit comparability.

**The reported ICE open changes a famous hit.** The [daily Brent futures archive](https://raw.githubusercontent.com/abdoulayebalde-bit/exchange-rate-forecast/63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv) gives $60.22 on Friday 13 Sep 2019 and $64.55 on Tuesday 17 Sep. The [ICE CO1 archive](oil/price_check_sources.csv) agrees on both closes and Monday’s $69.02. D13’s $67 daily open implies 63.9% kept. The EIA’s $71.57 ICE open implies **38.1%**, a miss. The separate archived quote of $68.776 came two hours after D13’s 18:00 NY cutoff. On 10 Aug 2026 the 18:00 New York bar instead adds a hit, at +1.47% versus +0.01% on the daily series. Timing can change both eligibility and outcome.

**Abqaiq timing caveat.** EIA quotes ICE via Bloomberg at 18:00 EST on Sunday. New York was on daylight time, and EIA labels its chart in standard time. We use EIA’s stated opening price, without inferring the UTC second of the first trade. Two daily exports from the same LSEG series, [1990 onward](https://raw.githubusercontent.com/moja7/Dissertation/5011c3358ad0ba62a6f4b6efc96074043c5bc9f0/Brent-c1-bbl-dollar-1990.xlsx) and [2014 onward](https://raw.githubusercontent.com/poctave/gas-bund-curve/51f2fe11001e19edb531f1ccfdde3f0b813bc9d6/data/raw/lseg_brent_LCOc1.xlsx), agree on the three closes but give a daily open of **$66.45**. Neither has a timestamp on that field. They also confirm Monday’s $71.95 high and Tuesday’s $63.55 low. From $71.57 the envelope is **+$0.38 and −$8.02**, or +0.22 and −4.71 times the prior $1.7025 average range.

![Tuesday retention by opening price source](oil/opening.svg)

Use Friday’s settlement proxy to the Sunday opening mark. A hit requires Tuesday’s price change from Friday divided by the signed gap to be at least 0.5. The revised series uses the EIA ICE observation and contemporaneous Brent futures closes in 2019, then Sunday 18:00 NY bar opens wherever available, otherwise the daily open. Before 2012 the daily source is the [Brent archive](https://raw.githubusercontent.com/abdoulayebalde-bit/exchange-rate-forecast/63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv), later Yahoo NYMEX BZ. The screen compatibility test also requires positive opening-hour volume, an open within the daily range and all three closes inside their respective 14:00 NY bars. A timestamp on an hourly bar cannot certify the first ICE trade. [Opening audit](oil/opening_check.csv) · [Eligible prices and controls](oil/eligible_gaps.csv)

| Evidence | Report hits | No report | What survives |
|---|---:|---:|---|
| D13 Brent after grouping | 8/9 | 17/45 | 9/10 vs 26/55 including reports before grouping |
| Revised Brent | 8/10 | 15/40 | Hourly alone 4/5 vs 2/5. With volume and compatible ranges 3/4 vs 2/4 |
| **Named WTI**, first trade minute | **6/9** | **15/29** | Exactly 18:00 NY gives 4/7 vs 15/29. EIA-era only 2/3 vs 10/19 |
| **NY heating oil**, $/gal | **6/8** | **7/17** | Strict hour check weakens to 2/3 vs 2/2. Single January 2027 delivery 3/3 vs 0/1 |
| **Down gaps after peace reports** | **1/2** | **28/55** | No mirror advantage. January’s fall reversed, June’s held |
| **Weekday attacks**, D+2 | **5/6** | **72.4%** | Mean of the six corresponding hour-specific control rates. At D+1, 6/6. Unweighted comparator bars 213/303 at D+1 and 225/303 at D+2 |

- **Three of four tests agree**, with common headline exposure. [WTI first trades and settlement checks](wti.md) · [Named contract ledger](wti_named.csv) · [Tape sources](wti_sources.csv). D13’s continuous WTI after grouping gives 9/12 vs 22/42. February and March 2027 WTI held fixed through the hourly archive give 2/4 vs 1/3 and 4/5 vs 0/3 respectively. Neither earns a vote. [Historical front-month audit](oil/wti_deliveries.csv)
- **A fixed heating-oil contract recovers the 2 March weekend.** [May delivery](oil/heating_tape.md) opened at $2.7545/gal in the first visible 18:02 NY minute, +8.72% from Friday’s $2.5335 settlement-window proxy. Tuesday kept 203% of the gap, at least 196% across the observed endpoint ranges. The [same tape](oil/heating_tape.csv) gives 0/4 for qualifying other weekends. The original front-month blackout still applies to the score.
- [Peace ledger](oil/ceasefires.csv) combines C33 announcements with Saturday declarations and agreements in 2005–26 news archives. Of 43 weekends, only 26 Jan 2026 after the Syrian extension and 15 Jun after the Iran agreement qualified. January’s hourly gap failed the delivery compatibility check. June had a simultaneous attack report. Even including [May progress](https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/d3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/events/2026/05-23.html.gz) and [August’s cancelled strike](https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/d3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/events/2026/08-01.html.gz) leaves 1/2. A holder cannot assume a diplomatic headline produces the opposite path.
- [Weekday ledger](oil/weekday_reports.csv) takes the first 2026 UKMTO tanker or Hormuz attack warning between Mon–Thu 14:30 NY and next 09:00. Measure from the previous settlement to 18:00 or the next full hourly bar after the report, whichever comes later. Of 51 nights, six rose at least 1% with a usable D+2. Reports can lag attacks. [Controls](oil/weekday_comparators.csv) repeat nights at different hours, so 303 is a bar count. The 23 July case kept 232% at D+1 then crossed through the prior settlement by D+2.

- **Earlier weekday reports give a weaker result.** [23 Reuters reports in 2007–09](oil/wire_design.md) yield 13 measurable nights. At the next full hour, only 1/3 kept half at D+2 against 57.9% on same-clock controls. At the first minute just one gap qualified and held. The 21 April 2009 hourly case kept 47% on CO1 versus 80% on the quote series. This [separate check](oil/wire_paths.csv) uses quote changes from the prior 14:30 mark and CO1 closing prices. It cannot verify first trades and carries no extra vote.

### 3. Chance

| Test | One-sided chance or adjustment |
|---|---:|
| 100,000 reassignments of the report label across 54 eligible weekends, 9 labels | 0.631% |
| Exact hypergeometric check | 0.628% |
| Without grouping / within the two eras / revised opening marks | 0.319% / 0.804% / 1.889% |
| 20,000 shared date shuffles across 427 oil comparisons, either tail | **80.221%** |
| Supplementary replay of all 2,425 archived T01 rows, 19,954 of 20,000 shuffles at least as extreme | **99.770%** |
| Grading bound for the full topic, second 100,000-draw p of 0.640% times 4,490 directional checks, capped at 1 | **100%** |

The 20 July 2026 hit follows 13 July and counts only once. Other Gulf weekends can still be related. The joint simulation compares the smallest hypergeometric tail across [Brent and WTI choices](oil/search_family.csv) with the fixed tail, preserving label counts and shared date rankings across horizons, size cuts, directions and splits. The broader Bonferroni bound allows both tails for 2,245 nonempty, non-census comparisons in D13’s split and quote tables, including Asian assets. The bound saturating at one is not a probability that the hypothesis is false. Even the narrower joint result misses 5%. The full figure fails the three-test 10% false-discovery check. [Exact results](oil/stats.json) · [Design](oil/design.md)

**Replaying the full search gives much the same conclusion.** The replay reproduces the sample sizes and positive counts in the report and comparison groups for [all 2,425 D13 rows](oil/search_replay.csv). These span Brent and WTI on daily, hourly and minute-quote clocks, the original FX and Asian index responses, gold and the US 10-year future. Grouping linked cases and removing constant outcomes leaves 2,213 variable comparisons. In [19,954 of 20,000 draws](oil/search_replay.json), at least one tail was as small as 0.628%. The precommitted bound remains the grading input. [Replay design](oil/search_replay.md) · [Public source records](oil/search_sources.csv)

### 4. Matched controls

| Opening mark | Before 2026, reports / matches | 2026, reports / matches | Distinct controls by period |
|---|---:|---:|---:|
| [Daily](oil/matched.csv) | 3/3 vs 1/3 | 4/5 vs 1/5 | 3 / 4 |
| [Revised](oil/matched_dated.csv) | 3/3 vs 1/3 | **5/6 vs 5/6** | 3 / 2 |

Nearest non-report gap in the same era, with replacement. Compare log gap, prior five-close percentage change and log OVX before Friday, each within 1.5 pooled standard deviations. Abqaiq fails the gap caliper on both clocks. The daily rule passes. With revised marks, five of six 2026 cases match the same 11 May weekend. Earlier years still favour retention, but the recent data cannot separate the headline from the prevailing market. Some five-close inputs span roll dates, flagged in the ledgers.

**Allow each control only once.** At the earlier 2026 opening marks, just two of six reports can be paired with distinct weekends inside the same limits. The 20 April report beat 13 April. The 8 June report lost to 11 May. That leaves **1/2 versus 1/2**. The other four successes cannot supply four more independent pairs. Daily opens still favour reports, 4/5 versus 2/5. Before 2026 both clocks show 3/3 versus 1/3. [Pair assignments and exclusions](oil/distinct_matches.csv) maximize the number of pairs, then minimize total distance without using returns after entry.

Requiring both prior weeks to be free of scheduled rolls changes the revised 2026 comparison to 2/2 versus 1/2 and the daily comparison to 4/4 versus 1/4. Earlier years fall to one pair on each clock. The evidence that the attack itself adds information depends on very few independent comparisons. [Calculation](oil/distinct_matches.py)

### 5. Fragility

D13 clock, grouped. Each cell gives **half / full** signed gap retained as two hit counts with their own denominators. Friday is background only. [Both clocks and all comparator counts](oil/fragility.csv)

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

Revised opening to Tuesday, USD/bbl with multiples of the preceding 20-session average high–low range in parentheses. The daily high and low can include trades after Tuesday’s settlement. Exact intraday losses can differ in either direction. [Paths for all report weekends and products](oil/paths.csv) also give excursions from the prior settlement, and separate observed hourly extrema through 14:00 NY plus settlement where covered. Weekday hourly paths start at the measurement bar and avoid including pre-warning extremes from the daily bar.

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

**Two discrepancies matter for a holder.** The 29 Jun hourly path spans −$0.61 to +$1.65, or −0.15 to +0.40 ranges. It fails the delivery compatibility check. Even the 14 Sep path that passes has an hourly low of $100.50 on Tuesday at 08:00 NY, implying −$7.45 or −2.06 ranges. The BZ daily low that Tuesday was $105.11 and LSEG ICE showed $105.10. The hourly series may have changed delivery within the day. The larger adverse move is unverified.

**Rolls.** Scored paths have zero scheduled roll contribution. The [C33 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba/research/c33/roll_days.csv) excludes switches. Heating oil also excludes month changes and the final five quoted days of each month. A hidden provider change is still possible. For the excluded 30 Nov Brent weekend the raw −$0.65 includes a −$5.22 roll, leaving +$4.57 excluding the switch. The excluded 21 Dec WTI move of +$3.09 includes −$0.27 of roll. [Seven direct pairs](oil/excluded_rolls.csv) and [three additional ICE rank estimates](oil/roll_checks.csv) cover 10 of 16 exclusions. The 2 Mar 2026 Brent move of +$8.92 includes an estimated +$0.39 switch, leaving +$8.53. The ICE second less first spread is a proxy for the BZ roll only when CO1 agrees with the front close on both sides of the switch. Two 2016 comparisons fail that check and four pairs are missing. No scored event crosses year-end. The prior week for 5 Jan 2009 was +24.53% through 31 Dec and +2.90% thereafter. The paths ledger splits year-crossing lead-ins.

### 7. Christmas weekend, as checked 27 Dec 2026 at 02:27 UTC

[Yahoo daily closes by delivery](oil/christmas.csv), **24 Dec settlement proxies**. These are NYMEX futures. Official ICE settlement and first ICE trade require separate verification.

| Contract | Close | Exact +1% | First whole cent at or above |
|---|---:|---:|---:|
| Brent BZG27, February | $90.80/bbl | **$91.708** | **$91.71** |
| Brent BZH27, March | $88.22/bbl | $89.1022 | $89.11 |
| WTI CLG27 / CLH27 | $80.93 / $80.03 per bbl | — | — |
| Heating oil HOF27 / HOG27 | $3.1600 / $3.1708 per gal | — | — |

**Verify the delivery.** The [last hour bar and the provider’s implied reference](oil/christmas_check.csv) agree with each daily close. The February Brent quote of $90.52 at 13:39:22 NY minus the reported change of −$0.28 implies $90.80. These fields share a provider. The generic daily series still showed February while the hourly close matched March. Mixing them would start with a $2.58 discrepancy. [Verification code and replay order](oil/price_checks.py)

Two separately dated records reproduce $90.80 and $80.93. [Straits.live’s hourly record](https://raw.githubusercontent.com/jasonhjohnson/strait-of-hormuz-data/096896663dc634664acb95a917c4a22ffb64184b/data/oil.csv) names BZG27 and CLG27 at 18:52:54 UTC on 24 Dec, possibly using the same upstream feed. A [TradingView snapshot](https://raw.githubusercontent.com/rajagull/market-data/e4772b53dd960326ae54d5a995786c4d6ba92dd5/oil.json) at 20:42:51 UTC on 24 Dec confirms the prices for the [NYMEX continuous front symbols](https://raw.githubusercontent.com/rajagull/market-data/e4772b53dd960326ae54d5a995786c4d6ba92dd5/scripts/fetch_oil.py). Neither substitutes for an official exchange settlement bulletin.

**Christmas Friday had no settlement.** Thursday’s benchmark is a holiday comparison outside the frozen rule. Sunday 18:00 New York is 23:00 UTC on 27 Dec, 07:00 Singapore on 28 Dec. No opening or retention outcome exists yet.

| UTC | Dated public evidence | Status |
|---|---|---|
| 24 Dec 18:33 and 21:58 | [Archived Anadolu headlines](https://raw.githubusercontent.com/satamainuser/hormuz/e7a3c77e7e86cd3ea7724ab45430f07a122e5ada/docs/status.json) relay Iranian accounts of tanker fires after mine strikes in Hormuz. | Feed publication times. The earlier timestamp sits near the holiday close. Vessel identity and incident times unknown. |
| 24 Dec 19:12:28 | [IMO mirror](https://raw.githubusercontent.com/iMariner/maritime-security-tracker/004fad2f07ae5917c945209418bc9f3eec03f76d/data/incidents.json) first records AL TARF damaged in the Gulf of Oman on 24 Dec. | Listed as confirmed. The time is the archive entry, and the underlying event could predate the close. UKMTO 267 separately corrected an initial tanker report to a tug. |
| 25 Dec 09:25 and 12:32 | Tasnim and Republic World relay Hormuz mine claims, the latter citing the IRGC. | Related accounts. No independently verified count. |
| 25 Dec 15:02:24 | [UKMTO 270-26](https://raw.githubusercontent.com/sjbe/hormuz-incident-log/354ae200f2aa276b3eee4b1ae08039e9e8d14624/data/incidents.json), following an incident recorded at 14:58. A third party reported a tanker hit by an unknown projectile 66 nautical miles northeast of Al Jubail. Fire out, crew safe, no environmental impact reported. | **Single account** relayed by UKMTO. No second side or documented interruption found. The location and mechanism differ from the Hormuz claims. |
| 25 Dec, hour unknown | [Yemen digest](https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/d3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/events/2026/12-25.html.gz) cites Al Jazeera and AFP on a strike on a vessel unloading fuel at Ras Isa. [Al Jazeera coverage indexed 26 Dec at 03:10](https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/d3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/trends/2026/12-26.jsonl.gz). | Separate incident. Vessel class and independent corroboration unresolved. The later index time does not establish another strike. |
| 26 Dec 04:56–11:58 | [Mehr and IRNA headlines](https://raw.githubusercontent.com/satamainuser/hormuz/e7a3c77e7e86cd3ea7724ab45430f07a122e5ada/docs/status.json) relay further Iranian reports of Hormuz tanker explosions and fires, citing the navy and IRGC. | Counts differ and can overlap. No verified list of vessels. |
| 26 Dec 16:54:59 | [Al Jazeera English](https://raw.githubusercontent.com/chanhao2016-maker/attention-flow/d3ac6094d202cd83cf3bb068f94860c1d024f5ad/data/raw/channel_videos/2026/12.jsonl.gz) relays Iran’s navy saying a tanker caught fire after hitting a mine in Hormuz. | The report refers to five over two days. **Unconfirmed** and counted as a related claim. The [18:28 Tehran Times headline](https://raw.githubusercontent.com/Shrexy2302/hormuz-monitor/ebb90a892fd8154806135ad626f6c7dcfb3352fc/data/status.json) also cites Iran. No independently established flow loss. |
| 26 Dec 19:41:16 | The IMO mirror first records damage to FEI JING on **24 Dec**, 19 nautical miles northeast of Khasab. | Listed as confirmed. UKMTO 269 already reported a security incident there on 24 Dec at 17:37. This later posting does not verify the new mine claims. |

[Report times and source records](oil/christmas_reports.csv) distinguish archive timestamps from news publication. The latest archived UKMTO record is 270. The [latest versions of five public files](source_check.csv) matched the study at 02:27 UTC. The mirrors can lag, and a missing update does not establish that shipping has been quiet. [Report source receipts](oil/report_sources.csv) · [Archive sources](oil/archive_sources.csv) · [Public source receipts](oil/sources.csv) · [Additional market sources](oil/price_check_sources.csv)

## 2 · TTF around supply cut-offs known in advance | D

### 1. Prior work

- [Norwegian Gas Outages & TTF, public event study](https://github.com/jauricestudios/norway-ttf-event-study/tree/72b05604a26004b8b3997fb8137fd43040969f44) finds a +0.057% median post-disclosure return across 82 spaced unplanned outages. Disclosure and effective dates differ.
- [EIA, 19 July 2022](https://www.eia.gov/todayinenergy/detail.php?id=53079) traces the Freeport fire to lower US export demand and a $1.27/MMBtu drop in Henry Hub spot on 9 June.
- [EIA, 9 August 2022](https://www.eia.gov/todayinenergy/detail.php?id=53379) documents simultaneous Russian cuts along several routes. Common exposure makes five nominal May–June dates poor independent trials.
- [EIA, 1 September](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2022/09_01/) and [8 September 2022](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2022/09_08/) record a weekly TTF average of $83.62/MMBtu into Nord Stream maintenance and $66.49 the following week. These are weekly averages.
- [EIA, 21 December 2026](https://www.eia.gov/todayinenergy/detail.php?id=68645) puts November EU imports of Russian LNG at 2.02 Bcf/day and describes low storage, reduced Qatari exports and alternative suppliers. Gross imports overstate the loss if cargoes can be replaced.

None tests this exact D−1 to D+1 rule on a separate list of known Russian supply cuts.

### 2. Fresh evidence

**Only 7/20 comparable cuts were followed by declines, against an expected 48.1%.** Equal weight per dated event gives a shortfall of 13.1 percentage points. The sign reverses in the precommitted UKG sample and across the other commodities. This does not establish an opposite effect. OPEC+ accounts for half the new rows and a quota change may remove little actual supply.

**Longer NBP history changes the UK result.** [ICE UK NBP monthly front, NGLNMc1](gas/direct_sources.csv) confirms 2/5 grouped declines since 2017 and adds four earlier declines. That gives [6/9 grouped and 10/13 ungrouped](gas/direct_results.csv), against 3,852/7,526 normally. Substituting ICE for UKG in the combined test gives **11/24 (45.8%) versus 48.9% expected**. [Keeping the same NBP delivery](gas/fixed_nbp.json) adds one decline in August 2022. The combined result then **barely agrees, 12/24 versus 49.4%**. The UK evidence depends on both the sample period and the roll. The grade uses the rotating front specified before the [longer history](gas/audit.json) was located.

D0 is the first price session on or after the stated deadline. Compare the D+1 close with D−1, the last close before D0. A notice dated at least one calendar day earlier qualifies, even after the close. For 1 January 2009, the Reuters notice on 31 December came after the final 30 December archive mark. A holder could experience the measured move without being able to enter at that price on the news. Outcomes and controls exclude incomplete price windows. [One row per cut-off, all price sources](gas/all_cutoffs.csv) · [Dated implementation sources](cutoff_evidence.csv) · [Asset-level ledger and D0 to D+2](gas/ledger.csv) · [Source receipts](gas/sources.csv)

| Fresh comparison | Lower by D+1 | Same market on all comparable dates |
|---|---:|---:|
| NYMEX UKG front, same grouped Russian cuts | 2/5 | 1,135/2,282 (49.7%) |
| Brent spot, OPEC+ including Saudi voluntary steps | 3/10 | 2,550/5,377 (47.4%) |
| Brent spot, Iran sanctions and EU crude embargo | 2/2 | 2,550/5,377 (47.4%) |
| USD Malaysian palm, API2 coal, NY heating oil | 0/3 | 46.7%, 48.7%, 48.5% respectively |

- The [NYMEX UKG contract map](https://github.com/c6npvbbvp9-creator/cvu_futures/tree/d00a5b98119e5ee94ba5b76dae67ea29dffdff5f) and [January contract check](gas/strip_check.csv) identify UKG=F as the UK NBP calendar-month series. The separate Yahoo NBP=F series lacks currency metadata and is excluded from scoring. UKG starts in October 2017. Counting all nine observable dates gives 5/9 declines, including three of the four linked repeats. UKG is a different market exposed to the same news. UKG and ICE NBP agree at both endpoints of the five grouped windows they share. On ICE the August 2022 event crosses expiry, while the January 2025 window is already in February delivery under the calendar estimate.
- Brent uses [EIA Europe cash assessments](https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls), so the frequent first-of-month decisions avoid an expiry jump. ICE Brent LCOc1 fell on 4/12 of these dates versus 5/12 on cash. BZ=F is another check. NY heating oil represents a global products embargo imperfectly. API2 is CIF Amsterdam–Rotterdam–Antwerp. The palm increase was just 0.034%. The OPEC+ dates cover the listed initial or deeper cuts, including the April 2023 voluntary announcements. The ledger dates the initial reports to 2 April and EIA records the plans on 3 April. The exercise does not assume quotas were fully binding. A [delay to planned increases](https://www.eia.gov/outlooks/steo/archives/dec24.pdf), a [partial unwind](https://www.eia.gov/outlooks/steo/archives/apr25.pdf) and a [hold in Q1 2026](https://www.eia.gov/outlooks/steo/archives/dec25.pdf) do not count as new reductions.
- Indonesia’s [nickel ore ban](https://raw.githubusercontent.com/legalize-dev/legalize-eu/f9143136bb1ca51b41c4e5e1bd5505102e0f744c/eu/c5/32022R0433.md) took full effect on 1 January 2020 (recitals 411–12). The first notice is less certain. The [dated evidence](cutoff_evidence.csv) places it in late August or early September 2019. From the 31 December close through 3 January, [LME cash fell $260/t (−1.86%) and three-month −2.06%](gas/nickel_windows.csv). [MCX fell 3.52% through 2 January](gas/nickel_path.csv) on its own calendar. The original ETC proxy fell 2.56%. Direct data were located after freezing the score and this date coincided with an OPEC+ cut, so none adds a vote.

**Other commodities by effective date.** Changes from D−1 to D+1 use each market's own sessions. For January starts the December leg is zero at the last available close and the second figure runs from that mark to D+1. [Notice dates and implementation evidence](cutoff_evidence.csv) · [Daily paths](gas/paths.csv)

| Effective | Restriction | Market | Change in quoted units | Return |
|---|---|---|---:|---:|
| 2017-01-01 | OPEC+ first joint cut | Brent cash | 0 / −$0.39 | 0 / −0.71% |
| 2018-11-05 | Iran sanctions | Brent cash | −$0.47 | −0.66% |
| 2019-01-01 | OPEC+ cut | Brent cash | 0 / +$2.66 | 0 / +5.26% |
| 2019-09-14 | Abqaiq strike, surprise | Brent cash | +$4.34 | +7.09% |
| 2020-01-01 | Indonesia nickel ore ban, supplementary | LME cash | 0 / −$260/t | 0 / −1.86% |
| 2020-01-01 | OPEC+ additional cut | Brent cash | 0 / +$1.31 | 0 / +1.93% |
| 2020-01-18 | Libya blockade, possible leakage | Brent cash | −$0.39 | −0.61% |
| 2020-05-01 | OPEC+ pandemic cut | Brent cash | +$2.29 | +12.64% |
| 2021-02-01 | Saudi voluntary cut | Brent cash | +$2.37 | +4.29% |
| 2022-04-28 | Indonesia palm ban | Malaysian CPO | +$0.50/t | +0.034% |
| 2022-08-10 | EU coal embargo | API2 | +$16.70/t | +5.10% |
| 2022-10-01 | OPEC+ restores August quotas | Brent cash | +$4.84 | +5.44% |
| 2022-11-01 | OPEC+ cut | Brent cash | +$2.77 | +2.97% |
| 2022-12-05 | EU seaborne crude embargo | Brent cash | −$6.62 | −7.65% |
| 2023-02-05 | EU product embargo | NY ULSD | +$0.1291/gal | +4.65% |
| 2023-05-01 | OPEC+ voluntary cuts | Brent cash | −$8.41 | −10.34% |
| 2023-07-01 | Saudi voluntary cut | Brent cash | +$1.72 | +2.31% |
| 2024-01-01 | OPEC+ voluntary cuts | Brent cash | 0 / −$0.51 | 0 / −0.66% |

**Supply surprises.** On the same D−1 to D+1 clock, [ACER/Gassco notices](gas/norway_notices.csv) show TTF lower on **12/26 planned** Norwegian disruptions and **9/12 unplanned** ones. UKG gave 14/26 and 8/12. The ICE checks gave 13/26 and 9/12 on TTF and 14/26 and 9/12 on NBP. The planned observations have no advantage. We used first messages for losses of at least 30 million m³/day over January 2022 to 23 October 2026, prior-day notice still active at scheduled start versus same-day unplanned reports. Only the first in a run separated by four days or less counts. These are announced capacity losses with uncertain duration. Cash Brent rose 7.09% after the surprise Abqaiq strike. The −0.61% after the Libyan blockade is a weak contrast because occupation reports already circulated on 17 January. Same-day Russian reports with unknown advance warning stay separate.

**Freeport.** From D−1 to D+1 the two dated shutdowns point in opposite directions. Lost export demand can hurt US gas while tightening Europe. The additional four EIA flow or reporting dates illustrate timing uncertainty. None enters the score. The table uses NG=F, UKG=F and D13 M1 respectively. [Direct NGc1, NGLNMc1 and TFMBMc1](gas/direct_windows.csv) confirm the first two rows.

| Anchor | Henry Hub | UK NBP | TTF | Evidence |
|---|---:|---:|---:|---|
| 8 Jun 2022 | −3.55% | +10.51% | +6.62% | [Fire](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2022/06_16/) |
| 7 Jul 2024 | +1.08% | −5.80% | −5.24% | [Beryl shutdown](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2024/07_18/) |
| 13 Sep 2023 | −1.28% | +2.64% | +2.36% | [Nominations trough](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2023/09_21/) |
| 1 Feb 2024 | −1.00% | −3.80% | −0.47% | [Freeze repair report](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2024/02_01/) |
| 12 Apr 2024 | −4.14% | +5.17% | +6.01% | [Stratton Ridge flow near zero](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2024/04_18/) |
| 23 Jan 2025 | +1.69% | +1.51% | +2.02% | [Start of report week with power outage](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2025/01_30/) |

### 3. Chance and selection

**D13 counted 14 flat dates among 2,755 non-rises.** The [D13 code and event dates](https://github.com/mayank201181/Claudemacrotrades/tree/5205a4d9ca2bd47aacc48511af12c3b03ad902cf/research/d13) reproduce 11/13 declines. The strict comparator is **2,741/5,361** (51.1%) on the [archived front](https://raw.githubusercontent.com/AlmarchaQuentin/TTF-Gas-Balance/abdf6ed5bfc307fbbf609206d7fa2ca9528cb2e7/Gas%20Prices/db/ttf_curve_daily.csv) through 12 November 2026. Retaining only 11 May in May–June 2022 removes four hits. Dropping just the overlapping 1 June window would give 10/12.

- **Fixed rule.** In 20,000 shuffles without replacement within each calendar year, 2,047 reached seven declines from nine grouped episodes. The expected count was 4.62 and the plus-one p-value **10.24%**. The [exact annual calculation](gas/audit.json) gives 10.23%. Both condition on the observed number of events per year.
- **Gas search.** Replay [940 D13 comparisons](gas/search.csv), checking the original sample size and number of rises on each. These cover 13 windows, five price or spread definitions, event sets and pre-event return, trend, yield and volatility splits. Keep each split's observed counts by year and share random date ranks across cells. Of 940 cells, 847 have positive conditional variance. All 20,000 trials produced some absolute standardized excess at least as large as the rule's +1.596. [Search p](gas/stats.json) = **100%**, three-topic BH q = **100%**. This maximum is sensitive to the many small subgroups. The test measures the effect of choosing a direction and window. It gives no forecast probability.

### 4. Matched controls

**The advantage survives matching in the discovery sample.** Six of eight fell against 22/40 controls. The median was −2.11% versus −0.99%. For each case take the five closest same-calendar-month dates on standardized prior five-session return and 20-session log-return volatility, observed through D−1. Exclude ten sessions on each side of the D13 ledger dates and prevent overlapping outcomes within each set. There are 37 distinct controls. Belarus in June 2010 lacks an uninterrupted volatility window because 31 May has no M1 mark. [Excluding only unpriced UK bank holidays](gas/holiday_matches.csv) covers all nine cases and gives 7/9 lower versus 23/45 controls. The matched advantage survives. The most recent January example is a useful warning. TTF rose 1.70% by D+1 in 2025 while all five matches fell. [Pair distances and outcomes](gas/matches.csv) · [Formation legs](gas/formation.csv)

### 5. Fragility

Each cell reports **count lower / median % / median €/MWh**. Only D−1 to D0, +1 and +2 measure the event. Longer windows are background. The linked sample counts May–June 2022 once. EU adds 25 April and 17 June 2026. [All 126 combinations including fixed delivery](gas/fragility.csv) · [Individual December and January legs](gas/fragility_legs.csv)

| Sample | Start | D0 | D+1 | D+2 | D+3 | D+4 | D+5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| D13 (13) | D−1 | 8 / −1.33 / −0.22 | 11 / −2.33 / −2.10 | 9 / −2.12 / −0.69 | 11 / −2.91 / −1.32 | 11 / −4.68 / −1.40 | 9 / −4.96 / −1.19 |
| D13 (13) | D−5 | 6 / +2.74 / +0.93 | 5 / +2.62 / +0.58 | 6 / +1.09 / +0.19 | 6 / +0.55 / +0.10 | 8 / −1.33 / −0.29 | 9 / −1.68 / −0.74 |
| D13 (13) | D−10 | 6 / +0.37 / +0.07 | 8 / −2.03 / −0.73 | 9 / −4.54 / −1.79 | 8 / −5.06 / −1.30 | 8 / −4.69 / −1.83 | 8 / −5.70 / −1.91 |
| Grouped (9) | D−1 | 5 / −0.13 / −0.03 | 7 / −1.90 / −0.42 | 7 / −2.12 / −0.69 | 8 / −2.91 / −0.80 | 8 / −4.68 / −1.40 | 7 / −4.96 / −1.19 |
| Grouped (9) | D−5 | 4 / +4.91 / +0.93 | 3 / +2.77 / +0.58 | 3 / +2.81 / +0.53 | 3 / +1.10 / +0.24 | 5 / −0.38 / −0.17 | 6 / −1.63 / −0.37 |
| Grouped (9) | D−10 | 3 / +2.04 / +1.78 | 5 / −0.68 / −0.57 | 6 / −4.45 / −0.83 | 5 / −5.04 / −0.92 | 5 / −2.73 / −0.86 | 5 / −5.29 / −1.04 |
| Ex 2022 (6) | D−1 | 3 / +0.31 / +0.09 | 5 / −1.89 / −0.40 | 4 / −2.11 / −0.35 | 5 / −2.89 / −0.72 | 5 / −4.66 / −1.00 | 5 / −5.27 / −1.05 |
| Ex 2022 (6) | D−5 | 2 / +5.59 / +1.01 | 2 / +2.84 / +0.52 | 1 / +3.15 / +0.82 | 1 / +1.56 / +0.31 | 3 / +0.19 / −0.02 | 4 / −0.89 / −0.20 |
| Ex 2022 (6) | D−10 | 2 / +5.13 / +0.92 | 3 / +2.43 / +0.43 | 3 / +2.94 / +0.48 | 3 / +0.91 / +0.16 | 3 / +0.42 / +0.07 | 3 / +0.42 / +0.07 |
| D13 + EU (15) | D−1 | 9 / −0.48 / −0.21 | 13 / −2.77 / −1.27 | 9 / −2.10 / −0.42 | 11 / −2.88 / −0.80 | 11 / −4.08 / −1.20 | 10 / −4.31 / −0.90 |
| D13 + EU (15) | D−5 | 7 / +2.74 / +0.93 | 6 / +2.62 / +0.58 | 7 / +1.09 / +0.19 | 7 / +0.55 / +0.10 | 9 / −1.33 / −0.29 | 10 / −1.68 / −0.74 |
| D13 + EU (15) | D−10 | 8 / −3.81 / −1.74 | 10 / −3.09 / −1.70 | 10 / −4.54 / −1.79 | 10 / −5.06 / −1.30 | 10 / −4.69 / −1.83 | 9 / −5.70 / −1.91 |
| Grouped + EU (11) | D−1 | 6 / −0.13 / −0.03 | 9 / −2.33 / −0.88 | 7 / −2.10 / −0.42 | 8 / −2.88 / −0.78 | 8 / −4.08 / −1.20 | 8 / −4.31 / −0.90 |
| Grouped + EU (11) | D−5 | 5 / +4.91 / +0.93 | 4 / +2.77 / +0.58 | 4 / +2.81 / +0.53 | 4 / +1.10 / +0.24 | 6 / −0.38 / −0.17 | 7 / −1.63 / −0.37 |
| Grouped + EU (11) | D−10 | 5 / +0.37 / +0.07 | 7 / −2.03 / −0.73 | 7 / −4.45 / −0.83 | 7 / −5.04 / −0.92 | 7 / −2.73 / −0.86 | 6 / −5.29 / −1.04 |

Changing the start to D−5 takes the grouped D+1 result from 7/9 lower to **3/9**, with a positive 2.77% median. The 2026 EU stages each fell through D+1 (−2.82% and −2.98%), then moved above their D−1 levels at D+2 (+4.44% and +0.77%). The endpoint matters.

### 6. What the holder experienced

![TTF rolling returns and roll-adjusted repricing at each deadline](gas/cutoffs.svg)

**Three of the seven grouped declines had already begun by D−1** using D−10 as the start. Three of the seven had fully reversed by D+10. Neither longer comparison is attributed to the event. [Daily D−10 to D+10, with December and January legs](gas/paths.csv) · [Before, reaction, rebound](gas/response.csv) · [Excursions to D0, D+1 and D+2](gas/windows.csv)

For a decline, adverse means higher, favourable means lower. Both are nonnegative distances from D−1 in €/MWh, followed by multiples of the mean high minus low over 20 prior sessions. [ICE monthly TFMBMc1](gas/direct_windows.csv) supplies high/low data from the 2016 case, with [TFAc1](gas/ice_ranges.csv) as a second archive. The 2014 row uses [TRPC quotes and a 20-bar scale](gas/holiday_ranges.csv) omitting a blank UK bank holiday. These quotes have separate roll clocks. For 2009 and 2010 the original M1 close provides a lower bound on the excursion. Zero at closes does not exclude an intraday loss. All 13 ICE NBP event ranges are observable. Two require the holiday adjustment for their 20-bar scale.

| Cut-off | D−10 → D−1 | D−1 → D+1 | D+1 → D+10 | Adverse € / × | Favourable € / × | Roll € at D+1 |
|---|---:|---:|---:|---:|---:|---:|
| 2009-01-01 | -2.71% | -9.19% | +13.01% | 0.00 close / — | 2.70 close / — | +0.300 |
| 2010-06-21 | +10.03% | -1.88% | +8.16% | 0.00 close / — | 0.37 close / — | +0.000 |
| 2014-06-16 | -0.78% | -2.33% | -6.23% | 0.85 / 2.86 | 0.77 / 2.59 | +0.000 |
| 2016-08-09 | -10.42% | -1.37% | -9.36% | 0.15 / 0.60 | 0.25 / 1.03 | +0.000 |
| 2022-04-27 | +0.97% | -2.97% | -6.12% | 24.29 / 2.15 | 6.20 / 0.55 | +0.000 |
| 2022-05-11 | -8.03% | +8.00% | -17.45% | 16.20 / 1.52 | 7.22 / 0.68 | +0.000 |
| 2022-05-21 | -6.27% | -3.86% | -2.31% | 0.00 / 0.00 | 4.95 / 0.45 | +0.000 |
| 2022-05-31 | -6.57% | -2.77% | +13.43% | 7.76 / 0.94 | 6.39 / 0.77 | +3.307 |
| 2022-06-01 | -8.16% | -3.31% | +43.35% | 0.00 / 0.00 | 12.40 / 1.54 | +7.185 |
| 2022-06-16 | +43.35% | -2.16% | +22.51% | 28.66 / 4.34 | 9.33 / 1.41 | +0.000 |
| 2022-08-31 | +12.00% | -3.93% | -10.34% | 31.06 / 1.25 | 30.36 / 1.22 | +12.391 |
| 2024-11-16 | +15.51% | -1.90% | +6.54% | 0.85 / 0.52 | 1.75 / 1.07 | +0.000 |
| 2025-01-01 | +16.00% | +1.70% | -6.81% | 2.11 / 1.14 | 0.34 / 0.18 | +0.095 |
| 2026-04-25 EU | −3.34% | −2.82% | +6.05% | 0.98 / 0.29 | 1.85 / 0.54 | 0.000 |
| 2026-06-17 EU | −14.52% | −2.98% | +5.57% | 0.81 / 0.31 | 1.76 / 0.68 | 0.000 |

The chart holds the D+1 delivery month fixed from D−1. Roll is the new contract less the original front at D−1. On 31 August 2022 the same contract fell €22.324/MWh by D+1 and the €12.391 step up the curve reduced the reported fall to €9.933. All 13 signs survived the delivery adjustment. ICE TFMBMc1 itself fell 8/10 times where available, or 4/6 grouped. On 1 June 2022, that series fell 10.70% against 3.31% in D13. The archive and ICE have different month-end conventions.

**The NBP roll changes a sign.** From 30 August to 1 September 2022 the front rose 33.87p/therm. The [estimated September–October roll](gas/estimated_roll.csv) added 74.65p, implying an October decline of 40.78p (−7.77%). On 31 August, front open interest rose from 13,940 to 25,240, close to the prior second month's 25,090, on 3,090 contracts traded. That supports the switch. The series does not label the contract, so the split remains an estimate.

On [7,518 comparable NBP dates](gas/fixed_years.csv), 3,949 declined holding delivery fixed against 3,849 on the rotating front. The grouped count rises from 6/9 to 7/9. Combined with the other 15 votes, the advantage is only 0.6 percentage points. Even assigning all eight missing month pairs the same sign leaves the combined expected rate between 49.38% and 49.42%.

Cash Brent has no roll. The [calendar estimates](gas/estimated_roll.csv) also split ICE Brent, ICE TTF and NYMEX Henry Hub through D+2. Brent uses a separate CO2 quote only if the CO1 series agrees with both front endpoints. The TTF equivalent uses the archived curve. These estimates apply to the specified price source. No unverified ICE amount is assigned to a NYMEX proxy. Same-month zero on other futures is an assumption and missing pairs remain unknown.

**January legs.** Each starts at the final available December close. The 2008 archive has no 31 December row.

| Effective date | D−1 to last December close | From that close to D+1 | Fixed move + roll, €/MWh |
|---|---|---|---:|
| 1 Jan 2009 | 30 Dec → 30 Dec, 0.00% | 30 Dec → 5 Jan, −9.19% | −2.401 + 0.300 = −2.101 |
| 1 Jan 2025 | 31 Dec → 31 Dec, 0.00% | 31 Dec → 3 Jan, +1.70% | +0.733 + 0.095 = +0.828 |

**The hit count conceals the path.** The 16 June 2022 case finished down 2.16% yet the ICE series exposed a holder positioned for a fall to €28.66/MWh of adverse movement, 4.34 average ranges. A favourable D+1 mark alone says little about tolerable risk or whether it persisted.

### 7. The January deadline and the latest market

**1 January is an LNG import deadline. No general pipeline deadline falls on it.** Read against [Regulation (EU) 2026/261, adopted 26 January, OJ 2 February, Articles 2–4 and 13–14](https://raw.githubusercontent.com/legalize-dev/legalize-eu/f9143136bb1ca51b41c4e5e1bd5505102e0f744c/eu/96/32026R0261.md), [Article 4 text](https://raw.githubusercontent.com/lexifina/european-union-law/b3feb9e27378279cd11f6b73381b6e29ef011fcf/regulation/2026/261/art-004.md) and [Regulation 833/2014, Article 3ra](https://raw.githubusercontent.com/lexifina/european-union-law/b3feb9e27378279cd11f6b73381b6e29ef011fcf/regulation/2014/833/art-003-ra.md) in public legal archives.

| Effective date | Import class |
|---|---|
| 18 Mar 2026 | General ban unless a temporary exemption applies. |
| 25 Apr / 17 Jun 2026 | Legacy contracts of **one year or less**, LNG / pipeline respectively. |
| **1 Jan 2027** | Remaining legacy **LNG supplies over one year**. Includes Russian origin or direct or indirect export from Russia, Russian gas liquefied elsewhere and covered volumes in mixtures. Article 3ra also restricts purchase, import or transfer of Russian-origin or Russia-exported LNG and related services. |
| 30 Sep 2027 | Legacy **pipeline** contracts over one year. Also narrowly defined short-term replacements for landlocked deliveries where the original qualifying pipeline border delivery is impossible. |
| 1 Nov 2027 | Replaces 30 September only in the affected member state after a Commission decision by 15 September identifying a risk of missing the 2027 storage filling target. |

Legacy means signed **before 17 June 2025**, unchanged apart from specified reductions in quantity, price or fees, confidentiality, operational or address changes, intra-group transfers, judicial or arbitration requirements or specified landlocked national delivery changes. Quantities cannot exceed the original contracted quantities, with limited recognition of make-up quantities paid before 17 June 2025. Natural gas derivatives are excluded from the supply-contract definitions. After a declared emergency and a Commission decision, Article 13 permits suspensions for short contracts only, up to four weeks at a time. Article 14 preserves the separate LNG sanctions. Article 3ra(5)–(6) provides limited third-country transport and transfer exceptions. These confer no general permission to import into the EU. The statutes do not identify private contracts expiring on 1 January or determine cancellation, diversion or payment obligations.

**Market through 24 December 2026.** Data fetched 27 December UTC. The [storage recheck](source_check.csv) at 02:27 UTC showed the same file. Prices below are daily closes or reconstructions, with no official ICE settlement claim.

| Measure | Latest | Comparison and provenance |
|---|---:|---|
| TTF Jan 2027 | **€63.840/MWh** | [Yahoo NYMEX TTFF27.NYM](gas/sources.csv) and TTF=F both give 63.840. February TTFG27.NYM was 63.871. Jan less Feb **−€0.031**, March less May +€7.150. |
| Winter 2027/28 less summer 2027 | **−€3.310/MWh** | Estimated €51.528 less €54.838. [Delivery-hour weights](gas/seasonal.csv) using [CME via TradingView](https://github.com/c6npvbbvp9-creator/cvu_futures/tree/d00a5b98119e5ee94ba5b76dae67ea29dffdff5f) monthly closes. [25–26 Dec collections](gas/strip_check.csv) match four 24 Dec outright closes within €0.002 and contain no fallback rows. The workbook has a generic USD header. EUR is inferred from the matching EUR contracts. The continuous seasonal archive ends 12 November. |
| EU storage | **54.74%**, 619.88 TWh | [GIE/AGSI public aggregate](https://github.com/yieldchaser/Supply-Demand-Flows/tree/ab41abe2a8046fe4976932f4277548a8a98a3b16/data/curated) for gas day 24 Dec, **18.31 percentage points below** the [same-date 2021–25 mean](gas/storage.csv) of 73.05%. |
| Month to date | **−25.62%, −€21.991** | 30 Nov close of 85.831 to 24 Dec, 18 sessions in the same January delivery, zero roll. [Eight complete prior episodes](gas/runup.csv) had a median −4.40% / −€0.893 in their last 18 sessions to D−1. None fell as much. Belarus was incomplete. |
| D13 December convention | **−23.76%, −€19.897** | 1 Dec close of 83.737 to 24 Dec, 17 sessions. The eight comparable lead-ins had a +3.10% median and none fell this much. |

**Why D.** The original 11/13, the matched advantage and the two recent D+1 declines still favour the historical pattern. The fresh rate falls to 35% against 48.1%. Longer NBP history almost closes that gap. One estimated roll changes the sign of the alternative comparison. The grouped annual test misses even 10% and no search or joint significance survives. The December fall is larger than any measured lead-in, with several sessions left before implementation. The price path already differs from those analogues. A holder faces both a substantial storage shortfall and the possibility that the known restriction is already reflected in the price. Neither the sign nor the size of the next two closes follows reliably from the calendar.

[Reproduction, data limitations and ledger guide](gas/README.md)

## 3 · Equity leadership after a strong-dollar December | C

### 1. Prior research

No study below validates the December DXY threshold. The closest published test uses equity-index momentum portfolios.

- [Asness, Moskowitz & Pedersen (2013)](https://www.aqr.com/Insights/Research/Journal-Article/Value-and-Momentum-Everywhere) find momentum across markets, including country indices. Their published equity portfolios allow a January comparison.
- [Moskowitz, Ooi & Pedersen (2012)](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum) test the direction of each index’s own trend. Their equity factor checks a different form of momentum.
- [Keloharju, Linnainmaa & Nyberg (NBER 20815)](https://www.nber.org/papers/w20815) find seasonality in international index returns tied to common factors.
- [Poterba & Weisbenner (1998)](https://www.nber.org/papers/w6616) link US tax-loss incentives to the turn of the year. Tax regimes differ across markets.
- [Hofmann & Park (2020)](https://www.bis.org/publ/qtrpdf/r_qt2012b.htm) document emerging-market growth risk after dollar strength. That leaves the cross-country ranking question open.

### 2. Fresh evidence

“Above” means the last December DXY close exceeded the mean of its last 50 closes, including that one. A reversal means a negative **winners less losers** return. For January *y*, the last local December close of *y−2* to the last December close of *y−1* sets ranks. That second close to the twentieth subsequent local close measures performance. An equal-weight basket holds the integer part of one third of eligible names on each side. If any selected name lacks a complete window, the year drops out. AQR uses the full calendar month.

| Evidence | Complete Januaries | Above average | At or below | All | Median spread, above / all, pp |
|---|---|---:|---:|---:|---:|
| D13 local indices | 1998–2026 | **9/10** | 4/15 | **13/25** | −1.30 / −0.44 |
| Local before 1995, ≥6 names | 1989–93 | 2/3 | 0/1 | 2/4 | −1.26 / +0.12 |
| Local before 1995, ≥3 names | 1986–93 | 2/3 | 2/4 | 4/7 | −1.26 / −1.26 |
| USD ranks and returns | 1998–2026 | 7/10 | 3/14 | 10/24 | −2.37 / +0.36 |
| **Country ETFs** | 1998–2026 | **6/13** | 7/16 | **13/29** | **+1.02 / +0.57** |
| Fed broad dollar, local returns | 1998–2026 | 8/9 | 5/16 | 13/25 | −1.09 / −0.44 |
| AQR equity-index thirds | 1986–2025 | 10/20 | 7/20 | 17/40 | −0.31 / +0.74 |
| AQR rank-weighted momentum | 1986–2025 | 12/20 | 8/20 | 20/40 | −0.46 / −0.11 |
| AQR equity-index own trend¹ | 1986–2026 | 9/20 | 6/21 | 15/41 | +0.71 / +3.36 |

**The ETF result barely clears the direction test.** Only one complete low-dollar year before 1995 had six or more names. The [precommitted fallback](protocol.md) therefore uses country ETFs. Their reversal rate rose from 44.83% overall to 46.15% following a strong dollar. That 1.33 percentage point difference counts as agreement by the specified rule. The median ETF spread still favoured winners by 1.02 points. The 95% exact interval on 6/13 spans 19.2%–74.9%.

- **Before 1995.** A separate [available-close check](equity/early_counts.csv) keeps the six-name floor and uses every dated close on the same roster. [Nikkei’s daily lists](equity/early_sources.csv) restore Saturday sessions and December endpoints. Other markets may still miss dates. For 1988–94, winners lagged in **3/4** high-dollar years against **4/7** overall. The median spreads were −2.20 and −0.45 points. This supports the sign, with only four high-dollar observations. [Disputed days](equity/early_disputed.csv) include 29 Jan 1990 in Singapore. If it traded, its unknown close would have needed to fall below about 1,253.08 to turn that year into a hit. The next observed print was 1,518.10. [Legs and blank dates](equity/early_members.csv) · [Annual extremes and ranges](equity/early_events.csv)
- **Conversion and ETFs.** USD ranks and returns use official FX references dated on or before each local date, up to five calendar days old. That clock can lag the market. The ETF panel uses USD adjusted closes for 36 single-country iShares funds, subject to survivorship. Seventeen began in March 1996, making January 1998 the earliest possible full-year comparison.
- **Dollar and momentum.** The [Fed’s broad dollar](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip) uses the legacy series before 2006, with no mixed average. [AQR’s index thirds](https://www.aqr.com/Insights/Datasets/Value-and-Momentum-Everywhere-Portfolios-Monthly) cover up to 18 developed markets, skip the most recent month in the sort and measure full January. The [rank factor](https://www.aqr.com/Insights/Datasets/Value-and-Momentum-Everywhere-Factors-Monthly) and ¹[own-trend factor](https://www.aqr.com/Insights/Datasets/Time-Series-Momentum-Factors-Monthly) have different weights and exposures. For own trend the hit is a negative factor return. The monthly files contain no intramonth paths or separate roll effects. Local cash indices and ETFs require no contract switch.
- The same years and countries recur across checks. [One row per year and panel](equity/events.csv) · [Dated formation and forward legs](equity/members.csv) · [Inputs and hashes](equity/sources.csv).
- The date ranges show the first and last complete observations with a dollar reading. D13 considered 1995–2026. Seven baskets were incomplete, six of them in high-dollar years. [Replication counts and intervals](equity/replications.csv)

### 3. Chance

| Test | Result |
|---|---:|
| At least nine reversals in ten, 20,000 shuffles + identity | 59 / 20,001 = **0.295%** |
| Exact check, drawing ten from 25 with 13 reversals | 0.271% |
| Either tail across 1,424 variable comparisons | 19,246 / 20,001 = **96.225%** |
| Conservative bound across 1,880 D13 table rows, two directions | 100% |
| Three-topic Benjamini–Hochberg q | **100%** |

The one-sided test moves the DXY labels among 25 eligible Januaries, retaining ten high years. The replay uses the same random year orderings across D13’s five asset classes, January, July and pooled months, horizons, regime cutoffs, asset filters and pre-event splits. It counts either direction whenever the smallest tail is as rare as the original. Within a given year the names move together. The original scan did not publish every individual monthly mask. The replay therefore approximates the research choices, and no adjustment here covers the selection among ten topics. [Searched cells](equity/search.csv) · [Frozen method](equity/methods.md) · [Joint 10% test](decisions.csv).

**Both statistical hurdles fail.** Only 58 random orderings matched the fixed result, yet 19,245 produced a comparison at least as extreme somewhere in the search. That misses 5% before applying the 10% false-discovery rule. The broad-dollar substitution still gives 8/9, but shares the same index history. A holder of last year’s laggards has little basis to treat 9/10 as a forecast. Neither adjusted number estimates the probability that the idea is false.

### 4. Matched Januaries

[Minimum-distance pairing](equity/matched.csv) assigned each high-dollar January a distinct control from the 15 remaining years. It used the prior calendar year’s MSCI World USD return, the gap between annual winner and loser returns, and December’s final VIX level, all standardized before measuring distance.

| Metric | High DXY | Matched controls | All controls |
|---|---:|---:|---:|
| Reversals by local close 20 | **9/10** | **2/10** | 4/15 |
| Mean prior world return | +8.67% | +15.78% | +8.57% |
| Mean formation spread | 35.56 pp | 30.25 pp | 28.00 pp |
| Mean VIX | 18.86 | 17.12 | 19.33 |

Eight pairs reversed only on the high-dollar side and one only on the control side. The one-sided paired sign test is 1.95% before allowing for selection. [Balance](equity/balance.csv) improved on rank dispersion but worsened on prior world performance and VIX. World returns still differed by 7.11 points, or 0.39 standard deviations. This passes the frequency comparison and leaves the dollar’s independent contribution unresolved.

**The size of the dollar effect depends on the control weights.** Giving the 15 other years [nonnegative weights](equity/control_balance.csv) that exactly match the three strong-dollar group averages raises their reversal frequency from 20% in the original pairs to **44.7%**, against 90% after a strong dollar. These weights use only information known before January and spread exposure as evenly as the constraints allow. The effective control count falls to 7.3.

Only 2011, 2022 and 2025 among the ten cases have a combination of prior world return, dispersion and VIX that a weighted average of the other 15 years can reproduce individually. Even the three group means can be matched using only reversal years or only non-reversal years if one chooses weights with hindsight. Those extremes illustrate the [limits of matching](equity/supplements.md). The frequency advantage survives mean balancing. Seven years cannot be matched exactly, even by combining control years. That leaves room for other explanations.

### 5. Fragility

Each entry counts years in which winners lagged. The columns use the number of DXY closes in the trailing mean including that December close. The last column drops the dollar test. Only the bold cell enters the fixed-rule test. [All 80 combinations with mean and median spreads](equity/fragility.csv)

| Names per side | Local exit | 20 | 50 | 100 | 200 | All |
|---|---|---:|---:|---:|---:|---:|
| Third | 5 | 5/9 | 6/10 | 5/9 | 5/9 | 11/26 |
| Third | 10 | 4/9 | 6/10 | 5/9 | 6/9 | 11/26 |
| Third | 15 | 5/9 | 8/10 | 6/9 | 6/9 | 13/25 |
| Third | 20 | 6/9 | **9/10** | 7/9 | 7/9 | 13/25 |
| Third | Last January close | 3/7 | 6/8 | 4/7 | 3/6 | 10/22 |
| 3 | 5 | 7/11 | 8/12 | 7/11 | 7/11 | 12/28 |
| 3 | 10 | 6/11 | 8/12 | 7/11 | 7/11 | 12/28 |
| 3 | 15 | 6/11 | 8/12 | 6/11 | 6/11 | 15/27 |
| 3 | 20 | 7/11 | 9/12 | 8/11 | 8/11 | 17/27 |
| 3 | Last January close | 7/10 | 9/11 | 8/10 | 7/9 | 15/25 |
| 5 | 5 | 5/10 | 6/11 | 5/10 | 5/10 | 11/27 |
| 5 | 10 | 6/10 | 6/11 | 5/10 | 6/10 | 11/27 |
| 5 | 15 | 6/10 | 8/11 | 6/10 | 6/10 | 14/26 |
| 5 | 20 | 7/10 | 9/11 | 8/10 | 8/10 | 15/26 |
| 5 | Last January close | 4/8 | 6/9 | 4/8 | 3/7 | 8/23 |
| 7 | 5 | 5/9 | 7/10 | 6/9 | 6/9 | 12/26 |
| 7 | 10 | 6/9 | 7/10 | 7/9 | 7/9 | 15/26 |
| 7 | 15 | 5/9 | 8/10 | 6/9 | 6/9 | 12/25 |
| 7 | 20 | 6/9 | 9/10 | 8/9 | 8/9 | 14/25 |
| 7 | Last January close | 2/7 | 5/8 | 4/7 | 3/6 | 8/22 |

Removing each high-dollar January leaves 8/9 or 9/9 reversals. Removing any other year leaves 9/10. The corresponding unconditional rates are 12/24 or 13/24. [All 25 omissions](equity/leave_one_out.csv)

Timing matters. The frozen third produced 6/10 by local close 10 and 9/10 by close 20. **Every one of the ten high-dollar baskets had a February exit somewhere.** Using each market’s last January close instead gives 6/8 against 10/22 overall under D13’s freshness rule. The calendar checks below are separate from this grid.

**Five of the six missing high-dollar years also reversed.** A separate [calendar audit](equity/calendar_audit.csv) gives **14/16 against 19/32** by close 20, with a median high-dollar spread of −1.66 points. Winners lagged in 1995, 1996, 2000, 2012 and 2015. They led by 0.53 points in 1997. The only omitted low-dollar January, 2001, also reversed. Excluding 2000 entirely gives 13/15 against 18/31. These historical repairs leave the original matched sample, shuffles and grade unchanged.

- On D13’s original 25 years, the [calendar reconstruction](equity/calendar_counts.csv) gives **8/10 against 13/25** at January-end. Including all seven omitted years gives **12/16 against 18/32**. The gap between strong-dollar years and all years is smaller at January-end. [Nikkei and TWSE](equity/calendar_sources.csv) supply actual sessions including omitted Taiwan Saturdays. The Shanghai calendar and public price records explain long holiday gaps. Two archived series supply the missing Euro Stoxx marks and dated OHLCV covers 2 Jan 2012 in France and Brazil.
- Six dates lack exchange confirmation. The alternate paths treat 2 Jan 1995 in Paris, 2 Jan 1997 in Singapore, 3 Jan 2000 in Zurich and 3, 7 and 10 Jan 2000 in Jakarta as closed. Counting each as open or closed in [all within-year combinations](equity/calendar_scenarios.csv) leaves every sign intact. In 2000 the spread ranges from −8.26 to −6.93 points. These scenarios test the sign at exit. They cannot establish intraperiod extremes on a missing date. [Alternate legs](equity/calendar_members.csv) · [Source qualifications and commands](equity/supplements.md)

### 6. The path

For a holder exposed to laggards catching up, the adverse move is the most the winners led and the favourable move is the most they trailed. Both start at zero and use equal local session numbers. The final column uses the original winners-minus-losers sign. All moves are in percentage points. Multiples divide by the combined range of the two legs over the 20 sessions through entry.

| January | Last market out | Worst adverse, pp | Best favourable, pp | 20-day scale, pp | Adverse magnitude × | Favourable × | Final spread, pp |
|---|---|---:|---:|---:|---:|---:|---:|
| 1998 | 4 Feb | −3.87 | +6.38 | ≥3.875 | ≤1.00 | ≤1.65 | −5.31 |
| 2002 | 1 Feb | **−7.17** | 0.00 | 3.67 | 1.95 | 0.00 | **+5.26** |
| 2006 | 9 Feb | 0.00 | +3.15 | 2.03 | 0.00 | 1.55 | −0.44 |
| 2008 | 1 Feb | −5.16 | +3.09 | 3.38 | 1.53 | 0.91 | −1.09 |
| 2010 | 1 Feb | −0.46 | +2.32 | ≥2.406 | ≤0.19 | ≤0.97 | −0.53 |
| 2011 | 1 Feb | 0.00 | +3.72 | 2.03 | 0.00 | 1.83 | −3.28 |
| 2016 | 1 Feb | 0.00 | +4.92 | 2.83 | 0.00 | 1.74 | −4.80 |
| 2017 | 6 Feb | −0.33 | +1.19 | 1.86 | 0.18 | 0.64 | −0.98 |
| 2022 | 8 Feb | −1.88 | +4.23 | 2.20 | 0.86 | 1.92 | −1.51 |
| 2025 | 7 Feb | −0.40 | +2.89 | 2.09 | 0.19 | 1.39 | −1.81 |

- **The 2008 hit went 5.16 points the wrong way by session seven.** In 2002, the only miss, leaders went 7.17 points ahead by session 18 and finished 5.26 points ahead. The holder’s exposure can be much larger than the eventual relative return.
- A spread across venues has no single observed daily high or low. The scale sums the two baskets’ mean high–low ranges, each weighted at the December close. Missing bars can only raise that scale above its known contribution, so the two bounded rows show **ceilings** on absolute multiples. ASX 200 in 1997 is close-only. Euro Stoxx 50 and SMI have repeated closes on 24 and 31 Dec 2009. One secondary record gives 2,964.96 for Euro Stoxx on 31 Dec versus D13’s 2,966.24. The frozen comparison retains the latter. Two [public archives](equity/range_sources.csv) agree on the missing 20 Dec 2010 Shanghai bar used for the 2011 scale.
- [Session paths](equity/paths.csv) · [Extremes and session numbers](equity/excursions.csv) · [Constituents in native units](equity/leg_excursions.csv) · [Range checks and separate close-to-close scale](equity/range_support.csv) · [Missing bars](equity/range_gaps.csv). The early panel includes the smaller baskets. [Reconstructed cases](equity/calendar_audit.csv) and [pre-1995 rechecks](equity/early_events.csv) have their own extremes and ranges. The broad-dollar test reuses D13’s paths. USD range checks hold the daily FX reference constant within each session.

![Local return paths and country-index replications](equity/equity.png)

### 7. Provisional 2026 ranks and the dollar threshold

From the last local December 2025 close to the date shown. The six leaders and six laggards may change. [All twenty with start dates](equity/current.csv)

| Rank | Leader | 2026 | Dec close | Rank | Laggard | 2026 | Dec close |
|---:|---|---:|---:|---:|---|---:|---:|
| 1 | TAIEX | +31.34% | 24 | 15 | ASX 200 | +3.59% | 24 |
| 2 | KOSPI | +24.495% | 24 | 16 | CAC 40 | +2.86% | 24 |
| 3 | Nikkei 225 | +19.68% | 25 | 17 | Nifty | −3.25% | 24 |
| 4 | SMI | +13.74% | 23 | 18 | Shanghai | −10.36% | 25 |
| 5 | TSX | +11.82% | 24 | 19 | Hang Seng | −11.44% | 24 |
| 6 | FTSE 100 | +10.14% | 24 | 20 | Jakarta | −39.99% | 23 |

Bovespa at +3.64% and ASX 200 at +3.59% are only about five basis points apart at the cutoff. Re-rank after the final local December closes. The next 20 local sessions start from those final closes.

**DXY closed 24 Dec 2026 at 106.06**, 2.3738 points or 2.289% above the 50-close average of 103.6862. Because the last close enters that mean, the rule is off on 31 Dec if and only if

`DXY₃₁ ≤ (4,776.760025 + DXY₂₈ + DXY₂₉ + DXY₃₀) / 49`

assuming all three intervening sessions print. The constant is the sum of the latest 46 closes. Three unchanged closes imply a threshold near **103.97837**. At two decimals 103.97 switches off and 103.98 stays on. Changing any one intervening mark by one point moves the boundary by 1/49 point. [Unrounded calculation](equity/stats.json) · [Dollar history](equity/dollar.csv) · [Methods](equity/methods.md) · [Reproduction](equity/supplements.md)
