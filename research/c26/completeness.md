# C26 · Completion and audit record

The [verdict](verdict.md) covers all six questions. The largest gaps are authenticated domestic IDR and PHP opens, official intraday Asian yields, a cash US 2Y session and complete local calendars. A proxy does not count as the requested cash instrument. “Done” refers to the requested work on observable data. “Partial” identifies a missing measurement or restriction on interpretation.

## Assignment

| Item | Status | Evidence and limit |
|---|---|---|
| Fetch first and stop on a mismatch | Done | Fetched `origin/main`. The task blob at `c662d83d9041e178af0f8ae5adc6648f755cfc6a` matched SHA-256 `47c27e87ecc9b8f749adbf302dca170666b00bee12f80518e202316e65df0e27` before reading. |
| 1 · Ten New York sources | Partial | All ten included. Seven direct NY windows. Brent and copper use timed CFDs with separate true-futures checks. US 2Y is a separate par-change panel plus an intraday note future. Gold is spot with futures sensitivity. VIX has a 2016–24 opening-history break. |
| 1 · 22 eastern markets, open, day, next and next five | Partial | [pairs.csv](pairs.csv) has the complete 220 × 3 grid. 180 pairs have a calibrated opening split, including 126 direct, 36 with commodity proxies and 18 with the par source. 20 have official close-only yield responses. IDR and PHP give 20 regional, uncalibrated close paths. Daily alternative sources, 88 delayed checks and separate sensitivities in [coverage](coverage.csv). |
| 1 · Opening share, continuation or fade | Done | [Paired summaries](responses.csv.gz), [absorption](absorption.csv), signed direction, counts and weak denominators. Report both first and fifth closes, plus D+5. No opening share inferred from a close alone. |
| 2 · Past 250 sessions, residual, first crossing, who moved | Done | [Event paths](events.csv.gz), [pair attribution](convergence.csv.gz), [pooled results](gap_pools.csv), [synchronous check](synchronous.csv) and [leader clock](source_clock.csv). Fixed initial beta, units and direction. Report censored cases, crossing side, both contributions and terminal gaps. No inference about “never” beyond D+5. |
| 3 · Rank by share after the open, both periods | Partial | [Ranks](late.csv) cover 18 observable targets with 17 strong enough to rank overall. [Stability](rank_stability.csv) on 15 common names. No defensible rank without an open. ASX observations end early. TWD opens start late. |
| 4 · Six Asian sources × six western markets × two sessions | Partial | [west.csv](west.csv) has all 72 windows, 35 direct, 37 proxy. 70 calibrated. JGB → Europe US 10Y and copper have raw responses only. The other ten JGB windows each have 7–9 dates. Short futures history with an inferred clock replaces an unavailable Tokyo yield open. Bund and copper use CFDs. S&P uses a CFD in Europe and cash in New York. True copper futures are separate checks. |
| 5 · Broken links, opposite direction and domestic news | Partial | Both legs and checkpoints with retrospective news, monitored quiet, unknown, known-before-open and unflagged dates. [Calendar coverage](news_sources.csv) is uneven. Malaysia has no dependable archive here. Sparse coverage never becomes a quiet day. The first mover's earlier close cannot serve as an entry price after the gap is observed. |
| 6 · VIX, MOVE, 60-session equity–bond correlation | Done | Each split alone, previous level against 250 prior closes or signed 60-session correlation. [Tests](tests.csv) and outcome tables include all states with observations. [MOVE identity](rate_checks.csv) checked against BIS workbooks on 163/163 and 291/291 dates within 0.11. No imputed state for the 103 uncovered broad day dates. |
| Today · Last five New York sessions | Done | [today.json](today.json) as of 24 December 2026, 17:00 New York. Zero qualifying shocks on 48/50 main and 45/45 additional daily observations. US 2Y on 24 December withheld for release. Copper on 18 December lacked a complete scale. No eligible two-year future z on these dates. No Christmas Asian result used. |
| Today · Current gap, prior analogues and thin follow-up | Done | Empty list because no qualifying move was observed. [snapshot.py](snapshot.py) and synthetic tests cover a pending receipt, a later local close, the interim NY FX close, exact gap bands and censoring before the shock. |

## Data and research rules

