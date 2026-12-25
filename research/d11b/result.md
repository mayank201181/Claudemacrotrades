# Grade D · Treasury futures | confirmation of an idea selected from nine topics

**The original result survives a tradable entry.** ZN fell in 7/8 episodes over ten settlements, with median changes of −0.867 points in ZN and +11.5 bp in 10y yields.<br>
**The direction reverses in fresh evidence.** ZN fell in 8/25 non-overlapping episodes, with a median of +0.500 points. Excluding the historical backfill gives 7/21 and +0.375.<br>
**The original calendar was unusual.** The joint chance frequency was 0.83% fixed and 2.48% across six choices. The fresh sample scored 92.41% in the same direction.

## 1 · Does the result survive the publication delay?

<!-- entry -->

| Entry and price series | ZN lower | Median pts | All dates lower | All median pts | 10y up | Median bp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D11 nearby, publication | 7/8 (87.5%) | −0.836 | 416/817 (50.9%) | −0.031 | 6/8 | +9.5 |
| Adjusted, publication | 7/8 (87.5%) | −0.836 | 407/824 (49.4%) | +0.016 | 6/8 | +9.5 |
| **Adjusted, next settlement** | 7/8 (87.5%) | −0.867 | 405/836 (48.4%) | +0.023 | 7/8 | +11.5 |

<!-- /entry -->

<!-- dates -->

| Positions | Released | Pub pts | Pub bp | Next entry | Exit +10 | Next pts | Next bp |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2014-10-14 | 2014-10-17 | −1.281 | +13 | 2014-10-20 | 2014-11-03 | −1.547 | +16 |
| 2015-04-07 | 2015-04-10 | +0.578 | −3 | 2015-04-13 | 2015-04-27 | +0.328 | 0 |
| 2018-04-03 | 2018-04-06 | −1.469 | +19 | 2018-04-09 | 2018-04-23 | −1.578 | +20 |
| 2019-06-18 | 2019-06-21 | −0.016 | −2 | 2019-06-24 | 2019-07-09 | −0.641 | +5 |
| 2023-01-17 | 2023-01-20 | −0.641 | +5 | 2023-01-23 | 2023-02-06 | −1.188 | +11 |
| 2023-12-26 | 2023-12-29 | −1.047 | +19 | 2024-01-02 | 2024-01-17 | −0.875 | +15 |
| 2024-07-30 | 2024-08-02 | −1.031 | +9 | 2024-08-05 | 2024-08-19 | −0.859 | +8 |
| 2025-07-29 | 2025-08-01 | −0.609 | +10 | 2025-08-04 | 2025-08-18 | −0.859 | +12 |

<!-- /dates -->

