# C19 · Prior evidence and calendar checks

## Prior research

- [Harris, Owens & Sarte, Fall 2004](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2184978) found that Philadelphia and Richmond together tracked changes in ISM, although Richmond then arrived after ISM.
- [Lazaryan & Pinto, 2017](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3339390) improved ISM tracking with richer dynamics and Richmond components. Their exercise does not establish an edge over the survey median.
- [Kosakow and Scavette, Richmond Fed Regional Matters, 4 April 2024](https://github.com/adamscavette/adamscavette.github.io/blob/45d21d4a9bdc964f6f72db343e2bcea9d568379e/research.md#L60) asked *Do Regional Fed Surveys Reflect National Manufacturing Conditions?* The author’s bibliography verifies the question and identifies the dated issue. The permitted sources did not yield the full text, so no result is attributed to it.

## January calendar resolved

The [supplied TradingView extract](https://github.com/mayank201181/Claudemacrotrades/blob/7792980b2258142f7fba1bf44e82f86581b2423a/us_surveys/us_calendar_tradingview_20261226.csv) is dated 26 December 2026 at about 11:45 Singapore per its [source note](https://github.com/mayank201181/Claudemacrotrades/blob/7792980b2258142f7fba1bf44e82f86581b2423a/us_surveys/README.md). Each sector has two calendar rows for the December reference month. Both rows with a forecast agree with [a second calendar, 25 December 05:38 UTC](https://github.com/wwm9213/finance-calendar/blob/19915dd06784590e475c470ddb82bba0fcb57945/data/macro.json). Its [reader](https://github.com/wwm9213/finance-calendar/blob/19915dd06784590e475c470ddb82bba0fcb57945/src/providers/ism.py) separates dates parsed from ISM’s prior release notices from estimates. The January entries cite the November notices via PR Newswire. This is secondary verification. The dates and times are in the [calendar audit](tables/evidence_calendar.csv), including a further check on manufacturing from FXStreet.

| December survey | Release in January 2027 | Singapore | TradingView forecast | Prior | Excluded blank forecast |
|---|---|---|---:|---:|---|
| Manufacturing | Tue 5 Jan, 10:00 ET | 23:00 | 55.0 | 55.4 | Mon 4 Jan |
| Services | Thu 7 Jan, 10:00 ET | 23:00 | 55.3 | 55.8 | Wed 6 Jan |

A further archived calendar, committed [25 December at 07:46:51 UTC](https://github.com/gunluk-raporlar/borsa-raporlari/commit/7ed69eba31c2a35913f0c8b9ad2353cc98737ae2), carries [55.0 on 5 January](https://github.com/gunluk-raporlar/borsa-raporlari/blob/7ed69eba31c2a35913f0c8b9ad2353cc98737ae2/data/ekonomik-takvim/2026-12-25.json#L653-L661) and [55.3 on 7 January](https://github.com/gunluk-raporlar/borsa-raporlari/blob/7ed69eba31c2a35913f0c8b9ad2353cc98737ae2/data/ekonomik-takvim/2026-12-25.json#L913-L921). It also shows [55.9 for Chicago](https://github.com/gunluk-raporlar/borsa-raporlari/blob/7ed69eba31c2a35913f0c8b9ad2353cc98737ae2/data/ekonomik-takvim/2026-12-25.json#L333-L341) and [a blank Dallas manufacturing estimate](https://github.com/gunluk-raporlar/borsa-raporlari/blob/7ed69eba31c2a35913f0c8b9ad2353cc98737ae2/data/ekonomik-takvim/2026-12-25.json#L33-L41). The match corroborates the schedule and numbers. It could reflect a common upstream data provider. SHA-256 `5ede20a1149c469dc936233399ab1533158567bf4570adcb767bbd2ab3cb2668`.

## Flash readings and survey differences

- [Forex Factory before the release](https://github.com/QuarkFX/forex-economic-calendar/blob/9c25ec4257f06e4faa527120ceba71f12b96be22/output/forexfactory_21days.json) at 03:42 UTC on 16 December shows forecasts of 54.0 and 54.5 with blank actuals. [Its 21 December snapshot](https://github.com/QuarkFX/forex-economic-calendar/blob/b465688a0e3763f8d195edf8a917c8875a2c4cc8/output/forexfactory_21days.json) and the [26 December FXStreet mirror](https://github.com/catchymangos/-trmnl-fxstreet-calendar/blob/5237c4af318320c5e09c36b146b7481c7e001de9/docs/calendar.json) agree on 52.2 manufacturing and 51.7 services at 14:45 UTC on 16 December. TradingView has a 54.4 services forecast, leaving a 2.7-point miss there and a 2.8-point miss against Forex Factory.
- [November flash values](https://github.com/QuarkFX/forex-economic-calendar/blob/25e954bd4a14d8684e6ca4f52a447336ff53fd2f/output/forexfactory_21days.json) were 54.5 and 54.7 at 14:45 UTC on 23 November. The two December rows show 53.8 in both previous fields. Flash-to-flash changes use the November releases directly.
- On 17 December, before the Kansas City release, Myfxbook showed 19 for the composite and 20 for production. On 21 December, before Richmond, it had 4 for manufacturing and −6 for services revenues. [The 26 December snapshot](https://github.com/QuarkFX/forex-economic-calendar/blob/b465688a0e3763f8d195edf8a917c8875a2c4cc8/output/myfxbook_21days.json) preserves those figures and adds Dallas expectations of 6.5 for manufacturing, −1 for services activity and 5 for services revenues. Its 56.6 for Chicago differs from TradingView’s 55.9. The audit preserves the sources separately. A calendar forecast with no published contributor count may be a provider estimate.

## First prints and clocks

[Release-by-release audit](tables/evidence_prints.csv) of 232 Forex Factory release dates from January 2007 through August 2016, using the [public Reuters headline corpus](https://github.com/mike0sv/Reuters-full-data-set/tree/f364f74ff3ac1652f16ac9127405684d000230b7/data). The checks use numeric release or table headings. They verify actuals only. Header timestamps are included verbatim to expose clock defects.

| Series | Forex Factory dates | Numeric headings | Same value | Different | No usable heading |
|---|---:|---:|---:|---:|---:|
| Manufacturing | 116 | 95 | 94 | 1 | 21 |
| Services | 116 | 100 | 100 | 0 | 16 |

| Release | Evidence | Consequence |
|---|---|---|
| 4 Jan and 5 Feb 2008, services | 53.9 is explicitly Business Activity in the December report. The next report headlines the NMI composite at 44.6. The 5 February notice is stamped 08:55 EST and Reuters separately reported early publication, offset 431753 in the same file. | The earlier series differs. The February archive’s 10:00 ET clock is too late. |
| 5 Mar 2014, services | The 51.6 release notice has a 09:57 wall clock. The same file’s New York opening and closing headlines have 09:37 and 16:03. | Consistent with Forex Factory’s 14:57 UTC once read as Eastern time. Do not silently round to 10:00. |
| 2 Jun 2014, manufacturing | The May release initially printed 53.2. The same wire file records a subsequent report of 56 at byte 315167 and a correction notice at byte 228782. Forex Factory records 55.4. | The 55.4 is a corrected value. A pre-release study cannot treat it as the first print. |
| 3 Aug 2015, manufacturing | The 52.7 notice shows 09:40, with a story at 09:29 in the same file at byte 384862. [LiveMacroEval](tables/evidence_polls.csv) and a [second calendar copy](https://github.com/yiyousiow000814/XAUUSD-Calendar-Agent/blob/ae0ec72cdc79430b0e806a719496c33c7fded4a3/data/Economic_Calendar/2015/2015_calendar.csv#L10197) give 09:25 ET. Forex Factory has 09:45 and WSCN has 10:00. | Exact first dissemination is uncertain. A mark immediately before 09:45 may already incorporate the release. |

The wire data mislabel many New York wall times as UTC. Beginning in September 2014 the US release headings here appear in the next date’s file. The parser checks the date embedded in each wire identifier, retains the original file and byte offset and never uses these raw clocks to move a price window. A missing heading includes records without a dated identifier.

## Other ISM calendars

The two [calendar comparisons](tables/evidence_polls.csv) match Forex Factory by sector and UTC release day. [Pinned sources](tables/evidence_poll_sources.csv) include the [LiveMacroEval historical file](https://github.com/LiveMacroEval/LiveMacroEval/blob/ef52f2ce115ad3c8020ae591b04e60ec5a08ed2c/Results/market_surprise_capture_score/step_15_2_historical_preprocessing/field_releases.csv) and [Wallstreetcn (WSCN)](https://github.com/qweeqw231/macro-news/blob/0156987b97924f924a0842d979a1f6feab5a86c9/data/macro/events/us_ism.json). LiveMacroEval uses Eastern time and its archived A and C fields. WSCN uses UTC and its actual field, leaving actualLatest aside.

| Archive and release dates | Sector | Releases | Actual differences | Clock differences | Poll differences | Poll gap over 0.5 pt |
|---|---|---:|---:|---:|---:|---:|
| LiveMacroEval, Jan 2010–Oct 2025 | Manufacturing | 190 | 0 | 1 | 112 | 2 |
| LiveMacroEval, Jan 2010–Oct 2025 | Services | 190 | 0 | 1 | 105 | 3 |
| WSCN, Feb 2010–Dec 2026 | Manufacturing | 203 | 0 | 1 | 136 | 3 |

Every matched actual agrees, even the corrected June 2014 value. Historical calendars alone would therefore miss that first-print error. LiveMacroEval has 10:00 ET for the 5 March 2014 services release. All other clock differences concern 3 August 2015 manufacturing. The poll comparison keeps each provider separate because panels and collection times can differ. These archives cannot establish when forecasts were available during the survey month.

## Additional regional sources

The [regional evidence file](tables/evidence_regional.csv) records 36 Dallas manufacturing dates and 23 Richmond services dates from 2007–11. The numeric series are the contemporary wire labels *Texas activity* and *Richmond Fed services index*. The latter is a proxy for the local services headline. Neither is a component history. Earlier Dallas reports headed only *manufacturing index* could refer to production. Those dates and two ambiguous refiled or corrected Dallas observations supply timing only. This leaves 19 Dallas and 23 Richmond readings before the ISM timing screen. In particular, May 2010 Dallas is dated 1 June and is unsafe for that morning’s manufacturing ISM.

Two checks help interpret the 2008 discrepancies. The [16 Jun New York manufacturing wire](https://github.com/mike0sv/Reuters-full-data-set/blob/f364f74ff3ac1652f16ac9127405684d000230b7/data/20080616.pkl) at 08:30 EDT, byte 559513, gives −8.68. This rounds to Forex Factory’s −8.7. The [24 Jun Richmond wire](tables/evidence_regional.csv) gives −14 specifically for services. It cannot verify a −14 manufacturing figure.

Each regional observation is marked available by 23:59:59 New York on its dated wire day. This conservative bound can establish publication before a later release. It cannot anchor an intraday drift measurement. Dates were sought around the last Monday, fourth Tuesday and known holiday adjustments. Omitted dates remain missing. The search calendar never creates an observation.

## Conflicting regional releases

The [clock audit](tables/evidence_clocks.csv) pairs each disputed entry with dated reporting or an additional schedule. Times below are UTC. An archived news time bounds availability, subject to the accuracy of the archive’s clock. It does not identify the first tradable second.

| Reference month | Evidence | Assessment |
|---|---|---|
| Sep 2020 Chicago | [Michael O’Neill, FX168, 30 Sep](https://github.com/txtcn/data/blob/01779c64c4bc5e7aac827b0a24de0f37345c5276/mt.sohu.com/FX168%E8%B4%A2%E7%BB%8F/18535#L563-L584) says 62.4 appeared two hours early. Two calendars schedule 13:45. Forex Factory has 12:20. | A premature release is credible. The 85-minute difference does not establish the exact time. Use 13:45 as an upper bound only. |
| Jun 2022 Richmond manufacturing | [28 Jun, 14:01:56](https://github.com/Jessica-Zhangyj/dlquant/blob/6b245fa09cb628f3bcb812f0662bfef520e65fb4/data/news/20220629.csv#L516) and another news archive record −19, as does the second calendar. [26 Jul, 14:00:33](https://github.com/Jessica-Zhangyj/dlquant/blob/6b245fa09cb628f3bcb812f0662bfef520e65fb4/data/news/20220727.csv#L431) reports 0 with −11 for June. | Strong evidence for −19 initially. Forex Factory’s −11 matches the July prior. Its own forecast was −4. |
| Nov 2024 Chicago | [27 Nov, 14:49:59](https://github.com/Jessica-Zhangyj/dlquant/blob/6b245fa09cb628f3bcb812f0662bfef520e65fb4/data/news/20241128.csv#L415) already reports 40.2. The value appears again on 29 Nov. | The 27 Nov, 14:45 schedule is credible. The 29 Nov calendar row is too late. |
| Nov 2025 Chicago | [26 Nov agenda](https://github.com/peter678007/json01/blob/c5aba578bb0f5bfcb30ad4ed9e6113037384b717/sina_news_txt/daily/2025-11-26.txt#L22) lists 14:45. A [14:46:37 report](https://github.com/Jessica-Zhangyj/dlquant/blob/6b245fa09cb628f3bcb812f0662bfef520e65fb4/data/news/20251127.csv#L279) has 36.3. | The 14:45 calendar entry has support. Its 14:30 duplicate lacks corroboration. |

The audit uses the report’s embedded China date and time (UTC+8), regardless of the archive filename. The US cash equity close in the same files falls just after 04:00 in June and 05:00 in November on full sessions. The separate Sina archive supplies one explicit Beijing schedule and a value check only. The MarketAnalysis calendar uses Indian time, consistent with its [corresponding Eastern file](https://github.com/krishanggupta/MarketAnalysis/blob/35ee534a0dad559ca0aa868f621583dfb3a37969/Intraday_data_files_processed_folder/EconomicEventsSheet15-24_2015-01-02_to_2025-11-14_combined_target_tz.csv#L14304) shifted back ten seconds.

The same audit checks two additional December 2026 forecasts. Before publication Myfxbook showed 9.5 for New York manufacturing on 15 Dec at 08:10 UTC and −8 for services on 16 Dec at 03:43 UTC. The 26 Dec file preserves both and adds actuals of 15.9 and −8.3. Separately, Forex Factory’s [8 Dec 04:47 UTC snapshot](https://github.com/QuarkFX/forex-economic-calendar/blob/68156967b35a34c7200d23816624d952a921dadf/output/forexfactory_21days.json) shows a 98.0 NFIB poll before the 11:00 UTC release. The [16 Dec file](https://github.com/QuarkFX/forex-economic-calendar/blob/9c25ec4257f06e4faa527120ceba71f12b96be22/output/forexfactory_21days.json) gives 95.2 against the same poll for event ff_146954.

## Reproduction

Run `python -B code/evidence.py`, `python -B code/evidence_clocks.py` and `python -B code/evidence_polls.py` from this directory. The last two generate the supplemental clock and forecast audits. For one table from the first script, append `--part dates`, `--part headers` or `--part regionals`. The script reads pinned GitHub files, caches them under the ignored `.cache/` directory and checks plain string tokens with Python’s `pickletools.genops`. It never unpickles the files. The header audit records each archive digest. The calendar audit records the pinned URL, digest, snapshot time, release time and source key. Calendar observations are public mirrors checked on 26 December 2026.
