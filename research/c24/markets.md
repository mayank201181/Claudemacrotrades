# C24 market data and session clocks · 26 December 2026

The 56 requested markets supply **322,230 primary daily observations** through 24 December, before lookbacks and missing links. The 40,295 additional FX fixings are auxiliary. SOX adds 6,786 observations solely as a neighbour. The longest histories begin in January 2000. Intraday coverage is uneven. Of 691 MYR marks, 666 predate the 08:30 New York data window. Of 1,979 futures switches, 1,250 lack a verified pair of settlements.

- [Coverage](coverage.csv) counts all ingested sessions. Subtract the [auxiliary FX rows](fx_scope.csv) for the main sample. [Source segments](market_segments.csv) identify every break and its dates.
- [Close order](market_clocks.csv) gives each market's ordinary January and July UTC clocks, actual final session cut, assumed first availability and latest observation usable by 24 December at 22:00 UTC. The final availability column can fall after the snapshot. The code uses the IANA zone and date on every row. The summary uses the mode of the last 300 sessions.
- [Receipts](market_receipts.csv) give the 414 public responses, UTC retrieval times and SHA-256 digests. [Cross-checks](market_checks.csv) compare same-date levels. Error is absolute basis points of yield or 10,000 times the absolute price discrepancy divided by the absolute reference price. Cross-checks identify source and unit mismatches. Two redistributors can share the same upstream observation.
- The 362,525 target records include 265,439 usable OHLC candles. US2Y, DE2Y, DE10Y, GB10Y, JP10Y, AU10Y, USDIDR and USDMYR have closes only. Some other markets have very few complete candles. Bounds must be ordered and bracket both open and close. No synthetic range is assigned to a fixing, a flat quote or a currency triangulation.
- Dates are local session labels. Duplicate normalized dates, weekends and dates beyond 24 December are excluded. A repeated flat quote with no volume is discarded on Yahoo daily feeds. Legitimate repeated official observations are kept. A source change or a gap over 20 calendar days invalidates the combining return.

## FX

The primary filter is `zone == "America/New_York"` and `cut == "17:00"`. It retains 96,721 rows, including 93,906 in strict NY-close segments and 2,815 in the last-active-quote segments below. The four last-active-quote pairs can miss late news. Dollar direction follows each ticker.

1. Early EURUSD and USDJPY use C18 MT5 minute stamps, broker time minus seven hours. Other early histories use UTC QHS4 minutes converted to New York. A day needs more than one minute record and a final print in the 16:00 hour. OANDA's daily start must convert to 17:00 New York. The close belongs to the following local date. Active OANDA data span dealer gaps, including NZD through 2009.
2. For Dukascopy bid hours, the close is the end of the actual 16:00–17:00 New York bar. C23's range check requires 24 active hours and rejects isolated extreme wicks. [Parity repairs](fx_parity.csv) use the actual route nearest the median when three simultaneous paths agree within 15 bp and the direct quote is absent or off by over 50 bp. C23 favours the agreeing EUR route for CNH. No future bar is used.
3. Yahoo hourly data start on 12 March 2024 in this capture. KRW, THB and TWD require the active terminal hour. BRL has 697 direct and 18 corroborated cross closes since that date, plus 1,474 Dukascopy sessions from March 2007 through December 2012. Cross routes use EUR, GBP, AUD, JPY or SGD with the same terminal-hour rule and at least three within 15 bp of the median.
4. For INR, IDR, MYR and PHP, use the last non-flat direct hourly quote available at 17:00, within the same session and at most 16 completed hours old. No quote carries through an empty day. Age is measured from the end of the last active hour, so the last tick may be up to an hour older. All four segments are excluded from the strict series. [Strict alternatives](fx_ny_coverage.csv) use terminal-hour direct or corroborated crosses with a break at every missing scheduled day. Their longest runs are 68, 9, 16 and 95 sessions respectively. The middle two cannot sustain a continuous 21-session scale.
5. [Excluded fixings](fx_scope.csv) span the histories through 11 March 2024 for KRW, INR, IDR, MYR, PHP and TWD. Both BRL fixing stretches are excluded, through 12 March 2007 and from 2 January 2013 through 11 March 2024. ECB local-currency and USD references against EUR use a common 14:10 Frankfurt fixing and a 16:15 publication assumption. Fed H.10 TWD uses noon New York and a conservative ten-calendar-day lag. The MYR peg is excluded through 21 July 2005. C23 also quarantined 11 February 2000 in BRL after an H.10 discrepancy.

