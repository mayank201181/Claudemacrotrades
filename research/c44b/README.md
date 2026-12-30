# C44b · Henry Hub front spread

Read the [five-line answer](verdict.md) first. The [December review](december.md) covers the open observation through 24 December 2026. The [tail histories](tail_cases.md) distinguish a move in the expiring contract from a mechanical contract change. [Completion and replication](completeness.md) records the study history, two implementation corrections and blind checks.

## Evidence map

| Question | Files |
|---|---|
| What was fixed before measurement? | [Original task](../../astra_tasks/C44b_gas_front_confirm_2026-12-27.md), [survey](prior_research.csv), [protocol](frozen.md), [sources](sources.md), [code digests](freeze.sha256) and [first result](first.json) |
| Did the fall help? | [All 21 rows](tests.csv), [era splits](by_period.csv), [grade explanations](grade_notes.md), [alternative controls](matching.csv) and [nearest dates](donors.csv.gz) |
| Which contracts, signal and entry? | [Event ledger](cases.csv), [attrition](attrition.csv), [coverage](coverage.csv), [contract checks](contract_checks.csv) and [switches](roll_days.csv) |
| Does it survive fixing deliveries? | [Common sample](common_fixed.csv), [all eligible winter responses](winter_response.csv) and [dated attempts](winter_dates.csv) |
| Does repetition matter? | [Overlap groups](episodes.csv), [stress cuts](robustness.csv), [class omissions](class_cut.csv) and [clustered market dates](date_clusters.csv) |
| How unusual is it? | [Synchronized placebo record](shifts.csv.gz), [thin cases](thin.csv), [paired chart](01_matches.png) |
| What hurt? | [Close paths](paths.csv), [maximum widening](risk.csv), [season splits](seasons.csv), [weather and inventories](tail_inputs.csv), [new releases](releases.csv), [weekly reports](report_index.csv) and [loss chart](02_path_risk.png) |
| Where is the latest case? | [Point-in-time snapshot](today.json), [December paths](december_paths.csv), [dated context](december_context.csv) and [every December case](03_december.png) |
| Can it be checked? | [Input receipts](receipts.csv.gz), [additional references](case_sources.csv), [independent quantities](reconciliation.csv), [independent dates](independent_dates.csv) and [standalone summary](codex_research.json) |

## Reading the files

- **Sign and units.** Positive means narrowing after either direction of shock. Henry uses USD/MMBtu in the test, event, matching and robustness ledgers. Multiply by 100 for the report. The path, seasonal and risk tables, including `risk.gross`, are already in cents. The other contracts and the equal-date pool have units beside the results. Count fields are observations, not necessarily independent episodes.
- **Clock.** `obs` is the original market date. `known` is when the signal becomes eligible. `date` is the anchor. `entry` is the next close. `held` gives the delivery pair at entry. Signal inputs stop at the anchor. Entry determines the actual contracts, and later switches determine realized charges. Each full switch adds one round trip. A genuine price move on expiry remains. The switch itself is repriced using both incoming contracts' previous marks.
- **WTI date labels.** The delayed midnight UTC series matches on its observation month. In the donor file three availability dates cross a month boundary. 2 January 2025 represents 31 December 2024, 1 July 2024 represents 28 June 2024, and 1 October 2024 represents 30 September 2024. All 550 WTI control rows agree on the observed calendar and delivery months and use another year.
- **Censoring.** `anchors` includes signals without a complete path. `n` counts complete dates. `normal_n` is the ordinary comparison count. For fixed pairs `planned` and `exit_cap` are derived from sessions on the observed calendar. When expiry lies beyond that calendar the horizon is a placeholder. Only `reason=complete` has a realized payoff. An incomplete rolling path shows blanks from the first broken link. A day-zero net in the December chart is simply the assumed cost of immediate liquidation.
- **Controls.** Five quiet days per trigger, other years, same calendar and front delivery months and era, nearest positive pre-move premiums. `matched_gross` is event gross restricted to complete pairs. `control` is the median of control medians. `difference`, `after` and `like_for_like` are the median event less its own control using gross/gross, net/gross and net/net. `imbalance` is median donor premium less target premium. `max_distance` uses the most distant of the five. `donor_years` counts distinct years within each set. The broad C44 comparison uses the entire eligible bucket. Only the nearest-five variants have donor rows. For the live trigger the donors have historical outcomes but no scored counterpart.
- **Chance and cost.** `p` and `match_p` are two-sided rank tests. The two q columns adjust all 42 together. `max_p` uses the largest absolute statistic in each synchronized draw. Draws preserve common dates within each era, with availability recalculated. `edge` compares each event net to the ordinary gross median of its era. `hit` and `base_rate` run from zero to one. Fields ending in `_pct` are percentages. Each payoff pays its own costs before aggregation. A pooled net median can differ from gross median minus median cost.
- **Portfolio counts.** `date_clusters.csv` shows completed signals for peers alone or all six markets. The peer pool scales returns and costs by each contract's basic round trip and averages available members once per date. Matched rows require five donors at member level. The ordinary pool averages all available markets. Diagnostics and their overlapping subsamples are never new discoveries.
- **Provenance.** The study inputs have checksums and fetch times or commit times. Additional case references list publication and check dates. They are for interpretation and cross-checks only. No raw price history, private position or downloaded article text is distributed.

## Reproduction

Linux, Git, Python 3.12, SHA-256 utilities and Poppler's `pdftotext` are sufficient for the documented workflow. The data readers require the selected Git objects even when public files are cached. The pinned C44 adapter imports C32 and the main EIA reader. The C33 release dates and the permitted calendar come from Git. Start at the repository root on this PR's branch.

```bash
git fetch --no-tags origin \
  5a693ce6734ee1bcabd1a7440bfb7a39dab3663f \
  65ad3d107d51e7077e38ecf4d6c87c9c2107ebb2 \
  b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba \
  7347b50e9ea982b251341c058608c93cbc1b2d0a
cd research/c44b
mkdir -p .local/tmp .local/mpl
export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OPENBLAS_NUM_THREADS=1
export MPLCONFIGDIR="$PWD/.local/mpl" TMPDIR="$PWD/.local/tmp" PYTHONPATH="$PWD/../.."
python3.12 -m venv .local/reproenv
source .local/reproenv/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check
sha256sum --check freeze.sha256
python -B -m pytest -q -p no:cacheprovider test_study.py
python -B independent.py --self-test
python -B sources.py all
python -B run.py --first
python -B run.py
python -B independent.py --run
python -B verify.py
python -B run.py --replay
python -B verify.py --replay
```

The last two commands write a second copy under `.local/replay/` and compare it to the study directory. The independent program reads raw inputs without importing the research engine. For the artificial end-to-end exercise run `python -B test_study.py`. It writes only to `.local/synthetic/`.

**Vintage limits.** The public endpoints include live archives. A fresh acquisition will put new fetch times in the receipts and some sites revise or replace files. Keep the original receipts for comparison. Exact byte replay refers to a fixed cache and environment. Run in a disposable checkout if reacquiring. A changed first test causes an error. Do not overwrite the first record to suppress it. Dated narrative reviews and the prior-work comparison column were completed manually after scoring.
