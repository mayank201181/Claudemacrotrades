# D12b · Three confirmations | 26 December 2026

**D12 selected these findings from eight topics with many splits in each. None survives the 10% false-discovery test.** ISM has the strongest independent support.

**1 · D · December Brent and Nifty**
- Nifty fell by the fifth January session in 7/7 cases versus 12/25 overall, and in 5/5 close matches versus 2/5 controls.
- Earlier Sensex starts went 0/4 versus 6/13. Other Nifty months were effectively flat at 24/65 versus 102/275. That tiny negative gap supplies the second reversal under the frozen grading rule.
- Importer markets support the pattern, but the apparent December oil fall so far comes from the roll. A Nifty holder has little evidence of an India-specific oil effect. D does not establish the opposite effect.

**2 · B · ISM manufacturing and US 10-year yields**
- Cash yields fell in the first hour after 9/9 misses versus 34/75 ordinary releases and 6/9 matched ordinary releases.
- The older futures tape confirms the direction at 14/16 versus 48/99. Services agrees at 8/11 versus 29/65. Flash manufacturing falls short at 9/16 versus 32/54.
- The 9/9 record fails the search adjustment. The older sample still supports first-hour duration sensitivity, with two misses that went the other way.

**3 · C · Thai customs deficits and USDTHB move size**
- Median absolute moves to the following New York close were 0.454% on 19 wider deficits versus 0.221% on 85 ordinary releases and 0.165% on 19 volatility matches.
- The first half reversed at 0.134% (4) versus 0.210% (50). After subtracting DXY, the seven matched cases gave 0.193 versus 0.426 percentage points.
- Neither peer has a qualifying miss with all required quotes. The gross gap is concentrated in the later sample and gives a baht holder little evidence of a stable local volatility premium.

[Coverage by test](completeness.md) · [Frozen rules](frozen.md) · [Reproduction](code/README.md) · [Digest](codex_research.json)

## Comparing each finding with the search that produced it

| Frozen comparison | Raw p | Within-topic p | BH q across three | Matched gap | Grade |
|---|---:|---:|---:|---:|:---:|
| Nifty below December close at session five | 0.200% | 26.465% | 79.395% | +60.0 pp in decline frequency | D |
| US 10y lower by 11:00 New York | 0.360% | 100% | 100% | +33.3 pp in decline frequency | B |
| Absolute USDTHB move by next 17:00 New York | 22.965% | 100% | 100% | +0.289 pp in median size | C |

- **Raw p** is the one-sided tail of the frozen difference. Each item uses 19,999 shuffles plus the actual assignment. Shuffle across January starts for India and within calendar years for releases, keeping the year's mix of surprises and ordinary observations fixed. Include ties and the actual assignment in each numerator.
- **Within-topic p** counts how often at least one result anywhere in that topic was as rare as the chosen result. Each draw repeats D12's documented horizons, assets, cut-offs, calendar and state splits. Use the smaller inclusive tail rank in either direction for each statistic, then the smallest across the topic. The same random ranks move all labels together on common dates. This includes small groups and correlated comparisons. A result of 100% means that every draw contained at least one such comparison somewhere in the search. It gives no estimate of the probability that the underlying effect is zero.
- **BH q** applies Benjamini–Hochberg to the three within-topic p-values. The wider choice of three topics out of eight remains a selection risk. New fragility grids never enter the selection. [Permutation counts](tables/chance.csv) · [Search inventory](tables/search_family.csv)
- **Grades** follow the [pre-run decision rules](frozen.md). A requires a majority of usable checks in the predicted direction, a positive matched gap, within-topic p below 5% and q at most 10%. B retains directional agreement but misses a hurdle. C means unresolved or weaker. D means a majority reversed. Each check gets one vote regardless of size. A time split reuses the Thai sample. ISM beats are an internal symmetry check. [Checks](tables/fresh_votes.csv) · [Grades](tables/grades.csv)

The data cut is 26 December 2026 in Singapore. Observed market endpoints and provisional releases are dated separately below. In the release tables, ordinary means actual minus consensus strictly inside one prior sample SD unless a different cut-off is shown. Use the last completed bar through the release boundary and never a subsequent quote for entry. Price changes are simple percentages. All gaps use unrounded inputs.

## 1 · December Brent and the first five Nifty sessions

### 1. Prior research

