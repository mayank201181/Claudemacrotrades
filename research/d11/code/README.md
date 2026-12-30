# D11 · Data, clocks and replay

[Scan](../stands_out.md) · [Digest](../codex_research.json) · [Rules for later confirmation](../confirm_candidates.md) · [22–24 Dec checks](market_coverage.csv) · [Market receipts](market_sources.csv)

The last observation is Thursday 24 December 2026. The forward calendar runs from 28 December 2026 to 15 January 2027. Only realised outcomes enter the scan. Signals can overlap. An n counts observed starts at that particular horizon. Flat moves count in n and neither direction. Every comparison uses the same outcome clock. When 31 December is closed, the last observed December session is the boundary. A start on that close has no elapsed December leg.

## Find a calculation

| Topic | Rules, clocks and paths | Dated inputs |
| --- | --- | --- |
| 1 | [Final US actions, first later Chinese dates, 90-day limits and price windows](t01_ledger.md) | [US](t01_us.csv) · [China](t01_china.csv) · [Receipts](t01_sources.csv) |
| 2 | [TFF publication dates and 3-year extremes](t02_weeks.md) | [Reported counts and thresholds](t02_positions.csv) · [Prices](t02_paths.csv) |
| 3 | [SPX runs and VIX below 15](t03_runs.md) | [Every low-VIX start](t03_paths.csv) · [31 December legs](t03_turns.csv) |
| 4 | [CNH fixes, other currencies and DXY adjustment](t04_windows.md) | [Signal prices](t04_paths.csv) · [All betas](t04_summary.csv) · [31 December legs](t04_turn.csv) |
| 5 | [Claims surprises and releases around both holidays](t05_windows.md) | [Forecasts](t05_surprises.csv) · [Intraday](t05_bars.csv) · [Receipts](t05_sources.csv) |
| 6 | [French plans, January spreads and FX](t06_years.md) | [Plans](t06_programmes.csv) · [22–24 Dec](t06_closes.csv) · [Receipts](t06_sources.csv) |
| 7 | [Prompt contracts, D0 qualification and roll treatment](t07_windows.md) | [Signals and exclusions](t07_screen.csv) · [Receipts](t07_sources.csv) |
| 8 | [USDJPY annual extremes, two-session reversals and MoF dates](t08_years.md) | [Sessions](t08_sessions.csv) · [Jumps](t08_jumps.csv) · [Receipts](t08_sources.csv) |
| 9 | [Official PMI surprises and market openings](t09_windows.md) | [Forecasts](t09_surprises.csv) · [Intraday](t09_bars.csv) · [Calendar](t09_calendar.csv) · [Receipts](t09_sources.csv) |

## Marks and exclusions

- [Shared coverage](market_coverage.csv) gives individual 22, 23 and 24 December observations, date range and SHA-256 of each normalized series. All 28 have those marks. The separate French TEC10 less German par proxy ends on 23 December, stale by one day. Its 24 December state remains unknown. Weekly holdings and monthly releases follow their own publication dates.
- **FX.** For OANDA daily sessions use the opening date plus one calendar day, the date of the 17:00 New York close. From 1 December 2026 use the Yahoo hourly bar starting at 16:00 local, converted from UTC with New York daylight saving rules. The recent series does not rely on Yahoo daily FX labels. For [early yen sessions](t08_years.md), daily proxies use H.10 date checks and the listed summer corrections. TWD uses H.10 noon New York before the switch. KRW, MYR, IDR, INR and SGD use the same day’s ECB reference crosses, both legs per EUR. These marks can precede the D0 CNH signal. The CNY fixing is SAFE per 100 USD divided by 100, then ChinaMoney actuals. All 486 overlapping dates agree.
- **Cash indices and rates.** TWSE closes, Baostock CSI 300, Naver and Yahoo KOSPI, Yahoo HSCEI, SOX, SPX and VIX use exchange dates. The 24 December HSCEI and KOSPI checks use timestamped end-of-session fields. US rates use H.15 and US Treasury daily yields. The two missing DXY marks on 10 October and 11 November 2016 use agreeing dated spot archives.
- **Futures.** Seven missing ZN marks use the TY archive after checking adjacent quotes and delivery, rounded to 1/64. Sessions touching the unresolved 18 March 2014 or 21 December 2016 gaps remain unknown. On 24 December the generic Brent bar had advanced to March. The signal uses named February Brent and WTI and January heating oil, with the same contracts on all three check dates. The oil study reconstructs its historical delivery calendar separately.
- **Releases.** For claims and NBS PMI use actual less the dated survey, divided by the sample SD of earlier surprises in the preceding three calendar years, minimum 12. Prior releases warm the scale. ForexFactoryScraper supplies the main history. See the two release ledgers for updates and the 30 April 2021 manufacturing survey correction. Intraday quotes carry UTC or local endpoints. If the market is shut, reopening gaps include intervening news. A missing short path stays blank. No release outcome extends past two calendar days.
- A scheduled closure and a missing quote have different treatment. Each topic states its session grid. An unresolved missing mark invalidates a path that requires it. No previous price is carried into an empty session. The latest available published control can be used before a later release, subject to the cutoffs below.

