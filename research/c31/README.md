# C31 · What followed Asia flows

**The clearest persistence was in subsequent orders.** Foreign KOSPI sales continued over the next five reports on 79% of matched dates, yet the five-session index gap changed sign across eras. No comparison met the joint 10% false-discovery cut.

[Five-line verdict and evidence](verdict.md) · [Each line, both tails](lines.md) · [Current snapshot](today.json) · [Tab JSON](flows_stats.json) · [Scope and gaps](completeness.md) · [Protocol](frozen.md)

## Where to look

| Question | Files | Reading convention |
|---|---|---|
| How large is the latest print? | [Today](today.json), [tab](flows_stats.json), [reconciliation](tab_checks.csv) | USD mn. Each line keeps its own date. The state starts later than some research histories. |
| What happened around similar flows? | [Tests](tests.csv), [coverage](coverage.csv), [dated ledger](history.csv.gz) | Before and during refer to the actual trade or reporting period. Forward measures start from the first close on a strictly later date than the information gate. |
| Are these cases repeatable? | [All small samples](thin.csv), [inference](inference.json), [audit of the anchor](audit/matched_dates.csv) | A calendar date weighs one, even for a batch. Overlapping windows still share exposures. |
| Who absorbed, and when did the pressure end? | [Counterparties](other_side.csv), [quiet observations](quiet.csv), [Korean accounts](audit/korean_accounts.csv), [subsequent flows](next_flows.csv), [resolution](resolution.csv) | Missing parties stay unidentified. The measured counterparties traded securities. The data cannot establish who traded FX. |
| How long did the run last? | [Episodes](runs.csv), [all cutoffs](endings.csv) | Count actual reports. Endings include missing, zero and live observations. The side of a turn is the preceding run. |
| Was it regional or calendar driven? | [Joint components](joint_dates.csv), [known dates](calendar.csv), [MSCI](msci_dates.csv), [MOF labels](mof_calendar_checks.csv) | Joint dates require every component. Calendar removal changes the match pool as well as the events. |
| Did currency sensitivity change? | [Annual slopes](currency.csv), [separate fixing comparisons](fixing_sensitivity.csv) | Local appreciation in log % per USD bn. Slopes are contemporaneous. Look at changes in flow dispersion and correlation alongside each slope. |
| Where did the numbers come from? | [Prior work](prior_research.csv), [source checks](official_checks.csv), [FX conversions](conversion_sources.csv), [daily prefixes](monthly/EXTENSIONS.md), [monthly reports](monthly/README.md), [market archive](markets/README.md), [regional yields](rates/README.md) | Source URLs and content hashes identify the public captures. No raw price series live here. |
| Which close or cost? | [Combined order](close_order.csv), [rates](rates/coverage.csv), [FX dates](markets/fx_dates.csv), [rolls](markets/rolls.csv), [round trips](markets/costs.csv), [normalized hashes](price_hashes.csv) | Lower order is earlier, ties give no precedence. January and July show seasonal clock changes. The mark and its public dissemination can occur at different times. |

### Reading the test ledger

The large files may exceed GitHub’s preview limit. [Read the small tables by line](lines.md) or extract rows from a checkout. This example prints the KOSPI comparison and its robustness checks.

```sh
python - <<'PY'
import csv
with open('research/c31/tests.csv', encoding='utf-8') as ledger:
    row = next(r for r in csv.DictReader(ledger) if r['test_id'] == 'T00641')
    for key, value in row.items():
        if value:
            print(key, value)
PY
```

- A row is a line × reporting window × screen × side × outcome × forward horizon. `T00641` is the prespecified KOSPI comparison. The [frozen protocol](frozen.md) defines each screen. `p10` and `p5` mean own-history deciles and ventiles, inclusive. The distribution can drift. A decile need not contain 10% of the full sample. `sell` and `buy` label lower and upper quantiles.
- `signals` counts distinct release dates. `raw_n` needs a mature price path. `n` also needs an earlier, eligible comparison with a complete path. `controls` counts distinct earlier dates, `reports` counts the underlying paired prints. `flow_usdm` and `normal_usdm` are median flow amounts. `z`, `normal_z` and `mae_z` describe the matching feature. `same_day_z` and `big_n` describe the outcome market's daily change at the window end.
- `before` and `during` are medians on the paired sample. `mean`, `median` and `up` are the forward response and the fraction strictly positive. `normal` means the paired ordinary-date **mean**, with separate median and up fields. `excess` is the mean paired gap. `median_difference` is the median of pair differences. `raw_*` describes the unmatched pool including paired cases. `pre_*` and `late_*` split at 1 January 2019 by gate.
- `strict_*` requires continuous fresh terminal-hour FX marks. Only FX has a separate strict probability. `dual_*` matches the target's own move alongside the reference. This can change which control is chosen, so the usable date count can rise. Divergence already requires both moves. `nonoverlap_*` keeps the first event until its path has expired. `drop2` and `no_crises` are the remaining mean gaps.
- Quoted `USDxxx` outcomes are **positive for local appreciation**, including JPY. Yields are positive for higher rates. Price moves are log %, linked futures use scaled differences, yields are in bp and baskets in normalized units. `cost` has the same unit as the response. `gap_less_cost` and `gross_less_cost` subtract one assumed round trip from the respective absolute magnitudes. They imply neither a position nor a realized return.
- `draws` counts valid rotations out of 2,000. Missing draws count against significance. `p` is two-sided. `q` includes all primary and diagnostic slots, with unestimable slots kept at one. `cut`, `both`, `beats` are the three grade tests. A needs all three, B two, C describes and D reverses across sufficiently populated eras. `read` explains every C and D. Neither B nor any 3–9 case establishes a reliable forecast.
- [Thin rows](thin.csv) use sample `matched`, `unpaired`, `pre`, `late`, `strict` or `fixing`. The same print can appear more than once. Each row has the probability for the entire indicated sample. `T` IDs join to tests and `F` IDs to alternative clocks. A subgroup already identical in size to the full matched sample is represented by the matched rows. Blank numeric fields mean unavailable or inapplicable.
- In [history](history.csv.gz), `start` is the preceding boundary, `date` the flow date and `known` the gate. `fx`, `eq`, `y` and `extra*` identify markets. Suffixes give earlier moves, daily and window z, clock dates and forward changes. This is a date ledger, including currently immature cases and paths censored by the research split. Use the test ledger for inference. Calendar flags on individual dates extend over the full window in the exclusion tests.
- In [joint dates](joint_dates.csv), the bilateral score is the less extreme of the two qualifying percentiles. It is 50 if both are ordinary and blank outside those sets. The other regional scores rank the average constituent rank. There is no claim that every market sold. In [resolution](resolution.csv), the control side always uses the event’s direction. Both percentages use information available at the same FX endpoint. In [next flows](next_flows.csv), the clock is the next specified number of flow observations instead.

