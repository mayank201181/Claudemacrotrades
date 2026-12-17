# C09 | What transferred to other markets?

**16 of 20 questions kept a positive lift.** The median fell from +31.4 percentage points in US discovery to +5.4 abroad. The reported 90% block interval includes zero for 7 of those positive results. Once the minimum sample requirements are met, the grade rewards the sign of the lift.

**Common dates dominate.** 3,213 of 4,338 country observations (74.1%) share the US onset date for the same question. For 10 questions every date overlaps. The full set spans 429 dates and 76 common 270-day blocks. The early US panel supplies only 5 observations across 4 questions. None meets the transfer minimum.

## Where the weighting matters

The table shows selected stress cases. Rates are directional and lift is in percentage points. The last two columns give each country or each time block equal weight. [All 20 questions](redteam_transfer.csv) retain their original episode-weighted result.

| ID | Country observations | Dates shared with US | Positive countries | Hit vs matched | Lift | Equal country | Equal block |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 206 | 15/15 | 2/14 | 35.4% vs 47.6% | -12.1 | -11.9 | -12.1 |
| Q07 | 138 | 10/10 | 10/14 | 55.1% vs 48.8% | +6.2 | +6.2 | +6.3 |
| Q09 | 165 | 22/22 | 12/15 | 63.0% vs 50.3% | +12.7 | +12.4 | +4.4 |
| Q10 | 270 | 11/119 | 6/14 | 51.5% vs 49.9% | +1.6 | +1.6 | +3.8 |
| Q11 | 82 | 13/13 | 14/15 | 76.8% vs 49.0% | +27.8 | +29.6 | +15.1 |
| Q13 | 209 | 23/23 | 15/15 | 70.3% vs 58.2% | +12.1 | +11.3 | +13.3 |
| Q17 | 166 | 21/21 | 13/14 | 61.4% vs 39.8% | +21.6 | +23.0 | +15.0 |
| Q20 | 174 | 17/24 | 9/15 | 41.4% vs 37.5% | +3.9 | -5.6 | -0.9 |

* **Q20 reverses under both weightings.** Removing the highest contributing block leaves +0.29 pp. Equal country weights give China and Vietnam one miss apiece and the same influence as Canada with 23 cases.
* **Q10's median country lift is -1.1 pp.** The pooled edge rests on a minority of markets. Q07 has wider agreement but only ten dates. Q11 and Q17 retain large effects on the same US dates. That supports a shared market response, with little evidence on a new cycle.

## What changes across markets

* Equity questions retained the sign in 13/14 cases with median lift +10.6 pp. The national benchmarks change size and sector exposures. The foreign tests replace NDX and Russell with broad local indices.
* Currency questions retained the sign in 3/6 cases with median lift +0.15 pp. These test each country's own nominal effective index. A DXY rise corresponds to domestic appreciation in this analogy. The supplementary tests use AUDUSD directly and reverse the direction for USDJPY. Raw changes stay in quote terms. 10/12 spot lifts were nonpositive.

## Failure and timing checks

Of 1,966 held-market misses, 1,608 had at least one favourable close before expiry. Q11 had no US misses but 19 abroad, including 6 on the 2022-04-29 decision. Q15, Q16 and Q20 all retained positive lift despite missing more often than hitting. The first favourable date gives little assurance about the terminal direction.

All 3,920 [failure lines](failures.csv) agree with the emitted regime, path and terminal sign, including flat finishes. The regime describes US conditions at the decision. It cannot identify a local catalyst. This check reconciles the published columns only.

## Original three leads

* L1's -5.3 pp pooled result becomes +1.3 pp with equal country weights. The Taiwan PMI pair has five episodes. The other markets use business confidence. The two four-event US vintage checks cannot settle the disagreement.
* L2's foreign +4.0 pp does not replace its designated early US test at -10.4 pp using the one-year proxy. L3's monthly comparison is negative in all four covered markets at -13.3 pp pooled. Germany uses the euro-area basket and Australian IP has quarterly coverage only.
* The forward share in the indicated direction beats its matched comparator in only 2/15 market and horizon comparisons. A missed calendar event and a wrong-way market move are distinct outcomes.
