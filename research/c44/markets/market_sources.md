# Market clocks, independent checks and coverage

The public capture ran on 26 December 2026 UTC. Its final possible local date is 25 December for open Asian exchanges and 24 December for New York. Each input URL, retrieval date and SHA-256 is in the market receipts. Only the retrieval date is available for the Japanese Ministry of Finance file fetched through Git. Source prices and reconstructed bars stay outside the checkout.

## Scope

The non-energy panel covers the 52 requested markets below, plus 5y and 10y US breakevens and 13 supplementary indices. Among those 67 instruments, 56 have at least one OHLC observation and 55 have at least 100. The nine supplemental yield candles are excluded from both counts. The separate energy loader supplies the other four requested markets.

| Requested group | Series | Closes | OHLC including partial | Limitation |
|---|---:|---:|---:|---|
| Dollar FX | 21 | 92,389 | 88,903 | 1,955 have partial ranges, 1,240 additional terminal marks are cross-derived with no range. |
| Sovereign yields | 9 | 60,032 | 0 | Official curves have closes only. Separate benchmarks give 34,060 valid candles across the nine tenors. |
| Equity indices | 18 | 119,241 | 116,335 | Early TOPIX and Euro Stoxx 50 are close only. |
| Gold, silver and copper | 3 | 18,586 | 16,064 | A positive-volume settlement can fall outside the visible trading range. Discard the range in that case. |
| VIX | 1 | 5,853 | 5,853 | Use the current methodology from its introduction in September 2003. |

These counts describe ingestion before signal or response filters. The coverage file identifies dates, units, costs, denominator floors, the age relative to each expected close, and winter and summer close order. Order is based on ordinary local clocks on 15 January and 15 July 2026, converted to UTC. Equal ranks imply no precedence. Historical auctions, half days and daylight saving can alter the order. Use a later session for any inference requiring price priority within an ambiguous window. A daily quote cannot establish the exact dissemination minute.

Ordinarily the Asian indices close first, then Europe, COMEX metals, US energy at 14:30 New York, the Treasury mark at 15:30, US equities and volatility indices, then FX at 17:00. Quote date and release date are separate fields. An official mark can be an outcome on its fixing date without having been publicly available at the fixing.

## FX and the daily-label test

