# Bank of Thailand · survey evidence and entry timing

[Scan](../stands_out.md) · [Inputs and checksums](t07_sources.csv) · [Event ledger](t07_events.csv) · [All pre-event splits](t07_states.md) · [Splits by surprise](t07_conditioned.csv)

**23 Dec 2026 at 15:00 SGT.** On 21 Dec at 08:06:06 SGT, Jin10 reported that 19 of 21 economists polled by Reuters expected the BoT to keep its policy rate at 1.00%. See item 20261221080606839800 in the dated news file. Calendar item 1001654286001 gives 07:00 UTC and a 1.00% forecast. This is an economist survey. Meeting-specific swap pricing is missing.

## Reuters evidence

The table separates five reported panel majorities, which pin down a median, from eight additional explicit Reuters hold-poll headlines without counts. Only the latter overlap the yield archive. No median is assigned to an ambiguous headline or inferred from the separate calendar. Poll date means the archived dispatch day. Early wire times are uncertain. Full item identifiers are in the event ledger.

D0 / +5 run from the last pre-decision close to the meeting-day mark / fifth subsequent session, separately by asset. USDTHB uses the simple percentage change between 17 NY closes. Thai 2y uses the difference in bp on SET sessions, with fixing time unconfirmed. A/B means above / at or below each asset’s own 50- then 200-session average at the starting mark.

| Meeting | Poll date | Panel | Call / actual % | Gap bp | FX trend | FX D0 / +5 | 2y trend · D0 / +5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2013-08-21 | 2013-08-20 | Hold headline | 2.50 / 2.50 | 0 | AA | +0.84 / +1.67 | BB · −1.1 / +11.3 |
| 2015-03-11 | 2015-03-10 | Hold headline | 2.00 / 1.75 | −25 | AA | +0.41 / −0.09 | BB · −13.5 / −15.7 |
| 2017-12-20 | 2017-12-18 | Hold headline | 1.50 / 1.50 | 0 | BB | +0.06 / −0.06 | AA · −3.1 / −3.5 |
| 2018-06-20 | 2018-06-18 | Hold headline | 1.50 / 1.50 | 0 | AA | +0.26 / +0.97 | AA · +0.2 / −4.3 |
| 2019-02-06 | 2019-02-04 | Hold headline | 1.75 / 1.75 | 0 | BB | +0.02 / +0.49 | AA · −0.3 / −0.8 |
| 2019-06-26 | 2019-06-24 | Hold headline | 1.75 / 1.75 | 0 | BB | −0.05 / −0.40 | BB · −0.2 / −6.9 |
| 2019-08-07 | 2019-08-05 | Hold headline | 1.75 / 1.50 | −25 | BB | +0.34 / +0.38 | BB · −10.8 / −23.5 |
| 2020-02-05 | 2020-02-03 | Hold headline | 1.25 / 1.00 | −25 | AA | +0.08 / +0.45 | BB · −2.0 / −11.9 |
| 2022-09-28 | 2022-09-26 | 22/25 | 1.00 / 1.00 | 0 | AA | −0.69 / −1.36 | — |
| 2025-12-17 | 2025-12-15 | 26/27 | 1.25 / 1.25 | 0 | BB | +0.07 / −1.15 | — |
| 2026-02-25 | 2026-02-23 | 21/27 | 1.25 / 1.00 | −25 | BB | −0.09 / +1.53 | — |
| 2026-06-24 | 2026-06-22 | 28/28 | 1.00 / 1.00 | 0 | AA | +0.51 / +0.39 | — |
| 2026-10-28 | 2026-10-26 | 26/26 | 1.00 / 1.00 | 0 | AA | −0.24 / −0.47 | — |

## Surprise and prior trend

