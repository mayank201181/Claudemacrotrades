- **The 1990s confirmation failed. No test earned A.** Henry Hub M1–M4 narrowed 10.95¢ after a fall, just 0.95¢ more than quiet peers and **6.25¢ less** after the event's cost.
- **The winter premium explains more than the direction of yesterday's shock.** C44's 21.5¢ M1–M6 narrowing reproduces. After a large rise the median was also positive at 17.55¢. The quiet comparison sets narrowed by about 23¢.
- **Repeat signals flatter the result.** Taking one entry in each of 28 episodes cuts the net median to 4.1¢ and leaves it 21.2¢ behind matched days. Removing the three best episodes turns mean net negative.
- **The biggest losses came when cold repriced the prompt contract near expiry.** The worst widening was 243.2¢. The worst terminal net loss was 183.1¢, including a 180.7¢ spread move in one expiry session.
- **At the 24 December 2026 settlement**, January–June had narrowed 15.1¢ in four sessions, 70% of the full-sample median. All five nearby quiet matches came from one winter, December 2022.

All Henry figures are ¢/MMBtu. Positive means narrowing, including after rises. Enter at the next settlement, then count 20 subsequent sessions unless specified. The rolling charge is 3.6¢ plus 3.6¢ per full switch. Costs are conservative assumptions. [Protocol](frozen.md) · [Sources and costs](sources.md) · [Results](tests.csv) · [Era splits](by_period.csv) · [Audit](completeness.md)

## 1 · The fresh decade

The first result was [recorded separately](first.json) before opening the rest of the book. A positive prior premium and a fall of at least twice the trailing scale qualified. Scale is 1.2533 times the mean absolute move over the preceding 21 measured sessions, subject to the fixed floor. The 1990s are the independent history. Both C44 eras already went through the original 6,065-comparison search.

| 20-day fall | Dates | Ordinary gross | Gross | Cost | Net | Beat cost | Matched | Extra gross | Extra after cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M1–M4, 1990–99 | 32 | 1.20 | 10.95 | 7.2 | 5.05 | 21 | 30 | +0.95 | **−6.25** |
| M1–M4, 2000–18 | 40 | 1.50 | 15.25 | 7.2 | 8.05 | 26 | 38 | −1.80 | −9.00 |
| M1–M4, 2019–26 | 22 | −0.90 | 12.45 | 7.2 | 7.60 | 13 | 20 | +18.05 | +12.65 |
| M1–M6, 1990–99 | 36 | 1.70 | 12.70 | 7.2 | 5.50 | 25 | 34 | +5.00 | −2.20 |

- The new decade **does** reproduce unusual raw narrowing. M1–M4 gross mean 15.74¢, worst −23.0¢, net mean 8.88¢, worst −30.2¢. Raw shift p = .004, q = .038. Matched p = .598, q = .897. The frozen confirmation required positive excess after costs on matched dates.
- A [dated free strip](sources.md) extends back to April 1990 and includes the sixth month. The corroborating tenor fails the same cost hurdle. [EIA overlap checks](contract_checks.csv) agree within 0.51¢ on 1,456/1,495 prompt and 1,485/1,511 fourth-month observations in the early decade. Pre-1994 verification and deferred liquidity are limited.
- Across C44's years M1–M4 gives 14.7¢ gross, 7.2¢ cost and 8.05¢ net on 62 dates. The matched excess after cost is −0.8¢. The large positive recent matched median is worth recording, but the recent matched **mean before cost** is −2.9¢ and the era-specific rank p is .818.

## 2 · Isolate the fall

Each anchor gets the five nearest **prior** premiums in other years of the same era, calendar month and prompt delivery month. The primary quiet set excludes large moves in either direction. The literal no-fall comparison admits large rises. Each event is paired to its own control median before aggregating. All figures below are medians. Event gross and net use all complete dates. Peer gross and excess use matched dates only.

