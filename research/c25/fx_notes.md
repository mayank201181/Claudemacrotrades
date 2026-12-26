# FX clocks and data lineage

The study separates a New York close from a quote merely available by then. All dates below are **session end dates**, including Monday for Sunday evening. Inputs were retrieved on 26 December 2026 UTC. Christmas Day was excluded. [The loader](fx.py) keeps a URL, retrieval time, SHA-256 and coverage for every request in the external cache. No Yahoo daily close enters an outcome, match, denominator or screen.

## What can be observed

| Currencies against USD | First NY 17:00 observation | Source before 2005 | Source from 2005 through November 2026 | December 2026 |
|---|---|---|---|---|
| EUR, JPY | 3 Jan 2000 | MT5 minutes | OANDA | Dukascopy BID |
| GBP, CHF, AUD, NZD, CAD | 3 Jan 2000 | FXCM MT4 minutes | OANDA | Dukascopy BID |
| NOK, SEK | 4 Aug 2003 | ECB, then Dukascopy BID | OANDA | Dukascopy BID |
| SGD | 16 Nov 2004 | ECB, then Dukascopy BID | OANDA | Dukascopy BID |
| MXN, ZAR | 3 Jan 2005 | ECB | OANDA | Dukascopy BID |
| THB | 3 Jan 2005 | ECB | OANDA | Yahoo hourly |
| CNH | 7 Feb 2011 | None | OANDA from launch of the archive | Dukascopy BID |
| KRW, BRL | 13 Mar 2024 | ECB | ECB through 12 Mar 2024, then Yahoo hourly | Yahoo hourly |
| TWD | 13 Mar 2024 | Fed H.10 | H.10 through 12 Mar 2024, then Yahoo hourly | Yahoo hourly |
| INR, IDR, MYR, PHP | No sustained series | ECB where available | ECB through 12 Mar 2024, then Yahoo within-session proxy | Same proxy |

