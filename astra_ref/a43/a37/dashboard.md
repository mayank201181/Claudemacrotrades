# Query the hybrid-pair scanner

Run these examples from the extracted package root. Each selects EUR/USD below a 2% move at 63 common trading sessions. The case uses the frozen five-year evaluation ending 23 November 2026. Prices after the as-of date are excluded. For a daily dashboard, point the price, funding and common-fixing paths at updated panels and set the as-of date to the latest completed service date.

### Run the baseline dashboard

Save the complete JSON response. The first jq query returns the top three entries from the default conditional scanner with their directions, threshold sizes and effective sample sizes. The output file includes both conditional tables, the co-movers and the divergence card. No correction switches are required.

```sh
set -eu
python -m hps --prices data/prices.csv --anchor EURUSD --direction below --move 2 \
  --tenor 63 --years 5 --as-of 2026-11-23 --scanner both --json --output dashboard_example.json
jq '[.table1[:3][] | {rank, candidate, direction, move, move_unit, cond_hr, n, n_eff}]' dashboard_example.json
```

### Find the highest-ranked supported second leg

The command scans every eligible candidate before filtering the output. It selects the highest corrected conditional rank with positive lift over its marginal hit rate, an adjusted p-value at or below 5%, and a block-shift placebo pass. An empty array means the scan supplied no qualifying row.

```sh
set -eu
prices=$(mktemp -d)
python scripts/export_frozen.py "$prices"
python -m hps --prices "$prices" --anchor EURUSD --direction below --move 2 \
  --tenor 63 --years 5 --as-of 2026-11-23 --scanner both \
  --calibration walk_forward --strike forward --rates data/rates.csv \
  --clocks matched --fixings data/ecb_aligned.csv --inference block --bh --placebo --json --output /tmp/hps_eurusd_corrected.json
jq '[.table1[] | select(.options.rank != null and .options.hr > .options.individual_hr and .options.q != null and .options.q <= 0.05 and (.options.placebo == 1 or .options.placebo == true))]
    | sort_by(.options.rank) | .[:1]
    | map({candidate, corrected_rank:.options.rank, last_scored_direction:.options.last_direction, last_scored_move:.options.last_move, move_unit,
           historical_cond_hr:.options.hr,n:.options.n,n_eff:.options.n_eff,
           ci95:[.options.lo,.options.hi], q:.options.q, placebo:.options.placebo})' /tmp/hps_eurusd_corrected.json
```

In this frozen run, USD/SEK ranked first in both views. The baseline reported a 92.8% conditional hit rate. The walk-forward estimate was 81.3%, with 380 raw anchor hits, about 88 effective trials, and a 72.6%–88.7% block interval. The walk-forward direction and move in the extract belong to the last scored cohort. Historical conditional HR pools all scored cohorts and their respective strikes.

### Read a row

| Field | Meaning |
|---|---|
| `candidate`, `direction`, `move`, `move_unit` | Candidate ID and legacy calibrated threshold. A percent move of 2 means 2%. Yield and curve moves use bp. The anchor always uses the supplied direction, move and tenor. |
| `cond_hr`, `individual_hr`, `joint_hr` | Both hits / anchor hits, candidate hits / all windows, and both hits / all windows. Each is a fraction. Legacy co-movers preserve the pre-rounding individual rate and also expose `realized_individual_hr` for the scored strike. Conditional lift divides the first rate by the second. |
| `n_windows`, `anchor_hits`, `n` | Overlapping entry dates, dates where the anchor hit, and the trial count for the displayed estimand. Inspect the denominator before interpreting a high conditional percentage. |
| `n_eff`, `n_eff_scope` | Independent-trial equivalent for the displayed rate. The baseline uses Bartlett HAC with lag T−1. Conditional n_eff is capped at anchor hits. Joint n_eff is capped at all windows. An unidentifiable HAC estimate is null. The options record uses paired block variance. Sparse or degenerate nonempty samples yield null with a reason. Zero trials are identified separately. |
| `wilson_lo`, `wilson_hi` | Nominal 95% limits under an independence assumption. Block intervals are in the options record when block inference is selected. |
| `p25`, `median`, `p75` | Candidate's signed terminal-move quartiles among anchor-hit windows, in percent or bp. These describe all anchor-hit windows, including candidate misses. The options record also reports the quartiles for its own scored sample and strike convention. |
| `options.rank`, `options.hr`, `options.lo`, `options.hi` | Corrected rank, estimated rate and interval. Table 1 and Table 2 score conditional HR. Co-movers report unconditional joint HR in `options.hr` and rank by regime lift. Corrected point estimates with walk-forward calibration summarize successive training cohorts. |
| `options.q`, `options.placebo` | BH-adjusted p-value across the eligible scan family and a separate block-offset placebo flag. For conditional rows the contrast is conditional versus marginal HR. For co-movers it is regime versus unconditional joint HR. On card rows inspect `options.div_q` and `options.div_placebo` for recent versus full conditional HR. |
| `options.status` | Coverage and eligibility for the selected settings. A null can indicate insufficient information or a test that was switched off. With zero anchor hits the legacy conditional display uses zero and `cond_defined=false`; this is an undefined rate. |