Medians with n in parentheses. Positive surprises are higher rates. The [D05 public ledger](https://github.com/mayank201181/Claudemacrotrades/blob/5c360926425611cf7117ed200e3d19459bcc9025/research/d05/code/bot_events.csv) supplies meetings and the broader forecast comparison. It starts with 117 calendar estimates, 114 retrospectively collected and three captured before release. BoT survey records change three calls on 9 Mar and 24 Aug 2011 and 17 Dec 2014. The original calls and sources remain in the ledger. The adjustments leave every negative surprise unchanged. This comparison includes both Reuters samples alongside other sources.

**USDTHB %** · 13 Jan 2010 to 28 Oct 2026.

| Decision vs call | All | AA | AB | BA | BB |
| --- | ---: | ---: | ---: | ---: | ---: |
| All scheduled | −0.03 / +0.01 (125) | +0.02 / +0.30 (40) | −0.03 / +0.04 (17) | −0.09 / −0.27 (16) | −0.05 / −0.03 (52) |
| Reuters panel · lower | −0.09 / +1.53 (1) | — / — (0) | — / — (0) | — / — (0) | −0.09 / +1.53 (1) |
| Reuters panel · inline | −0.08 / −0.81 (4) | −0.24 / −0.47 (3) | — / — (0) | — / — (0) | +0.07 / −1.15 (1) |
| Reuters panel · higher | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) |
| Reuters hold title · lower | +0.34 / +0.38 (3) | +0.25 / +0.18 (2) | — / — (0) | — / — (0) | +0.34 / +0.38 (1) |
| Reuters hold title · inline | +0.06 / +0.49 (5) | +0.55 / +1.32 (2) | — / — (0) | — / — (0) | +0.02 / −0.06 (3) |
| Reuters hold title · higher | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) |
| Adjusted calendar · lower | +0.09 / +0.40 (10) | +0.25 / +0.44 (4) | — / — (0) | — / — (0) | −0.12 / +0.31 (6) |
| Adjusted calendar · inline | −0.04 / −0.03 (103) | 0.00 / +0.29 (33) | 0.00 / +0.13 (14) | −0.09 / −0.27 (16) | −0.04 / −0.03 (40) |
| Adjusted calendar · higher | +0.05 / +0.57 (4) | 0.00 / +0.96 (3) | +0.09 / +0.18 (1) | — / — (0) | — / — (0) |
| Forecast and actual hold · adjusted | −0.01 / +0.01 (81) | +0.01 / +0.30 (30) | +0.13 / +0.04 (9) | −0.09 / −0.14 (10) | −0.03 / −0.04 (32) |

**Thai 2y bp** · 12 Jan 2011 to 29 Sep 2021. Seven early dates lack 200 prior observations. All yield lookbacks begin in Jan 2011 because of stale 2010 marks. The last daily mark is 29 Oct 2021. There is no December 2026 pre-meeting state for this asset.

| Decision vs call | All | AA | AB | BA | BB | Short history |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All scheduled | −0.2 / −0.8 (86) | −0.4 / −1.0 (17) | +0.1 / +1.6 (12) | −0.3 / −3.6 (4) | −0.3 / −1.5 (46) | −0.2 / −0.9 (7) |
| Reuters panel · lower | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) |
| Reuters panel · inline | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) |
| Reuters panel · higher | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) |
| Reuters hold title · lower | −10.8 / −15.7 (3) | — / — (0) | — / — (0) | — / — (0) | −10.8 / −15.7 (3) | — / — (0) |
| Reuters hold title · inline | −0.3 / −3.5 (5) | −0.3 / −3.5 (3) | — / — (0) | — / — (0) | −0.7 / +2.2 (2) | — / — (0) |
| Reuters hold title · higher | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) | — / — (0) |
| Adjusted calendar · lower | −10.3 / −15.7 (7) | −16.4 / −20.7 (1) | −10.3 / −26.7 (1) | — / — (0) | −6.8 / −13.5 (5) | — / — (0) |
| Adjusted calendar · inline | −0.1 / −0.5 (77) | −0.4 / −0.9 (16) | +0.2 / +1.9 (11) | −0.3 / −3.6 (4) | 0.0 / −0.8 (39) | −0.2 / −0.9 (7) |
| Adjusted calendar · higher | −1.8 / +0.3 (2) | — / — (0) | — / — (0) | — / — (0) | −1.8 / +0.3 (2) | — / — (0) |
| Forecast and actual hold · adjusted | 0.0 / −0.2 (65) | −0.4 / −0.9 (16) | +0.2 / +1.9 (11) | −0.3 / −3.3 (3) | +0.1 / −0.2 (34) | −0.1 / −14.2 (1) |

## Yield response by entry day

Entries at D0 and +1 each reset the base to that day’s Thai 2y mark. Exit on the fifth SET session after D0. All columns are medians in bp. Parentheses report the count moving lower. Differences of medians need not equal median changes. D0 may miss some reaction if the series fixes early.

