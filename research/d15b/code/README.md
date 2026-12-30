# Replay the D15b confirmation

These three selections came from twelve scanned topics with many splits each. Read the frozen [joint inference](../rules/inference.md) and the [VIX](../rules/vix.md), [USDJPY](../rules/yen.md) and [gold](../rules/gold.md) specifications before interpreting results.

## Commit order and checks

All times in this record are Singapore time, 29 December 2026. The [brief](../../../astra_tasks/D15b_confirm_2026-12-29.md) matched SHA-256 `be85a06cc4d8ea1c181d33436eedd73fa457fe2872b363e38523c6d3b40a34b3`. Work began on main `9fb2a05`.

- [09:43:23 · Freeze](https://github.com/mayank201181/Claudemacrotrades/commit/a7213671da8e05f0fa88a714aa48462cb6a71abd) committed the rules, data adapters, analysis, selection tests, grading functions and synthetic checks before computing results.
- [09:47:56 · Item 1](https://github.com/mayank201181/Claudemacrotrades/commit/046504733e871aa753d5b2c448cdfa1d682e89ee) recorded the VIX verdict and ledgers before either payroll run. The provisional index grade included the possible range for the joint adjustment. The only code change moved the chart's pre-launch caption.
- [09:48:15 · Delivery verification](https://github.com/mayank201181/Claudemacrotrades/commit/f937925ee59b76d644539780fac1083fcc973796) added a separate check of COMEX's filed delivery cycle before running the payroll items. It does not change the frozen price-source criterion.
- Two implementation repairs in `gold.py` are visible against the freeze. The 1998–January 2000 forecast slice contained 25 distinct dates but inherited a stale non-unique index flag from the larger file. The script now checks for duplicates, missing dates and distinct counts directly. The current-price check compares the unfilled daily observation and a dated contract against the 13:30 bar. This prevents a patched bar from corroborating itself. Neither repair changes the sampling, thresholds, metrics or grades.
- The separate [closing-price check](vix_close_check.py) reconciles the subsequently located CFE daily-file mirror and timestamped public snapshots. The original [bar record](../vix/quotes_28.csv) and [per-expiry check](../vix/settlement_check.csv) preserve their own publication clocks. [Final 28 December marks](../vix/close_28.csv) separate settlement and quote times. The 2026 year-end window is excluded from historical results.

## Offline audit

With the packages below installed, run `python code/verify.py` from `research/d15b/` using only the committed files. It checks the task digest, links, checklist, claims, match choices, path bounds, costs, grades, exact payroll tails and joint adjustment. Add `--cache` after a replay to verify source digests and the last common quotes behind the reported GC and silver roll spreads. No network or Git history is required by the offline audit.

## Full replay

Use Python 3.12, a checkout containing the two source commits and the public hosts listed in the input scripts. The scripts never need a password, database or key. In the repository root, obtain the source branches if their objects are missing. Use a clean checkout for a replay as the commands regenerate the CSVs and charts.

```sh
git fetch --no-tags origin astra/d15-daily-20261229 codex-inputs
cd research/d15b
python3.12 -m venv .cache/venv
. .cache/venv/bin/activate
python -m pip install -r code/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$PWD/.cache/mpl"
python code/vix_sources.py
python code/yen.py --fetch-only
python code/gold_inputs.py
python code/vix.py
python code/vix_chance.py
python code/vix_quotes.py
# The original run committed the first item's verdict here.
python code/yen.py
sed -i 's/[[:blank:]]*$//' yen/yen.svg  # strip Matplotlib path line endings
python code/gold.py
python code/gold_active_check.py  # verification only, after the frozen ledger
python code/payroll_chance.py
python code/grade.py
python code/vix_close_check.py
python code/verify.py --cache
python -m unittest discover -s code -p '*_test.py'
```

Raw downloads stay under the ignored `.cache/`. The pinned D15 source supplies the payroll masks and dates, the VIX controls and the original research tables. Match source receipts before treating a replay as identical. Public market endpoints can be revised, delayed or retired. Intraday lookback limits and the last available CFE settlement can also change. The time-stamped quote check runs separately from the historical experiment. The interpretations and three summary documents are editorial. The analysis generates the CSVs and charts.

The dated source records are [VIX](../vix/inputs.csv), [FX](../yen/sources.csv) and [metals](../gold/sources.csv). Code reads public D15 commit `6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac` and public calendar commit `7347b50e9ea982b251341c058608c93cbc1b2d0a` by object ID. The calculation treats prices as observed marks and never translates a quote into a settlement.

In the FX ledger select `case=True` for the 43 primary dates. For gold select `group=miss` with nonblank `c2` for the 50 primary dates. A blank path is unavailable. Net extremes are signed moves including the cost of entry and exit. Gold's close-only bounds and missing FX minutes can understate intrawindow extremes. The VIX ledger uses fixed monthly deliveries, with the original index change and tradable net points in separate columns.