| Item | Status | Evidence and limit |
|---|---|---|
| Public inputs, reuse, six-hour and 40-agent limits | Done | Six agents including the coordinator, December 26 UTC. Public sources only. [374 dated retrievals](retrievals.csv.gz) plus versioned public calendars. [File guide](README.md) names reused main and draft loaders. No account, key, private series or database required. |
| First scan papers and repositories | Done | [Nine prior studies and repositories](prior_research.csv). Source, link, sample and finding committed with the freeze. The comparison column was filled only after estimation. Different estimands identified. |
| Daily inventory, 2000 or first available, minimum 55 | Done | [Universe](universe.csv) has OHLC for 55/56 named markets and 57/58 including SOX and DXY. [All clocks](markets.csv) show first and last usable dates, counts, alternatives and hashes. Nine non-USD validation crosses are excluded from that count. Coverage of a range does not certify an opening clock. |
| Dollar FX inventory | Done | 21/21 plus DXY. Some ranges are date-only vendor references. Untrusted daily labels stay outside inference. [FX clock audit](fx_shift.csv) below. |
| Government yields in bp | Partial | Nine official or published close histories. Eight OHLC series. Australian alternate OHLC has 355 overlaps versus 500 required, median difference 1 bp. [Inventory checks](inventory_checks.csv) and [rate checks](rate_checks.csv). Unverified 2Y and non-US opens stay outside the timing tests. |
| Equity inventory | Done | 18/18 plus SOX. [Repeated candles](repeated_bars.csv), causal opening screen and failed prior-close repeats. FTSE inventory has no qualifying cash open. [Paired hourly checks](hour_pairs.csv) distinguish opening marks from a completed hour. |
| Energy, metals and volatility | Done | All seven commodity histories and VIX daily. Price histories kept external. [VIX audit](vix_dates.csv) separates rejected opening fields from retained official closes. |
| Dukascopy FX hours and daily-only exclusion | Done | Exact NY 17:00 and Singapore 08:00/17:00 for JPY, CNH, SGD and AUD when available, including DST. THB Singapore split only. [Three-clock reconciliation](fx_clock.csv). Simultaneous cross repairs require all three routes to agree under the frozen limits. No manufactured highs or lows. |
| Onshore local FX | Partial | BOK opens through 13 September 2024 with 680 overlapping closes confirmed. RBI through 30 June 2026 with 235 reference date checks. [Taiwan](twd_open_checks.csv) 19 August 2025 to 20 November 2026, 279 Economic Daily and 74 CNA opening reports at 09:03–09:59. BNM 09:00 and 17:00 references through 27 November 2026. No authenticated domestic IDR or PHP opening series. |
| Local holidays and source carrying | Done | [14,231 panel receipts](holiday_dates.csv.gz) including 13,861 multi-session and 1,041 multi-shock receipts, across all clocks and checks. These counts include overlapping panels. Source dates and component z values retained. Missing expected prints stay holes. Calendar coverage varies on exceptional closures. |
| Date labels, second source, known prices and release ordering | Done | [Clock guide](README.md), [market-specific labels](markets.csv) and [Yahoo comparison](fx_shift.csv). Delayed official assessments have explicit embargoes. Tags from eventual event calendars are isolated from forecasts. The snapshot uses its own cutoff. |
| Roll removal and date ledger | Partial | [3,395 dated flags](roll_days.csv) including 11 observed JGB contract changes. Drop the overnight change between commodity contracts on estimated incoming dates. US 2Y future and Bund use within-day changes only. Chain Bund within each hour on the 404 possible switch dates. Remaining vendor switch dates cannot be independently certified without contract identifiers. |
| Normal day, stale floors, big days | Done | Exactly 21 preceding sessions × 1.2533, no partial-window estimate. Absolute z ≥2. Floors are 5 price bp, 10 for the eight identified managed FX series, 35 for the coarse synthetic IDR cross, 20 for VIX and 0.5 yield bp. [Budget and floor table](costs.csv) and [definitions](definitions.py). |
| Freeze before outcomes | Done | Commit `eb7733bf2bf5307fb75abfc061f0575e905f3633` at 16:45:07 UTC on 26 December included [frozen.md](frozen.md), code, 44 passing synthetic tests and the prior scan. The design file is unchanged. Correction log below. |
| Time split and calendar clustering | Done | One vote per source date after within-date averaging. Through 2018 requires a completed outcome. From 2019 requires a source in that period. No straddler selected into either period. No thresholds or hypotheses chosen using later results. |
| Circular placebos and 10% false-discovery rate | Done | 2,000 shared nonzero rotations, seed 20261226. Full, early and later BH families have 46,361, 30,198 and 42,690 cells with at least three dates, respectively. Separate validation with SciPy. Full and early q required for the discovery gate. |
| Best two years, 2008 and 2020, each asset class | Done | [Tests](tests.csv) retain the removed years and results without them, plus no-carry results. [Five class exclusions](drop_classes.csv) for all 1,428 pooled tests. Dropping a member's class empties a single pair. |
| Round trips and sources beside payoffs | Done | [Market costs](costs.csv) give the 25 December Carver source, mappings, analogues, duration and conservative minima. Gross, cost, net together in [tests](tests.csv) and [distributions](payoffs.csv). Ex-post stress only. [FX quotes](fx_spread.csv) returned identical sides, so no spread estimate was used. |
| A/B/C/D, matched observations and explanations | Done | 1,759 A, 1,827 B, 24,824 C and 24,869 D across all clocks, conditions and overlapping horizons. These are not independent discoveries. All 49,693 C/D rows have `looked_good`, `broke_it` and `still_for`. [Guide](README.md) explains the gates and matched comparison. |
| Thin 3–9 samples | Done | [37,367 single-market samples](thin.csv) and 206,174 ordered entries across three periods. Includes every qualifying scored sample and all dates, shock z, gross, cost, net, fair-sign and shifted probabilities. Reuse across tests and periods is intentional. |
| PM interpretation and limits | Done | [Five lines first](verdict.md), timed comparisons, degradation, matched base rates and reversal caveats. No claim of an executable index fill, trading recommendation or position inference. |

