# Week-ahead surprises | C20

**[Read the week-ahead brief](brief.md)** · [Evidence and rejections](verdict.md) · [What could be verified](completeness.md)

The information cutoff is **26 Dec 2026, 12:55 Singapore**. The week runs from 28 December through 1 January. No result depends on a print from that week. [Source calendars](tables/calendar.csv) supply the eleven scheduled times. [Additional snapshots](tables/calendar_checks.csv) show alternative forecasts and clock discrepancies. All monetary trade figures are USD billions, claims and ADP are thousands, and growth rates are percentages.

| Use | Files |
|---|---|
| Current week | [Brief](brief.md), [JSON](leans.json), [all live models](tables/live_models.csv), [current inputs](tables/live_inputs.csv), [thresholds](tables/breakpoints.csv) |
| Monday ahead of Chicago | [Dallas scenarios](tables/chicago_scenarios.csv), [components and sensitivity](tables/regional_inputs.csv), [observed input sets](tables/regional_coverage.csv), [calculator](code/update_week.py) |
| Research record | [Fifteen findings](codex_research.json), [frozen plan](frozen.md), [rule list](code/rules.json), [summary scores](tables/scorecard.csv), [every split](tables/scores.csv), [small samples](tables/thin_cases.csv), [pooled tests](tables/placebo.csv) |
| Dated sources | [Japan, China and US](asia_notes.md), [Korea and India](krin_notes.md), [market data](market_notes.md), [source conflicts](tables/exceptions.csv) |
| Prices | [Above, below and near](tables/market_summary.csv), [right, wrong and pre-release drift](tables/market_leans.csv), [holidays](tables/market_holiday.csv), [individual windows](tables/market_events.csv) |

## How to read the records

- One object per release in **leans.json**. The first rule is the reference. Top-level **grade**, **hits** and **n** describe its historical survey performance on called dates, including both directions. **lean** follows the rule fixed in advance. **p** is null in the absence of a qualifying call. A missing live forecast gives **not tested** even when survey history exists.
- Each object's **rules** contains the three mechanical decisions, unthresholded corrections, gates, adjusted estimates and historical grades. When active, **side_hits**, **side_n** and **p** describe the proposed direction only. The probability is (hits + 1) / (calls + 2). A low value does not reverse the rule. The **seasonal** block, when present, is explicitly outside the survey comparison. Values in **inputs** are aligned to the target period and carry their own release times or conservative availability bounds.
- **market** gives one comparison instrument per country. Signs are oriented to each historical rule. US **same_direction** additionally restricts the sample to the current mechanical side. A missing comparison means no qualifying window. Market movements are descriptive. A single print can appear in more than one benchmark or asset panel. Do not add those counts together.
- The [research index](codex_research.json) covers the eleven reference tests and four additional findings. Its **n** counts all calls for that topic. The date is 26 December Singapore. The detailed numbers, small groups, alternatives and updated calendars live in the linked CSVs. Every time an input is absent, its absence is preserved.

## Provenance and changes

