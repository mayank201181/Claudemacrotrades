# What hurt when the front rallied

**The two dollar-plus widenings both came after a profitable close.** The December 2000 path had already lost 182.9¢ gross before the January expiry. The January 2022 path had lost only 0.8¢ gross the day before February expired. One was sustained winter scarcity. The other concentrated 180.7¢ of damage into one expiry session.

## Read the path before the story

Each row starts at the **next** settlement after the signal. Columns show maximum gross widening on closes 1–19, then day-20 gross narrowing, estimated round trip and net narrowing in ¢/MMBtu. The dates below identify signals, including two in the same January 2014 episode. [All 49 paths](paths.csv) include both legs and each change of delivery. [Risk ranks](risk.csv) include day 20 separately.

| Rank | Signal | Peak loss date | Day | Widened | Gross | Cost | Net |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | 2000-12-12 | 2000-12-29 | 11 | 243.2 | −49.4 | 7.2 | −56.6 |
| 2 | 2022-01-13 | 2022-02-02 | 12 | 225.0 | −175.9 | 7.2 | −183.1 |
| 3 | 2014-01-30 | 2014-02-19 | 12 | 85.4 | +21.5 | 7.2 | +14.3 |
| 4 | 2014-01-27 | 2014-02-19 | 15 | 79.1 | +24.4 | 7.2 | +17.2 |
| 5 | 2022-11-01 | 2022-11-23 | 15 | 61.3 | +45.5 | 7.2 | +38.3 |
| 6 | 2025-12-11 | 2025-12-30 | 11 | 58.1 | −40.0 | 7.2 | −47.2 |
| 7 | 2003-02-26 | 2003-02-28 | 1 | 54.0 | +213.1 | 3.6 | +209.5 |
| 8 | 2026-09-08 | 2026-09-24 | 11 | 43.1 | −37.2 | 7.2 | −44.4 |
| 9 | 2021-10-01 | 2021-10-05 | 1 | 39.2 | +27.0 | 7.2 | +19.8 |
| 10 | 2019-10-21 | 2019-11-05 | 10 | 38.7 | −14.6 | 7.2 | −21.8 |

The gross drawdowns are settlement marks. Add the charge at the relevant close from [paths.csv](paths.csv) for liquidation at that point. Daily observations miss intraday extremes. For the ten cases the table covers nine distinct episodes.

## What was public and what came later

- [Weather and inventories](tail_inputs.csv) give the seven days ending at entry and peak. HDD and CDD below are deviations from the median of the same weeks one to five years earlier, using a single gas-weighted US city series. They describe realized weather in hindsight. The separate NOAA column uses a different weighting. Vintage revisions compare the **same six future dates** on successive eligible bulletins and are maxima over the drawdown. None enters the trigger.
- [Storage announcements](releases.csv) show every new EIA print after entry through exit. The changes and surprises below use Bcf. A negative surprise means tighter than the archived calendar forecast. A seasonal gap uses the study's rolling five-year median. An agency's published five-year **mean** can differ in size and sign. Use the contemporaneous poll only when the vintage is credible.
- The [weekly index](report_index.csv) links the EIA archive around each window. Its “by peak” flag compares publication dates only. Commentary issued later on the same date may postdate settlement. The [other sources](case_sources.csv) give further contemporaneous checks and retrospective investigations. An unconfirmed freeze-off means the evidence does not identify one in that window.

### 1 · 12 December 2000

