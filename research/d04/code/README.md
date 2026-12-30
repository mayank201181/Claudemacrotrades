# D04 · Data, windows and replay

[Read the scan](../stands_out.md) · [Digest](../codex_research.json) · [Public source receipts](source_receipts.csv)

The cut is **17 Dec 2026 New York**. No Asian cash market had completed the 18 Dec session. Observation dates govern the cutoff. A later publication can confirm a prior market close. A new trading session cannot replace it. For instance, Japan’s MoF published the 17 Dec observed curve on the 18th. The 18 Dec BoJ and Malaysia entries contain only pre-release information.

## Reproduce the report

From the repository root in a Python 3.12 environment with the [listed packages](requirements.txt), run the following.

```sh
python -B research/d04/code/rebuild.py
```

This reads the checked-in event files and the monthly bridge, regenerates eight PNGs, the note and the JSON and runs [checks](check.py). It works without an internet connection or any other research checkout. To inspect the finished files alone, run `python -B research/d04/code/check.py`. Keep Python assertions enabled. Font and rasteriser versions may change PNG bytes across platforms.

The digest follows the reading order of the eight leads. Its integer `n` counts the lead comparison. For semis it counts completed +20 windows across the two groups. For Malaysia it counts fit months. The poll has a separate respondent count. All `as_of` fields are the common market date. Delays and stale series are set out by topic.

## Event files

| Panel | What the rows represent | Raw calculation |
| --- | --- | --- |
| [Holds](t01_events.csv) | Eligible holds and the 17 Dec BoE marker. Price method, fixing jumps, votes, calendars and outcome dates | [Screen](t01_holds.py) · [Inputs](t01_sources.py) |
| [BoJ](t02_events.csv) | Nine rate decisions including the March 2024 exit, intervention windows and pending 18 Dec setup | [Calculation](t02_boj.py) · [Inputs](t02_sources.py) |
| [Brent](t03_events.csv) | Every mechanical hit, dated wire classification, matched curves, path and terminal retracements. [Current contract checks](t03_marker.json) | [Prices and attribution checks](t03_brent.py) · [Tables](t03_report.py) |
| [SPX and US 10y](t04_events.csv) | Separate SPX and yield clocks, first full retracement, two pre-event states | [Screen](us_equities.py) · [Independent check](t04_verify.py) |
| [SOX](t05_events.csv) | Inclusive 7% screen, prior drawdown, same-session credit and joint SPX/rate events | [Screen](us_equities.py) · [Independent check](t05_verify.py) |
| [Korea](t06_events.csv) | KRX flow runs with distinct NY-close and Fed noon clocks, including confirmation dates | [Calculation](t06_korea.py) · [Inputs](t06_sources.py) |
| [Asia rates](t07_events.csv) | Trigger dates, secondary China floor check, current markers and separate yield and FX states | [Calculation](t07.py) · [Inputs](t07_sources.py) |
| [Malaysia bridge](t08_bridge.csv) · [Releases](t08_releases.csv) | Monthly inputs, realised inflation and available survey evidence. The MYR panel uses official release dates | [Fit](t08_bridge.py) · [Inputs](t08_sources.py) |

Derived observations are included for inspection. Full daily histories stay in ignored `research/d04/work/`. The receipts record the public input, URL, UTC collection time and SHA-256. For Brent prices the time is when the raw response was written. Wire dates and links are in the Brent file itself. Source hosts may revise old observations or retire a rolling download. The dated event files preserve the reported sample in that case. A link to a public archive identifies the copy used. Underlying publishers are named in the report.

## C12 definitions

