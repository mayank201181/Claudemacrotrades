# D16 · What stands out

- **[US jobs, 8 Jan](details/t04_notes.md)** · When payrolls missed or beat by <50k and both pay and unemployment contradicted them, two-year futures followed the components in 12/13 first hours against 41/112 ordinary moves against payrolls. Just 7/13 by the next close vs 39/107. THIN.
- **[ISM, 5 Jan](details/t02.md)** · On headline beats with prices below forecast, gold fell 20/24 from 10:00− to 10:30 NY vs 60/113 all and 36/52 headline beats. Only 11/24 vs 57/115 all by the next 13:30. THIN, spot then futures since May 2017.
- **31 Dec → 4 Jan, China PMI** · The official surprise matched the same month’s private sign 69/136 times versus 70/136 for always guessing a beat. The 5/7 year-end matches tied always guessing a miss. THIN, unverified survey cutoffs.
- **[Euro flash, 6 Jan](details/t03_notes.md)** · Headline beat, core miss. Schatz, Bund and Euribor rose as EUR/USD fell in 1/3 first hours vs 8/39 but 3/3 by local closes vs 11/38. All three had later US news. THIN.

**30 December 2026 – 29 January 2027 inclusive, Singapore.** Public prices through each market’s 29 December close where available. The requested Spanish release check is separate. Forecasts can differ across calendars. Each daily or intraday comparison uses its own observable dates. THIN marks small samples. Chance figures are descriptive calculations with the stated base, sensitive to selection and clustering.

[Coverage by request and sources wanted](completeness.md) · [Digest](codex_research.json) · [Candidate rules](confirm_candidates.md) · [Clocks, data and replication](code/README.md)

## 1. China PMI | The apparent year-end link disappears against the simple guess

**NBS got the same month’s private surprise right 69/136 times. Always guessing a beat got 70/136.** At ≥1 prior standard deviation the score was 17/28 versus 15/28. Across the seven December-to-January pairs it was 5/7, also the score for always guessing a miss. **THIN** · December 2018–24. With each series beating twice, random pairing would match at least five times in 11 of 21 arrangements.

- [29 Dec calendar](details/t01_future.csv) · TradingView at 18:00 UTC shows **31 Dec 09:30 SGT NBS 49.5** (prior 49.4) and **4 Jan 09:45 RatingDog 51.1**. FXStreet agrees on 49.5. Earlier Forex Factory and Myfxbook snapshots showed 49.3 and 49.4. An unchanged print could land on either side. Survey medians unverified.
- [Jan 2010–Nov 2026](details/t01.md) · ForexFactoryScraper has all 203 monthly pairs. Private forecasts start Oct 2012. Exclude private-first releases and ties. New orders above vs below 50 gave 42/75 vs 17/40 sign matches (60/116 covered). Export orders gave 13/28 vs 41/75 (55/105). These are component levels with incomplete history.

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
- **Prior state** · Leveraged funds were net short EUR before 7/7 splits vs 106/160, a 5.2% random draw. EUR/USD still rose in just 3/7 first hours vs 54/106 on all short setups and 74/160 overall. [State splits and all windows](details/t03_tables.md) · [Five nearest using the 29 Dec ECB fix](details/t03_nearest.csv) · [Gaps and sources wanted](details/t03_notes.md#sources-wanted).

![EUR/USD pips after all seven split euro inflation releases, first half-hour, first hour and New York close](charts/t03.png)

## 4. Jobs • the size of the headline miss or beat matters

**Fri 8 Jan, 21:30 Singapore.** When pay and unemployment both contradicted the payroll surprise, the US two-year future followed them in 25/39 first hours. It went against payrolls on 75/231 comparable releases. The split at the existing 50k threshold is stark, with 12/13 below and 13/26 at or above it. USDJPY followed payrolls in 25/39 first hours vs 171/237 overall.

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
