# G10 event sources

From `research/c03`, set `CACHE` to an external scratch directory. The first command verifies pinned surveys and uses the [frozen agency ledger](g10_official.csv). The optional second command independently replays the [document index](g10_documents.csv), using the Forex Factory file from the first step.

```sh
python code/g10_events.py --cache "$CACHE" --out "$CACHE/g10_events.csv"
python code/g10_official.py --cache "$CACHE"
python code/g10_checks.py --cache "$CACHE"
```

The third command checks the ONS snapshots and the two NZ conflicts against historical OECD editions. It records the raw OECD URL, digest and retrieval time and checks the specific cells. All three commands accept `--offline` with populated caches. Every GitHub pin requires its SHA-256. Live Fed and RBA page chrome can change. The replay checks all extracted fields and links, with `--exact-bytes` for strict raw-page hashes. Receipts and the cross-feed exception file are under `$CACHE/g10/`. Retrieval time never dates a survey.

## Release records

- [C02](https://github.com/mayank201181/Claudemacrotrades/tree/bf10242f71adf091f915c10e1e787cf5e51f063e/research/c02/consensus) supplies the multi-currency Forex Factory history `gb_events.csv`, older annual files and UK survey records. Match exact title, currency and unit. Use [UTC+8 Investing histories](asia_xau.csv) for the Nordics and missing records, after excluding placeholder and duplicate observations. [QuarkFX and FinancialJuice snapshots](g10_pins.csv) extend the tail. Wire dispatches within two minutes of a half-hour use that half-hour as a proxy. A delayed Swedish dispatch on 20 August 2026 uses the independent calendar.
- The archival panel has 4,224 surveys in 4,441 rows from 2012, before the dated supplements and strict pre-release join. Most are dated only by a later Git commit. The 22 April 2026 TradingView capture for UK services predates the release but its commit follows it. The central ledger tests eligible quotes separately.
- Of 3,470 2012-onward comparisons against one alternate Investing observation and survey within four hours, 3,456 actuals match. Twelve old Swiss rate pairs imply zero surprise using opposite ends of the range. The two NZ differences agree with Forex Factory in the November 2016 and May 2020 OECD editions. This checks the archived reports after publication. Polls often differ by provider.
- On 8 August 2014 use Canada's first 0.2k jobs estimate from the dated Investing record. Forex Factory backfilled the 41.7k correction issued a week later. Delayed US multi-month releases use the latest surveyed month. The central ledger adds first-release evidence.
- All 68 early Australian CPI observations now relabelled monthly match quarterly data by date and outcome. All 48 overlaps with older annual files also match the original q/q survey. Monthly y/y starts in October 2022 and continues into the comprehensive CPI. Both Japanese CPIs exclude fresh food.
- Regular UK pay excludes bonuses. Use the explicit Rellis record for June 2020. This extract first carries a services survey in March 2024. The [article register](supplements.md) extends coverage to 15 November 2023. Two missing services outcomes use ONS D7NN from the C02 snapshot. Preserve the four experimental UK unemployment reports from October 2023 to January 2024. Retrospective LMS values never replace reported labour-market actuals.

## Announcement clocks

The Federal Reserve gives every decision date and upper target plus 89 explicit embargo times. Otherwise retain the archived minute. Match each RBA target by statement link and use 14:30 Sydney. For ECB and BoE use [cbtone](https://github.com/thanatchon36/cbtone) and archived statements. Extract the ECB main refinancing rate as the list order changes. Use [13:45 Frankfurt until 21 July 2022 and 14:15 thereafter](https://www.ecb.europa.eu/press/pr/date/2022/html/ecb.pr220627~73acedf868.en.html). Use noon London for ordinary BoE releases, preserving 2020 exceptions.

[WorldCentralBanks](https://github.com/gtfintechlab/WorldCentralBanks) supplies meeting-end references and statement archives. [InterestRateDecision.com](https://interestratedecision.com/) corroborates additional bank dates and rates. [Archived releases](https://github.com/liangzixuan/investing) include ONS, ABS, Eurostat, Statistics Canada, BoJ and a reduced Japan CPI schedule. Use The Daily's 08:30 Eastern convention from April 2012 and earlier calendar clocks. US PCE on 29 October 2012, ISM on 3 August 2015 and UK labour on 19 March 2019 have conflicting calendar times. The extract preserves the Forex Factory value. The final [ledger](ledger.py) applies [source-specific corrections](clock_exceptions.csv) from BEA, an early dispatch and the UK Statistics Authority respectively. The ISM wire time is an upper bound.

Treat a less-than prefix as the quoted ceiling on both sides. Swiss LIBOR, sight-deposit and policy rates have distinct definitions. Keep the raw archive text but exclude non-comparable surveys on 13 June 2019 for the SNB and 29 January 2016 and 19 March 2024 for Japan. Retain monetary-base announcements in April 2013 through December 2015 without a Japanese rate. Withhold polls on unscheduled or brought-forward decisions lacking a verified meeting-specific forecast.

## Sources wanted

Dated survey medians with contributor counts and complete agency releases would reduce reliance on retrospective first-print proxies, especially in the Nordics, UK services and Japan. The direct BoE rate-history request returned HTTP 403, direct FRED and ALFRED probes returned 503, and GitHub commit search hit a secondary rate limit while researching Japan.
