## PRIOR RESEARCH

**The open question is whether a turn visible at publication adds information once price momentum has changed.** [A69](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/ed9ce0e3b785bc97c8fbfaba76cda49ada7b192d/docs/altdata.md) found no qualifying result in its full-sample market tests. [C01](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/c6cfd84df28b3c2a50497035727c343dff599985/research/c01/study.md) found no improvement that cleared its conditional performance tests. We reuse their inputs and leave those tests closed.

- **Which clock matters?** [Bry–Boschan](https://www.nber.org/system/files/chapters/c2148/c2148.pdf) dates historical extremes. The [NBER](https://www.nber.org/research/business-cycle-dating/business-cycle-dating-procedure-frequently-asked-questions) and [euro-area committee](https://eabcn.org/dbc/peaksandtroughs/chronology-euro-area-business-cycles) announce them later. The [OECD CLI](https://www.oecd.org/content/dam/oecd/en/data/methods/Interpreting_OECD_Composite_Leading_Indicators.pdf) anticipates fluctuations around trend, which can turn while output is still growing. The timing comparison needs separate observation, publication and recognition dates.
- **Early release versus early warning.** [Korea’s first twenty days](https://www.uobgroup.com/web-resources/uobgroup/pdf/research/MN_200221A.pdf) can reflect holiday shifts. [Taiwan electronics orders](https://www.imf.org/-/media/files/publications/wp/2018/wp1822.pdf) tracked the handset export cycle almost simultaneously. A useful nowcast can still give no advance warning of a market turn.
- **Policy.** Returns measured from a [final hike](https://www.fpa-neo.org/wp-content/uploads/Putnam-Active-Insights-_-Market-Performance-after-Fed-Pause.pdf) benefit from hindsight. [Insurance and recession cuts](https://www.allianzgi.com/en/insights/fed-rate-cuts-and-asset-returns) had very different equity outcomes. [The dollar moved both ways](https://www.maybank2u.com.sg/iwov-resources/sg/pdf/investment-insurance/fx/2024/mar/insight28.pdf) after easing began. Those retrospective averages provide context only.
- **Tails.** [Longin–Solnik](https://longin.fr/Recherche_Publications/Articles_pdf/Longin_Solnik_Extreme_corelation_of_international_equity_market.pdf) found stronger downside dependence in equities. [Forbes–Rigobon](https://onlinelibrary.wiley.com/doi/10.1111/0022-1082.00494) showed how higher variance alone can exaggerate comovement. Even after adjustment, [selecting on the move itself](https://www.federalreserve.gov/pubs/ifdp/1997/597/ifdp597.pdf) can distort the comparison.
- **FX.** [Fixing flows](https://www.sciencedirect.com/science/article/abs/pii/S1386418114000779), [year-end funding](https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress) and [carry unwinds](https://www.nber.org/system/files/working_papers/w14473/w14473.pdf) act on different clocks. [CFTC changes](https://www.newyorkfed.org/medialibrary/media/research/epr/04v10n1/0405klitpdf.pdf) closely tracked concurrent returns and gave little guidance for the next week. A regime correlation describes joint risk. Any incremental warning needs a separate comparison against matched dates.

[Source register](prior_research.csv) · 49 entries and 59 distinct links checked on 2026-12-17 UTC. Access notes distinguish public reports, extracts, abstracts and repository sources. Exa supplied indexed text where direct publisher access was limited. All C08 comparisons are **DESCRIPTIVE**.

## What stands out

**[Joint hit rates](#joint-hit-rate-vs-rho-where-they-disagree)** · After a large move, higher individual hit rates explain most of the three-month increase. The Fed split in AUDUSD and USDJPY depends on direction. The opening figures below retain the original screen. The [combined family](joint_screen.csv) includes the new tests.

**DESCRIPTIVE · 2026-12-16 · 87,291 comparisons, 54,961 testable, 0 BH flags at 10%.** The smallest adjusted q was 0.152. US 2s10s merits a closer look. The evidence for a broad lead requirement is weak. The [research list](leads_for_pm.md) contains 15 hypotheses. None of the 67 alternative series made the list. The shortlist uses both periods and has no independent validation.

- **The cleanest timing result is US 2s10s before equity recovery.** A confirmed steepening came before 30/42 (71.4%) S&P 500 stabilisations after 10% declines, against 53.1% for matched dates. The median lead was 158.5 days. It also preceded 17/23 (73.9%) after 15% declines, versus 54.7%. But 20/43 mature turns were false alarms, and 30 hits used only 22 distinct latest releases.
- **Other country leaders are less convincing.** US factory hours recovered before 16/22 (72.7%) final Fed cuts versus 55.8% matched. US output weakened before 20/29 (69.0%) DXY peaks versus 51.1%. US manufacturing PMI led 22/27 (81.5%) production troughs against 60.7%, with only 4 strict cases. Chinese orders led 21/23 (91.3%) CSI 300 lows after 10% declines versus 76.2%, but barely beat the early benchmark. [All countries and families](#first-ranked-lead-by-economy-and-event-family).
- **Downside co-movement did not ensure advance warning.** Japan's CLI and production correlated 0.87 in 52 joint bottom-decile months, 0.82 after variance correction, versus 0.57 overall. Yet the published CLI preceded only 7/22 (31.8%) production troughs against 42.7% matched. The timing and exceedance questions give different answers.
- **The typical big-move jump disappeared after variance correction.** Across 156 directed daily FX comparisons with ≥100 selected returns, median absolute correlation went from 0.45 overall to 0.61 on big days and 0.28 adjusted. Weekly figures were 0.46, 0.67 and 0.33 across 156 comparisons. The adjustment is directional and can overcorrect when selection is on X itself.
- **Policy and stress can pull the same two currencies in opposite directions.** AUDUSD against USDJPY was −0.51 adjusted when the latest Fed action was a hike and +0.19 when it was a cut (1,225 and 570 days). Weekly signs agreed. Shared USD strength pushes the quotes opposite ways, while simultaneous AUD weakness and JPY strength push both lower. Several shocks can produce this pattern. [Regime maps](charts/README.md).
- **Crowded USD after a short equity decline is unidentified.** SPX provided 0 qualifying cases. No individual matched currency–index comparison had more than 2 observations. A result using all stabilisations would answer a different question.
- **Requiring an earlier lead turn cost coverage.** Across 3,142 comparisons in 2000–17 and 4,245 from 2018, the median precision gain against matched desk turns was 0.0 and 0.0 percentage points. Median event coverage changed by −25.0 and −20.0 points. Several desk turns around one episode can flatter precision.

[As-of state](current_state.md) · [Event profiles](charts/README.md#event-time-profiles) · [Definitions](definitions.md) · [Source gaps](data_notes.md) · [Self-checks](#self-checks)

## Scope and screen

**DESCRIPTIVE** · [A69](../../docs/altdata.md) supplied the official-target map and the motivation for conditioning. The same public tab series can have multiple official links. The [source register](data_notes.md) separates published links from replacement comparisons. The [revision ledger](revisions.json) pins the original C01 regime code and FX reader, C04 histories, CFTC files, volatility marks and trend labels.

| Comparison | Rows | Testable | Raw p < 5% | BH 10% |
|---|---:|---:|---:|---:|
| [Lead turns](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/turning_point_table.csv) | 14,840 | 8,623 | 42 | 0 |
| [Tails and windows](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/tail_corr.csv) | 10,836 | 5,487 | 244 | 0 |
| [FX regimes](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/fx_regime_corr.csv) | 43,684 | 30,080 | 2,653 | 0 |
| [Desk comparisons](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/confirmation.csv) | 16,251 | 9,713 | 671 | 0 |
| [After stabilisation](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/stabilisation.csv) | 1,680 | 1,058 | 111 | 0 |
| **Total** | **87,291** | **54,961** | **3,721** | **0** |

All five grids enter **one** Benjamini–Hochberg calculation. An unavailable p contributes one to the adjustment. The 32,330 blanks include explicit gaps and estimates with weak support. Period variants count, chart summaries and duplicate metrics do not. The tests are dependent. There was no locked period, Romano–Wolf stepdown or SPA in this scan.

With 1,000 draws, 568 rows attained 1/1,001 and 6 lay below it. At that Monte Carlo limit a rank of at least 873 would be needed for the 10% line. That resolution and the broad denominator both restrict power. A blank screen cannot establish independence.

### Event dates, recognition and coverage

| Calendar | Labels | Earliest event | Latest event | Latest recognition | Retrospective only |
|---|---:|---|---|---|---:|
| [policy](events/policy.csv) | 2,113 | 1946-10-14 | 2026-12-15 | 2026-12-15 | 136 |
| [equity](events/equity.csv) | 7,813 | 1928-05-14 | 2026-12-03 | 2026-12-03 | 0 |
| [fx](events/fx.csv) | 350 | 1972-03-09 | 2026-10-12 | 2026-10-20 | 0 |
| [macro](events/macro.csv) | 1,985 | 1921-03-31 | 2026-06-30 | 2026-12-01 | 970 |
| [crowded](events/crowded.csv) | 23 | 2014-09-03 | 2026-11-30 | 2026-11-30 | 0 |
| [tax](events/tax.csv) | 56 | 1971-04-15 | 2026-04-15 | 2026-04-15 | 0 |

The first four calendars supply event targets. Crowded recoveries and filing dates condition the FX comparisons. A decision can carry more than one label. The euro-area calendar is shared by member economies. Count neither the shared dates nor the two equity drawdown thresholds as independent repeats.

- **Policy.** A reversal or a gap of at least six calendar months starts a new spell. To qualify as last, a move also needs six months of observation without another move in the same direction before the anniversary. First and second, penultimate and last are scored separately. The [bank ledger](policy_coverage.csv) distinguishes published decisions from effective-date proxies. China uses lending rates then the one-year LPR. Singapore uses documented band changes.
- **Markets.** A drawdown peak is recognised at the threshold breach. A low is confirmed at the first close above the previous 20-session high, also the stabilisation date. FX extremes require a scaled two-standard-deviation move over 21, 42 or 63 weekdays and a one-standard-deviation, 21-day-scaled retracement within 21 weekdays. The [FX ledger](fx_coverage.csv) separates complete 17:00 New York rolls from limited closing-hour supplements. DXY is an exchange index.
- **Activity.** Sequential Bry–Boschan dates require observations on both sides of a candidate. NBER and euro-area committee calls use announcement dates. The [macro ledger](macro_map.csv) distinguishes growth cycles from formal recessions.

The [lead ledger](lead_coverage.csv) has 154 series, comprising 67 alternative, 18 classic and 69 macro histories. There are 41,359 post-launch monthly assessments and 18,148 strict ones. Only 17 alternative series have any strict observations. This is a selected universe of surviving or archived series. It cannot recover discontinued vintages.

**Two clocks answer different questions.** Part 1 compares already released turns with the eventual dated extreme. Its broad sample includes revised histories with the stated lags. The strict variant requires eligible releases and targets. Part 3 scores only subsequent recognition, with the prior turn already public when the desk condition occurs. Tail and FX correlations measure contemporaneous risk. They do not use an entry clock.

## Part 1 · What turned first

**DESCRIPTIVE** · [Full comparison](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/turning_point_table.csv) · [Published assessments](lead_calendar.csv.gz) · [Matched phase](phase_changes.csv.gz)

A lead turns when its trailing three-month mean makes a strict local extreme with two months on either side. The latest input release determines when that assessment counts. The sign is oriented toward activity. For each event, look back **30–270 calendar days** for a release in the expected direction, requiring at least seven assessment dates and a known prior-day phase. The most recent qualifying turn determines the reported lead.

The four rate columns show **hits/evaluable events · placebo hit rate**. Random dates preserve calendar month and local phase within the sample, including fixed matches. False alarms instead start with all fully followed lead turns. The denominator is printed before the observed and matched false-alarm fractions. Several eligible events can credit the same release. A dash marks no matched event. The full file adds control ranges, percentiles, support and raw p.

### Classic and macro histories

| Lead → event | All · control | Median [range] days | Alarms / false / control | 2000–17 · control | 2018+ · control | Strict · control |
|---|---:|---:|---:|---:|---:|---:|
| US 2s10s → SPX 10% stabilisation | 30/42 · 53.1% | 158.5 [38–269] | 43 / 46.5% / 58.5% | 12/19 · 49.6% | 6/8 · 52.7% | 30/42 · 53.7% |
| US 2s10s → SPX 15% stabilisation | 17/23 · 54.7% | 133 [38–237] | 43 / 67.4% / 73.9% | 7/11 · 54.6% | 4/5 · 54.2% | 17/23 · 55.0% |
| US manufacturing PMI → IP_USA trough | 22/27 · 60.7% | 121.5 [30–242] | 78 / 69.2% / 79.1% | 7/7 · 68.8% | 3/3 · 62.5% | 4/4 · 73.3% |
| US payrolls → Fed last hike | 13/23 · 36.2% | 144 [34–244] | 37 / 67.6% / 80.9% | 3/3 · 53.6% | 0/2 · 57.2% | 4/7 · 45.9% |
| US industrial production → DXY peak | 20/29 · 51.1% | 178.5 [36–256] | 48 / 60.4% / 70.1% | 6/10 · 51.5% | 4/4 · 88.1% | 20/29 · 51.2% |
| Chinese manufacturing orders → CSI300 10% trough | 21/23 · 76.2% | 125 [34–267] | 17 / 23.5% / 31.5% | 4/5 · 79.5% | 17/18 · 79.7% | 21/23 · 75.9% |
| Brazil CLI → IP_BRA trough | 8/13 · 42.1% | 135.5 [30–180] | 28 / 71.4% / 78.7% | 4/6 · 51.0% | 3/4 · 51.0% | 6/7 · 56.2% |
| Euro-area CLI → SX5E 10% peak | 13/25 · 38.1% | 196 [46–269] | 9 / 0.0% / 35.0% | 8/18 · 36.7% | 5/7 · 54.9% | 13/25 · 38.6% |
| Japan CLI → IP_JPN trough | 7/22 · 42.7% | 150 [30–213] | 40 / 77.5% / 77.4% | 5/6 · 71.4% | 0/3 · 10.1% | 5/9 · 59.5% |

- **Curve shape matters.** Both thresholds give a similar improvement. On the shallower declines the strict count stays at 30/42 (71.4%) against 53.7%. The typical gap of 158.5 days leaves considerable scope for another shock. Front-end easing and a higher term premium have different interpretations. The data here do not separate them.
- **China orders merit an episode-level check.** There were 14 distinct latest releases behind 21 hits. The earlier period's advantage was only +0.5 percentage points on 5 troughs. Calendar shifts around the lunar new year can matter more than this margin.
- **Last hikes are a difficult target.** Even an all-history payroll comparison with a sizable advantage had 0/2 (0.0%) in the later period against 57.2%. The last hike itself is classified only after the wait. It cannot be identified at that meeting.

### Alternative histories

| Lead → event | All · control | Median [range] days | Alarms / false / control | 2000–17 · control | 2018+ · control | Strict · control |
|---|---:|---:|---:|---:|---:|---:|
| EIA gasoline → SPX 15% peak | 15/17 · 74.8% | 124 [38–270] | 47 / 63.8% / 71.9% | 11/11 · 81.6% | 3/5 · 60.2% | 3/5 · 67.6% |
| Initial claims → NBER peak | 5/6 · 62.4% | 113 [88–233] | 57 / 93.0% / 92.9% | 2/2 · 91.1% | 1/1 · 79.1% | 2/2 · 87.9% |
| EIA jet fuel → Fed penultimate cut | 7/7 · 81.1% | 138 [62–242] | 50 / 86.0% / 87.2% | 2/2 · 82.5% | 3/3 · 91.8% | 3/3 · 90.7% |
| Korea 20-day exports → KOSPI 15% trough | 4/6 · 52.6% | 96.5 [35–202] | 8 / 62.5% / 63.2% | — | 4/6 · 52.2% | 4/6 · 56.3% |
| Korea 20-day imports → KOSPI 15% stabilisation | 5/6 · 62.2% | 50 [36–261] | 9 / 44.4% / 53.9% | — | 5/6 · 61.2% | 5/6 · 63.8% |
| Taiwan export orders → PMI_TWN peak | 4/6 · 51.7% | 108 [31–213] | 11 / 72.7% / 74.4% | 2/3 · 55.4% | 2/3 · 48.9% | — |
| NSW power demand → ASX200 10% trough | 22/22 · 90.0% | 146.5 [41–270] | 46 / 52.2% / 58.3% | 16/16 · 92.8% | 6/6 · 89.1% | — |
| German truck toll → DAX 10% peak | 6/6 · 90.2% | 171.5 [62–229] | 8 / 37.5% / 49.5% | — | 6/6 · 90.5% | — |
| US WEI → NDX 10% stabilisation | 5/9 · 47.2% | 89 [49–188] | 5 / 0.0% / 32.9% | — | 5/9 · 47.9% | 5/9 · 47.1% |

- **The most impressive raw fractions often have easy benchmarks.** Electricity demand and truck tolls turn often enough to cover most random dates. Gasoline's early apparent advantage vanished after 2017. Strict coverage gave 3/5 (60.0%) against 67.6%, with 12/15 false alarms. Korea's early trade prints and Taiwan orders have too few independent cycles to separate a lead from a volatile nowcast.
- **Breadth is the limiting factor.** Of 67 tab series, 20 supported even one comparison with five events and only 14 met the ranking minimum anywhere. The largest matched counts for China MoT container throughput and PortWatch China exports were 2 and 3. Backfilled history cannot create earlier releases. See [tab sources](alt_notes.md).

![US curve around equity turns, with monthly controls](charts/events/USA/curve2_equity10.png)

The [event gallery](charts/README.md) standardises paths from 12 months before through 12 months after each event. Thin paths are individual episodes, bold paths the median and dashed paths the matched reference where available. The plots combine same-direction family labels in the same month and require complete paths. Their counts differ from the single-label publication tests.

### First-ranked lead by economy and event family

**DESCRIPTIVE** · Each cell identifies the top series and target, then hits/events and the matched fraction. H is a high, L a low and S stabilisation. † marks a tie or worse than matched dates even for the best eligible series. A dash means no rankable comparison.

Rank eligible rows by excess hit rate times n/(n+10) with at least five cases, five with alternatives and five in strata spanning multiple years. The [top-three table](best_by_economy.csv) gives 160 economy–family combinations, 121 with a rankable comparison. Ranking rewards coverage but selecting among several labels inflates apparent success. The [research shortlist](leads_for_pm.md) also requires split-period support, a minimum advantage and a false-alarm check. The two lists deliberately answer different questions.

| Economy | Equities · 15% | Equities · 10% | Policy | FX | Activity |
|---|---|---|---|---|---|
| AUS | au_nsw_demand<br>ASX200 S<br>11/11 · 90% | au_nsw_demand<br>ASX200 L<br>22/22 · 90% | CLI_AUS<br>RBA first cut<br>5/9 · 37% | CLI_AUS<br>AUDJPY H<br>6/7 · 68% | copper_gold<br>IP_AUS H<br>8/11 · 61% |
| BRA | CLI_BRA<br>BOVESPA L<br>22/41 · 49% | CLI_BRA<br>BOVESPA L<br>36/71 · 47% | CLI_BRA<br>BCB last hike<br>8/9 · 65% | — | CLI_BRA<br>IP_BRA L<br>8/13 · 42% |
| CAN | IP_CAN<br>TSX S<br>17/22 · 71% | CLI_CAN<br>TSX H<br>20/40 · 45% | IP_CAN<br>BoC last cut<br>5/5 · 68% | CLI_CAN<br>USDCAD L<br>8/10 · 61% | IP_CAN<br>CLI_CAN L<br>11/14 · 61% |
| CHE | CLI_CHE<br>SMI S<br>7/9 · 51% | CLI_CHE<br>SMI H<br>14/24 · 51% | CLI_CHE<br>SNB last cut<br>3/5 · 54% | CLI_CHE†<br>USDCHF L<br>6/15 · 55% | CLI_CHE<br>IP_CHE H<br>5/6 · 59% |
| CHL | copper_gold<br>IPSA H<br>6/7 · 65% | IP_CHL<br>IPSA L<br>12/13 · 80% | copper_gold<br>BCCh last hike<br>5/6 · 64% | — | copper_gold<br>CLI_CHL L<br>5/5 · 51% |
| CHN | ORDERS_CHN<br>CSI300 L<br>11/12 · 78% | ORDERS_CHN<br>SHCOMP L<br>17/18 · 78% | copper_gold<br>PBoC penultimate cut<br>6/7 · 67% | ORDERS_CHN<br>USDCNH H<br>6/7 · 80% | copper_gold<br>IP_CHN L<br>7/10 · 51% |
| DEU | IP_DEU<br>DAX S<br>15/19 · 64% | CLI_DEU<br>DAX L<br>25/58 · 35% | IP_DEU<br>Bundesbank second cut<br>7/8 · 58% | IP_DEU†<br>EURUSD L<br>5/9 · 64% | CLI_DEU†<br>IP_DEU H<br>6/23 · 32% |
| EMU | IP_EMU<br>SX5E H<br>11/12 · 75% | CLI_EMU<br>SX5E H<br>13/25 · 38% | CLI_EMU<br>ECB last cut<br>5/8 · 44% | CLI_EMU<br>EURJPY H<br>4/7 · 38% | CLI_EMU†<br>IP_EMU H<br>1/7 · 34% |
| ESP | CLI_ESP<br>IBEX S<br>15/30 · 49% | IP_ESP<br>IBEX L<br>21/32 · 62% | IP_ESP<br>ECB last cut<br>9/10 · 76% | CLI_ESP<br>EURUSD H<br>8/11 · 54% | IP_ESP<br>CLI_ESP L<br>4/5 · 74% |
| FRA | CLI_FRA<br>CAC L<br>13/25 · 41% | CLI_FRA<br>CAC L<br>24/50 · 41% | CLI_FRA<br>ECB penultimate cut<br>5/6 · 48% | CLI_FRA<br>EURUSD L<br>7/15 · 33% | CLI_FRA<br>IP_FRA H<br>5/14 · 33% |
| GBR | IP_GBR<br>FTSE S<br>11/13 · 69% | IP_GBR<br>FTSE H<br>19/25 · 72% | CLI_GBR<br>BoE second cut<br>16/32 · 35% | CLI_GBR<br>GBPUSD H<br>4/6 · 46% | IP_GBR<br>CLI_GBR L<br>16/20 · 72% |
| HKG | hk_mainland†<br>HSI H<br>5/7 · 80% | hk_mainland<br>HSI L<br>7/11 · 62% | — | — | — |
| IDN | CLI_IDN<br>JKSE L<br>12/28 · 33% | CLI_IDN<br>JKSE L<br>17/41 · 36% | CLI_IDN<br>BI last cut<br>5/7 · 60% | — | CLI_IDN<br>IP_IDN L<br>4/7 · 51% |
| IND | CLI_IND<br>NIFTY H<br>10/28 · 33% | CLI_IND†<br>NIFTY H<br>21/57 · 39% | CLI_IND<br>RBI first hike<br>5/7 · 50% | — | IP_IND<br>CLI_IND L<br>6/7 · 77% |
| IRL | — | — | IP_IRL<br>ECB penultimate cut<br>4/5 · 72% | CLI_IRL<br>EURUSD H<br>6/7 · 73% | CLI_IRL<br>IP_IRL H<br>6/8 · 73% |
| ITA | CLI_ITA<br>FTSEMIB H<br>15/26 · 51% | CLI_ITA<br>FTSEMIB H<br>28/48 · 52% | IP_ITA<br>ECB penultimate cut<br>6/7 · 69% | CLI_ITA<br>EURUSD H<br>9/11 · 51% | IP_ITA<br>CLI_ITA H<br>6/8 · 62% |
| JPN | IP_JPN<br>TOPIX L<br>12/17 · 62% | IP_JPN<br>TOPIX H<br>16/23 · 68% | CLI_JPN<br>BoJ penultimate hike<br>4/6 · 29% | CLI_JPN<br>USDJPY L<br>12/17 · 61% | IP_JPN<br>CLI_JPN H<br>10/21 · 44% |
| KOR | kr_imp20<br>KOSPI S<br>5/6 · 62% | kr_exp10<br>KOSPI H<br>11/12 · 79% | CLI_KOR<br>BoK first hike<br>6/11 · 40% | — | IP_KOR<br>CLI_KOR H<br>7/9 · 66% |
| MEX | CLI_MEX<br>MXX S<br>17/29 · 53% | CLI_MEX<br>MXX S<br>30/51 · 56% | CLI_MEX†<br>Banxico first cut<br>3/5 · 60% | — | IP_MEX<br>CLI_MEX H<br>7/9 · 68% |
| MYS | — | IP_MYS<br>KLSE L<br>6/6 · 80% | — | — | — |
| NLD | CLI_NLD<br>AEX S<br>7/14 · 35% | CLI_NLD<br>AEX S<br>16/32 · 40% | CLI_NLD<br>ECB last cut<br>5/9 · 40% | IP_NLD†<br>EURUSD H<br>7/10 · 72% | CLI_NLD<br>IP_NLD L<br>4/8 · 36% |
| NOR | IP_NOR<br>OSEBX H<br>5/5 · 84% | IP_NOR<br>OSEBX H<br>7/7 · 89% | IP_NOR<br>Norges first hike<br>12/12 · 80% | — | — |
| NZL | — | — | — | — | — |
| PHL | IP_PHL<br>PSEI S<br>5/5 · 95% | IP_PHL<br>PSEI H<br>12/12 · 93% | — | — | — |
| SGP | IP_SGP<br>STI H<br>8/8 · 91% | IP_SGP<br>STI S<br>19/19 · 95% | IP_SGP<br>MAS first cut<br>8/8 · 92% | IP_SGP†<br>USDSGD H<br>12/13 · 93% | — |
| SWE | CLI_SWE†<br>OMX30 H<br>3/8 · 43% | CLI_SWE<br>OMX30 H<br>12/22 · 52% | CLI_SWE<br>Riksbank first cut<br>4/6 · 35% | — | CLI_SWE<br>IP_SWE L<br>3/5 · 31% |
| THA | IP_THA†<br>SET S<br>3/5 · 67% | IP_THA<br>SET H<br>8/9 · 87% | — | — | — |
| TWN | tw_orders<br>TAIEX H<br>31/44 · 65% | IP_TWN<br>TAIEX H<br>15/22 · 66% | tw_orders<br>CBC first cut<br>10/12 · 75% | — | tw_orders<br>PMI_TWN H<br>4/6 · 52% |
| USA | curve2<br>SPX S<br>17/23 · 55% | curve2<br>SPX S<br>30/42 · 53% | curve2<br>Fed penultimate hike<br>10/13 · 51% | IP_USA<br>DXY H<br>20/29 · 51% | PMI_USA<br>IP_USA L<br>22/27 · 61% |
| VNM | IP_VNM<br>VNINDEX H<br>5/5 · 84% | IP_VNM<br>VNINDEX H<br>8/9 · 81% | — | — | — |
| WLD | — | — | — | — | copper_gold<br>IP_WLD L<br>5/7 · 54% |
| ZAF | CLI_ZAF<br>JSE40 H<br>8/16 · 38% | IP_ZAF<br>JSE40 H<br>21/24 · 78% | CLI_ZAF<br>SARB second cut<br>3/5 · 39% | — | CLI_ZAF<br>IP_ZAF L<br>4/7 · 46% |

Economies are kept separate throughout. In particular, several countries' CLI comparisons with EURUSD and the ECB reuse exactly the same target calendar. The global series and euro-area aggregate have their own rows in the [country map](market_map.csv).

### Tail dependence and event windows

**DESCRIPTIVE** · [All coefficients, 90% intervals, likelihood fits and controls](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/tail_corr.csv). Each numerator counts paired months or quarters, each denominator the entire paired sample. Use the unsmoothed, activity-oriented transform for the reference month. The unemployment comparison reverses its sign. Rates are changes in basis points and markets use log returns.

Forbes–Rigobon (FR) rescales the conditional coefficient to the lead's base variance. The same correction applies to every FX comparison below, using the focal quote. The adjustment can increase the magnitude when the selected variance is smaller. Simultaneous selection on both variables can still distort it.

Of 3,096 same-side tail comparisons, 555 allowed a test and 163 also supported the finite-threshold Longin–Solnik likelihood ratio. Among 1,668 alternative-data tail comparisons the median joint count was 1 and just 68 supported a test. The remaining 7,740 rows in the full grid are event windows.

| Series → target | Selection | n/base | Base | Raw | FR | Shift FR | Gaussian FR | LR p | Screen p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CLI_JPN → IP_JPN | lo10 | 52/810 | +0.57 | +0.87 | +0.82 | +0.58 | +0.40 | <0.001 | 0.005 |
| CLI_JPN → IP_JPN | hi90 | 16/810 | +0.57 | −0.50 | −0.70 | +0.43 | +0.40 | — | 0.282 |
| IP_USA → SPX | lo20 | 58/1184 | +0.01 | +0.40 | +0.43 | −0.01 | +0.01 | <0.001 | 0.005 |
| claims → USA_UNRATE | hi90 | 33/702 | +0.58 | +0.66 | +0.98 | +0.83 | +0.41 | <0.001 | 0.076 |
| dts_withheld → SPX | lo20 | 13/242 | −0.02 | −0.35 | −0.72 | +0.01 | −0.01 | — | 0.033 |
| curve2 → SPX | equity15_3 | 316/606 | 0.00 | −0.02 | −0.02 | 0.00 | — | — | 0.524 |
| curve2 → SPX | equity10_3 | 492/606 | 0.00 | −0.03 | −0.03 | 0.00 | — | — | 0.127 |
| curve2 → SPX | equity10_6 | 562/606 | 0.00 | −0.01 | −0.01 | 0.00 | — | — | 0.072 |

- **Two benchmarks.** The shift column rotates the time mask across paired observations. The Gaussian column asks how much dependence a constant full-sample correlation would yield after the same joint truncation. The Longin–Solnik test fits censored extreme dependence. Its parameter differs from Pearson correlation. Where available, take the larger p from that likelihood comparison and the paired block test against Gaussian truncation. Use the block comparison alone elsewhere. Dashes mark unavailable or inapplicable quantities.
- **Japan shows uneven tail estimates.** With both series in the bottom tenth, raw r was +0.87 against Gaussian +0.20. Correcting both leaves +0.82 against +0.40. The upper tenth has far fewer observations. Timing remains weak on both sides. The released CLI led 7/23 (30.4%) peaks versus 37.1% and 7/22 (31.8%) troughs versus 42.7%. The downturn comparison does not isolate the value of individual pre-release inputs or revisions.
- **Broad windows can lose contrast.** The suffix in equity10_6 means a union of ±6-month windows around the 10% family, including every eligible index and label once per month. This captures 92.7% of the 2s10s–SPX observations. Unlike joint tails, window tests compare FR with the paired base. Shared market definitions and overlapping windows limit how much can be inferred. The small US withholding sample also shows how unstable a large corrected coefficient can be.

## Part 2 · FX correlations by regime

**DESCRIPTIVE** · [All 43,684 cells](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/fx_regime_corr.csv) · [FX-only medians](fx_summary.csv) · [Heat maps](charts/README.md) · [Return clocks](definitions.md#returns-and-state-dates)

Use the same observed weekday endpoints for both legs and Friday to Friday for weekly returns. The base includes every paired observation with that regime observable. The separate whole-history columns retain earlier dates before state coverage. The unconditional coefficient can consequently vary across state families for the same pair. Weekly calendar windows count a week containing a qualifying day. Other weekly states use Friday status.

### How much of the stress effect remains?

These are unweighted medians over **ordered FX comparisons only**, including DXY and observed crosses, with at least 100 daily or 20 weekly selected observations. Underlying quotes are observed. Both X–Y and Y–X appear because the variance correction and event may depend on X. The composition differs across states. Each row links to the full currency and driver map.

Counts are pairs / median selected n. The arrows show median absolute correlation at base, selected and after FR. Control is the median absolute value of each cell's mean shifted FR. Δ is the median within-pair change in absolute correlation after correction. It need not equal the difference between the column medians.

| Regime | Daily counts | Base → raw → FR | Control | Δ | Weekly counts | Base → raw → FR | Control | Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Focal move >2σ](charts/regimes/big_move.png) | 156 / 303 | 0.45 → 0.61 → **0.28** | 0.46 | −0.14 | 156 / 61 | 0.46 → 0.67 → **0.33** | 0.48 | −0.09 |
| [High VIX](charts/regimes/vix_hi.png) | 236 / 804 | 0.41 → 0.43 → **0.34** | 0.44 | −0.06 | 236 / 166 | 0.44 → 0.46 → **0.40** | 0.47 | −0.03 |
| [High realised vol](charts/regimes/rv_hi.png) | 163 / 1110 | 0.43 → 0.46 → **0.34** | 0.44 | −0.07 | 161 / 224 | 0.46 → 0.51 → **0.38** | 0.47 | −0.05 |
| [SPX drawdown ≥10%](charts/regimes/sp_dd.png) | 156 / 2299 | 0.45 → 0.50 → **0.40** | 0.46 | −0.03 | 156 / 463 | 0.46 → 0.50 → **0.41** | 0.48 | −0.02 |
| [SPX recovery, month one](charts/regimes/sp_stab1.png) | 156 / 370 | 0.45 → 0.50 → **0.40** | 0.46 | −0.04 | 156 / 72 | 0.46 → 0.44 → **0.39** | 0.47 | −0.04 |
| [SPX recovery, month two](charts/regimes/sp_stab2.png) | 156 / 355 | 0.45 → 0.50 → **0.46** | 0.46 | +0.01 | 156 / 73 | 0.46 → 0.59 → **0.50** | 0.47 | +0.06 |
| [Fed hike](charts/regimes/fed_hiking.png) | 156 / 1159 | 0.45 → 0.51 → **0.50** | 0.45 | +0.04 | 156 / 232 | 0.46 → 0.49 → **0.50** | 0.46 | +0.02 |
| [Fed cut](charts/regimes/fed_cutting.png) | 234 / 319 | 0.41 → 0.40 → **0.39** | 0.44 | −0.03 | 270 / 59 | 0.41 → 0.55 → **0.48** | 0.44 | +0.04 |
| [Fed hold](charts/regimes/fed_hold.png) | 240 / 3581 | 0.41 → 0.41 → **0.42** | 0.41 | +0.01 | 240 / 722 | 0.44 → 0.44 → **0.44** | 0.45 | 0.00 |
| [Month-end](charts/regimes/month_last3.png) | 156 / 800.5 | 0.45 → 0.45 → **0.46** | 0.45 | 0.00 | 240 / 279.5 | 0.44 → 0.37 → **0.39** | 0.48 | −0.02 |
| [Quarter-end](charts/regimes/quarter_last3.png) | 156 / 268 | 0.45 → 0.44 → **0.49** | 0.45 | +0.03 | 156 / 111 | 0.46 → 0.47 → **0.50** | 0.46 | +0.04 |
| [Late December](charts/regimes/dec_last14.png) | 132 / 199 | 0.47 → 0.34 → **0.43** | 0.48 | −0.01 | 156 / 51 | 0.46 → 0.40 → **0.46** | 0.47 | +0.01 |
| [End March](charts/regimes/march_last3.png) | 0 / — | — | — | — | 126 / 29 | 0.46 → 0.52 → **0.51** | 0.46 | +0.02 |
| [Leveraged long unwind](charts/regimes/lev_long_exit.png) | 156 / 381 | 0.45 → 0.44 → **0.46** | 0.46 | +0.02 | 155 / 80 | 0.47 → 0.41 → **0.44** | 0.47 | +0.01 |

Higher raw correlations during large moves, high volatility and equity declines are particularly sensitive to the variance adjustment. Conditioning on the size of the focal return mechanically restricts the sample. FR also assumes a stable transmission relationship. Neither the raw rise nor the adjusted decline alone proves a structural change. The second recovery month looks different at weekly frequency, though successive weeks share episodes. Month-end has little common daily effect across pairs. The [DTCC marks](iv_coverage.csv) are monthly. The high implied-volatility state contributes at most 85 daily observations, below the summary minimum.

### Where the sign or magnitude changed

The table deliberately highlights large moves and potential false positives. Arrows are **signed** daily correlations. The FR difference and its 90% paired block interval are relative to the same-coverage base. Shift is the mean adjusted placebo. The two p columns compare absolute adjusted differences with circular time shifts. They are unadjusted for search. The full file reports the weekly base, raw coefficients and both types of intervals at each frequency.

| X × Y | State | Days | Base → raw → FR | Shift | Daily Δ [90%] | p | Weeks | FR / shift | Weekly Δ [90%] | p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AUDUSD × USDJPY | Hike | 1,225 | −0.12 → −0.46 → **−0.51** | −0.22 | −0.39 [−0.52, −0.26] | 0.058 | 243 | −0.56 / −0.22 | −0.43 [−0.62, −0.23] | 0.032 |
| AUDUSD × USDJPY | Cut | 570 | −0.12 → +0.29 → **+0.19** | −0.23 | +0.31 [+0.21, +0.39] | 0.273 | 108 | +0.11 / −0.24 | +0.24 [−0.03, +0.35] | 0.394 |
| AUDUSD × USDJPY | Hold | 3,943 | −0.12 → −0.16 → **−0.17** | −0.13 | −0.05 [−0.14, +0.04] | 0.660 | 796 | −0.17 / −0.15 | −0.04 [−0.18, +0.09] | 0.753 |
| AUDUSD × USDJPY | VIX high | 1,081 | −0.12 → +0.22 → **+0.16** | −0.15 | +0.27 [+0.21, +0.32] | 0.033 | 218 | +0.06 / −0.17 | +0.19 [+0.03, +0.26] | 0.318 |
| AUDUSD × USDJPY | VIX remainder | 4,657 | −0.12 → −0.30 → **−0.34** | −0.12 | −0.23 [−0.34, −0.11] | <0.001 | 929 | −0.32 / −0.14 | −0.19 [−0.37, −0.03] | 0.006 |
| AUDUSD × USDJPY | Month-end | 796 | −0.12 → −0.20 → **−0.22** | −0.12 | −0.10 [−0.19, −0.02] | 0.104 | 340 | −0.14 / −0.14 | −0.01 [−0.17, +0.15] | 0.953 |
| NZDUSD × EURGBP | Cut | 317 | −0.01 → −0.30 → **−0.33** | −0.01 | −0.33 [−0.44, −0.06] | 0.008 | 65 | −0.42 / −0.01 | −0.44 [−0.57, −0.09] | 0.013 |
| EURJPY × EURGBP | Leveraged short | 453 | +0.21 → −0.20 → **−0.18** | +0.23 | −0.39 [−0.51, −0.13] | 0.051 | 91 | −0.08 / +0.21 | −0.29 [−0.47, −0.07] | 0.081 |
| USDJPY × SPX | Hike | 1,146 | +0.27 → −0.03 → **−0.03** | +0.23 | −0.30 [−0.40, −0.20] | 0.048 | 231 | −0.17 / +0.14 | −0.34 [−0.47, −0.20] | 0.024 |
| AUDUSD × GOLD | ASX recovery 2 | 356 | +0.30 → −0.02 → **−0.01** | +0.35 | −0.31 [−0.36, −0.21] | 0.007 | 76 | +0.02 / +0.43 | −0.36 [−0.44, −0.27] | 0.013 |
| AUDUSD × DXY | VIX high | 1,054 | −0.59 → −0.50 → **−0.37** | −0.60 | +0.22 [+0.17, +0.25] | <0.001 | 214 | −0.46 / −0.64 | +0.17 [+0.10, +0.21] | <0.001 |
| AUDUSD × AU2Y-US2Y | VIX below median | 2,924 | +0.16 → +0.26 → **+0.31** | +0.16 | +0.15 [+0.10, +0.22] | 0.003 | 622 | +0.44 / +0.36 | +0.08 [+0.01, +0.15] | 0.016 |
| USDJPY × VIX | VIX below median | 3,096 | −0.27 → −0.07 → **−0.07** | −0.27 | +0.19 [+0.13, +0.27] | <0.001 | 633 | −0.13 / −0.23 | +0.10 [+0.02, +0.18] | 0.008 |
| USDSGD × BRENT | Leveraged short | 321 | −0.11 → +0.10 → **+0.11** | −0.10 | +0.22 [+0.09, +0.34] | 0.014 | 65 | +0.21 / −0.13 | +0.34 [+0.08, +0.57] | 0.034 |
| USDSGD × STI | Late December | 172 | −0.18 → +0.14 → **+0.17** | −0.17 | +0.35 [+0.17, +0.49] | 0.005 | 47 | −0.01 / −0.36 | +0.37 [−0.07, +0.54] | 0.043 |
| USDCNH × CSI300 | Leveraged long unwind | 120 | −0.13 → +0.32 → **+0.41** | −0.14 | +0.54 [−0.11, +0.69] | 0.005 | 22 | +0.45 / −0.27 | +0.71 [−0.48, +1.08] | 0.008 |
| DXY × USDJPY | Legacy long unwind | 216 | +0.44 → +0.14 → **+0.11** | +0.49 | −0.33 [−0.47, +0.13] | 0.035 | 44 | −0.17 / +0.50 | −0.60 [−0.82, +0.11] | 0.011 |
| USDTWD × US2Y | VIX remainder | 334 | −0.03 → +0.16 → **+0.25** | −0.02 | +0.28 [+0.02, +0.54] | 0.005 | 60 | +0.31 / −0.06 | +0.39 [+0.04, +0.66] | <0.001 |
| EURUSD × USDKRW | VIX high | 103 | −0.44 → −0.45 → **−0.34** | −0.45 | +0.10 [−0.07, +0.17] | 0.450 | 20 | −0.56 / −0.48 | −0.08 [−0.26, +0.06] | 0.745 |

- **Dollar versus risk shocks.** The latest C01 Fed action uses a published hike, cut or explicit hold. A hold can fall inside the broader six-month local hiking phase. AUDUSD × USDJPY after hikes had the largest absolute daily FR change among 9,539 comparisons with over 300 selected days. Its block interval excludes zero, yet the daily time-shift p is 0.058. The two questions differ. Resampling paired blocks measures estimation uncertainty. Shifting preserves the duration of the Fed runs and asks how exceptional their dates were. The sign also switches with the VIX state, so the Fed label may capture changing shock composition.
- **Changes visible at both frequencies.** NZDUSD × EURGBP in easing periods, USDJPY × SPX after hikes and AUDUSD × gold in the second month after local stabilisation all show lower FR coefficients with both change intervals below zero. EURJPY × EURGBP shares a euro leg. Other crosses can contain algebraically related quotes. DXY also embeds currencies in this grid. Repeated rows are weak corroboration. No example clears global BH.
- **Calendar and positioning.** The late-December USDSGD × STI sign does not carry to weekly closes. Market hours and holidays alone can move a close-to-close comparison. The CNH × CSI 300 result uses G10_USD, an aggregate dollar crowding proxy. Its change intervals include zero. DXY legacy unwinds also have wide uncertainty. Interpret the [contract map](cot_coverage.csv) before using a local label.
- **Thin closing evidence.** Only 16/103 daily and 6/20 weekly high-VIX EURUSD × USDKRW observations meet the complete-roll test. The adjusted changes have opposite signs. Taiwan also has thin closes. Local spreads require an actual two-year series and use market dates, including indices and rates published at different local times.

![Fed hike state, daily and weekly](charts/regimes/fed_hiking.png)

### Does the dollar fall after a crowded recovery?

**DESCRIPTIVE · Insufficient overlap.** [Every currency, index and horizon](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/stabilisation.csv). Take a 10% decline lasting 21–42 equity sessions to the low and the first 20-session breakout afterwards. The joint case requires the latest publicly usable leveraged USD basket above its trailing 80th percentile. 23 qualifying index observations fall on 20 dates. Chaining dates within 40 weekdays gives 8 clusters across all indices. SPX contributes 0 observations. The estimates keep indices separate.

Match the equity index's calendar month and previous-day phase, require valid CFTC coverage and remove overlapping case windows. The table gives **n · mean / placebo** in quoted log percent from the recovery close, using actual subsequent FX sessions. Different horizons can retain different cases after matching.

| Quote · index | USD rank | 5 sessions | 10 sessions | 20 sessions | 40 sessions |
|---|---|---:|---:|---:|---:|
| DXY · SPX | Stretched | 0 · — | 0 · — | 0 · — | 0 · — |
| USDJPY · NKY | Stretched | 1 · −0.23 / +0.32 | 1 · +0.18 / +0.45 | 1 · −3.26 / +1.07 | 1 · −0.54 / +3.07 |
| USDCNH · CSI300 | Stretched | 1 · +0.21 / −0.05 | 2 · +0.77 / −0.03 | 2 · +1.28 / −0.26 | 1 · +0.85 / −0.99 |
| DXY · SPX | Any rank | 3 · −0.05 / −0.01 | 3 · −0.10 / +0.10 | 3 · −1.56 / +0.55 | 3 · −4.61 / +1.01 |

Of 1,400 joint cells, 939 have any match, including 688 singletons. Removing non-recovery dates from the controls and requiring an unstretched recovery leaves 0/140 estimable comparisons. Repeated horizons do not increase episode count.

The broad SPX comparison produced a conspicuous −4.61 log % for DXY against +1.01 over 40 sessions. This averages just 3 recoveries (2020-04-08, 2022-10-24, 2025-05-02). None satisfies the stretched-USD condition. The small raw p of 0.002 on that row says little about a future squeeze.

## Part 3 · What a prior release adds to a desk turn

**DESCRIPTIVE** · [Paired results](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/confirmation.csv) · [Every offset to the event and to recognition](confirmation_timing.csv.gz) · [Economy breakdown](confirmation_by_economy.csv)

Take the first fresh transition at the five-day average or the specified A58 M1 or M2 change. High/low and closing-only versions are kept separate. An eligible lead must already have turned in the same economic direction 30–270 days earlier. Both arms have the same phase, price, target and release support. A success requires a recognised event **one to 63 calendar days after the desk turn**. There is no same-day credit. This measures proximity to recognition and does not measure subsequent returns.

The event ledger contains 102,120 event–desk records, including missing histories. The TL1 archive has only 30 bars per asset. No full 63-day follow-up matures for it. The two periods are stability checks. Both were visible during selection.

### Does selectivity beat keeping the same number of desk turns at random?

Medians below pool comparisons across economies without size weights, using supported rows with observable events, a defined p and at least one freely resampled selection. The matched reference selects exactly as many desk turns within each month and phase. Changes are **median within-row differences** in percentage points. Precision counts successful desk turns. Coverage counts distinct target events reached.

| Period | Rows | Median turns | Precision, desk → plus lead | Matched | Δ vs desk | Δ vs matched | Δ coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2000-17 | 3,142 | 165.5 → 106 | 8.4% → 8.6% | 8.7% | 0.0 | 0.0 | −25.0 |
| 2018+ | 4,245 | 96 → 61 | 8.1% → 8.5% | 8.3% | +0.3 | 0.0 | −20.0 |

Of 2,869 comparable cells in both periods, 777 improved precision relative to the desk alone twice. Only 394 also beat the matched subset twice. Of these, 150 retained event coverage in both periods. These are overlapping comparisons across leads, labels and markets. They do not count independent successes. Requiring an earlier release can only preserve or reduce coverage on the same set of opportunities.

### Two exceptions worth distinguishing

Both examples use the 10% equity chronology. Hits count successful desk turns divided by turns. Coverage has a different denominator, the eligible events. A lower false-alarm fraction is equivalent to better precision here.

| Lead · event | Desk | Period | Hits, desk → plus | Precision | Matched | False alarms | Coverage | Matched coverage | p |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Euro-area IP · SX5E peak | MA5 | 2000-17 | 69/298 → 69/251 | 23.2% → 27.5% | 23.9% | 76.8% → 72.5% | 13/13 → 13/13 | 97.8% | <0.001 |
| Euro-area IP · SX5E peak | MA5 | 2018+ | 72/279 → 66/202 | 25.8% → 32.7% | 27.5% | 74.2% → 67.3% | 12/12 → 12/12 | 99.6% | <0.001 |
| 2s10s · SPX stabilisation | M1_HL | 2000-17 | 94/239 → 59/113 | 39.3% → 52.2% | 43.4% | 60.7% → 47.8% | 19/19 → 13/19 | 89.5% | <0.001 |
| 2s10s · SPX stabilisation | M1_HL | 2018+ | 38/96 → 29/56 | 39.6% → 51.8% | 36.8% | 60.4% → 48.2% | 8/8 → 6/8 | 94.7% | <0.001 |

- **Euro-area IP** removed misses while preserving the count of equity peaks reached in both periods. The target is the later threshold breach that confirms a peak. Repeated five-day crossings during one decline can support the entire comparison. A fresh test would count the first crossing per decline and use dated releases.
- **2s10s** increased precision on both samples but missed recoveries that the unfiltered desk turn had reached. Trough and stabilisation share the same recognition date. Treat those labels as one episode for any follow-up. A broad improvement over matched thinning is absent.

## Joint hit rate vs rho: where they disagree

**DESCRIPTIVE · same observation cut, events, quotes and seed.** The Fed split survives for AUDUSD up with USDJPY down, but the actual payout frequency and the excess over independence tell different stories after cuts. A large currency move gives little broad evidence of stronger subsequent dependence after matching volatility. There is still no general case for requiring more confirmation before a desk turn.

[All eight tables](C08_tables.zip) · [Field guide and export](README.md#joint-tables) · [Methods fixed before measurement](definitions_v2.md) · [Screen counts](joint_screen.csv) · [Event paths](charts/joint/paths.html)

**Start with joint incidence.** J is the proportion hitting both signed strikes at expiry. I multiplies the two separate hit rates on those very same windows. X = J − I. Every change in J is the sum of a change in I (legs) and a change in X (correl). Tables here show changes in percentage points. X can rise because an initially negative association disappears. Neither a higher X nor a higher correlation guarantees more joint hits.

The rho columns concern contemporaneous returns or reference months. The FX contracts start on an observable state date and expire after 21 or 63 shared sessions. Weekly means Friday entry, with the same daily expiry clock. The state can end before expiry. A is the quoted FX rate with a 5% move. Hybrid fits B to A's native hit frequency, with one magnitude for both B signs at a given A direction. The strike can change when A changes direction. Market contracts are fitted once using history through the cut. The walk-forward desk comparison instead uses fixed market thresholds.

**How often do the signs conflict?** Of 82,233 FX cells with nonzero changes, both effective counts at least eight, estimable block intervals and a defined comparison, 41,622 (50.6%) have opposing signs for ΔX and the corrected rho change after orienting by both contract directions. These are dependent cells. This subset selects for nonconstant joint hits. The broader stress comparison below includes zero-hit cells. Changes in horizon, selection, variance and the marginal distributions all matter.

**Read the screen cautiously.** The [larger BH family](joint_screen.csv) has 1,121,205 slots, including 653,596 numeric p values and 467,609 missing values entered at one. It gives 50,180 flags at 10%, comprising 49,181 new results and 999 [old comparisons reranked](joint_v1_screen.csv.xz). The original screen stays at zero. The cluster of new small p values moves the BH cutoff for the entire family. It adds no observations to the old estimates. Both J and X count for FX and activity. Each path, recovery and desk arm contributes one slot. The 5,204 all-selected FX rows have both p values set to one.

Of 29,798 FX flags on excess dependence, **12,538 have zero selected hits**. Then X is just minus the product of the individual hit rates and the joint effective count is undefined. Among the 16,917 X flags with both effective counts at least eight and both intervals, 5,898 have a 95% ΔX interval excluding zero. The 1,000 controls match the cross of both realised-volatility quintiles, using future path volatility solely to construct the reference. They do not keep runs of adjacent starts together. The separate Hybrid block intervals address that overlap approximately. Neither procedure creates more independent episodes. No lockbox or confirmatory test was run.

### A shock in the return series need not persist to expiry

The [FX-only comparison](joint_fx_summary.csv) takes the same minimum v1 return counts and uses every ordered pair with a nonempty selected and unselected cohort. Each pair contributes four direction combinations with equal weight. These are means of cell differences, with no pooling of observations. The last two columns subtract the average of the volatility-matched draws from the selected level. The summary also gives medians, Friday starts and every supported regime.

| Daily entries · T | Pairs | Zero hits | ΔJ | Legs | Correl | J vs matched | X vs matched |
|---|---:|---:|---:|---:|---:|---:|---:|
| Focal move >2σ · 21 | 156 | 323/624 | +0.43 | +0.21 | +0.21 | +0.07 | +0.03 |
| Focal move >2σ · 63 | 156 | 198/624 | +0.67 | +0.57 | +0.10 | −0.08 | −0.05 |
| High VIX · 21 | 236 | 560/944 | +0.43 | +0.22 | +0.21 | +0.18 | +0.11 |
| High VIX · 63 | 236 | 444/944 | +1.17 | +0.84 | +0.33 | +0.29 | +0.10 |
| High realised vol · 21 | 163 | 305/652 | +0.49 | +0.22 | +0.27 | +0.15 | +0.11 |
| High realised vol · 63 | 163 | 214/652 | +0.83 | +0.71 | +0.12 | −0.01 | 0.00 |
| SPX drawdown · 21 | 156 | 257/624 | +0.51 | +0.25 | +0.26 | +0.15 | +0.08 |
| SPX drawdown · 63 | 156 | 173/624 | +1.19 | +0.91 | +0.27 | +0.21 | +0.09 |
| Month-end · 21 | 156 | 311/624 | +0.08 | +0.02 | +0.06 | +0.08 | +0.06 |
| Month-end · 63 | 156 | 172/624 | +0.16 | +0.08 | +0.08 | +0.15 | +0.08 |
| Leveraged long unwind · 21 | 156 | 476/624 | +0.09 | +0.04 | +0.05 | +0.07 | +0.04 |
| Leveraged long unwind · 63 | 156 | 380/624 | −0.42 | −0.18 | −0.24 | −0.45 | −0.23 |

After a large move, the mean 63-session gain is +0.673 points. The legs account for +0.575, leaving +0.098 from X. Relative to volatility-matched controls, the average J gap is −0.08 and X is −0.05. The median raw ΔJ is only +0.04. This supports the earlier caution about extrapolating a same-day correlation spike.

### The direction and strike matter

Each row below is for daily starts, A at 5% and the displayed absolute B strike. The rho column preserves market quote signs. Ranks are percentiles against the matched samples. Disjoint hits count the largest set of successful windows with no shared return interval. Effective n measures variation in the entire binary series. The two counts answer different questions. [Both frequencies and all directions](joint_fx_examples.csv) include hit vintages by entry year.

| 63 sessions · B strike | ρ full → FR | Hits / n · effective | J full → state | ΔJ | Legs | Correl | 95% ΔX | J / X rank | Disjoint hits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AUDUSD ↑ / USDJPY ↓ · hike · 4.2% | −0.12 → −0.51 | 101/1,192 · 51.4 | 4.69% → 8.47% | +3.79 | −0.48 | +4.27 | [−0.51, +8.56] | 100.0 / 100.0 | 5 |
| AUDUSD ↑ / USDJPY ↓ · cut · 4.2% | −0.12 → +0.19 | 28/570 · 49.0 | 4.69% → 4.91% | +0.23 | +3.13 | −2.91 | [−5.91, +1.04] | 28.0 / 0.0 | 3 |
| AUDUSD ↑ / USDJPY ↑ · cut · 4.2% | −0.12 → +0.19 | 18/570 · 86.2 | 0.82% → 3.16% | +2.34 | +2.62 | −0.28 | [−4.39, +3.21] | 100.0 / 11.9 | 4 |
| USDJPY ↑ / SPX ↓ · hike · 8.7% | +0.27 → −0.03 | 33/1,112 · 64.9 | 1.20% → 2.97% | +1.77 | −0.29 | +2.07 | [+0.23, +5.18] | 100.0 / 100.0 | 3 |
| USDSGD ↑ / STI ↓ · late Dec · 7.5% | −0.18 → +0.17 | 8/172 · 36.5 | 2.17% → 4.65% | +2.49 | +0.06 | +2.43 | [−3.08, +9.37] | 98.2 / 99.1 | 1 |
| USDCHF ↑ / USDCAD ↑ · short unwind · 4.2% | +0.36 → +0.18 | 87/425 · 17.3 | 4.03% → 20.47% | +16.44 | +5.13 | +11.31 | [+2.36, +16.49] | 100.0 / 100.0 | 4 |

- **Latest Fed move.** For AUDUSD up and USDJPY down, ΔX is +4.27 after a hike versus −2.91 after a cut. Friday starts give +4.07 and −3.16. The hike and cut conditional J rates both exceed their daily baseline. Under cuts, higher individual hit rates more than offset weaker excess dependence. The two daily block intervals include zero. Only 5 and 3 disjoint successful windows underpin the apparent separation. For both quotes up after cuts, the J increase also comes entirely from the legs.
- **Selection can dominate the largest disagreement.** Among 1,240 daily conflicts with at least 100 selected starts, both effective counts ≥8 and both FR-change and ΔX intervals excluding zero, the largest positive ΔX occurs in the USDCHF short unwind. This was chosen after inspection. Direct non-commercial positioning is oriented to USDCHF. In the first six weeks after retreat from a short extreme, adjusted daily rho with USDCAD weakens, yet the two upside strikes hit much more often. Of 87 successes, 61 began in 2008. Both quotes contain USD. A small number of dollar shocks can explain the discrepancy.
- **Calendar risk.** All 8 late-December USDSGD up and STI down successes started in 2019. The expiry window extends into the following year. Likewise, 31 of 33 USDJPY up and SPX down hits in the hike state started in 2022. Do not read adjacent starts as repeated confirmation.

### A released activity turn and a market hit

Across 24,994 lead–market rows with a defined shift comparison and both effective counts ≥8, J rose inside the event band in 14,908. The legs contributed more in 9,787 of those increases. In 5,002, the change in X was zero or negative. Both bands and many dates overlap. Counts describe rows, never independent events.

[Selected rows with both placebo ranks](joint_tail_examples.csv) use the original rho series. J measures a released turn or extreme during the contract and a terminal move of at least 5% or 25 bp. The official comparisons use released extremes instead of a market leg. The change here is inside minus **outside**. The old adjusted rho still compares with the full sample. A shifted event mask gives the two-sided p. The block interval measures a different source of uncertainty.

| Inside ±3 months · T | ρ full → FR | Starts in / out | Effective in / out | J out → in | ΔJ | Legs | Correl | 95% ΔX | p on ΔX |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Japan · CLI and IP both below p10 · macro · 21 | +0.57 → +0.82 | 6,527 / 8,995 | 352.0 / 455.4 | 6.48% → 6.88% | +0.40 | −0.12 | +0.51 | [−2.49, +3.02] | 0.805 |
| Japan · same tails · equity 15% · 21 | +0.57 → +0.82 | 8,545 / 6,977 | 440.4 / 385.3 | 1.48% → 10.87% | +9.40 | +2.42 | +6.98 | [+4.51, +9.25] | 0.040 |
| US · 2s10s turns up / SPX down · equity 15% · 63 | 0.00 → −0.02 | 6,471 / 6,096 | 254.7 / 807.1 | 0.52% → 6.24% | +5.72 | +3.43 | +2.28 | [+0.42, +4.54] | 0.070 |
| Korea · 20-day exports turn up / KOSPI up · equity 15% · 63 | −0.15 → −0.11 | 1,102 / 569 | 37.5 / 31.1 | 14.06% → 13.34% | −0.72 | −18.28 | +17.56 | [+8.16, +24.95] | 0.040 |
| Germany · PMI turns up / DE2Y up · FX · 63 | +0.09 → +0.15 | 609 / 327 | 53.3 / 9.6 | 17.13% → 4.76% | −12.36 | +7.14 | −19.50 | [−30.15, −3.87] | 0.004 |

- **Japan.** The striking bottom-decile rho does not imply higher joint incidence around domestic macro turns. Changing only the event band to domestic equity turns matters more. Only 5,408 of 15,522 starts have eligible clocks throughout. Revised histories remain a limitation.
- **US.** A steepening turn can coincide with equity downside despite a near-zero linear relationship. More than half of the higher J comes from the legs. The X rank is 97.9%, yet the two-sided outside comparison gives p = 0.070. The result does not date a recovery.
- **Korea.** The product of individual hit rates falls by more than the rise in X. The actual chance of both upside hits therefore declines. The archive underlying 1,671 rolling windows contains just 86 usable monthly assessments and 18 turns. 1,335 windows pass both recorded clock tests.
- **Germany.** Daily expiry windows amplify a short history. The PMI comparison uses 46 monthly assessments and 8 turns since 2020-01-02. Despite the more positive corrected rho, ΔX is strongly negative. The effective outside count is only 9.6. This is a selected conflict, with thin support.

### Stretched USD at equity stabilisation

**The extra basis cannot resolve the sample problem.** Measure equity up 5% and USD down at the calibrated strike from the actual stabilisation close. Among 586 direct-dollar comparisons, 258 have no matched start, 289 have one and [only 39 have two](joint_recoveries.csv). With one start X is identically zero. SPX has no qualifying episode. DXY covers every index. Crosses with no USD leg are excluded from this comparison.

| Index group · T | Cells | No match or data | Single case | Two cases | Maximum n |
|---|---:|---:|---:|---:|---:|
| local · 21 | 14 | 10 | 4 | 0 | 1 |
| local · 63 | 14 | 12 | 2 | 0 | 1 |
| other · 21 | 264 | 88 | 147 | 29 | 2 |
| other · 63 | 264 | 118 | 136 | 10 | 2 |
| SPX · 21 | 15 | 15 | 0 | 0 | 0 |
| SPX · 63 | 15 | 15 | 0 | 0 | 0 |

None of the 58 comparisons against unstretched recoveries has a valid match. The 2 numeric p values in the recovery screen come from 58 broader comparisons covering all positioning levels. They do not answer the stretched-USD question. No country, index or tenor is combined into an estimated hit rate.

### Does an earlier rise in excess dependence improve confirmation?

**No broad improvement.** A desk turn remains necessary. At each fire only already matured contracts released strictly earlier enter the trailing-year versus expanding comparison. An excess rise requires ΔX > |ΔI|. A legs rise requires ΔI > |ΔX|. The outcome is subsequent recognition from day +1 to +63. No fitted FX strike enters this test. The J and X columns here are a diagnostic at the last retained fire, or last eligible fire if none was retained.

[Median within-cell changes in percentage points](joint_desk_summary.csv) use rows with an eligible event, a numeric comparison and at least one free match. Each arm is compared with retaining the same number of actual desk fires in the same calendar months and phases. Median counts are shown separately. The two periods are a stability comparison.

| Period · T · prior rise | Cells | Median fires | Precision vs desk | Precision vs matched | False alarms vs desk | Coverage vs desk | BH flags |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2000-17 · 21 · excess | 2,788 | 168 → 23 | −1.99 | 0.00 | +1.99 | −77.8 | 122 |
| 2000-17 · 21 · legs | 2,415 | 172 → 11 | −2.51 | 0.00 | +2.51 | −88.2 | 114 |
| 2000-17 · 63 · excess | 2,684 | 171 → 20 | −1.75 | 0.00 | +1.75 | −80.0 | 107 |
| 2000-17 · 63 · legs | 2,689 | 171 → 24 | −2.48 | −0.29 | +2.48 | −76.0 | 150 |
| 2018+ · 21 · excess | 3,144 | 97 → 14 | −2.52 | 0.00 | +2.52 | −75.0 | 123 |
| 2018+ · 21 · legs | 2,906 | 98 → 11 | −3.85 | 0.00 | +3.85 | −85.7 | 65 |
| 2018+ · 63 · excess | 3,315 | 102 → 12 | −2.88 | 0.00 | +2.88 | −80.0 | 93 |
| 2018+ · 63 · legs | 3,380 | 98 → 19 | −2.86 | 0.00 | +2.86 | −71.4 | 99 |

- Comparing like for like on 10,614 common rows, the median difference between excess and legs gains over their respective controls rounds to zero in each tenor and period.
- Of 4,227 excess comparisons active in both periods, 396 improved precision versus both the desk and the matched subset twice. Only 12 did so without losing any event coverage. Multiple fires can earn credit for one recognition.
- The original US 2s10s / SPX 10% stabilisation illustration is informative. At 63 sessions the prior excess rise with M1_HL retained 16/33 (48.5% versus 41.3% matched) covering 3/19 events in 2000-17 and 9/13 (69.2% versus 45.2% matched) covering 4/8 events in 2018+. This is a narrow subset of the original recoveries. The short TL1 archive still has no complete scoring window.

### Joint hit paths into the dated turn

[Offline viewer](charts/joint/paths.html) · [Counts by event and tenor](joint_path_summary.csv) · [Illustrated events and recognition dates](joint_path_events.csv)

Across 21,584 calendar and contract combinations, 15,520 have all thirteen monthly points, 8,396 meet the comparison minimum and 3,544 show rising J into the event. Of these rises, 1,471 are led by X, 1,078 are led by the legs with a smaller positive X contribution and 995 have no positive X contribution. Each row is a separate quote, driver, sign, tenor and dated event group. A label, episode or window can recur.

| Family | Testable | J up | Correl led | Legs led, X up | Legs only | X up, J down |
|---|---:|---:|---:|---:|---:|---:|
| equity10 | 3128 | 1346 | 564 | 416 | 366 | 230 |
| equity15 | 2832 | 1195 | 482 | 389 | 324 | 187 |
| fx | 844 | 397 | 172 | 111 | 114 | 35 |
| policy | 1592 | 606 | 253 | 162 | 191 | 111 |

The offline viewer shows each individual event, its recognition date and the monthly counts used to compute J and X. It can export every dated path for the chosen contract without an input cache. The default view averages trailing-year rates across the same events. Every contributing window has expired by the plotted date. The horizontal axis runs from six months before the dated turn to six months after. Month zero can precede recognition. Matching uses calendar month and prior-day economic phase. The two examples are the extremes specified in the frozen selection method. They are especially vulnerable to selection.

**Excess rose into SPX stabilisations after 15% declines.** USDJPY down 5% and NKY down 22.5% over 63 sessions, path 2731. J moved from 1.87% to 9.86%. The +7.99 point change decomposes into +3.21 legs and +4.78 correl. Matched ΔX was +0.96 points. The block interval for ΔX is [−0.47, +7.65], with unadjusted rank p = 0.012. The comparison uses 7 complete events. At the turn there are 1,271 window appearances, 844 unique and effective n of 27.4. 4 of the 7 dates were in 2008–2009. The average ΔX in the remaining 3 was +0.11 points. This clustering dominates the extreme.

![Excess rose into SPX stabilisations after 15% declines](charts/joint/correl.png)

[Individual events and median](charts/joint/events_2731.png)

**Individual hit rates explain the rise into second RBA hikes.** AUDJPY up 5% and GOLD up 8.4% over 63 sessions, path 20324. J moved from 5.56% to 17.13%. The +11.57 point change decomposes into +13.01 legs and −1.44 correl. Matched ΔX was −0.30 points. The block interval for ΔX is [−4.45, +3.04], with unadjusted rank p = 0.595. The comparison uses 5 complete events. At the turn there are 946 window appearances, 946 unique and effective n of 38.1. The 2026-03-17 case alone had ΔJ of +44.44 points and ΔX of +9.32. The group result hides substantial variation.

![Individual hit rates explain the rise into second RBA hikes](charts/joint/legs.png)

[Individual events and median](charts/joint/events_20324.png)

### Addendum checks

- **Freeze · PASS.** [Methods sealed](manifest_v2.json) at 2026-12-17T03:33:52 UTC. [Opened](analysis_start_v2.json) at 03:33:53 UTC against commit `3b5dfada3927`. The earliest completed [joint outcome](first_run_v2.json) was written at 03:36:10 UTC. The original input and event hashes still match.
- **Replication and clocks · PASS.** [Independent reproduction](joint_replication.md) matched 25 of 25 sampled joint rows. The [separate publication test](test_joint_confirmation.py) checked 25 sampled desk cells, 5,096 eligible fire dates and 744 retained dates, using strictly earlier published observations. Full recognition and timing checks are in the challenge log.
- **Controls and attribution · PASS.** [Byte comparisons](joint_replays.csv) matched all 6 raw results including the chart data. The [red team](joint_redteam.md) passed all 44 checks, including denominators, zero hits, reused windows, hindsight, matched volatility and the full BH adjustment. [Clean-checkout checks](check_joint.py) also test every table against its [export receipt](joint_tables.json).

## Scope of follow-up

The [PM list](leads_for_pm.md) states the risk interpretation, challenge and confirmation needed for each candidate. [Current state](current_state.md) reports only dated releases and policy coverage. [Open items](UNFINISHED.md) identify thin histories and missing release evidence. Any further test should reserve genuinely new observations, fix the event and comparison first, and cluster shared releases and recognition dates.

## Self-checks

- **a · PASS** — [Seal](manifest.json) 2026-12-17T02:42:30.165548+00:00 in `d1ab5f1134be`. [Opening receipt](analysis_start.json) 2026-12-17T02:42:31.041709+00:00. [First output](first_run.json) 2026-12-17T02:42:51.777373+00:00. All 6 calendars and definitions still match.
- **b · PASS** — [Independent replication](replication.md) matched 25/25 random cells from frozen inputs, 678 field comparisons. The separate likelihood fit differed by at most 8.11e-05. See the [sample ledger](replication.csv).
- **c · PASS** — [Release-time audit](redteam_checks.csv) · Independent price clocks and [30, 270] day lag filter. 3,323 baseline fires, 2,136 with prior releases. 75 event instances had multiple preceding fires. This checks against the recorded publication clocks. It cannot certify an unobserved historical version.
- **d · PASS** — All 12,340 calendar rows have a recognition date and source. [Desk replay](audit_confirmation.csv) verifies 102,120 timing records. Part 3 uses eligible recognition dates. Historical alignment in Part 1 uses the dated extreme.
- **e · PASS** — All 5 unrounded grids, including their seeded placebos, reproduced byte for byte. [Replay hashes](replay_checks.csv).
- **f · PASS** — [Red-team log](redteam.md) · 58/58 checks passed, including overlap, survivorship, seasonality, coverage gaps, release batches and mechanical truncation. Remaining limitations are documented there.
- **g · PASS** — Two offline [current-state runs](run_current.py) produced identical Markdown and CSV. [Hashes](replay_checks.csv).

The [clean-checkout verifier](check_public.py) checks public hashes, counts, calendar order, control support, the common adjustment and the chart index. [Replay instructions](README.md) distinguish the public checks from the calculations requiring the original ignored cache.
