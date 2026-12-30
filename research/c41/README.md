# C41 · What remains after US data?

[Five-line verdict](verdict.md) · [January release cards](release_cards.json) · [Dated snapshot](today.json) · [Frozen design](frozen.md) · [Coverage and corrections](completeness.md)

The sample ends **24 December 2026 at 22:00 UTC**, the completed 17:00 New York FX close. The subsequent 26 December calendar is used for scheduling. The files are a research snapshot. A January survey or market reading can change.

## Read the result

- The first row of [tests.csv](tests.csv) is the only confirmation, `USDJPY/new/close/5/fade`. Read `rate`, `matched`, `edge`, `p` and `q` together. The separate `kept` test evaluates the amount. Each field has an `early_` and `late_` counterpart. Missing observations stay blank. Empty registered tests have p = 1.
- The test key is market / calendar or state / starting mark / sessions after first close / statistic. `new` removes **all** C33 dates. `requested` restores the overlapping release sides except weak payrolls. `all` includes those too. `strict_poll` requires both capture and commit before the release confirming the threshold side. `single` has no simultaneous qualifier, `spaced` separates starts by more than ten weekdays. Individual sides use the entire side calendar and can overlap. `matched_NY_dates` requires identical start and terminal NY dates with the FX benchmark, without intervening synthetic closes.
- The calendars have **one row per US date** within each test. When several surprises qualify, the first release leads. A simultaneous tie uses [the frozen order](frozen.md). Individual cases are in [releases.csv](releases.csv). The gap is the first print less the archived survey in thousands of payrolls, m/m percentage points or ISM index points. A cut is inclusive and signed units divide by the cut. `row` is the line in the pinned Forex Factory file. `archive_override` flags differences in time, poll or print from that line. An archived consensus seldom proves what an observer saw immediately before release.
- `close` starts at the previous close, `pre` at the last completed bar ending at publication, `hour` at the same pre-print mark with the first-hour move as denominator. The follow-up always starts at the **first subsequent close**. `fade` counts an opposite post-close move. `news` counts a USDJPY move against the sign of the surprise regardless of the first day. Flat outcomes miss. A flat initial move supplies no direction.
- Let **x** be the signed first move in units of prior normal volatility and **y** the subsequent change at the same scale. Gross giveback is **−sign(x) × y**. Aggregate retention is **1 − Σ giveback / Σ |x|**. For `hour`, divide the sum of signed pre-to-terminal moves by the sum of absolute hour moves. `median_kept` is the median individual fraction, `full_retrace` the fraction finishing at or through the original mark. `hits` and `big_n` in the cross-market panel are sums of within-date fractions.
- Each z uses 1.2533 times the prior 21 valid absolute moves, available by the previous economic close and no older than 63 days. Yield observations are in yield bp. Other moves use bp of the absolute roll-adjusted prior mark. Roll corrections accumulate additively. Floors, round trips and URLs are in [markets.csv](markets.csv). `fee_z` is the assumed round trip divided by that scale, `net_z` subtracts it once and `net_2cost_z` twice. The `matched_` columns repeat the accounting for controls. `markets.csv#SYMBOL` identifies its market row. For ALL, average the market-specific terms within each date before averaging the dates. Calculations exclude financing, carry, index replication and option premia. Reference yields can be published after the economic close.
- `touch` compares a return to the pre-print mark with same-clock ordinary days. `walk` compares it with erfc(|x|/√(2h)), averaged over actual distances. `run_low_z` and `run_high_z` are medians bounding the excursion away before contact. `hit_run_` restricts these to successes. `m1_` repeats the measurement in USDJPY minute data, bracketing the hit candle. For the range test, a gap across the mark by itself never qualifies. Requiring full windows means the +5 and +10 denominators need not coincide.
- `value` and `compare` report the quantities tested. For `kept` these are **giveback shares** so a positive excess always points toward more giveback. `kept` and `base_kept` are the actual retained shares. For a state, `ref_` gives the complement among observations with known state. `edge` is excess in the state minus excess in that complement. The two-sided p-value concerns this interaction. `weak_` states use weak payrolls only. Unemployment and revision flags use the payroll calendar on both sides. Month, volatility and CFTC information precede the print. First-day direction and 10y alignment become available by the first NY close.
- The three gates are `pass_cut`, `holds_both` and `beats_matches` under [the original grading rules](frozen.md). An interaction can earn B in the direction of **less** reversal. B alone does not establish statistical significance. Read `looked_good`, `broke_it` and `still_supports` on C and D rows. [thin.csv](thin.csv) repeats every date in each 3–9 case arm for each era. `p_arm` is the one-sided shift tail for that arm and `p_test` the parent statistic's tail. A small number can be chance in this large family.

## Audit trail

