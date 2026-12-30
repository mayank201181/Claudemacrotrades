# Independent checks on five C29 figures

I reconstructed these figures before seeing the main implementation or its results. I used the four event CSVs for timing and eligibility, plus the public snapshots for prices and corporate terms. This independently checks the return calculations and one payment. The historical event inventories themselves are shared inputs.

## TSMC · 7 January 2027

The gross cash attributable to foreign and mainland investors is **NT$122,297,832,761.60**. This estimates entitlement before tax, retention or hedging. Actual currency conversion is unobserved.

- TSMC’s [3Q26 presentation, slide 11](https://raw.githubusercontent.com/mohammedelmejrab/omnistream/f5f5959bf0db5020c6fca04eafd16cd20f79fdf1/data/real/real-v2/raw/edgar-tsmc/6aa56fbfb6a569b65ccdb4dd6c852027a0c8e787350141d7a6b176019c433d0e.html#L76) confirms the 11 August approval, 10 December ex-date, 16 December record date and 7 January payment.
- The [25 November TWSE issuer notice](https://github.com/ShuChun2024/tw-stock-tracker/blob/541feb46e7dac6cbe0d2170ee97e14171013ecd7/events.json#L1456), published on 26 November, left the gross at NT$181,526,590,469 and revised DPS to NT$7.00000137. The [FinMind schedule, row 111](https://github.com/wenchiehlee/Python-Actions.FinMind/blob/da3f777581e414b295486fb552c71c87ac47f3db/data/stage1_raw/raw_dividend_schedule.csv#L111) agrees on the ex-date, payment and revised DPS.
- [TWSE record-date holdings](https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS?date=20261216&selectType=ALLBUT0999&response=json), code 2330, give 17,471,115,532 shares out of 25,932,364,970. I multiplied gross by this exact ratio. The ten-decimal CSV fraction adds NT$7.83. Multiplying foreign shares by the eight-decimal DPS gives NT$122,297,832,659.43, lower by NT$102.18.

## Signed event averages

Each cell shows mean bp and strictly positive dates / eligible dates. Ties stay in the denominator. Both endpoints must be on the same side of 1 January 2019 for a split. No eligible date straddles the boundary.

| Event and positive direction | All dates | Through 2018 | 2019 onward |
| --- | ---: | ---: | ---: |
| Taiwan dividend, TWD weaker | +1.312757 · 525/1,069 | +0.963098 · 151/315 | +1.458835 · 374/754 |
| US month-end extension, 10Y rally | +1.363354 · 177/322 | +1.537445 · 131/227 | +0.947368 · 46/95 |
| First GSCI roll day, WTI front spread narrower | +9.583156 · 151/239 | +10.119321 · 112/175 | +8.117081 · 39/64 |
| G10 follows US equity sign, original price filters | +3.295347 · 116/186 | +5.390420 · 81/122 | −0.698386 · 35/64 |
| Same G10 dates, also require positive bar volume | +3.289218 · 116/186 | +5.381076 · 81/122 | −0.698386 · 35/64 |

The input window runs from 1 January 2000 through 24 December 2026. Daily events move forward at most seven calendar days to the first session. I required 21 consecutive valid prior moves and the event move, with no fills, then weighted each eligible session equally.

- **Taiwan.** [Fed H.10](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip) has 6,761 actual daily FX sessions through 18 December 2026. For each payment I used the log change in TWD per USD from the previous noon to the event noon. Of 5,631 rows, 1,530 lacked eligible knowledge status and 34 missed the strict pre-entry cutoff. The 4,067 eligible rows include 44 moved forward.
- **US rates.** The [Treasury par curve archives](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives) contain 6,748 numeric ten-year observations. January 2000 alone failed the lookback out of 323 scheduled extensions. A one-basis-point yield fall scores +1.
- **WTI.** [EIA Data 1](https://www.eia.gov/dnav/pet/xls/PET_PRI_FUT_S1_D.xls) has 6,050 front-contract observations through 5 April 2024. Of 324 scheduled first legs, 32 fell after the last quote and 53 lacked a complete window. Spread narrowing is scaled by the absolute previous front price. Immediately after expiry the comparison uses the previous second and third contracts and the previous second price. Integer cents give 16 ties. Binary subtraction would score five ties as wins, on 7 November 2011, 9 April and 9 July 2012, 7 April 2016 and 5 May 2017.
- **G10.** For non-quarter month-ends I matched 62 Dukascopy BID hourly pages to the 15:00–16:00 Europe/London bar, with local DST. The signal uses the sign of the [S&P 500 price change](https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?interval=1d&period1=946684800&period2=1798156800) from the last close before the month to the latest close through the previous FX day. A rising index implies a long foreign-currency basket. Of 1,944 scheduled currency dates, 1,614 met the original history requirement. I averaged available currencies within each date first. All nine were available on 134 of 186 dates. The first eligible date was 29 August 2003.
- **Volume reconciliation.** After the original blind run, I repeated the test requiring reported volume above zero throughout the 22-bar window. The [AUD/USD bar on 22 January 2010](https://freeserv.dukascopy.com/2.0/index.php?path=chart%2Fjson3&instrument=AUD%2FUSD&offer_side=BID&interval=1HOUR&time_direction=P&last_update=1358773199000&limit=30000&splits=true&stocks=true&jsonp=a45) had different opening and closing prices with zero reported volume. This removes AUD on 29 January, leaving six currencies on that date and 1,613 eligible currency dates in total. The pooled mean falls by 0.006128 bp. No hit count or post-2018 observation changes.

## Reproduction

[blind.py](blind.py) takes the public cache root as its only positional argument. I ran Python 3.12 with xlrd 2.0.1 and system time-zone data. [blind.json](blind.json) records unrounded aggregates, input counts and source hashes. No prices are stored here.

```sh
python3 research/c29/audit/blind.py "$C29_RAW_ROOT" > /tmp/c29-blind.json
diff -u research/c29/audit/blind.json /tmp/c29-blind.json
```

The cache root contains `source/raw/<host>/<sha256 of URL>` with matching `.json` metadata, `yahoo/2026-12-24/%5EGSPC-1d.json.gz` and four files under `dividends/` named in the script. The Yahoo hash covers decompressed bytes. The Dukascopy digest covers sorted URL and payload-hash pairs, separated by a tab and terminated with LF. The script runs offline. Updating a source vintage can change the comparison.
