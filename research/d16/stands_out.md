# D16 · What stands out

- **[31 Dec funding](details/t08_tables.md)** · When effective SOFR exceeded the reserve rate by over 5bp a calendar week out, 4/4 turns finished above +5bp vs 22/104. THIN, none in December. The 24 Dec fixing was +7bp, but only +4bp was known then.
- **[China support](details/t10.md)** · CSI 300 is 22.7% off its high. After declines of at least 10%, it rose from the pre-report close through +1 in 11/12 volatile cases vs 367/730 similar dates, but just 2/5 in quiet markets like this vs 417/846. THIN, overlapping notices.
- **[JGBs, 5 Jan](details/t11_notes.md)** · Within two months of a BoJ hike, 10y yields rose from the prior close on 14/16 sale days vs 149/264. By the second close after auction only 9/16 were higher vs 137/264. THIN, eight hikes and one January.
- **[US jobs, 8 Jan](details/t04_notes.md)** · Two-year futures moved against payrolls in 12/13 first hours when a gap below 50k conflicted with both pay and unemployment, vs 41/112 for all gaps that small. By next close, 7/13 vs 39/107. THIN, early calendars differ by 42k.
- **[ISM, 5 Jan](details/t02.md)** · On headline beats with prices below forecast, gold fell 20/24 from 10:00− to 10:30 NY vs 60/113 all and 36/52 headline beats. Only 11/24 vs 57/115 all by the next 13:30. THIN, spot then futures since May 2017.
- **[Commodity resets, 8–15 Jan](details/t06_notes.md)** · Silver and hogs each imply buying near 6% of open interest. Farm proxy buyers beat peers in 59/96 ten-session leads vs 105/196, then 42/97 BCOM rolls vs 99/199. No equivalent silver flow history.
- **[31 Dec → 4 Jan, China PMI](details/t01_components.md)** · The official surprise matched the private sign in 69/136 pairs vs 70/136 for always guessing a beat. Even with new orders above 50, both scored 45/81. Poll cutoffs unverified.
- **[Hong Kong funding](details/t12.md)** · Both next 1m HIBOR fixings extended the borrowing morning’s move in 5/5 draws over HK$5bn vs 2,301/4,856 nonflat days. THIN. The initial fix preceded borrowing. The only two declines were quarter-ends.

**30 December 2026 – 29 January 2027 inclusive, Singapore.** Public prices through each market’s 29 December close where available. The requested Spanish release check is separate. Forecasts can differ across calendars. Each daily or intraday comparison uses its own observable dates. THIN marks small samples. Chance figures are descriptive calculations with the stated base, sensitive to selection and clustering.

[Coverage by request and sources wanted](completeness.md) · [Digest](codex_research.json) · [Candidate rules](confirm_candidates.md) · [Clocks, data and replication](code/README.md)

## 1. China PMI | The apparent year-end link disappears against the simple guess

**NBS got the same month’s private surprise right 69/136 times. Always guessing a beat got 70/136.** At ≥1 prior standard deviation the score was 17/28 versus 15/28. Across the seven December-to-January pairs it was 5/7, also the score for always guessing a miss. **THIN** · December 2018–24. With each series beating twice, random pairing would match at least five times in 11 of 21 arrangements.

- [29 Dec calendar](details/t01_future.csv) · TradingView at 18:00 UTC shows **31 Dec 09:30 SGT NBS 49.5** (prior 49.4) and **4 Jan 09:45 RatingDog 51.1**. FXStreet agrees on 49.5. Earlier Forex Factory and Myfxbook snapshots showed 49.3 and 49.4. An unchanged print could land on either side. Survey medians unverified.
- [Jan 2010–Nov 2026](details/t01.md) · ForexFactoryScraper has all 203 monthly pairs. Private forecasts start Oct 2012. Exclude private-first releases and ties. [Supplementary NBS tables](details/t01_components.md) lift both order series to 127/136 pairs. Above 50, new orders gave 45/81 sign matches, tying the simple beat guess. Below 50 the score was 19/45 vs 23/45 always guessing a miss. Export orders gave 16/33 above and 48/92 below vs 17/33 and 51/92 for always guessing a beat. No component poll.