- [Agnihotri, 2026](https://github.com/swapnilagnihotri96/oil-shock-indian-stock-market/blob/b918082f40c01846af3101684f75355029389f69/README.md) reports changing weekly Brent spot–Nifty correlations and no reliable lead at one to four weeks (p = 0.23–0.66).
- [Sen and Dutta Chaudhury, 2019](https://arxiv.org/abs/1904.05317) find intermittent co-movement between INR-priced WTI and Nifty, with no significant Granger relationship.
- [Rathore, 96 monthly observations](https://github.com/Achintya-Rathore/Impact-of-Brent-Crude-Oil-on-Indian-Sectoral-Returns---Econometric-Analysis/blob/b20bf87e03a64995b7331a068a7ce4df1ae84f99/README.md) finds a one-lag Brent relationship for Nifty Oil & Gas (p = 0.037), with no significant lead for the five other sectors studied.

These public analyses cover the oil–India link. None tests this December cut and January horizon.

### 2. Fresh evidence

A hit means the local cash index finished session five below its own prior month-end. The trigger is a decline of at least 5% in the preceding month's unadjusted nearby Brent close. Each benchmark includes all starts in that row. Months label **equity outcomes**.

| Sample | Down after trigger | Down in all starts | Difference, pp |
|---|---:|---:|---:|
| Nifty Jan 2002–26 · original scan | 7/7 | 12/25 | +52.00 |
| **Sensex Jan 1989–2001** | **0/4** | **6/13** | **−46.15** |
| **Nifty Feb–Dec 2002–26** | **24/65** | **102/275** | **−0.17** |
| Feb | 3/5 | 11/25 | +16.00 |
| Mar | 1/2 | 10/25 | +10.00 |
| Apr | 0/3 | 5/25 | −20.00 |
| May | 1/4 | 13/25 | −27.00 |
| Jun | 4/8 | 10/25 | +10.00 |
| Jul | 0/3 | 6/25 | −24.00 |
| Aug | 2/6 | 10/25 | −6.67 |
| Sep | 2/6 | 8/25 | +1.33 |
| Oct | 5/10 | 12/25 | +2.00 |
| Nov | 0/8 | 7/25 | −28.00 |
| Dec | 6/10 | 10/25 | +20.00 |
| KOSPI · Jan 2002–26 | 6/7 | 10/25 | +45.71 |
| TAIEX | 7/7 | 12/25 | +52.00 |
| Nikkei 225 | 4/7 | 11/25 | +13.14 |
| SET | 2/7 | 9/25 | −7.43 |
| TOPIX | 4/7 | 10/25 | +17.14 |
| **Five importers · mean share down** | **65.71% in 7 years** | **41.60% in 25 years** | **+24.11** |

- **Two of three signs reverse.** All four earlier Sensex cases rose by 2.86% in 1992, 9.45% in 1994, 0.66% in 1998 and 5.33% in 2001. Four events on a different Indian benchmark are thin evidence. Outside January, 36.92% against 37.09% is effectively flat. The vote assigns that 0.17 pp shortfall a full negative sign. There is scant evidence of a repeatable adverse oil effect for an Indian equity holder.
- **The strongest support is regional.** Taiwan exactly matches India and Korea is close. Thailand goes the other way. Each [January](tables/i1_importers_by_year.csv) counts once, using its five-market fraction down. Two of five indices are Japanese. The seven trigger years are shared with India, so this comparison cannot distinguish an oil shock from common global weakness.
- **Timing matters.** The first available December Brent pair is in 1988. For the 1989–97 January windows the last dated Sensex marks fall on 22–24 December, including 24 December before both the 1992 and 1994 observations. [A second BSE file](https://github.com/santhosh-gnse/Oceanverse/blob/21bf8819954fecf222bdc691d242d03fce6cfe0a/Part%203/43%20Stocks%20Maximum%20Return/BSE%20Sensex%20Daily%20Close%20Jan1990%20Oct2020.csv) agrees on all 2,744 dates and closes in 1990–2001. Even on a common date the Asian close precedes final Brent pricing. The measured return includes a gap already under way when the trigger becomes known.
- **Year turns.** The last actual December mark is the pivot for each series. For January equity returns, the pre-pivot leg is zero and the post-pivot leg is the reported return. For February equity starts the January oil change likewise begins at the December pivot. All other non-January windows are within one year. [Events](tables/i1_events.csv) · [Counts](tables/i1_fresh.csv) · [Peer dates](tables/i1_peer_sessions.csv).

![First five sessions after weak Brent against the unconditional frequency](charts/i1.svg)

### 3. Chance and search adjustment

The observed gap is 52 percentage points, 7/7 versus 12/25. Only **40 of 20,000** assignments matched it in the frozen direction. Across **594 statistics** on 198 comparisons, **5,293 of 20,000** did. The search included Nifty and USDINR at 5, 10 and 20 NSE sessions, December flow groups, trend, the ±5% Brent split and D12's other pre-event states. The seven January declines are striking in isolation. The **26.465%** search figure leaves the cluster quite plausible under random reassignment even with the regional support.

### 4. Matched controls

Use the nearest non-trigger January on the same side of Nifty's 200-session mean, with replacement. Distance uses the preceding 21-session Nifty return and the contemporaneous S&P 500 return, each divided by its across-January sample SD. The US closes on or before the same starting and ending dates span four or five US sessions. This global control is observable only afterwards, including the US close after India's fifth close.

| Trigger / control year | MA200 | Prior Nifty %, pair | S&P 500 %, pair | Nifty to session five %, pair | Largest gap, SD |
|---|---|---:|---:|---:|---:|
| 2005 / 2014 | Above | +4.08 / +2.07 | −2.12 / −0.57 | −3.12 / −2.25 | 0.71 |
| 2007 / 2020 | Above | +0.97 / +0.93 | −0.38 / +0.20 | −0.83 / −0.95 | 0.27 |
| 2009 / 2017 | Below | +7.41 / −0.09 | +0.38 / +1.70 | −1.31 / +0.71 | 1.74 · excluded |
| 2015 / 2022 | Above | −3.19 / −0.27 | −1.60 / −1.87 | −2.18 / +2.64 | 0.68 |
| 2016 / 2025 | Below | −0.11 / −2.02 | −4.93 / +0.47 | −4.76 / +0.27 | 2.46 · excluded |
| 2019 / 2026 | Above | +0.04 / −0.18 | +1.71 / +1.10 | −0.84 / +0.04 | 0.28 |
| 2024 / 2008 | Above | +8.13 / +9.28 | −1.52 / −3.55 | −0.09 / +2.29 | 0.93 |

**The outright test passes.** All seven nearest comparisons give 7/7 against 2/7. Within one SD on each variable, Nifty fell **5/5 against 2/5**, a 60 pp gap. Both triggers below the 200-day mean lack close matches. The comparison therefore says little about a falling market already below trend. On those five good pairs median Nifty was −0.84% against +0.04%, but median S&P was also weaker at −1.52% against −0.57%. Median Nifty less S&P was −0.58 pp against −1.06 pp. A holder could have faced broad equity weakness without an unusual India-specific loss. [Pairs](tables/i1_matches.csv) · [January levels, lookbacks and US year-turn legs](tables/i1_january.csv).

### 5. Fragility

Each cell counts Nifty declines from the last December close to the indicated NSE session. The same threshold applies to the change in each specified contract rank across the two month-ends.

| December fall | 1 | 3 | 5 | 8 | 10 |
|---|---:|---:|---:|---:|---:|
| All Jan 2002–26 | 5/25 | 9/25 | 12/25 | 12/25 | 12/25 |
| Front ≥3% | 0/8 | 4/8 | 7/8 | 7/8 | 6/8 |
| Front ≥4% | 0/7 | 4/7 | 7/7 | 6/7 | 5/7 |
| **Front ≥5%** | **0/7** | **4/7** | **7/7** | **6/7** | **5/7** |
| Front ≥6% | 0/6 | 4/6 | 6/6 | 5/6 | 5/6 |
| Front ≥8% | 0/5 | 3/5 | 5/5 | 4/5 | 5/5 |
| Front ≥10% | 0/4 | 2/4 | 4/4 | 3/4 | 4/4 |
| Second ≥3% | 0/8 | 4/8 | 7/8 | 7/8 | 6/8 |
| Second ≥4% | 0/7 | 4/7 | 7/7 | 6/7 | 5/7 |
| Second ≥5% | 0/5 | 3/5 | 5/5 | 4/5 | 5/5 |
| Second ≥6% | 0/5 | 3/5 | 5/5 | 4/5 | 5/5 |
| Second ≥8% | 0/5 | 3/5 | 5/5 | 4/5 | 5/5 |
| Second ≥10% | 0/4 | 2/4 | 4/4 | 3/4 | 4/4 |
| Front ≥5%, leave one year out | — | — | 6/6 or 7/7 vs 11–12/24 | — | — |
| All Jan 2006–26 · original CO1 archive | 4/21 | 7/21 | 10/21 | 10/21 | 10/21 |
| Front ≥5% · original CO1 archive | 0/6 | 3/6 | 6/6 | 5/6 | 4/6 |

- Every trigger year **rose on day one**. By day ten only five were below the December close. The five-session result persists across cuts and each [year deletion](tables/i1_fragility.csv), yet an existing holder would have seen an uneven path.
- **One front series covers the full January sample.** A [public CO1/CO2 export](https://github.com/Sreeram1503/Quant_Macro/blob/41f4b41a8c739b1a012ca2d2d985adbe4ce59a21/data/raw/bloomberg_raw.csv) with [PX_LAST field definitions](https://github.com/Sreeram1503/Quant_Macro/blob/41f4b41a8c739b1a012ca2d2d985adbe4ce59a21/data/raw/bloomberg_raw_metadata.csv) matches [all 50 D12 November and December closes](tables/i1_contracts.csv) exactly, without filling gaps. It supplies CO2 for all 25 starts and matches all 42 overlapping second-contract prices. CO2 excludes 2007 and 2024, leaving five of the seven signals. Those five also fell by session five.
- For the wider monthly history, both ends always use the same unadjusted nearby source. The early archive covers oil months through January 2005, CO1 covers February 2005–August 2026 and Yahoo BZ covers September–November 2026. Provider roll conventions can differ.
- The [oil source check](tables/i1_oil_audit.csv) found identical prices at 38/38 common month-ends for the early series and CO1, and 223/226 for CO1 and BZ. The 5% flag agreed on all 37 and 221 adjacent same-date month pairs respectively.

### 6. Within-window path

Nifty points relative to the final December close. Adverse is the largest rise and favourable the largest fall for the predicted decline, both shown as positive magnitudes. ATR is the arithmetic mean of 20 daily true ranges through that December close. Daily highs and lows establish extremes but cannot order two extremes on the same day.

| January | December Brent | NSE session 5 | End, points | ATR, points | Adverse points / ATR | Favourable points / ATR |
|---|---:|---|---:|---:|---:|---:|
| 2005 | −11.10% | 7 Jan | −65.00 | 25.98 | 39.65 / 1.53 | 96.25 / 3.71 |
| 2007 | −5.29% | 8 Jan | −33.00 | 80.40 | 74.60 / 0.93 | 53.40 / 0.66 |
| 2009 | −14.77% | 7 Jan | −38.75 | 107.13 | 188.05 / 1.76 | 70.95 / 0.66 |
| 2015 | −18.28% | 7 Jan | −180.60 | 95.77 | 162.90 / 1.70 | 217.25 / 2.27 |
| 2016 | −16.43% | 7 Jan | −378.05 | 83.12 | 26.20 / 0.32 | 389.75 / 4.69 |
| 2019 | −8.36% | 7 Jan | −90.75 | 130.45 | 61.05 / 0.47 | 233.90 / 1.79 |
| 2024 | −6.99% | 5 Jan | −20.60 | 202.62 | 102.95 / 0.51 | 231.05 / 1.14 |

**Three of seven rose more than one ATR inside the window.** In 2024 the trough was 231.05 points below the base, but only 20.60 points of the decline remained at the endpoint. [Extreme dates](tables/i1_paths.csv) · [All 35 sessions](tables/i1_path_sessions.csv).

### 7. Where December stands

Latest complete Yahoo Brent last-day financial futures closes on **24 December 2026**, USD/bbl. No 25 December bar. November's ranks use the expiring January and next February contracts. The rank changes again before 31 December.

| Rank | 30 Nov | 24 Dec | Change | Contract on 31 Dec | Exact 95% boundary | Highest qualifying cent |
|---|---:|---:|---:|---|---:|---:|
| Front | Jan 95.66 | Feb 90.80 | −5.0805% | **Mar 2027** | **90.877** | **90.87** |
| Second · diagnostic | Feb 90.44 | Mar 88.22 | −2.4547% | Apr 2027 | 85.918 | 85.91 |

**The roll accounts for the apparent fall.** February itself rose $0.36 from 30 November to 24 December. The $5.22 Jan–Feb difference at November expiry more than offsets it. February expires 30 December. March, already quoted at $88.22 on 24 December, will set the front comparison on 31 December. The year-end condition remains open and has no weight in any test.

[Named marks](tables/i1_named_marks.csv) · [Thresholds](tables/i1_today.csv) · [30 November settlement report](https://github.com/n-socnet/world-thermostat/blob/6df4532aae07c5cbe8ff28e63b6ce9ccb9ef646f/posts/2026-11-30.md) · [Independent settlement recap](https://github.com/mattcone/depletion-ledger/blob/95df3de7b111e217b7806b97e81742bb49295040/research/logs/2026-12-01.md) · [ICE 219 expiry transcription](https://github.com/r1vnt/Commodex/blob/4c3b95f7f4746c7661b557d6627fe65dffe5785c/src/commodex/core/calendar/reference_data/verification_cases/ice_brent_expiry.json) · [Listed contract mapping](https://github.com/nyeroglu/x-borsa-backtest/blob/7cdc845587b68dcb9482972aa5e841994521a34b/configs/contracts.csv).

**Data checks.** [Public source log](tables/i1_sources.csv) · [Verification](code/i1_verify.py). D12's NSE file retains special sessions. All 4,691 overlapping Yahoo Nifty closes through October 2026 agree within 0.01 point. Dated files supply KOSPI 3 Jan 2022, TAIEX 2 Jan 2012 and SET 2 Jan 2024. All 150 TAIEX marks match TWSE, including [4–5 Jan 2016](https://www.twse.com.tw/rwd/en/TAIEX/MI_5MINS_HIST?date=20160101&response=json) where a secondary file differs. Two cash records confirm SET's 3 Jan 2023 and 2 Jan 2024 sessions omitted by the calendar library. The retained 30 Dec 2024 SET mark of 1,400.21 agrees with the third cash file despite 1,406.13 in the secondary file.

## 2 · ISM manufacturing and the US 10-year yield

### 1. Prior research

These studies estimate responses across surprises. None tests the selected one-SD hit rate against ordinary releases.

- [Boehm & Kroner, 2023, Table 9](https://www.federalreserve.gov/econres/ifdp/files/ifdp1371.pdf#page=37) find that a one-SD positive manufacturing ISM surprise versus the Bloomberg median raised the futures-implied 10-year yield by 2.14 bp over their 30-minute window, across 273 releases.
- [Kroner, 2025, Figure 3](https://www.federalreserve.gov/econres/feds/files/2025022pap.pdf#page=21) finds a positive 10-year response to ISM surprises versus the Bloomberg mean from five minutes before to an hour after. The change in sensitivity across inflation regimes was inconclusive at 10 years (p = 0.26).
- [Altavilla, Giannone & Modugno, 2014, Table 1](https://www.federalreserve.gov/pubs/feds/2014/201452/201452pap.pdf#page=34) estimate daily 10-year zero-coupon yield increases of 2.66 bp for manufacturing and 2.01 bp for non-manufacturing per positive SD versus the Bloomberg median.
- [Gürkaynak, Sack & Swanson, 2003, Table 1](https://www.federalreserve.gov/pubs/feds/2003/200350/200350pap.pdf#page=32) find that a one-SD upside NAPM surprise versus Money Market Services lifted the daily one-year forward ending in year ten by 1.49 bp.

### 2. Fresh evidence

**The strongest confirmation is the older tape.** Before 2019, 10-year note futures rose on 14 of 16 manufacturing misses against 48 of 99 ordinary releases. Services agrees. Flash manufacturing fails the frequency test. The beat comparison already appeared in [D12](https://github.com/mayank201181/Claudemacrotrades/blob/4cda3f50f4bffda443337e70f429acc256d8f292/research/d12/tables/t7_groups.csv), so the score is three of four including symmetry and **two of three** on new comparisons alone.

[Release ledger](tables/i2_events.csv) · [Counts and ties](tables/i2_comparisons.csv) · [Source URLs and hashes](tables/i2_sources.csv)

| Report and sample | Hit | Signal | Ordinary | Median move, signal / ordinary |
|---|---|---:|---:|---:|
| Manufacturing 2019–26, frozen cash hour | Yield down | 9/9 | 34/75 | −3.30 / 0 bp |
| Manufacturing 2007–18, ZN hour | Price up | 14/16 | 48/99 | +14.5 / 0 ticks |
| Manufacturing 2007–18, **weaker** daily constant maturity | Yield down | 13/16 | 43/100 | −5 / +1 bp |
| ISM services 2019–26, cash hour | Yield down | 8/11 | 29/65 | −3.59 / +0.60 bp |
| Services, same-clock futures check through Apr 2026 | Price up | 9/11 | 26/58 | +17 / −2 ticks |
| S&P Global flash manufacturing, Jan 2019–Mar 2026, ZN hour | Price up | 9/16 | 32/54 | +4.5 / +2 ticks |
| Flash, exact cash hour available only in Nov 2026 | Yield down | No miss | 1/1 | — / −0.40 bp |
| Manufacturing beats ≥1 SD, 2019–26 cash hour | Yield up | 6/11 | 37/75 | +0.80 / 0 bp |

- **What failed.** Flash's median still favoured higher note prices, but the rally rate was 56.3% versus 59.3% ordinary. The mirror rate rose just 5.2 percentage points above ordinary. A duration holder has little evidence that a flash miss or an ISM beat carries the same directional risk as an ISM miss. Even in the older manufacturing sample, two misses saw ZN fall.
- **Surveys.** [ForexFactory archive](https://github.com/amedrycki/ForexFactoryScraper/blob/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv), actual minus consensus divided by the sample SD of all strictly earlier errors of the same report, minimum two. ISMs start in Jan 2007, flash in May 2012. The archive can reflect edits and ends before the Dec 2026 flash. Ordinary means strictly inside ±1 SD. Ties stay in the denominator. All timed windows start at the final completed bar before 10:00 New York for ISM and 09:45 for flash, and end one hour later. The archive stamps 3 Aug 2015 at 09:45. That ordinary date enters only the weaker prior-close to release-close comparison and the error history.
- **Clocks.** [TradingView US10Y](https://github.com/Seggov/seasonal-market-dashboard/blob/58b54c115ee12efc48376831b5def3e272057baf/data/US10Y_1h.csv) hourly bars cover through 9 Sep 2026. [Yahoo ^TNX five-minute marks](tables/i2_tnx_bars.csv) cover the Nov and Dec ISMs. Both October ISMs lack exact cash endpoints. [CBOT 10-year note futures, labelled TY](https://github.com/nl2992/MATH5360_Final_Project/blob/51afcb113e2139577df1b1408463231b2e1e0eaf/mafn_engine/config.py#L104-L116) run through 10 Apr 2026. One tick is 1/64 point. Chicago five-minute bar ends align with the independent [ZN.c.0 bar starts](https://github.com/DexWilder/algo-lab/blob/3d4a27fdb14982ba25fee2dac2f05a0a071eba83/data/databento_loader.py) after conversion. Non-event five-minute changes correlate 0.930 in standard time and 0.944 in daylight time, versus at most 0.057 in absolute value with a five-minute or one-hour offset. The [audit reference](tables/i2_zn_clock.csv) contains 398,572 unique CSV rows even though its metadata lists 281,561. Only TY determines the futures results.

### 3. Chance and search adjustment

The gap of 54.7 percentage points, 9/9 versus 34/75, was equalled or exceeded on **72 of 20,000** assignments. Across **5,540 statistics** on 1,385 comparisons, that became **20,000 of 20,000**. The search spans 2y, 10y, DXY and S&P 500, early January and all releases, five timed or daily windows, both surprise tails, ordinary dates and pre-event splits. Missing bars stay unavailable.

The older ZN response still matters for a duration holder, but the perfect cash record gives a poor estimate of reliability.

### 4. Matched controls

[Each of the nine misses has a distinct ordinary date](tables/i2_matched.csv). Minimise total absolute differences in prior five-close 10-year constant-maturity moves, with a 5 bp limit and proximity in calendar time as the tie-break. Eight prior moves match exactly and one differs by 1 bp. **Cash yield fell on 9/9 against 6/9**, with medians of −3.30 and −0.30 bp. The ordinary decline rate rises from 34/75 to 6/9 under matching. Prior momentum narrows the gap while leaving a 33.3 percentage point difference. Simultaneous news remains uncontrolled.

![First-hour cash ranges and endpoints for nine manufacturing misses and their ordinary matches](charts/i2.svg)

The chart splits every prior-week move that crosses year-end. The ledger separates the December and January legs for daily comparison windows and the contributions to each overlapping ATR. No timed release crosses midnight.

### 5. Fragility

[Each cell compares hits / eligible misses with hits / ordinary releases](tables/i2_fragility.csv). Ordinary moves with the cut-off, strictly inside ±c. Yields must fall, or futures prices rise. An em dash means zero eligible misses. Cash closes are 17:00 on US10Y and 15:00 on ^TNX, with the same source at both ends.

| Sample | Cut-off, SD | 30 min cash | 30 min ZN, separate | 60 min cash | Cash close |
|---|---:|---:|---:|---:|---:|
| 2019–26 | 0.50 | — vs 0/1 | 21/24 vs 20/45 | 21/24 vs 19/50 | 17/22 vs 23/49 |
| 2019–26 | 0.75 | — vs 0/2 | 14/15 vs 28/57 | 15/15 vs 25/63 | 11/14 vs 30/61 |
| **2019–26** | **1.00** | — vs 0/2 | 8/9 vs 35/68 | **9/9 vs 34/75** | 7/9 vs 37/72 |
| 2019–26 | 1.50 | — vs 0/2 | 2/2 vs 42/79 | 2/2 vs 42/86 | 2/2 vs 44/83 |
| Omit 2019 | 0.50 | — vs 0/1 | 15/18 vs 19/40 | 15/18 vs 17/45 | 13/16 vs 21/44 |
| Omit 2019 | 0.75 | — vs 0/2 | 9/10 vs 26/51 | 10/10 vs 22/57 | 8/9 vs 27/55 |
| Omit 2019 | 1.00 | — vs 0/2 | 4/5 vs 32/61 | 5/5 vs 30/68 | 4/5 vs 34/65 |
| Omit 2019 | 1.50 | — vs 0/2 | 1/1 vs 36/68 | 1/1 vs 35/75 | 1/1 vs 39/72 |

All nine misses have a separate ZN hour, with 9/9 higher against 32/68 ordinary, median +18 versus −0.5 ticks. Only two ordinary cash releases have a 10:30 mark. Hourly bars cannot resolve the other half-hours. ZN shows 8/9 against 35/68 at 30 minutes. These prices support an early reaction, but the exact cash half-hour remains unverified. Four of nine cash misses were in 2019. Removing them leaves 5/5 against 30/68 ordinary in the first hour. The last miss was in August 2024. January 2020 barely qualified at −1.002 SD. At the close, two of nine misses and two of 72 ordinary releases were flat. A holder saw the entire first-hour move erased on 1 May 2019 and 2 May 2022.

### 6. The path

Each range shows **worst yield rise / best yield fall** from the pre-release mark, both as nonnegative bp magnitudes with multiples of [prior 20-session ^TNX average true range](tables/i2_atr_sessions.csv) in parentheses. The endpoint is signed. The range includes entry and the subsequent high and low, excluding the pre-release bar's range.

| Miss date · SD | 11:00 bp | Adverse / favourable | Matched ordinary | 11:00 bp | Adverse / favourable |
|---|---:|---:|---|---:|---:|
| 2019-01-03 · −2.020 | −6.17 | 0.00 (0.00×) / 6.17 (1.20×) | 2019-11-01 | +1.58 | 1.58 (0.28×) / 0.00 (0.00×) |
| 2019-05-01 · −1.221 | −2.51 | 0.00 (0.00×) / 2.51 (0.67×) | 2021-08-02 | −3.60 | 0.00 (0.00×) / 3.80 (0.61×) |
| 2019-09-03 · −1.172 | −6.39 | 0.00 (0.00×) / 6.39 (0.82×) | 2022-04-01 | −2.00 | 0.20 (0.02×) / 2.00 (0.21×) |
| 2019-10-01 · −1.448 | −9.50 | 0.00 (0.00×) / 9.50 (1.28×) | 2020-08-03 | −1.50 | 0.30 (0.09×) / 1.50 (0.43×) |
| 2020-01-03 · −1.002 | −1.92 | 0.00 (0.00×) / 1.92 (0.34×) | 2025-01-03 | +2.60 | 2.80 (0.39×) / 0.00 (0.00×) |
| 2021-05-03 · −2.296 | −2.13 | 0.00 (0.00×) / 3.55 (0.70×) | 2020-09-01 | −0.30 | 1.60 (0.35×) / 1.00 (0.22×) |
| 2022-05-02 · −1.129 | −1.00 | 0.50 (0.05×) / 2.20 (0.23×) | 2022-06-01 | +6.90 | 8.90 (0.83×) / 0.00 (0.00×) |
| 2023-11-01 · −1.274 | −3.30 | 0.00 (0.00×) / 5.50 (0.51×) | 2024-01-03 | −0.20 | 2.60 (0.30×) / 2.80 (0.32×) |
| 2024-08-01 · −1.115 | −4.60 | 0.00 (0.00×) / 4.60 (0.72×) | 2025-03-03 | −3.40 | 0.70 (0.09×) / 5.20 (0.65×) |

The bars show zero adverse excursion on 8/9 misses and 14/75 ordinary releases. Sparse early marks can miss intrabar reversals. Part of the move can occur before a holder can react to the published number. The [ledger](tables/i2_events.csv) also reports maximum excursions for the separate futures and services checks.

### 7. Today

**Tuesday 5 January 2027 at 10:00 New York, 23:00 Singapore** for December activity. The [22 Dec quotation of ISM's holiday calendar](https://github.com/mayank201181/Claudemacrotrades/blob/4b9265c924528f8ca93d074049b0198f4e36c7c7/supabase/migrations/051_ism_jan_2027.sql#L1-L4) resolves the conflicting 4 Jan entry without a forecast in the calendar feed.

[TradingView's published forecast](https://github.com/worrawoot-git/economic-calendar/blob/cd26bb5653032e8c6002e1e7297506a8b9e9cf12/data.json), ID 1001701202004 at 26 Dec 2026 02:59:51 UTC, was **55.0**. The [240 prior ForexFactory errors](tables/i2_next.csv) give an SD of 1.72733. At that provisional consensus the cut-off is 53.27267, or **53.2 or lower** at one decimal. The ordinary range is **53.3–56.7**. A change in consensus shifts the unrounded cut-off one for one. The formal test requires the ForexFactory consensus available immediately before publication.

## 3 · Thai customs deficits and the size of the USDTHB move

### 1. Prior research

- [Cai, Joo & Zhang (2009), Appendix 4C](https://www.federalreserve.gov/pubs/ifdp/2009/973/ifdp973.htm) found no significant first-hour FX volatility response to Thai or Korean export surprises or Indonesian trade-balance surprises. They did not test Thai customs deficits.
- [Chaboud et al. (2004), Figures 5–6](https://www.federalreserve.gov/pubs/ifdp/2004/823/ifdp823.htm) found a brief jump in EURUSD and USDJPY volatility on US trade releases, with most price adjustment to the surprise in two minutes.
- [Faust et al. (2003), Figure 9](https://www.federalreserve.gov/pubs/ifdp/2003/784/ifdp784.pdf) found that the dollar’s initially strong response to US trade-balance surprises faded to statistical insignificance.

### 2. Transfer and time stability

**The effect changes sign across the two Thai halves.** The later half contains 15 of the 19 misses. The median move on the earlier four was smaller than on ordinary releases. Neither foreign market supplies a qualifying miss with all the required quotes. A holder cannot infer a stable regional move premium from this history.

[D12’s survey sequence and clocks](https://github.com/mayank201181/Claudemacrotrades/blob/4cda3f50f4bffda443337e70f429acc256d8f292/research/d12/tables/t3_method.md) use Investing via XAUUSD-Calendar-Agent through June 2026 and TradingView’s Ministry of Commerce series via worrawoot-git thereafter. Some historical polls are retrospective. For each report, divide actual less consensus by the sample SD of all earlier errors, minimum two. A balance must be negative and at least one SD below consensus. Ordinary releases fall strictly inside ±1 SD, regardless of sign.

All entries are median absolute simple percentage moves (n). The gap is in percentage points. The two halves split the 128 complete, standardised Thai releases chronologically before grouping. The two warm-up observations lack a prior SD. Two further dates, 26 Dec 2016 and 25 Dec 2026, lack a valid release-day close. The timed window starts at the last completed bar in the ten minutes through release and ends at 17:00 New York on the next FX session. Both release-day and next-session closes are required.

| Release and clock | Miss | Ordinary | Gap |
|---|---:|---:|---:|
| Thai customs, full | 0.454 (19) | 0.221 (85) | +0.232 |
| 26 Nov 2014 – 21 Apr 2020 | 0.134 (4) | 0.210 (50) | −0.076 |
| 22 May 2020 – 27 Nov 2026 | 0.553 (15) | 0.322 (35) | +0.231 |
| Korea balance, USDKRW | — (0) | 0.099 (3) | — |
| Korea exports YoY, USDKRW | — (0) | 0.079 (2) | — |
| Indonesia balance, USDIDR | — (0) | 0.225 (1) | — |
| Weaker ECB fixings · Korea balance | 0.916 (4) | 0.396 (40) | +0.520 |
| Weaker ECB fixings · Korea exports YoY | 0.311 (9) | 0.517 (59) | −0.206 |
| Weaker ECB fixings · Indonesia balance | 0.519 (15) | 0.294 (110) | +0.225 |

- **Dated surveys.** Investing supplied preliminary Korean releases in the first five days of the month, excluding mid-month revisions, and Indonesian balances to 1 Jul 2026. TradingView supplies Korean preliminary figures from July 2026. Export misses use the negative surprise regardless of YoY growth sign. Before price filters the [country ledger](tables/i3_transfer_events.csv) contains 5 balance misses and 68 ordinary releases for Korea, 13 and 101 for Korean exports, and 15 and 120 for Indonesia.
- **Missing clocks.** Yahoo hourly data start in January 2025, with an Indonesian archive from December 2023 and five-minute quotes from late October 2026. A required mark must show at least two distinct prices over the preceding four hours. All five Korean deficit misses predate the timed data. On 1 Sep 2025, Korean exports missed by 1.29 SD, but the first available USDKRW bar ended an hour after release. On 1 Jul 2026, Indonesia missed by 2.39 SD, but both 17:00 NY USDIDR marks were unchanged for at least four hours.
- **Weaker evidence only.** ECB crosses divide the rupiah or won per euro by USD per euro at 14:15 Central Europe, prior fixing to following fixing with the release-day fixing required. That includes pre-release risk and ends earlier than New York. The two deficit comparisons point the same way as the full Thai result, but Korean exports reverse. None enters the grade. [All comparisons](tables/i3_fresh.csv) · [Source receipts](tables/i3_sources.csv)

### 3. Chance and search adjustment

The 0.232 pp gap, **0.454% (19) versus 0.221% (85)**, appeared or was exceeded on **4,593 of 20,000** assignments even before adjustment. Holding each year's surprise mix fixed preserves the cluster of misses in the later part of the sample. Across **760 statistics** on 190 comparisons, **20,000 of 20,000** assignments produced a result at least as rare. The search covers the eight gross, DXY-net and daily fallback windows, surprise and balance signs, and pre-release states. The volatility match below supports a gross difference. Its size alone does not establish a repeatable response to customs news.

### 4. Volatility matching and the broad dollar

[Match each miss](tables/i3_matched_pairs.csv) to the nearest ordinary release by log ratio of prior 20-session daily realised volatilities, with replacement. Require a ratio of larger to smaller no greater than 1.25. Rematch separately on each available clock. Report the median of absolute changes in % for spot and pp for USDTHB less DXY.

| Next-close comparison | Miss (n) | Ordinary (n) | Gap, pp |
|---|---:|---:|---:|
| Raw, all | 0.454 (19) | 0.221 (85) | +0.232 |
| Raw, matched | 0.454 (19) | 0.165 (19) | +0.289 |
| Intraday start, DXY net, all | 0.193 (7) | 0.253 (12) | −0.061 |
| Same seven matched pairs, raw | 0.454 (7) | 0.536 (7) | −0.082 |
| Same seven matched pairs, DXY net | 0.193 (7) | 0.426 (7) | −0.234 |
| Weaker daily start, DXY net, all | 0.377 (10) | 0.297 (68) | +0.080 |
| Weaker daily start, DXY net, matched | 0.377 (10) | 0.266 (10) | +0.111 |

- [Volatility alone falls short](tables/i3_controls.csv). Before matching, median daily RV was 0.385% on misses versus 0.331% on ordinary releases. Matching brings the control median to 0.387%, with 16 distinct controls and a maximum volatility ratio of 1.0364. Misses move more in 13 of the 19 pairs.
- **Attribution fails.** The seven intraday-net misses move less than the matched ordinary group, which draws on just five distinct controls. Even their raw median is smaller. Changing the sample matters, so the reversal does not establish that DXY caused the gap. A holder still faces broad-dollar risk in a window that includes other news.
- The intraday comparison covers March 2024 to October 2026. D12 pairs USDTHB within two minutes of a DXY start up to 30 minutes before release and uses 17:00 NY endpoints. The weaker September 2014 to January 2024 measure starts at the prior close and subtracts DXY at its native close. Each net comparison takes the absolute value **after** subtracting simple returns, with unit weight.

![USDTHB median absolute changes by horizon, time half and volatility match](charts/i3.svg)

### 5. Fragility

Each cell shows miss (n) / ordinary (n), in %. The descriptive grid varies the symmetric ordinary band with the cut-off. The D12 first-hour endpoint is the last completed bar in minutes 30–60, observed at minutes 49–60. The exact column requires minute 60. Both first-hour columns include the completed 25 Dec reaction. Neither close column does.

| SD cut-off | Exact 60 min | D12 first hour | Same 17:00 NY | Next 17:00 NY |
|---:|---:|---:|---:|---:|
| 0.50 | 0.062 (24) / 0.047 (32) | 0.064 (30) / 0.036 (49) | 0.227 (29) / 0.127 (49) | 0.454 (29) / 0.217 (49) |
| 0.75 | 0.057 (21) / 0.048 (43) | 0.067 (24) / 0.041 (70) | 0.242 (23) / 0.137 (70) | 0.497 (23) / 0.218 (70) |
| **1.00** | **0.049 (17) / 0.047 (57)** | **0.053 (20) / 0.040 (85)** | **0.227 (19) / 0.148 (85)** | **0.454 (19) / 0.221 (85)** |
| 1.50 | 0.077 (11) / 0.047 (74) | 0.077 (13) / 0.036 (109) | 0.226 (12) / 0.129 (109) | 0.460 (12) / 0.248 (109) |

The [next-close gap](tables/i3_fragility.csv) stays positive at each threshold. At the frozen cut-off the exact one-hour gap is only 0.002 pp. Most of the apparent difference accrues over a longer exposure to unrelated events.

### 6. Excursions during every completed miss

The outcome concerns size. Use long USD solely to label adverse and favourable extremes. Each side of the table gives the low and high relative to entry in baht per dollar, then in prior ATR20. The final column for each release gives the signed next-close change in %, followed by its absolute size in units of that date’s one-day realised move. Each ordinary date is the matched control.

| Miss | THB low / high | ATR low / high | RV % | End % / σ | Ordinary | THB low / high | ATR low / high | RV % | End % / σ |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| 2018-01-22 | -0.116 / +0.032 | -0.85 / +0.24 | 0.205 | -0.213 / 1.04× | 2016-01-26 | -0.155 / +0.070 | -1.19 / +0.54 | 0.205 | -0.306 / 1.49× |
| 2018-09-21 | -0.057 / +0.093 | -0.38 / +0.63 | 0.310 | +0.049 / 0.16× | 2020-11-23 | -0.015 / +0.156 | -0.09 / +0.92 | 0.307 | +0.165 / 0.54× |
| 2018-12-21 | -0.084 / +0.061 | -0.68 / +0.49 | 0.222 | -0.254 / 1.15× | 2014-12-26 | -0.032 / +0.042 | -0.27 / +0.35 | 0.223 | +0.027 / 0.12× |
| 2019-02-22 | -0.008 / +0.108 | -0.05 / +0.67 | 0.323 | +0.054 / 0.17× | 2019-05-22 | -0.062 / +0.059 | -0.41 / +0.39 | 0.319 | -0.156 / 0.49× |
| 2021-09-24 | -0.050 / +0.236 | -0.23 / +1.07 | 0.395 | +0.668 / 1.69× | 2022-06-23 | -0.002 / +0.150 | -0.01 / +0.72 | 0.397 | +0.136 / 0.34× |
| 2022-03-01 | -0.208 / +0.138 | -0.89 / +0.59 | 0.481 | -0.331 / 0.69× | 2020-03-23 | -0.193 / +0.071 | -0.65 / +0.24 | 0.491 | -0.543 / 1.11× |
| 2022-08-26 | -0.003 / +0.617 | -0.01 / +1.96 | 0.497 | +1.294 / 2.60× | 2023-01-24 | -0.036 / +0.159 | -0.11 / +0.50 | 0.497 | -0.043 / 0.09× |
| 2023-03-02 | -0.314 / +0.164 | -0.91 / +0.47 | 0.621 | -0.603 / 0.97× | 2023-07-26 | -0.282 / +0.192 | -0.92 / +0.63 | 0.600 | +0.472 / 0.79× |
| 2023-06-27 | -0.036 / +0.467 | -0.16 / +2.10 | 0.365 | +1.151 / 3.16× | 2019-06-21 | -0.158 / +0.084 | -0.97 / +0.52 | 0.365 | -0.487 / 1.33× |
| 2023-12-19 | -0.210 / +0.038 | -0.59 / +0.11 | 0.761 | +0.011 / 0.02× | 2024-11-26 | -0.304 / +0.057 | -0.91 / +0.17 | 0.756 | -0.585 / 0.77× |
| 2024-04-29 | -0.072 / +0.168 | -0.28 / +0.66 | 0.464 | +0.454 / 0.98× | 2025-08-25 | -0.029 / +0.102 | -0.14 / +0.51 | 0.452 | +0.136 / 0.30× |
| 2025-05-26 | -0.010 / +0.345 | -0.03 / +0.93 | 0.661 | +0.924 / 1.40× | 2023-03-30 | -0.312 / +0.008 | -0.93 / +0.02 | 0.668 | -0.446 / 0.67× |
| 2025-09-24 | -0.002 / +0.400 | -0.01 / +2.12 | 0.385 | +0.987 / 2.57× | 2015-05-26 | -0.022 / +0.264 | -0.11 / +1.27 | 0.387 | +0.392 / 1.01× |
| 2025-11-25 | -0.176 / +0.016 | -1.04 / +0.09 | 0.324 | -0.420 / 1.30× | 2019-05-22 | -0.062 / +0.059 | -0.41 / +0.39 | 0.319 | -0.156 / 0.49× |
| 2026-03-24 | -0.239 / +0.250 | -0.57 / +0.60 | 0.809 | +0.218 / 0.27× | 2025-04-24 | -0.173 / +0.081 | -0.44 / +0.21 | 0.839 | -0.146 / 0.17× |
| 2026-05-25 | -0.030 / +0.244 | -0.11 / +0.90 | 0.497 | +0.706 / 1.42× | 2023-01-24 | -0.036 / +0.159 | -0.11 / +0.50 | 0.497 | -0.043 / 0.09× |
| 2026-07-24 | -0.308 / +0.000 | -1.88 / +0.00 | 0.280 | -0.553 / 1.98× | 2015-12-28 | -0.023 / +0.064 | -0.15 / +0.42 | 0.279 | -0.044 / 0.16× |
| 2026-10-26 | -0.088 / +0.043 | -0.54 / +0.26 | 0.312 | -0.033 / 0.10× | 2020-11-23 | -0.015 / +0.156 | -0.09 / +0.92 | 0.307 | +0.165 / 0.54× |
| 2026-11-27 | -0.270 / +0.004 | -1.55 / +0.02 | 0.326 | -0.499 / 1.53× | 2019-04-22 | -0.027 / +0.114 | -0.20 / +0.86 | 0.331 | +0.298 / 0.90× |

- [All ordinary and miss paths](tables/i3_paths.csv) use OANDA one-minute highs and lows plus D12’s closing marks. The 30 Nov 2026 minute file ends at 07:56 UTC. The next session’s daily low and high lie within the recorded extremes for that case and every other completed release. No reaction crossed 31 December.
- ATR is the mean true range of the prior 20 sessions. RV is the sample SD of their daily log returns. The [lookback ledger](tables/i3_risk_legs.csv) splits each year turn at the final December close. The [median absolute endpoint](tables/i3_path_summary.csv) is 1.15 daily σ on 19 misses versus 0.77 on 85 ordinary releases. This compares a two-session window with one day’s realised move and cannot establish a premium over implied volatility.

### 7. The 25 December release

[TradingView’s pre-release snapshot](https://raw.githubusercontent.com/worrawoot-git/economic-calendar/6444a895c92cf8f504d74ec3bf6a0d2c0924d6f7/data.json) at 21:59 UTC on 24 Dec carried a **−$11.10bn** consensus. [Event 1001701393203](https://raw.githubusercontent.com/worrawoot-git/economic-calendar/a42ff7517214fac796e5dc35672e3e4e383b0ead/data.json) printed **−$14.77bn** at 03:30 UTC on 25 Dec. The −$3.67bn error was −2.20 SD against 131 earlier errors with a $1.667bn sample SD.

| From USDTHB 33.96 at release | Yahoo five-minute indication | Change | Ordinary median absolute move |
|---|---:|---:|---:|
| 04:30 UTC, exact first hour | 33.99 | +0.088% | 0.047% (57) |
| 10:10 UTC, last change | 34.02 | +0.177% | 0.122% (83) at minutes 390–400 |
| Next session at 17:00 NY | Unscored | — | 0.221% (85) |

**No valid Christmas close.** [Five-minute closes](tables/i3_events.csv) from 05:10 through 17:00 New York stayed at 34.02. The nominal endpoint is Monday 28 Dec at 17:00 NY, Tuesday 29 Dec at 06:00 Singapore. The missing release-day close makes this case ineligible even then. The calendar surprise is known, while the frozen indication cannot establish a completed reaction.
