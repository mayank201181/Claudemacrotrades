# 11,350,976 Part B cells | C09 turning points and forward odds

**L1 PMI → IP trough, L2 steepening → S&P stabilisation and L3 weaker IP → dollar peak all grade C retrospectively.** All three beat their US matched rates across eras and most nearby definitions. All three lost lift in their assigned transfer samples. The original screen produced an equally strong trio in 871 of 1,000 shifted histories. Each scores **NO EDGE** under the original checklist. Forward support is weaker still. The dollar rose a median 1.00% over 63 sessions after a fresh IP downturn, against a 0.30% decline on matched dates.

**The forward map has 16 B and four C conditions.** No A. Median US lift was +31.4 percentage points on independent onsets, +0.2 in other active months and +5.4 in the sealed economies. At 16 December 2026 only Q09 was provisionally fresh. Its 21-session SPX downside history warrants a small tilt. The drawdown activated a four-month-old permits signal that has since reversed. Entries like this one contributed just 3.0 of 20.3 points after [matching the drawdown transition](odds_map.md#entering-a-drawdown). The two contributing entries both have [vintage problems](replication.md#how-reliable-were-the-permits-turns). In [nine of 17 initial declines](permit_history.svg) SPX was up by session 63.

[Top 15](leads_for_pm.md) · [All conditions, regimes and misses](odds_map.md) · [Odds CSV](odds_map.csv) · [Current flags](odds_now.csv) · [Three primaries](results.csv) · [Holdout](holdout.csv)

## What the three leads measure

![All three event leads lost their US advantage on transfer. Two of 15 directional comparisons beat their controls.](primary_readout.svg)

A asks how often an event **had** a preceding turn. The odds map asks how often the specified market move **followed** a fresh condition. A high answer to the first question can coexist with many false alarms on the second. The separate grades preserve that distinction.

| US event | Eligible events / calendar | Episodes | Assigned releases | Hit rate | Matched | Lift pp | Publication to event, median days (IQR) |
|---|---:|---:|---:|---:|---:|---:|---|
| L1 · US manufacturing PMI up before an IP growth trough | 27/39 | 27 | 22 | 81.5% | 60.6% | +20.9 | 121.5 (90.25 to 181.5) |
| L2 · 2s10s steepening before stabilisation after a 10% SPX fall | 42/110 | 20 | 16 | 80.0% | 54.7% | +25.3 | 158.5 (98.75 to 186) |
| L3 · IP growth down before a DXY peak | 29/30 | 16 | 13 | 81.3% | 51.5% | +29.8 | 163 (121 to 190) |

The lookback is 30–270 calendar days inclusive, with at least seven available assessments. Join adjacent eligible events up to 270 days apart transitively and keep the first event even if it misses. Assign only the latest qualifying publication. Distinct latest publications before clustering number 22, 22 and 16. After clustering no release repeats. Match by calendar month and exact previous-day phase, including the source. The base includes the case. [Episode dates](episodes.csv) · [Estimates and control counts](primary.csv) · [Definitions](definitions.md)

Other [market archives](replication.md#do-other-archives-support-the-event-dates) corroborate the fixed windows for all 36 SPX and DXY episode starts. One file confirms the November 2024 dollar peak six days earlier. Two call the January 2015 peak into question within an episode already counted.

For seven L1 hits in the 1993–2015 release study, C08 waits 29–31 days longer than the [usual PMI schedule](replication.md#when-the-pmi-could-have-arrived). For the March 1999 miss, the usual release would have landed exactly 30 days before the trough. The first print remains unverified.

The inferred trough or peak belongs to its economic date. Confirmation came a median 170 days later for IP and eight days later for DXY. The S&P recovery is observable at the qualifying close. These dates cannot all be recognised at the extreme.

## A1 and A2 | How often would the scan do this by chance?

![The original trio fell below the median of the 1,000 shifted searches. The full discovery grid exceeded the median but fell short of the top five percent.](selection_ranks.svg)

The pinned [C08 screen](https://github.com/mayank201181/Claudemacrotrades/tree/8846f188b0bd13b90871bacee41f002330182bb3/research/c08) ranked 3,710 combinations on four samples, 14,840 rows, within an original 87,291-test family. The subsequent joint supplement raised the full count to 1,121,205 without reranking the 15. The [reconstruction](replay_checks.csv) matched all 252,280 checked fields. Its 37 qualifying rows yielded 25 distinct series and economy pairs. A separate [independent replication](replay_selection.md) matched 25 fields per row, all 15 selected IDs and all 3,000 shifted leaders.

| ID | Original ranking score | Rank p | Max p | Exact episode p | Simulated episode p | Three-way RW p | Assigned transfer pp | Grade · old label |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| L1 | 0.1516 | .885 | .885 | .0122 | .0110 | .0025 | −5.3 | C · NO EDGE |
| L2 | 0.1481 | .713 | .919 | .0157 | .0220 | .0025 | −10.4 | C · NO EDGE |
| L3 | 0.1329 | .845 | .992 | .0123 | .0070 | .0025 | −13.3 | C · NO EDGE |

* **Selection.** Apply the original unclustered C08 ranking and false-alarm filter to each shifted screen. Rotate each full signed ledger on its release slots, keeping neutral slots and the calendars. Each sufficiently long series moves at least 24 monthly slots in either direction. The 63 shorter sources cannot satisfy the split coverage for ranking. The observed sum of 0.4326 is below the null median of 0.4824. Joint p is 872/1,001 = **.8711**. [Every draw](null_top3.csv) · [Observed ranks](selection.json)
* **Episodes.** The exact placebo convolves within-stratum hypergeometric counts. A 1,000-set simulation checks it. Romano–Wolf uses 2,000 common 270-day block draws of centred episode contributions. The common standard-error floor does not make the two null laws identical. The centred errors here are narrower and negatively skewed, explaining the smaller RW p. The [red team](redteam.md) also found material over-rejection at 1% under the matched law. The three-way correction addresses only the prespecified trio. It cannot undo their original selection.
* **Timing of controls.** In matched sets with at least as many hits as the US episodes, 94.7%, 95.3% and 82.4% [reuse a qualifying release](replication.md#how-much-of-each-placebo-tail-repeats-a-release). Among all possible matched sets, only 0.0955% for L1, 0.2285% for L2 and 2.6511% for L3 respect the [case spacing](spacing.csv). Closely spaced dates can reflect the same shock. The direction of any bias is uncertain.
* **Grading.** Only stepdown passed for each lead under the old checklist. For the separate retrospective grade, all nine [discovery-era comparisons](anchor_eras.csv) are positive, with a majority of neighbours for each. L1 starts in 1970 for this check and has 19 episodes, fewer than the 27 in its full primary. L3 has only two cases since 2018 and a 91.7% matched rate. No forward question inherits these grades.

## A3 | What travelled?

| Test | Eligible events | Hits / episodes | Hit rate | Matched | Lift pp | Exact p | Time blocks |
|---|---:|---:|---:|---:|---:|---:|---:|
| **L1 assigned · six economies** | 86 | 31/86 | 36.0% | 41.3% | −5.3 | .911 | 46 |
| **L2 assigned · early 10y less 1y** | 21 | 4/11 | 36.4% | 46.8% | −10.4 | .872 | 11 |
| **L3 assigned · four monthly economies** | 47 | 17/31 | 54.8% | 68.2% | −13.3 | .972 | 21 |
| L2 geographic context | 169 | 44/69 | 63.8% | 59.7% | +4.0 | .275 | 34 |
| L1 C08 strict | 4 | 4/4 | 100% | 73.8% | +26.3 | .288 | 4 |
| L1 ALFRED annual first print, redated troughs | 4 | 4/4 | 100% | 67.9% | +32.1 | .200 | 4 |
| L3 C08 strict | 29 | 13/16 | 81.3% | 51.5% | +29.8 | .012 | 16 |
| L3 ALFRED annual first print, fixed DXY peaks | 30 | 13/17 | 76.5% | 50.6% | +25.9 | .025 | 17 |

* **L1.** Germany, Japan and the UK were negative. Korea, China and Taiwan were positive. The first five countries use lagged, revised OECD business confidence. Taiwan reuses a C08 PMI pairing with just five episodes. Weighting countries equally changes −5.3 to +1.3 pp. US lift is +4.1 pp before 1990 and +34.6 afterwards. Of 22 hits, 18 use an assumed PMI publication schedule. [Fed charts](replication.md#what-the-fed-plotted) and [older exports](replication.md#the-2001-07-pmi-history) shift assigned dates in 1985, 2001 and 2003. Earlier upturns still fit each window. The four first-print hits cannot settle the apparent improvement.
* **L2.** Fed H.15 monthly 10y minus 1y from April 1953 through May 1976 replaces the unavailable 2y. The short-end proxy and the monetary regime both change. The five foreign 10y minus 2y curves are contextual. No replacement was selected from them. In the original US sample an [archived export](replication.md#how-much-does-rounding-matter-for-the-curve) confirms the values for all 13 early alarms. It leaves the day-seven publication date unverified.
* **L3.** C08 strict produces the full primary again. C08 compounds initial monthly IP changes. The separate ALFRED reading compares the first issue to the year-ago observation in that issue, using the later of the release-week dates. It retains a positive US association. US lift before and after 1990 was +17.0 and +29.0 pp. All four monthly foreign results were negative. German production uses the euro-area currency basket. Australian production is quarterly only. Its separate analogue is 2/6 against 27.1% and stays outside the monthly pool.

The [country table](crosscountry.csv) weights each episode equally within its assigned pool and matches only inside a country. The [US checks](untouched.csv) retain original and revised calendar counts. These comparisons change measurements, tenors or markets. C08 already covered the recent US history. There is no untouched recent US time series here.

## A4 | After a fresh release

The first publication in a chain starts the alarm clock. Consecutive correct-sign publications up to 270 days apart form one chain. The event must follow in days 30–270. Among fully observable alarms, **24/46 L1, 13/29 L2 and 19/33 L3** lacked the event. From the first fire to the first following event, median days and interquartile ranges were 151.5 (91–204), 170 (93.25–203.25) and 168 (122–199). These differ from the event-to-latest-publication lags above.

**The same hit count can hide different dates.** The [137 first releases](alarm_dates.csv) show how the two questions overlap. For L2, four first alarms caught later stabilisations in an existing episode. One more caught the same stabilisation from an earlier release. Conversely the chain starting 7 April 2018 missed its 270-day window. Two later turns in that chain received retrospective credit for January 2019 and April 2020.

| Lead | Event hits / episodes | Alarm hits / observable | Same target date | Same release and target |
|---|---:|---:|---:|---:|
| L1 | 22/27 | 22/46 | 22 | 20 |
| L2 | 16/20 | 16/29 | 12 | 11 |
| L3 | 13/16 | 14/33 | 11 | 10 |

Two of the three additional L3 targets were later peaks in an existing episode. The January 1974 peak had just five assessments in the lookback, below the seven required for the retrospective test.

The [dated US yield archives](replication.md#when-the-us-monthly-spreads-were-available) confirm all 16 L2 first alarms from December 1996 onwards by the scheduled seventh day. The other 13 predate this check.

Gross changes begin at the first later close. Each pair below is **case / matched control**. The direction column is the share higher for yields, slope and total return, lower for volatility and DXY. The final column gives the median move after a calendar false alarm, which can still be a favourable market move.

| ID · market | Sessions | Cases | Median change | Direction | False alarms · median |
|---|---:|---:|---:|---:|---:|
| L1 · US 2y, bp | 21 | 31 | −2 / 0 | 38.7% / 48.5% | 14 · −1.5 |
| | 63 | 31 | −9 / +1 | 41.9% / 51.1% | 14 · 0 |
| | 126 | 31 | −1 / −22 | 48.4% / 43.5% | 14 · −4.5 |
| L1 · 2s10s, bp | 21 | 31 | +5 / −1 | 58.1% / 42.1% | 14 · +3 |
| | 63 | 31 | −5 / −2 | 45.2% / 47.9% | 14 · −9.5 |
| | 126 | 31 | 0 / −2 | 48.4% / 48.6% | 14 · −15 |
| L2 · S&P 500 total return | 21 | 20 | +0.87% / +1.10% | 55.0% / 64.4% | 11 · +0.89% |
| | 63 | 20 | +4.08% / +3.31% | 65.0% / 68.0% | 11 · +4.81% |
| | 126 | 20 | +5.40% / +6.78% | 75.0% / 83.4% | 11 · +9.27% |
| L2 · SPX 63-session realised volatility, points | 21 | 29 | +0.03 / −0.03 | 48.3% / 51.9% | 13 · +0.16 |
| | 63 | 29 | −0.36 / −1.23 | 51.7% / 61.8% | 13 · +0.77 |
| | 126 | 27 | +0.68 / −0.79 | 33.3% / 53.3% | 13 · −2.62 |
| L3 · DXY | 21 | 32 | +0.33% / −0.22% | 46.9% / 52.5% | 19 · +0.30% |
| | 63 | 32 | +1.00% / −0.30% | 43.8% / 51.7% | 19 · −0.65% |
| | 126 | 32 | +1.26% / −0.29% | 46.9% / 52.5% | 19 · −1.83% |

Only two of the fifteen directional shares beat their controls. The strongest difference was steeper 2s10s over 21 sessions after PMI turned up. The advantage disappeared by 63 sessions. A 63-session rise in S&P total return after steepening was bigger in median size but less frequent. DXY downside was less frequent at all three horizons.

**A recovery from the low can leave the index below its starting point.** In three matched L2 cases, SPX had already met the stabilisation condition by session 63. S&P total return was down 9.84%, 17.72% and 6.91% from the respective starting closes. Realised volatility rose in each case. By session 126, only one of the five cases with an observed stabilisation had a positive total return. [Dates and changes](replication.md#which-moves-followed-the-first-publication)

**A correctly anticipated peak can still leave the dollar higher.** The [session calendars](replication.md#when-the-market-window-ended) put 13 of 14 qualifying dollar peaks after the 63-session endpoint. Of 14 occasions when DXY finished lower at 63 sessions, 11 came from false alarms. Even at 126 sessions only three of the 14 eventual peak cases finished lower. For L1, the IP trough had occurred in 12 of 17 cases by session 126, but none had been confirmed.

| Original comparison | Target occurred by end | Confirmed by end | Indicated move on eventual hits | Same move on false alarms |
|---|---:|---:|---:|---:|
| L1 · steeper 2s10s, 21 sessions | 1/17 | 0/17 | 10/17 | 8/14 |
| L2 · higher S&P total return, 63 | 3/9 | 3/9 | 4/9 | 9/11 |
| L2 · lower SPX realised volatility, 126 | 8/15 | 8/15 | 1/15 | 8/12 |
| L3 · lower DXY, 63 | 1/14 | 1/14 | 3/14 | 11/18 |
| L3 · lower DXY, 126 | 8/14 | 7/14 | 3/14 | 12/18 |

The split uses only matched cases. [All 15 comparisons](alarm_support.csv) reconcile to the published total and false-alarm counts. Whether an alarm would prove correct was unknown at the start. Among 15 matched steepenings followed by SPX stabilisation, none had lower realised volatility at all three closes. Five of 12 false alarms did. [Endpoint sequences](alarm_sequences.csv)

[Forward distributions](forward.csv) include the full alarm, market-coverage and matching waterfall, raw positive shares, quartiles and separate false-alarm controls. Unlike the event placebo, the forward comparator excludes same-direction turns and returns overlapping a case on that leg. Volatility reserves its 63-session lookback too. Total return uses SP500TR from January 1988. The price-index volatility history starts earlier. The total-return source diverges from SPX by more than one percentage point on 24 and 25 January 1990. Both observations are retained.

## B | What survived the wider search?

The [ledger](grid.md) fixed 16 batches, 525,424 exposures and 786 target definitions. It includes 3,151 release clocks for 796 distinct series identifiers, of which 672 are joint histories. Every attempted variant counts. Opposite directions, transformed releases, alternative markets and adjacent horizons are dependent. Treat the total as a search count.

Both searches used [1,000 distinct joint calendars](replication.md#how-far-did-the-dates-move). Of 964,664 wider-search cells with at least one history too short for a 24-slot shift in both directions, none qualified for ranking in the observations or any rotation. They remain in the totals.

| Question | Attempted | Any episodes | Measurable | Rankable | Positive among rankable | Rankable lift pp, median (IQR) |
|---|---:|---:|---:|---:|---:|---|
| Event | 2,046,512 | 1,968,782 | 1,857,852 | 867,580 | 406,024 · 46.8% | −0.10 (−6.21 to +5.74) |
| Forward | 9,304,464 | 8,724,300 | 7,820,654 | 3,441,384 | 1,717,424 · 49.9% | −0.03 (−7.59 to +7.55) |
| Total | 11,350,976 | 10,693,082 | 9,678,506 | 4,308,964 | 2,123,448 · 49.3% | −0.04 (−7.29 to +7.17) |

Measurable requires two episodes and one free multiyear alternative. Rankable requires ten and five. Of all measurable variants 48.2% beat their controls. [Batch log and survivors](sweep_log.csv) · [Distributions](distributions.csv) · [Every cell](sweep.csv.gz) · [Aligned inference files](archive.csv) · [Cell reader](lookup_cell.py)

**The 49.9% forward share is largely mechanical.** The grid includes both directions for each market. Of 1,720,692 rankable pairs, exactly one side beat its control in 1,687,136. Both were positive in 15,144 and neither in 18,412. Flat outcomes miss both sides, so the two lifts need not be exact opposites. The useful comparison holds the market direction fixed.

### How local were the three US effects?

| Event family | Positive neighbours | Positive rankable neighbours | Median lift pp (IQR), including anchor | Median pp by 30–180 / 30–270 / 60–365 / 90–450 days |
|---|---:|---:|---|---|
| L1 | 83/147 · 56.5% | 83/147 | +2.08 (−8.33 to +11.06) | +4.47 / +4.48 / +0.40 / −5.49 |
| L2 | 295/431 · 68.4% | 205/287 | +4.74 (−2.03 to +11.18) | +2.47 / +4.63 / +5.49 / +5.37 |
| L3 | 294/431 · 68.2% | 288/414 | +6.79 (−2.56 to +15.34) | +7.27 / +10.95 / +6.80 / +2.77 |

Each family has majority support, but the typical variant is much weaker than its hand-picked predecessor. The longer L1 window loses even the sign. The [anchor surface](anchor_neighbours.csv) splits by filter, turn, window and depth. [Substitutes](surface.csv) include regional Fed surveys, ISM subindices, confidence, 3m10y, 5s30s, real yields and Baa against alternative assets. The [US market menu](targets.csv) includes Nasdaq-100, Russell, equal weight, yields, multiple dollar series and metals. AUD and JPY remain in the sealed diagnostic.

The [date overlap audit](neighbour_support.csv) found only five distinct episode calendars across L1's 147 neighbours. Of those neighbours, 104 use precisely the same anchors as the B definition. The lead filters can still assign different hits on those dates. The L2 and L3 neighbourhoods use 38 and 23 distinct calendars respectively. The [cell table](neighbour_cells.csv) identifies all alternatives.

**One filter repeats another exactly.** The first difference of a three-month moving average equals one third of the three-month change. All 335 paired turn histories matched, as did all 310 pairs with a later start. Giving identical histories one vote leaves **69/127** positive for L1, **254/371** for L2 and **246/371** for L3. The majority survives for all 20 forward questions too. Q10 even has a duplicate of the selected clock, excluded from this count. The [reuse audit](sample_reuse.csv) also groups identical target, episode, hit and matching records. Among rankable cells there were 3,778,695 distinct such records on 307,389 distinct calendars. The full original count remains in every correction.

For 16 of the 20 forward questions the neighbourhood varies only the time window and horizon. The median of the 20 neighbour medians is +12.0 pp, against +31.4 pp on the selected definitions. Q09's 11 alternatives all have positive lift, but they use just four calendars. On its 22 original dates SPX was down 17 times at 21 sessions, 10 at 63 and seven at 126. Across the map the selected horizon gave the highest lift in all 20 cases. Of 380 selected hits with complete paths, [216 held at all three closes](horizon_chart.svg). [Dates and comparisons](odds_map.md#how-long-did-the-direction-hold)

**The long-horizon downside results were asymmetric.** In four of the five 126-session equity conditions, the average index change was positive despite a negative median. Q12 had 14 Nasdaq-100 declines in 22 cases. The eight rallies contributed +7.70 percentage points to the average, outweighing −7.56 from the declines. The largest rally also appears in Q15. [All 107 observations](equity_paths.svg) · [Move and path details](odds_map.md#typical-moves-timing-and-cost-of-a-miss)

### Multiplicity

**The three highest Part B scores all concerned US IP growth peaks.** Two were copies of the same PMI downturn comparison. The third added a 10y minus 3m steepening requirement and reused 15 of the same 18 dates. The [shifted histories](replication.md#how-many-comparisons-were-identical) also allowed duplication. In 246 of 1,000, an identical design took two places. The joint p below measures the sum of three scores, with no claim of independent confirmation.

* **158,498** exact matched tails were strictly below .05. **Zero** survived BH at 10% (minimum q = 1), **zero** survived Romano–Wolf at 10% (minimum p = .2079) and **zero** survived the selection test at 5% (minimum p = .3506). The best observed score of .3328 sits inside the 5th–95th percentile range of shifted maxima, .3098–.3545. The sum of the top three has p = .3117. [Full-grid shifts](null_top3_b.csv) · [Original corrections](corrections_b.json)
* **Correction to the sealed log.** Its 158,638 nominal hits include 140 of the 453 exact ties at .05 due to floating-point rounding. The [integer calculation](matched_exact.csv) removes those 140, each with two to nine episodes. All adjusted decisions, shortlist IDs and grades stand. Only 7,181,929 cells could reach a strict .05 given the available matches. Summing their exact null probabilities gives about 183,774 expected crossings. There is little evidence of an excess across the search. Overlapping trials preclude treating the count as binomial. [All tied cells](matched_boundary.csv) · [Reconciliation](replication.md#the-five-percent-boundary)
* **Overlap.** The [exact count of matched sets](replication.md#which-comparison-dates-were-still-open) shows that every set matching Q11’s 13/13 includes the same September 2023 decline. Across the six 126-session questions, a median 99.98% of sets equalling or beating the observed count included a second decision while an earlier outcome was pending. The original probabilities include all these sets.
* **9,491,275** studentised comparisons entered the common 2,000-draw stepdown. Hansen SPA p = .2059. Of 9,443,046 estimable deflation checks, 1,058 exceeded 95%. Every one had fewer than ten episodes, 1,056 had no more than four. Nearly constant binary scores make that ratio unstable. This is a score diagnostic with all 11,350,976 trials, with no portfolio return interpretation. [Independent maxima audit](global_audit.json)
* **1,717,424** positive, rankable forward candidates entered the locked usefulness order. It took 308 ranks to fill 20 slots after the fixed caps and overlap constraint. The [hash](shortlist.sha256) precedes the single opening. Each filtered question also has a 1,000-draw, twelve-month-block state placebo. Small conditional p-values cannot correct the selection of the state itself. [Locked questions](shortlist.csv) · [Timing and recession challenges](redteam_b.md)

### Could these samples clear the search threshold?

**Nine of 20 could not, even with every episode right at a fixed matched rate.** Q11 illustrates why. Its observed 13/13 is the highest possible count. The matched expectation was 5.92, so its score was (13 − 5.92) / 23 = .308. The observed 5% selection threshold required a score above .35445. A question this small with that base would have needed 15 hits in 13 cases.

Q09 and Q20 face an additional constraint. A stratum can supply no more hits than the smaller of its case count and the number of successes anywhere in its pool. Q09 needed 22 hits. Its fixed comparison sets permit at most 21. The November 1971 stratum contains no downside observation. Only nine questions could reach the threshold within their observed matching sets. None did.

| B population | Rankable | Required hits exceed n | Within n but exceed pool capacity | Within both limits |
|---|---:|---:|---:|---:|
| Event | 867,580 | 305,410 | 134,677 | 427,493 |
| Forward | 3,441,384 | 2,589,096 | 178,541 | 673,747 |
| All | 4,308,964 | 2,894,506 | 313,218 | 1,101,240 |
| Locked | 20 | 9 | 2 | 9 |

The cutoff is the 50th largest full-grid maximum with ties counted against the claim. With 49 exceedances, the plus-one p is 50/1,001. The [calculation](selection_support.py) holds n, the pool and the stratum counts fixed. Actual rotations can change onsets and the matched mix. The table describes how restrictive the search was on these samples. It gives no power estimate and changes no grade. The [23 rows](selection_limits.csv) use B definitions throughout. A1 used the original C08 ranking. [Batch detail](selection_support.csv)

**The search favours equity downside.** Both directions had 632,480 rankable cells. Only 17 upside cells could clear the cutoff with fixed matching counts, against 397,393 downside. Across the shifts, [all 1,353 equity appearances in the top three](selection_mix.svg) pointed down, despite identical eligibility. FX was close to balanced, at 130 down and 125 up. The count of nine bearish and five bullish equity conditions tells us little about market direction. [Mechanism and tie check](replication.md#why-the-search-favours-equity-downside)

### Sealed transfer

![For all 20 locked questions the US lift was larger than the foreign comparison. Sixteen remained positive abroad.](odds_chart.svg)

All 20 US questions had geographic counterparts. **13/14 equity questions** kept a positive sign, with median lift +10.6 pp. **3/6 currency questions** did, with median +0.15 pp. The equity test substitutes local indices for US styles. The currency test substitutes each country's own nominal effective exchange rate for DXY. Only two of 12 direct AUD and yen checks were positive. The earlier US histories produced a combined five cases across four questions. These cannot validate a US cycle independently.

The geographic grade tests a sign on at least ten episodes with five multiyear alternatives and five time blocks. **3,213/4,338 held observations** share a decision date with the corresponding US episode. A further 567 use the same release or pair on a different date. Only 327 fall outside the US episode spacing for the same question. These tests have more to say about transmission across markets than about a new US cycle. [All date contributions](transfer_dates.csv) · [Three recent Q09 dates](odds_map.md#how-much-timing-evidence-is-new)

For [14 of the 16 B questions](transfer_timing.svg), more than half the net geographic lift came on the original US dates. Of the 327 country observations outside the US spacing window, 221 reflect a difference in the local market filter while the US release condition held. [Contribution by date and evidence](replication.md#where-the-geographic-lift-came-from)

Seven of the 16 positive lifts have common-block 90% ranges spanning zero. Q11 goes from 13/13 to 8/12 after a one-day clock delay. Its 82 held episodes occupy exactly the 13 original dates. Q20 flips sign under equal-country and equal-block weights. [Concentration review](redteam_transfer.md) · [Per-market coverage](transfer_markets.csv) · [Pooled comparisons](odds_comparisons.csv)

**A geographic repeat can share a revision error.** Only 13 of 23 Q03 factory-hours downturns were visible on schedule. Eight [stayed absent through the end of the 63-session window](revision_path.svg). They supplied 16.0 points of the 35.4-point US lift. The Philadelphia Fed upturn behind Q11’s April 2022 case first appeared in the [12 January 2023 history](replication.md#when-did-the-missing-turns-appear). All cases retain their original weights.

The other **11,350,956** questions could contribute only to predeclared family summaries. The first two columns count mappings and actual observations. The last columns condition on a positive, rankable discovery comparison and adequate transfer support. The rows overlap and must not be added.

| Projection | Mapped | At least one episode | Supported positive discovery cases | Still positive | Share |
|---|---:|---:|---:|---:|---:|
| Odd countries | 8,640,604 | 8,131,472 | 1,521,414 | 846,614 | 55.6% |
| Early US | 10,835,036 | 897,124 | 28,294 | 12,964 | 45.8% |
| Direct AUD | 3,567,898 | 3,259,246 | 311,241 | 113,803 | 36.6% |
| Direct JPY | 3,567,898 | 3,271,296 | 274,733 | 113,778 | 41.4% |

[Family and mode distributions](holdout_surface.csv) separate missing counterparts from insufficient evidence. Competing US tickers can map to an identical foreign exposure. No projection supplied an extra candidate. The [plan](validation_plan.md) fixes country substitutions and signs.

## Evidence trail

The [public replay](replication.md#rebuilding-the-public-archives) checked 204,317,568 fields across all 11,350,976 cells. Every field agrees at the stated precision. The [audit](archive_audit.json) records 85 exact half-unit rounding ties in the compact matched probabilities. No test or grade uses those rounded numbers.

* The [original](../../astra_tasks/C09_confirm_top3_turning_point_leads.md) and [addendum](../../astra_tasks/C09_addendum_odds_map.md) matched the requested SHA-256 values before reading. The baseline design was committed at 06:34:20 UTC and the odds amendment at 06:36:55 on 17 December 2026. The [first](analysis_start.json) and [second](analysis_start_v2.json) receipts contain both full hashes. The [prior research increment](prior_research.csv) adds four inference references to the pinned C08 register.
* [A1–2](primary_receipt.json) were committed before [B](grid_receipt.json). The [assignment](manifest_b.json) uses first-byte SHA-256 parity for every non-US economy and withholds US history before 1970 or 1976. WLD and EMU do not duplicate countries in the grades. A1 necessarily replays old C08 geographies. Inherited phase labels, annual comparisons and release clocks may embed earlier observations.
* [Discovery](discovery_receipt.json) and [the shortlist](shortlist_receipt.json) were sealed at 07:49:31 UTC. The one opening [started](opening.json) at 07:54:57 and [closed](opening_receipt.json) at 08:08:16. Neither current flags nor validation performance entered the order.
* The independent [primary replication](replication.md), [full discovery replay](replay_full.md), [shift replay](replay_null.md) and [red team](redteam.md) agreed on the economic counts and conclusions. All 3,003 top-three IDs agreed across the observed B screen and 1,000 shifted screens. Secondary deflation moments differed at the initial absolute tolerance in 552 nonrankable cells of size two to four. [Precision record](replay_full_precision.csv)
* Source hashes and reconstruction limits are in the [reproduction guide](README.md). All histories stop at the study cut or the earlier source end. The observed probabilities are conditional on those calendars, coverage and the original choice of questions. Market positioning and consensus forecasts are outside this study. Its empirical hurdle is the matched market history.
