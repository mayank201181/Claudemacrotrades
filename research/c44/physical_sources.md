# US stocks and exports

The archive cut is 24 December 2026. `physical.load(work)` reads a verified external cache.
The index is the end of the observation period. Use `known` for the earliest eligible New York
settlement date and roll forward to an actual session. `release_date` is the publication day,
`released` the calendar clock in New York where available. A calendar clock need not be the
exact minute a file went online. `actual_change` and `forecast` use the level's units.
A positive stock change is a build. Missing forecasts stay missing.

| Series | Unit | First through last observation | Observations | First prints | Polls |
|---|---|---|---:|---:|---:|
| US commercial crude excluding SPR | thousand bbl | 2002-01-11 to 2026-12-18 | 1,302 | 1,300 | 1,039 |
| Cushing crude | thousand bbl | 2004-04-09 to 2026-12-18 | 1,185 | 804 | 80 |
| Total gasoline | thousand bbl | 2002-01-11 to 2026-12-18 | 1,302 | 1,300 | 666 |
| Distillate | thousand bbl | 2002-01-11 to 2026-12-18 | 1,302 | 1,300 | 665 |
| Lower 48 working gas | Bcf | 2002-05-03 to 2026-12-18 | 1,275 | 1,274 | 1,040 |
| Crude exports | thousand bbl/day | 2002-01-11 to 2026-12-18 | 1,302 | 804 | 0 |
| Refinery crude inputs | thousand bbl/day | 2002-01-11 to 2026-12-18 | 1,302 | 804 | 0 |
| Gross LNG exports | Bcf/day | 2012-01-31 to 2026-09-30 | 177 | 173 | 0 |
| LNG terminal pipeline receipts | Bcf/day | 2016-06-01 to 2025-09-24 | 452 | 452 | 0 |
| Departing LNG ship capacity | Bcf/week | 2018-05-09 to 2026-12-16 | 415 | 415 | 0 |

These are source counts before market joins or lookbacks. First prints include dated issues,
rounded summaries and the gas originals ledger. An archived page may contain later corrections.
`vintage` marks revised fallbacks. Their values may differ from what traders saw on the original
publication day. Keep this limitation on any estimates using them.

## Oil