## Date and source checks

- Daily FX label test in [fx.py](fx.py). Take adjacent weekday log differences in the same quotation direction. Retain exactly the dates with all three benchmark differences available. Compare Yahoo date t with benchmark t−1, t and t+1 within each era. [Results](fx_shift.csv) include the sample, correlation and median absolute bp error. For EUR since 2019 the correlations were 0.952, 0.044 and 0.016 on 2,034 dates against NY 17:00. For JPY they were 0.932, 0.038 and 0.016. Earlier EUR was 0.351, 0.410 and 0.004. One universal date shift is unsafe. CNH had no usable daily overlap. Yahoo daily FX is excluded from estimation.
- Hourly time stamps denote the interval start. Take the open at the boundary and the close of the interval just ended. Independent reference clocks also include Fed H.10, ECB, CBC, BOK, RBI and BNM where available. Three contemporaneous cross routes are required before a missing or unconfirmed JPY, CNH or NZD point is repaired. See [market notes](markets.csv) for repair counts. No spread could be inferred from identical Dukascopy BID and ASK charts. The precommitted round trips stand.
- Cboe 5Y/10Y/30Y observations matched US Treasury close references to median absolute errors of 0.8/0.9/0.5 yield bp. The European US 10Y archive matched Cboe at 15:00 New York to 0.04 bp on 1,902 dates. These are identity checks. The official Japanese and Australian assessments are outcomes and delayed historical inputs only.
- The calendar commit is `7347b50e9ea982b251341c058608c93cbc1b2d0a` on `codex-inputs`. The file `us_surveys/nonus_calendar_tradingview_20261226.csv` has SHA-256 `dfaea09cc501479a96d4c908cb94781d0a1bf954e4d426eff971d3de22437831`. The main-tree C14 schedule has SHA-256 `59cd288242f844790c2a555f0e072f0ef0a249477ac407a1c7870f16bd7f02f3`. Other fetched calendar histories and dated sources are identified in [news.py](news.py) and the retrieval ledger.

## Corrections after the freeze

No change to the study thresholds, hypothesis families, filters based on economic performance, matching definitions, state cuts or grading gates. Commit `cd4b357` records the corrections and reporting additions separately from the freeze.