The policy studies use the [C12 code and clocks](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code) and [D03 policy dates](https://github.com/mayank201181/Claudemacrotrades/blob/fec9c1401242a424afb595fbbfead5579ceaf48c/research/d03/code/t1_events.csv). [Shared functions](common.py) load C12’s `fx.state` for the other price series and adapt the same calculation to yield differences. Historical windows overlap. Frequencies count dates, including repeated signals in the same episode.

- **Time.** Let P be the last completed observation before D0. The 5- and 21-session changes compare P with P−5 and P−21. Later horizons count observations after D0, using each instrument’s own calendar unless the note specifies a shared endpoint. A return missing its terminal observation drops out of that cell. A dash means unavailable.
- **Move and size.** Price changes are simple percentages. Yield changes are in bp. For each horizon, compare the move with the mean and sample standard deviation of the previous 252 same-horizon moves, excluding the current move. The signs and one-standard-deviation groups answer different questions. They overlap.
- **Trend and volatility.** The 50 and 200 observation arithmetic means include P. RV is the annualised sample standard deviation of 20 daily log returns, or bp changes for rates, through P. The comparison is the median of the previous 252 RV observations. Annualisation uses √252.
- **Front end.** Use the last eligible 2y mark with its own 5- and 21-observation lags. The shared function limits those spans to 12 and 40 calendar days and the most recent quote to five days. Local rates are preferred. US assets and Brent use the Treasury 2y. The Brent state uses the preceding US date because oil settles earlier. Local government curves are daily marks and can be published later.
- **Positioning.** Use CFTC futures-only leveraged funds, long less short, and the [actual public release dates](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/tff_calendar.csv). Midrank is the proportion below plus half at the observation over the preceding three years including the current report, minimum 52. The previous observation must be 4–10 days earlier for a weekly change. No proxy contract is silently assigned when a market lacks that series.
- **Closest dates.** Compare the pre-event state to earlier eligible dates using historical standard deviations. Average squared differences within each block and across active blocks, then take the square root. The blocks cover 5/21/63 moves and z-scores, trend and distance from 252-close extremes, 2y changes, positioning and RV ratio. The policy panels retain C12’s pricing block and broader FX context where available. A missing historical coordinate costs one squared unit. A missing target coordinate or constant feature is omitted. Non-policy comparisons require three shared blocks and complete displayed outcomes. No realised return enters the distance.
- **Event-day information.** A vote, credit change, M1−M6 move, joint jump or end of a selling streak can be learned later than P. Such labels describe the subsequent sample. The Korea confirmation comparison resets the entry at +1 and keeps the same +5 or +20 endpoint. The three-day rates triggers include D0 and so overlap two moves already visible at P.

## US markets

- Use price-index closes from [S&P 500](https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?period1=567993600&period2=1797552000&interval=1d) and [PHLX Semiconductor](https://query1.finance.yahoo.com/v8/finance/chart/%5ESOX?period1=567993600&period2=1797552000&interval=1d) via Yahoo. Dates match the XNYS session calendar. Round published levels to cents before applying ≥2.5% and ≥7% thresholds. SOX is available before 2000. The 21-close drawdown is P divided by the maximum of P−20 through P, minus one.
- [Fed H.15](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip) series RIFLGFCY02_N.B and RIFLGFCY10_N.B supply US rates. [Treasury 2026 daily par yields](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv) take precedence after checking overlap. The 10y high uses the trailing 364 calendar days through D0. Near means within 50bp. The 15 Oct 2002 screen spans a Treasury holiday. The note also shows matching prior dates.
- ICE BofA US High Yield Index OAS, FRED series BAMLH0A0HYM2, comes from two public dated archives. The [older history](https://raw.githubusercontent.com/GeromicG/geromicg.github.io/cfcb3592dff011712406d1181ca063d5c7b8e43e/BAMLH0A0HYM2.json) covers 31 Dec 1996–30 Dec 2024. The [newer snapshot](https://raw.githubusercontent.com/achl0902-web/back-testing/c624a4ce3d774cc6bb77300503ad6212545225c8/qld/data/macro/BAMLH0A0HYM2.csv) covers 24 Oct 2023–16 Dec 2026. All 311 shared observations agree. Compare the two equity-session dates directly, with no fill. The 17 Dec classification is blank. Credit is a later-reported observation. On shortened sessions, daily rates and credit can also follow the equity close.
- CFTC contracts 13874A and 043602 are the E-mini S&P and classic 10y note. The [8 Dec](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf120826.htm) and [14 Dec](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf121426.htm) reports are checked against the annual file. A 15:30 ET release misses a 13:00 stock close.
- Full giveback by H requires a closing price at or below the pre-jump close on any day from +1 through +H. At H uses the endpoint alone. The relative SOX result measures the percentage change in SOX/SPX, with both legs starting on the same D0 and ending on the same +20 date.

## Optional reconstruction from public inputs

The [brief](../../../astra_tasks/D04_daily_2026-12-18.md) was checked on the requested main commit before reading it. The following commands use the same objects. The policy readers also require Poppler’s `pdftotext`. Run from the repository root. The public-input build can stop if a dated series changes or an endpoint is no longer available. Use the offline replay above for the frozen result.

```bash
set -euo pipefail
base=29a6ad36a4d18062c464f732fc7bb07f4362bf94
c12=ba4d863e9534369c48c5da76053eee7df9c95d18
d03=fec9c1401242a424afb595fbbfead5579ceaf48c
git show "$base:astra_tasks/D04_daily_2026-12-18.md" | sha256sum -c <(printf '%s  -\n' d2c7b8519c043344d47f982743565e2a816807cf9682720b8eab3533969b64e3)
git fetch --no-tags origin refs/pull/676/head refs/pull/671/head
git cat-file -e "$d03:research/d03/code/t1_events.csv"
mkdir -p research/d04/work
git archive "$c12" research/c12 | tar -x -C research/d04/work --strip-components=1
cd research/d04
export MPLBACKEND=Agg MPLCONFIGDIR="$PWD/work/mpl" OPENBLAS_NUM_THREADS=1
python -B code/us_equities.py
python -B code/t01_holds.py --refresh
python -B code/t02_boj.py
python -B code/t03_brent.py
python -B code/t04_verify.py --raw
python -B code/t05_verify.py --raw
python -B code/t06_korea.py --fetch
python -B code/t07.py
python -B code/t08_bridge.py --fetch
python -B code/rebuild.py
```

The Brent classification is a manual reading of the dated agency evidence. The reconstruction reapplies that classification to the independently regenerated price dates. No news search is required for the replay.
