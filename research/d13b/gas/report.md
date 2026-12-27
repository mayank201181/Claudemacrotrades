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

**Longer NBP history changes the UK result.** [ICE UK NBP monthly front, NGLNMc1](direct_sources.csv) confirms 2/5 grouped declines since 2017 and adds four earlier declines. That gives [6/9 grouped and 10/13 ungrouped](direct_results.csv), against 3,852/7,526 normally. Substituting ICE for UKG in the combined test gives **11/24 (45.8%) versus 48.9% expected**. [Keeping the same NBP delivery](fixed_nbp.json) adds one decline in August 2022. The combined result then **barely agrees, 12/24 versus 49.4%**. The UK evidence depends on both the sample period and the roll. The grade uses the rotating front specified before the [longer history](audit.json) was located.

D0 is the first price session on or after the stated deadline. Compare the D+1 close with D−1, the last close before D0. A notice dated at least one calendar day earlier qualifies, even after the close. For 1 January 2009, the Reuters notice on 31 December came after the final 30 December archive mark. A holder could experience the measured move without being able to enter at that price on the news. Outcomes and controls exclude incomplete price windows. [One row per cut-off, all price sources](all_cutoffs.csv) · [Dated implementation sources](../cutoff_evidence.csv) · [Asset-level ledger and D0 to D+2](ledger.csv) · [Source receipts](sources.csv)

| Fresh comparison | Lower by D+1 | Same market on all comparable dates |
|---|---:|---:|
| NYMEX UKG front, same grouped Russian cuts | 2/5 | 1,135/2,282 (49.7%) |
| Brent spot, OPEC+ including Saudi voluntary steps | 3/10 | 2,550/5,377 (47.4%) |
| Brent spot, Iran sanctions and EU crude embargo | 2/2 | 2,550/5,377 (47.4%) |
| USD Malaysian palm, API2 coal, NY heating oil | 0/3 | 46.7%, 48.7%, 48.5% respectively |

