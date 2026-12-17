# Public Asia calendars and decisions

From 1 January 2012 through the research cutoff, this extract has 2,453 timed releases across 16 targets, including 2,374 matched archive surveys before the strict quote join. A further 12 lack a usable announcement time. The counts with the earlier warm-up are 2,630 timed, 2,541 matched and 19 untimed. These counts precede the [article and clock supplements](supplements.md).

`asia_events.py` checks five original C02 files plus [14 additional Investing years](asia_xau.csv), [387 bank documents](asia_minutes.csv) and [117 supplemental files](asia_extra.csv). The pins give immutable URLs and SHA-256 checksums. The local cache records retrieval times in `asia/sources.csv` and rejected archive lines in `asia/exclusions.csv`. The event ledger keeps survey, print and timing evidence separate.

## Selection

- China uses the C02 Forex Factory UTC calendar, extended through December 2026 with QuarkFX. Select official manufacturing PMI and the USD trade balance, including combined January–February releases. The 7 March 2020 survey comes from the same-period Investing USD field.
- Investing via XAUUSD uses UTC+8 throughout. Korean CPI is usually at 07:00 Singapore time, or 23:00 UTC the prior day. Keep Korea's first-day export estimate. Exclude later estimates, older Indian CPI measures, first-of-month 17:00 backfills without surveys, duplicates and two releases with conflicting reference months.
- Later gaps use Trading Economics consensus, FinancialJuice's labelled forecast, FMP's rate estimate or explicitly reported surveys. Trading Economics takes precedence over wires for matched data releases. The two disagree on Korean CPI on 3 November and exports on 1 September 2026. The October BoK decision headline preceded the calendar slot by ten minutes. Use the headline minute for the August, October and November decisions. These snapshots are retrospective.
- Kilambi reports quote Reuters polls for the October BI and BSP meetings, November Indian CPI and December Philippine CPI. The Indonesian poll split 15 of 29 for a hold. All 27 Philippine respondents expected a 25 bp hike. The Indian CPI Reuters median differs from a local poll. For December Taiwan exports, two Global Macro Research reports link the same Ministry of Finance release and separately record the release hour and Reuters forecast. These are secondary poll references with Git revision clocks.

## Evidence and gaps

The NBS calendar confirms 35 release times in 2026, including February PMI postponed to 4 March. Eight English reports confirm prints. Translation can lag the announcement. Two MoSPI releases provide CPI embargo times and provisional readings. Fifty BPS bulletins give release dates and national inflation. Current-month Indian and Philippine API snapshots from the first archived edition remain first-print proxies.

WorldCentralBanks minutes establish meeting dates. Korea's scheduled meetings in 2011–25 and the RBI calendar from April through December 2026 were separately checked. cbtone statement metadata extends Indonesia and Thailand. Indonesian rates come from explicit statement titles where present. Taka Plan's sourced policy fields confirm the Thai October decision and corroborate October BI and BSP rates. The archive alone lacks a comparable survey for the 2016 BI and BSP target changes. The separate article review identifies Reuters surveys for the new instruments. Unscheduled decisions have no verified meeting-specific survey.

The mistaken October 2014 BoK date was resolved with bank minutes and a second UTC calendar. Drop its wrong-day survey. BI September 2017, BSP July 2022 and Thai CPI April 2021 have unconfirmed late or overnight archive times. The article and clock registers supply dates and explicit timing evidence, including upper bounds. Generic Macrodrive and AsiaDecoded slots carry proxy labels and can misclassify the local close. The article register fills the late Thai CPI and Taiwan export gaps.

## Sources wanted

Direct NBS and China Customs, Korean statistical and trade agencies and BoK, MoSPI and RBI, BPS and BI, PSA and BSP, TPSO and BoT, Taiwan Ministry of Finance, Investing and Trading Economics histories were outside the direct download allowlist. Indexed public statements and press reports in the supplemental registers were reviewed separately. Original embargo times, independent analyst polls, survey deadlines and first-release archives are especially valuable before 2014 and after July 2026.
