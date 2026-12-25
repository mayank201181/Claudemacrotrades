# 01 · Year-end trend states and calendar checks

[Scan](../stands_out.md) · [Both trend states](t01_trend.csv) · [All dated windows](t01_events.csv) · [C12 splits and nearest years](t01_states.md) · [Market sources](market_sources.csv) · [Context sources](t01_sources.csv)

## Friday snapshot

**From the last observed mark before 22 Dec to the last on or before 30 Dec (Dec) and to the first January mark of the following year (Jan). Both use the same entry.** December years 2000–25, with USDCNH starting in 2011. All available trading dates are specific to each instrument. January may include 1 Jan for Nifty. Use the 200-observation simple average including the starting mark. All historical entries sit strictly on one side of the average. A hit means any positive change in the quoted pair, index, future or yield. Prices use simple returns in %, yields use differences in bp. Zero changes count in n and appear in the [flat column](t01_trend.csv).

The levels and averages below are quoted directly, with yields in %. The five- and 21-mark moves end at the stated valuation. With one new close, the 200-day mean equals that close exactly when the close equals the average of the previous 199 marks. These are mechanical boundaries for 21 Dec, rounded for display. Recompute with the actual entry. A new Japan curve observation is still due for Friday.

| Market | 2026 mark | Level | 200d mean | Next crossover | State | 5 marks | 21 marks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| USDSGD | 18 Dec | 1.30200 | 1.28208 | 1.28210 | Above | +0.46 | +0.78 |
| USDCAD | 18 Dec | 1.44260 | 1.39975 | 1.39991 | Above | +0.33 | +0.60 |
| USDIDR | 18 Dec | 18355.00 | 17787.63 | 17792.10 | Above | −0.20 | +0.51 |
| USDINR | 18 Dec | 92.29500 | 94.63504 | 94.65039 | Below | −0.04 | −1.26 |
| USDTWD | 18 Dec | 33.10300 | 32.04975 | 32.05110 | Above | +0.18 | +0.46 |
| USDCNH | 18 Dec | 6.71082 | 6.75431 | 6.75363 | Below | +0.40 | +0.28 |
| AUDJPY | 18 Dec | 104.56920 | 111.36811 | 111.36257 | Below | −0.70 | −1.66 |
| EURUSD | 18 Dec | 1.06689 | 1.14153 | 1.14149 | Below | −1.09 | −2.72 |
| US 10y | 18 Dec | 4.980 | 4.679 | 4.682 | Above | +10.00 | −9.00 |
| US 2y | 18 Dec | 4.810 | 4.278 | 4.282 | Above | +7.00 | +1.00 |
| JGB 10y | 17 Dec | 2.701 | 2.693 | — | Above | +2.00 | −22.40 |
| Brent | 18 Dec | 90.02 | 96.17 | 96.19 | Below | +6.19 | −2.10 |
| Nifty 50 | 18 Dec | 25728.55 | 24012.68 | 24005.29 | Above | −0.75 | +1.98 |
| KOSPI | 18 Dec | 5150.48 | 6490.55 | 6491.79 | Below | +1.70 | +0.25 |

### Clocks and discontinuities

- USDCNH, USDCAD, EURUSD and AUDJPY target the New York 17:00 close. AUDJPY uses the product of both legs on their common dates. The early C12 archive uses the last available 16:xx New York minute. USDSGD uses the Fed H.10 noon reference through 2004, then the New York bar. The 2004/05 SGD window crosses the source change. Broker histories omit Christmas Day and New Year's Day placeholders.
- For the historical seasonals USDINR and USDTWD use Fed H.10 noon, and USDIDR uses the ECB cross of IDR and USD per EUR. Friday's three spot marks are from the hour to 17:00 New York. The latest moving averages and measured moves mix the clocks described in [market coverage](market_coverage.csv). References are indicative and can differ from a tradable forward or NDF.
- Treasury constant maturities use the US 2y as the common rate control. Other markets also use US 2y except Japan. Earlier closes use the preceding available US rate. [Japan MoF](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm) values the curve at 15:00 JST and releases it at 09:30 next business day. The 17 Dec mark is stale by 1 day. At historical entry the JGB 10y state uses the retrospective market valuation, with its domestic 2y control lagged to the latest publication. A release-only implementation could not observe that day's official 10y at entry.
- Brent uses nearby futures marks and can change delivery month between the endpoints. [Topic 5](t05_audit.md) examines the contract distinction at the latest close. Nifty and KOSPI use their respective unhedged local price indices, excluding dividend reinvestment.