**Private release, last completed minute → +30 minutes.** Cells give moves with the private surprise / n and median aligned bp. Beats correspond to higher AUD, copper and H-shares and lower USDCNH. Ordinary means an absolute surprise below 0.5σ. [Both releases, +30, +60, close and daily comparisons](details/t01.md#intraday-reactions) include the shorter H-shares CFD series from Nov 2020. NBS agreement is only known later.

| Market | Agree | Disagree | Ordinary | All |
|---|---:|---:|---:|---:|
| AUDUSD | 34/66 · +0.8 | 39/61 · +3.2 | 31/56 · +0.5 | 86/146 · +1.8 |
| USDCNH | 29/62 · −0.3 | 31/58 · +1.0 | 30/55 · +1.0 | 70/135 · +0.6 |
| Copper CFD | 36/66 · +3.3 | 39/61 · +7.3 | 27/56 · −0.3 | 84/146 · +4.7 |
| H-shares CFD | 12/23 · +14.5 | 8/20 · −15.6 | 9/20 · −15.6 | 24/50 · −0.6 |

**Pre-release split** · On disagreements AUDUSD followed the private print in that half-hour 26/38 times with leveraged funds net short and 13/23 net long, against 39/61 pooled and 86/146 overall. [All state splits](details/t01_splits.csv) · [Five nearest per release and market](details/t01.md#daily-fallback-clocks-and-pre-release-state) · [Sources wanted](details/t01.md#sources-wanted)

![NBS sign against the prevailing private sign in each same-month group](charts/t01.svg)

## 2. ISM manufacturing • the headline still led in hiking years

**Tue 5 Jan, 23:00 Singapore.** In the [29 Dec TradingView snapshot](details/t02_future.csv) the headline forecast was 55.1 and prices 69.3. Myfxbook had 55.5 and 68 on 28 Dec. Employment was blank on TradingView. None is a verified survey median. FXStreet and Forex Factory support 5 Jan despite an extra blank 4 Jan entry on TradingView.

From just before 10:00 to 15:00 New York, 10y futures followed the headline on **55/87** disagreements vs 82/148 ordinary and 137/235 all directional prints. In 2017–18, 2022–23 and 2026 the tally was **19/27** vs 19/32 ordinary and 38/59 all. Prices won 8/27. Construction spending shared the first hour on 77/87 disagreements.

**10:00− → 10:30 NY, Jan 2007–Dec 2026.** Cells show up / n and median price bp. Ordinary includes same-sign releases and ties. DXY and ES minutes start in 2024, gold in 2017. DX futures are separate. [Both directions at 30m, 60m, close and next close](details/t02.md) include the thinner cells and daily comparisons.

| Market | Headline miss, prices beat | Headline beat, prices miss | Ordinary | All |
|---|---:|---:|---:|---:|
| 2y future | 21/36 · +0.7 | 16/47 · −0.7 | 66/149 · 0.0 | 103/232 · 0.0 |
| 10y future | 23/36 · +2.9 | 15/47 · −5.0 | 69/149 · −1.2 | 107/232 · 0.0 |
| DXY · THIN | 1/3 · −10.8 | 5/5 · +6.8 | 2/6 · −8.9 | 8/14 · +5.8 |
| DX future | 12/34 · −5.1 | 30/42 · +4.7 | 67/142 · −0.5 | 109/218 · +0.2 |
| USDJPY | 12/39 · −4.3 | 36/48 · +10.0 | 79/151 · +0.9 | 127/238 · +1.6 |
| ES · THIN | 2/6 · −17.0 | 5/6 · +27.6 | 9/15 · +5.1 | 16/27 · +5.7 |
| Gold | 14/25 · +11.8 | 4/24 · −17.7 | 35/64 · +1.3 | 53/113 · −1.5 |

- **After 10:30 NY** · 52% of the net 10y move to 15:00 remained on 83 disagreements vs 61% on 149 ordinary and 58% on all 232 paired days. The calculation weights days by absolute move and uses the eventual sign.
- **Pre-release state** · From 10:00− to 15:00, 10y futures rose on 10/28 disagreements after a five-session rise in the two-year yield vs 25/44 ordinary and 35/72 all. After a yield fall, 28/52 vs 44/96 and 72/148. [State splits](details/t02_state.csv) · [Nearest five](details/t02_nearest.csv) · [Release and source audit](details/t02.md#calendar-and-sources)

![10y futures and gold reactions from a pre-ISM mark to each endpoint](charts/t02_ism.png)

## 3. Euro flash · The split looked decisive only after US news

**Wed 6 Jan, 18:00 Singapore.** Headline and core landed on opposite sides of consensus just **7/160** times. EUR/USD moved a median **2.9 pips in absolute terms** from immediately before the flash to +60 minutes, against 8.4 on 24 double in-lines and 6.45 on all 160. On the three headline beats with core misses, Schatz, Bund and deferred Euribor futures rose together while EUR/USD fell on **1/3** first hours vs 8/39, then **3/3** by local closes vs 11/38. THIN. [31 Jul 2019, 1 Apr and 1 Jul 2022](details/t03_notes.md) each had a later Fed decision, payrolls or ISM. Random three-date draws give the closing pattern about 2% of the time.

[Calendar check](details/t03_calendar.csv) · TradingView showed January headline/core forecasts of 3.7%/2.4% on 29 Dec. Myfxbook showed 3.6%/2.5% on 28 Dec. Neither establishes a survey median. **Spain, 30 Dec, checked separately after cutoff** · FXStreet reports national CPI 3.5% vs 3.7%, harmonised 3.4% vs 3.9%. INE unavailable. Neither print entered the history.

**Last completed bar → +60 minutes** except BTP−Bund, prior weekday close → release-day close. Cells show up / n and signed median in 0.01 futures price units, FX pips or spread bp. Headline comes first. Ordinary means both in line.

| Market | Miss / beat | Beat / miss | Both miss | Both beat | Ordinary | All paired |
|---|---:|---:|---:|---:|---:|---:|
| Schatz | 1/2 · −2.5 | 1/3 · 0 | 2/9 · 0 | 5/14 · −0.5 | 2/3 · +2 | 21/53 · 0 |
| Bund | 1/2 · −16.5 | 2/3 · +1 | 6/13 · 0 | 8/17 · −3 | 2/5 · −2 | 29/60 · 0 |
| Euribor | 1/4 · −0.25 | 2/3 · +0.5 | 14/28 · +0.25 | 12/28 · 0 | 5/16 · 0 | 52/125 · 0 |
| EUR/USD | 2/4 · −1.05 | 1/3 · −2.9 | 16/33 · −0.4 | 15/35 · −0.8 | 14/24 · +0.6 | 74/160 · −0.25 |
| BTP−Bund | 1/2 · −1.35 | 1/2 · −0.6 | 3/7 · −0.2 | 16/20 · +1.95 | 4/6 · +0.5 | 36/57 · +0.7 |

- **Already known?** On double beats, first-hour EUR/USD absolute moves shrank to 3.6 pips after three country beats (9) vs 8.8 after mixed or flat prints (23). On double misses they grew to 10.0 (8) vs 3.8 (18), against 6.45 all. Only two triple-miss cases remain with annual polls only.
- **Prior state** · The 21 Dec CFTC report, public on the 23rd, showed leveraged funds short 80,125 EUR contracts, in the bottom 1% of the past three years. They were net short before 7/7 splits vs 106/160, a 5.2% random draw. EUR/USD still rose in just 3/7 first hours vs 54/106 on all short setups and 74/160 overall. [State splits and all windows](details/t03_tables.md) · [Five nearest by 29 Dec NY close and ECB fix](details/t03_nearest.csv) · [Gaps and sources wanted](details/t03_notes.md#sources-wanted).

![EUR/USD pips after all seven split euro inflation releases, first half-hour, first hour and New York close](charts/t03.png)

## 4. Jobs • the size of the headline miss or beat matters

**Fri 8 Jan, 21:30 Singapore.** [TradingView on 29 Dec](details/t04_future.csv) showed +67k payrolls and +0.3% monthly pay. Myfxbook on the 28th showed +25k and +0.2%. Both had unemployment at 4.1%. The 42k difference spans most of the 50k threshold. Neither is a verified poll. A print between +25k and +67k would change sign across these snapshots.

When pay and unemployment both contradicted the payroll surprise, the US two-year future followed them in 25/39 first hours. It went against payrolls on 75/231 comparable releases. The split at the existing 50k threshold is stark, with 12/13 below and 13/26 at or above it. USDJPY followed payrolls in 25/39 first hours vs 171/237 overall.

January 2007 – December 2026. Each cell gives moves **against** the nonzero payroll surprise / n, then median absolute move. On a beat that means lower yields, USD or ES, or higher TU or gold. Reverse on a miss. A lower unemployment rate is a beat. The first column requires both other surprises to oppose payrolls and a payroll gap below 50k in magnitude. Ordinary includes all nonzero gaps below 50k.

| Asset and window, New York | Small gap, both oppose | Ordinary | All |
|---|---:|---:|---:|
| Two-year future, 08:30− → 09:30, 1/128 | 12/13 · 4.5 | 41/112 · 6 | 75/231 · 7 |
| Two-year par yield, prior close → same close, bp | 7/13 · 2 | 33/112 · 3 | 63/237 · 3 |
| USDJPY, 08:30− → 09:30, price bp | 7/13 · 18.4 | 37/112 · 24.1 | 66/237 · 27.9 |
| Gold, 08:30− → 09:30, price bp | 7/12 · 41.7 | 35/94 · 32.3 | 72/206 · 38.5 |
| DXY, prior close → same close, points | 6/13 · 0.18 | 46/109 · 0.24 | 86/230 · 0.29 |
| ES, prior close → same close, points | 4/13 · 23.75 | 45/109 · 11.25 | 95/230 · 15.75 |

- **Pre-event split** · From 08:30− to 09:30, TU followed both opposing components on 6/7 small surprises after a five-session rise vs 20/55 ordinary and 38/120 all. After a flat or down week it was 6/6 vs 21/57 and 37/111. THIN. The prior Fed decision adds little resolution with only one cut in these 13 cases.
- **After a negative first print** · The next report missed 21/37 times vs 111/237 comparable reports. The negative month was revised down 21/37 vs 104/237, median −5k vs +5k. Of the 37 cases, 31 were in 2007–10. November 2026 printed −6k against the Forex Factory archive’s +92k. Its next revision is unknown.
- [All 18 combinations by market](details/t04_matrix.md) · [Fed regimes, cases and sources](details/t04_notes.md) · [State splits](details/t04_state.csv) · [Nearest five](details/t04_nearest.csv) · [Calendar and surprises](details/t04_roster.csv). Cash two-year intraday quotes are missing. Index and equity-future minutes are short. The forecast panel cannot be certified as a survey median.

![Two-year Treasury futures by payroll surprise size and agreement with the two other releases](charts/t04_jobs.png)

## 5. Wide credit, quiet VIX • small caps rose in the first week

**29 Dec close.** ICE US high-yield OAS was **3.51%** at the 90.54th percentile over 756 NYSE closes. The 3.52% mark was 28 Dec. VIX was 15.55 against a 252-close median of 17.485. VVIX closed at 78.61 on 28 Dec, its lowest since 9 Jul 2024, then 81.00. [Dated observations and sources](details/t05.md)

**THIN.** The first joint close after 20 clear sessions was 18 Dec. Its first five sessions ended 28 Dec with HY 13 bp tighter and Russell +0.19%. Across 12 starts, Russell rose 10 times, about a 3.9% chance of at least that many at the all-date frequency under independent draws. Six starts came in 2000–01. The only two after 2015 gained 0.11% and 0.19%, below the comparable +0.28% median over 2,679 dates.

**First joint close → NYSE close shown, 1997–29 Dec 2026.** Hits/n and median vs all eligible dates. Year turns are [split at the last December close](details/t05_turn.csv). Background only, not caused by the event.

| Market | +5 | +10 | +20 |
|---|---:|---:|---:|
| HY tighter · bp | 9/12 · −17.5 vs 3,450/6,555 · −2 | 7/11 · −10 vs 3,397/6,410 · −2 | 7/10 · −27.5 vs 3,294/6,130 · −4 |
| VIX up · points | 5/12 · −0.39 vs 3,052/6,565 · −0.15 | 5/11 · −0.35 vs 2,981/6,430 · −0.21 | 3/10 · −1.76 vs 2,763/6,160 · −0.37 |
| Russell up · % | 10/12 · +1.00 vs 3,575/6,565 · +0.32 | 8/11 · +2.89 vs 3,586/6,430 · +0.47 | 8/10 · +3.48 vs 3,603/6,160 · +1.09 |

- **Which side adjusted?** At +10, only 1/11 spreads had left the top 15% vs 20/304 qualifying closes. VIX was back at or above its median on 5/11 vs 85/304. Adding a 252-close VVIX low leaves only 18 Apr 2008 and 23 Dec 2026. The latter reaches +5 on 31 Dec.
- **Before the signal**, Russell rose over the next five sessions on 8/9 starts after a five-session rise in the 2y yield vs 1,633/3,095 all, and 1/2 after a fall vs 1,698/3,024. No earlier joint start matched all five 29 Dec regime signs. [Every layer, linked market, regime, state and nearest five](details/t05_tables.md)

![Five-session outcomes for wide HY and low VIX, with each dated Russell move](charts/t05_credit.png)

## 6. Commodity resets · Silver and hogs swap places if the index mix changes

**GSCI 8, 11–14 Jan** (business days 5–9). **BCOM 11–15 Jan** (6–10). One public model starts Bloomberg a session earlier. Issuer schedules unverified. [Rules and 36 calendars](details/t06_notes.md). At 29 Dec delivery prices and 21 Dec OI, modeled net buying is **silver +5.93%, lean hogs +5.69%, gas +3.20%** of futures OI. Sales are largest in ULSD −1.63%, cotton −1.51% and sugar −1.45%. Only 20 of 27 markets have OI. At a 50% BCOM allocation instead of 68%, hogs lead at 5.60% vs silver 4.66%. [Lots, dollars, shifts and scenarios](details/t06_rank.csv).

**Was it anticipated?** Repricing the previous January’s farm index holdings with prices known ten sessions before the roll identifies potential purchases. Those contracts more often beat their sectors before the roll than during it. The index-trader position change agreed with the proxy's sign in 140/199 cases vs 106/199 net increases. The basket omits energy and metals. Historical issuer pairs support only a rough 2026 calculation. No inference about executed orders.

| BCOM clock, 17 Januaries 2010–26 · nearby minus other sector members | Proxy buyers outperform | All eligible | Median pp vs all |
|---|---:|---:|---:|
| 10 sessions before BD5 close → final December close | 50/97 | 99/199 | +0.20 vs −0.01 |
| Final December close → BD5 close | 56/96 | 101/196 | +0.31 vs +0.13 |
| Both lead legs compounded by asset | 59/96 | 105/196 | +0.67 vs +0.16 |
| BD5 → BD10 close | 42/97 | 99/199 | −0.46 vs −0.03 |
| BD10 → 10 sessions later | 50/97 | 93/199 | +0.22 vs −0.40 |

**Silver setup** · Below its 200-day mean, up 6/8 BCOM rolls vs 11/17 overall. The [five closest](details/t06_nearest.csv) all rose, but only 3/5 beat metals vs 8/17. THIN. Five straight gains at the unconditional frequency would occur about 11% of the time under independent draws. [State splits](details/t06_splits.csv) · [Next contract and sector](details/t06_comparisons.csv). The [annual reset](details/t06_notes.md) forces changes in tracked quantities. The timing of any price response is uncertain.

![Modeled January 2027 net lots as a percentage of CFTC open interest under three activity assumptions and a second allocation](charts/t06.png)

## 7. January US bond supply • the swap pattern weakened under SOFR

**31 Dec close → 8 and 15 Jan 2027.** Payrolls are due 8 Jan. At the 29 Dec close the 10y was 5.07%, 7.92 bp above its 50-session mean. The final December state is still open. [Andra Markets on 15 Dec](details/t07.md#january-2027) expected heavy issuance in the first two weeks. Its $1.9–2.4tn range covered full-year bank forecasts. I found no January dollar total.

**THIN.** With 10y above its mean at year-end and payrolls by session five, the 10y swap spread widened through session five only **1/11** times vs 56/125 comparable month opens. Eight narrowed and two were flat. The one increase was 0.03 bp. The chance of at most one increase at that base is 1.4% under independent draws. The SOFR-only sample split 1/2 vs 16/37. [All eleven dates](details/t07_tables.md#the-eleven-conditional-starts)

**Final December close → fifth and tenth US bond closes, 1998–2026.** Up / n and median bp vs all month starts. The swaps use LIBOR through 2021, then SOFR. Four early 30y Januaries use Treasury's extrapolation factor. Background only, not caused by the event.

| Market | Fifth close | Tenth close |
|---|---:|---:|
| 10y yield | 16/29 · +3 vs 184/348 · +1 | 13/29 · −1 vs 186/348 · +2 |
| 30y yield | 17/29 · +2 vs 192/348 · +2 | 15/29 · +1 vs 192/348 · +3 |
| 5s30s | 17/29 · +1 vs 184/348 · +1 | 19/29 · +4 vs 178/348 · +1 |
| 10y swap spread | 6/26 · −1.62 vs 133/310 · −0.28 | 11/26 · −1.43 vs 118/308 · −1 |
| 30y swap spread | 7/26 · −1 vs 135/310 · −0.10 | 9/26 · −0.95 vs 118/308 · −1 |
| ICE IG OAS | 4/8 · +0.5 vs 37/101 · 0 | 3/8 · −1.5 vs 40/101 · −1 |

- **Before the turn** · After a five-session rise in 10y, it rose again to the fifth January close on 5/11 vs 69/134 all. After a fall, 10/16 vs 110/201. [Controls, other months, post-Labor Day and nearest five](details/t07_tables.md)
- **Mechanism** · [BIS](https://www.bis.org/publications/uneasy-calm-awaiting-lift-off) identifies issuer hedging as one source of downward swap pressure. The similar five-session 10y spread move after Labor Day, −1.36 bp on 26 vs −0.28 bp on 310 all month starts, weakens the January-specific case. [Coverage and source gaps](details/t07.md)

![Five-session January swap spread changes under LIBOR and SOFR, with same-state all-month frequencies](charts/t07_swaps.png)

## 8. Dollar funding · No previous December was above +5bp a week out

**28 Dec SOFR 4.22% less IORB 4.15% = +7bp**, published 29 Dec. The 24 Dec fixing was also +7bp, published on the 28th. On the 24th, the latest available fixing was +4bp. Five funding sessions before 31 Dec also gives +4bp. No prior December exceeded +5bp on either definition. **Three sessions out** the two matches were 2024 and 2025. They ended at +9 and +22bp and regained the D−10 level in one and three sessions, respectively. THIN, 2/2 vs 3/8 December closes above +5bp. [All 104 turns](details/t08_tables.md).

| Last funding day, Apr 2018–Nov 2026 | Above +5bp | Median bp | Back by +2 if above D−10 | Repo >$1bn since launch | Reserves higher one month later |
|---|---:|---:|---:|---:|---:|
| Ordinary month | 13/70 | −2 | 15/41 | 3/44 | 34/69 |
| Quarter ex December | 6/26 | −1 | 6/17 | 4/16 | 14/26 |
| December | 3/8 | −1 | 1/4 | 1/5 | 4/8 |
| Above +5bp a calendar week before | 4/4 | +26.5 | 2/4 | 1/1 | 4/4 |
| All | 22/104 | −2 | 22/62 | 8/65 | 52/103 |

**THIN** · The four early cases were Apr, Jul and Oct 2019 and Oct 2025. Four consecutive hits at 22/104 would be about 0.2% under independence, a poor assumption given clustering. The Treasury cash balance fell in 4/4 vs 57/103. Reserve Bank credit rose in just 1/4 vs 40/103. [Stocks and flows](details/t08_notes.md) separate a reserve increase from Fed action. Reserves were $3.006tn on 23 Dec, marketable bills $7.609tn at 30 Nov, the latest confirmed month. Overnight awards were zero on 29 Dec.

**Pre-state** · With a rising five-session published gap, December finished above +5bp in 2/4 vs 3/8. [State splits](details/t08_splits.csv) · [Nearest five](details/t08_nearest.csv) · [Bills, FX and limited 3m basis](details/t08_tables.md#market-comparisons). [BIS](https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress) links year-end pressure to tighter dealer balance sheets around reporting dates.

![Effective SOFR less reserve rate over the last funding sessions and first two subsequent sessions in all December turns and the four early pressure cases](charts/t08.png)

## 9. Sovereign supply · Korea cut the long end into a steeper curve

**[Korean ministry, 29 Dec, 17:00 KST](https://raw.githubusercontent.com/kwonmw11/bond-schedule-data/8e1c81d79c931d425c7ebafb2bfcd51fb01aa4fb/data/files/kdi_292260_908b1820cb0a.pdf)** · 2027 gross **₩219.8tn**, down 5.9 vs plan but up 3.8 vs actual. Net **₩91.3tn**, down 12.4 vs actual. The release quotes a 17.1 cut vs plan. [Last December's original](details/t09_korea.csv) was 109.4, implying **18.1**. The 20/30/50y midpoint falls from 35% to **30% ±5pp**, or ₩65.94tn vs 79.0 on initial plans. Both bands overlap. Guidance moves to twice a year.

**Pre-release** · Korea 10s30s steepened 11.7bp from 14 to 29 Dec, ten local sessions, to 27.6bp. The release followed the close. D0 is outside the cutoff. Japan has the only measured historical share cuts. Its curve had already flattened before all five. Only one flattened on D0, the 26 Dec 2025 plan, and that move reversed by end-January. Four others finished January flatter than before the release, 4/5 vs 8/16 overall.

**Japan, 2010–26** · 30y less 10y. Flatter / n and median bp, local closes. D0 and the next two days are separate daily moves. January is background, not caused by the event.

| MOF calendar share | D−11→−1 | D−1→0 | 0→+1 | +1→+2 | Dec close→Jan close |
|---|---:|---:|---:|---:|---:|
| Cut | 5/5 · −2.4 | 1/5 · +0.9 | 2/5 · +0.1 | 5/5 · −1.2 | 4/5 · −3.2 |
| All | 12/16 · −2.2 | 6/17 · +0.5 | 9/16 · −0.1 | 9/16 · −0.25 | 7/14 · −0.2 |

**[Pre-event split](details/t09_tables.md#before-the-announcement)** · After a steeper prior week, as in Korea, Japan flattened on D0 in 2/5 cases vs 4/12 after a flatter week and 6/17 overall.

**THIN** · Five flatter second days occur in 2.9% of random five-date draws. By +2 only 3/5 lay below D−1 vs 8/16. The 2020 share cut raised long issuance ¥6.6tn. The [25 Dec 2026 plan](details/t09_japan.csv) left ¥17.4tn and 10.33% unchanged. No authenticated survey median. [45 annual observations, 23 separate budget or component dates](details/t09_roster.csv) · [Prices and five nearest](details/t09_tables.md) · [Coverage and sources wanted](details/t09_notes.md#sources-wanted).

![Japanese 10s30s before and after each long-end supply share cut, daily changes, December and January legs](charts/t09.png)

## 10. China state buying | The drawdown is deep but realised volatility is low

**CSI 300 stood 22.68% below its 252-close high on 29 December.** [Two histories](details/t10_peak.csv) agree on 3,912.01 against 5,059.66 on 22 June. The [18:32 Beijing report](details/t10.md) describes purchases conditional on irrational declines. The amount and timing remain open. Mainland D0 is pending. USDCNH fell 0.16% from the 28 to 29 December New York close.

**[32 national statements](details/t10_dates.csv), 21 completed Shanghai D0s since 2015.** Of 17 after a ≥10% fall, CSI 300 rose 13 times through +1 against 784/1,576 matching days. No statements within 2% of a high. Official and press archives are patchy before 2019. A report may follow the actual buying.

**Last pre-report close → first close after report (D0), then +1 and +2 sessions.** Median % moves, CGB in bp. Each entry shows event / all comparable days. n is event count across the three windows. [Directions, denominators, drawdown splits and +20 background, not caused by the event](details/t10_tables.md) · [Year-end legs](details/t10_turn.csv).

| Market | n | D0 | +1 | +2 |
|---|---:|---:|---:|---:|
| CSI 300 | 21 | +0.95 / +0.02 | +1.16 / +0.04 | +1.15 / +0.05 |
| SSE 50 | 21 | +0.88 / +0.01 | +1.49 / 0.00 | +1.03 / +0.03 |
| CSI 1000 | 21 | +0.65 / +0.10 | +1.03 / +0.12 | +2.08 / +0.18 |
| HSCEI | 21 | +0.76 / −0.01 | +0.67 / −0.03 | +0.63 / −0.05 |
| USDCNH | 20, 19, 19 | −0.07 / 0.00 | −0.08 / +0.01 | −0.05 / 0.00 |
| China 10y | 21 | 0 / 0 | 0 / 0 | 0 / 0 |
| SSE SOE 100 ETF / CSI 1000 | 21 | +1.01 / −0.09 | +0.14 / −0.07 | +0.14 / −0.13 |

- **Pre-state** · CSI 300 volatility is 0.46× its trailing norm. After a ≥10% fall and low volatility the index rose through +1 in **2/5** against 417/846, versus **11/12** in high volatility against 367/730. **THIN** · D0s 12 and 24 Oct, 4 Dec 2023, 19 Jun and 24 Sep 2024. Chance of ≤2 gains about 51% assuming independent draws. [State splits](details/t10_stats.csv) · [Five nearest by asset](details/t10_nearest.csv).
- **State firms led briefly.** The SOE 100 ETF beat CSI 1000 on 15/21 D0s vs 1,337/2,807, falling to 11/21 through +2 vs 1,302/2,731. Spacing announcements three sessions apart cuts the CSI 300 +2 median to +0.15% vs +0.05% on all days (9/17 positive vs 1,504/2,912). [Methods and sources wanted](details/t10.md#sources-wanted)

![CSI 300 gains after buying announcements by pre-report volatility](charts/t10.png)

## 11. Japan · The post-hike 10y sell-off often faded

[MOF, 28 Dec](details/t11_notes.md) · **Tue 5 Jan, 10y about ¥2.6tn. Thu 7 Jan, 30y about ¥0.6tn.** The 18 Dec BoJ hike puts both inside the two-month window. Across all months after hikes, 10y yields rose on **14/16** auction days vs 149/264, but only **9/16** through the second subsequent close vs 137/264. Median tail widened to 5 sen from 3 on all 264, cover slipped to 3.14× vs 3.30×. THIN. Drawing 14 or more positives at random gives 0.74%, an optimistic comparison across just eight hikes. Only January 2026 qualifies, and its 6 Jan 10y move swung from +1.2bp to −2.8bp by the 8 Jan 30y sale.

**Own-tenor yields, 2005–26** · higher / n and median bp from previous Tokyo close. Tail and cover are auction medians. The nine unreported 30y tails, including two Januaries, all predate the [April 2007 change to multiple-price bidding](details/t11_notes.md#roster-frozen-before-price-matching).

| Sale | D0 | Through +2 | Tail sen (n) | Cover × |
|---|---:|---:|---:|---:|
| 10y Jan | 14/22 · +0.65 | 11/22 · 0 | 3 (22) | 3.38 |
| 10y Feb–Dec | 135/242 · +0.40 | 126/242 · +0.10 | 3 (242) | 3.29 |
| 10y all | 149/264 · +0.40 | 137/264 · +0.10 | 3 (264) | 3.30 |
| 30y Jan | 9/20 · −0.20 | 8/20 · −0.75 | 10 (18) | 3.54 |
| 30y Feb–Dec | 83/194 · −0.40 | 84/194 · −0.15 | 12 (187) | 3.46 |
| 30y all | 92/214 · −0.35 | 92/214 · −0.25 | 12 (205) | 3.47 |

- **Prior state** · At a 756-session high on D−1, yields rose on 5/10 and 6/12 sale days respectively. After hikes, 30y rose on only 4/13. December highs through 25 Dec were 2.810% and 4.043%, below October's 3.111% and 4.168%. MOF marks are missing on 28–29 Dec. [A separate 29 Dec feed](details/t11_notes.md#second-source-for-the-last-two-sessions) shows 2.780% and 4.082%. Both rose 5.8bp from the 28th. After a positive prior week in January, 10y rose on 7/12 vs 14/22 and 30y on 4/9 vs 9/20.
- **January story unknown.** [Five-session run-up by year-end leg](details/t11_turn_comps.csv) · [Futures, USD/JPY and daily changes](details/t11_tables.md) · [State splits](details/t11_summary.csv) · [Five nearest](details/t11_nearest.csv). Futures end 1 May. Provisional cash matches use 25 Dec and FX uses 29 Dec.

![Japan auction-day and cumulative second-close yield changes for every auction within two months of a BoJ hike](charts/t11.png)

## 12. Hong Kong’s reported HK$35.3bn overnight draw

**The balance increase lasted one session. The 1m fixing fell further.** [29 December reports](details/t12_reports.csv) put the record draw on Monday night, 28 December. HKMA attributed slower interbank flows to bank payment delays and said RTGS functioned normally. The [archived HKMA balance](details/t12_snapshot.csv) rose HK$35.308bn on 28 December and gave it all back on 29 December. This supports the press report. Gross borrowing and the record remain unverified directly.

**THIN.** 1m HIBOR changes in bp, prior HK fixing → draw morning (D0), then D0 → each subsequent fixing. D0 at 11:15 precedes overnight borrowing. The 2019 year-end row splits at 31 December. Asterisks indicate press dates inferred from the next morning’s report.

| D0 | HK$bn | Evidence on cause | Prior → D0 | D0 → +1 | D0 → +2 |
|---|---:|---|---:|---:|---:|
| 28 Sep 2018 | 20.059 | Quarter-end | −4.358 | −25.482 | −46.035 |
| 27 Nov 2019 | 10.919 | Day after Alibaba listed, link unproven | +10.250 | +5.619 | +9.131 |
| 31 Dec 2019 | 13.400 | Year-end | −4.137 | −39.845 | −52.399 |
| 18 Feb 2025 | 5.500 | Unknown | +7.238 | +11.661 | +10.869 |
| 12 Nov 2026* | 7.660 | Unknown | +4.411 | +3.851 | +2.464 |
| 28 Dec 2026* | 35.300 | Payment delay reported | −2.625 | −5.607 | Pending |

- **Persistence.** Both subsequent 1m fixings lay farther in the D0 direction in 5/5 versus 2,301/4,856 nonflat HK days since 2005 (2.4% simple chance). Just keeping the D−1 → D0 sign from D−1 to both endpoints gave 5/5 versus 3,411/4,856. Requiring each daily increment to agree gave 3/5 versus 1,721/4,856. USDHKD extended beyond D0 on both closes in only 1/5 versus 1,994/5,621. From the 24 December NY close it rose 6 pips by 28 December and fell 7 pips cumulatively by 29 December.
- **Pre-event.** 1m HIBOR rose 117.7bp over the 21 sessions to 24 December. Above the 50-day mean, as then, it finished higher from D−1 through +2 in 1/3 versus 1,311/2,696 all days. Below it, 2/2 versus 1,112/2,631. The [two nearest of five](details/t12_tables.md#nearest-prior-cases) were the quarter-ends, the only two prior D0 declines. Calendar effects could explain the pattern.
- **Other failures.** US fed funds stayed below the pre-failure rate through +2 after Bank of New York in 1985. After DBS and Citi’s October 2023 weekend outage, SORA reversed by +1 and USDSGD by +2. [All 13 comparisons](details/t12_tables.md#operational-comparisons) distinguish bank settlement failures from retail and system disruptions.
- [All tenors, spreads and spot, including +5 background not caused by the event](details/t12_tables.md) · [Pre-event splits and bases](details/t12_stats.csv) · [Source gaps](details/t12.md#sources-wanted). Daily window history ends 26 November 2025. The final 268 scheduled sessions rely on partial news coverage. December overnight and 3m fixing gaps remain. No observed 1y forward history.

![1m HIBOR from the prior fixing to the borrowing date and from that morning to the next two HK fixings](charts/t12.png)
