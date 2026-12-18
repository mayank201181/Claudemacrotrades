# Market states on the observation date

All seven market cuts cover **8,020 of 8,020 calendar dates**, 1 January 2005
through 16 December 2026. Each input was one to five calendar days old when
used. Join `markets.csv` by C14 `known_date`. The counts below describe the
calendar grid. Weekend repeats do not create additional events.

| Field | Definition at latest completed session | Labels and calendar days |
| --- | --- | --- |
| `vix` | Cboe VIX close, with 15 and 25 included in the middle bucket | lt15 2,964 · 15to25 3,773 · gt25 1,283 |
| `vix_med` | VIX vs median of preceding calendar year | below 4,405 · above 3,615 |
| `fxvol` | G10 basket realised volatility vs prior three years | bottom 3,220 · middle 2,394 · top 2,406 |
| `ratesvol` | US 10y realised yield volatility vs prior three years | bottom 3,539 · middle 1,977 · top 2,504 |
| `usd` | DXY vs 200-session mean, including latest close | below 3,953 · above 4,067 |
| `drawdown` | S&P 500 more than 10% below trailing one-year closing high | gt10 1,364 · le10 6,656 |
| `curve` | US Treasury 10y minus 2y par yield below zero | inverted 1,138 · normal 6,882 |

## Clock and calculation

Use the last input date **strictly before** the observation. This gives up
some same-day information to cover Asian closes and intraday alerts. The
earliest C13 four-hour observation in New York time was 21:00 on the prior
date, after the usual US Treasury publication deadline. Cap age at seven
calendar days. A missing classification stays blank. `markets_dates.csv`
records the actual input date for every assignment. Vendor corrections and
exceptional publication delays cannot be reconstructed from these histories.

The trailing median and tercile boundaries exclude the session being ranked.
Use the interval from the anniversary up to but excluding that session. The
one-year high includes the latest session and excludes the anniversary.
Require a full elapsed window and at least 220 observations per year of
window length. At equality, the median and moving-average flags read
`above`, the curve reads `normal`, and both tercile boundaries read
`middle`. Terciles use linear interpolation. Rolling thresholds, persistence
and weekends can leave very unequal sample shares.

- **FX** uses the sample standard deviation of 21 daily changes in the
  equally weighted mean log USD value of EUR, JPY, GBP, CHF, CAD, AUD,
  NZD, NOK and SEK. The [ECB reference fixings](https://data-api.ecb.europa.eu/service/data/EXR/D.USD+JPY+GBP+CHF+CAD+AUD+NZD+NOK+SEK.EUR.SP00.A?startPeriod=2000-01-01&endPeriod=2026-12-16&format=csvdata)
  give 6,900 common dates from 2000. Divide USD per EUR by currency per
  EUR. Keep only dates with all nine rates. The pinned 17:00 New York
  books have no common nine-leg dates during 2005–09. ECB reference rates
  set the regime only. C13's entry and exit prices stay unchanged.
- **Rates** uses the sample standard deviation of 21 daily 10y changes
  in basis points. Both volatility series reject changes over gaps longer
  than seven days. Neither measures the implied volatility premium.
- **Market tapes** use [C14's reconstruction](../c14/prices.md) with
  history from 2000. The absolute Yahoo `^VIX` close (6,783 dates) and
  absolute [US Treasury par yields](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives)
  (6,742 dates each) supply levels. The [pinned Analogs edition](https://github.com/mayank201181/Claudemacrotrades/tree/d3aa0e5fc6706b0b4983e108c33c1473b0c7eefd)
  supplies rebased DXY and SPX closes (6,809 and 6,780 dates). Rebasing
  cancels in their price comparisons. Recomputing both flags from the
  absolute Technicals prices gave the same classifications.

## Reproduction

Use the [C14 daily reconstruction](tapes.md#reproduction) in `$TAPES` and the same external `$ROOT`.
The first command requests only ECB EXR, once. Omit `--fetch` for a cached run.

```sh
python -m research.c15.markets "$TAPES" "$ROOT/markets" "$ROOT" --fetch
python -m pytest --import-mode=importlib research/c15/test_markets.py
```

`markets_audit.json` records input counts, date spans, hashes and maximum
lags. Input hashes cover dated, headerless series printed at 12 significant
digits. The separate ECB hash covers the original response bytes. Only labels,
dates and the audit belong on the results branch.

## Sources wanted

- A verified public G10 implied-volatility index with a long daily history.
  The public Vol branch has individual assets. The short DTCC options sample
  cannot supply the three-year history at the start of this scan.
- A verified ICE BofA MOVE series. Yahoo's `^MOVE` metadata identified
  Northern Trust iBoxx 5-Year, the same [identifier conflict](../../history/listed_replacements.py)
  flagged by C13.
- Cboe's direct VIX history returned HTTP 307. The redirect was not followed.
  The public Yahoo `^VIX` tape above supplies the index.