## USDCNH paths

USDCNH closed at 6.71082 on 18 Dec. A single additional 17:00 NY close below **6.75363** would keep it below the mean. In all eight years starting below the mean, USDCNH fell by the last close on or before 30 Dec. Two declines were under 2 return bp. Each window included a quote above entry. The median adverse high was +0.164%, the largest +0.311%. No entry spreads, carry or barrier execution are observed.

**Friday differs from all 8 entries.** Every prior entry below the 200-day mean also sat below the 50-day mean and had fallen over 21 sessions. On 18 Dec, USDCNH was above its 50-day mean of 6.67491 and up 0.28% from 19 Nov. At the 21 Dec 17:00 NY close, the 50-day crossover is 6.674504 (mean of the last 49 marks) and the 21-session base is 6.67478 (20 Nov). Getting below both requires a fall of about 0.54% from Friday. That move would precede the seasonal entry. The eight cases cannot separate the effect of the longer trend from the shorter ones.

Vs 50d is the entry close relative to its 50-day mean in %. Prior 21 ends at entry. All remaining changes are % from the pre-22 Dec NY close. High and low use subsequent broker daily candles through the December exit inclusive. DXY compares its daily marks on the same endpoint dates, at a different fixing time. The January outcome uses the same December start. [Exact dates](t01_cnh.csv)

| Year | From | Vs 50d | Prior 21 | Dec exit | Dec | High | Low | DXY | Jan exit | Jan |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2011 | 21 Dec | −0.58 | −0.49 | 30 Dec | −0.071 | +0.228 | −0.402 | +0.187 | 02 Jan | −0.457 |
| 2012 | 21 Dec | −0.10 | −0.06 | 28 Dec | −0.003 | +0.169 | −0.016 | +0.075 | 02 Jan | −0.292 |
| 2013 | 20 Dec | −0.18 | −0.07 | 30 Dec | −0.206 | +0.125 | −0.216 | −0.720 | 02 Jan | −0.326 |
| 2017 | 21 Dec | −0.80 | −0.47 | 29 Dec | −0.809 | +0.159 | −0.863 | −1.244 | 02 Jan | −0.979 |
| 2020 | 21 Dec | −1.03 | −0.26 | 30 Dec | −0.462 | +0.198 | −0.517 | −0.455 | 04 Jan | −1.229 |
| 2021 | 21 Dec | −0.18 | −0.21 | 30 Dec | −0.015 | +0.085 | −0.165 | −0.539 | 03 Jan | −0.026 |
| 2023 | 21 Dec | −1.24 | −0.35 | 29 Dec | −0.228 | +0.311 | −0.757 | −0.501 | 02 Jan | +0.126 |
| 2025 | 19 Dec | −0.88 | −1.19 | 30 Dec | −0.586 | +0.047 | −0.748 | −0.365 | 02 Jan | −0.908 |

DXY fell in 6/8 of these December windows. Where DXY rose (n=2), the USDCNH declines measured 7.09 and 0.32 return bp. The USDCNH change was more negative than DXY in 4/8. This comparison does not estimate an FX hedge ratio. The 2014 offshore archive has two gaps in June and July, affecting that year's prior average. It was an above-mean entry. No CNY backfill.

## Cash index timing

