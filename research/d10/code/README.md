# D10 · Clocks, inputs and checks

[Scan](../stands_out.md) · [Digest](../codex_research.json) · [Frozen rules](../confirm_candidates.md) · [Assignment on main](https://github.com/mayank201181/Claudemacrotrades/blob/17c8a4c45fd050ab562feaef7cf12f9f44ae9c04/astra_tasks/D10_daily_2026-12-24.md)

**Cutoff** is the Wednesday 23 December 2026 close in each market. The calendar ahead runs from Thursday 24 December through Friday 15 January 2027. A historical event enters an outcome only when the endpoint has printed. References with no observable result contribute no hit or miss. Windows can overlap.

## The last two sessions

[Market receipts](market_sources.csv) preserve URLs, hashes and retrieval times. [Coverage](market_coverage.csv) gives the first and last observation and a hash of each series. [Prices](markets.py) checks the timestamps and [22 December snapshot](https://github.com/mayank201181/Claudemacrotrades/blob/a8454d2e395419aab575b3b3d87ff5c3705220f3/research/d09/code/market_coverage.csv). Only completed session prices enter the sample. A subsequent quote can carry the **previous** close. Its live price never enters a return.

| Market | 21 Dec | 22 Dec | 23 Dec | Source of the 22 and 23 Dec marks |
| --- | ---: | ---: | ---: | --- |
| TAIEX | 39,520.69 | 38,667.49 | 37,271.13 | TWSE monthly daily report |
| SOX | 10,125.62 | 9,662.635 | 9,831.265 | Yahoo previous close and final regular market quote dated 23 Dec |
| S&P 500 | 7,349.16 | 7,318.07 | 7,378.44 | Same previous and final quote checks |
| KOSPI | 5,290.34 | 5,173.41 | 5,223.44 | D09 receipt, then prior close on 24 Dec Seoul quote |
| Nikkei 225 | 61,438.76 | 61,013.60 | 60,196.63 | D09 receipt, then prior close on 24 Dec Tokyo quote |
| USDKRW | 1,332.4 | 1,339.3 | 1,338.9 | [BoK ECOS 731Y003, item 0000003](seoul_sources.csv), Seoul close |
| DXY | 106.177 | 106.129 | 106.331 | End of 16:00–17:00 NY bar, 23 Dec checked against 16:59 |
| US 5y real, % | 2.73 | 2.70 | 2.69 | Treasury daily par real curve |
| Gold, USD/oz | 3,635.90 | 3,607.30 | 3,618.60 | GC=F daily close, then prior settlement in both the daily and hourly next-session quotes |
| Brent, USD/bbl | 90.61 | 93.90 | 90.65 | Same February 2027 contract, 23 Dec prior close checked against the hour tape |

US nominal and real rates use H.15 and the Treasury curve files for 2026. Breakevens subtract the real yield at the same maturity on the same day. The DXY tail starts 16 Dec. TWSE history includes Saturday sessions. KOSPI uses a dated Naver archive. USDJPY includes the C12 minute record from 1999, then OANDA. For USDJPY and USDMXN, OANDA ends at 17:00 NY. The Yahoo tail from 2 Dec 2026 uses the last hour to that cut and the last available minute before it on 23 Dec. Topic-specific local fixes, FX proxies, holiday exclusions, contract changes and missing observations are identified in the scan and ledgers.

## Reading the tables

- Each section has one chart. Its linked state tables give the full splits, the reference, and the five closest earlier observations with complete outcomes where five exist. The corresponding `_events.csv` gives dates and pre-event measurements. `_splits.csv` reports n, median, mean and counts up, down and unchanged. The all-date columns use the same outcome and endpoint. Each outcome has its own denominator. Unavailable marks are blank.
- An ordinary release day excludes the selected events. All releases include them. The FX turn comparator explicitly excludes the turn starts. Counts describe the observations available to that comparison. The forward moves in the state tables are cumulative from the printed anchor. D0 for a dated shock generally begins at the previous close. The Brent post-drop anchor resets at D0.
- For releases, the sign comes from actual less a dated survey on the same series. The scaling denominator uses earlier errors only. Consensus sources and coverage differ across topics. Some public calendars are retrospective. A press estimate with no survey attribution is labelled separately. Intraday moves use the last observed mark before the release where available. Daily changes also capture unrelated news.
- For dated shocks any longer horizon is background, **not caused by the event**. The real-yield high is a state, the turn is a calendar interval and the Korean inflation comparison is an error calculation.

## Before the event

[Common code](common.py) imports the pinned [C12 state calculation](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/fx.py) and adapts its [splits](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/metrics.py) and [nearest observations](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/neighbours.py) using the [D09 implementation](https://github.com/mayank201181/Claudemacrotrades/tree/a8454d2e395419aab575b3b3d87ff5c3705220f3/research/d09/code).

1. End the pre-event state at the last available close before the event. Use 5- and 21-session simple returns for positive prices and bp changes for rates or spreads. Standardise each move against its previous 252 observations. The 50- and 200-session averages include the last pre-close. Equality belongs to the lower bucket. A seasonal start uses its entry close.
2. Annualised realised volatility uses the sample SD of 20 daily log returns, or signed changes for yields and spreads, multiplied by √252. Compare it with the median of the previous 252 such estimates. Use the 2y series named in the topic, otherwise US 2y. Early local cuts exclude same-day US controls. A yield older than five calendar days is missing. A 5- or 21-mark yield change spanning over 12 or 40 calendar days is also missing.
3. Financial futures net positions are leveraged-fund longs less shorts, in **contract** terms. Positive MXN means long pesos. Treasury nets refer to futures. Brent and gold use disaggregated managed money on the reported contracts. Uncovered assets receive no inferred net. Rank the latest net in the trailing three years, with half weight on ties and at least 52 reports. Changes require consecutive reports four to ten days apart.
4. Use positions only after publication. The [C12 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/tff_calendar.csv) also approximates release timing for managed money. Historical backfills become usable on 3 Dec 2010. The affected 26 Mar 2019 reports use their correction date. The 16 and 21 Dec 2026 reports became available on 18 and 23 Dec, respectively. The 16 Dec reading replaces the 14 Dec reading for same-week comparisons. A NY close can use the latest publication where an earlier local close cannot. During reporting delays the last public position may be several weeks old. The ledgers retain both report and release dates.
5. Form five groups from recent changes and their z scores, trend, 2y moves, positioning, and RV with five-day DXY. Within each group average squared differences scaled by sample SD. Rank by the square root of the equal-weight group average. Omit constant or missing reference features. An absent candidate feature contributes one squared unit. Require three observed groups, an earlier setup and all listed endpoints. Use the later prior close to break ties. A 2y series does not count its own rate moves twice. DXY does not duplicate its own five-day return.

## Verification

From `research/d10`, use Python 3.12 with [these versions](requirements.txt). The offline command is `python code/check.py --published-only`. It checks the pinned assignment, outcome arithmetic, split counts and medians, nearest dates and distances, local links, charts and digest schema from the published files. The full check also uses the local price panels and raw receipts. A rebuild needs Git objects for the pinned prior scans, public HTTPS access and Poppler's `pdftotext` for Japanese budget documents. Run `bash code/rebuild.sh` from this directory for the acquisition and calculation order.

The scripts use an ignored `.work/` directory. No bulk price files, story archives or credentials are included. Live provider responses change, daily files can be revised and intraday history expires. Reusing the original cached payloads preserves this vintage. A later retrieval can fail a hash or session check. The public source manifests, dated event rows and narrow intraday extracts support inspection of the reported sample.