- The [NYMEX UKG contract map](https://github.com/c6npvbbvp9-creator/cvu_futures/tree/d00a5b98119e5ee94ba5b76dae67ea29dffdff5f) and [January contract check](strip_check.csv) identify UKG=F as the UK NBP calendar-month series. The separate Yahoo NBP=F series lacks currency metadata and is excluded from scoring. UKG starts in October 2017. Counting all nine observable dates gives 5/9 declines, including three of the four linked repeats. UKG is a different market exposed to the same news. UKG and ICE NBP agree at both endpoints of the five grouped windows they share. On ICE the August 2022 event crosses expiry, while the January 2025 window is already in February delivery under the calendar estimate.
- Brent uses [EIA Europe cash assessments](https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls), so the frequent first-of-month decisions avoid an expiry jump. ICE Brent LCOc1 fell on 4/12 of these dates versus 5/12 on cash. BZ=F is another check. NY heating oil represents a global products embargo imperfectly. API2 is CIF Amsterdam–Rotterdam–Antwerp. The palm increase was just 0.034%. The OPEC+ dates cover the listed initial or deeper cuts, including the April 2023 voluntary announcements. The ledger dates the initial reports to 2 April and EIA records the plans on 3 April. The exercise does not assume quotas were fully binding. A [delay to planned increases](https://www.eia.gov/outlooks/steo/archives/dec24.pdf), a [partial unwind](https://www.eia.gov/outlooks/steo/archives/apr25.pdf) and a [hold in Q1 2026](https://www.eia.gov/outlooks/steo/archives/dec25.pdf) do not count as new reductions.
- Indonesia’s [nickel ore ban](https://raw.githubusercontent.com/legalize-dev/legalize-eu/f9143136bb1ca51b41c4e5e1bd5505102e0f744c/eu/c5/32022R0433.md) took full effect on 1 January 2020 (recitals 411–12). The first notice is less certain. The [dated evidence](../cutoff_evidence.csv) places it in late August or early September 2019. From the 31 December close through 3 January, [LME cash fell $260/t (−1.86%) and three-month −2.06%](nickel_windows.csv). [MCX fell 3.52% through 2 January](nickel_path.csv) on its own calendar. The original ETC proxy fell 2.56%. Direct data were located after freezing the score and this date coincided with an OPEC+ cut, so none adds a vote.

**Other commodities by effective date.** Changes from D−1 to D+1 use each market's own sessions. For January starts the December leg is zero at the last available close and the second figure runs from that mark to D+1. [Notice dates and implementation evidence](../cutoff_evidence.csv) · [Daily paths](paths.csv)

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

**Supply surprises.** On the same D−1 to D+1 clock, [ACER/Gassco notices](norway_notices.csv) show TTF lower on **12/26 planned** Norwegian disruptions and **9/12 unplanned** ones. UKG gave 14/26 and 8/12. The ICE checks gave 13/26 and 9/12 on TTF and 14/26 and 9/12 on NBP. The planned observations have no advantage. We used first messages for losses of at least 30 million m³/day over January 2022 to 23 October 2026, prior-day notice still active at scheduled start versus same-day unplanned reports. Only the first in a run separated by four days or less counts. These are announced capacity losses with uncertain duration. Cash Brent rose 7.09% after the surprise Abqaiq strike. The −0.61% after the Libyan blockade is a weak contrast because occupation reports already circulated on 17 January. Same-day Russian reports with unknown advance warning stay separate.

**Freeport.** From D−1 to D+1 the two dated shutdowns point in opposite directions. Lost export demand can hurt US gas while tightening Europe. The additional four EIA flow or reporting dates illustrate timing uncertainty. None enters the score. The table uses NG=F, UKG=F and D13 M1 respectively. [Direct NGc1, NGLNMc1 and TFMBMc1](direct_windows.csv) confirm the first two rows.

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

- **Fixed rule.** In 20,000 shuffles without replacement within each calendar year, 2,047 reached seven declines from nine grouped episodes. The expected count was 4.62 and the plus-one p-value **10.24%**. The [exact annual calculation](audit.json) gives 10.23%. Both condition on the observed number of events per year.
- **Gas search.** Replay [940 D13 comparisons](search.csv), checking the original sample size and number of rises on each. These cover 13 windows, five price or spread definitions, event sets and pre-event return, trend, yield and volatility splits. Keep each split's observed counts by year and share random date ranks across cells. Of 940 cells, 847 have positive conditional variance. All 20,000 trials produced some absolute standardized excess at least as large as the rule's +1.596. [Search p](stats.json) = **100%**, three-topic BH q = **100%**. This maximum is sensitive to the many small subgroups. The test measures the effect of choosing a direction and window. It gives no forecast probability.

### 4. Matched controls

**The advantage survives matching in the discovery sample.** Six of eight fell against 22/40 controls. The median was −2.11% versus −0.99%. For each case take the five closest same-calendar-month dates on standardized prior five-session return and 20-session log-return volatility, observed through D−1. Exclude ten sessions on each side of the D13 ledger dates and prevent overlapping outcomes within each set. There are 37 distinct controls. Belarus in June 2010 lacks an uninterrupted volatility window because 31 May has no M1 mark. [Excluding only unpriced UK bank holidays](holiday_matches.csv) covers all nine cases and gives 7/9 lower versus 23/45 controls. The matched advantage survives. The most recent January example is a useful warning. TTF rose 1.70% by D+1 in 2025 while all five matches fell. [Pair distances and outcomes](matches.csv) · [Formation legs](formation.csv)

### 5. Fragility

Each cell reports **count lower / median % / median €/MWh**. Only D−1 to D0, +1 and +2 measure the event. Longer windows are background. The linked sample counts May–June 2022 once. EU adds 25 April and 17 June 2026. [All 126 combinations including fixed delivery](fragility.csv) · [Individual December and January legs](fragility_legs.csv)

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

![TTF rolling returns and roll-adjusted repricing at each deadline](cutoffs.svg)

**Three of the seven grouped declines had already begun by D−1** using D−10 as the start. Three of the seven had fully reversed by D+10. Neither longer comparison is attributed to the event. [Daily D−10 to D+10, with December and January legs](paths.csv) · [Before, reaction, rebound](response.csv) · [Excursions to D0, D+1 and D+2](windows.csv)

For a decline, adverse means higher, favourable means lower. Both are nonnegative distances from D−1 in €/MWh, followed by multiples of the mean high minus low over 20 prior sessions. [ICE monthly TFMBMc1](direct_windows.csv) supplies high/low data from the 2016 case, with [TFAc1](ice_ranges.csv) as a second archive. The 2014 row uses [TRPC quotes and a 20-bar scale](holiday_ranges.csv) omitting a blank UK bank holiday. These quotes have separate roll clocks. For 2009 and 2010 the original M1 close provides a lower bound on the excursion. Zero at closes does not exclude an intraday loss. All 13 ICE NBP event ranges are observable. Two require the holiday adjustment for their 20-bar scale.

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

**The NBP roll changes a sign.** From 30 August to 1 September 2022 the front rose 33.87p/therm. The [estimated September–October roll](estimated_roll.csv) added 74.65p, implying an October decline of 40.78p (−7.77%). On 31 August, front open interest rose from 13,940 to 25,240, close to the prior second month's 25,090, on 3,090 contracts traded. That supports the switch. The series does not label the contract, so the split remains an estimate.

On [7,518 comparable NBP dates](fixed_years.csv), 3,949 declined holding delivery fixed against 3,849 on the rotating front. The grouped count rises from 6/9 to 7/9. Combined with the other 15 votes, the advantage is only 0.6 percentage points. Even assigning all eight missing month pairs the same sign leaves the combined expected rate between 49.38% and 49.42%.

Cash Brent has no roll. The [calendar estimates](estimated_roll.csv) also split ICE Brent, ICE TTF and NYMEX Henry Hub through D+2. Brent uses a separate CO2 quote only if the CO1 series agrees with both front endpoints. The TTF equivalent uses the archived curve. These estimates apply to the specified price source. No unverified ICE amount is assigned to a NYMEX proxy. Same-month zero on other futures is an assumption and missing pairs remain unknown.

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

**Market through 24 December 2026.** Data fetched 27 December UTC. The [storage recheck](../source_check.csv) at 02:27 UTC showed the same file. Prices below are daily closes or reconstructions, with no official ICE settlement claim.

| Measure | Latest | Comparison and provenance |
|---|---:|---|
| TTF Jan 2027 | **€63.840/MWh** | [Yahoo NYMEX TTFF27.NYM](sources.csv) and TTF=F both give 63.840. February TTFG27.NYM was 63.871. Jan less Feb **−€0.031**, March less May +€7.150. |
| Winter 2027/28 less summer 2027 | **−€3.310/MWh** | Estimated €51.528 less €54.838. [Delivery-hour weights](seasonal.csv) using [CME via TradingView](https://github.com/c6npvbbvp9-creator/cvu_futures/tree/d00a5b98119e5ee94ba5b76dae67ea29dffdff5f) monthly closes. [25–26 Dec collections](strip_check.csv) match four 24 Dec outright closes within €0.002 and contain no fallback rows. The workbook has a generic USD header. EUR is inferred from the matching EUR contracts. The continuous seasonal archive ends 12 November. |
| EU storage | **54.74%**, 619.88 TWh | [GIE/AGSI public aggregate](https://github.com/yieldchaser/Supply-Demand-Flows/tree/ab41abe2a8046fe4976932f4277548a8a98a3b16/data/curated) for gas day 24 Dec, **18.31 percentage points below** the [same-date 2021–25 mean](storage.csv) of 73.05%. |
| Month to date | **−25.62%, −€21.991** | 30 Nov close of 85.831 to 24 Dec, 18 sessions in the same January delivery, zero roll. [Eight complete prior episodes](runup.csv) had a median −4.40% / −€0.893 in their last 18 sessions to D−1. None fell as much. Belarus was incomplete. |
| D13 December convention | **−23.76%, −€19.897** | 1 Dec close of 83.737 to 24 Dec, 17 sessions. The eight comparable lead-ins had a +3.10% median and none fell this much. |

**Why D.** The original 11/13, the matched advantage and the two recent D+1 declines still favour the historical pattern. The fresh rate falls to 35% against 48.1%. Longer NBP history almost closes that gap. One estimated roll changes the sign of the alternative comparison. The grouped annual test misses even 10% and no search or joint significance survives. The December fall is larger than any measured lead-in, with several sessions left before implementation. The price path already differs from those analogues. A holder faces both a substantial storage shortfall and the possibility that the known restriction is already reflected in the price. Neither the sign nor the size of the next two closes follows reliably from the calendar.

[Reproduction, data limitations and ledger guide](README.md)
