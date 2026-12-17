# Every daily lookback

**244 searchable markets and baskets.** The search covers every length from 5 to 756 observations. Of 171,388 available volatility-adjusted windows, 168,076 have all five histories. The three lenses retain 2,545,345 path references, frequently to the same dates.

**Download a chart book by symbol** · [A–F](paths_A_F.html) · [G–N](paths_G_N.html) · [O–T](paths_O_T.html) · [U–Z](paths_U_Z.html)

Open a downloaded file in a modern browser. Select the instrument, type the exact number of sessions or drag the slider, then choose volatility, shape or time warping. The dark path ends at zero. Each coloured legend gives both dates and the end of the historical continuation. Select a row to isolate that comparison. The six-market view has a leg selector. Offline chart IDs take the form `#SPX/120/vol/0`.

Observation cutoff 14 Dec 2026, 23:53 UTC. All lengths use the [core rules](../method.md). For Bitcoin the search continues through three full calendar years of seven-day trading. Gaps exceeding 14 calendar days break a path. A latest observation more than 14 calendar days behind the market clock is not a current comparison. The ledger includes the instrument-specific latest date and missing histories.

[Snapshot matches](analogs_now.csv) · [Counts and ranges](analogs_spread.csv) · [Coverage](coverage.csv) · [All lengths](windows/) · [Sensitivity](sensitivity.csv) · [Chart index](chart_index.csv) · [Source receipts](sources.csv.gz)

![Twenty-session medians across the entire lookback axis](sensitivity.png)

## How much history supports the comparisons?

|Group|In inventory|Searchable|All 752 lengths with 5 matches|
|---|---:|---:|---:|
|Basket|1|1|1|
|Commodities|6|6|6|
|Credit|7|7|5|
|Crypto|1|1|1|
|Equities|167|124|123|
|FX|76|66|40|
|Rates|61|32|32|
|Volatility|7|7|7|

Coverage counts include individual curves, spreads, index funds and indices. Several track the same underlying market. The six-market basket counts once. No addition across instruments or horizons produces independent evidence.

## Instrument conventions