| M1–M6, 20 days | Dates | Gross | Cost | Net | Pairs | Peer gross | Extra gross | Extra after cost | Both pay cost¹ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Fall, 2000–18 | 20 | 13.30 | 7.2 | 6.10 | 18 | 21.50 | −8.35 | **−13.75** | −8.35 |
| Fall, 2019–26 | 29 | 26.80 | 7.2 | 19.60 | 27 | 22.60 | +4.30 | **+0.70** | +7.90 |
| Fall, pooled | 49 | 21.50 | 7.2 | 14.30 | 45 | 22.60 | +3.10 | **−4.10** | +3.10 |
| Rise, 2000–18 | 45 | 18.30 | 7.2 | 11.10 | 42 | 22.25 | +5.85 | −1.35 | +5.85 |
| Rise, 2019–26 | 27 | 15.90 | 7.2 | 8.70 | 27 | 23.90 | −2.80 | −10.00 | −2.80 |
| Rise, pooled | 72 | 17.55 | 7.2 | 10.35 | 69 | 23.80 | +0.50 | −6.70 | +0.50 |

¹ Extra after cost charges only the event against a gross benchmark, as in C44. The last column compares net with net. Separate medians need not subtract. Costs can differ across paths. Future-year donors are historical comparisons only.

- **Literal no fall.** Gross excess was −8.35¢ early and +1.90¢ late, or −13.75¢ and −5.30¢ after cost. Using that same no-fall pool after rises gives −0.85¢ and −8.90¢ gross, −8.05¢ and −16.10¢ after cost. The symmetric no-rise comparison gives −0.85¢ and −2.80¢ gross, −8.05¢ and −10.00¢ after cost. [All variants](matching.csv) · [Every match](donors.csv.gz)
- **What changed from C44.** Its broader quarter, momentum and volatility comparison reproduces −0.2¢ then +15.0¢ after cost. Matching the actual premium and month cuts the median absolute premium mismatch from 79.3¢ to 6.1¢. Even then the worst mismatch is 275.2¢ on 26 February 2003. Four events have no full match. On **17/45** matches all five donors come from a single year.
- **The best argument for the fall is recent and fragile.** Matching the premium left after the shock gives +9.0¢ late and −14.15¢ early after costs. Requiring five distinct donor years gives +11.6¢ late and −21.25¢ early. Requiring all five premiums within 20% or 5¢, whichever is wider, leaves 25 pairs and −26.5¢ pooled. Earlier-year controls alone give −2.35¢ on 34 pairs. These are different samples.
- **C44 test 3105.** 35/49 beat cost versus 36.91% of 5,809 ordinary windows. Raw p = .0025, q = .038. Only 22/45 beat the matched gross benchmark after cost. Matched p = .854, q = .999. **Grade B** covers raw narrowing and a positive net edge over ordinary days in both eras. It gives no confirmation of incremental value from the fall.
- **Test 3104, five sessions.** 59 dates, 9.2¢ gross against 0.6¢ normally, 3.6¢ median cost, 4.1¢ median net. After-cost matched excess falls from +7.0¢ to −6.2¢ across eras, −0.65¢ pooled. Rises give 5.0¢ gross, 3.6¢ cost and 0.45¢ net on 90 dates, −6.7¢ against peers.

![Gross behavior and the paired differences by era](01_matches.png)

## 3 · Hold the same deliveries

| Pair and trigger | Dates | Median sessions | Gross | Cost | Net | Matched after cost |
|---|---:|---:|---:|---:|---:|---:|
| Actual M1–M6 at entry | 63 | 13 | +5.10 | 3.6 | +1.50 | +4.70 |
| January–April, January front | 15 | 9 | −7.70 | 4.8 | −12.50 | −14.70 |
| February–April, February front | 8 | 10.5 | +2.40 | 4.8 | −2.40 | −31.10 |
| March–April, March front | 1 | 16 | +8.40 | 4.8 | +3.60 | −13.10 |
| January–April's own fall | 130 | 20 | +5.60 | 4.8 | +0.80 | −0.95 |
| February–April's own fall | 146 | 20 | +4.90 | 4.8 | +0.10 | −4.60 |
| March–April's own fall | 146 | 20 | +3.95 | 4.8 | −0.85 | −5.80 |

- Exit by the last settlement **before** near expiry, capped at 20 sessions. Of 66 M1–M6 signals, two had no pre-expiry holding day and one remains open. The fixed matched result switches from +8.55¢ early to −7.30¢ late. Its worst net loss, **298.9¢** from 28 November 2000, sits outside the complete rolling sample.
- On the [48 common dates](common_fixed.csv), the rolling measure gave 20.75¢ gross, 7.2¢ cost, 13.55¢ net. Fixed gave 4.25¢ gross, 3.6¢ cost and **0.65¢ net** over a median 12 sessions. The median paired net gap was −6.95¢. Truncation also removes time and expiry exposure. The difference cannot be assigned to the roll alone.
- Applying the original signal whenever the named winter delivery was still alive, including deferred months, gives [53, 59 and 61 cases](winter_response.csv). January, February and March versus April delivered 7.0¢, 5.7¢ and 4.2¢ net after 4.8¢. Against matched days those figures were −12.1¢, −15.8¢ and −8.3¢. [Dates](winter_dates.csv) · [Small samples](thin.csv)

