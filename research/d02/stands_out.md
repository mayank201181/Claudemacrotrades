# What stands out · 16 December 2026

- **[Korea](#1-korea)** — USDKRW fell in 13/18 comparable weeks. The five rises had a +4.55% median versus −1.36% for declines. Eleven cases came in 2008–09.
- **[AUD](#5-australian-dollar)** — Skip the seasonal long into jobs. AUD rose in 6/15 full Dec–Jan windows, 7/15 from mid-December. The hiking sample has just three episodes.
- **[US credit](#2-us-equities-and-credit)** — SPX lost another 5% within eight weeks after 5/9 first lows, yet finished higher in 7/9. The 15 Dec HY print is pending.
- **[Treasuries](#3-treasuries)** — Keep the hedge partial. The 10y rallied on 12/14 recent SPX drops of at least 1%, but only four rallies reached 5 bp.
- **[Indonesia](#8-indonesia)** — Scaling six hikes to a 30% January petrol rise gives +2.0 pp on February CPI y/y. Food and FX confound the estimate.
- **[INR](#7-indian-rupee)** — The latest four-week reserve decline was the largest in dollars in 30 episodes. Gold accounted for USD 11.40bn of 17.67bn, clouding the intervention read.
- **[China](#6-china)** — Three months after a spread low, CSI fell in 4/4 episodes since 2023 and USDCNH in 3/4. The spread is still 26.9 bp above its low.
- **[Gold](#4-gold)** — Gold made new highs within six months after 3/9 rapid drawdowns. February’s window has expired. The RBA kept sale proceeds in FX.

**15 Dec 2026 closes** · Retrieved 16 Dec Singapore morning, before Asian closes. FX at 17:00 New York unless specified. This descriptive scan includes overlapping days. Returns are medians unless labelled. A clear period has no qualifying days. Option structures are unpriced.

**[CFTC](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm)** · 8 Dec positions, released 11 Dec, stale by 7 days. Rank 1 is the lowest net futures position as a share of open interest in 52 reports. The [leveraged fund](https://www.cftc.gov/files/dea/history/fut_fin_txt_2026.zip) and [gold managed money](https://www.cftc.gov/files/dea/history/fut_disagg_txt_2026.zip) figures exclude OTC and options. [Calculations](code/positioning.py).

## 1. Korea

**Cap the risk on a one-week USDKRW fade.** At the 15 Dec Seoul daytime close, USDKRW rose 1.67% to 1,344.4 and KOSPI fell 2.36% to 5,010.04. KOSPI rose on 14 Dec. With zero preceding KOSPI declines, USDKRW averaged −0.18% over one week despite falling in 13/18 cases. Among six such spikes after 20 clear sessions, one +8.34% rise outweighed five declines.

| Prior down sessions | n | USDKRW 1w / 2w / 4w (%) | KOSPI 1w / 2w / 4w (%) | Both by 4w | Both at 4w |
|---|---:|---:|---:|---:|---:|
| All | 39 | −1.01 / −0.44 / −2.37 | +3.24 / +2.66 / +5.47 | 25/39 | 17/39 |
| **0 · 15 Dec** | **18** | **−0.98 / −0.13 / −0.68** | **+3.83 / +2.31 / +4.36** | **11/18** | **6/18** |
| 1–4 | 17 | −0.34 / −1.53 / −2.37 | +3.22 / +3.20 / +4.42 | 11/17 | 8/17 |
| ≥5 | 4 | −1.92 / −0.10 / −6.03 | +3.50 / +2.42 / +18.03 | 3/4 | 3/4 |
| First after 20 clear sessions | 14 | −1.53 / −0.90 / −0.79 | +3.95 / +1.39 / +4.94 | 9/14 | 5/14 |

USDKRW ≥+1.5% and KOSPI ≤−2% coincided 40 times since 2008, including 15 Dec. Of 39 prior days, 25 came in 2008–09. Over 20 KOSPI sessions, 29/39 FX and 31/39 equity moves fully retraced. Both reached their pre-spike levels on the same close in **25/39**, versus **17/39** at week four. Horizons use 5/10/20 sessions.

If KOSPI stabilises, watch the 1,344.4/1,322.3 USDKRW put spread to the prior close (22.1 won gross width). Drop the idea if USDKRW closes above 1,344.4 with KOSPI below 5,010.04.

![Joint reversals by each session and on that session, all prior spikes versus zero preceding KOSPI declines](charts/01_korea.png)

ETFMD [FX to 11 Dec](https://raw.githubusercontent.com/ETFMD/d-capitalism/b5b09fed262f6b356a1e6be73d07dbfb5877f1cb/data/etfbt/r/F_USDKRW.json) and [KOSPI to 15 Dec](https://raw.githubusercontent.com/ETFMD/d-capitalism/b5b09fed262f6b356a1e6be73d07dbfb5877f1cb/data/crash/kospi.json) · White Cat [14 Dec](https://raw.githubusercontent.com/Raphathewhitecat/Market-Dashboard-White-Cat-/5073578c2b8b78dfa1ffdff83098e9f6b81c556d/data/latest.json) and [15 Dec](https://raw.githubusercontent.com/Raphathewhitecat/Market-Dashboard-White-Cat-/38c43296e596528c8b84c6dee751b034c380e03e/data/latest.json) Seoul closes · [Series definitions](https://github.com/thekimk/DIVE-Research/blob/6e065afbb7055c14e9462cb1816df462795089c4/Brand/EUNJI_JO/KAU_Prediction/data/codebook.md) · [Calculations](code/t01_korea.py).

## 2. US equities and credit

**Keep SPX put spreads pending confirmation.** SPX closed at 6,893.46 below the prior low of 6,910.39. VIX closed at 25.40 and the 2y fell 16 bp in five sessions. HY needs **≥373 bp** on 15 Dec versus 323 on 13 Nov. The 14 Dec spread of 385 bp (+65 bp, stale by 1 day) was tighter than every match (minimum 458 bp).

| US 2y over 5 days | n | SPX 1w | 4w | 8w | HY 4w level / change, bp | ≥5% lower within 8w |
|---|---:|---:|---:|---:|---:|---:|
| All days | 39 | −0.20% | +1.26% | +0.92% | 807 / +23 | 17/39 |
| Fell · growth | 36 | −0.36% | +0.86% | +0.91% | 808 / +26.5 | 16/36 |
| Rose · rates | 2 | +2.87% | −0.60% | +1.60% | 664.5 / +24.5 | 1/2 |
| Flat | 1 | +2.58% | +6.27% | −0.31% | 807 / +18 | 0/1 |
| First after 40 clear sessions | 9 | −0.64% | −0.20% | +3.10% | 800 / +30 | 5/9 |

Since 1997 the screen requires SPX below all prior 126 closes, HY +50 bp or more over 21 SPX sessions and VIX 22–30 inclusive. Horizons use 5/20/40 sessions. The median trough after a first low was **−5.24%**. Ten of 17 undercuts came in 2002. Using the prior session’s HY change instead gives 16/37 past undercuts and provisionally includes 15 Dec.

VIX ranks at the 81st percentile (7,536 closes) against HY at the 37th (7,533). Funds held their smallest net SPX short in a year (−9.69% of OI), leaving room to rebuild hedges. Reduce cover above 6,910.39 with tighter credit.

![S&P 500 first lows, worst close and week-eight return by episode](charts/02_credit.png)

[SPX](https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?period1=820454400&period2=1797379200&interval=1d) · [VIX](https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX?period1=820454400&period2=1797379200&interval=1d) · [Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv) through 15 Dec · ICE BofA BAMLH0A0HYM2 by observation date via FRED archives [through 11 Dec](https://github.com/VolumeQuant/voo-signal/blob/33b538740ca46485e5eac1b555f8489d2cecf204/hy_history.csv) and [14 Dec update](https://github.com/raylia529/market-indicators-dashboard/blob/3e7dde0dc0868a5e038cdeb25695b6225897b4fc/data/hy_oas.csv) · [Calculations](code/t02_credit.py).

## 3. Treasuries

**The median 10y rally on recent equity sell-offs was only 2.5 bp.** The 60-session correlation of SPX returns with sign-flipped 10y yield changes hit a 2026 low of **−0.30**. That puts it at the 48.8th percentile since 1998 (n=7,229 windows), but the 9.5th since the [BIS-documented turn to positive correlation](https://www.bis.org/publications/correlation-equity-and-bond-returns) in mid-2021 (from July, n=1,360, median +0.06). Funds were net short 41.45% of 10y OI, rank 5/52. Basis hedges may explain part of that short.

| S&P losses ≥1% | 10y yield fell | Fell ≥5 bp | Median Δ10y |
|---|---:|---:|---:|
| Jul 2021 – 17 Sep 2026 | 72/169 | 51/169 | +1 bp |
| **Last 60 sessions** | **12/14** | **4/14** | **−2.5 bp** |
| Hot CPI day, 2022–26 | 2/6 | 1/6 | +7 bp |
| Later that week through Friday | 5/9 | 3/9 | −1 bp |
| Rising CPI ≥3% y/y, print through Friday, 1998–2026 | 12/26 | 6/26 | +0.5 bp |

On 15 Dec SPX lost 1.30% and the 10y fell 2 bp to 4.84% despite core PPI of +0.4% m/m vs +0.2% expected. Headline PPI and both 10 Dec CPI measures met forecasts.

Headline or core CPI m/m beat forecasts in 24/58 paired releases. Across 12 qualifying weeks, yields fell with stocks on **two release dates** (11 May 2022 and 14 Oct 2026) and **five later sessions** (13 Jan and 11 Feb 2022, 17 Mar 2023, 12 Apr 2024 and 16 Oct 2026). The longer comparison includes 55/346 prints. Repeated equity losses with rising yields would change the hedge view.

![60-day stock–bond correlation since 1998 and 10y moves on the latest 14 equity sell-offs](charts/03_stockbond.png)

[SPX](https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?period1=820454400&period2=1797379200&interval=1d) and [Treasury ~15:30 ET curve](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve&field_tdr_date_value=2026), common dates through 15 Dec · [BIS CPI](https://data.bis.org/static/bulk/WS_LONG_CPI_csv_col.zip) · [BLS and Forex Factory archives](code/t03_stockbond.py) · [15 Dec pre-print forecasts](https://raw.githubusercontent.com/QuarkFX/forex-economic-calendar/7b3332904f8b13250bacd0080c7b42a222f25690/output/forexfactory_21days.json) and [reported prints](https://raw.githubusercontent.com/oscarjwilliams1/econ-calendar/5f5a0d3d6b0e405c9e12f433aa37ba22b5ad318f/data/events.json). Forecasts vary by vendor.

## 4. Gold

**February’s drawdown is already outside the six-month window.** The 2 Feb breach led to +12.7% at one month and −14.6% at six. The [17:00 NY futures proxy](https://query1.finance.yahoo.com/v8/finance/chart/GC%3DF?period1=1735689600&period2=1797379200&interval=1h) closed at USD 3,724.90/oz, **31.6% below** 5,447.80 on 28 Jan. [Spot at 16:55 NY](https://raw.githubusercontent.com/actg338/XAU/41cc15719568159c9970802bb5e06339101d7f19/data/xauusd.json) also stood 31.6% below its 28 Jan NY high (3,705.05 vs 5,418.505). The futures series includes contract rolls.

| USD gold, n=9 | 1m | 3m | 6m |
|---|---:|---:|---:|
| Median | 0.0% | +1.2% | −1.5% |
| Mean | −1.2% | +4.6% | +2.7% |
| Higher | 4/9 | 6/9 | 3/9 |

Since 1975 count the first London PM drop ≥10% within three calendar months of a record. Reset at new highs and use the last fix by each anniversary. Four cases fall in 1975–80. October 1979’s +41.9% skews the six-month mean. The [London PM archive](https://raw.githubusercontent.com/vaibhavgit9210/mygoldfund/c5c39f56a06daba5f96de02c5347823e697751bb/history/gold_usd.csv) runs from 1968 to 25 Sep 2026 (stale by 81 days), covering all nine outcomes. Subsequent NY spot stayed below the record.

**AUDUSD vs spot** · 60-session return correlation +0.40, 39th percentile over 5,311 windows since 2006 (median +0.46). COMEX managed money was net long 28.04% of OI, rank 33/52. [The RBA on 15 Dec](https://www.rba.gov.au/speeches/2026/sp-ag-2026-12-15.html) said it sold roughly 36t before mid-November volatility. December delivery creates no direct AUD demand while proceeds stay in FX.

![Gold returns by episode and new highs within six months](charts/04_gold.png)

[OANDA NY through 10 Dec](https://github.com/bunqii/OANDA_XAUUSD_Gold/tree/2dd0de91a82e3e95030a96551ce24690555be0c5/D) · [11 and 14 Dec closes](https://raw.githubusercontent.com/ckamonkoson-cloud/Global_Market_Technical_Dashboard/8864f738173e27ce7729127d64fc8f534a66c3a7/site/data/assets/XAUUSD.json) · [AUD history](#5-australian-dollar) · [Calculations](code/t04_gold.py).

## 5. Australian dollar

**I could not reproduce the [11/15 seasonal claim](../../astra_tasks/D02_daily_2026-12-16.md).** AUD rose in 6/15 November-end to January-end windows in both NY and Sydney (December starts 2011–25, NY median −0.49%). From the last NY close on or before 15 Dec through January end, AUD gained in 7/15, median −1.34%.

At **0.64379**, AUDUSD is 2.22% below the 4 Dec break at 0.65842. The RBA held at 4.85% in December but raised 50 bp over three months. Two of three completed hiking cases came in 2000.

| RBA target over prior 3m | Completed n | AUD 4w | 8w | 13w | Up at 8w |
|---|---:|---:|---:|---:|---:|
| First after 13 clear weeks | 23 | −0.87% | −1.19% | −1.42% | 11/23 |
| Hiking | 3 | −1.72% | −4.73% | −3.09% | 0/3 |
| Holding | 12 | +0.63% | +0.59% | −0.26% | 7/12 |
| Cutting | 8 | −2.63% | −1.04% | −2.31% | 4/8 |
| First of each run¹ | 165 | +0.04% | −0.07% | +0.52% | 82/165 |

Since 1990 count closes below the prior 52 weeks after 13 clear weeks. Measure returns at 20/40/65 sessions. ¹Counting each consecutive run allows overlapping windows.

**[November labour](https://github.com/mayank201181/Claudemacrotrades/blob/9c492b1e96c2f39b1d5a4889dfda5ce6fdcb38d5/countries/calendar.csv) · Thu 17 Dec, 08:30 SGT.** The [15 Dec Forex Factory calendar](https://github.com/donchelladurai/trend-clock/blob/9cc228063dc4a9ee04018b3997379a49fd99ccbd/data/ff_week.json) shows +23k jobs after −43.5k and unemployment flat at 4.9%. Funds were lightly long (+1.69% of OI, rank 1/52). A beat and a close above the pre-break 0.66048 would turn me bullish.

![AUDUSD eight weeks after first lows by policy regime and calendar returns into January](charts/05_australia.png)

[RBA 16:00 Sydney](https://www.rba.gov.au/statistics/historical-data.html#exchange-rates) for 1990–2005 starts · [OANDA 17:00 NY](https://github.com/bunqii/OANDA_AUDUSD_AUDUSD/tree/50b59a4eecaa348956205c1c7ed8bf7b64bcf6ba/D) from 2006 through 10 Dec 2026 · [Yahoo hourly](https://query1.finance.yahoo.com/v8/finance/chart/AUDUSD%3DX?period1=1793577600&period2=1797379200&interval=1h) to 15 Dec. One fixing time per return · [RBA decisions](https://www.rba.gov.au/statistics/cash-rate/) · [Calculations](code/t05_australia.py).

## 6. China

**Watch CSI downside on a fresh spread low.** The 10y CGB hit a sample low of 1.501% against 4.84% for Treasuries. The **−333.9 bp** gap is in the bottom 0.82% since 2006 (40/4,894 joint closes at or below it), 26.9 bp above the 30 Sep trough of −360.8 bp. USDCNH closed at 6.70426. The four recent breaks give little support for buying USD against CNH.

| First record low | Spread, bp | USDCNH 1m | 3m | CSI 300 1m | 3m |
|---|---:|---:|---:|---:|---:|
| 05 Jan 2006¹ | −136.3 | — | — | +7.73% | +14.68% |
| 18 Oct 2023 | −220.5 | −2.24% | −1.53% | −0.95% | −9.30% |
| 11 Apr 2024 | −226.7 | −0.22% | +0.16% | +4.58% | −1.03% |
| 12 Dec 2024 | −250.3 | +0.97% | −0.50% | −7.60% | −2.51% |
| 09 Sep 2026 | −314.8 | −0.20% | −0.48% | −5.58% | −12.61% |
| **Later four, median** | | **−0.21%** | **−0.49%** | **−3.27%** | **−5.91%** |
| All 54 record days, median (n) | | −0.56% (31) | −0.47% (24) | +0.11% (53) | +1.67% (46) |

Each episode starts with a strict record after three record-free months. ¹The first had one prior observation and no CNH. Adding the 2006 cluster flips the three-month CSI median across all record days from −1.64% (n=24) to +1.67%. One record day lacked a CSI close. Endpoints use the first close on or after the anniversary. Starting at the next Shanghai close, after the US yield was known, cuts the four-episode median loss to **3.77%**.

![Ten-year China–US spread since 2006 and three-month CSI 300 and USDCNH returns after the four later breaks](charts/06_china.png)

[ChinaBond 2008–26](https://raw.githubusercontent.com/roll820724-crypto/bond-yield-curve/eef7d490997dcaeeec4104f2b3a163e845f6eca4/data_gov_ytm.json) and [2006–07 history](https://raw.githubusercontent.com/Alkaizar/cn-index-valuation/ab04884fae8093519204498e8c91f9380672921a/data/yield10y_history.json) agree within 0.77 bp on 4,676 dates · [US Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv) and [CSI 300 price index](https://raw.githubusercontent.com/angelky7/investment-lab/afacc53f471298a9a3deec3e1a4291189f1f5880/data/history/index_000300.json) to 15 Dec · [OANDA USDCNH archive](https://raw.githubusercontent.com/bunqii/OANDA_USDCNH_USDCNH/28ad0dd629c2f22ad2cfab57ee82a476e5e6a0ae/D/OANDA_USDCNH_USDCNH_D_2020-01-01_to_2029-12-31.parquet) to 10 Dec, then [Yahoo hourly](https://query1.finance.yahoo.com/v8/finance/chart/CNH%3DX?period1=1793577600&period2=1797379200&interval=1h) · [Calculations](code/t06_china.py).

## 7. Indian rupee

**Wait for a positive five-day USDINR move before fading rupee strength.** At 91.98 the pair was down 0.61% in five Fed sessions and **2.07% in 20** (−1.59% over 20 FX weekdays including Thanksgiving). Four weeks after the 3 Nov trigger at 94.74 it had fallen another 1.97%.

RBI reserves fell USD 17.67bn from 30 Oct to 27 Nov, the largest four-week dollar decline in 30 starts, second in percentage terms. Gold lost USD 11.40bn in value and foreign currency assets fell USD 6.07bn. These include valuation effects.

| Median (n) | Prior 20 days | 1w | 4w | 8w |
|---|---:|---:|---:|---:|
| USDINR · all qualifying days | −2.20% (491) | +0.08% (487) | +0.45% (474) | +1.10% (469) |
| RBI reserves · USD bn | +2.92 (488) | +0.84 (485) | +2.59 (474) | +5.39 (469) |
| USDINR · first after 40 clear sessions | −1.75% (30) | +0.35% (30) | +0.61% (30) | +0.89% (29) |
| RBI reserves · USD bn, first | +1.61 (30) | +1.02 (30) | +3.18 (30) | +8.40 (29) |

Since 2010 count declines ≥1.5% over 20 Fed sessions. Weeks use 5/20/40 sessions. USDINR rose by week eight in 20/29 completed starts versus 2,552/4,199 unconditional windows. Reserves use the Friday on or before each endpoint, released the next week. The latest stock was USD 698.59bn on 4 Dec (stale by 11 days). The 15 Dec comparison is pending.

![USDINR since the 3 November trigger against 29 prior starts, with four-week changes in RBI reserves and components](charts/07_india.png)

[Fed H.10](https://www.federalreserve.gov/releases/h10/hist/dat00_in.htm) noon NY to 11 Dec · [Yahoo INR=X](https://query1.finance.yahoo.com/v8/finance/chart/INR%3DX?period1=1794787200&period2=1797379200&interval=5m) last pre-noon marks on 14–15 Dec. The final 15 Dec bar before 17:00 was stamped 16:30 and also showed 91.98 · [RBI weekly supplements](https://github.com/imsovikde/rbi-regulatory-archive-1991-2026/tree/097d234b11ace8704f9ee755d4a322b90648a943/data/Press-Releases) to 11 Dec, table 2 · [498 reconciliations](code/t07_india.py).

## 8. Indonesia

**Keep any 10y short tactical if petrol rises.** After all four large hikes with quotes, 10y yields rose 15–91 bp by month one and dropped below pre-hike levels in 3/4 by month three. Persistent rupiah pressure would deter me from buying the sell-off. In 2013, the exception, USDIDR rose 11.58% in three months.

| Pump date | Pump rise % P / D | CPI y/y % prior → +1 / 3 / 6m | BI % prior → 0 to +6m | USDIDR % +1 / 3m | Δ yield bp +1 / 3m |
|---|---:|---:|---|---:|---:|
| 1 Mar 05 | 32.6 / 27.3 | 7.15 → 8.12 / 7.42 / 9.06 | — → —×4 / 8.5 / 8.75 / 10 | +2.30 / +3.44 | — |
| 1 Oct 05 | 87.5 / 104.8 | 9.06 → 18.38 / 17.03 / 15.40 | 10 → 11 / 12.25 / 12.75×5 | −1.76 / −4.47 | 1y −80 / −107 |
| 24 May 08 | 33.3 / 27.9 | 8.96 → 11.03 / 11.85 / 11.68 | 8 → 8.25 / 8.5 / 8.75 / 9 / 9.25 / 9.5×2 | −0.54 / −1.86 | +49 / −67 |
| 22 Jun 13 | 44.4 / 22.2 | 5.47 → 8.61 / 8.40 / 8.38 | 5.75 → 6 / 6.5 / 7 / 7.25×2 / 7.5×2 | +1.35 / +11.58 | +91 / +101 |
| 18 Nov 14 | 30.8 / 36.4 | 4.83 → 8.36 / 6.29 / 7.15 | 7.5 → 7.75×3 / 7.5×4 | +3.05 / +5.60 | +29 / −97 |
| 28 Mar 15¹ | — / 7.8 | 6.29 → 6.79 / 7.26 / 6.83 | 7.5 → 7.5×7 | −0.58 / +2.31 | +8 / +75 |
| 3 Sep 22 | 30.7 / 32.0 | 4.69 → 5.71 / 5.51 / 4.97 | 3.75 → 4.25 / 4.75 / 5.25 / 5.5 / 5.75×3 | +2.85 / +3.00 | +15 / −32 |

**January 2027 scenario** · Scale the CPI y/y change from the pre-hike month by 30% divided by the petrol rise. Across six hikes the median increases are **2.0 pp in February, 1.7 in April and 2.1 in July**. Averaging months 0–11 within each case gives **+1.63 pp** at the median (+0.02 to +2.47, n=5 excluding March 2005 because of October’s hike). The 2022 case was the low end.

[OECD Economic Outlook 120, Dec 2026](https://sdmx.oecd.org/public/rest/data/OECD.ECO.MAD,DSD_EO@DF_EO,1.6/IDN.CPI_YTYPCT.A?startPeriod=2027&endPeriod=2027&format=csvfilewithlabels) projects **3.03%** average inflation for 2027. I could not verify a public survey median. Adding the historical uplift to this forecast risks double counting. OECD’s fuel assumptions are unclear. Food, FX and later tariff cuts also influenced the historical changes.

![Six fuel hikes scaled to a January 30% rise and four one- and three-month INDOGB yield changes](charts/08_indonesia.png)

[Decree extracts](https://raw.githubusercontent.com/joechrisnaldy/data-stories/52dc5d43e93064de125fbe3d289f68aa78bffebb/msci-fear-chain/docs/fuel-manifest.csv) · [dated pump quotes](code/t08_indonesia.py) · P is petrol, Premium through 2014 and Pertalite in 2022. D is diesel. The September 2022 comparison assumes the April 2016 tariff still applied. ¹Only regional petrol quotes were verified in March 2015, so the diesel increase is shown separately. The 2008 pump hike followed the decree by one day.

[BPS via BI and DJPPR 10y archive](https://github.com/AsiaDecoded/Asia-vitals/tree/e34c24ad0820238bb2f5980ad75d33d451ca54e6/data/id) · [BIS FX](https://stats.bis.org/api/v1/data/WS_XRU/D.ID?format=csv) · Market moves run from the last pre-hike quote to the last on or before each anniversary. October 2005 uses [monthly 1y SUN](https://github.com/Syafri1/BSVAR-Monetary-Spillover-Indonesia/tree/de14bb41e8b1c55f21067ef0081215e7c6b2aed1) from September to November and January. [BI month-ends](https://stats.bis.org/api/v1/data/WS_CBPOL/M.ID?format=csv) start July 2005 (× repeated months), switching to 7-day repo in 2016. For November 2014 I used 7.75% from [BI, 29 Apr 2015](https://www.bis.org/speeches/20150521-strengthening-stability-accelerating-structural-reform-reinforce-economic-fundamentals). BIS reports 7.50%.

## Sources wanted

- **Korea and China** · Direct ECOS, KRX, ChinaBond and CFETS were outside the allowlist. Stooq requested verification. Yahoo daily CSI and CNH lacked history.
- **US** · 15 Dec HY OAS and pre-2022 survey forecasts. FRED and ALFRED requests across credit, rates, CPI, FX and gold returned 503. Cboe redirected outside the allowlist. CEPR/VoxEU and BLS pages were outside it.
- **Gold and Australia** · London PM fixes after 25 Sep, 17:00 NY spot gold, pre-2006 NY AUD and the original seasonal dates. LBMA and ABS were outside the allowlist. Yahoo spot gold returned 404. Dukascopy gold, AUD, CNH and INR requests returned 403 or 503.
- **India** · 17:00 NY USDINR, reserves after 4 Dec and valuation-adjusted flows. Direct RBI and FBIL releases were outside the allowlist.
- **Indonesia** · A 2027 survey median, 2005 daily INDOGB yields and a September 2022 pre-hike diesel quote. BI, BPS and ESDM were outside the allowlist. Stooq requested verification. Some OECD, RBA, NBER and EIA archives returned 403.

[Recompute the figures](code/run.py) · [Dependencies](code/requirements.txt) · [Digest](codex_research.json)