| Evidence | How to check |
| --- | --- |
| [Daily event rows](moves.csv.gz) and [hour and path rows](paths.csv.gz) | Gzipped CSV with z, dates, flags and counts only. Filter on `fresh_leader` and positive `control_n` for the new paired set. Rows with no match retain outcomes for reconciliation. The path file has separate `pre`, `hour` and `touch` rows. No price history is committed. |
| [Clock comparison](audit/clock_comparison.csv) | Arithmetic reconciliation of two previously defined starting marks on common dates and of touches versus terminal retracements. No extra hypothesis, cut or grade. |
| [Availability](audit/availability.csv), [USDJPY exclusions](audit/usdjpy_eligibility.csv) | Counts before and after matching for each horizon and era. Blank intraday fields indicate an unregistered market. Zero means registered without usable pairs. |
| [C33 sign replication](audit/c33_replication.csv), [original dates](audit/c33_dates.csv) | First-hour sign rebuilt from the original clock. A self-contained OANDA hour remains valid in this check even when the daily tape has moved to Yahoo. C41 paths use the corresponding same-feed anchor. |
| [News and hour receipts](audit/release_and_hour_sources.csv), [states](audit/known_at_release.csv), [yen close inputs](audit/yen_states.csv) | Raw response hashes and retrieval times, Git blob pins, announcement timing, prior fixing and futures dates. The latest H.15 daily series is a historical reconstruction. Unknown states are omitted from both arms. |
| [Market receipts](audit/market_receipts.csv), [segments](audit/market_segments.csv), [cross-checks](audit/market_checks.csv), [rolls](roll_days.csv) | Pinned C33 and C24 readers with C23/C18 inputs and main's C13 clock check. [Roll audit](audit/roll_checks.csv) compares the terminal switches against dated contracts. [Auxiliary yields](audit/yield_ranges.csv) remain separate from the timed series. |
| [FX labels](audit/fx_clock.csv), [CNH requests](audit/cnh_daily.csv), [partial ranges](audit/partial_ranges.csv) | Median absolute bp errors on common dates against independent previous, same and next marks. A nearest label is diagnostic. No Yahoo daily FX close enters the results. [As-of ages](audit/fx_asof.csv) are for the direct feed before cross-checking. |
| [Position receipts](audit/options_receipts.csv) and [release clocks](audit/cot_releases.csv) | These C24 filenames refer to the public CFTC archive used for yen Legacy futures-only positions. Tuesday is an observation date, not necessarily a release date. Buffered estimated dates are identified. |
| [Placebos](audit/shifts.csv) and [primary null](audit/primary_null.csv) | Each row is a common pair of weekday rotations, one per era. The latter file has an extra observed row zero. The ordinary candidate set stays fixed. All market-dependent labels and matches follow their shifted date. |
| [Quarter bands](precision.csv), [year drops](robustness.csv.gz), [class drops](asset_drops.csv) | The year deletions are descriptive sensitivities. For each class exclusion, `q_without_*` in tests.csv uses the reconstituted family. The ALL row carries the revised pool's q. A removed market has no revised q. |
| [Blind results](audit/independent_summary.json) and [row checks](audit/independent_comparison.csv) | The separate reader uses raw FF, TradingView, OANDA and Yahoo data plus C24 and C33 calendars. The primary placebo check was added by the author after reconciliation. [Completeness](completeness.md) records discrepancies. |
| [Earlier work](prior_research.csv) and [public reading receipts](audit/paper_sources.csv) | The scan and the original implementations predate the first return calculation in [a4e575d](https://github.com/mayank201181/Claudemacrotrades/tree/a4e575d51508510e5ebe3a3a3f9696f2ac5ef667/research/c41). Agreement was recorded afterwards. |

## Replay

Python 3.12, from this branch's repository root. Keep the scratch directory outside the checkout. [config.py](config.py) pins the assignment, the public inputs branch and every borrowed draft. For a shallow clone, fetch the listed commits by hash if absent. The tests of committed outputs require only the pinned main assignment object and the Python environment.

```bash
export C41_CACHE="$(cd .. && pwd)/scratch/c41"
python3.12 -m venv "$C41_CACHE/repro"
export PATH="$C41_CACHE/repro/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export MPLCONFIGDIR="$C41_CACHE/mpl" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m pip install -r research/c41/requirements.txt
python -m pytest -q -p no:cacheprovider -W error research/c41
```

The complete build uses these commands. Use a clean checkout of the PR for regeneration. The external cache holds response bodies, transient readers and raw prices. No SQL or credentials are used.

```bash
for pin in $(PYTHONPATH=research/c41 python -c 'from config import PINS; print(*PINS.values())'); do
  git cat-file -e "$pin^{commit}" 2>/dev/null || git fetch --no-tags origin "$pin"
done
python research/c41/acquire_inputs.py prefetch
python research/c41/acquire_inputs.py assemble
python research/c41/study.py
python research/c41/publish.py
python research/c41/charts.py
python research/c41/independent.py --cache "$C41_CACHE" --out "$C41_CACHE/blind"
python research/c41/check_shifts.py --cache "$C41_CACHE"
python research/c41/audit_results.py --refresh-cnh
python -m pytest -q -p no:cacheprovider -W error research/c41
```

For a warm cache omit prefetch, use `assemble --offline` and omit `--refresh-cnh`. [reader_tables.py](reader_tables.py) produces the numerical tables embedded in the verdict. [test_study.py](test_study.py) uses synthetic observations and [test_outputs.py](test_outputs.py) checks the published evidence.

Rolling public endpoints can revise data or age out, particularly the Yahoo intraday windows. A later fetch is not guaranteed to recreate the December edition. Compare hashes, source clocks and [the coverage checks](markets.csv) before interpreting any difference. The clean offline replay used the original response bodies.