- [This Week in Petroleum](https://www.eia.gov/petroleum/weekly/) supplies dated weekly stock summaries
  rounded to 0.1 million bbl from January 2002. The 27 July 2005 and 16 September 2009 tables
  carry wrong week labels. Use [EIA histories](https://www.eia.gov/dnav/pet/pet_stoc_wstk_dcu_nus_w.htm)
  for these two observations, and for Cushing, crude exports and refinery inputs before August 2011.
  The latter two series are WCREXUS2 and WCRRIUS2, with supply measured in thousand bbl/day.
- The [Weekly Petroleum Status Report archive](https://www.eia.gov/petroleum/supply/weekly/archive/)
  gives each posting date. Read table 4 for stocks, table 1 for flows. The 3 July 2019 CSV files
  repeat the prior week. The dated [flow PDF](https://www.eia.gov/petroleum/supply/weekly/archive/2019/2019_07_03/pdf/table1.pdf)
  and [stock PDF](https://www.eia.gov/petroleum/supply/weekly/archive/2019/2019_07_03/pdf/table4.pdf)
  cover the right week, with rounded stocks. Use the new balance CSV from 9 December 2026.
  It initially has levels alone. Three final Cushing levels use the last table 4 print plus
  dated TradingView changes, checked against EIA W_EPC0_SAX_YCUOK_MBBL.
- [EIA removed lease stocks on 13 October 2016](https://www.eia.gov/petroleum/weekly/archive/2016/161013/includes/analysis_print.php)
  and announced its historical backcast that day. Preserve each vintage's reported change across
  the switch. Earlier `value` includes leases, consistent with W_EPC0_SAX_NUS_MBBL. For historical
  level comparisons use `basis_now` only when `basis_known` has arrived. The current ex-lease WCESTUS1
  history matches that day's published prior week, one-year and two-year levels. An exact copy of
  the entire October 2016 backcast was unavailable.

## Working gas

- The [Natural Gas Weekly Update](https://www.eia.gov/naturalgas/weekly/includes/archive.php)
  supplies 1,135 contemporaneous totals. Another 34 come from the [2026 supplements](https://www.eia.gov/naturalgas/weekly/supplement/content/release_dates.json).
  Use EIA's three-region structure through the week ended 6 November 2015. Ten bridge reports
  match the closing three-region history. The five-region reallocation begins earlier in the
  historical workbook than it did in live reporting.
- Another 104 use original levels in EIA's revisions workbooks as
  [frozen here](https://github.com/antoniomosca27/concurrent-cold/tree/ad5569723599f348dcea0924c1560447d91749ce/data/frozen).
  Direct reports take priority because some early observations in the ledger differ from
  contemporary tables. On 18 February 2016 the archived table contains a revision. The release
  narrative and original ledger agree, as does the calendar change. The 20 November 2026
  observation uses revised history. The [current EIA issue](https://www.eia.gov/dnav/ng/ng_stor_wkly_s1_w.htm)
  dated 23 December supplies the 18 December observation.
- The change can differ from consecutive first levels when EIA revises the prior week.
  `change_source` distinguishes 871 published changes in dated reports, 378 calendar prints
  and 26 differences of available levels. Of the last group, 25 precede 2007 and one is
  the older observation in a double release.
- The first report was 9 May 2002. Eleven weeks lack confirmed release dates before 2007,
  including the Hurricane Isabel closure. They are omitted. On 9 September 2004 the index
  provides the date but the issue page returned HTTP 403. All weeks from 2007 are dated.

## Release clocks and consensus

- All stock reports published from January 2007 have calendar clocks. Earlier same-day eligibility
  assumes publication before settlement from the issue date alone. The [WPSR schedule](https://www.eia.gov/petroleum/supply/weekly/schedule.php)
  normally specifies Wednesday at 10:30 Eastern. Use the actual release dates through holidays,
  shutdowns and maintenance. Shift a clock at or after 14:30 to the next weekday, using 13:30
  conservatively in November and December. The 17:00 oil report on 29 December 2025 thus first
  enters on 30 December.
- The priority follows the C25 calendar sources. Use the [Forex Factory archive](https://github.com/amedrycki/ForexFactoryScraper/tree/708acbcf48840e70d9c904a1a1d547463a79133a)
  for crude and gas, with two dated QuarkFX snapshots, then the [Investing calendar](https://github.com/yiyousiow000814/XAUUSD-Calendar-Agent/tree/ae0ec72cdc79430b0e806a719496c33c7fded4a3/data/Economic_Calendar)
  through June 2026 for additional fields and products. Convert its UTC+8 clocks before joining.
  Use the TradingView extract on `codex-inputs` at `7347b50e9ea982b251341c058608c93cbc1b2d0a`
  for gaps. The loader pins the exact files. The historical calendars do not independently
  establish when each contributor submitted or revised a forecast.
- Oil on 29 June 2022 and 15 November 2023, and gas on 16 November 2023, each covered
  two weeks. Keep both levels, flag both rows with `co_release` and clear ambiguous polls.

## LNG and replay

- [Natural Gas Monthly](https://www.eia.gov/naturalgas/monthly/archive/) table 5 gives total LNG
  exports including re-exports. Read the latest monthly volume on page one, divide million
  cubic feet by 1,000 and by calendar days. Four corrected editions use the later release
  dates. September 2026 was published 30 November and becomes eligible 1 December.
- Weekly terminal receipts and departing ship capacity are separate proxies. The former
  measures feedgas. The latter need not equal loaded cargo. Use the Wednesday reference
  date printed by Weekly Update and its successor supplement. Exclude deliveries from import
  terminals, single-terminal capacity reports and missing weeks. For both proxies and
  monthly exports use the weekday after publication because no reliable distribution
  clock was available.
- `python -m research.c44.physical --work /external/raw` creates the cache. Replay with
  `--offline`. This uses pandas, NumPy, requests, xlrd and Poppler's `pdftotext`. The
  C13 and C29 spreadsheet layouts, C25 release logic and C32 receipt checks are adapted here.
  The TradingView input comes from the local Git object. `physical/receipts.csv` records
  3,750 distinct sources fetched 26 December 2026 between 23:13 and 23:45 UTC, with URL,
  byte count, timestamp and SHA-256. The SHA-256 of the concatenated UTF-8 lines
  `key + " " + sha256 + "\n"` in key order is
  `88fa3f0c54b4ddcc068bd7b2413b01ce6bba0fd33e7bf18cfc59af9b1aa2268b`.
  EIA's live pages and spreadsheets can change on a fresh download.

## Gulf Coast at year end

[EIA's tax study](https://www.eia.gov/todayinenergy/detail.php?id=10031) describes the incentive to move taxable crude out of storage before 31 December. The 1,302 PADD 3 weekly observations on the US crude calendar include 800 first WPSR CSVs. Read the Gulf Coast line in the commercial crude block, before the product rows. Fill only source gaps with the EIA histories [including leases](https://www.eia.gov/dnav/pet/hist_xls/W_EPC0_SAX_R30_MBBLw.xls) before the October 2016 change and [excluding leases](https://www.eia.gov/dnav/pet/hist_xls/WCESTP31w.xls) thereafter. This supplies regional changes in thousand barrels. The 502 revised observations include periods before the CSV archive. Taxable ownership, exact assessment terms and individual transfer decisions are unobserved.