With KOSPI below its 200-day average (n=10), a move from its last pre-22 Dec close to the last close by 26 Dec was negative in 5 years (median −0.029%). Extending to the final close by 30 Dec made that 9 years (−1.115%). The late sessions matter. [KASB, 27 Jul 2023, 2023-I-KQA006 §§1–5](https://raw.githubusercontent.com/ypspy/quality-updates/d5881c25788b0adaac3ded73b4627b7a061fb7f4/data/kasb-replies/40545/item.md) describes the former fiscal year-end dividend record-date practice and the 2023 reform allowing dates after declaration. A stock going ex-dividend can mechanically lower the price index. This endpoint check cannot attribute the decline to dividends or quantify the total return.

KOSPI below and Nifty above their respective 200-day means coincided in four years. Both start on the date shown, using local closes. Excess is Nifty less KOSPI, in percentage points, through each market's own last close by 30 Dec. The last column also aligns the exit to the last common trading date by 30 Dec. Local close times still differ. [All 26 years](t01_equity.csv)

| Year | Start | KR end | IN end | KOSPI % | Nifty % | Excess pp | Common pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2002 | 20 Dec | 30 Dec | 30 Dec | −11.54 | +1.17 | +12.71 | +12.71 |
| 2014 | 19 Dec | 30 Dec | 30 Dec | −0.75 | +0.28 | +1.03 | +1.03 |
| 2021 | 21 Dec | 30 Dec | 30 Dec | +0.09 | +2.58 | +2.49 | +2.49 |
| 2022 | 21 Dec | 29 Dec | 30 Dec | −3.97 | −0.52 | +3.46 | +3.93 |

Nifty beat in 4/4 with median excess +2.98 pp. Using the common date, the median was +3.21 pp. These are local currency price moves. The 2002 decline accounts for the largest spread.

## Holiday activity

For each year, divide median daily activity from the first mark **after** the last pre-22 Dec close through the final mark by 30 Dec by the median of the 20 sessions ending at that pre-close. Lighter means the ratio is below one. FX uses OANDA daily bar volume as a broker update proxy from 2005, avoiding the earlier sparse daily bars. The two AUDJPY legs use the cross's common dates. The equity series use Yahoo daily index volume where every required observation is positive. Reduced activity is consistent with thinner holiday trading. It does not measure dealer depth or predict a direction. [Yearly ratios](t01_activity.csv)

| Series | Range | n | Lighter | Median ratio |
| --- | ---: | ---: | ---: | ---: |
| USDSGD | 2005–2025 | 21 | 19/21 | 0.71× |
| USDCAD | 2005–2025 | 21 | 18/21 | 0.76× |
| USDCNH | 2011–2025 | 15 | 13/15 | 0.75× |
| AUDUSD | 2005–2025 | 21 | 19/21 | 0.64× |
| USDJPY | 2005–2025 | 21 | 19/21 | 0.69× |
| EURUSD | 2005–2025 | 21 | 19/21 | 0.68× |
| Nifty 50 | 2013–2025 | 12 | 11/12 | 0.77× |
| KOSPI | 2000–2025 | 25 | 17/25 | 0.91× |

Volume missing or nonpositive during at least one required session for KOSPI 2017 · NIFTY 2000, 2001, 2002, 2003, 2004, 2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2018. These omissions affect this activity check only.

## Flow evidence

[BIS Quarterly Review, 5 Mar 2019](https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress) describes year-end dollar prefunding against EUR and JPY and pressure on Treasury repo when dealers curb inventories. This gives a funding channel for EURUSD, AUDJPY and US yields without establishing a direction for the spot pairs or either tenor.

The public wire archive provides the following dated Reuters headline metadata. These are examples of flows or thin trading. RMB demand is evidence about the yuan market generally, without a direct measure of offshore settlement flow. For the USDINR seasonal, story unknown. [Full IDs](t01_stories.csv) · [Archive receipt](t01_sources.csv)

| Market | Date | Reported context | Article ID prefix |
| --- | ---: | ---: | ---: |
| USDIDR | 2021-12-24 | Holiday slowdown in Asian FX including IDR | 33674ac6f84348f8 |
| USDTWD | 2021-12-31 | Light year-end trading across Asian FX including TWD | 7ac0d62843fb9a78 |
| USDCNH | 2020-12-29 | Year-end RMB cash demand and softer broad dollar | 6bc8d3014cb0c46d |
| USDCNH | 2021-12-13 | RMB settlement demand in December | 0825f762bda52527 |
| JP10Y | 2020-12-30 | Light trading in longer JGBs during holidays | 2d68120a8b63de7e |
| Brent | 2019-12-24 | Thin oil trading on Christmas Eve | 06fc03efc1885ef4 |

## AUDJPY futures legs

Separate leveraged-fund net positions in the AUD and JPY futures, each against USD. As of 16 Dec 2026, published 18 Dec, AUD +20.4k and JPY −27.7k. The cross has no single TFF series. These splits on the individual legs are supplemental. They do not enter its distance. Medians in % for AUDJPY, from the last mark before 22 Dec through the last mark on or before 30 Dec and the first January mark.

| Contract | Prior position | n | Dec | Jan |
| --- | ---: | ---: | ---: | ---: |
| AUD | Long | 8 | +0.62 | +0.30 |
| AUD | Flat or short | 8 | +0.54 | +0.09 |
| JPY | Long | 3 | −0.48 | −0.22 |
| JPY | Flat or short | 13 | +0.61 | +0.15 |