- A 27.2¢ first-day gain reversed. At the peak the rolling front contributed −293.0¢ and the back +49.8¢. The January contract expired on 27 December, with 198.3¢ of widening already recorded. On fixed January–June the 26 December close was −182.9¢ gross, 3.6¢ cost and −186.5¢ net.
- Both weeks were very cold, +68 and +64 HDD. [EIA on 11 December](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2000/12_11/pdf/ngweek.pdf) put working gas 14% below its five-year average. The [26 December report](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2000/12_26/pdf/ngweek.pdf) put the deficit at 19.1%. AGA reported successive 158 Bcf draws, then [175 Bcf by 28 December](https://naturalgasintel.com/news/storage-levels-continue-down-precarious-path/). A later [209 Bcf print](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2001/01_08/pdf/ngweek.pdf) covered the peak week.
- [Regional traders on 27 December](https://naturalgasintel.com/news/most-points-soften-in-muted-post-holiday-trading/) reported isolated Midwestern incidents and little impact in the Texas areas surveyed. The evidence supports cold demand on thin stocks. It does not require a national production collapse. [Separate AGA and EIA bases](december.md#before-the-eia-weekly-series) matter here.

### 2 · 13 January 2022

- On 26 January the fixed February–July pair exited at −0.8¢ gross, 3.6¢ cost and −4.4¢ net. The rolling rule kept February for its final settlement on the 27th. Its cumulative loss went from 0.8¢ to 181.5¢ that day. The switch came on the **28th**. This is a real same-contract move. [Reuters on the 27th](https://www.reuters.com/article/markets/oil/us-natgas-soars-47-on-scant-volume-as-contract-expires-idUSL1N2U71LX/) reported thin trading and suspected short covering. That attribution remains uncertain.
- HDD anomalies went from +19 to +60. The largest usable revision was +6 HDD on 17 January. The first two draws after entry were 206 and 219, respectively 16 and 14 above the calendar polls. Stocks went from 38 above the seasonal median to 58 below. The next 268 draw came **after** the worst mark.
- [EIA on 27 January](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2022/01_27/) described Permian freeze-offs. Its [3 February report](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2022/02_03/) discussed anticipated disruption ahead of the freeze. The [10 February report](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2022/02_10/) documented further freeze-offs and a 3.4 Bcf/d fall in US dry production. The later measured loss was unavailable at the January expiry.

### 3 and 4 · 30 and 27 January 2014

- **30 January** entered on the 31st with 2,193 in storage, 390.5 below the seasonal median. Realized HDD went from +60 to +33 versus history. A 262 draw was 8 smaller than expected, then 237 was 3 larger. By the peak, stocks were 1,686, a 598 deficit. The [20 February EIA review](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2014/02_20/) cited expected cold, thin storage and a local pipeline restriction.
- **27 January** entered on the 28th with stocks at 2,423, a 346 deficit. HDD went from +60 to +33. A 230 draw reported on the 30th was 5 larger than the poll. February expired on the 29th, leaving no pre-expiry fixed holding day. The subsequent rolling March–August exposure shared the same 19 February peak as the later signal.
- [EIA on 30 January](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2014/01_30/) documented freeze-offs and stronger imports. [Bentek on 6 February](https://financialpost.com/energy/freezing-temperatures-hit-u-s-natural-gas-output/) estimated 2.2 Bcf/d lost relative to normal. That point estimate differs from the [0.5% weekly production decline](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2014/02_13/). Both paths ended positive. Counting them as independent cold shocks exaggerates the evidence.

### 5 · 1 November 2022

- The weekly heating anomaly swung from −26 to +54 HDD. A +5 HDD revision was visible on 6 November. The [17 November EIA issue](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2022/11_17/) still reported weekly output growth. [NGI on the 18th](https://www.naturalgasintel.com/news/weekly-natural-gas-prices-futures-forge-ahead-amid-first-big-blast-of-winter/) then reported eastern freeze-offs and output down over 1 Bcf/d from the prior week. The timing matters.
- Stocks first recovered from 234.5 below the study median to 24.5 below it. The 23 November withdrawal of 80 was 6 smaller than expected, leaving a 77 deficit. The [1 December issue](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2022/12_01/) reported a sharp retreat in residential and commercial consumption as the Midwest and East warmed. A 61.3¢ widening turned into 38.3¢ net narrowing. This was the last of nine overlapping signals in episode 22.

### 6 · 11 December 2025

- Cold was already present, +63 HDD at entry and +20 by the peak. The largest next-six-day revision was +6 HDD on 14 December. The 167 and 166 draws were 9 and 3 smaller than calendar estimates. Stocks went from 146.5 above to 25.5 below the study median.
- [Pipeline restrictions on 12 December](https://naturalgasintel.com/news/ofos-spread-as-arctic-air-tests-natural-gas-pipeline-flexibility/) included precautions against freeze-offs. [Reuters on the 29 December move](https://www.brecorder.com/news/40399755) reported colder forecasts, high LNG flows and record month-to-date production. Those accounts do not establish a national freeze-off shock. The severe [late-January storm and resulting record withdrawal](https://www.eia.gov/todayinenergy/detail.php?id=67124) came **after** the 13 January exit.

### 7 · 26 February 2003

- The worst day was the first. HDD anomalies were +82 and +70. On entry [EIA reported](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2003/02_27/) a 154 draw leaving just 1,014, **33.4% below** its then five-year average. No new release intervened before the peak. The [following week's](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2003/03_06/) 176 withdrawal left 838. There is no verified calendar poll here.
- [FERC staff's July 2003 investigation](https://www.ferc.gov/sites/default/files/2020-05/The-Price-Spike-Report-07-23-03.pdf) identified producing-region well freeze-offs, particularly in the Midcontinent, and reduced pipeline and storage flexibility. This retrospective account concerns the late-February spike. It cannot isolate what was new on 28 February. The 54¢ first-day loss preceded the largest full-period gain, +209.5¢ net.

### 8 · 8 September 2026

- CDD anomalies collapsed from +34 to −13, while HDD went from zero anomaly to +7. The largest cold revision was +6 HDD on 18 September. [EIA on 24 September](https://www.eia.gov/naturalgas/weekly/supplement/archive/2026/09/24/content/bullets_prices_1.html) reported a 7°F temperature drop, lower power burn, demand down 2.4 Bcf/d and virtually flat supply. Canadian imports offset a 0.4 Bcf/d dry production decline. No documented freeze-off shock.
- Injections of 40, 44 and 53 reduced the surplus over the rolling median from 82.5 to 35.5. The last build was 3 **above** consensus but [23 below the five-year weekly mean](https://www.eia.gov/naturalgas/weekly/supplement/archive/2026/09/24/content/bullets_storage_1.html). The spread widened with the front recovering against March. A winter shortage story fits poorly.

### 9 · 1 October 2021

- A day-one loss with a −12 to −10 HDD anomaly, flat forecast revision and no new EIA report. Stocks were 317 below the study median. [S&P on 4 October](https://www.spglobal.com/energy/en/news-research/latest-news/natural-gas/100421-henry-hub-gas-futures-prices-flirt-with-6-level-amid-sustained-supply-crunch) described tight supply and low inventories. [Reuters on the 5th](https://www.foxbusiness.com/economy/u-s-natgas-futures-on-track-for-12-year-high-as-global-prices-soar) reported European gas surging and strong LNG export demand.
- The [7 October update](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2021/10_07/) recorded a 118 injection against 104 expected and mild Midwest weather. Its freeze-off discussion concerns **February**. [Subsequent EIA reporting](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2021/10_21/) identified residual Hurricane Ida damage. No support here for a fresh freeze as the cause.

### 10 · 21 October 2019

- HDD went from +13 to +37 over normal with a +4 revision on 30 October. [EIA on 31 October](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2019/10_31/) linked Rockies cold to production declines. It did not isolate frozen wells. [US dry production was flat](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2019/11_07/) in the subsequent week.
- The gap to the seasonal median shrank from −95 to −47.5. The final pre-peak build was 89. **Discard the size of the apparent 42 Bcf surprise** in [the automatic ledger](releases.csv). The archived Forex Factory poll says 47. EIA's contemporary Desk median was 87, range 75–94, and the [Investing calendar](https://raw.githubusercontent.com/yiyousiow000814/XAUUSD-Calendar-Agent/ae0ec72cdc79430b0e806a719496c33c7fded4a3/data/Economic_Calendar/2019/2019_calendar.csv) says 86. A small upside surprise is credible. Neither poll enters scoring.

## Five further cases among the ten worst at day 20

The first table already includes terminal ranks 1, 2, 3, 4 and 7. Each remaining date below cost 7.2¢. Numbers in the second column are gross, cost and net in cents. Short descriptions use the same [weather](tail_inputs.csv) and [inventory](releases.csv) measurements.

| Signal, terminal rank | Gross / cost / net | Physical record |
|---|---|---|
| 2019-10-01 · 5 | −34.0 / 7.2 / −41.2 | Same episode as 21 October. HDD moved from −16 to +3 and CDD from +29 to zero anomaly. Stocks rose from 3,205 to 3,606. Four builds met or exceeded the calendar poll. The [31 October Rockies account](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2019/10_31/) came after exit. A specific well loss by 29 October is unverified. |
| 2013-12-16 · 6 | −18.2 / 7.2 / −25.4 | HDD +59 to −42 masks the sharp early-January cold between endpoints. Stocks fell from 3,533 to 2,817 by the peak. [EIA on 9 January](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2014/01_09/) confirmed widespread freeze-offs including Fayetteville and Pennsylvania. The [record 287 draw](https://www.eia.gov/todayinenergy/detail.php?id=14651) printed on exit. |
| 2013-12-06 · 8 | −11.1 / 7.2 / −18.3 | Same episode. HDD +1 to −62. The [19 December issue](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2013/12_19/) identified well freeze-offs, a 3.3% weekly drop in dry production and a 285 withdrawal versus 260 expected. Stocks fell from 3,614 to 3,248 by the peak. |
| 2017-11-30 · 9 | −10.6 / 7.2 / −17.8 | HDD −45 to +107 and a +10 revision on 26 December. Stocks fell from 3,693 to 3,332. The 112 draw on 28 December was 3 smaller than forecast. [EIA on 4 January](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2018/01_04/) confirmed freeze-offs after exit. Most of the loss came on day 20. |
| 2014-10-06 · 10 | −10.2 / 7.2 / −17.4 | HDD −6 to −1. The largest cold revision was +6 on 26 October. Stocks rose from 3,100 to 3,480, still 303.5 below the seasonal median. [Cold forecasts](https://www.eia.gov/naturalgas/weekly/archivenew_ngwu/2014/10_30/) preceded a late loss. The [first reported freezes in this account](https://naturalgasintel.com/news/easing-cold-temps-undercutting-natural-gas-forward-basis/) were after 4 November. |

**Implication for interpretation.** The front leg caused most of the damage in both dollar moves. The 2000 back leg offset 49.8¢ of a 293.0¢ front loss. In 2022 it offset 97.1¢ of a 322.1¢ front loss. Neither a storage surplus at entry nor a few profitable days ruled out severe widening. These selected histories cannot estimate the conditional probability of a freeze or establish why a particular settlement moved.