- EUR, GBP, AUD and NZD are USD per foreign currency. All other pairs are foreign currency per USD. These are spot observations, including indicative prices in controlled markets. Offshore forward or NDF execution can differ substantially.
- Across 17 pairs, 90,101 observations have a NY 17:00 close, 90,035 have an open and 90,019 have both extrema. Across all proxy segments there are 51,573 closes, 2,880 opens and 2,723 pairs of extrema. Each count refers to coverage before any outcome or matching requirements. The latest usable date is 24 December except for BRL on 23 December.
- On the four sparse pairs the clock for bucket completion is 17:00 NY. The final **observed** bar can be hours earlier. The cache records its end and the gap to the cut. For 24 December the gaps in whole hours were INR 8, IDR 5, MYR 12 and PHP 1. Treat the entire sparse segment as a proxy even when the last hour traded. Neither a flat carried quote nor a high or low from another feed can complete a candle.
- [ECB](https://data-api.ecb.europa.eu/service/data/EXR/D.USD+IDR+MYR+KRW+INR+PHP+THB+BRL+MXN+ZAR+SGD+NOK+SEK.EUR.SP00.A?startPeriod=1999-01-01&endPeriod=2026-12-24&format=csvdata) means the ratio of synchronous local-per-EUR and USD-per-EUR references. Use 16:00 Brussels as the reference publication clock. [Fed H.10](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip) is a noon New York observation. The weekly release comes later. These are historical fixing comparisons only, without a contemporaneous execution claim. Drop the C23 suspect BRL reference on 11 February 2000 and begin MYR on 22 July 2005 after the fixed regime. Neither fixing supplies intraday fields.

## Assembly rules

1. Use the pinned [C18 public archive inventory](https://github.com/mayank201181/Claudemacrotrades/blob/5ebdd803ee0c5f39d6aea6764f5180e471320acc/research/c18/tables/sources.csv) and its [minute and OANDA decoders](https://github.com/mayank201181/Claudemacrotrades/blob/5ebdd803ee0c5f39d6aea6764f5180e471320acc/research/c18/code/feeds.py). The same public archive also supplies [MXN](https://github.com/bunqii/OANDA_USDMXN_USDMXN/tree/bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c/D) and [ZAR](https://github.com/bunqii/OANDA_USDZAR_USDZAR/tree/03b2ab93582b9fd395e7335fe1068962b21bf928/D). OANDA daily timestamps are interval **starts**. Require 17:00 NY, advance one local date and discard weekends, zero volume and flat or impossible candles. Pre-2005 collapsed candles do not qualify.
2. For MT4 use numeric UTC minutes only and convert to New York with historical daylight saving. For the MT5 archive use the C18 broker wall time convention of New York plus seven hours. Require an observation in the hour ending at 17:00. Require the opening hour and at least 18 distinct hours for bounds. Allow the first active Sunday quote at 18:00 NY in the early minute archives. Their timestamp convention and coverage are less certain than current broker data.
3. Use [C23 hourly paging and clock logic](https://github.com/mayank201181/Claudemacrotrades/blob/b4c4555ac7683de6496729f564091696234231bc/research/c23/code/source_fetch.py), the [main quote checks](../../hybrid/duka_guard.py) and [C13 NY terminal-hour detector](../c13/technical_prices.py). Require a valid 16:00–17:00 NY bar for NY closes. For round-the-clock hourly sources require a 17:00 start for the open and all 24 active hours for bounds. The December join preserves the NY clock but crosses suppliers. A switch from broker mid or indicative quotes to bids can introduce small differences.
4. For limited-hour markets take the first and last active bars inside the same NY session. Require two active hours for the open and six for bounds. For sparse proxies only, a changed single-price hourly quote counts. A repeated flat hour never counts. Without an active hour drop the session. These bounds are observed extrema and can miss trades between updates. As in C23, suppress both bounds on a wick more than 2% beyond the hourly body and more than 25 bp beyond the prior hour's extreme.
5. Reset windows on clock changes and gaps over seven days. For hourly and NY series also reset on a missing FX weekday, except global closures and absent local holidays for THB, BRL, KRW, TWD and the four sparse currencies. Local holiday calendars excuse missing days only. Keep actual records when present. Never fill gaps. Global closures use [main](../../technicals/feeds.py) and C18 (1 January, 25 December, 26 December 2016 and 2022, 2 January 2017).

## Independent dating check

[fx_dating.csv](fx_dating.csv) compares each Yahoo labelled day with an independent source on the preceding weekday, the same weekday and the next weekday, separately through 2018 and from 2019. Use the exchange timezone from the Yahoo daily metadata. Use exactly the dates with all three reference observations, measuring median absolute log price discrepancies in bp. Mark fewer than 20 comparisons insufficient. A minimum in the **previous** column means the Yahoo label is consistent with a prior-day observation. The test does not assert exact equality between clocks. CNH has no usable daily Yahoo history in this fetch.

The second comparison uses actual Yahoo hourly timestamps. The third checks the early MT4, MT5 and Dukascopy sessions against H.10. The primary independent reference is NY OANDA where available, otherwise Fed noon or the ECB reference. A reference at a different clock checks the likely trading date, with weaker identification when a large move occurs after that fixing. No price is shifted by the result.

Further source checks on 26 December found no longer continuous NY 17:00 archive for KRW, TWD or BRL. The Dukascopy [KRW](https://datafeed.dukascopy.com/datafeed/USDKRW/2022/05/BID_candles_hour_1.bi5) and [TWD](https://datafeed.dukascopy.com/datafeed/USDTWD/2022/05/BID_candles_hour_1.bi5) monthly files sampled in June 2008, 2013, 2019, 2022, 2025 and 2026 returned 404. The [BRL archive](https://datafeed.dukascopy.com/datafeed/USDBRL/2022/05/BID_candles_hour_1.bi5) was fragmented through 2012 with no active volume in later June checks. The [FBS demo archive](https://github.com/Hackathon-Trainee-FEA-dev/usdbrl-round-numbers/blob/4448cb9abc62ac801997e6ad686f1911dbc19f4d/data/raw/usdbrl_m1_fbs_demo.csv) begins only in July 2025.

## Replay

Use Python 3.12 with the repository's Python environment plus pyarrow 27.0.0 and zstandard 0.26.0. Fetch the cited C18 revision into the local Git object store first. Run `python research/c25/fx.py --audit`. With a retained cache add `--offline`. Set `C25_CACHE` outside the repository. Under its `fx/` directory, `bars.csv.gz` carries one row per market and session, `quality` distinguishes `ny17` and `proxy`, and `break_before` restarts windows. The Yahoo hourly endpoint is a rolling window. Once its March 2024 observations expire, exact replay requires the original cache. Later retrievals can also reflect vendor revisions. No prices are published here.