- Use New York wall time. An OANDA daily stamp denotes the start at 17:00. Add one local calendar day. A Sunday evening starts Monday. Require positive volume and a nonzero range. Discard isolated pre-2005 OANDA records. The C18 MT5 and FXCM minute archives extend seven G10 pairs back to 2000. Dukascopy hourly bids extend USDNOK and USDSEK into 2003, USDSGD and USDZAR into 2004, and supply a separate USDBRL block in 2011–12. OANDA USDCNH begins in 2011.
- Use the Yahoo hourly archive from December 2026 for OANDA pairs and from March 2024 for the seven others. The last eligible bar starts at 16:00 New York, ending at 21:00 UTC in summer or 22:00 UTC in winter. Require a range or a changed single print against the adjacent hour. Exclude late snapshots, unchanged flat terminal hours, weekends, 1 January, Christmas and the C18 broker holidays. No earlier local quote replaces a missing final hour.
- Sparse pairs are USD against KRW, TWD, INR, IDR, MYR, PHP and BRL. A missing direct close can use the nearest-to-median simultaneous cross when at least three routes agree within 15 bp of the median. Use EUR, GBP, AUD, SGD and JPY where available. EURPHP was unavailable. Common vendor inputs can make these rates agree even if they are stale. They are indicative marks. The procedure supplies neither highs nor lows. The direct terminal hour can supply a partial candle with at least six active hours, consistent close and no isolated wick beyond 2% of its hourly open/close envelope. Others need 24 hours for intraday bounds. A partial candle can miss extrema.
- USDINR has 509 eligible closes from 12 March 2024, including 237 inferred from crosses. USDMYR has just four usable direct ranges and 440 of its 448 closes are inferred. USDBRL has a long interruption. The data cannot establish full-sample INR behaviour. A missing FX weekday invalidates the intervening move. Source changes and gaps over seven calendar days also interrupt changes.
- For each era, calculate log changes of Yahoo daily closes and separately of daily high-low midpoints on adjacent weekdays. Relabel changes one weekday earlier, unchanged and one weekday later. On the intersection of complete cases across all three timings versus the independent reference, record correlations, median absolute differences in bp and counts. A best label requires 30 pairs and variation. In `fx_check.csv`, `minus1` means moving Yahoo to the previous weekday. The last hourly observation is independently checked against the same references. Yahoo daily prices never enter the panel and no label is adjusted on the basis of the diagnostic. USDCNH returned no daily observations.
- References are OANDA 17:00 for its 14 markets, [Fed H.10](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip) noon marks for KRW, INR, TWD, MYR and BRL, and [ECB simultaneous EUR crosses](https://data-api.ecb.europa.eu/service/data/EXR/D.USD+IDR+PHP.EUR.SP00.A?startPeriod=2000-01-01&endPeriod=2026-12-24&format=csvdata) for IDR and PHP. The fixings test date alignment only. They cannot certify a 17:00 quote.

## Rates, cash and rolls

- [Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates) nominal par yields use the H.15 overlap check in [Analogs](../../../analogs/rates.py). US30 has a break when constant maturity was suspended. Breakevens subtract the matching same-day [real par yields](../../../hybrid/us_inflation.py), in bp, starting 2 January 2003. No substitute maturity or holiday fill. Both curves are taken as public by evening.
- German Bundesbank Svensson and UK Bank of England nominal zeros are fitted rates. Japan uses the cash benchmark before July 2010, then the Ministry of Finance. Keep a business day for publication in Germany, Japan and the UK, including the UK year-end pause. The Australian RBA F2 batch is a Friday release covering marks at least two business days old, deferred on local holidays. No later observation fills a missing day.
- `_RANGE` indicates an archived government benchmark candle and `_CBOE` a yield index. Each is a separate series. The close time is uncertain. Do not attach a high or low to an official mark, use these for events, or count them as extra responses. Unit conversion for all yields is 100 bp per percentage point.
- Yahoo and pinned exchange archives supply local unadjusted daily bars. The Nifty and CSI 300 histories use the [C24 archives](https://github.com/mayank201181/Claudemacrotrades/blob/9565b1ed99593c02856414964d0bfcf63778697b/research/c24/code/markets_cash.py). Use CSI 300 from launch in April 2005. Check overlap before joining any prefix. The [C25 clock file](https://github.com/mayank201181/Claudemacrotrades/blob/67229f64175e53949064ba67393f031543ee02de/research/c25/config.py) identifies the additional venues and its [cash loader](https://github.com/mayank201181/Claudemacrotrades/blob/67229f64175e53949064ba67393f031543ee02de/research/c25/cash.py) dates the VIX definition break.
- COMEX GC, SI and HG are unadjusted Yahoo generics. Omit the whole increment spanning a possible switch, including the genuine market movement. Use the [expiry master](https://github.com/tradingview-dev/idc-expchains/blob/54cf73ce1e92fe1041d556ab96db3d8c36f2a4ce/expchains/comex_2_futures.csv) with the C32 business-day fallback. For gold from May 2020, change after the penultimate business day of January, March, May, July and November. The ledger lists 898 omissions. The final switches match dated OHLC and volume on all 19 GCG27 and 20 SIZ26 and HGZ26 sessions through 24 December, with no earlier match in the 65-bar check. Earlier generic switch dates remain estimates.

## Charges and reconstruction

Take the larger like-unit estimate in [C31](https://github.com/mayank201181/Claudemacrotrades/blob/bbdcb0a69eeeb47621f85adeb3a6f2a21cda634c/research/c31/markets/costs.csv) and [C32](https://github.com/mayank201181/Claudemacrotrades/blob/65ad3d107d51e7077e38ecf4d6c87c9c2107ebb2/research/c32/frozen.md). These are fixed round-trip hurdles, with no observed execution costs. [Hurst, Ooi and Pedersen, Exhibit B1](https://www.aqr.com/-/media/AQR/Documents/Insights/Journal-Article/AQR-JPM-Fall-2017.pdf) gives one-way 2003–16 estimates of 3 bp for currencies, 6 bp for equities, 10 bp for commodities and 1 bp of notional for bonds. Double these for the reference scale. Use C31's duration approximation for yields. The 5y and 10y breakeven hurdle is 2 bp for both legs together. Additional equity index allowances are 0.15–0.25%. Use 0.25 points for VIX. Earlier costs could be higher. [BIS Graph 2.1.1](https://www.bis.org/publications/foreign-exchange-markets-asia-pacific.pdf) and the [Federal Reserve study of Treasury spreads](https://www.federalreserve.gov/econres/notes/feds-notes/what-do-quoted-spreads-tell-us-about-machine-trading-market-stress-march-2020-20200925.html) give liquidity context.

The module uses [C32](https://github.com/mayank201181/Claudemacrotrades/tree/65ad3d107d51e7077e38ecf4d6c87c9c2107ebb2/research/c32) readers after digest checks, [C18 source pins](https://github.com/mayank201181/Claudemacrotrades/blob/5ebdd803ee0c5f39d6aea6764f5180e471320acc/research/c18/tables/sources.csv), main's [C13 hourly cut](../../c13/technical_prices.py), and the [Dukascopy guards](../../../hybrid/duka_guard.py). Run from the repository root with `WORK` outside the checkout. Exact replication requires the original responses because vendor windows roll and histories can be revised.

```sh
git fetch --no-tags origin 5ebdd803ee0c5f39d6aea6764f5180e471320acc bbdcb0a69eeeb47621f85adeb3a6f2a21cda634c 65ad3d107d51e7077e38ecf4d6c87c9c2107ebb2 7347b50e9ea982b251341c058608c93cbc1b2d0a
python -m research.c44.markets --work "$WORK" --fetch --ingest-only
python -m pytest -q research/c44/markets
python -m research.c44.markets --work "$WORK"
```

The final command alone also performs the label tests and exports the dimensionless market diagnostics. Its denominator uses the 21 previous valid daily changes, multiplied after averaging their absolute values by 1.2533. Floors are 0.04% for G10 FX, 0.10% for other currencies, indices and metals, 0.50 bp for yields and breakevens, and 0.10 points for VIX. FX, equity and metal moves are in log percent. Rates, breakevens and VIX use differences.

## Recorded label checks

In the [full diagnostics](../fx_check.csv) through 2018 only six of the 20 testable Yahoo daily close series align best at −1 weekday and 14 on the printed day. In 2019–26 all 20 align best at −1. CNH has no daily test in either period. The hourly 17:00 reconstruction aligns best on the printed day in all 21 later comparisons. Date labels therefore cannot be repaired with one sample-wide remapping. The hourly checks below include cross-derived INR and use the same overlap for each lead and lag within a row.

| Later sample | Daily n | Daily correlation −1 | Daily correlation 0 | Hourly n | Hourly correlation 0 |
|---|---:|---:|---:|---:|---:|
| USDNOK | 2,009 | 0.561 | −0.055 | 484 | 0.994 |
| USDCAD | 2,009 | 0.945 | 0.032 | 484 | 0.997 |
| USDINR | 1,872 | 0.666 | 0.126 | 223 | 0.805 |
| USDJPY | 2,009 | 0.935 | 0.036 | 484 | 0.999 |

The G10 reference is the OANDA close. INR is checked against the earlier Fed fixing. Its weaker agreement is material when interpreting a small sample.