## Reproduction

Use Python 3.12 from the repository root. All downloads, compiled archives and prices belong in an external work directory. These commands assume the dated Git objects and saved captures are still available. Commands without `--offline` can populate missing public inputs. Live vendors can revise history and expire contracts. The study refuses an unexpected edition when checking pinned fingerprints.

```sh
W=/workspace/scratch/c31
python3.12 -m venv "$W/check-env"
. "$W/check-env/bin/activate"
python -m pip install -r research/c31/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export MPLCONFIGDIR="$W/mpl"
python -m pytest -q research/c31
```

### Rebuild only the tab

Give the builder the raw state file. It reads no study CSV, research prefix, monthly report, current tab statistics or stored forecast. Its local dependencies include the immutable reader code and the public source and cost manifests. The default command builds the dated price panel. Use `--cached` to reuse normalized price files and conversion captures.

```sh
python research/c31/build_flows_stats.py --state "$W/asiaflows_state.json" \
  --work "$W/tab-only" --out "$W/tab-only/flows_stats.json"
cmp "$W/tab-only/flows_stats.json" research/c31/flows_stats.json
```

- Each line has `as_of`, `known`, `behind`, `converted_at`, `frequency`, `markets`, `reference`, `windows`, `day_windows` and one sentence. Index the window by reporting units. Check `day_windows` first for Japan. Daily flow cannot be reconstructed from a weekly report.
- `sum` is USD mn. `pct` compares to prior history only. `history_n` counts earlier valid sums. `n` counts earlier sums at least as negative for sales or as positive for purchases. A zero admits all. `dates` holds up to 30, latest first. These counts include immature paths.
- For example, `lines.tw_foreign.windows["60"].after.index["5"]` is decoded by the top-level `columns`. The order is complete count, median, share up, matched count, ordinary median, ordinary share up, paired case median, paired case share up and strict clock count. Compare the **paired** median with the ordinary median. The whole sample and matched subset can differ sharply. The last count covers **all complete cases** with fresh FX closes throughout, before matching. It can exceed the matched count. A zero means no fully fresh case. The tab warns when this applies to the five-session FX comparison in a line’s sentence.
- The captured study prices end on or before 25 December 2026. The builder reports their first and last dates and age. This research snapshot changes no production job. A newer state needs correspondingly updated public price captures.

### Rebuild the full study

Use the edition IDs below on a shallow checkout if needed. Source code from sibling branches is read by hash, with no checkout of those branches. C24 supplies the MSCI source list. C28 supplies public market readers. The [monthly](monthly/README.md), [rates](rates/README.md) and [market](markets/README.md) notes give all underlying definitions and limits.

```sh
for ref in 8d56c6061d0c707bbbf8c854dae882eb3758518f \
  7347b50e9ea982b251341c058608c93cbc1b2d0a \
  9565b1ed99593c02856414964d0bfcf63778697b \
  094c4b9e114c2d076da24462e370964c656d7b98
do
  git cat-file -e "$ref^{commit}" || git fetch --no-tags --depth=1 origin "$ref"
done
python -m research.c31.verify_inputs --work "$W"
python -m research.c31.date_audit --work "$W"
python -m research.c31.conversion --work "$W" --receipt "$W/translation.csv"
python -m research.c31.monthly.extensions --work "$W/monthly" --verify
python -m research.c31.rates --work "$W" --verify
python -m research.c31.markets.acquire --work "$W" --verify
python -m research.c31.markets.verify --work "$W"
python -m research.c31.run --work "$W"
python -m research.c31.reader
python -m research.c31.charts
python -m research.c31.validate --work "$W"
python research/c31/audit/blind.py "$W" > "$W/blind-replay.json"
cmp "$W/blind-replay.json" research/c31/audit/blind.json
python -m research.c31.audit.reconcile --work "$W"
```

For an offline replay from intact normalized inputs, run `markets.verify`, the monthly and rates commands with `--offline`, then start at `research.c31.run`. Its `--out` option writes the 18 machine files to a separate directory. The [audit code](audit/reconcile.py) compares the frozen test and every matched date against the independently authored [blind calculation](audit/blind.py). The validation and reconciliation commands accept `--publish` to regenerate their own audit tables. They never set a signal or modify a grade.