## 4 · Repetition and exceptional years

| Rolling sample | n | Gross | Cost | Net | Mean net | Worst net | Paired after cost |
|---|---:|---:|---:|---:|---:|---:|---:|
| Complete | 49 | 21.50 | 7.2 | 14.30 | +23.20 | −183.1 | −4.10 |
| Exclude 2022 | 38 | 11.90 | 7.2 | 7.50 | +17.16 | −56.6 | −4.10 |
| Exclude best three episodes | 36 | 10.50 | 7.2 | 4.10 | −1.80 | −183.1 | −24.95 |
| First per episode | 28 | 10.80 | 7.2 | 4.10 | +10.56 | −183.1 | −21.20 |
| First, exclude 2022 | 25 | 10.20 | 7.2 | 3.00 | +13.18 | −56.6 | −21.20 |
| First, exclude best three | 25 | 9.30 | 7.2 | 2.10 | −4.09 | −183.1 | −23.10 |
| First, exclude 2022 then trim three | 22 | 8.90 | 7.2 | 1.70 | −2.66 | −56.6 | −23.30 |
| Exclude best years 2022 and 2003 | 35 | 10.80 | 7.2 | 5.20 | +7.12 | −56.6 | −21.20 |
| Exclude 2008 and 2020 | 48 | 22.25 | 7.2 | 15.05 | +23.66 | −183.1 | −4.75 |

- The [same three groups](episodes.csv) lead by first-entry net and summed net. They start on 26 February 2003, 27 October 2004 and 23 August 2022. The last has **nine** of 2022's eleven dates. The 28 first entries have raw q = .235 and a negative matched result in each era. [All cuts and sample splits](robustness.csv)

## 5 · Path risk

Over 20 sessions the **gross median, mean and worst** were +21.5¢, +30.04¢ and −175.9¢. Median charge was 7.2¢, mean 6.83¢. Net figures were +14.3¢, +23.20¢ and −183.1¢. Median maximum adverse widening before the final settlement was 18.3¢.

| Signal season | n | Gross median | Cost | Net median | Widened ≥20 / 50 / 100¢ by day 19 | Adverse before equal gain | Before any gain |
|---|---:|---:|---:|---:|---|---|---|
| Dec–Feb | 16 | 10.8 | 7.2 | 5.4 | 10 / 6 / 2 | 8 / 6 / 2 | 4 / 1 / 0 |
| Mar–May | 1 | 168.4 | 7.2 | 161.2 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Jun–Aug | 3 | 75.2 | 7.2 | 68.0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Sep–Nov | 29 | 26.8 | 7.2 | 19.6 | 14 / 1 / 0 | 10 / 1 / 0 | 5 / 0 / 0 |
| All | 49 | 21.5 | 7.2 | 14.3 | **24 / 7 / 2** | **18 / 7 / 2** | **9 / 1 / 0** |

- Touch rates were 49%, 14% and 4%. Of those that touched, 15, four and zero finished positive net. Both dollar losses had earlier favorable closes. Six of 16 winter signals widened at least 50¢. Only four signals occurred in spring and summer combined. These are [settlement paths](paths.csv), with [first touches](risk.csv) and [season splits](seasons.csv).
- **What can overwhelm the median.** Cold can simultaneously lift heating demand, drain stocks and curtail wells. The 12 December 2000 signal met deep inventory deficits and widened 243.2¢. The 13 January 2022 signal began with a stock surplus. Cold revisions, tighter draws and suspected short covering coincided with the February expiry. The 180.7¢ loss on 27 January came **before** the switch. [All ten worst drawdowns and ten worst finishes](tail_cases.md) distinguish confirmed freeze-offs, warnings and other drivers.

![Every complete path and loss counts](02_path_risk.png)

## 6 · Where the 17 December signal stands

