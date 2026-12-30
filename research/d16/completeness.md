# D16 • coverage by request

**62 checks** · 39 done · 22 partial · 1 not done. A completed calculation can have few cases. A missing source, proxy, shortened interval or incomplete list is marked where it affects the request. See the [common method](code/README.md) and [findings](stands_out.md).

| Topic | Requested item | Status | Evidence or reason |
|---:|---|---|---|
| 1 | Monthly roster, ordering and missing stretches | done | [203/203 reference months](details/t01_coverage.csv) Jan 2010–Nov 2026 checked before scoring. Private flash excluded, six surveyed private-first months removed. |
| 1 | Forecast verification, NBS and private actual less own forecast | partial | [Pre-close calendar](details/t01_future.csv) confirms 49.5 and 51.1, competing NBS forecasts 49.3 and 49.4. [ForexFactoryScraper](details/t01_events.csv) lacks 33 early private forecasts. Survey medians and cutoffs unknown. |
| 1 | Standardize by own past errors, hit rate by size, modal comparison | done | [Errors and SD](details/t01_events.csv) use prior 36 months, minimum 12. [Sign hits](details/t01_hit.csv) compare sample mode, local mode and all comparable pairs. |
| 1 | New orders | partial | [116/136](details/t01_hit.csv) at level vs 50. Retrospective and issue-day sources distinguished. No component poll. |
| 1 | New export orders | partial | [105/136](details/t01_hit.csv) from workbook and seven dated NBS table archives. Missing stretches in 2019–21 and 2023–24. No component poll. |
| 1 | Weekend, pre-holiday and year-turn months | done | [Calendar splits](details/t01_hit.csv) use Shanghai sessions. [Seven turn pairs](details/t01.md#year-end-pairs) with dates, fixed-margin chance and [split returns](details/t01_turn.csv). |
| 1 | Both releases, agreement and disagreement, +30, +60 and close, AUDUSD and USDCNH | partial | [Minute results](details/t01.md#intraday-reactions) use exact available marks. Missing minutes, closed venues and late CNH start are explicit. NBS overlaps flagged. |
| 1 | Both releases, agreement and disagreement, +30, +60 and close, copper and HSCEI | partial | [CFD reactions](details/t01_reactions.csv) with H-shares only from Nov 2020. [Short direct Yahoo checks](details/t01_yahoo_check.csv) include cash HSCEI and HG futures. |
| 1 | Daily fallback and close audit | done | [D0, next and reopen](details/t01_marks.csv) separate. [Dec 22–29](details/t01_closes.csv) all expected marks, [earlier gaps](details/t01_blanks.csv) retained. Yahoo hourly FX dated by 17:00 New York close. |
| 1 | C12 pre-state and positioning | done | [Counts and reactions](details/t01_splits.csv) for 5d, 21d, 50/200 means, 2y moves and RV. TFF leveraged funds available for AUD, no direct CNH, HSCEI or copper TFF series identified. |
| 1 | Nearest five | done | [Five per release and asset](details/t01_nearest.csv) against 29 Dec state, within 136 price-independent sign pairs. Missing reactions retained. |
| 1 | Ordinary release and all-date direction and magnitude | done | [Tables](details/t01_reactions.csv) show raw up, signed and absolute median, aligned frequency and median. Ordinary below 0.5σ, separate all-date baseline. |
| 1 | Chart | done | [NBS vs majority](charts/t01.svg) with denominators and time rule. |
| 2 | Release list and missing stretches before outcomes | done | [240 monthly pairs](details/t02_events.csv) across Jan 2007–Dec 2026. Separate June 2014 correction and August 2015 early release leave 238 comparable days. |
| 2 | Headline and prices paid against consensus, own historical scale | done | ForexFactoryScraper from Jan 2007. Actual minus forecast divided by own prior expanding SD after 12 prints. Publisher survey composition unverified. |
| 2 | Employment surprise and coverage | partial | [113 forecasts](details/t02_calendar.csv) from Dec 2013 via C58, Investing and TradingView. Missing forecasts stay unknown. Same scaling rule. |
| 2 | Jan release time and forecast cross-check | done | [Four dated calendars](details/t02_future.csv), 5 Jan 23:00 Singapore. Duplicate 4 Jan TradingView slot and model risk documented. |
| 2 | Both opposing pairs, TU and TY 30 / 60 minutes | partial | [232 / 238](details/t02_moves.csv) for each. Six hourly-only events in May–Oct 2026. |
| 2 | TU and TY to same and next closes | done | All 238 both horizons. 15:00 NY except the 3 Jul 2007 14:00 short session, checked against SIFMA. |
| 2 | DXY 30 / 60 minutes, same and next closes | partial | 14 / 33 / 33 / 33 actual index marks, 238 daily pairs. [DX proxy](details/t02.md) separate. |
| 2 | USDJPY 30 / 60 minutes, same and next closes | done | 238 at each horizon using OANDA M1, verified C58 M5 and 17:00 NY closes. |
| 2 | ES 30 / 60 minutes, same and next closes | partial | 27 / 108 / 108 / 108 intraday, 238 daily pairs. [Clock checks](details/t02_es_clock.csv) on unrelated dates. |
| 2 | Gold 30 / 60 minutes, same and next closes | partial | 113 / 115 / 115 / 115, spot from May 2017 then GC. GC daily 238 pairs. Early M1 unavailable. |
| 2 | Which part bonds followed and raising-year contrasts | done | [Votes](details/t02_bond_votes.csv) for both tenors, both directions, employment agreement, larger standardised part and specified raising years. |
| 2 | How much remained after 30 minutes | done | [Same-tape 10:30 to close](details/t02_remaining.csv) for each observed pair. No interpolation on hourly-only days. |
| 2 | Pre-event week, month, 50d, 200d, 2y, RV and leveraged funds | done | [C12 state splits](details/t02_state.csv), n and missing buckets per observed horizon. No gold leveraged-funds TFF series. |
| 2 | Five nearest past setups | done | [Five per market](details/t02_nearest.csv) per direction and combined using 29 Dec provisional state. Future eve is unknown. |
| 2 | Ordinary and all-release base rates, size and direction | done | [Tables](details/t02.md) include all, ordinary and same-side comparators. Flat marks stay in direction denominators. |
| 2 | Last-week closes, dates, FX alignment and year splits | done | [Audit](details/t02_audit.csv) and [turns](details/t02_turn.csv). Prior-close anchors and momentum split at final Dec close. Dated Yahoo 16:00 NY hour ends at 17:00. |
| 2 | Chart | done | [Futures and gold](charts/t02_ism.png) from 10:00− to 30m, 60m, same and following close. |
| 3 | Calendar completeness before reactions | done | [168/168 headline release months](details/t03_events.csv), Jan 2013–Dec 2026. Frozen before matching prices. First eight lack a paired core forecast. |
| 3 | Euro headline and core actual less consensus | partial | C45 ForexFactoryScraper and nine XAU archive supplements give 160 joint forecasts. Original survey panel and poll cutoff uncertain. |
| 3 | Standardization | done | Own expanding prior SD, minimum 12. Headline 168 scaled, core 148. Early signs retained separately. |
| 3 | Both disagreements, both same-way and in-lines | done | [All combinations](details/t03_reactions.csv) with direction, signed median and median absolute move. Four headline misses/core beats, three reverse. |
| 3 | Prior DE, FR and ES surprises using C45 | partial | [130 timely triples](details/t03_tables.md) including 64 French monthly substitutes. Annual-only results separate. 30/160 unknown. |
| 3 | Spain 30 Dec at INE and January calendar | partial | [Pre/post FXStreet](details/t03_calendar.csv) distinguishes national 3.5 vs 3.7 from HICP 3.4 vs 3.9. INE outside allowlist. Excluded post-cutoff data from scan. |
| 3 | Schatz futures +30, +60, close, next | partial | [26, 53, 53, 48](details/t03_tables.md) exact intraday starts. Separate Carver daily marks. |
| 3 | Bund futures +30, +60, close, next | partial | [33, 60, 57, 46](details/t03_tables.md) exact intraday starts. Daily and CFD rows separate. |
| 3 | Euribor futures +30, +60, close, next | partial | [Deferred contract](details/t03_windows.csv) gives 0, 125, 119, 104. Dec 2026 outright quoted minutes give 6, 6, 6, 5 separately. |
| 3 | EUR/USD +30, +60, close, next | done | OANDA 160/160 paired observations in each window. New York 17:00. |
| 3 | BTP−Bund +30 and +60 | partial | No cash intraday tape. [Relative-price proxy](details/t03_tables.md) from 12 and 38 common futures windows, without yield conversion. |
| 3 | BTP−Bund close and next | partial | TWEB bid yield spread, 57 and 55 observations through Apr 2026. |
| 3 | Ordinary and all comparable releases | done | [All windows](details/t03_tables.md) show ordinary double in-lines and unconditional paired observations. Counts include flat prices. |
| 3 | C12 returns, trends, 2y yield and RV splits | partial | [Counts and missing buckets](details/t03_splits.csv) for each covered horizon. Incomplete futures history and rate clocks. |
| 3 | Leveraged funds | done | C12 release-gated CME EUR 099741. No direct matching TFF series identified for European rates. |
| 3 | Five nearest | partial | [Two sets of five](details/t03_nearest.csv), 29 Dec ECB fix vs matching historical fix states. NY and European futures closes stale, actual 5 Jan state unknown. |
| 3 | 22–29 Dec blank closes, dates and year turn | done | [Audit](details/t03_endpoints.csv) retains blanks. FX via dated NY bars and separate ECB fix. No release reaction spans 31 Dec. |
| 3 | Chart and thin-case audit | done | [Seven dates](charts/t03.png), [exact random draws](details/t03_joint.csv) and later US events. |
| 4 | Monthly release list, gaps and dates | done | [239 reports](details/t04_roster.csv) with three simultaneous fields, October 2025 absent. Both intervals above 38 days checked against C21 before joining outcomes. |
| 4 | First-release actuals, forecasts and past standardisation | done | Three series of actual less ForexFactoryScraper forecast, expanding SD with 12 prior observations. C21 first vintage fixes 8 May 2020. Forecast panel median status unverified. |
| 4 | Payrolls × unemployment × earnings table | done | [All 18 non-tie payroll cells](details/t04_matrix.md), two exact payroll ties separate in [joint counts](details/t04_joint.csv). |
| 4 | Two-year cash yield at 30 and 60 minutes | not done | No reliable public cash intraday history. TU reported separately in price units. |
| 4 | Two-year yield through release and next close | done | [239 dated par yield paths](details/t04_paths.csv) from prior mark, including next-day increments. |
| 4 | DXY, USDJPY, ES and gold at 30 and 60 minutes | partial | DXY 13/12, USDJPY 239/239, ES 26/26, gold 110/207 observed. DX and S&P CFD separately labelled. |
| 4 | DXY, USDJPY, ES and gold at release close and next close | partial | [Separate daily and intraday columns](details/t04_matrix.md). Holidays and missing closes reduce coverage. Subsequent prices never replace a missing intermediate close. |
| 4 | Which number wins by last Fed hike, hold or cut | done | [Component conflicts](details/t04_comparison.csv) and [Fed cells](details/t04_joint.csv). Decision strictly before release. ES sign is descriptive. |
| 4 | Print after a negative month, first revision, November verification | done | [37 dated cases](details/t04_negative.csv) and [237 adjacent-month controls](details/t04_revision_summary.csv). November −6k confirmed by C21 and FF. January unknown. |
| 4 | Pre-event moves, averages, rates, volatility and positioning | done | [C12 state tables](details/t04_state.csv) include same-state benchmarks, missing states, native leveraged-fund signs and rates. Gold has no TFF contract. |
| 4 | Nearest five with outcomes | done | [Five per asset and scenario](details/t04_nearest.csv) relative to [29 Dec](details/t04_targets.csv). Separate exact-hour neighbours where possible. |
| 4 | Ordinary direction, size, all-release bases and thin cases | done | Joint and comparison files report ups, downs, medians, absolute medians and base counts. Dated thin cells and arithmetic chance references included. |
| 4 | Close audit and year-turn split | done | [22–29 Dec](details/t04_audit.csv) for state series. [Prior windows](details/t04_year_turn.csv) split at the last December session. No event return crosses New Year. |
| 4 | Chart | done | [TU from pre-print to four endpoints](charts/t04_jobs.png). |

## Sources wanted

- **China PMI** · Named survey medians before each release, complete dated order components and polls, longer direct HG and HSCEI minute histories. [Source notes](details/t01.md#sources-wanted).
- **US ISM** · Employment surveys before December 2013 and missing subsequent months, survey composition, exchange-verified clocks and longer direct cash DXY, ES and metal tapes. [Details](details/t02.md).
- **Euro inflation** · Spain’s INE is outside the permitted hosts. Named historic polls, complete early core and country data, current Eurex and Euribor contracts, and matched intraday cash BTP and Bund yields. [Details](details/t03_notes.md#sources-wanted).
- **US jobs** · Two-year cash ticks and longer cash DXY, ES and gold histories. Four early gold source archives returned 404. [Clocks and source limitations](details/t04_notes.md#sources-wanted).