| Decision vs call | n | Pre → D0 | Pre → +1 | Pre → +5 | D0 → +5 | +1 → +5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reuters hold headline, cut | 3 | −10.8 | −14.7 | −15.7 | −9.9 (3/3) | −2.2 (3/3) |
| Adjusted calendar, cut miss | 7 | −10.3 | −15.4 | −15.7 | −6.7 (7/7) | −1.0 (5/7) |
| Adjusted calendar, expected hold | 65 | 0.0 | +0.2 | −0.2 | −0.4 (38/65) | 0.0 (31/65) |

From +1 to +5 the seven calendar misses ranged from −6.5 to +1.9 bp. All three Reuters hold headlines followed by cuts came with yields below both prior means. There is no equivalent observation above both means.

## Historical Thai moves matched on the 21 Dec FX state

These seven meetings use the 21 Dec 2026 USDTHB setup, including US 2y, restricted to dates with both outcomes. Selection uses no current Thai yield. The [standard ranking](t07_states.md) uses all 125 meetings for FX and a 2021 reference for historical yields.

| Decision | Distance | FX trend | FX D0 / +5 % | 2y trend | 2y D0 / +5 bp |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2014-06-18 | 0.51 | AA | −0.24 / −0.15 | AB | +0.2 / +5.6 |
| 2015-09-16 | 0.55 | AA | −0.18 / +0.84 | AB | +1.7 / +1.4 |
| 2015-06-10 | 0.59 | AA | −0.33 / −0.30 | BB | −2.6 / −8.0 |
| 2015-12-16 | 0.63 | AA | −0.20 / +0.29 | AB | +0.5 / +0.6 |
| 2012-06-13 | 0.64 | AA | −0.09 / −0.01 | BB | −1.3 / −4.9 |
| 2014-11-05 | 0.77 | AA | +0.26 / +0.53 | BB | −3.6 / −5.0 |
| 2014-01-22 | 0.79 | AA | 0.00 / +0.07 | BB | +0.8 / +2.7 |

## Data checks and clocks

- USDTHB uses OANDA through 1 Dec 2026 and Yahoo THB=X thereafter. OANDA timestamps the opening at 17 NY on the preceding calendar date. Drop weekends, 1 Jan and 25 Dec. Use Yahoo’s 16–17 NY hourly close, then the 16:59 minute on 21 Dec. The 16 overlapping marks differ by less than 0.16%. At the alternative Fed H.10 noon NY mark, the ten calendar cut misses give +0.08 / +0.42 (10) in % from the prior fix to D0 / +5.
- The Thai 2y series is the academic file’s Thailand_2yr field in yield %. Of 2,825 weekdays, 187 fall outside the SET calendar and 44 of those move. Among retained dates in 2011–21, 157 of 2,637 changes are flat. Retaining every weekday gives −10.3 / −15.7 (7) bp for the same seven misses and −7.4 bp from D0 to +5. No holiday values are interpolated.
- The two independent SET calendars differ on 6 dates in 2011–21. Substituting CNBC SETI leaves the pre, D0, +1 and +5 marks unchanged for all 86 scheduled decisions with yield coverage.
- 1,412 common changes in the accompanying Thai 10y and a separate Investing.com archive from 2016-01-04 to 2021-10-29 correlate 0.81 on the same date and 0.23 / 0.08 against the preceding / following move. This checks the file dates only. The 2y fixing time and precise benchmark remain unverified. We drop 2010 from rates and their lookbacks. 147 of 241 moves were zero, including a run of 32 identical marks.
- The 20 Mar 2020 emergency came at 14:20 UTC, after Thai trading. It has no survey and overlaps the next meeting. Separately, USDTHB from 19 Mar to 20 / 27 Mar moved +0.35 / −0.02% and Thai 2y from 20 Mar to 23 / 30 Mar moved −11.9 / −20.8 bp, n=1 each. Eight 2010 scheduled meetings have wire dates without precise times.
- USDTHB uses US 2y in the full state comparison. As a cross-check, below are the same FX outcomes in % by domestic 2y move through the last available Thai mark on or before the prior NY close. The Thai 2y analysis uses its own changes. The 17 annual CFTC financial futures files covering 2010–26 list no matching contract.

| Domestic yield lookback | Rose | Flat or fell | Unavailable n |
| --- | ---: | ---: | ---: |
| 5 SET observations | −0.04 / −0.07 (43) | −0.01 / +0.14 (43) | 39 |
| 21 SET observations | −0.09 / +0.04 (35) | +0.01 / +0.03 (50) | 40 |