- At **13:30 ET on 24 December 2026** January–June was 87.8¢, still at the 91st seasonal percentile. The trigger took it from 129.8¢ to 100.5¢, z −2.55. Entry was 102.9¢ on the 18th. The four subsequent closes gave **+15.1¢ gross, 3.6¢ cost and +11.5¢ net**. The same-age median was 5.8¢ overall and 4.1¢ for completed Decembers.
- Nine prior complete December paths across seven episodes finished at **−5.2¢ gross, 7.2¢ cost, −12.4¢ net**. The usual “fraction done” has no useful meaning against a negative terminal median. Six narrowed after day four but median remaining gross was only +1.5¢, range −45.4¢ to +108.6¢. Four beat cost by day 20. Five additional old December paths break, four already well ahead at the last verified close. Missingness could depress the complete-case median.
- The trigger's 55 Bcf draw exceeded the 43 poll but stocks were 219 above EIA's five-year mean. At the last close stocks were 3,655, **227 above** that mean after a 101 draw versus Reuters' 102. Managed money was short 244,942 futures at the trigger and 211,586 by the last available report, moving from −16.1% to −14.2% of open interest. That is still near the bottom of the three-year range. Outright positioning cannot identify a calendar short.
- Heavy shorts alongside comfortable stocks leave room for a sharp reversal if cold threatens deliverability. Five highly overlapping 2022 donors give little independent information on 2026. [Every December date, poll, publication and position](december.md) · [Snapshot](today.json)

![All December paths, including broken and open windows](03_december.png)

## 7 · Other markets

Median 20-session changes use €/MWh for TTF and $/bbl for oils. The final row uses each market's base round trip as one unit. The pool counts 333 events on **306 dates**, averaging simultaneous observations. [Clusters](date_clusters.csv) · [Coverage](coverage.csv)

| Market | n | Gross | Cost | Net | Net early / late | Pairs | Extra after cost | Raw / matched q | Grade |
|---|---:|---:|---:|---:|---|---:|---:|---|---|
| TTF | 34 | 1.010 | 1.080 | −0.070 | — / −0.070 | 24 | +1.908 | .131 / .255 | C |
| WTI | 98 | 0.305 | 0.360 | −0.055 | −0.140 / −0.020 | 98 | −0.320 | .538 / .744 | C |
| Brent | 81 | 0.120 | 0.360 | −0.240 | +0.210 / −0.875 | 81 | +0.250 | .303 / .087 | C |
| RBOB gasoline | 77 | −0.538 | 1.008 | −1.546 | −1.306 / −1.691 | 74 | −0.382 | .999 / .974 | D |
| Heating oil / ULSD | 43 | 0.235 | 1.008 | −0.764 | −0.861 / −0.651 | 43 | −0.731 | .627 / .999 | C |
| Equal date | 306 | 0.567 | 2.000 | −1.407 | −1.622 / −1.144 | 295 | 0.000 | .131 / .084 | C |

- **Brent is the relative exception.** Its matched rank clears the cut and its median excess after cost stays positive in both eras, +0.75 and +0.07. Recent matched days widened by 1.23 at the median. The signals themselves widened 0.515 gross and lost 0.875 net. Beating a weak comparison and delivering a positive payoff are separate claims.
- The pool clears the matched rank cut but has zero median extra after cost, negative in the early era. Removing Brent lifts matched q to .465. TTF has no completed early signal. Dropping crude or products leaves Henry's matched q at .999. Dropping all energy leaves no observations. [Class and market deletions](class_cut.csv)
- [Two thousand synchronized circular shifts](shifts.csv.gz) test 21 raw and 21 matched rank statistics in one 10% false-discovery family. Five raw and two matched statistics pass. The rank check concerns relative location across the distribution. It does not test whether the paired median pays costs. All [C and D reasons](grade_notes.md) and [3–9 case samples](thin.csv) are retained.

**How much can the test rule out?** A median shifted M1–M6 fall sample has just 10 eligible pairs versus 45 observed. In 81 of 2,000 shifts none are eligible and the draw counts against significance. The weak matched result cannot establish zero effect. The case against a durable directional effect rests on what happens after rises, in the fresh decade and on first entries.

**What would change the assessment.** Fresh, non-overlapping falls would need to outperform well-matched quiet dates after costs, with support from multiple winters and a result that survives holding the original contracts. The current evidence supports seasonal narrowing as the baseline. The incremental information in the fall remains unproven.
