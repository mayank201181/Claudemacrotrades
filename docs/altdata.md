# Alt data tab

Unorthodox high-frequency reads of the economy (owner's ask, 15 Dec 2026). App tab **Alt data**; job
`.github/workflows/alt.yml` runs `altdata/build.py` at 06:15, 22:30 and 01:30 SGT and publishes `alt.json` and
`alt_summary.txt` to the `alt-data` branch. The desk pack prints the summary as section **A** (Fable, Opus) and the
input bundle carries it inside 2g (Gemini Carbon, Neon, Pipeline Neon). Desk health checks the tab (behind after
30 h without a build; a series past its own publication lag is listed as a warning).

## Comparisons (no raw level on its own)

- **Daily** (TSA): day-of-week aligned YoY (t vs t-364); 7- and 28-day sums against the same days a year earlier,
  **holiday-adjusted** (inside a Thanksgiving, Christmas/New Year, Easter, July 4, Memorial Day or Labor Day window
  a day is compared with the same day relative to last year's holiday, `altdata/holidays.py`); 91-day YoY; month to
  date against last year; percentiles of the YoY against every day since 2023; seasonal rank of the 7-day average
  against the same aligned week of 2019 and 2023 onwards; vs 2019.
- **Weekly** (EIA product supplied, claims): 4- and 13-week averages against the same weeks a year earlier,
  percentiles since 2010, rank against the same week of earlier years (claims: level percentile since 2000).
- **Level** (Indeed postings, NY Fed WEI): YoY or change, change over 91 days, percentile of the level, distance
  from a base (Indeed 1 Feb 2020 = 100).
- Comparisons touching Mar 2020 to Mar 2022 are left out of every percentile.

## Adding a series

1. Write a fetcher in `altdata/sources/` returning a pandas Series indexed by `datetime.date`.
2. Add one entry to `altdata/registry.py` (kind, unit, better = up/down, max_lag in days from the publisher's own
   schedule, source, url, one-line macro read and caveat). The tab, the summary line and desk health pick it up.

## Live series (15 Dec 2026)

TSA checkpoint throughput; EIA jet fuel and gasoline product supplied; initial jobless claims; NY Fed WEI; Indeed
postings for the US, UK, Canada, Australia, Germany, France.

## Candidates (free unless marked; each to be checked before it is added)

| Series | Why | Source and access |
|---|---|---|
| Withheld income and employment taxes (Daily Treasury Statement) | US wage bill, daily, official | FiscalData API, free, no key |
| Chicago Fed CARTS (advance retail sales) | weekly nowcast of retail sales ex autos | Chicago Fed site, free |
| Hong Kong control-point arrivals | mainland visitors and HK consumption, daily (HKD, HSI) | data.gov.hk CSV, free |
| Korea first-10/20-day exports | earliest monthly trade read in Asia (KRW, KOSPI, chips) | Korea Customs Service release |
| Box office (US daily) | discretionary leisure spending | Box Office Mojo pages |
| OpenTable seated diners | restaurant demand | public page; not confirmed it still updates |
| Redbook same-store sales | weekly US retail | **paid** (Redbook Research); headline only in press |
| STR hotel occupancy | travel demand | **paid** (CostarSTR); headline only in weekly releases |
| MBA mortgage applications | housing demand | **paid** detail; headline in press |