[Task on main](https://github.com/mayank201181/Claudemacrotrades/blob/651d7196e51c5ea003d5c3debefc7f78f3a676b2/astra_tasks/C20_week_ahead_leans_2026-12-26.md) was verified before use against SHA-256 **edc40830af7bea5757035819cfae840f63e6effc9accea7e897f555c5ab6d960**. [C19](../../astra_tasks/C19_ism_surprise_lean_2026-12-26.md) is the method reference. The scope and three-rule limit are C20's.

| Commit | Purpose |
|---|---|
| [0ce586b](https://github.com/mayank201181/Claudemacrotrades/commit/0ce586bdd63dadc3c7b35af7f1b759f38b37656c) · 12:52 SGT | Plan, score engine and rule specifications committed before the first score. The three files remain byte-identical. |
| [46304b3](https://github.com/mayank201181/Claudemacrotrades/commit/46304b39b20a410a3fb32a47ed85f445c1d8b4d5) · 12:55 SGT | Initial weekly source adapters and scoring runner before the first forecast evaluation. |
| [3dcf3bf](https://github.com/mayank201181/Claudemacrotrades/commit/3dcf3bfcc0db2b6313f71ba5b479ec278a27628e) · 12:55 SGT | Price windows, signs, comparisons and sources before the first market results. |

**Data repairs after freezing.** Forecasts were filled only where missing. Initial headlines supersede later actuals in the staged extracts. The initial US regional panel had a ten-month hole in both Dallas and Kansas City and sparse Dallas forecasts. [Contemporaneous captures](tables/regional_clocks.csv) restore the ten observations apiece and twelve pre-release Dallas forecasts including three existing print dates. The [source manifest](code/regional_sources.csv) fixes every snapshot to a digest. The [US audit](tables/us_first_prints.csv) corrects the 10 December claims first issue and two prior ADP paces. The [Japanese](tables/asia_first_prints.csv), [Korean](tables/krin_korea_releases.csv) and [Indian](tables/krin_india_releases.csv) checks identify print differences and survey sources. All scores and market windows were rerun on the final common panel.

**Input sensitivity.** In [regional inputs](tables/regional_inputs.csv), each row removes the named contribution from the cross-sectional average, leaving the other inputs equally weighted. The original scales, survey and threshold stay fixed. **Retained** counts existing calls with all inputs observed whose direction still clears that threshold. **Down retained** is the corresponding subset for below calls. **Lost call periods** gives the reference months of the exceptions. The last calculation on current data omits each available input in turn and leaves pending Dallas blank. There are no new accuracy scores or alternative selections.

**Source order and clocks**

1. Use [ForexFactory](https://github.com/amedrycki/ForexFactoryScraper/blob/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) first on covered events. Raw time is UTC. The [Investing archive](https://github.com/omarbesbes/Economic-Calendar-Scraper-Investing.com/tree/6e6b463ef1b3db163203d3d8ea08e0676de7f8ff) uses fixed UTC−04, including winter. [Comparisons](tables/crosscheck.csv) and [disputed clocks](tables/market_disputed.csv) cover the overlap. [Survey sensitivity](tables/survey_sensitivity.csv) keeps original decisions, prints and corrections fixed on paired dates with matching prints and clocks within 15 minutes. It changes only the comparison forecast. It is a diagnostic with no new selection or p-value.
2. Staged calendars on codex-inputs are [US](https://github.com/mayank201181/Claudemacrotrades/blob/7792980b2258142f7fba1bf44e82f86581b2423a/us_surveys/us_calendar_tradingview_20261226.csv) at 03:42:04 UTC and [non-US](https://github.com/mayank201181/Claudemacrotrades/blob/456d79b3b3db3a20efa6e7a19076093e4014301d/us_surveys/nonus_calendar_tradingview_20261226.csv) at 04:38:40 UTC. Use the explicit forecast only. Never use the preceding-value field to create a survey. Retain those forecasts when replacing staged revisions. The staged Fed component histories are revised and were left out. No unpublished month-end release enters any input.
3. Snapshot times bound calendar availability. The [two external calendars](tables/calendar_checks.csv) are pinned to 02:01:26 and 02:01:52 UTC. Both agree with the staged Dallas time, **10:30 EST**. FXStreet's Indian release time is one hour later than the staged one. The issuer schedule supports 16:00 IST. Korean trade's 09:00 KST flash is distinct from the 11:00 bulletin. See the [issuer audit](krin_notes.md). The US goods input called broad trade refers to October, released during the month of the advance November report. The November Japan plan was published with October IP.
4. The [claims state panel](https://github.com/omoissy/claims-radar/blob/4e27b1f8a422b367c67d28ae90b8c36179b595a6/data/sample/release_vintages.parquet) transcribes DOL reports. Select advance entries, exclude estimated and revised entries, pair with 52 weeks earlier and require at least 40 states or territories. [Report clocks](tables/state_clocks.csv) are matched to the national publication. The archive ends 10 December. The [17 December](https://github.com/448776129/news-aggregator/blob/55db39372964ca02da1e4af91f8e8fb916b96576/data/2026-12-17/finance.json) and [23 December](https://github.com/448776129/news-aggregator/blob/55db39372964ca02da1e4af91f8e8fb916b96576/data/2026-12-23/finance.json) filing reports are Jin10 items 20261217224104655800 and 20261223215237070800.
5. National agencies' original links identify the issuer. Where direct retrieval was unavailable, the archive URL or code pin identifies the public mirror used. Historical official files, archive snapshots and survey-day proxies have different levels of precision. Rates, energy and market sources may later revise. [Market receipts](tables/market_sources.csv) distinguish fetch time from observation time. All completed market windows end by 24 December. [Supplementary observations](tables/asia_context.csv) are a curated source ledger, kept outside the model.

## Reproduction

The [standalone engine](code/lean_engine.py) needs Python, NumPy and pandas. The weekly data adapters also use the [tested dependencies](code/requirements.txt) on Python 3.12. Use timezone-qualified input timestamps. Calendar sources stay in the ignored local cache. Public data and the pinned git objects are needed for a fresh raw-input build. No raw calendar dump is redistributed.

**No-download checks and scenarios** work from this directory with the repository files alone. The market check reconstructs all calls from the published walk and verifies 422 US conditional comparisons against the event ledger. The calculator itself uses only the standard library. The example values are scenarios. It prints JSON to stdout and never changes the archive.

```sh
python -B code/test_engine.py
python -B code/check.py
python -B code/markets_check.py
python -B code/update_week.py us_chicago --survey 55.9 --dallas 6.5
python -B code/update_week.py us_chicago --survey 56.6 --dallas 29.6
```

**Source rebuild.** The local repository must contain the pinned codex-inputs commit above. The following order reconstructs the data and replays the published price changes from this directory. The detailed source audit and qualitative headlines are editorial records.

```sh
python -B code/run.py --reload
python -B code/asia_context.py
python -B code/krin_context.py
python -B code/diagnostics.py
python -B code/markets.py --from-ledger
python -B code/markets_us.py
python -B code/markets_check.py
python -B code/publish.py
python -B code/report_tables.py
python -B code/check.py
```

Omit `--from-ledger` for a fresh retrieval of the underlying market bars. This is the slower path. Vendor retention, price revisions and clock coverage can change the result. Reuse the event changes to reproduce the original comparisons. The [price notes](market_notes.md) detail clock checks, rolls, quote orientation and admissible endpoints.

**Reuse on another release.** Supply events with columns `release,time_utc,period,actual,consensus` and features with `series,time_utc,period,actual,consensus`. Each feature row's period identifies the *target* release month (YYYY-MM) or week-ending date (YYYY-MM-DD). Its time is the input's actual publication time. Use a blank target actual for a future observation and leave a missing forecast blank. Provide a JSON list of specifications following [rules.json](code/rules.json). Each release needs a name, timezone, up to three rules, and weekly set to true for weekly reports. A seasonal benchmark must be requested explicitly. The standalone command below was tested on this week's matrices. It produces the walk panel, source ledger, scores, calibration, placebo family, small cases and grades.

```sh
python -B code/lean_engine.py .cache/events.csv .cache/features.csv code/rules.json .cache/replay --as-of 2026-12-26T04:55:00Z
python -B code/check.py --replay .cache/replay
```

Supply only target forecasts that were known by their release or the evaluation cutoff. The engine verifies feature publication times. An undated historical forecast field cannot prove the time at which a calendar last updated its survey. To preserve a single family, pass all releases together, or call the library's walk routine for each release and evaluate once on the combined full and exclusion panels.