| Observation | Resolution and impact |
|---|---|
| Two-year pit archive starts with the 07:25 Chicago five-minute close | The boundary check failed before using the proxy. Its first available open is 08:20 New York. Use that through 10 April 2026, then 08:00 on Yahoo ZT. Preserve the 08:30 release. No splice return. |
| Copied exchange bars | Drop 17 closed-calendar duplicates including Tokyo on 16 July 2018. Keep two scheduled duplicates as holes, SOX on 2 February 2015 and Taiwan on 18 September 2001. [Ledger](repeated_bars.csv). |
| Corrupt early VIX opens and conflicting INR | Reject 22 early VIX opening fields inconsistent at two decimals, including four invalid ranges. Keep the Cboe close on 17 close disagreements. No substitution. Quarantine 2 August 2024 INR after checking the independent Fed and RBI observations, in addition to the pre-freeze 11 January 2010 hole. |
| Intraday Bund contract changes | An inter-hour jump on 5 September 2019 showed that a within-session return can span a contract switch. On every pre-specified potential switch date sum only complete individual hourly open-to-close moves. This also discards ordinary inter-hour gaps. Charge one round trip for that window. |
| Expected sessions without marks | Retain holes under the MoF calendar for JGB, the US yield schedule for the European US 10Y window, XETR for Bund and Treasury par dates for the two-year future. Do not stretch a prior source over missing data as if the venue were closed. Extend official-yield release delays to the eligibility of past matched controls. Check distinct dates before admitting a placebo. |
| Reporting and reproducibility | Add paired hit rates and net levels, unconditional payoff quantiles, FX and leader-clock accounting, explicit missing snapshot reasons, an inventory index and independent checks. Supply the QuantLib dependency for main's helpers. The additional displays create no new tests. Exact comparison across all 53,279 scores before and after the paired displays showed unchanged original numeric fields and grades. |

The first full run had 1,676 direct dates with a 95.36% opening share. After the input corrections the estimate was 95.94743% on 1,643 dates. Both include all eligible dates under the same design. Only corrected tables are published.

## Independent raw-data reconciliation

A separate agent received the plain design and original public raw files without the main code or results. [Independent code](independent.py) rebuilt exchange sessions, holiday grouping, 21-session scales, 250 observations in a deque, least-squares slopes, directions, fees and first-hour bars directly from the source payloads. The main path uses rolling covariance and variance. The independent code SHA-256 is `66d81139c1dbfdde1f652bba977a5fc322c59b842a8330c6e19f55fe888d7835`.

| Nasdaq 100 → Nikkei | First pass | Final study | Independent final | Study minus independent |
|---|---:|---:|---:|---:|
| Dates | 432 | 432 | 432 | 0 |
| Gap | 0.775985004 | 0.775967047039 | 0.775967047034 | +5.41e−12 |
| Day | 0.268195457 | 0.268209590528 | 0.268209590523 | +4.26e−12 |
| Day after 5 bp | 0.219576530 | 0.219593417662 | 0.219593417658 | +4.33e−12 |
| Opening fraction through D+4 | 0.729627361 | 0.729625188830 | 0.729625188829 | +9.75e−13 |
| Positive net dates | 252 | 252 | 252 | 0 |

The first computations agreed before the independent review identified the copied Tokyo candle. Removing it changed the scale and slope history slightly. [All 34 reconciliations](blind_reconciliation.csv) include both periods, the 56-date hourly check and S&P 500 → KOSPI. The largest absolute difference was 4.12e−11 in the first-hour mean, from the precision of exported normalized events. The independent calculation covers these named results. It does not replicate every pooled test.

## Deliverables and restrictions

| Item | Status | Evidence |
|---|---|---|
| Five lines first, ≤200 lines | Done | [verdict.md](verdict.md) includes the principal limitations and evidence that would change the conclusion. |
| Frozen design and scan | Done | [frozen.md](frozen.md) with unchanged SHA-256 `c0a7cce7d0ab6475fe22bc5f847ceca21d25a5fca5ea2a53e9011c95c81ff57f` and [prior_research.csv](prior_research.csv). |
| Tables, current screen and completeness | Done | [tests.csv](tests.csv), [thin.csv](thin.csv), [today.json](today.json), this record and linked supporting tables. No raw price history. |
| Three charts | Done | [Opening absorption](01_absorption.png), [gap crossing](02_convergence.png), [Europe and New York](03_west.png). |
| Research card | Done | [codex_research.json](codex_research.json) uses the preselected Nikkei example. Its base rate is the matched positive frequency. |
| Code, tests and independent recalculation | Done | [Replay](reproduce.sh), [validation](validate.py), [independent calculation](independent.py). 54 tests passed. Two isolated builds from the original downloads matched byte for byte on all 39 generated outputs. |
| One draft PR, research path only | Done | Branch `astra/c26-overnight-asia-20261226` into `main`. All changes under `research/c26/`. No ready transition, merge, main or data branch push, SQL, login or key request. |
