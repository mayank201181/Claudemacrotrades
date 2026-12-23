# C17 C1 · Real yields, breakevens and USD swap spreads

Technicals → Rates carries three close-only rows. The Drivers dollar box shows the 10Y nominal change as real yield change plus breakeven change. Breakevens include inflation risk and liquidity premia. The existing dollar regime classification is unchanged. Both views and the section 4 desk-pack line read the same dated Technicals release. Bundle section 2g embeds that line once.

## Data and cuts

| Series | Construction | Observation clock |
| --- | --- | --- |
| DFII10 | [FRED 10Y TIPS real](https://fred.stlouisfed.org/series/DFII10) | US Treasury indicative bids near 15:30 New York. Use completed observations after the desk's 17:00 New York cut. |
| T10YIE | [FRED 10Y breakeven](https://fred.stlouisfed.org/series/T10YIE), DGS10 less DFII10 | Same-date, same-tenor constant maturities. FRED releases can arrive at different times. |
| USD5YSPREAD | [DTCC CFTC rates](https://pddata.dtcc.com/ppd/cftcdashboard) 5Y SOFR OIS close less [US Treasury 5Y par](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve) | Same New York date, different intraday cuts. This is an indicative spread. The swap close is the median of the trades from 15:00 to 17:00 New York (`technicals/data_notes.md`). |
| US History REAL / BE | Treasury real par and same-day par nominal minus par real at 5, 7, 10, 20 and 30Y | US Treasury daily archives. No filling across gaps in historical maturities. |
| UK History REAL / BE | [BoE government liability curves](https://www.bankofengland.co.uk/statistics/yield-curves) at 3, 5, 7, 10, 15, 20 and 25Y where observed | London close, normally published the next UK business day at noon. History applies the BoE holiday schedule separately from market age. |

- Use the two FRED observations together. When either is missing, use a complete [Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives) pair with the same definitions. Omit conflicting dates. The source label identifies the end date. Changes compare the same definitions across both sources.
- The A54 contract gate requires a 4.75–5.25 year term and a spot start from trade date through three SOFR business days. Weights use disclosed notional, with capped reports at the published floor. Require three qualifying trades on the day and qualifying sessions on at least 80% of the trailing year. No overnight-rate proxy, interpolation or dealer-close inference.
- New York day D closes at 17:00, inside UTC report D, which DTCC posts shortly after 00:00 UTC on D+1. A run before that hour has the spread one session behind Treasury. Both labels are visible. The same-close ranking uses the cash clock. The desk pack labels stale rows in New York calendar days, while the dashboard counts trading sessions. Missing trades, Treasury observations and incomplete UTC reports cannot advance the date.
- UK GLC Real and GLC Inflation use **spot** sheets in the daily archives and the latest workbook. Rates are continuously compounded, annualised, and linked to UK RPI. The [BoE methodology](https://www.bankofengland.co.uk/statistics/yield-curves/terminology-and-concepts) describes the matched nominal less real identity. The 40Y extension concerns nominal gilts. UK real and inflation panels stop at 25Y. Missing cells remain blank.
- History curve nodes use percentage points. Existing 10Y benchmark IDs and Technicals use basis points. Convert once. The weekly and monthly changes compare exactly 5 and 21 prior scheduled US bond sessions. No earlier substitute can stand in for a missing base. A genuine zero is a reading.
- The private vault holds the dated observations and replay snapshots. The additive `rate_move` object in `indicators.json` permits dates, source, expiry, changes and the derived 5Y spread when a comparison exists. It excludes outright yields, trade coupons, price histories and OHLC arrays. A missing or invalid snapshot withholds the context. No new release job, secret or schedule is required.

## Verification

Run the public-source check from the repository root. It prints dates and counts and writes no data files.

```sh
python -m research.c17.check_real_rates --through 2026-12-18
python -m pytest --import-mode=importlib -q tests/test_c17_idea1.py scripts/bundle/test_c17_idea1.py
node --test tests/c17_idea1.cjs tests/history_curves.cjs
```

On 19 December 2026, Treasury supplied 27,799 same-date tenor observations through 18 December. [Fed H.15](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip) ended on 17 December. All 27,794 overlapping real and breakeven pairs matched exactly, including 5,994 shared 10Y dates. The five latest Treasury-only points lay outside that check. The five-year breakeven history contained one true zero and 57 negatives.

Direct FRED downloads returned HTTP 503 and the BoE and DTCC downloads returned HTTP 403 from the verification environment. FRED pairs, UK archive schemas and the A54 tape were exercised with deterministic fixtures. A live end-to-end check of those three paths remains outstanding. Treasury fallback, signed calculations, private replay, release audits and mobile views were exercised locally.

### Trend boundary

Trend keeps its previous rates cohort. The three new Technicals rows serve the
rates comparison in Drivers. Adding them to Trend's denominator would mix
outright yields with inflation and swap spreads. Trend also skips SDR refreshes
on a cold cache, including its missing-class retry. Technicals owns the archive.