## Prior state

[Common calculations](common.py) use [C12](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12) price states and publication dates. The last eligible close before an event sets the controls. The comparison snapshot and event outcome clock are printed above each table. For a start that is itself a closing signal, the pre-state stops at the prior close.

- Price changes over 5 and 21 own sessions use quoted orientation. Their z-scores use the preceding 252 observations. Trends compare the close with the inclusive 50- and 200-session means. Realised volatility uses 20 daily log returns against the median of the preceding 252 estimates. Yields, spreads and WTI where nonpositive prices are possible use differences. The US 2y changes are in bp over 5 and 21 observations.
- Earlier local closes use the preceding US date for US controls. Yield and DXY observations have a five-calendar-day age limit. TFF uses published futures-only leveraged-fund longs less shorts. The 15:30 ET release follows the yield and futures reference marks. The last holdings date was 21 December, released 23 December. C12 ranks the latest net against its three-year history with half weight on ties and at least 52 observations. Missing histories stay blank. The intermittent CNH series has a ten-day limit. Commodities use separately labelled disaggregated managed money. [Contract codes and report dating](markets.py).
- For distance, standardize differences by sample SD. Average squared differences within five equally weighted groups covering recent moves and their z-scores, trend, 2y moves, positioning, and volatility plus the five-day DXY move. Take the square root of their mean. A missing reference field or constant contributes no weight. A missing candidate field costs one squared unit. Exclude duplicate 2y and DXY controls. Require three observed groups, a strictly earlier pre-close and complete endpoints. For PMI, require D0 and Next and report the first hour where observed. This avoids restricting the closest cash-index setups to the short intraday history. Outcome values never enter distance. Break ties by more recent date.
- Each topic’s `tNN_states.md` links the four tables keyed by `sample`. The `targets` file holds the window definition and comparison snapshot. The `events` file contains prior states and subsequent outcomes. The `nearest` file carries the five closest complete setups where available. In `splits`, `base_*` covers all eligible dates, while `peer_*` keeps the same prior-state bucket. Unavailable controls enter neither side. A missing figure differs from a zero return.

## Replay

Use Python 3.12 with [these packages](requirements.txt). From the repository root, run the following for the committed tables and charts without any market downloads.

```bash
cd research/d11
source code/env.sh
python -B code/check.py --published-only
```

For a full replay from the same directory use `bash code/rebuild.sh`. The script verifies the [assignment on main](https://github.com/mayank201181/Claudemacrotrades/blob/79c7b7af88e9dbaf4844c9659fd240eed90f58de/astra_tasks/D11_daily_2026-12-25.md) against SHA-256 `6f19f67d41c591b2b932f2bc0d9b2d4057bbb98d01acbd09c0d455f35e7abc43`. It reads pinned Git objects for C12, D08, D10 and D10b, uses the ignored local cache and requests missing public inputs. [Sources](sources.py) records the pins. The China policy calendars are manual transcriptions linked to receipts. The archived PMI bar extract preserves rolling quote endpoints.

`check.py` verifies scope, links, digest, charts, event paths, survey scales, state counts and nearest dates. Full mode also checks normalized prices and positioning. With the original cache, `python -B code/check.py --originals` rehashes source bodies. The source ledgers preserve retrieval times and hashes. Raw archives stay out of Git. Rolling intraday histories can expire and providers can revise historical marks. A different vintage may stop a full replay at a data check.