[Observed quote ages](fx_asof.csv) show the exposure to stale data. Counts below cover all observed sessions, independent of any scheduled event. A quote ending by 14:00 cannot be relied on to capture the Fed statement.

| Pair | Sessions | Terminal hour active | Ended before 08:30 NY | Ended by 14:00 NY | Age on 24 Dec, hours |
| --- | ---: | ---: | ---: | ---: | ---: |
| INR | 722 | 257 | 82 | 349 | 8 |
| IDR | 680 | 116 | 174 | 384 | 5 |
| MYR | 691 | 4 | 666 | 679 | 12 |
| PHP | 722 | 276 | 83 | 327 | 1 |

**Yahoo daily date test.** For each labelled daily close, compare the preceding, same and next observation of an independent archive on common dates. Both adjacent observations must lie within seven calendar days. [Median absolute differences](fx_clock.csv) favour the previous observation for 18 pairs and the same observation for BRL and MXN. For EURUSD against Dukascopy the three errors are 6.19, 17.05 and 39.27 bp. IDR against ECB is much less distinct at 22.41, 22.66 and 34.84 bp. Fixings and NY cuts differ economically. USDCNH daily history returned HTTP 422. The test diagnoses date risk only. No Yahoo daily FX series enters any market tape.

## Yields and cash markets

Yields are in basis points. The economic date labels the movement. The availability lag is an integer number of **calendar days on each row**, derived from the local business calendar before conversion to UTC. The clock represents a benchmark convention. Historical first dissemination and all revisions cannot be recovered from current public histories.

