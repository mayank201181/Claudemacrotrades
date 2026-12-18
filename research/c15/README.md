# C15 · Attention by window, regime and tab agreement

[Two-page study](study.md) · [Periods](periods.md) · [Regimes](regimes.md) · [Combined](combined.md) · [Design fixed before the scan](design.md)

**The score still works best as a screen.** Of 133,639 comparable native extremes across blocks and states, 19 labels meet the stated rule and three retain the direction after giving each date equal weight. [Four-hour timing](h4.md), [Hybrid exposure](hybrid_checks.md) and [Scanner timing](scanner_checks.md) explain why these historical concentrations are hard to trade.

## Read the results

- [Download the offline reader](https://github.com/mayank201181/Claudemacrotrades/raw/94897e0f6705119b1f9d9aae278b2d737da11a28/research/c15/results/explorer.html) and open the saved HTML. It includes the 260 consistent labels, their denominators and the nominal follow-ups. It needs no connection. The default view shows the 19 comparable native period and regime results. Expand scope for thin comparators, changes, lower scores, combined methods, pooled reference windows and chance-level readings.
- [Browse all derived data](https://github.com/mayank201181/Claudemacrotrades/tree/94897e0f6705119b1f9d9aae278b2d737da11a28/research/c15/results) · [56 nominal labels](https://github.com/mayank201181/Claudemacrotrades/blob/94897e0f6705119b1f9d9aae278b2d737da11a28/research/c15/results/nominal.csv) · [Follow-ups](https://github.com/mayank201181/Claudemacrotrades/blob/94897e0f6705119b1f9d9aae278b2d737da11a28/research/c15/results/diagnostics.csv) · [How many by chance](https://github.com/mayank201181/Claudemacrotrades/blob/94897e0f6705119b1f9d9aae278b2d737da11a28/research/c15/results/nominal_chance.csv).
- [Query a cell](query.md) for every horizon, both catalyst arms, the full parent sample, daily controls and luck checks. Everything needed to read the compressed tables is in the Python standard library. A score, even 99+, measures unusualness in that metric's history. The outcome side comes from the specific signal and target, never the score magnitude alone.

The data branch is `astra/c15-regimes-data`. From the research checkout, read the exact published edition without switching branches.

```sh
ROOT="$(mktemp -d)"
DATA="$ROOT/published"
mkdir -p "$DATA"
PIN=94897e0f6705119b1f9d9aae278b2d737da11a28
git fetch --no-tags --depth=1 origin "$PIN"
git archive "$PIN:research/c15/results" | tar -xf - -C "$DATA"
(cd "$DATA" && sha256sum -c SHA256SUMS)
python -m research.c15.query "$DATA" --series 11801 --cut 46 --test all --h 5
```

With the dependencies below, `python -m research.c15.verify "$DATA" --workers 3` checks manifests, all shards, arm references, horizons, counts, directional reads, uncertainty labels and summaries. `python -m research.c15.tables "$DATA" --check` checks the tables embedded in the three reports. Omit `--check` to regenerate them.

## What counts as a comparison?

A label identifies **series × cut × test**, with three linked horizons. A series fixes a tab, metric, signal, quote direction, outcome role, unit and band. C13 scores from 60 are the primary extremes. Bands exclude their upper boundary except 99–100. The study uses the original row-level cooldown. Each year belongs to one block per fixed length and up to two rolling windows. States overlap across definitions. The same underlying leg can appear in multiple pairs.

- **Periods** use entry year from 2005 through 16 December 2026. **Regimes** use only information dated before C14's public observation date. See [market definitions](markets.md) and [inflation vintages and Fed cycle](inflation.md). The [crosswalk](crosswalk.md) assigns national exposures only where a jurisdiction is identifiable.
- **Tests** include the unconditional parent plus seven singles, 21 pairs and 3+ under both inclusive and exact definitions. C14 three-valued logic keeps missing evidence separate from known absence. Exact tests require all seven flags observed. A positive exact pair excludes supersets. Its comparator lacks one or both named flags. See [C14 logic](../c14/conditions.py).
- **Direction** follows the [C13 contract](../c13/README.md#clocks-units-and-signs). Returns are in quote direction divided by the entry's 60-session risk times √h. For Hybrid joint payoffs use the smaller signed strike completion. Signal hit rate counts favourable moves divided by n including flats. MFE and MAE are medians in signal direction. On direction-free rows hit rate is blank, excursion orientation is up and no directional test counts. Equal-date median is the median of within-date medians.
- **Controls** pool each contributing contract-year's eligible daily starts once per series, cut and horizon, across both arms. A signed pair with its original strikes is a contract. The daily range is common to all tests of that parent. Intraday entries use daily controls. [Coverage and differences from the archived benchmarks](tapes.md) include the nine missing historical entry dates. The original event paths stay fixed throughout.
- **Thin** means fewer than 20 measurable observations or ten entry dates at a horizon. A measurable directional positive arm is eligible for its own read. The primary **comparable** count also requires a non-thin negative arm at all three horizons for conditional tests. A consistent read requires the same continuation or reversal at every horizon. A mixture with nothing is mixed. A zero median always reads nothing.
- **Combined** uses six methods on the same spaced instrument-days. One row per present tab and one shared outcome. [Construction](combination.md) records clock choice, CFTC net-side replay, tab-level abstentions, frozen coefficients and the restricted C14 evidence used on disagreements. The comparison addresses recorded coincidences, with missing tabs left absent. The pooled version reuses the observations before splitting by agreement.

## How large was the scan?

Counts below include each supported test on a populated series and cut, even when no observation satisfies it. A series entirely absent from a cut has no stored block. The last two columns require all three horizons and a direction. Counts include controls such as lower scores and the repeated pooled-sign view.

| Sample | Labels per horizon | Populated 5d | Populated but thin 5d | Directional positives | Comparable |
| --- | ---: | ---: | ---: | ---: | ---: |
| Periods | 10,462,549 | 1,889,319 | 1,696,012 | 172,990 | 134,814 |
| Regimes | 13,031,616 | 2,478,565 | 2,209,861 | 244,627 | 204,323 |
| Pooled and two halves | 1,739,099 | 362,466 | 318,084 | 40,814 | 34,563 |
| Earlier calendar appendix | 899,670 | 41,894 | 38,026 | 1,064 | 891 |
| **All** | **26,132,934** | **4,772,244** | **4,261,983** | **459,495** | **374,591** |

The 459,495 labels share 434,573 distinct shuffled positive arms. None lacked a valid daily calendar. Of 260 consistent directions, 204 are chance level. The **56 worth a look** comprise 20 native period and 23 native state results including thin comparators, eight native reference results, one change, two lower combined scores and two pooled multi-tab results. The 19 comparable native labels used in the study refer to 15 distinct sets of entries. Different sets can still overlap.

## Reconciliation

The archived sample goes back to **1899**, despite the 2005 shorthand in the brief. The study starts in 2005. The earlier 19,916 extreme observations, 20,255 lower-score observations and 10,181 changes appear in separate calendar windows. Change samples can reuse sub-60 readings. Avoid adding their totals as unique events.

| Pooled comparison | Original | 2005 onward, original n rule | Also require ten dates |
| --- | ---: | ---: | ---: |
| C13, native extremes | 1,422 | 1,394 | 1,370 |
| C14, inclusive extreme contrasts | 4,192 | 4,156 | 4,156 |

- **C13 1265** has 28 observations on four dates. The five-session median is +1.160σ, by date +0.973σ, halves +1.160/+0.786σ and common shuffle 500/500. It remains thin and chance level.
- **C14 11303**, policy data and MA5 turn, still reverses on 27 observations but only 16 dates. Five sessions give −0.799σ, by date −0.502σ, halves −0.165/−1.282σ and 500/500. Opposite ten-session halves and too few dates leave it at chance level.
- **Scanner 13018** gains two inclusive names for one pooled reversal. [Three older Treasury observations](scanner_checks.md) explain the change. Nineteen FOMC decisions underlie 23 readings. The five-session quote median moves from −0.795σ at the recorded close to −0.406σ from the next close. This is a pooled reference case.

## Luck checks

1. Within each instrument and entry year, assign distinct recorded dates without replacement to daily starts. Each repeated instrument-date shares one draw across series, methods and horizons. Assign the longest observed paths first so a shorter tape cannot erase a mature endpoint. Hold the original labels and maturity masks fixed. The null compares timing to ordinary days, without re-estimating a catalyst or regime on the shuffled date.
2. Use 500 draws per arm, seed 20261218 plus the contract-year key. The statistic is the smallest absolute gap from the corresponding daily median across horizons if all three gaps have the same sign, otherwise zero. Both tails count. A percentile of 100 means 500 strictly smaller simulated gaps. The separate five-session percentile uses that horizon alone. The [design](design.md) requires a consistent direction, at least 20 dates throughout, strictly more than 95% wins and stable halves. Split by the middle observation's date at each horizon. Ties go to the later half.
3. **How many by chance?** `chance.csv` counts consistent directions before the extra requirements. `nominal_chance.csv` treats each draw in turn as the outcome and applies all checks, including the permuted dates and halves, against the other 499. That requires 475 strict wins out of 499, versus 476 out of 500 for the data. The observed eligibility set stays fixed. Each panel uses a common draw column to retain duplicate labels. The numbers describe this search, with no multiplicity adjustment.
4. **Sensitivity only.** For each nominal case, [phase.py](phase.py) also shifts whole calendars by one random fraction per year across markets, preserving spacing on like calendars. Different holidays can still separate dates. All 56 beat at least 98.6% on common displacement and 51 beat 95% on the five-session comparison. [Diagnostics](diagnostics.py) rebuild each nominal result from the pinned events, check concentration and repeat the daily comparison within the same state. These checks leave the original assessments unchanged.

## Data dictionary

| In the results directory | Contents |
| --- | --- |
| `population.csv`, `cells.csv`, `cuts.csv` | Counts by cohort, mapping from series to row definition and grid part, and cut definitions. Cuts 1–3 are pooled and half references, 4–43 periods, 44–69 states, 70 onward older windows. Use `series` as key because an original C13 `cell` can also have a change sample. |
| `census.csv` | Label, empty, nonempty, thin, directional and raw observation counts by horizon and sample. Counts of events across tests are overlapping. |
| `comparisons-*.csv.gz` | All non-thin directional positives with both arms, controls, medians, half checks, percentile and final assessment. Read each header once. `comparable` distinguishes the contrast sample. `new_direction` requires a consistent reading while parent and comparator both read nothing throughout. |
| `consistent.csv`, `nominal.csv`, `diagnostics.csv` | Three-horizon directional labels, those worth a look, and detailed checks on those plus C14 11303. `path_set` hashes sorted source IDs. `state_*` uses same-state controls. `ex_year_med5` and `ex_market_med5` remove the largest respective concentration. |
| `by_cut.csv`, `by_test.csv`, `regime_catalysts.csv`, `persistence.csv.gz` | Comparable study counts. `expected` averages consistent reads under the shuffle before the additional checks. `date_robust` counts flags keeping the same direction at equal date weights. Persistence is within a window family. |
| `chance.csv`, `nominal_chance.csv`, `null_flags.csv.gz`, `phase.csv` | Before and after the extra checks, individual replicate hits and the calendar-shift sensitivity. Positive counts include comparable tests. |
| `bridge.csv.gz`, `legacy.csv` | Original versus restricted pooled studies and C13's four-date result. |
| `grid/<part>/keys.csv.gz` | The arms used by each series and cut. ID 1 is the parent, ID 0 the empty set, blank an unsupported test. A `_no` column identifies its complement among assessed observations. |
| `grid/<part>/arms-*.csv.xz` | One row per distinct nonempty set and horizon, including thin and unsigned results. Join on series, cut, arm and horizon. Multiple test names may point to one arm. Each compressed shard repeats its header. |
| `grid/<part>/base.csv.gz`, `review.csv.gz`, `null.csv.gz` | Matched daily counts, returns and excursions. The review is a flat selection starting with non-thin two-session samples. The null table gives common and individual horizon wins, and the draws with a consistent direction or one at least as displaced. |
| `markets*`, `inflation*`, `crosswalk.csv`, `tapes/` | Daily labels, input dates and release events, market identities, source hashes and control coverage. The daily start arrays and raw quotes stay outside git. |
| `combo/`, `combined_checks/` | Derived tab votes, anchors, lock decisions, weights, matched method and breadth results, overlaps. See the [score definitions](combination.md). |
| `h4/`, `hybrid_checks/`, `scanner_checks/` | Entry timing, individual derived outcomes and adjacent cases. |
| `explorer.html`, `SHA256SUMS` | Standalone reader and checksums for all 139 files. |

The native `extreme` and `low` cohorts cover all C13 readings. `change` is the C14 change population. Combined `combined` and `combo_low` split by agreement, `pooled_multi` and `pooled_low` pool across sign mixes. `single` is the separately spaced benchmark. The low groups include Count zero. Labels are assigned before rounding for output. A printed equality at a quartile can hide a very small difference.

## Rebuild from the public inputs

Use a fresh external directory on little-endian Linux with Python 3.12, g++ supporting C++17, zlib headers, git and xz. Three workers ran on four cores with 16 GiB RAM. Allow at least 12 GiB free scratch space. Keep the raw market, calendar and report inputs outside the checkout. Public vendors can revise or withdraw data. Compare the saved receipts before interpreting changes versus the published archive.

From the research checkout, keep the same `ROOT` from above or create a new one with `ROOT="$(mktemp -d)"`.

```sh
python -m pip install -r research/c13/requirements.txt pyarrow==22.0.0
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1
C13=4098b52c62c35eb563b091765a79fe5a522ab437
C14=9aedca0b07e1fb37041e1c35e96edfbd033e9969
mkdir -p "$ROOT/c13" "$ROOT/c14"
git fetch --no-tags --depth=1 origin "$C13" "$C14"
git archive "$C13:research/c13" | tar -xf - -C "$ROOT/c13"
git archive "$C14:research/c14/results" | tar -xf - -C "$ROOT/c14"
(cd "$ROOT/c14" && sha256sum -c SHA256SUMS)
python -m research.c13.verify "$ROOT/c13"
python -m research.c14.verify "$ROOT/c13" "$ROOT/c14"
python -m research.c15.crosswalk "$ROOT/c13" "$ROOT/crosswalk.csv" --tags "$ROOT/c14/tags.csv.gz"
```

Run the [daily controls commands](tapes.md#reproduction) with that same `ROOT`, including `controls` and the coverage audit. They restore the pinned Analogs snapshot and the C14 public daily price cache. The first two lines below fetch missing public state inputs. Omit `--fetch` after caching. For a replay using previously published derived inputs, take the market and inflation labels and audits directly from the data branch. The [alternative offline combined replay](combination.md#catalyst-evidence-and-audit-keys) uses `--locks "$DATA/combo/locks.csv.gz"` in place of `--audit-cftc`. It reproduced the four combined files byte for byte.

```sh
python -m research.c15.markets "$ROOT/tapes" "$ROOT/markets" "$ROOT" --fetch
python -m research.c15.inflation "$ROOT/c14" "$ROOT/inflation" "$ROOT" --fetch
python -m research.c15.combined "$ROOT" "$ROOT/combo" --audit-tags --audit-cftc
python -m research.c15.build "$ROOT" --workers 3
python -m research.c15.analysis "$ROOT"
python -m research.c15.bridge "$ROOT"
python -m research.c15.luck "$ROOT"
python -m research.c15.diagnostics "$ROOT"
python -m research.c15.phase "$ROOT"
python -m research.c15.combo_checks "$ROOT/combo" "$ROOT/results/combined_checks"
python -m research.c15.combo_shuffle "$ROOT"
python -m research.c15.pooled "$ROOT"
python -m research.c15.h4 "$ROOT"
python -m research.c15.hybrid_checks "$ROOT"
python -m research.c15.scanner_checks "$ROOT"
python -m research.c15.explore "$ROOT/results"
python -m research.c15.verify "$ROOT/results" --workers 3 --census "$ROOT/results/census.csv"
python -m research.c15.package "$ROOT" "$ROOT/bundle"
python -m research.c15.verify "$ROOT/bundle" --workers 3
python -m research.c15.tables "$ROOT/bundle" --check
```

The build compiles [scan.cpp](scan.cpp) and [simulate.cpp](simulate.cpp) into scratch, then runs the 13 parts. The package step copies only the specified derived files and checks each shard's readback. Use a fresh destination. `--census` only creates a new file. The daily controls, 576,875 shared date keys, permutation matrices and per-draw results are intermediates.

### Tests and optional history

```sh
python -m pytest --import-mode=importlib -q tests/test_c11_*.py tests/test_c13_*.py tests/test_c14_*.py tests/test_hybrid_attention.py research/c15
npm ci --prefix tests --ignore-scripts
node --test tests/c11_attention.test.cjs tests/c13_attention.test.cjs
python -m research.c15.export "$DATA" "$ROOT/regime_table.json"
```

The final command exports 23 qualifying native regime labels across 11 C13 groups. The independent [live draft](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c15-regimes-live) uses that compact table after selection. It can verify 19 labels with the available inputs and suppresses three exact-negative tests and one local-CPI test. A thin comparator is disclosed. A note describes the pooled history before live filters. No ranking or trigger changes follow from the scan.

## Sources wanted

- Verified long public G10 implied-volatility and ICE BofA MOVE histories. Yahoo's `^MOVE` resolved to a different instrument. Cboe's direct VIX history returned a 307 redirect. See [market alternatives](markets.md#sources-wanted).
- ALFRED release dates, NSA CPI vintages and FRED CPIAUCNS returned HTTP 503. Full first-print histories and reliable local publication dates would reduce uncertainty. See [inflation sources](inflation.md#sources-wanted).
- Dated intraday snapshots and usable daily histories for the affected Asian indices. The optional NZD/SEK check returned 404. See [price coverage](tapes.md#sources-wanted).
- The first executable quote after each actual publication and complete historical tab states, including suppressed and unselected scores. Dated replay alone cannot establish fill quality or the value of a fully populated score.