- **Rule fixed in [7660147](https://github.com/mayank201181/Claudemacrotrades/commit/76601472728daa12394abf59ff0a77e628643a9b) before calculation.** In futures-only TFF 043602, leveraged-fund longs less shorts divided by that report’s OI must be negative and strictly below every earlier observation within three calendar years. Suppress any repeat inside 12 report weeks, including repeats of skipped records. A tie at exit misses.
- The [D11 scan](https://github.com/mayank201181/Claudemacrotrades/pull/995) used the release-day mark, which generally precedes the CFTC report. The test enters at the **first subsequent settlement**, then counts ten more. All eight entry-to-exit pairs stay in one delivery. The original 7/8 survives both the roll correction and the delay.
- All-date denominators cover the same 840 releases from 3 Dec 2010 through 23 Dec 2026, with prices through **24 Dec 2026, New York**. Four +10 windows are immature. Twelve other releases lack a same-day settlement. D11’s nearby tape has additional gaps. The adjusted series restores missing settlements and removes holiday carries.
- Yield moves use the same two dates as ZN. The 10y constant-maturity yield rose on 391/796 dates with both cash marks at next entry. Cash and futures fix at different times.

## 2 · Does it transfer to earlier reports and other maturities?

<!-- fresh -->

| Signal | ZN base | ZN lower | ZN pts | 10y up | 10y bp | Own lower | Own pts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ZN · Early 10y · 043602 | 25/76 | 0/2 (0.0%) | +0.625 | 1/2 | −0.5 | 0/2 | +0.625 |
| ZT · 2y · 042601 | 430/912 | 4/10 (40.0%) | +0.320 | 5/10 | −1.5 | 3/10 | +0.023 |
| ZF · 5y · 044601 | 430/912 | 2/7 (28.6%) | +0.375 | 2/6 | −4.5 | 2/7 | +0.273 |
| TN · Ultra 10y · 043607 | 209/404 | 1/4 (25.0%) | +1.062 | 1/4 | −16.0 | 0/3 | +1.484 |
| ZB · Bond · 020601 | 430/912 | 2/5 (40.0%) | +0.203 | 1/4 | −2.5 | 3/5 | −0.344 |
| UB · Ultra bond · 020604 | 359/718 | 0/3 (0.0%) | +0.609 | 0/3 | −3.0 | 3/3 | −0.219 |
| All fresh starts | — | 9/31 (29.0%) | +0.594 | 10/29 | −3.0 | 11/30 | +0.047 |
| Pooled, ten sessions | — | 8/26 (30.8%) | +0.438 | 9/24 | −3.0 | 9/25 | +0.047 |
| **Pooled, no D11 overlap** | — | 8/25 (32.0%) | +0.500 | 9/23 | −3.0 | 9/24 | +0.035 |
| Also exclude backfills | — | 7/21 (33.3%) | +0.375 | 7/19 | −3.0 | 8/20 | +0.023 |

<!-- /fresh -->

ZN remains the outcome for every trigger. The points and bp columns show medians. “Own” measures the triggering contract over the same dates. Own point values have different DV01s. Each base uses all mature releases for that market’s eligible history. Across the full history from June 2009, ZN fell on 430/912 eligible dates (47.1%).

- **Early ZN went 0/2.** The [legacy report for 30 Jun 2009](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2009/futures/deacbtlf063009.htm) came out on 6 Jul after the holiday. From 7 to 21 Jul, ZN gained 0.500 and yields rose 3 bp. The [19 Jan 2010 report](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2010/futures/deacbtlf011910.htm) came out on 22 Jan. From 25 Jan to 8 Feb, ZN gained 0.750 and yields fell 4 bp. The period itself was strong for bonds, with just 25/76 declines. Two cases carry little weight alone.
- **Vintage matters.** The history begins 13 Jun 2006. Weekly TFF started in July 2010 and its backfill became public on 3 Dec 2010. The four earlier ZN and ZB signals use actual CBOT legacy release dates as a retrospective clock. The first ZN and ZB starts have under 12 weeks of fully testable prior records. Both are flagged. The 30 Nov 2010 positions released 3 Dec belong to D11.
- **31 starts → 26 distinct fresh windows → 25 clear of D11.** Chain starts up to ten ZN settlements apart and keep the first, breaking ties in the brief’s order. March 2020, June 2023, October–November 2023 and April 2024 absorb five extra starts. The 31 Oct 2014 ZB release enters exactly on D11’s 3 Nov exit. Dropping that cluster leaves 25 fresh windows, or 33 including D11. Only 21 fresh windows had public positioning data at the time. Time separation cannot establish economic independence.
- **Where it breaks.** Every fresh signal family has a positive median ZN move. Yields also went the other way, rising in just 9/23 with a median of −3 bp. The Columbus Day entries on 10 Oct 2016 and 14 Oct 2019 have no same-day cash mark. The long end supplies the strongest counterevidence. ZB and UB themselves fell in 6/8 starts, including 3/3 UB, yet ZN fell on none of those three UB dates.
- **One secondary price gap.** TN’s 9–23 Mar 2020 nearby series crosses expiry. No verified pair of June settlements was available. All 20 matched hourly observations of the June contract declined, so even counting it as a hit gives just 1/4 for TN and 10/25 on the triggering futures in the unshared pool. All 25 ZN outcomes are observed.

![Ten-settlement ZN changes for the original eight, their forty trend matches and the twenty-five unshared fresh episodes](zn_confirmation.png)

## 3 · Can trend or calendar year explain the original eight?

<!-- controls -->

| Release | Prior 5 / 20 / 60 | vs MA200 | Event | Matched ↓ | Match med. | Gap | Year ↓ | Year med. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2014-10-17 | +1.61 / +4.31 / +3.17 | +4.32 | −1.547 | 4/5 | −0.922 | −0.625 | 18/45 | +0.281 |
| 2015-04-10 | −0.33 / +1.64 / +0.16 | +3.03 | +0.328 | 3/5 | −0.406 | +0.734 | 19/42 | +0.094 |
| 2018-04-06 | −0.34 / +0.53 / −2.31 | −2.84 | −1.578 | 4/5 | −0.375 | −1.203 | 13/36 | +0.211 |
| 2019-06-21 | +0.70 / +3.30 / +3.33 | +5.91 | −0.641 | 5/5 | −2.094 | +1.453 | 17/46 | +0.328 |
| 2023-01-20 | +1.20 / +1.50 / +5.55 | −0.61 | −1.188 | 4/5 | −0.438 | −0.750 | 23/39 | −0.359 |
| 2023-12-29 | +0.11 / +2.58 / +5.86 | +0.59 | −0.875 | 1/5 | +1.062 | −1.938 | 23/39 | −0.359 |
| 2024-08-02 | +1.94 / +2.69 / +3.53 | +2.26 | −0.859 | 3/5 | −0.375 | −0.484 | 23/40 | −0.305 |
| 2025-08-01 | +0.23 / −0.56 / −0.05 | +0.61 | −0.859 | 4/5 | −0.406 | −0.453 | 20/45 | +0.062 |

<!-- /controls -->

- **Original sample.** ZN had risen over the prior 5 sessions in 6/8 cases and over 20 in 7/8. It was above its 200-session mean in 6/8. Simple continuation of falling prices fits poorly. Yet trend matches already fell **28/40 (70%)**, median −0.406, leaving a 17.5 percentage point hit-rate advantage. The event beat its matched median in 6/8, with a median paired gap of −0.555. June 2019’s five controls all fell and their median decline exceeded the event’s by 1.453 points.
- **Same year.** There were 133 declines in 293 unique eligible comparisons. Weighting each event equally gives 47.3% down. Events beat the same-year median in 7/8 and the median gap was −0.875 points. Both 2023 releases use the 2023 set.
- **Fresh sample.** The original advantage disappears. The 25 events fell 32% of the time against **56/125 (44.8%)** on their trend matches and 46.3% on event-weighted year controls. Only 11/25 beat their trend median and 8/25 beat their year median. Paired gaps were +0.078 and +0.313. The original 6/8 paired wins remain the strongest evidence for incremental information.
- Features end at the last settlement **before** release. Match to five non-record releases on the same side of MA200, by standardised Euclidean distance in the three prior point moves and distance from MA200. Exclude control windows touching an event in that signal sample. For the second comparison, apply the same exclusions to all release dates in the same year and drop the trend conditions. Matches can recur across events (38 distinct D11 controls). Gap equals event minus matched median. The [ledger](events.csv) gives all five dates and both comparisons for each of the 39 rows.

## 4 · How often does a shifted calendar do as well?

<!-- shifts -->

| Calendar | Hit rate alone | Median alone | Both | Joint draws | Joint distinct shifts |
| --- | ---: | ---: | ---: | ---: | ---: |
| D11 fixed | 3.05% | 3.10% | **0.83%** | 99/11,898 | 33/3,966 |
| D11 any of six | 8.27% | 13.47% | **2.48%** | 285/11,469 | 95/3,823 |
| Fresh pooled | 97.00% | 92.49% | **91.24%** | 11,412/12,507 | 3,804/4,169 |
| Fresh, no D11 overlap | 95.96% | 94.78% | **92.41%** | 11,586/12,537 | 3,862/4,179 |
| Also exclude backfills | 93.98% | 87.77% | **85.56%** | 9,846/11,508 | 3,282/3,836 |

<!-- /shifts -->

- Rotate the whole event schedule by a common number of settlement sessions. This preserves all cyclic spacings. Keep zero and all offsets with complete price paths. No return wraps from the end of the sample to its start. Balanced seeded permutations cover every admissible offset three times. The last column counts distinct offsets, with no extra precision from repeating them.
- Both conditions must hold together. For D11 that means at least **7/8 lower** and median **≤ −0.8671875** points. The six-choice test uses a common offset for net contracts or share of OI at +5, +10 and +20. One choice must meet both cutoffs. Shares have eight observations at each horizon. Contracts have 10, 10 and 9 because the last +20 is unfinished. The 2.48% correction covers those six choices only. It leaves the original nine-topic selection unadjusted.
- **Fresh chance test fails.** The D11 result clears 5% even after the six choices. Of 4,179 valid distinct shifts, 3,862 match or beat the fresh 8/25 and +0.500 together. The figure tests the predicted decline direction. It does not establish significance for a rally. Removing the backfill still gives 85.56%.

## 5 · How sensitive is the result?

Each cell gives **ZN declines / completed events · median point change** from the next settlement. The bold row is frozen. The last eight rows remove one original release at a time. This table describes sensitivity only.

<!-- grid -->

| Lookback / gap or omitted release | +1 | +3 | +5 | +10 | +15 | +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2y / 8w | 4/12 · +0.203 | 4/12 · +0.219 | 7/12 · −0.141 | 8/12 · −0.641 | 9/12 · −0.539 | 8/12 · −0.562 |
| 2y / 12w | 3/8 · +0.203 | 3/8 · +0.070 | 6/8 · −0.320 | 6/8 · −0.750 | 7/8 · −0.750 | 6/8 · −0.625 |
| 2y / 26w | 2/6 · +0.203 | 2/6 · +0.070 | 5/6 · −0.320 | 5/6 · −0.750 | 5/6 · −0.750 | 4/6 · −0.422 |
| 3y / 8w | 4/11 · +0.188 | 5/11 · 0.000 | 7/11 · −0.391 | 8/11 · −0.859 | 9/11 · −1.016 | 8/11 · −0.578 |
| **3y / 12w** | **4/8 · +0.055** | **5/8 · −0.359** | **7/8 · −0.422** | **7/8 · −0.867** | **8/8 · −1.250** | **7/8 · −0.945** |
| 3y / 26w | 3/6 · +0.055 | 4/6 · −0.359 | 6/6 · −0.422 | 6/6 · −1.031 | 6/6 · −1.305 | 5/6 · −0.898 |
| 4y / 8w | 3/10 · +0.203 | 4/10 · +0.172 | 5/10 · −0.094 | 8/10 · −0.750 | 8/10 · −0.805 | 7/10 · −0.562 |
| 4y / 12w | 3/8 · +0.102 | 4/8 · −0.141 | 5/8 · −0.320 | 7/8 · −0.859 | 7/8 · −1.117 | 6/8 · −0.625 |
| 4y / 26w | 2/6 · +0.102 | 3/6 · −0.141 | 4/6 · −0.320 | 6/6 · −0.867 | 5/6 · −1.148 | 4/6 · −0.422 |
| 5y / 8w | 3/8 · +0.102 | 4/8 · −0.141 | 5/8 · −0.320 | 7/8 · −0.859 | 7/8 · −0.805 | 6/8 · −0.562 |
| 5y / 12w | 3/7 · +0.016 | 4/7 · −0.281 | 5/7 · −0.391 | 6/7 · −0.859 | 6/7 · −1.016 | 5/7 · −0.578 |
| 5y / 26w | 2/6 · +0.102 | 3/6 · −0.141 | 4/6 · −0.320 | 5/6 · −0.867 | 5/6 · −1.148 | 4/6 · −0.422 |
| Omit 2014-10-17 | 3/7 · +0.188 | 4/7 · −0.281 | 6/7 · −0.406 | 6/7 · −0.859 | 7/7 · −1.219 | 6/7 · −0.672 |
| Omit 2015-04-10 | 4/7 · −0.078 | 5/7 · −0.438 | 7/7 · −0.438 | 7/7 · −0.875 | 7/7 · −1.281 | 6/7 · −0.672 |
| Omit 2018-04-06 | 3/7 · +0.188 | 4/7 · −0.281 | 6/7 · −0.406 | 6/7 · −0.859 | 7/7 · −1.219 | 6/7 · −0.672 |
| Omit 2019-06-21 | 4/7 · −0.078 | 5/7 · −0.438 | 6/7 · −0.438 | 6/7 · −0.875 | 7/7 · −1.281 | 6/7 · −1.219 |
| Omit 2023-01-20 | 4/7 · −0.078 | 5/7 · −0.438 | 6/7 · −0.438 | 6/7 · −0.859 | 7/7 · −1.219 | 6/7 · −0.672 |
| Omit 2023-12-29 | 4/7 · −0.078 | 4/7 · −0.281 | 6/7 · −0.438 | 6/7 · −0.859 | 7/7 · −1.219 | 7/7 · −1.219 |
| Omit 2024-08-02 | 3/7 · +0.188 | 4/7 · −0.281 | 6/7 · −0.406 | 6/7 · −0.875 | 7/7 · −1.281 | 6/7 · −1.219 |
| Omit 2025-08-01 | 3/7 · +0.188 | 4/7 · −0.438 | 6/7 · −0.406 | 6/7 · −0.875 | 7/7 · −1.281 | 6/7 · −1.219 |

<!-- /grid -->

All 12 ten-session cells have negative medians. Dropping one event leaves 6/7 or 7/7 lower and medians between −0.875 and −0.859. Immediate follow-through is weak at 4/8 and +0.055 after one session. The longer-horizon consistency within the same eight observations cannot repair the fresh reversal.

## 6 · What happened within ten settlements?

<!-- paths -->

| Release | ATR20 | Up pts | Up / ATR | Down pts | Down / ATR | First 1 ATR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2014-10-17 | 0.802 | 0.453 | 0.56× | 1.859 | 2.32× | down 2014-10-23 |
| 2015-04-10 | 0.630 | 0.984 | 1.56× | 0.281 | 0.45× | up 2015-04-14 |
| 2018-04-06 | 0.459 | 0.203 | 0.44× | 1.703 | 3.71× | down 2018-04-12 |
| 2019-06-21 | 0.566 | 0.500 | 0.88× | 0.781 | 1.38× | down 2019-07-05 |
| 2023-01-20 | 0.816 | 1.312 | 1.61× | 1.359 | 1.67× | up 2023-02-01 |
| 2023-12-29 | 0.680 | 0.531 | 0.78× | 1.094 | 1.61× | down 2024-01-05 |
| 2024-08-02 | 0.605 | 0.016 | 0.03× | 1.562 | 2.58× | down 2024-08-06 |
| 2025-08-01 | 0.516 | 0.109 | 0.21× | 0.953 | 1.85× | down 2025-08-06 |

<!-- /paths -->

Daily high and low distances from entry are positive magnitudes. ATR20 is the simple mean of 20 true ranges through entry. The first touch uses the following ten bars. A same-bar double touch would be unordered.

- The original median adverse move was 0.477 points (0.67 ATR) and the median favourable move was 1.227 (1.76 ATR). Six reached one ATR down first. The Jan 2023 episode rose 1.61 ATR before finishing down 1.188 points. It touched one ATR up on 1 Feb and one ATR down on 6 Feb.
- In the 25 fresh windows, 14 touched one ATR down first. **Seven of those 14 finished higher.** The initial move offers some support, but half of those early declines reversed by the frozen horizon.

<details>
<summary>All 31 fresh paths before combining dates</summary>

<!-- freshpaths -->

| Signal release | ATR20 | Up pts | Up / ATR | Down pts | Down / ATR | First 1 ATR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ZN 2009-07-06 | 0.912 | 1.719 | 1.89× | 1.453 | 1.59× | up 2009-07-08 |
| ZB 2009-07-31 | 1.074 | 1.797 | 1.67× | 1.531 | 1.43× | down 2009-08-07 |
| ZB 2009-12-18 | 0.742 | 0.078 | 0.11× | 1.750 | 2.36× | down 2009-12-23 |
| ZN 2010-01-22 | 0.595 | 1.219 | 2.05× | 0.484 | 0.81× | up 2010-01-29 |
| ZT 2011-01-07 | 1.020 | 0.609 | 0.60× | 1.188 | 1.16× | down 2011-01-20 |
| ZT 2012-04-20 | 0.642 | 1.078 | 1.68× | 0.797 | 1.24× | down 2012-04-25 |
| ZT 2012-12-05 | 0.380 | 0.094 | 0.25× | 2.078 | 5.47× | down 2012-12-07 |
| ZF 2013-01-04 | 0.495 | 0.906 | 1.83× | 0.125 | 0.25× | up 2013-01-09 |
| UB 2014-04-25 | 0.503 | 1.094 | 2.17× | 0.406 | 0.81× | up 2014-05-01 |
| ZB 2014-10-31 | 0.848 | 0.750 | 0.88× | 0.422 | 0.50× | neither |
| UB 2015-06-12 | 0.729 | 1.312 | 1.80× | 0.688 | 0.94× | up 2015-06-18 |
| ZF 2015-10-02 | 0.678 | 0.797 | 1.18× | 0.656 | 0.97× | up 2015-10-14 |
| ZF 2016-10-07 | 0.512 | 0.688 | 1.34× | 0.266 | 0.52× | up 2016-10-18 |
| ZT 2017-06-02 | 0.422 | 0.781 | 1.85× | 0.312 | 0.74× | up 2017-06-06 |
| ZT 2018-01-26 | 0.396 | 0.781 | 1.97× | 1.281 | 3.23× | down 2018-01-31 |
| ZT 2018-06-08 | 0.573 | 0.750 | 1.31× | 0.516 | 0.90× | up 2018-06-19 |
| UB 2018-12-21 | 0.444 | 1.844 | 4.15× | 0.531 | 1.20× | down 2018-12-26 |
| TN 2019-08-16 | 0.768 | 1.281 | 1.67× | 0.562 | 0.73× | up 2019-08-26 |
| ZB 2019-10-11 | 0.730 | 0.328 | 0.45× | 1.172 | 1.60× | down 2019-10-22 |
| TN 2020-03-06 | 1.033 | 0.000 | 0.00× | 5.797 | 5.61× | down 2020-03-10 |
| ZB 2020-03-13 | 1.509 | 1.422 | 0.94× | 4.312 | 2.86× | down 2020-03-17 |
| ZT 2022-11-04 | 1.051 | 3.703 | 3.52× | 0.203 | 0.19× | up 2022-11-09 |
| TN 2023-02-24 * | 0.788 | 3.594 | 4.56× | 1.156 | 1.47× | down 2023-03-02 |
| ZF 2023-06-02 | 0.755 | 0.312 | 0.41× | 1.500 | 1.99× | down 2023-06-07 |
| ZT 2023-06-09 | 0.756 | 0.641 | 0.85× | 0.969 | 1.28× | down 2023-06-14 |
| TN 2023-10-20 | 0.849 | 2.297 | 2.70× | 1.016 | 1.20× | down 2023-10-25 |
| ZF 2023-11-03 | 0.864 | 1.672 | 1.93× | 0.594 | 0.69× | up 2023-11-08 |
| ZT 2023-11-13 * | 0.867 | 1.219 | 1.41× | 0.828 | 0.95× | up 2023-11-29 |
| ZT 2024-04-19 | 0.702 | 1.438 | 2.05× | 0.734 | 1.05× | down 2024-04-25 |
| ZF 2024-04-19 | 0.702 | 1.438 | 2.05× | 0.734 | 1.05× | down 2024-04-25 |
| ZF 2025-05-02 | 0.929 | 0.625 | 0.67× | 1.484 | 1.60× | down 2025-05-12 |

<!-- /freshpaths -->

An asterisk marks two 2023 paths where the active delivery’s full high/low history was unavailable. The entire range window uses a single dated ZN contract, March for the February entry and December for the November entry. These paths ended +3.000 and +1.031 versus +3.047 and +1.016 on the adjusted series. The latter determine the outcome. Four fresh ATR windows use some outgoing-contract true ranges, each measured within the same delivery.

</details>

## 7 · Positioning and scheduled news

<!-- news -->

| Release | LF/OI | AM/OI | AM high¹ | ZN pts | Release day and daily ZN points |
| --- | --- | --- | --- | --- | --- |
| 2014-10-17 | −7.87% | +15.42% | Y / Y | −1.547 | 22 Oct CPI (0.1% vs 0.0%) −0.234<br>29 Oct FOMC −0.500 |
| 2015-04-10 | −8.87% | +2.34% | N / N | +0.328 | 17 Apr CPI (0.2% vs 0.2%) +0.125 |
| 2018-04-06 | −17.12% | +21.92% | Y / Y | −1.578 | 11 Apr CPI (-0.1% vs 0.0%) +0.078 |
| 2019-06-21 | −26.65% | +25.29% | N / N | −0.641 | **05 Jul Payrolls (224K vs 162K) −0.781 (122.0%)** |
| 2023-01-20 | −22.14% | +31.38% | Y / Y | −1.188 | 01 Feb FOMC + Refunding +0.969<br>**03 Feb Payrolls (517K vs 193K) −1.125 (94.7%)** |
| 2023-12-29 | −31.94% | +28.29% | N / N | −0.875 | 05 Jan Payrolls (216K vs 168K) −0.266<br>11 Jan CPI (0.3% vs 0.2%) +0.469 |
| 2024-08-02 | −36.68% | +34.13% | Y / Y | −0.859 | 14 Aug CPI (0.2% vs 0.2%) +0.141 |
| 2025-08-01 | −44.34% | +43.80% | N / N | −0.859 | 12 Aug CPI (0.2% vs 0.2%) −0.078 |

<!-- /news -->

¹ Three-year asset-manager net-long records in share of OI / contracts, without a quiet gap. The AM series is for the triggering future. Bold sessions moved in the same direction as the ten-session total by more than half its magnitude. Parentheses give actual versus forecast, then the share of the total move where applicable.

- **Basis interpretation.** All four original AM record longs coincided with ZN declines, alongside 3/4 declines without a record. In the fresh, non-overlapping sample only **1/6** simultaneous AM share records coincided with a ZN decline. The original pairing is consistent with basis intermediation. TFF cannot identify a linked cash long, repo funding or the size of a directional short.
- **5 Jul 2019 payrolls** came in at +224k versus +162k. That day contributed −0.781 points to −0.641, or 122%. The other nine sessions added +0.141.
- **3 Feb 2023 payrolls** came in at +517k versus +193k. That day contributed −1.125 points to −1.188, or 94.7%. The rest contributed −0.0625, including +0.969 on the joint FOMC and refunding day.
- These two days dominate two of the seven original declines. The other five declines have no single scheduled day above half. Daily changes include other information. Joint announcements share one daily move. Payrolls on 6 Apr 2018, 2 Aug 2024 and 1 Aug 2025 were already public before the entries.

<details>
<summary>Asset managers and news for all 31 fresh starts</summary>

<!-- freshnews -->

| Release | LF/OI | AM/OI | AM high¹ | ZN pts | Release day and daily ZN points |
| --- | --- | --- | --- | --- | --- |
| ZN 2009-07-06 | −11.89% | +16.21% | N / N | +0.500 | 15 Jul CPI (0.7% vs 0.6%) −1.078 |
| ZB 2009-07-31 | −20.67% | +44.55% | N / N | +1.562 | 05 Aug Refunding −0.531<br>07 Aug Payrolls (-247K vs -320K) −0.812<br>12 Aug FOMC +0.078<br>14 Aug CPI (0.0% vs 0.0%) +0.250 |
| ZB 2009-12-18 | −22.63% | +48.63% | N / N | −0.672 | None |
| ZN 2010-01-22 | −14.21% | +22.76% | Y / Y | +0.750 | 27 Jan FOMC −0.172<br>03 Feb Refunding −0.438<br>**05 Feb Payrolls (-20K vs 10K) +0.609 (81.2%)** |
| ZT 2011-01-07 | −2.51% | +16.98% | N / N | +0.047 | 14 Jan CPI (0.5% vs 0.4%) −0.250 |
| ZT 2012-04-20 | −7.38% | +1.00% | N / N | +0.656 | 25 Apr FOMC −0.094<br>02 May Refunding +0.219<br>**04 May Payrolls (115K vs 173K) +0.453 (69.0%)** |
| ZT 2012-12-05 | −29.39% | +15.06% | N / N | −1.719 | 07 Dec Payrolls (146K vs 89K) −0.312<br>12 Dec FOMC −0.344<br>14 Dec CPI (-0.3% vs -0.2%) +0.062 |
| ZF 2013-01-04 | −9.03% | −4.92% | N / N | +0.688 | 16 Jan CPI (0.0% vs 0.0%) +0.031 |
| UB 2014-04-25 | −38.24% | +49.33% | N / N | +0.641 | **30 Apr FOMC + Refunding +0.422 (65.9%)**<br>02 May Payrolls (288K vs 216K) 0.000 |
| ZB 2014-10-31 | −14.80% | +31.54% | N / Y | +0.203 | 05 Nov Refunding 0.000<br>**07 Nov Payrolls (214K vs 235K) +0.594 (292.3%)** |
| UB 2015-06-12 | −39.31% | +46.05% | N / N | +0.609 | 17 Jun FOMC +0.266<br>18 Jun CPI (0.4% vs 0.5%) −0.312 |
| ZF 2015-10-02 | −14.34% | +28.88% | Y / Y | +0.141 | 15 Oct CPI (-0.2% vs -0.2%) −0.422 |
| ZF 2016-10-07 | −29.46% | +41.05% | Y / Y | +0.375 | 18 Oct CPI (0.3% vs 0.3%) +0.172 |
| ZT 2017-06-02 | −5.52% | +15.19% | N / N | −0.016 | 14 Jun CPI (-0.1% vs 0.2%) + FOMC +0.547 |
| ZT 2018-01-26 | −6.72% | +17.16% | N / Y | −0.922 | 31 Jan FOMC + Refunding −0.062<br>**02 Feb Payrolls (200K vs 181K) −0.484 (52.5%)** |
| ZT 2018-06-08 | −8.16% | +20.41% | N / N | +0.594 | 12 Jun CPI (0.2% vs 0.2%) −0.031<br>13 Jun FOMC −0.219 |
| UB 2018-12-21 | −43.32% | +54.99% | Y / N | +0.312 | 04 Jan Payrolls (312K vs 179K) −0.859 |
| TN 2019-08-16 | −5.02% | +6.57% | N / N | +1.016 | None |
| ZB 2019-10-11 | −18.81% | +21.67% | N / N | −1.062 | None |
| TN 2020-03-06 | −10.41% | +9.74% | N / N | −1.250 | 11 Mar CPI (0.1% vs 0.0%) −0.234<br>16 Mar emergency FOMC (15 Mar, Sunday) +1.688 |
| ZB 2020-03-13 | −22.18% | +28.78% | Y / Y | +0.859 | None |
| ZT 2022-11-04 | −33.66% | +41.19% | Y / N | +2.672 | **10 Nov CPI (0.4% vs 0.6%) +2.188 (81.9%)** |
| TN 2023-02-24 | −10.68% | +8.61% | N / N | +3.047 | **10 Mar Payrolls (311K vs 224K) +1.656 (54.4%)** |
| ZF 2023-06-02 | −31.22% | +35.31% | N / N | −0.578 | **13 Jun CPI (0.1% vs 0.2%) −0.688 (118.9%)**<br>14 Jun FOMC +0.203 |
| ZT 2023-06-09 | −36.19% | +31.76% | N / Y | −0.531 | **13 Jun CPI (0.1% vs 0.2%) −0.688 (129.4%)**<br>14 Jun FOMC +0.203 |
| TN 2023-10-20 | −16.19% | +18.61% | N / N | +1.109 | **01 Nov FOMC + Refunding +0.688 (62.0%)**<br>**03 Nov Payrolls (150K vs 178K) +0.875 (78.9%)** |
| ZF 2023-11-03 | −33.58% | +34.77% | N / Y | +1.250 | **14 Nov CPI (0.0% vs 0.1%) +1.469 (117.5%)** |
| ZT 2023-11-13 | −41.26% | +35.24% | N / Y | +1.016 | None |
| ZT 2024-04-19 | −44.48% | +40.83% | N / Y | +1.031 | **01 May FOMC + Refunding +0.672 (65.2%)**<br>03 May Payrolls (175K vs 238K) +0.500 |
| ZF 2024-04-19 | −39.69% | +37.64% | N / Y | +1.031 | **01 May FOMC + Refunding +0.672 (65.2%)**<br>03 May Payrolls (175K vs 238K) +0.500 |
| ZF 2025-05-02 | −52.85% | +52.62% | Y / Y | −0.922 | 07 May FOMC +0.234<br>13 May CPI (0.2% vs 0.3%) −0.188 |

<!-- /freshnews -->

Nine of 25 non-overlapping fresh episodes had a majority day. The 10 Nov 2022 CPI miss accounted for 81.9% of the +2.672-point rise. On 10 Mar 2023, payrolls and the [closure of Silicon Valley Bank](https://www.federalreserve.gov/publications/2023-April-SVB-Executive-Summary.htm) coincided. A daily window cannot isolate the payrolls effect. The emergency Sunday FOMC decision in March 2020 is shown separately at the following session.

</details>

## 8 · How far was the 21 Dec 2026 report from a record?

<!-- threshold -->

| As of positions | Binding report | Net / OI then | Minimum share | First qualifying net | More short |
| --- | --- | ---: | ---: | ---: | ---: |
| 21 Dec 2026 | 2025-09-02 | −2,527,940 / 5,209,519 | −48.525401% | −3,057,444 | 450,212 |
| From 2028-09-02 | 2025-09-09 | −2,419,070 / 5,268,466 | −45.916022% | −2,893,035 | 285,803 |

<!-- /threshold -->

- [CFTC, 21 Dec positions, published 23 Dec](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf122126.htm) showed 648,404 longs less 3,255,636 shorts, **net −2,607,232** on 6,300,708 OI (−41.379985%). The 12-week filter was clear. The net short exceeded the old contract count while its OI share was 7.1454 percentage points short of the extreme.
- At unchanged OI the strict minimum short magnitude is `floor(abs(old net) × 6,300,708 / old OI) + 1`. One contract fewer fails. The [2 Sep 2025 low](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2025/futures/financial_lf090225.htm) leaves the open lookback on **Saturday 2 Sep 2028**. This is a holdings-date boundary. The first report on or after that date uses the [9 Sep 2025 low](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2025/futures/financial_lf090925.htm) until it too expires on 9 Sep 2028, provided no intervening report is more extreme. Both thresholds hold OI fixed.

[Event ledger](events.csv) · [Frozen protocol](code/plan.md) · [Sources, checks and replay](code/README.md) · [Research record](codex_research.json)