- For futures and price indices, positive means a higher price. Most funds use split-adjusted exchange closes without reinvested distributions. The DAX series follows its published index convention. The [cash inventory](../../cash_extended_notes.md) and [fund list](../../supplement_notes.md) separate tracking funds from their benchmarks. The WTI and gas close-to-next-open links remove any genuine movement across that interval along with the roll. Front Brent, gold, silver and copper retain vendor switch effects. See [contract conventions](../../cash_notes.md).
- For spot FX, a rise means more of the second currency per unit of the first. Only complete [17:00 New York rolls](../../extended_fx_notes.md) qualify. Missing onshore hours can prevent a match even if a local fixing exists. Twenty complete rolls can span far more than four weeks. Check [elapsed days by currency](../fx_continuity.md#elapsed-time-by-pair) and [direct quote discrepancies](../fx_triangles.md). The dollar index has its own clock.
- For [curves](../../curves_notes.md), units are bp. A slope is longer minus shorter. A butterfly is twice the middle rate less both wings. Only common, observed dates enter. UK zero coupons are separate from UK10Y. Unavailable legs are explicit.
- For [restricted credit data](../../credit_notes.md), the public comparison shows SPX after matching the spread. The date belongs to the credit match. Equity observation windows end on or before that date. Historical spread levels, paths and changes stay in the private work folder. HYG and LQD are ETF prices, with duration exposure.
- The single published HTML files contain only derived display coordinates. All searches use unrounded inputs. Displayed paths differ by at most 0.0011 daily volatility units from direct rebasing. Public lookup distances and moves are stored as float32 after ranking.

## Read any selection without rerunning the scan

```bash
python code/read_windows.py SPX 153 --method dtw
python code/read_windows.py BASKET 252 --method shape
```

Use the reader from the research directory. In each alphabet partition, join matches to outcomes on **asset and end**, and to support on **asset and window**. For a basket this expands to six legs. Rank is within asset, method and length. The shape distance is one minus the correlation. The reader also returns z-scored Euclidean distance for the same ordering. In sensitivity.csv, each row counts signs of medians across fully populated lookbacks. Missing columns do not constitute a direction.

## Snapshot by market

Figures show the 120-session volatility match where supported. Each row gives a historical 20-session distribution. A star indicates a lag versus the expected market date. Credit rows labelled SPX and the basket report SPX outcomes.

### Basket

|Instrument|History starts|Latest|Window|Closest end|Higher|Median and range|
|---|---|---|---:|---|---:|---:|
|[BASKET](../charts/BASKET.png)|2007-07-30|2026-12-14|120|2008-09-02|2/5|−0.31% (−8.71% to +10.74%)|

### Commodities

|Instrument|History starts|Latest|Window|Closest end|Higher|Median and range|
|---|---|---|---:|---|---:|---:|
|[BRENT](../charts/BRENT.png)|2007-07-30|2026-12-14|120|2023-12-04|3/5|+0.28% (−17.60% to +10.06%)|
|[COPPER](../charts/COPPER.png)|2000-08-30|2026-12-14|120|2013-04-19|3/5|+5.16% (−3.13% to +10.72%)|
|[GOLD](../charts/GOLD.png)|2000-08-30|2026-12-14|120|2013-12-19|3/5|+1.46% (−1.91% to +3.96%)|
|[NATGAS](charts/NATGAS.png)|1994-01-13|2026-12-14|120|2024-12-18|3/5|+0.19% (−9.35% to +34.41%)|
|[SILVER_FUT](charts/SILVER_FUT.png)|2000-08-30|2026-12-14|120|2014-10-23|3/5|+1.97% (−11.57% to +12.72%)|
|[WTI](../charts/WTI.png)|1985-01-02|2026-12-14|120|2008-08-19|2/5|−6.72% (−37.65% to +19.62%)|

### Credit

|Instrument|History starts|Latest|Window|Closest end|Higher|Median and range|
|---|---|---|---:|---|---:|---:|
|[BAA10Y → SPX](paths_A_F.html#BAA10Y/120/vol/0)|1986-01-02|2026-12-10 ★|120|1989-05-11|5/5|+3.10% (+1.29% to +6.43%)|
|[BAA20Y → SPX](paths_A_F.html#BAA20Y/120/vol/0)|1986-01-02|2026-12-10 ★|120|1995-05-22|3/5|+0.97% (−4.82% to +6.02%)|
|[BAA_AAA → SPX](paths_A_F.html#BAA_AAA/120/vol/0)|1986-01-02|2026-12-10 ★|120|1990-01-22|4/5|+4.10% (−0.72% to +10.51%)|
|[HYG](charts/HYG.png)|2007-04-11|2026-12-14|120|2022-05-03|4/5|+2.17% (−0.21% to +16.77%)|
|[LQD](charts/LQD.png)|2002-07-30|2026-12-14|120|2007-08-29|4/5|+1.09% (−1.19% to +1.39%)|
|[USHY → SPX](paths_U_Z.html#USHY/120/vol/0)|2023-12-15|2026-12-11 ★|120|2025-04-21|5/5|+6.61% (+3.56% to +15.61%)|
|[USIG → SPX](paths_U_Z.html#USIG/120/vol/0)|2023-12-15|2026-12-11 ★|120|2025-04-30|4/5|+5.34% (−3.61% to +12.53%)|

### Crypto

|Instrument|History starts|Latest|Window|Closest end|Higher|Median and range|
|---|---|---|---:|---|---:|---:|
|[BTCUSD](charts/BTCUSD.png)|2010-07-18|2026-12-13|120|2018-12-17|3/5|+11.55% (−10.56% to +21.06%)|

### Equities

|Instrument|History starts|Latest|Window|Closest end|Higher|Median and range|
|---|---|---|---:|---|---:|---:|
|[ACWI](charts/ACWI.png)|2008-03-28|2026-12-14|120|2022-03-01|2/5|−3.94% (−8.26% to +9.87%)|
|[AEX](charts/AEX.png)|1992-10-12|2026-12-14|120|2022-01-06|4/5|+4.23% (−4.72% to +6.12%)|
|[ARGT](charts/ARGT.png)|2011-03-03|2026-12-14|120|2018-06-14|2/5|−2.17% (−9.18% to +29.20%)|
|[ASHR](charts/ASHR.png)|2013-11-06|2026-12-14|120|2018-08-23|5/5|+9.04% (+4.03% to +12.16%)|
|[ASX200](../charts/ASX200.png)|2000-04-03|2026-12-14|120|2021-12-21|0/5|−0.75% (−2.44% to −0.13%)|
|[ATX](charts/ATX.png)|1992-11-11|2026-12-14|120|2023-05-25|4/5|+0.37% (−4.37% to +8.09%)|
|[BANK](charts/BANK.png)|1990-10-25|2026-12-14|120|2018-10-22|3/5|+0.64% (−7.32% to +6.95%)|
|[BEL20](charts/BEL20.png)|1991-04-09|2026-12-14|120|2019-10-24|3/5|+1.85% (−8.57% to +2.17%)|
|[BIST100](charts/BIST100.png)|1997-07-01|2026-12-14|120|1998-10-28|3/5|+10.13% (−11.97% to +18.58%)|
|[BKX](charts/BKX.png)|1993-02-22|2026-12-14|120|2018-12-26|4/5|+4.50% (−20.54% to +15.99%)|
|[BOVESPA](charts/BOVESPA.png)|1993-04-27|2026-12-14|120|2014-10-24|4/5|+5.05% (−3.73% to +13.51%)|
|[CAC](charts/CAC.png)|1990-03-01|2026-12-14|120|2001-05-29|3/5|+4.25% (−8.74% to +11.24%)|
|[CHINEXTF](charts/CHINEXTF.png)|2011-12-09|2026-12-14|120|2018-10-29|5/5|+8.92% (+4.36% to +23.92%)|
|[COMP](charts/COMP.png)|1971-02-05|2026-12-14|120|2018-11-14|3/5|+1.29% (−4.75% to +10.29%)|
|[DAX](../charts/DAX.png)|1987-12-30|2026-12-14|120|2021-12-17|4/5|+1.55% (−1.72% to +5.25%)|
|[DJI](charts/DJI.png)|1896-10-07|2026-12-14|120|2008-02-07|1/5|−2.04% (−4.96% to +1.30%)|
|[DJT](charts/DJT.png)|1992-01-02|2026-12-14|120|2007-11-08|3/5|+3.82% (−7.93% to +11.62%)|
|[DJU](charts/DJU.png)|1992-01-02|2026-12-14|120|2023-12-21|2/5|−1.05% (−4.72% to +3.37%)|
|[ECH](charts/ECH.png)|2007-11-20|2026-12-14|120|2021-07-29|3/5|+0.54% (−7.41% to +8.80%)|
|[EEM](charts/EEM.png)|2003-04-14|2026-12-14|120|2020-04-02|2/5|−0.20% (−9.09% to +4.59%)|
|[EFA](charts/EFA.png)|2001-08-27|2026-12-14|120|2011-08-26|2/5|−0.56% (−6.83% to +5.54%)|
|[EIS](charts/EIS.png)|2008-03-28|2026-12-14|120|2014-09-16|3/5|+6.10% (−17.16% to +9.75%)|
|[EPHE](charts/EPHE.png)|2010-09-29|2026-12-14|120|2018-05-31|3/5|+5.69% (−9.38% to +11.54%)|
|[EPOL](charts/EPOL.png)|2010-05-26|2026-12-14|120|2011-08-03|4/5|+2.73% (−7.65% to +20.25%)|
|[ETF1306](charts/ETF1306.png)|2009-01-05|2026-12-14|120|2024-09-10|3/5|+3.47% (−1.00% to +8.07%)|
|[ETF3033](charts/ETF3033.png)|2020-08-28|2026-12-14|120|2022-11-10|4/5|+6.51% (−6.88% to +34.76%)|
|[ETF510300](charts/ETF510300.png)|2012-05-28|2026-12-14|120|2024-02-06|5/5|+4.72% (+0.49% to +7.67%)|
|[EWH](charts/EWH.png)|1996-03-18|2026-12-14|120|2014-12-10|1/5|−5.19% (−8.59% to +6.26%)|
|[EWJ](charts/EWJ.png)|1996-03-18|2026-12-14|120|2006-07-19|4/5|+5.24% (−4.07% to +9.04%)|
|[EWT](charts/EWT.png)|2000-06-23|2026-12-14|120|2008-01-04|2/5|−2.05% (−9.62% to +12.75%)|
|[EWW](charts/EWW.png)|1996-03-18|2026-12-14|120|2011-08-12|0/5|−2.23% (−4.88% to −0.51%)|
|[EWY](charts/EWY.png)|2000-05-12|2026-12-14|120|2018-12-07|2/5|−1.36% (−7.12% to +7.76%)|
|[EWZ](charts/EWZ.png)|2000-07-14|2026-12-14|120|2014-10-30|2/5|−2.11% (−19.88% to +9.95%)|
|[EXV1](charts/EXV1.png)|2008-01-02|2026-12-14|120|2015-10-14|4/5|+3.82% (−9.94% to +13.71%)|
|[FTSE](charts/FTSE.png)|1984-01-03|2026-12-14|120|2022-05-23|3/5|+0.59% (−5.65% to +2.85%)|
|[FTSE250](charts/FTSE250.png)|1985-12-31|2026-12-14|120|2017-09-08|4/5|+1.96% (−7.05% to +7.14%)|
|[FTSEMIB](charts/FTSEMIB.png)|1997-12-31|2026-12-14|120|2022-05-13|3/5|+0.18% (−6.24% to +11.00%)|
|[GDX](charts/GDX.png)|2006-05-22|2026-12-14|120|2013-01-16|2/5|−0.07% (−13.42% to +6.54%)|
|[HGX](charts/HGX.png)|2002-07-03|2026-12-14|120|2025-06-20|2/5|−1.48% (−21.48% to +4.96%)|
|[HSCEI](charts/HSCEI.png)|1993-07-15|2026-12-14|120|2008-09-09|0/5|−12.07% (−34.08% to −1.68%)|
|[HSI](../charts/HSI.png)|1986-12-31|2026-12-14|120|2008-09-09|3/5|+1.48% (−27.79% to +7.38%)|
|[IBEX](charts/IBEX.png)|1993-07-12|2026-12-14|120|2015-08-18|3/5|+3.24% (−10.24% to +6.23%)|
|[ICLN](charts/ICLN.png)|2008-06-25|2026-12-14|120|2011-09-07|3/5|+6.48% (−24.12% to +14.66%)|
|[IGV](charts/IGV.png)|2001-07-17|2026-12-14|120|2014-05-05|3/5|+1.69% (−15.26% to +17.20%)|
|[IHF](charts/IHF.png)|2006-05-05|2026-12-14|120|2023-09-15|1/5|−0.81% (−7.18% to +1.90%)|
|[INDA](charts/INDA.png)|2012-02-03|2026-12-14|120|2014-04-09|1/5|−2.24% (−4.80% to +5.00%)|
|[ITA](charts/ITA.png)|2006-05-05|2026-12-14|120|2020-06-04|2/5|−8.29% (−32.02% to +5.67%)|
|[IWM](charts/IWM.png)|2000-05-26|2026-12-14|120|2000-12-20|4/5|+10.41% (−4.13% to +15.80%)|
|[IXB](charts/IXB.png)|1998-11-02|2026-12-14|120|2015-01-06|5/5|+4.63% (+3.75% to +8.51%)|
|[IYR](charts/IYR.png)|2000-06-19|2026-12-14|120|2008-09-18|1/5|−4.02% (−32.70% to +7.11%)|
|[IYT](charts/IYT.png)|2004-01-02|2026-12-14|120|2007-11-07|4/5|+3.11% (−3.42% to +8.98%)|
|[JKSE](charts/JKSE.png)|1990-04-06|2026-12-14|120|1997-10-13|3/5|+0.41% (−13.49% to +4.91%)|
|[JSE40](charts/JSE40.png)|1995-06-30|2026-12-14|120|2015-08-18|4/5|+3.51% (−3.26% to +9.93%)|
|[KBE](charts/KBE.png)|2005-11-15|2026-12-14|120|2011-08-10|3/5|+3.31% (−24.62% to +17.28%)|
|[KLSE](charts/KLSE.png)|1993-12-03|2026-12-14|120|2008-09-12|2/5|−1.11% (−17.59% to +8.67%)|
|[KODEX200](charts/KODEX200.png)|2009-04-17|2026-12-14|120|2018-11-16|3/5|+2.73% (−3.02% to +9.00%)|
|[KOSDAQ](charts/KOSDAQ.png)|2000-10-16|2026-12-14|120|2010-07-01|2/5|−1.44% (−4.49% to +5.33%)|
|[KOSPI](../charts/KOSPI.png)|1996-12-11|2026-12-14|120|2008-11-28|3/5|+0.58% (−5.70% to +3.86%)|
|[KRE](charts/KRE.png)|2006-06-22|2026-12-14|120|2023-03-20|3/5|+3.53% (−3.40% to +21.73%)|
|[KRX](charts/KRX.png)|2009-09-08|2026-12-14|120|2018-10-22|3/5|+4.53% (−3.41% to +13.25%)|
|[KSA](charts/KSA.png)|2015-09-17|2026-12-14|120|2025-08-11|4/5|+0.95% (−1.79% to +5.41%)|
|[LQ45](charts/LQ45.png)|1997-02-24|2026-12-14|120|2013-08-16|3/5|+2.41% (−2.92% to +11.46%)|
|[MCHI](charts/MCHI.png)|2011-03-31|2026-12-14|120|2015-09-11|4/5|+5.88% (−8.57% to +17.25%)|
|[MID](charts/MID.png)|1981-01-02|2026-12-14|120|2008-09-26|3/5|+1.51% (−33.42% to +8.96%)|
|[MXX](charts/MXX.png)|1991-11-08|2026-12-14|120|2022-12-29|5/5|+2.77% (+0.84% to +11.40%)|
|[NBI](charts/NBI.png)|1993-10-29|2026-12-14|120|1999-07-06|4/5|+2.65% (−6.29% to +11.84%)|
|[NDX](../charts/NDX.png)|1985-10-01|2026-12-14|120|2018-11-19|3/5|+5.72% (−14.22% to +16.91%)|
|[NIFTY](charts/NIFTY.png)|2007-09-17|2026-12-14|120|2012-02-23|4/5|+4.12% (−3.74% to +24.62%)|
|[NIFTYBANK](charts/NIFTYBANK.png)|2007-09-17|2026-12-14|120|2024-01-05|3/5|+0.85% (−5.78% to +10.87%)|
|[NIFTYIT](charts/NIFTYIT.png)|2007-09-17|2026-12-14|120|2024-01-30|4/5|+1.79% (−6.97% to +4.21%)|
|[NKY](../charts/NKY.png)|1949-05-16|2026-12-14|120|1976-11-27|3/5|+4.10% (−1.94% to +11.83%)|
|[NYA](charts/NYA.png)|1965-12-31|2026-12-14|120|2025-04-03|3/5|+3.30% (−4.26% to +4.41%)|
|[NZX50](charts/NZX50.png)|2003-01-03|2026-12-14|120|2014-10-02|4/5|+2.35% (−1.27% to +3.04%)|
|[OMX30](charts/OMX30.png)|2008-11-20|2026-12-14|120|2014-09-29|3/5|+2.90% (−2.30% to +3.81%)|
|[OMXC25](charts/OMXC25.png)|2016-12-19|2026-12-14|120|2018-09-04|1/5|−2.96% (−4.98% to +4.85%)|
|[OMXH25](charts/OMXH25.png)|2013-03-05|2026-12-14|120|2016-02-24|4/5|+4.53% (−3.47% to +4.86%)|
|[OSEBX](charts/OSEBX.png)|2013-03-05|2026-12-14|120|2017-04-24|3/5|+1.60% (−3.85% to +5.32%)|
|[OSX](charts/OSX.png)|1997-02-20|2026-12-14|120|2012-06-08|4/5|+2.98% (−42.78% to +12.51%)|
|[RLG](charts/RLG.png)|2002-09-30|2026-12-14|120|2006-06-28|3/5|+3.28% (−8.22% to +16.84%)|
|[RLV](charts/RLV.png)|2002-09-30|2026-12-14|120|2019-08-15|4/5|+5.52% (−0.04% to +7.02%)|
|[RSP](charts/RSP.png)|2003-05-01|2026-12-14|120|2019-08-26|3/5|+3.10% (−6.23% to +4.50%)|
|[RUA](charts/RUA.png)|1987-09-10|2026-12-14|120|2025-04-10|3/5|+1.72% (−6.87% to +12.84%)|
|[RUI](charts/RUI.png)|1992-12-10|2026-12-14|120|2025-04-10|3/5|+1.82% (−6.65% to +12.64%)|
|[RUT](charts/RUT.png)|1987-09-10|2026-12-14|120|2000-12-20|4/5|+0.91% (−4.29% to +15.68%)|
|[SENSEX](charts/SENSEX.png)|1997-07-01|2026-12-14|120|2009-05-14|4/5|+7.28% (−1.65% to +29.80%)|
|[SHCOMP](charts/SHCOMP.png)|1997-07-02|2026-12-14|120|2011-10-28|2/5|−2.28% (−7.35% to +6.84%)|
|[SMH](charts/SMH.png)|2011-12-21|2026-12-14|120|2018-11-19|3/5|+12.01% (−4.19% to +30.97%)|
|[SMI](charts/SMI.png)|1990-11-09|2026-12-14|120|2021-12-20|3/5|+1.37% (−0.51% to +4.01%)|
|[SOX](charts/SOX.png)|1994-05-04|2026-12-14|120|2018-11-19|1/5|−4.08% (−7.61% to +28.43%)|
|[SOXX](charts/SOXX.png)|2001-07-13|2026-12-14|120|2018-11-19|1/5|−3.91% (−15.42% to +27.97%)|
|[SP600](charts/SP600.png)|1989-01-03|2026-12-14|120|2022-05-06|2/5|−0.61% (−13.21% to +9.40%)|
|[SPREIT](charts/SPREIT.png)|2001-10-09|2026-12-14|120|2009-05-15|2/5|−0.10% (−24.25% to +7.47%)|
|[SPX](../charts/SPX.png)|1927-12-30|2026-12-14|120|2025-04-10|3/5|+7.44% (−6.60% to +14.23%)|
|[SPXEW](charts/SPXEW.png)|2006-12-08|2026-12-14|120|2019-08-26|2/5|−3.54% (−6.63% to +4.76%)|
|[SSE50F](charts/SSE50F.png)|2008-01-02|2026-12-14|120|2021-09-24|2/5|−0.53% (−6.87% to +6.98%)|
|[STI](charts/STI.png)|1987-12-28|2026-12-14|120|1997-04-29|2/5|−0.99% (−15.77% to +3.87%)|
|[STOXX600](charts/STOXX600.png)|2004-04-26|2026-12-14|120|2015-01-09|4/5|+2.90% (−1.24% to +10.47%)|
|[SX5E](../charts/SX5E.png)|2007-03-30|2026-12-14|120|2015-08-19|3/5|+0.88% (−5.19% to +4.20%)|
|[SZCOMP](charts/SZCOMP.png)|1997-08-22|2026-12-14|120|2002-12-19|3/5|+4.63% (−18.03% to +15.21%)|
|[TAIEX](../charts/TAIEX.png)|1997-07-02|2026-12-14|120|1999-01-28|2/5|−0.23% (−10.06% to +12.67%)|
|[TDEX](charts/TDEX.png)|2008-01-02|2026-12-14|120|2019-01-03|3/5|+0.54% (−1.98% to +5.54%)|
|[THD](charts/THD.png)|2008-04-01|2026-12-14|120|2020-04-02|2/5|−0.28% (−7.54% to +10.41%)|
|[TSX](charts/TSX.png)|1979-06-29|2026-12-14|120|2025-04-03|3/5|+1.63% (−1.16% to +5.17%)|
|[VNQ](charts/VNQ.png)|2004-09-29|2026-12-14|120|2008-09-16|1/5|−5.43% (−24.73% to +8.48%)|
|[VNQI](charts/VNQI.png)|2010-11-01|2026-12-14|120|2014-12-19|4/5|+2.18% (−4.52% to +6.15%)|
|[XAU](charts/XAU.png)|1983-12-19|2026-12-14|120|2016-10-28|1/5|−10.91% (−22.53% to +11.51%)|
|[XBI](charts/XBI.png)|2006-02-06|2026-12-14|120|2024-06-21|3/5|+6.16% (−5.21% to +7.19%)|
|[XHB](charts/XHB.png)|2006-02-06|2026-12-14|120|2008-03-06|3/5|+1.93% (−18.96% to +26.61%)|
|[XLB](charts/XLB.png)|1998-12-22|2026-12-14|120|2015-01-06|5/5|+6.47% (+3.98% to +8.25%)|
|[XLC](charts/XLC.png)|2018-06-19|2026-12-14|120|2020-04-29|4/5|+2.13% (−6.58% to +6.41%)|
|[XLE](charts/XLE.png)|1998-12-22|2026-12-14|120|2011-06-13|3/5|+3.63% (−0.61% to +14.40%)|
|[XLF](charts/XLF.png)|1998-12-22|2026-12-14|120|1999-08-13|4/5|+7.87% (−4.46% to +10.45%)|
|[XLI](charts/XLI.png)|1998-12-22|2026-12-14|120|2008-09-19|3/5|+2.95% (−28.84% to +7.03%)|
|[XLK](charts/XLK.png)|1998-12-22|2026-12-14|120|2018-11-20|2/5|−4.49% (−18.95% to +24.84%)|
|[XLP](charts/XLP.png)|1998-12-22|2026-12-14|120|2010-04-27|3/5|+1.27% (−4.95% to +4.55%)|
|[XLRE](charts/XLRE.png)|2015-10-08|2026-12-14|120|2025-03-17|2/5|−0.28% (−9.23% to +7.83%)|
|[XLU](charts/XLU.png)|1998-12-22|2026-12-14|120|2023-05-22|3/5|+0.57% (−3.22% to +1.83%)|
|[XLV](charts/XLV.png)|1998-12-22|2026-12-14|120|2005-06-27|3/5|+0.33% (−2.60% to +6.45%)|
|[XLY](charts/XLY.png)|1998-12-22|2026-12-14|120|2008-06-13|3/5|+0.94% (−15.98% to +6.52%)|
|[XME](charts/XME.png)|2006-06-22|2026-12-14|120|2013-04-26|3/5|+4.71% (−48.55% to +10.56%)|
|[XOI](charts/XOI.png)|1983-08-26|2026-12-14|120|1993-07-16|4/5|+4.65% (−1.16% to +11.91%)|
|[XOP](charts/XOP.png)|2006-06-22|2026-12-14|120|2008-08-18|2/5|−2.07% (−8.07% to +2.18%)|
|[XRT](charts/XRT.png)|2006-06-22|2026-12-14|120|2008-10-01|2/5|−6.44% (−27.92% to +10.80%)|
|[XSW](charts/XSW.png)|2011-09-29|2026-12-14|120|2015-07-27|4/5|+2.11% (−7.32% to +8.62%)|

### FX

|Instrument|History starts|Latest|Window|Closest end|Higher|Median and range|
|---|---|---|---:|---|---:|---:|
|[AUDCAD](charts/AUDCAD.png)|2010-01-04|2026-12-14|120|2013-06-14|3/5|+1.81% (−3.35% to +7.13%)|
|[AUDCHF](charts/AUDCHF.png)|2006-03-02|2026-12-14|120|2024-08-28|3/5|+1.44% (−0.92% to +8.19%)|
|[AUDCNH](charts/AUDCNH.png)|2024-05-09|2026-12-14|120|2024-12-27|5/5|+2.49% (+0.57% to +5.96%)|
|[AUDJPY](../charts/AUDJPY.png)|2003-12-01|2026-12-14|120|2008-10-29|4/5|+5.19% (−4.10% to +6.16%)|
|[AUDNOK](charts/AUDNOK.png)|2024-04-25|2026-12-14|120|2025-05-05|2/5|−0.16% (−2.62% to +1.26%)|
|[AUDNZD](charts/AUDNZD.png)|2006-12-13|2026-12-14|120|2019-07-17|1/5|−1.24% (−2.06% to +0.67%)|
|[AUDSEK](charts/AUDSEK.png)|2024-04-25|2026-12-14|120|2025-01-31|4/5|+0.85% (−3.08% to +4.02%)|
|[AUDSGD](charts/AUDSGD.png)|2007-03-14|2026-12-14|120|2008-10-27|4/5|+2.90% (−0.50% to +7.60%)|
|[AUDUSD](../charts/AUDUSD.png)|2003-08-04|2026-12-14|120|2008-09-03|3/5|+1.41% (−5.73% to +4.37%)|
|[CADCHF](charts/CADCHF.png)|2006-01-03|2026-12-14|120|2007-10-12|3/5|+0.19% (−2.52% to +3.36%)|
|[CADJPY](charts/CADJPY.png)|2004-10-26|2026-12-14|120|2012-08-13|4/5|+1.49% (−0.14% to +2.90%)|
|[CADNOK](charts/CADNOK.png)|2024-05-16|2026-12-14|120|2025-12-17|0/5|−3.22% (−6.02% to −1.78%)|
|[CADSEK](charts/CADSEK.png)|2024-05-16|2026-12-14|120|2026-03-13|0/5|−2.77% (−5.61% to −2.02%)|
|[CHFJPY](charts/CHFJPY.png)|2003-08-04|2026-12-14|120|2015-12-02|3/5|+1.54% (−0.97% to +7.59%)|
|[CHFNOK](charts/CHFNOK.png)|2024-05-16|2026-12-14|120|2025-05-14|1/5|−0.18% (−2.72% to +2.54%)|
|[CHFSEK](charts/CHFSEK.png)|2024-05-16|2026-12-14|120|2025-07-25|1/5|−1.71% (−2.90% to +0.09%)|
|[DXY](../charts/DXY.png)|1971-01-04|2026-12-14|120|2022-05-13|2/5|−0.93% (−6.26% to +0.50%)|
|[EURAUD](charts/EURAUD.png)|2005-10-11|2026-12-14|120|2007-09-10|2/5|−1.03% (−5.93% to +9.82%)|
|[EURCAD](charts/EURCAD.png)|2004-10-26|2026-12-14|120|2015-04-27|5/5|+0.69% (+0.11% to +4.14%)|
|[EURCHF](charts/EURCHF.png)|2003-08-04|2026-12-14|120|2006-06-28|3/5|+0.82% (−1.15% to +1.47%)|
|[EURCNH](charts/EURCNH.png)|2024-05-16|2026-12-14|120|2024-11-22|4/5|+1.38% (−0.39% to +4.01%)|
|[EURGBP](../charts/EURGBP.png)|2003-08-04|2026-12-14|120|2015-04-01|2/5|−0.70% (−1.70% to +1.56%)|
|[EURHUF](charts/EURHUF.png)|2007-03-19|2026-12-11 ★|120|2008-02-28|2/5|−1.56% (−4.03% to +9.43%)|
|[EURJPY](charts/EURJPY.png)|2003-08-04|2026-12-14|120|2008-12-10|4/5|+4.23% (−2.52% to +4.69%)|
|[EURMXN](charts/EURMXN.png)|2007-03-14|2026-12-14|120|2011-10-14|2/5|−0.74% (−4.08% to +5.68%)|
|[EURNOK](charts/EURNOK.png)|2004-10-26|2026-12-14|120|2021-05-28|1/5|−0.58% (−1.24% to +1.54%)|
|[EURNZD](charts/EURNZD.png)|2006-01-03|2026-12-14|120|2012-12-03|2/5|−0.18% (−1.80% to +2.91%)|
|[EURSEK](charts/EURSEK.png)|2004-10-28|2026-12-14|120|2024-07-25|3/5|+1.48% (−3.03% to +5.47%)|
|[EURSGD](charts/EURSGD.png)|2007-03-14|2026-12-14|120|2010-03-01|3/5|+0.31% (−1.04% to +3.09%)|
|[EURUSD](../charts/EURUSD.png)|2003-05-05|2026-12-14|120|2008-10-29|2/5|−0.06% (−3.11% to +2.32%)|
|[EURZAR](charts/EURZAR.png)|2007-03-14|2026-12-14|120|2008-11-10|3/5|+1.88% (−4.13% to +8.53%)|
|[GBPAUD](charts/GBPAUD.png)|2006-03-23|2026-12-14|120|2015-07-20|3/5|+0.15% (−5.37% to +5.16%)|
|[GBPCAD](charts/GBPCAD.png)|2010-10-04|2026-12-14|120|2011-07-11|4/5|+0.63% (−4.50% to +5.30%)|
|[GBPCHF](charts/GBPCHF.png)|2003-08-18|2026-12-14|120|2014-09-29|3/5|+0.03% (−5.40% to +2.24%)|
|[GBPJPY](charts/GBPJPY.png)|2003-08-04|2026-12-14|120|2018-09-03|2/5|−0.38% (−11.99% to +3.94%)|
|[GBPNOK](charts/GBPNOK.png)|2024-05-16|2026-12-14|120|2025-12-16|0/4|−3.19% (−4.46% to −1.09%)|
|[GBPNZD](charts/GBPNZD.png)|2006-01-03|2026-12-14|120|2017-12-06|1/5|−2.01% (−2.72% to +0.10%)|
|[GBPSEK](charts/GBPSEK.png)|2024-05-16|2026-12-14|120|2024-12-10|0/5|−1.03% (−2.26% to −0.16%)|
|[GBPSGD](charts/GBPSGD.png)|2024-05-16|2026-12-14|120|2025-01-17|5/5|+1.42% (+0.87% to +1.50%)|
|[GBPUSD](../charts/GBPUSD.png)|2003-05-05|2026-12-14|120|2010-03-05|3/5|+0.46% (−1.54% to +2.66%)|
|[GBPZAR](charts/GBPZAR.png)|2024-05-16|2026-12-14|120|2025-05-07|0/5|−1.82% (−2.47% to −0.42%)|
|[NOKJPY](charts/NOKJPY.png)|2024-05-16|2026-12-14|120|2025-02-27|5/5|+3.26% (+1.75% to +8.22%)|
|[NOKSEK](charts/NOKSEK.png)|2024-05-16|2026-12-14|120|2025-09-19|1/5|−1.07% (−2.40% to +2.60%)|
|[NZDCAD](charts/NZDCAD.png)|2006-01-03|2026-12-14|120|2022-07-18|3/5|+0.71% (−3.32% to +2.82%)|
|[NZDCHF](charts/NZDCHF.png)|2006-01-03|2026-12-14|120|2012-06-06|3/5|+0.57% (−2.04% to +4.72%)|
|[NZDJPY](charts/NZDJPY.png)|2006-01-03|2026-12-14|120|2015-09-21|3/5|+1.82% (−4.40% to +6.60%)|
|[NZDNOK](charts/NZDNOK.png)|2024-05-16|2026-12-14|120|2025-12-05|0/5|−2.06% (−2.74% to −0.42%)|
|[NZDSEK](charts/NZDSEK.png)|2024-05-16|2026-12-14|120|2026-04-01|2/5|−2.41% (−2.68% to +0.70%)|
|[NZDUSD](charts/NZDUSD.png)|2003-08-04|2026-12-14|120|2025-01-10|3/5|+1.87% (−3.40% to +2.74%)|
|[SEKJPY](charts/SEKJPY.png)|2024-05-16|2026-12-14|120|2024-12-18|5/5|+3.40% (+0.28% to +3.77%)|
|[SGDCNH](charts/SGDCNH.png)|2024-09-18|2026-12-14|120|2025-11-12|1/4|−0.11% (−0.18% to +2.58%)|
|[SGDJPY](charts/SGDJPY.png)|2007-03-14|2026-12-14|120|2010-11-11|1/5|−2.00% (−2.22% to +1.85%)|
|[USDCAD](../charts/USDCAD.png)|2003-08-04|2026-12-14|120|2014-10-20|4/5|+0.14% (−1.52% to +1.45%)|
|[USDCHF](charts/USDCHF.png)|2003-05-05|2026-12-14|120|2010-05-20|1/5|−3.31% (−11.53% to +2.43%)|
|[USDCNH](../charts/USDCNH.png)|2014-04-23|2026-12-14|120|2019-05-06|3/5|+0.48% (−0.88% to +2.24%)|
|[USDHKD](charts/USDHKD.png)|2007-03-14|2026-12-14|120|2018-10-11|3/5|+0.02% (−0.23% to +0.23%)|
|[USDHUF](charts/USDHUF.png)|2007-03-14|2026-12-11 ★|120|2011-11-16|1/5|−3.75% (−13.38% to +0.31%)|
|[USDJPY](../charts/USDJPY.png)|2003-05-05|2026-12-14|120|2009-03-26|2/5|−0.75% (−2.60% to +7.94%)|
|[USDMXN](charts/USDMXN.png)|2007-03-20|2026-12-14|120|2015-09-04|1/5|−5.26% (−10.02% to +5.63%)|
|[USDNOK](charts/USDNOK.png)|2003-08-04|2026-12-14|120|2022-05-18|3/5|+0.45% (−2.76% to +6.38%)|
|[USDSEK](charts/USDSEK.png)|2003-08-04|2026-12-14|120|2008-11-11|3/5|+0.37% (−4.43% to +4.46%)|
|[USDSGD](charts/USDSGD.png)|2004-11-17|2026-12-14|120|2015-08-20|0/5|−1.25% (−1.79% to −0.31%)|
|[USDTHB](charts/USDTHB.png)|2017-02-14|2026-12-11 ★|120|2025-10-21|0/1|−2.10% (−2.10% to −2.10%)|
|[USDTRY](charts/USDTRY.png)|2010-01-04|2026-12-11 ★|120|2025-10-22|4/5|+1.72% (−0.10% to +4.90%)|
|[USDTWD](charts/USDTWD.png)|2024-12-17|2026-12-11 ★|120|2025-10-08|1/1|+2.60% (+2.60% to +2.60%)|
|[USDZAR](charts/USDZAR.png)|2004-11-19|2026-12-14|120|2014-02-04|2/5|−0.69% (−3.25% to +3.98%)|

### Rates

|Instrument|History starts|Latest|Window|Closest end|Higher|Median and range|
|---|---|---|---:|---|---:|---:|
|[AU10Y](charts/AU10Y.png)|1995-01-03|2026-12-09 ★|120|2005-05-31|2/5|−5.0 bp (−52.0 bp to +32.5 bp)|
|[AU2Y](charts/AU2Y.png)|1995-01-03|2026-12-09 ★|120|2000-04-18|3/5|+23.3 bp (−63.0 bp to +42.0 bp)|
|[AU2Y10Y](charts/AU2Y10Y.png)|1995-01-03|2026-12-09 ★|120|2016-03-16|2/5|−2.9 bp (−15.6 bp to +20.0 bp)|
|[AU2Y5Y](charts/AU2Y5Y.png)|1995-01-03|2026-12-09 ★|120|2014-05-01|2/5|−3.4 bp (−10.6 bp to +6.7 bp)|
|[AU2Y5Y10Y](charts/AU2Y5Y10Y.png)|1995-01-03|2026-12-09 ★|120|2025-04-10|3/5|+2.1 bp (−13.0 bp to +10.4 bp)|
|[AU5Y](charts/AU5Y.png)|1995-01-03|2026-12-09 ★|120|2005-05-31|2/5|−4.0 bp (−47.0 bp to +31.0 bp)|
|[AU5Y10Y](charts/AU5Y10Y.png)|1995-01-03|2026-12-09 ★|120|2001-08-28|3/5|+1.0 bp (−1.7 bp to +34.5 bp)|
|[JP10Y](../charts/JP10Y.png)|1986-07-05|2026-12-11 ★|120|2010-06-09|2/5|−3.1 bp (−26.4 bp to +16.5 bp)|
|[JP10Y30Y](charts/JP10Y30Y.png)|1999-09-02|2026-12-11 ★|120|2025-05-12|1/5|−1.6 bp (−11.7 bp to +5.1 bp)|
|[JP2Y](charts/JP2Y.png)|1974-09-24|2026-12-11 ★|120|2006-01-24|2/5|−1.0 bp (−11.9 bp to +28.8 bp)|
|[JP2Y10Y](charts/JP2Y10Y.png)|1986-07-05|2026-12-11 ★|120|2010-08-25|3/5|+2.9 bp (−25.5 bp to +51.3 bp)|
|[JP2Y30Y](charts/JP2Y30Y.png)|1999-09-02|2026-12-11 ★|120|2023-06-19|2/5|−1.5 bp (−13.1 bp to +15.3 bp)|
|[JP2Y5Y](charts/JP2Y5Y.png)|1974-09-24|2026-12-11 ★|120|1998-09-18|5/5|+4.9 bp (+2.6 bp to +15.9 bp)|
|[JP2Y5Y10Y](charts/JP2Y5Y10Y.png)|1986-07-05|2026-12-11 ★|120|2019-10-09|3/5|+2.3 bp (−20.5 bp to +8.4 bp)|
|[JP30Y](charts/JP30Y.png)|1999-09-02|2026-12-11 ★|120|2005-12-27|3/5|+3.7 bp (−3.4 bp to +18.1 bp)|
|[JP5Y](charts/JP5Y.png)|1974-09-24|2026-12-11 ★|120|2024-01-11|3/5|+0.6 bp (−29.5 bp to +10.5 bp)|
|[JP5Y10Y](charts/JP5Y10Y.png)|1986-07-05|2026-12-11 ★|120|1994-06-07|5/5|+5.0 bp (+1.6 bp to +7.2 bp)|
|[JP5Y10Y30Y](charts/JP5Y10Y30Y.png)|1999-09-02|2026-12-11 ★|120|2010-10-06|4/5|+9.7 bp (−8.5 bp to +13.4 bp)|
|[JP5Y30Y](charts/JP5Y30Y.png)|1999-09-02|2026-12-11 ★|120|2010-10-12|2/5|−2.2 bp (−15.6 bp to +10.3 bp)|
|[UK10Y](../charts/UK10Y.png)|1993-11-01|2026-12-10 ★|120|2004-01-27|0/5|−6.6 bp (−15.5 bp to −2.5 bp)|
|[US10Y](../charts/US10Y.png)|1962-01-02|2026-12-14|120|1968-01-25|2/5|−4.0 bp (−5.0 bp to +7.0 bp)|
|[US10Y30Y](charts/US10Y30Y.png)|1977-02-15|2026-12-14|120|2014-03-18|1/5|−4.0 bp (−12.0 bp to +4.0 bp)|
|[US2Y](../charts/US2Y.png)|1976-06-01|2026-12-14|120|1981-02-18|4/5|+22.0 bp (−123.0 bp to +125.0 bp)|
|[US2Y10Y](../charts/US2Y10Y.png)|1976-06-01|2026-12-14|120|2010-06-09|1/5|−7.0 bp (−19.0 bp to +5.0 bp)|
|[US2Y30Y](charts/US2Y30Y.png)|1977-02-15|2026-12-14|120|2016-08-25|2/5|−1.0 bp (−17.0 bp to +8.0 bp)|
|[US2Y5Y](charts/US2Y5Y.png)|1976-06-01|2026-12-14|120|2019-08-29|3/5|+3.0 bp (−19.0 bp to +8.0 bp)|
|[US2Y5Y10Y](charts/US2Y5Y10Y.png)|1976-06-01|2026-12-14|120|2020-02-24|3/5|+7.0 bp (−12.0 bp to +18.0 bp)|
|[US30Y](charts/US30Y.png)|1977-02-15|2026-12-14|120|2011-04-19|3/5|+2.0 bp (−14.0 bp to +25.0 bp)|
|[US5Y](charts/US5Y.png)|1962-01-02|2026-12-14|120|2009-08-20|2/5|0.0 bp (−10.0 bp to +12.0 bp)|
|[US5Y10Y](charts/US5Y10Y.png)|1962-01-02|2026-12-14|120|1981-08-04|3/5|+2.0 bp (−9.0 bp to +9.0 bp)|
|[US5Y10Y30Y](charts/US5Y10Y30Y.png)|1977-02-15|2026-12-14|120|1988-07-25|1/5|−8.0 bp (−14.0 bp to +17.0 bp)|
|[US5Y30Y](charts/US5Y30Y.png)|1977-02-15|2026-12-14|120|1983-09-09|2/5|−1.0 bp (−66.0 bp to +9.0 bp)|

### Volatility

|Instrument|History starts|Latest|Window|Closest end|Higher|Median and range|
|---|---|---|---:|---|---:|---:|
|[GVZ](charts/GVZ.png)|2008-06-03|2026-12-14|120|2016-03-04|2/5|−10.90% (−21.80% to +28.52%)|
|[OVX](charts/OVX.png)|2007-05-10|2026-12-14|120|2023-08-10|3/5|+3.81% (−14.81% to +10.57%)|
|[SKEW](charts/SKEW.png)|1990-01-02|2026-12-14|120|2000-12-28|3/5|+0.68% (−2.86% to +4.59%)|
|[VIX](charts/VIX.png)|1990-01-02|2026-12-14|120|1990-09-12|2/5|−14.62% (−17.51% to +15.21%)|
|[VIX3M](charts/VIX3M.png)|2006-07-17|2026-12-14|120|2018-03-02|1/5|−3.73% (−17.84% to +13.65%)|
|[VVIX](charts/VVIX.png)|2007-01-03|2026-12-14|120|2015-07-27|3/5|+2.87% (−6.03% to +73.40%)|
|[VXN](charts/VXN.png)|2001-01-23|2026-12-14|120|2025-11-05|2/5|−1.00% (−17.16% to +41.58%)|

## No comparison

- At most 120 observations · EURBRL, EURINR, USDCNY, USDINR, UK10Y30Y_ZC, UK10Y_ZC, UK2Y10Y_ZC, UK2Y30Y_ZC, UK2Y5Y10Y_ZC, UK2Y5Y_ZC, UK2Y_ZC, UK30Y_ZC, UK5Y10Y30Y_ZC, UK5Y10Y_ZC, UK5Y30Y_ZC, UK5Y_ZC
- Incomplete current volatility history · USDBRL, USDPHP
- No clean price series · AETF, CHINEXT, CSI300, DJUSEN, DJUSFN, DJUSSW, DJUSTC, DJUSUT, FMETF, GSO, HSTECH, IPSA, IXC, IXE, IXI, IXM, IXR, IXRE, IXT, IXU, IXV, IXY, KOSPI200, MERVAL, PSEI, SET, SPCOMM, SPDISCRET, SPENERGY, SPENERGYTR, SPFINANCE, SPHEALTH, SPINDUSTRIAL, SPMATERIALS, SPSTAPLES, SPTECH, SPTECHTR, SPUTIL, SSE50, SX7E, TA125, TASI, WIG20, USDIDR, USDMYR, AU10Y30Y, AU2Y30Y, AU30Y, AU5Y10Y30Y, AU5Y30Y, DE10Y, DE10Y30Y, DE2Y, DE2Y10Y, DE2Y30Y, DE2Y5Y, DE2Y5Y10Y, DE30Y, DE5Y, DE5Y10Y, DE5Y10Y30Y, DE5Y30Y
- No complete disjoint historical window · EURKRW, USDKRW

See [source availability](../../sources_wanted.md) for unavailable histories. A proxy retains its own symbol, currency and start.
