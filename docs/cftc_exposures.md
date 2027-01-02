# CFTC exposure measures

The CFTC tab opens with Treasury risk and aggregate USD for the selected participant. The options wedge expands across all five groups for each displayed market. Since 2 January 2027 `usd` and `ust`, like the table and chart, count futures and options combined (futures-only net plus the verified wedge, options by their delta). `usd_fut` and `ust_fut` hold futures only for comparison. A contract without a verified options leg is missing from the main figure, never counted as futures only. These are exposures. Basis hedges, valuation moves and changes in trader classification can materially affect them.

## Dates and coverage

- The writer adds `meta.exposures` to `cftc.json` only for the expected public release. Its `d` and `from` are position dates. Every change subtracts the earlier value at its own valuation. This includes revaluation even when the net contract count is unchanged.
- Before 14 December 2026 compare Tuesday to Tuesday. The inaugural Monday 14 and Wednesday 16 December reports use the final Tuesday 8 December, explicitly labelled as transitions. Then use exactly seven days, Monday to Monday or Wednesday to Wednesday. A missing Monday never becomes a Wednesday. [CFTC publication schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm) and holiday exceptions are in `cftc_live/schedule.py`.
- Each current row must match the board date. Both dates need the same market code, report, category and units. The futures-only counts, OI and applicable spreading counts must also agree with the dedicated futures feed. The CFTC's [TFF](https://publicreporting.cftc.gov/api/views/udgc-27he.json), [Disaggregated](https://publicreporting.cftc.gov/api/views/rxbv-e226.json) and [Legacy](https://publicreporting.cftc.gov/api/views/srt6-5q2f.json) datasets carry both `FutOnly` and `Combined` rows. A conflicting revision invalidates that cut.
- A missing cut, unverified contract size, failed source or unusable quote leaves a dash for the affected comparison. Genuine zero positions and wedges remain zero. The tab and digest withhold the exposure figures at the next scheduled release. The core futures publication is independent of these additional requests.

## Treasury futures

**DV01 is an estimate.** COT aggregates delivery months. It does not identify a single cheapest-to-deliver (CTD) issue. Use the first whole half-year maturity inside each [CME deliverable range](https://www.cmegroup.com/articles/2024/calculating-us-treasury-futures-conversion-factors.html) as a reproducible short-end proxy. The CFTC `contract_units` field verifies each face amount.

| Future | Face USD | Proxy term |
| --- | ---: | ---: |
| UST2 | 200,000 | 2y |
| UST5 | 100,000 | 4½y |
| UST10 | 100,000 | 6½y |
| ULTRA10 | 100,000 | 9½y |
| BOND | 100,000 | 15y |
| ULTRA | 100,000 | 25y |

For each position date, linearly interpolate the [US Treasury daily par curve](https://home.treasury.gov/resource-center/data-chart-center/interest-rates) between adjacent nodes. Set the synthetic coupon to that yield rounded to the nearest ⅛ percentage point. Use semiannual discounting at a coupon boundary. Hold this coupon fixed for both bumps. The model conversion factor is the same instrument's price per dollar of face at 6% yield, rounded to four decimals.

Following [CME's DV01 method](https://www.cmegroup.com/trading/interest-rates/files/Calculating_the_Dollar_Value_of_a_Basis_Point.pdf), contract DV01 equals face times half the price difference between a one-basis-point fall and rise, divided by the model conversion factor. Multiply by signed net contracts. A positive value gains if yields fall. Sum only across all six valid tenors. Divide dollar DV01 by that date's UST10 contract DV01 for **TY equivalents**. One TY represents the classic note future with the 6½y proxy. A 10-year par bond has a different duration.

The proxy can diverge materially as the basket, CTD, financing or roll changes. It omits delivery optionality and cash offsets. A large leveraged-fund futures short can hedge long cash bonds.

`ust[group][key]` stores `dv01` and `dv01_chg` in USD/bp, `ty` and `ty_chg` in equivalent contracts. The tab scales them to millions of dollars and thousands of TY contracts. Totals use unrounded values.

## Options wedge

`wedge[key][group].net` equals combined long less short, minus futures-only long less short. Its `chg` is the difference in that wedge between the two cuts. [CFTC explanatory notes](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ExplanatoryNotes/index.htm) describe exchange-supplied option deltas. Units are futures-equivalent contracts. Spreading cancels. The two OI figures normally differ. Long calls and short puts add positive delta. Reporting thresholds and reclassification can also move the wedge. Never add Legacy and TFF or Disaggregated categories together.

## USD baskets

Positive means long USD. For each foreign-currency contract, multiply **minus** net contracts by the foreign face amount and USD per unit. Use the exact 16:00–17:00 New York [Yahoo hourly FX](https://query1.finance.yahoo.com/v8/finance/chart/EURUSD=X?interval=1h&range=1mo) close of each report date. Check symbol, quote currency, granularity, completeness and OHLC bounds. A duplicate, absent or fully flat closing hour is unverified. There is no carry or daily-bar fallback.

| Basket | Foreign units per contract | Spot convention |
| --- | --- | --- |
| G10 | EUR 125,000 · GBP 62,500 · AUD 100,000 · NZD 100,000 | Multiply by CCY/USD |
| G10 | JPY 12,500,000 · CHF 125,000 · CAD 100,000 | Divide by USD/CCY |
| EM | MXN 500,000 · BRL 100,000 · ZAR 500,000 | Divide by USD/CCY |

Use the ten individual CME currencies on this tab. DXY overlaps the G10 legs and is excluded. The fixed seven- and three-currency baskets each require complete coverage on both dates. If one fails, only the other can still print. `usd[group][basket]` stores `usd` and `chg` in dollars, shown in billions. The `missing` list names affected currencies. Spot valuation approximates notional across contract months.

## Publication and checks

The writer retains only derived comparisons. No FX or yield history is serialized. The five readers get the same compact leveraged-funds USD and Treasury totals plus fixed EUR, JPY and UST10 wedge examples through `scripts/deskpack/deskpack.py` and bundle section 2g. These examples avoid ranking unlike contract sizes.

Run the offline checks with `python -m pytest -q --import-mode=importlib tests/test_c17_exposures.py scripts/bundle/test_c17_idea6.py` and `node --test tests/c17_exposures.test.cjs`. For a public replay, set `OUT` to a scratch directory outside the checkout and run the following commands.

```sh
python -m research.c07.g7.spot --out "$OUT/cftc"
C07_COT="$OUT/cftc/cftc.json" node --test tests/c17_exposures.test.cjs
```
