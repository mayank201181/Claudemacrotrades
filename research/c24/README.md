# C24 · Big days

Start with [the verdict](verdict.md), [all pooled signals](signals.md), [three signals per market](by_market.md) and [the event watch list](by_event.md). Download [the offline reader](reader.html) and open the file locally to filter by market, event, horizon or option proxy, expand a row for the underlying checks, and export the displayed rows. Select a price row for double costs, the matched hit rate and the change in long net. No external requests or installation required. The [snapshot](today.json) is fixed at 24 December 2026, using each market's own last close. [Completeness](completeness.md) covers omissions, changes and independent replication. [The protocol](frozen.md) and all first-pass estimators were committed before the study ran.

## Quick verification

From `research/c24/`, run `python -m pytest -p no:cacheprovider -q code/release_test.py` with NumPy, pandas, SciPy and pytest. These nine tests use only files in the draft. They reconcile the headline, both price signs, the displayed outlook and scores, all rankings, source identifiers, multiple-testing adjustments, rare cases, calibration and the data in the HTML viewer. The full rebuild below also checks the underlying inputs.

## Reproduction

Use a clean checkout of this revision, Python 3.12, [these packages](requirements.txt), Poppler's `pdftotext` for the announcement rebuild, and a cache outside Git. From the repository root, fetch the public C18 and C23 objects if absent. The shared market loader reads the pinned commits, independent of later draft changes. The main analysis has **no network requirement** once the frozen input cache is present.

```sh
git fetch --no-tags origin 5ebdd803ee0c5f39d6aea6764f5180e471320acc
git fetch --no-tags origin b4c4555ac7683de6496729f564091696234231bc
export C24_WORK=/tmp/c24-public
export PYTHONPATH="$PWD:$PWD/research/c24/code"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p "$C24_WORK/schedule"
python -m pip install -r research/c24/requirements.txt
cd research/c24
python code/markets.py
python code/markets_verify.py
python code/options.py
python code/options.py --check-cuts
python code/schedule.py --fetch --check
python -m pytest -p no:cacheprovider -q code --ignore=code/release_test.py
```

The committed schedule and coverage ledgers suffice to run `features.py`. The schedule command independently rebuilds them. On the retained source cache use `markets.py --offline`, `options.py --offline` and `schedule.py --check`. Check manifests against this commit before analysing. A fresh download can differ or fail, especially rolling intraday windows, expired contracts, revised historical data and dated issuer pages. Raw market levels, raw positions and vendor responses stay outside Git. Original source URLs, timestamps and digests are in the [market](market_receipts.csv), [IV/COT](options_receipts.csv), [event](schedule_sources.csv) and [ECB rule](ecb_rule.csv) ledgers. See [market conventions](markets.md), [options](options.md) and [announcements](schedule.md).

```sh
python code/features.py
python code/scan.py
python code/model.py 1
python code/model.py 3
python code/model.py 5
python code/model.py merge
python code/produce.py
python code/charts.py
python code/expand_thin.py
python code/guide.py
python code/reader.py
python code/blind.py
python code/audit.py
python code/validate.py --final
python -m pytest -p no:cacheprovider -q code/release_test.py
```

For parallel runs, `python code/implied.py` can build the monthly IV file before launching the three model processes. The scan builds the same file and replaces it atomically. Filenames under `C24_WORK` are internal caches. Do not load pickles from other parties. The full panel, IV join and forecast caches may need several GB of working memory. Hand-written interpretation is separate from estimation. The [independent calculation](blind.md) reads three original responses and checks their digests. [Reconciliation](tables/blind_differences.csv) uses only the independently written results and the published study tables. [Completeness](completeness.md) records changes following the freeze.

For the optional reader smoke test use Node 24, Playwright 1.62.1 available to Node, and Chromium installed locally. Set `C24_CHROMIUM` to the browser executable if different from `/usr/bin/chromium`. Run `node code/reader_test.cjs` from this directory. It tests the HTML offline at 390 and 1,360 pixels, including filters and CSV export. Screenshots stay under `C24_WORK`.

## Reading the files

- [Tests](tests.csv) has one row per estimable contrast. `metric=odds` is a probability on [0,1]. `metric=net_gap` is a difference between conditional and normal **long net** in bp. Positive is a better outcome for insurance buyers relative to normal. [Prices](tables/implied.csv) gives the actual absolute comparison in both directions. All `_bp` fields are price bp, or yield bp for rates. Empty means unavailable. No pooling across different payoff units.
- `n` = entry dates, `cases` = market starts on them, `n_base` = all eligible starts before flagging. `normal` averages the markets' base rates at the exposed mix. `raised` is the flagged rate even if lower. `matched_exposed` and `matched` use the same paired subset. `lift` and stress-test columns without `_n` are differences. `early_` = through 2018, `late_` = 2019–26. `annual_shift0` uses the within-year comparison and `global_shift0` the full-period normal. `q` grades the annual null. `q_global` belongs to a separate diagnostic.
- [Exposure audit](tables/observations.csv.gz) is ordinary gzipped CSV, one row per origin. It contains realised z (rounded after classification), state date, horizon hits and the exact 1/0/blank input flags. Each schedule suffix denotes the number of *planned* sessions searched at the origin. [Support](tables/support.csv) includes ungraded cells lacking flags or controls. [Base rates](tables/base.csv), [clocks](tables/clocks.csv), [FX alternatives](tables/fx_windows.csv), [costs](tables/costs.csv) and [rolls](roll_days.csv) document the denominators.
- [Thin cases](thin.csv) expands each 3–9 observation cell by date, including separate eras. Cells may overlap. Signed z follows the displayed quote convention. For direction rows, `hits` counts strictly positive oriented moves, `up` splits ties, and the binomial diagnostic ignores ties. `p_timing_all` is for the primary full-sample contrast. The extra diagnostic rows `paired_iv`, `exclusive_us` and `common_strip` give the paired IV observations, second comparison arm and common SPX strip dates. They have only the binomial reference. The separate [tenor coverage ledger](tables/tenor_thin.csv) describes the small full-tenor windows without an event test.
- The downloadable [market](tables/by_market.csv) and [event](tables/by_event.csv) tables cover all horizons. The [reading copy](tables/distinct_by_market.csv) uses one label for duplicate domestic policy decisions. The [snapshot table](tables/snapshot.csv) adds the 21-to-250 scale ratio and trailing volatility rank to the forecast context. [Own vs US](tables/own_vs_us.csv) reports exclusive exposures. [Announcement dates](tables/announcement_dates.csv) reclusters cross-clock windows. [Sensitivities](tables/sensitivity.csv) separates the alternate scale, strict notice evidence, archive-only dates, class subsets and release restrictions. Missing coverage is a limitation, never a negative observation.
- [SPX strip](tables/spx_strip.csv) compares three cash-bell tenors on the same sample. [Matched IV](tables/matched_iv.csv) controls for the IV rank, [tenor check](tables/tenor_check.csv) compares variance at the quoted tenor. [IV increment](tables/iv_increment.csv) compares models trained on identical rows with and without a monthly measure.
- [Brier](tables/brier.csv), [calibration](tables/calibration.csv), [annual scores](tables/model_years.csv), [stress](tables/model_stress.csv), [dates trained](tables/fits.csv) and [coefficients](tables/coefficients.csv) use `all` for the broad panel, `covered` for the IV subset without using IV features, and `iv` for the same subset with them. A positive gain is lower loss. [Direction](tables/direction.csv) covers first hits and whole windows after raised forecasts.