| Series | Economic measure and ordinary local cut | Availability assumption |
| --- | --- | --- |
| US2Y | [Treasury par](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology) around 15:30 New York, 14:00 on early days, checked against H.15 | 18:00 same day |
| US5Y, US10Y, US30Y | Cboe yield indices via Yahoo FVX, TNX, TYX, quoted in percent and multiplied by 100. Median absolute differences from Treasury par are 0.8, 0.9 and 0.5 bp. Exclude the 30-year suspension 19 February 2002 through 8 February 2006 | 16:00 New York, 15:00 on early days |
| DE2Y, DE10Y | Bundesbank BBSIS Federal Svensson zero yields, noon Berlin estimate. The [public mirror](https://github.com/TerryJDeveau/ratesplot/tree/d4c4c7ef9e37a47d0aaf4eeed2cdfefbcffae3ab/ratesplot/data/bbk) agrees on every one of 6,843 overlapping dates per tenor with the earlier BBSIS archive. BBSSY current-issue medians differ by 2 and 6 bp | Next German business day 17:00. Last observation 23 December |
| GB10Y | BoE IADB IUDMNPY nominal 10-year par, 16:30 London. All 6,814 rows match the [archived series](https://github.com/TerryJDeveau/ratesplot/blob/d4c4c7ef9e37a47d0aaf4eeed2cdfefbcffae3ab/ratesplot/data/boe/IUDMNPY.csv). The semiannual reconstruction from spot discount factors differs by 0.895 bp at the median and 5.861 bp at the 95th percentile. Use the directly published par throughout | Two UK business days at 18:00. Last observation 17 December, during the [publication pause](https://www.bankofengland.co.uk/statistics/yield-curves) |
| JP10Y | MoF constant maturity, 15:00 Tokyo | Next business day 10:00, half an hour after the [target](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm) |
| AU10Y | RBA F2 FCMYGBAG10D, 17:00 Sydney | [Friday release](https://www.rba.gov.au/statistics/tables/frequency-statistical-releases.html) through two business days earlier, allow until 15:00. Roll public holidays forward. Last observation 16 December |

The BoE's following-day noon target is for curve workbooks. The database par series appeared later in public snapshots. The [17 December](https://github.com/TerryJDeveau/ratesplot/blob/6eddc6f53d5500f87abe9f77a726d4f98574c95e/ratesplot/data/boe/IUDMNPY.csv), [18 December](https://github.com/TerryJDeveau/ratesplot/blob/c63078eae41ad5517550fa223480a1df3690cd62/ratesplot/data/boe/IUDMNPY.csv) and [21 December](https://github.com/TerryJDeveau/ratesplot/blob/cbc3153c22703143349c00f7612ad265f9ed8c52/ratesplot/data/boe/IUDMNPY.csv) copies ended on 15, 16 and 17 December. This supports the conservative convention without establishing historical release times.

Cash benchmarks use unadjusted index closes and `exchange_calendars` with ordinary fallback times and auction buffers in [the loader](code/markets_cash.py). Historical holidays and auction timestamps are estimates where the calendar lacks coverage. VIX uses 16:15 New York, 13:15 on US half-days. The 24 December Yahoo metadata agree with 13:15. STI uses 12:10 Singapore that day. DAX is the standard performance index. SX5E history starts 30 March 2007. TOPIX starts 1 April 2004, with Yahoo Japan close-only updates after 15 September 2026. CSI 300 starts on 8 April 2005 at launch. The current archive agrees on all 99 close overlaps. Nifty's early archive connects to Yahoo NSEI in September 2007.

## Futures

[All 1,979 switch dates](roll_days.csv) distinguish the prospective calendar from the actual day handled. Only the [calendar rules](code/markets_rolls.py) may mark a future roll. WTI uses the third US business day before the 25th, moving a non-business 25th back first. Gas uses the third US business day before delivery, TTF the second UK working day. Brent follows the C23 prior-month rule through January 2016 and month-end thereafter, with a December exception. Silver, copper and earlier gold use nearby monthly contracts. From the May 2020 switch gold uses the last session of January, March, May, July and November. US and UK regular holidays approximate exchange calendars. Historical generic switches can differ from these estimates.

| Market | Matched prior settlements | Omitted switches |
| --- | ---: | ---: |
| Brent | 145 | 178 |
| WTI | 288 | 36 |
| US natural gas | 286 | 37 |
| TTF | 1 | 109 |
| Gold | 1 | 268 |
| Silver | 7 | 308 |
| Copper | 1 | 314 |

- **729 dated pairs** use the incoming contract's prior settlement as the comparison point. EIA nearby and second contracts supply 572 WTI and gas links through 5 April 2024. A Yahoo candle attaches to an EIA close only if the difference is within roughly half a tick. Negative WTI is retained.
- The [PST multiple-price archive](https://github.com/pst-group/pysystemtrade/tree/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv) gives 144 dated Brent pairs through 2011. Use C18's corrected nearby IDs during the December 2002 and August 2003 gaps. Later archive legs can be deferred. Metals require a unique exact match within 0.0001 on both sides, increasing delivery month and the incoming price on the prior date. Six silver pairs pass.
- [The latest seven changes](roll_checks.csv) have matching OHLC and volume on every observation of the new front, with a prior settlement on the dated leg. Expired Yahoo tickers are generally unavailable. A spot check of one recent change per market cannot validate the earlier calendar.
- **1,250 unlinked switches** omit the change entirely. Start a new segment and neutralize the discontinuity in level features by offsetting that day's entire gap. This loses real price movement too. An incoming opening print can be hours late, as documented in [C23's silver correction](https://github.com/mayank201181/Claudemacrotrades/blob/b4c4555ac7683de6496729f564091696234231bc/research/c23/data_correction.md). No partial opening-to-settlement move enters the daily sample. Tests requiring an observed switch-day movement therefore have thin or missing coverage in these markets.
- Use the New York **trade date** for Yahoo futures. The [settlement window estimates](../../analogs/markets.py) are 14:30 NY for oil and US gas, 13:30 gold, 13:25 silver, 13:00 copper. See [C07's cited exchange procedures](../c07/g7/README.md). Dutch TTF is the NYMEX calendar-month financial contract, estimated at 16:30 London. Short sessions use 12:30 in the respective zone. Exact historical dissemination times and all holiday overrides are unavailable. Vendor last-trade timestamps can be later than settlement. Futures high and low can include later trades, so range information from the completed candle must wait one session.

## Reproduction

Use Python 3.12 and the project dependencies including pandas 2.2.3, NumPy 2.3.5, exchange-calendars 4.13.4, pyarrow 20.0.0 and zstandard 0.25.0. From the repository root, with the work directory outside the checkout, fetch the two public loader revisions if absent.

```sh
git fetch origin astra/c18-layered-dollar-20261226 astra/c23-time-at-extreme-20261226
python research/c24/code/markets.py
python research/c24/code/markets_verify.py
python -m pytest -q research/c24/code/markets_test.py
```

[The loader](code/markets_io.py) extracts only three C23 readers at `b4c4555ac7683de6496729f564091696234231bc` and the C18 source manifest at `5ebdd803ee0c5f39d6aea6764f5180e471320acc`. `C24_WORK` points to external storage. Use `markets.py --offline` with the original cache for exact replay. Availability of historical Yahoo hourly windows and expired futures changes over time. A fresh download can differ or fail. Run `markets_verify.py` against the preserved manifests before rebuilding to check the original files. No raw levels or OHLC tapes are checked in.
