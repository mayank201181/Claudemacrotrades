# Reproduce the gold evidence

[PM note](section.md) · [Original protocol](definitions.md) · [Additional survey timing](long_survey.md) · [Year permutations](search_design.md)

Use the shared D07c Python environment and start in `research/d07c`. With the output files present these commands are offline.

```bash
python code/gold/chart.py
python code/gold/check.py
python code/gold/search.py
```

For a full replay, first rebuild D07b’s shared price and positioning cache as described in the [D07c instructions](../README.md). The previous D07b checkout at `a7d86398af3d2053e7af209682407a7fab6d71f4` supplies `inputs_d07`, `i03` and `inference` on `PYTHONPATH`, followed by `$D07_WORK/d07code` at D07 commit `f580dbf56997dcdec98ad019a99623f5df4f688e`. Keep `D07_WORK` outside the checkout.

```bash
python code/gold/study.py
python code/gold/search.py --build
python code/gold/chart.py
python code/gold/check.py
```

The [loader](../code/gold/inputs.py) reads the shared normalized panels, retrieves the successful [supplementary inputs](sources.csv) under `$D07_WORK/gold` and rejects redirects. Raw GitHub payloads must match SHA-256. The pinned QHS4 C++ header is parsed only for its compression dictionary. The Michigan script is used only as documentation of PX5_MD. No third-party source from these additional receipts executes. Yahoo metadata can change, so compare [normalized series](panels.csv). A source revision or an expired hourly chart window can prevent a fresh replay. The original receipts keep their dates.

## Evidence map

- [Primary](primary.csv) reports the D07b HAC and both seeded nulls. [Matched cells](matched_cells.csv.gz) supply every eligible held control for the [exact matched test](matched_exact.csv). Entry date, weekday and number of sessions determine the bucket. Control windows may overlap. [Filter comparisons](filter.csv) instead fix the December and January endpoints in each year. The year-count permutation assumes exchangeability. The rotations preserve adjacent runs on a circle and have coarse resolution. [Robustness](robustness.csv.gz) includes subgroup and best-observation deletion checks.
- [Grid](variants.csv.gz) records each candidate direction in net percentage points. Unqualified fields are the last ceiling of 30% of eligible events, `_is` marks training and `_all` the full series. The 20 pre-sample checks have no new holdout and contribute p = 1. The other 6,218 rows cover 6,125 grid combinations, 70 seasonal controls, one fixed contract, 18 transfers including calendars, and four option series. The grid can have identical returns at different thresholds. Retain those rows for joint BH. [Plateau](plateau.csv) separately deduplicates by entry shift, horizon and eligible years, retaining only rows with three or more outcomes for its sign shares.
- [Window marks](windows.csv.gz) reconstruct each rule. The `year` label is the original December, including a +5-session shift into 2 January 2002 for the 2001 entry. Each rate observation strictly precedes the shifted entry. `bpN` uses N observed rates and `baseN` identifies the first mark. Z and five-session screens use the shifted gold close. [Path marks](path_marks.csv.gz) are the annual unshifted gross percentage paths from day zero. Recovery starts at the first worst close and ends on the first later close at least at entry. Untouched entries have no recovery time. The longest run below entry can include dates before the worst close.
- [Survey calculations](survey.csv.gz) include the publication assumptions, underlying survey editions and price ratio within each edition. For 1975–99 the second published workbook `Inflation.xlsx` independently supplies INFPGDP1YR for the arithmetic check. [Long surveys](long_surveys.csv) retain excluded dates, staleness and level dates. A GNP/GDP deflator, CPI expectation and indexed yield are different measures. Sign agreement uses the binary positive versus nonpositive classification, with a zero in the latter group. Both rate legs use their native 63-observation clocks at the same gold entry.
- [Transfers](transfers.csv.gz) use the unshifted dates, plus [common calendar comparisons](transfer_summary.csv). GC / EURUSD, GC × USDJPY and GC / AUDUSD give local values. Repeat with spot from 2006. OANDA XAUUSD stops on 10 December 2026, stale by eight calendar days on the common Friday cut and used only for historical exposures. The assumed 1.2-pip FX round trip follows [D07b item 1](https://github.com/mayank201181/Claudemacrotrades/blob/a7d86398af3d2053e7af209682407a7fab6d71f4/research/d07b/i01/rules.md). Silver’s cost proxy is four sides at USD 0.004 per ounce plus USD 1.27 / 1,000 per ounce on each side. The index allowance is 10 bp. Liquidity, actual contract sizes, index replication and FX execution differ from these budgets.
- [Options](options.csv) show daily source dates, vol inputs, package cost and expiry outcomes for GC and spot. Each price is a percentage of initial notional. For a normalized forward of one, time T and annualized vol σ, value a call at strike K as N(d1) − K N(d2), with d1 = −ln(K)/(σ√T) + σ√T/2 and d2 = d1 − σ√T. Price 1.00 minus 1.04 and add 0.05 percentage point. Cap the underlying gross percentage gain at 4 and floor at zero before subtracting the debit. [Option summary](option_summary.csv) reports per-trade arithmetic mean R alongside total P&L over total debit. The [current pricing hurdles](current.csv) are model solutions in vol points. The flat-vol solution is restricted to the interval from 1 vol point through Friday’s GVZ because a call spread need not be monotone over all volatility levels.
- [Checks](../code/gold/check.py) rebuild every registration from published event evidence, recalculate the finite tails independently, verify own and common holdout logic, and use put-call parity for option verification. The checks require no database, network or external cache.