### Choose the inputs and corrections

- A wide CSV has a `date` column and one numeric level column per instrument. For a local directory, use one `ASSET.csv` or `ASSET.parquet` per symbol with `date,close`. Use the instrument IDs exactly as supplied. A local rates series should contain percentage-point yield levels such as 4.25, and be identified as a rate asset. Avoid filling holiday or missing closes across sessions. Leg calendars are intersected before taking terminal moves.
- The default honors supplied quote orientations. Use `--quote-mode snapshot` for the May engine’s reciprocal-cross behavior. The baseline reproduces the two conditional calibrations and the regime-lift co-mover ranking. Table 1 fits size and direction on the full lookback. Table 2 fits them on completed starts in the trailing year. The card ranks recent/full conditional-HR disagreements. Co-movers rank regime joint HR divided by unconditional joint HR, with regime-window counts alongside. For a long tenor there may be few or zero completed starts within the recent year.
- The correction flags in the examples request walk-forward calibration, forward-relative FX strikes, matched closes, paired block inference, BH adjustment and a placebo test. For a disjoint score phase select `--inference nonoverlap`. Removing a tested candidate with `--candidates` changes its BH comparison family and can change its q-value and rank.
- Forward inputs must contain availability-dated annual-percent rates by currency. The modeled strike reference is spot times the quote-currency accumulation factor divided by the base-currency factor. Missing funding leaves the forward-relative comparison ineligible. The bundled currencies use lagged money-market or policy proxies. Cross-currency basis and the term structure of expected overnight rates can change a market forward.
- A common session date alone does not establish simultaneous closes. Give the scanner matched fixes or documented common clock metadata. A cross-asset pair can have a valid baseline row while its corrected ranking is unavailable. Exchange holidays, stale data and a long tenor reduce the number of eligible windows further.
- The scan evaluates terminal moves only. Historical hit rates depend on the data, threshold, training period and observation convention. Retain the as-of date, actual anchor observation, last pair expiry, both providers when available, and the uncertainty measures with the displayed result.

### Compact tab or scheduled query

The shipped `dashboard_compact.json` is the compact projection of the default sample. To regenerate it directly and query the top candidate on the full lookback, use the following command. The file is also a working schema example for the dashboard team.

```sh
python -m hps --prices data/prices.csv --anchor EURUSD --direction below --move 2 \
  --tenor 63 --lookback 5 --as-of 2026-11-23 --compact --output dashboard_compact.json
jq '.candidates.table1 | map(select(.rank != null)) | first' dashboard_compact.json
```

Use `--source-dir /path/to/daily-series` in place of the bundled wide price file. Omit `--as-of` to use the latest supplied date. The compact response groups candidates under `table1`, `table2` and `comovers`. Every row carries the three HRs, count of windows, relevant denominator `n`, corresponding `effective_n`, and signed `p25`, `median`, `p75`. Fractions are unrounded. A conditional row's denominator is the number of anchor hits; a co-mover row uses the number of joint windows. Enabling corrections changes the active estimates in this projection. Original audit support remains in `raw_windows` and `raw_n`. Cells that cannot be scored retain their status and null rank. Omit `--compact` for baseline and selected profiles side by side.
