# D06 · Evidence and replay

[Ranked scan](../stands_out.md) · [Twelve digest entries](../codex_research.json) · [Task as issued](https://github.com/mayank201181/Claudemacrotrades/blob/fe0032e1ed6f573e8ffa7bd4280e5d259e420eab/astra_tasks/D06_daily_2026-12-20.md)

**Information cutoff · Friday 18 December 2026, 17:00 New York** (22:00 UTC, Saturday 06:00 Singapore). Release and valuation dates determine inclusion. The public files were retrieved on 20 December UTC. Some archives contain revised history or were assembled after the close. The topic notes identify retrospective comparisons, provisional states and missing observations. All comparisons are descriptive. Consecutive event windows can use the same market returns.

## Where to check a figure

Each topic has a short note and its own evidence register. The state pages link to the event rows, all split counts, nearest observations and reference states. The digest follows the numbered topics. Its n is the sample for that headline, including zero mature joint episodes for India.

| Topic | Evidence and decisions | Prior states and closest dates | Public sources |
| --- | --- | --- | --- |
| 1 · Year-end | [Clocks, flows and paths](t01_note.md) · [Trend cells](t01_trend.csv) | [14 markets](t01_states.md) | [Context](t01_sources.csv) · [News IDs](t01_stories.csv) |
| 2 · Threats | [Policy and FX ledger](t02_ledger.md) · [Demand coding](t02_calls.csv) | [Target currencies](t02_states.md) | [Receipts](t02_sources.csv) · [Decision references](t02_references.csv) |
| 3 · Korea | [Reports and revised series](t03_korea.md) · [Streaks and trend](t03_conditioning.csv) | [KOSPI and USDKRW](t03_states.md) | [Receipts](t03_sources.csv) |
| 4 · Core PCE | [Survey and pricing](t04_note.md) · [Slopes](t04_slopes.csv) | [Seven markets](t04_states.md) | [Receipts](t04_sources.csv) |
| 5 · Brent | [Contract checks and fades](t05_audit.md) · [Headline decisions](t05_review.csv) | [Weekend gaps](t05_states.md) | [Receipts](t05_sources.csv) · [Headline IDs](t05_evidence.csv) |
| 6 · LPR | [Fixing estimates](t06_audit.md) · [Five-fix windows](t06_fix_gaps.csv) | [USDCNH and CSI 300](t06_states.md) | [Receipts](t06_sources.csv) |
| 7 · Holiday FX | [Calendar, quotes and touches](t07_audit.md) · [Distributions](t07_distribution.csv) | [Five pairs](t07_states.md) | [Minute and comparison files](t07_sources.csv) |
| 8 · Singapore | [Surveys and MAS](t08_audit.md) · [Release coverage](t08_coverage.csv) | [USDSGD](t08_states.md) | [Receipts](t08_sources.csv) |
| 9 · Mexico | [Clocks and closing highs](t09_audit.md) · [Dates](t09_dates.csv) | [USDMXN and IPC](t09_states.md) | [Quote checks](t09_sources.csv) |
| 10 · US credit | [Breadth, CDX and overlap](t10_credit.md) · [All rallies](t10_dates.csv) | [SPX and VIX](t10_states.md) | [Receipts](t10_sources.csv) |
| 11 · India | [Joint coverage and separate liquidity screen](t11_audit.md) | [INR, 10y par, Nifty](t11_states.md) | [Receipts](t11_sources.csv) |
| 12 · Japan | [Event clocks and tail moves](t12_tail.md) · [Calendar](t12_calendar.csv) | [USDJPY, Nikkei and JGBs](t12_states.md) | [Receipts](t12_sources.csv) |

## Closing marks and publication times

[Market coverage](market_coverage.csv) lists units or tickers, start, end, age, overlap and normalized-series hashes. [Market receipts](market_sources.csv) give the public URLs, retrieval times and SHA-256 values. The price files are built by [markets.py](markets.py). Reference rates and broker marks can differ from a tradable forward, fixing or option observation. A return bp is 0.01% of spot. Yield bp are changes in percentage-point yields multiplied by 100.

- **FX.** Default to the observed close of the session ending at 17:00 New York, in the printed quote direction. OANDA daily bars carry the opening time. Convert 17:00 NY opens to the following NY date, retaining weekdays and omitting thin 25 Dec and 1 Jan bars. Yahoo hourly bars starting at 16:00 NY supply recent closes. DXY is a daily proxy, with its own timestamp. The threats study converts to the target currency's value in USD before computing returns and states. The Mexico study shows both directions.
- **Earlier FX.** In 2002–04 the dated daily archives often have identical highs and lows. The [C12 winter clock comparison](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/early_sources.md) identifies 16:00 NY as the closer match. For AUDUSD, USDJPY, EURUSD and USDCAD, use C12's minute readers throughout 1999–2004. Take the last minute bar starting in the hour before 17:00. In all [48 pair, year and daylight comparisons](market_clocks.csv), noon is the closest of the 11:00, 12:00 and 13:00 marks to the Fed's H.10 noon reference. AUDJPY uses the two dollar legs on common dates. Intrahour timestamps can differ.
- **Asian references.** The year-end panel uses NY noon H.10 for early SGD through 2004 and for historical INR and TWD. Historical IDR is the ECB cross using the two EUR legs at the same fixing. On Friday all three Asian reference series end with an observed Yahoo 16:00–17:00 NY bar. Three intervening INR sessions use earlier marks. The Korea and political panels separate noon references, earlier closes and full NY coverage. No missing session is given an invented price.
- **Rates and other markets.** Treasury CMT uses H.15 with the 2026 Treasury file checked on overlapping dates. Japan MoF values its curve at 15:00 Tokyo and publishes the next business day. The 17 Dec curve is stale by 1 day at cutoff. Cash equities use venue dates and local price returns. The Brent nearby series connects observed contracts and can jump at delivery-month changes. Compare like maturities for a live weekend gap. The 18 Dec generic daily field matches February and the last quote matches March.
- **Vintage.** Costly-to-reconstruct or rolling feeds have dated checks in the topic notes. Examples include the [Friday ZQ spread](t04_friday.csv), [Singapore intraday comparison](t08_clock.csv) and [Japan notice returns](t12_live_fx.csv). Market closes, quoted consensus, calendar forecasts and subsequent revisions have different meanings. A headline date alone cannot establish release time.

## Pre-event definitions

[Common code](common.py) imports the pinned [C12](https://github.com/mayank201181/Claudemacrotrades/tree/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12) price-state and CFTC functions. It adapts the C12 conditional splits and neighbour distance to each asset and horizon using the [D05 implementation](https://github.com/mayank201181/Claudemacrotrades/tree/5c360926425611cf7117ed200e3d19459bcc9025/research/d05/code). Core PCE reuses the [C03 survey ledger and published cells](https://github.com/mayank201181/Claudemacrotrades/tree/9d8052a742960f610468e3fbab950ae261984177/research/c03). The C14 manifest at the task commit supplies two pinned broker archives.

1. **Reference mark.** Use the asset's last observed close before the event. For calendar windows use the entry mark. For a signal known only at a close, the setup ends one observation earlier. The return starts at the signal close. US credit also reports the state before the entire rally. Future events use provisional Friday states. An already issued Japanese notice uses each venue's own pre-notice close.
2. **Direction and size.** The 5- and 21-session variables are simple percentage moves, or bp changes for yields. Size is the move less its preceding 252-move mean divided by its preceding sample SD. Each 50- and 200-mark arithmetic mean includes the reference close. Equality goes with the lower bucket. Price RV is the annualized sample SD of 20 log changes and yield RV uses bp differences. Divide by the median of the preceding 252 RV estimates.
3. **Two-year yields.** Use the US 2y as common control, with domestic tenors for the JGB seasonal and the Korea, China LPR, Singapore, India and Japan event studies. Use the prior US date at an earlier local mark, with further publication lags as documented. Require a control within five calendar days and a 5- or 21-mark span of at most 12 or 40 calendar days respectively. Missing controls stay blank. A blank does not count toward either side.
4. **Leveraged funds.** CFTC futures-only Traders in Financial Futures, long less short contracts. Use the [C12 usable release dates](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/tff_calendar.csv), extended with the 16 Dec observation published on 18 Dec. Wednesday replaces Monday in that week's percentile and change only after release. A delayed report can make the last available observation old. The ledgers give both the observation date and the release date.
5. **Futures signs.** EUR, CAD, AUD, JPY, GBP, BRL and MXN nets refer to those currencies, even for a USD-first quote. Treasury longs refer to the note. SPX uses the E-mini and Nikkei the yen-denominated contract. The [contract map](markets.py) also includes DXY, VIX and sparse offshore RMB. Suppress CNH and BRL reports older than ten days. Require 52 observations for a trailing three-year midrank, and 4–10 days between position dates for a weekly change. AUDJPY shows leg positions separately. Brent managed money is a different classification. No substitute position fills an absent contract.
6. **Nearest cases.** Use the same historical sample as the named panel. Scale each difference by the sample SD of that feature. Average squared differences within five groups covering price moves and z-scores, trend, rates, positioning, and RV with DXY. Give active groups equal weight and take the square root. Drop constants, unavailable target fields, duplicate 2y changes for US 2y and the DXY factor for DXY. A missing comparison field costs one squared standardized unit. Require at least three observed groups, an earlier reference date and complete named outcomes. Sort by distance then more recent pre-close, retaining up to seven. The magnitude or sign of a subsequent return never enters the distance.

## Reproduction

Run from `research/d06` with Python 3.12. [Requirements](requirements.txt) records the build versions. The repository alone supports the offline report checks when the task commit is present.

```bash
python -m pip install -r code/requirements.txt
python code/check.py
```

For the full replay use an external directory. The script verifies the task digest before reading data. It reads the pinned public Git blobs, fetching only missing commit objects from origin. Public input files remain outside the repository.

```bash
export D06_WORK="$(mktemp -d -t d06-inputs.XXXXXXXX)"
bash code/rebuild.sh
```

[sources.py](sources.py) records the exact task hash and pinned Git commits. The build runs the shared market preparation, each `code/tNN.py`, [assembly](assemble.py) and [checks](check.py). The threat and strike ledgers retain reviewed coding decisions. A replay verifies their sources and recomputes the numbers. It cannot recreate the editorial classification mechanically. The large wire download is shared across topics. No article bodies or full vendor panels are part of this PR.

The build verifies checksums for immutable objects. Some official releases and hourly endpoints can change in place or drop old observations. Market replay checks the normalized panels as well as coverage. A missing input, moved window or hash failure calls for the original dated cache. Reuse its `D06_WORK` value if available. The offline check reads only the report, receipts, charts, task and ledgers. It reconstructs headline figures for all 12 topics and checks source domains, dates, links, pre-close timing, controls, split counts, sign counts, means, medians and nearest matches.
