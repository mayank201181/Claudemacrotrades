# C32 | Coverage and independent checks

**4,434 registered comparisons. 4,257 have at least one completed date.** No result met all three conditions. This audit separates completed work from the limits of the inputs. “Done” means the requested comparison ran on the stated basis. A rule can have zero events. “Partial” flags incomplete data, an important proxy or a clock qualification. “Not done” means that the requested inference was unavailable.

The [source brief](https://github.com/mayank201181/Claudemacrotrades/blob/8dadf3ab70ef1751f425771c15cd55c54a76d33e/astra_tasks/C32_curves_spreads_links_2026-12-27.md) was read after fetching origin. Its SHA-256 matched `a0ecb4b4163eea69d787da089e90d7fd019fdbcafd383b30a53df09715eff5b6`. The anchor was `8dadf3ab70ef1751f425771c15cd55c54a76d33e`. The Singapore snapshot is 27 December 2026, 00:25:31. All observation dates are local. [How to read and replay](README.md)

## Independent verification

A separate agent was given only the written protocol, raw cache locations and the five named comparisons. It did not read the first code, tables or answers. Its [standalone program](independent.py) uses the standard library, openpyxl and holiday calendars. The [comparison](audit.py) checks observation, information, entry and exit dates, individual outcomes, ordinary counts, and both era summaries. Date hashes in [the audit](independent_audit.csv) use newline separators. The test register uses vertical bars.

| Statistic | Primary | First blind | Clarified blind | Ordinary | Early / late n | Difference after clarification |
|---|---:|---:|---:|---:|---:|---:|
| High MOVE and low VIX, five-day S&P daily size | 0.438045% | 0.438045% | 0.438045% | 0.793973% | 8 / 7 | 0 |
| US fly bottom 5% of a year, 20-day S&P | +2.237954% | +2.237954% | +2.237954% | +1.215126% | 64 / 25 | 0 |
| SOX ahead, 20-day SOX less S&P | −1.402895% | −1.402895% | −1.402895% | +0.488733% | 18 / 17 | 0 |
| Positive stock–bond crossing, next 20-day correlation | −0.023332 | −0.023332 | −0.023332 | −0.307036 | 26 / 10 | 0 |
| HY wider as VIX falls, next five-day OAS | −4.5 bp | −4.0 bp | −4.5 bp | −2 bp | 186 / 78 | 0 |

- The first reading required one HY change for its sign, compressed duplicate release batches before computing daily changes and used release date at the era boundary. It found 263 HY dates, 186 early and 77 late. The 21 earlier changes needed to define z, preserving the daily grid for changes and exclusion, retaining the last print per release for **signals**, and using the observation exit for the era boundary yielded 264. Of 226 overlapping dates, eight had changed windows. The clarification was made without giving the verifier the target figures. Exit publication still had to precede the snapshot.
- The MOVE event median and dates were unchanged. Its first ordinary sample had 6,282 dates and median 0.793906%, versus 6,283 and 0.793973% with the clarified convention. No initial discrepancy on the other three tests. The `--first-reading` switch reproduces the first calculation.
- All **439 test-date records** now agree, including clocks and split counts. The largest absolute difference from a saved individual response was below 0.00000005 in native units, consistent with CSV precision. There are no mismatched dates. These five samples are separate tests, not 439 independent macro shocks.

## Change log after the freeze

1. [ac78c7f](https://github.com/mayank201181/Claudemacrotrades/commit/ac78c7f307e1a3b92c0ea07f194fbfb9f9f507fd) was committed and pushed before the first market replay. Its 61 synthetic tests passed. The first market load stopped on the Bundesbank file's extra `Stand vom` metadata line, before constructing events. [e49a1b8](https://github.com/mayank201181/Claudemacrotrades/commit/e49a1b8c0fd4145365883d0ee52e973f934cb33e) reads the first dated row after that marker. No curve observations or sources were substituted.
2. The first completed replay exposed exact monetary ties scored with floating point residuals. Five late gross differences between −0.000000000000030 and −0.000000000000014 were treated as reversals. [3e4f97d](https://github.com/mayank201181/Claudemacrotrades/commit/3e4f97d82776fc0ca15fe69ac0d03f567452605b) restores the existing ten-decimal change precision for scoring ties. The [comparison log](precision_audit.json) records all five D to C changes. Tie-aware ranks changed 989 raw p-values. **All 4,434 date sets**, market z records, switches and receipts were unchanged, as were the minimum q, all B rows and zero discoveries. No event rule, cutoff, match, draw, cost or grading condition changed.
3. The original environment could import two packages with conflicting installation constraints. The clean installation pins a compatible xarray for the same pandas version. The full replay reproduced the numerical tables and case ledgers. Subsequent presentation edits affect Watch sentences and C/D explanations only. Prior agreement judgements, charts and the audit were prepared after replay.

## Shared rules and outputs

| Request | Status | Evidence or limitation |
|---|---|---|
| Coordination, time and public sources | Done | One coordinator, three data agents and one separate blind verifier. Under seven hours. Pinned public source files, permitted publishers and two files on the requested input branch. No private datasets. |
| Literature and repositories first | Done | [14 earlier sources](prior_research.csv). The first commit has the scan before its agreement field was completed. |
| Reuse earlier readers | Done | Main C13 price and NY session readers, C15 orientation conventions, C17 issuer reader, official rates, inflation and EIA loaders. C18 archive pins and minute decoders, C19/C20 calendar pins and C23 cleaning and switch conventions. See the source notes below. |
| At least 55 markets | Done | 56 named inputs with closes, 55 with usable daily z. 54 named markets have some OHLC including separate benchmark candles. Eight other distinct inputs with OHLC are SOX, SPXEW, CAC, MIB, IBEX, EXV1, RB and HO. This gives **62** before counting alternate ranks or duplicate venue histories. |
| Complete OHLC on every requested instrument | Partial | 45 named markets with native bars, nine with distinct benchmark histories, two with closes only. No carry or invented intraday range. Details by market below. |
| Local closes and availability | Partial | [Each clock](markets.csv), [release rules](frozen.md) and observation, information, entry and exit dates in the [ledger](dates.csv.gz). Conservative historical release rules. The archives do not establish every original posting time or unrevised vintage. |
| FX day at 17:00 New York | Done | [NY source and DST checks](fx_sources.md) and [coverage by feed](fx_coverage.csv). Gaps stay blank. A completed final hour does not prove a fresh transaction in the last minute. |
| Independent FX day-label check | Partial | [All alignments](fx_shift.csv). All 20 testable Yahoo daily series fit the previous weekday best since 2019, versus six of 20 through 2018. CNH daily lacked prices. Hourly CNH matched OANDA on the same date, r 0.9969 on 484 returns. No daily Yahoo FX used. |
| Roll jumps | Partial | [5,158 market-switch rows](roll_dates.csv) including repeated front references and five AU cash-line changes. 3,526 use same-contract bridges, 1,632 omit the change. Generic metal switches and some generic front calendars are estimates. A removed day loses its genuine move too. |
| 21 prior sessions × 1.2533, z, big days and floors | Done | [313,930 daily z records](market_z.csv.gz), 21,894 big. [Floor and use count](markets.csv). MYR cannot form a 21-session scale. |
| Freeze and no selection on later performance | Done | [Locked rules](frozen.md) and code. Fixed direction, windows, activation, costs, exclusions and reporting of failures. Historical stability split, no untouched prospective period. |
| Report both eras separately | Done | [tests.csv](tests.csv) has pre and post counts, ordinary medians, costs, net, hit rates and matches for each row. Exit dates cannot cross 2019. |
| Calendar clustering | Done | One row per information date per test. Equal-date pools and class stress. 489,851 test-date records on 6,822 distinct dates across the study. Overlap across hypotheses and sparse neighbouring dates still limit independence. |
| 2,000 common circular shifts | Done | [Draw ledger](placebo.csv). Same weekday offset for all tests per draw. No-overlap rotations count against rejection. The weakest overlap is in single-tenor auctions. |
| 10% false discovery | Done | One adjustment on all 3,882 individual and 552 pooled rows including zero counts. 190 raw p-values below 0.05. Lowest adjusted q 0.738631. |
| Drop the two best years | Done | Best years identified separately for each row by total signed after-cost outcome. The result and retained n are beside the original. |
| Drop 2008 and 2020 | Done | Joint removal from event and ordinary dates. See `drop_crises_n` and `drop_crises_edge`. |
| Drop each asset class | Done | [Seven exclusions](class_stress.csv) by signal or outcome, both periods, both core horizons. [Fresh adjusted cuts](class_cut.csv) all have zero passes. |
| Round-trip estimates and references | Done | [Fixed assumptions](frozen.md) by market. Quote medians are gross. Response costs and net outcomes appear in the register and ledger. Statistics carry zero transactional cost. |
| Grades, matches, failure explanations | Done | A 0, B 416, C 2,510, D 1,508. [Failure note](rejected.md) plus a `why` on every C/D row. D covers a sustained move the wrong way as well as a later reversal. |
| 3–9 observations | Done | [7,668 rows](thin.csv) covering 246 individual comparisons in the full sample, 415 early and 568 late. Every date, response, cost, exact sign probability and full-sample shift p. Era and full rows can overlap. |
| Current conditions and Watch cards | Done | [500 screens](today.json). 293 valid and current. [26 active](watch_candidates.json), eight new on two information dates, 18 repeats. 23 stale hits excluded. Counts and dates at both horizons. |
| Five-line answer and research object | Done | [Verdict](verdict.md) under 200 lines. [Structured headline](codex_research.json) reports the pooled equity test in quote direction. Base rate is the ordinary share of declines exceeding cost. |
| Three charts | Done | [Curves](01_curves.png), [crude](02_wti.png), [volatility](03_volatility.png). [Rendering code](charts.py). |
| Code, tests, source trail and separate raw check | Done | 73 tests passed in an isolated environment. [Replay](README.md), [output validations](test_outputs.py), [blind check](independent.py) and all [differences](independent_audit.csv). CSV files contain derived measures and provenance. No raw price panel is published. |
| Research-only delivery | Done | The feature branch changes only `research/c32/`. No integration, SQL, main or data branch write, release or trading advice. |

## Primary register

The next tables count **comparisons with a completed outcome / comparisons specified**, excluding pooled rows. They do not count events. Counts for each exact condition and horizon are in [tests.csv](tests.csv). A zero is retained if a threshold never fired or a target did not finish.

### Rates

All domestic slopes include the four bull or bear and steepening or flattening combinations. The fly and cross-country spreads use widening and narrowing. The register tests 1-, 5- and 20-session shocks and both tails of trailing 1, 5 and 10 years against the curve, issuer yield, local equities and USD9.

| Market | Status | Completed / specified | Basis or gap |
|---|---|---:|---|
| US_2s5s | Done | 144 / 144 | Treasury par curve, same evening. |
| US_2s10s | Done | 144 / 144 | Treasury par curve, same evening. |
| US_5s30s | Partial | 136 / 144 | 30y CMT hiatus in 2002–06. No return, feature or level window spans the break. |
| US_2s5s10s | Done | 96 / 96 | Treasury par curve, same evening. |
| DE_2s5s | Done | 144 / 144 | Bundesbank Svensson zero yields. |
| DE_2s10s | Done | 144 / 144 | Bundesbank Svensson zero yields. |
| DE_5s30s | Done | 144 / 144 | 30y Svensson series starts in August 2000. |
| DE_2s5s10s | Done | 96 / 96 | Bundesbank Svensson zero yields. |
| UK_2s5s | Done | 144 / 144 | BoE nominal zeros, T+1 and year-end pause. |
| UK_2s10s | Done | 144 / 144 | BoE nominal zeros, T+1 and year-end pause. |
| UK_5s30s | Partial | 128 / 144 | 30y spot starts in 2016. Neither ten-year edge fired. |
| UK_2s5s10s | Done | 96 / 96 | BoE nominal zeros, T+1 and year-end pause. |
| JP_2s5s | Done | 142 / 144 | Pre-July 2010 cash then MoF. Windows restart at the switch. |
| JP_2s10s | Done | 136 / 144 | Pre-July 2010 cash then MoF. Windows restart at the switch. |
| JP_5s30s | Done | 136 / 144 | Pre-July 2010 cash then MoF. Windows restart at the switch. |
| JP_2s5s10s | Done | 96 / 96 | Pre-July 2010 cash then MoF. Windows restart at the switch. |
| AU_2s5s | Partial | 136 / 144 | Daily F2 observations. Only the last observation per weekly release can trigger. |
| AU_2s10s | Partial | 136 / 144 | Daily F2 observations. Only the last observation per weekly release can trigger. |
| AU_5s30s | Partial | 112 / 144 | F16 nominal cash approximation from October 2016, weekly batches. No ten-year window. No five-year hit. |
| AU_2s5s10s | Partial | 88 / 96 | Daily F2 observations. Only the last observation per weekly release can trigger. |
| US-DE_10y | Done | 96 / 96 | US par versus German zero yield. Wait for both. |
| US-JP_10y | Done | 95 / 96 | Japanese publication lag. One long-lookback dollar result lacks a completed date. |
| FR-DE_10y | Done | 88 / 96 | French benchmark then TEC. Source change restarts the window. |
| IT-DE_10y | Partial | 96 / 96 | Daily Italian benchmark ends 13 March 2026. No monthly interpolation. |
| ES-DE_10y | Partial | 88 / 96 | Benchmark bid then Spanish maturity bucket with T+3 availability. Last available 21 December. |

### Sale outcomes and prior concessions

[Sources, definitions and clocks](auction_sources.md) · [Dates by issuer](auction_coverage.csv) · [Independent calendar check](auction_crosscheck.csv) · [Source receipts](auction_receipts.csv)

Every tenor has cover. The test count includes the pre-sale concession and rally comparisons. Published UK and Japanese dispersion tails differ from a when-issued surprise. The first response interval starts at the next eligible close. Outcome horizons are 1, 2, 5, 10 and 20 sessions.

| Issuer and tenor | Status | Cover / tail observations | Completed / specified | Limits |
|---|---|---:|---:|---|
| US10 | Partial | 275 / 0 | 12 / 12 | Reported cover including reopenings. No authenticated pre-sale when-issued yield. |
| US30 | Partial | 228 / 0 | 12 / 12 | Cover including reopenings. No when-issued yield and a 30y cash hiatus. |
| JP10 | Done | 324 / 324 | 24 / 24 | Competitive cover and stop yield minus yield at the weighted average price. |
| JP20 | Partial | 299 / 299 | 24 / 24 | Both demand fields. The pre-sale yield feature starts after the 2010 launch. |
| JP30 | Partial | 229 / 205 | 24 / 24 | Cover throughout. Dispersion tails begin April 2007. |
| JP40 | Partial | 97 / 0 | 12 / 12 | Single-price auctions. No average-price tail. Earlier backfills are responses only. |
| DE10 | Partial | 284 / 0 | 12 / 12 | Coverage of allotment only. Accepted prices do not supply an exact published tail. |
| DE30 | Partial | 151 / 0 | 12 / 12 | Eligible tranches combined. No exact published yield tail. |
| UK10 | Done | 221 / 221 | 19 / 24 | DMO cover and reported tail. No short-tail event crossed the threshold. |
| UK30 | Partial | 127 / 127 | 19 / 24 | Both DMO fields. Fitted 30y yields only from 2016. No qualifying short tail. |

### Energy

[Methods and delivery gaps](energy_sources.md) · [Inputs](energy_receipts.csv) · [Contribution accounting](contributions.csv). Every month 12 design includes both ordinary backwardation shocks and exact crossings through flat. Physical and financial outcomes use their own clocks.

| Spread | Status | Completed / specified | Basis or gap |
|---|---|---:|---|
| BRN_1v12 | Partial | 32 / 32 | ICE pair from 2003 through April 2023, named NYMEX months in 2026. No paired 2024–25. |
| WTI_1v12 | Done | 32 / 32 | Named or ranked pair back to 2000. UTC daily bins in 2023–25 delayed one weekday, with fresh segments. |
| NG_1v12 | Partial | 32 / 32 | US pair through October 2023 and in 2026. Missing 2024–25. |
| TTF_1v12 | Not done | 0 / 32 | 24 joint dates, no continuous usable window, last 20 May 2026. No substitutes in the month 12 test. |
| Brent-WTI | Done | 20 / 20 | Contemporaneous front contracts. Brent changes venue after 12 April 2023. |
| TTF-Henry | Partial | 20 / 20 | USD per MMBtu using NY EURUSD. Cross-venue gap in 2017–18. Physical Dutch results have a longer interruption. |
| gasoline | Done | 16 / 16 | RBOB times 42 less WTI from the current contract family in 2005. |
| distillate | Done | 16 / 16 | NY Harbor heating oil times 42 less WTI. Product specification changes over the sample. |
| 321 | Done | 20 / 20 | 28 gallons of RB plus 14 of HO less one barrel of WTI, starting in 2005. |
| WTI_1v4 | Partial | 32 / 32 | Supplementary EIA ranks through April 2024. |
| NG_1v4 | Partial | 32 / 32 | Supplementary EIA ranks through April 2024. |
| TTF_1v4 | Partial | 24 / 32 | Separate Eikon panel in 2013–17. At most two cases per test. No completed 20-session spread outcome. |

### Metal, equity, correlation, credit and volatility tests

A gap of two normal months means a 20-session divergence of at least twice its earlier normal monthly scale. The persistent metal break is a separate 20-session run of opposite rolling correlations. Each equity pairing includes both sides, the gap and the individual leg responses.

| Link | Status | Completed / specified | Basis or gap |
|---|---|---:|---|
| GOLD-real | Done | 24 / 24 | Treasury real 10y from January 2003. |
| GOLD-USD | Done | 24 / 24 | All nine NY pairs required, joint history from January 2005. |
| gold-macro | Done | 16 / 16 | Joint real-yield and dollar inverse gap with half the weight on each driver. |
| gold-silver | Done | 12 / 24 | Two-sided log gap. Neither persistent negative-correlation rule fired. |
| copper-gold | Done | 24 / 24 | Two-sided log gap and wrong-sign correlation runs. |
| CuAu-yield | Done | 24 / 24 | Copper/gold log ratio against nominal US 10y changes. |
| SOX-SPX | Done | 12 / 12 | Both US price indices from 2000. |
| KOSPI-SOX | Done | 12 / 12 | Korea closes before SOX. Entry on a subsequent mutual session. |
| TAIEX-SOX | Done | 12 / 12 | Taiwan closes before SOX. All cases are thin. |
| HSCEI-CSI | Done | 12 / 12 | CSI 300 from launch in April 2005. |
| equal-cap | Done | 12 / 12 | Actual S&P equal and cap-weighted indices. Equal weight starts December 2006. |
| banks-Bund | Partial | 12 / 12 | SX7P versus German 10y less 2y. Named index ends 20 February 2026. |
| bankETF-Bund | Done | 12 / 12 | EXV1 is a separate proxy from January 2009. No fill of the index. |
| stock-bond | Done | 16 / 16 | Both directions through zero on 60 sessions. Future correlations use new windows. |
| three-down | Done | 6 / 6 | Three separate native scales. The gold window count differs at 20 sessions. |
| HY-VIX | Done | 12 / 12 | ICE US HY OAS through 23 December 2026 and VIX. HY waits a US business day. |
| MOVE-VIX | Partial | 12 / 12 | Named MOVE through 13 March 2026. The attempted extension matched all 1,400 overlapping values but required 1,500. The conflicting ticker name rules out accepting the extension. |

## Requested market inventory

[Market details](markets.csv) · [Public market receipts](market_receipts.csv) · [Overlap checks](overlap.csv) · [FX receipts](fx_receipts.csv) · [FX timestamp checks](fx_shift.csv). The input counts describe the fetched native table. “Public” is the latest usable observation after release lags. Full bars include only coherent observed ranges. A number with **ref** is an independent yield candle series, whose dates and vintage are separate from the official closes. A stale age compares with the expected latest local session. A natural reporting lag can make a source stale for the screen.

| Market | Status | First | Public | Closes | OHLC | Daily z | Coverage note |
|---|---|---|---|---:|---:|---:|---|
| AUDUSD | Partial | 2000-01-03 | 2026-12-24 | 6,997 | 6,727 | 6,975 | Minute prefix, OANDA and verified NY hourly closes. |
| EURUSD | Partial | 2000-01-03 | 2026-12-24 | 6,998 | 6,717 | 6,976 | Minute prefix and OANDA. Some hourly ranges incomplete. |
| GBPUSD | Partial | 2000-01-03 | 2026-12-24 | 6,994 | 6,726 | 6,972 | Minute prefix, OANDA and verified NY hourly closes. |
| NZDUSD | Partial | 2000-01-03 | 2026-12-24 | 6,988 | 6,717 | 6,966 | Minute prefix, OANDA and verified NY hourly closes. |
| USDBRL | Partial | 2024-03-11 | 2026-12-23 | 702 | 3 | 680 | Only three complete hourly sessions. Stale by 1 days. |
| USDCAD | Partial | 2000-01-03 | 2026-12-24 | 6,997 | 6,727 | 6,975 | Minute prefix, OANDA and verified NY hourly closes. |
| USDCHF | Partial | 2000-01-03 | 2026-12-24 | 6,997 | 6,728 | 6,975 | Minute prefix, OANDA and verified NY hourly closes. |
| USDCNH | Partial | 2011-02-07 | 2026-12-24 | 4,082 | 4,079 | 4,028 | Offshore only. Daily chart label unverified. |
| USDIDR | Partial | 2024-03-12 | 2026-12-07 | 139 | 0 | 17 | No 24-hour range. Terminal-hour closes only. Stale by 17 days. |
| USDINR | Partial | 2024-03-12 | 2026-12-07 | 272 | 24 | 154 | Hourly only. Few complete NY sessions. Stale by 17 days. |
| USDJPY | Partial | 2000-01-03 | 2026-12-24 | 6,996 | 6,715 | 6,974 | Minute prefix and OANDA. Some hourly ranges incomplete. |
| USDKRW | Partial | 2024-03-11 | 2026-12-24 | 698 | 211 | 676 | Hourly only. No assumption of local liquidity at NY close. |
| USDMXN | Partial | 2004-11-05 | 2026-12-24 | 5,704 | 5,701 | 5,678 | OANDA and verified NY hourly closes, partial ranges. |
| USDMYR | Partial | 2024-03-14 | 2026-11-20 | 8 | 0 | 0 | No 24-hour range or valid prior 21-day scale. Stale by 34 days. |
| USDNOK | Partial | 2005-01-03 | 2026-12-24 | 5,701 | 5,698 | 5,679 | OANDA from 2005. No usable earlier minute series. |
| USDPHP | Partial | 2024-05-06 | 2026-12-22 | 294 | 110 | 230 | Short hourly history with gaps. Stale by 2 days. |
| USDSEK | Partial | 2005-01-03 | 2026-12-24 | 5,699 | 5,695 | 5,677 | OANDA from 2005. No usable earlier minute series. |
| USDSGD | Partial | 2002-12-20 | 2026-12-24 | 5,710 | 5,707 | 5,679 | OANDA and verified NY hourly closes, partial ranges. |
| USDTHB | Partial | 2004-11-05 | 2026-12-24 | 5,687 | 5,682 | 5,663 | OANDA and verified NY hourly closes, partial ranges. |
| USDTWD | Partial | 2024-03-11 | 2026-12-24 | 706 | 435 | 684 | Short hourly history. |
| USDZAR | Partial | 2002-12-27 | 2026-12-24 | 5,705 | 5,702 | 5,678 | OANDA and verified NY hourly closes, partial ranges. |
| AU10 | Partial | 2000-01-04 | 2026-12-16 | 6,792 | 355 ref | 6,770 | Official closes only. AU10_RANGE bars 2023-11-01 to 2025-03-28. Stale by 8 days. |
| DE10 | Partial | 2000-01-03 | 2026-12-23 | 6,855 | 3,083 ref | 6,833 | Official closes only. DE10_RANGE bars 2012-10-24 to 2024-12-30. |
| DE2 | Partial | 2000-01-03 | 2026-12-23 | 6,855 | 1,490 ref | 6,833 | Official closes only. DE2_RANGE bars 2012-10-23 to 2018-09-14. |
| JP10 | Partial | 2000-01-04 | 2026-12-24 | 6,718 | 4,421 ref | 6,674 | Official closes only. JP10_RANGE bars 2006-02-07 to 2024-03-15. |
| UK10 | Partial | 2000-01-04 | 2026-12-17 | 6,814 | 1,263 ref | 6,792 | Official closes only. UK10_RANGE bars 2017-12-13 to 2022-12-13. Stale by 7 days. |
| US10 | Partial | 2000-01-03 | 2026-12-24 | 6,748 | 6,736 ref | 6,726 | Official closes only. US10_CBOE bars 2000-01-03 to 2026-12-24. |
| US2 | Partial | 2000-01-03 | 2026-12-24 | 6,748 | 3,241 ref | 6,726 | Official closes only. US2_RANGE bars 2012-10-26 to 2025-10-22. |
| US30 | Partial | 2000-01-03 | 2026-12-24 | 5,754 | 6,736 ref | 5,710 | Official closes only. US30_CBOE bars 2000-01-03 to 2026-12-24. |
| US5 | Partial | 2000-01-03 | 2026-12-24 | 6,748 | 6,735 ref | 6,726 | Official closes only. US5_CBOE bars 2000-01-03 to 2026-12-24. |
| ASX200 | Done | 2000-04-03 | 2026-12-24 | 6,754 | 6,754 | 6,732 | Native daily candles from the first clean date. |
| BOVESPA | Done | 2000-01-03 | 2026-12-23 | 6,685 | 6,685 | 6,663 | Native daily candles from the first clean date. |
| CSI300 | Partial | 2005-04-08 | 2026-12-25 | 5,278 | 4,124 | 5,256 | From launch. Earlier records are close-only. |
| DAX | Done | 2000-01-03 | 2026-12-23 | 6,852 | 6,852 | 6,830 | Native daily candles from the first clean date. |
| FTSE | Done | 2000-01-04 | 2026-12-24 | 6,817 | 6,817 | 6,795 | Native daily candles from the first clean date. |
| HSCEI | Done | 2000-01-03 | 2026-12-24 | 6,649 | 6,649 | 6,627 | Native daily candles from the first clean date. |
| HSI | Done | 2000-01-03 | 2026-12-24 | 6,649 | 6,649 | 6,627 | Native daily candles from the first clean date. |
| JCI | Done | 2000-01-04 | 2026-12-23 | 6,541 | 6,541 | 6,519 | Native daily candles from the first clean date. |
| KOSPI | Done | 2000-01-04 | 2026-12-24 | 6,642 | 6,642 | 6,620 | Native daily candles from the first clean date. |
| NDX | Done | 2000-01-03 | 2026-12-24 | 6,786 | 6,786 | 6,764 | Native daily candles from the first clean date. |
| NIFTY | Partial | 2000-01-03 | 2026-12-24 | 6,651 | 4,727 | 6,629 | Index closes extend before native OHLC. |
| NKY | Done | 2000-01-04 | 2026-12-25 | 6,608 | 6,608 | 6,586 | Native daily candles from the first clean date. |
| RTY | Done | 2000-01-03 | 2026-12-24 | 6,786 | 6,786 | 6,764 | Native daily candles from the first clean date. |
| SPX | Done | 2000-01-03 | 2026-12-24 | 6,786 | 6,786 | 6,764 | Native daily candles from the first clean date. |
| STI | Done | 2000-01-03 | 2026-12-24 | 6,753 | 6,753 | 6,731 | Native daily candles from the first clean date. |
| SX5E | Partial | 2000-01-03 | 2026-12-23 | 6,798 | 4,941 | 6,776 | Index closes extend before native OHLC. Stale by 1 days. |
| TAIEX | Done | 2000-01-04 | 2026-12-24 | 6,598 | 6,598 | 6,554 | Native daily candles from the first clean date. |
| TOPIX | Partial | 2000-01-04 | 2026-12-25 | 6,608 | 5,562 | 6,586 | TPX prefix before native OHLC. |
| BRN | Partial | 2003-04-11 | 2026-12-24 | 6,073 | 4,612 | 5,985 | ICE then NYMEX. Matching BZ ranges are a proxy. |
| NG | Partial | 2000-01-04 | 2026-12-24 | 6,756 | 6,318 | 6,681 | EIA then NYMEX. Ranges require an exact close match within source precision. |
| TTF | Partial | 2010-01-04 | 2026-12-24 | 3,796 | 3,235 | 3,512 | Eikon then NYMEX. Venue and 2017–18 gap. |
| WTI | Partial | 2000-01-04 | 2026-12-24 | 6,759 | 6,355 | 6,683 | EIA then NYMEX. Retain signed crude, range only where verified. |
| COPPER | Done | 2000-08-30 | 2026-12-24 | 6,305 | 6,305 | 5,968 | COMEX from first clean date. Generic switches estimated. |
| GOLD | Done | 2000-08-31 | 2026-12-24 | 5,841 | 5,841 | 5,261 | COMEX from first clean date. Generic switches estimated. |
| SILVER | Done | 2000-08-30 | 2026-12-24 | 5,704 | 5,704 | 5,127 | COMEX from first clean date. Generic switches estimated. |
| VIX | Done | 2000-01-03 | 2026-12-24 | 6,786 | 6,786 | 6,764 | Native daily candles from the first clean date. |
