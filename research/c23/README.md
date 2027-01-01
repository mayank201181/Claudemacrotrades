# C23 · Time at the extreme · 24 December 2026

**Use the age to describe rarity.** Of the 81 markets on the screen, 17 have outlasted at least four in five earlier stays on the same side of their one-year range. None of the 18 primary comparisons cleared the 10% false-discovery cut. [Verdict](verdict.md) · [Ten cards and silver](cards.md) · [All 81](card_index.md)

### Follow one case

- [Silver futures](silver.md) separates the 87 earlier endings from the 19 that reached day 41. Check the [original dates](card_dates.md#silver_fut), [outcomes and benchmarks](card_groups.md#silver_fut), [wider exit](one_atr/card_groups.md#silver_fut) and [desk counts](metals.md). The history starts with London fixings in 1975 and switches to Yahoo futures on 30 August 2000.
- The [dated data correction](data_correction.md) puts the 30 October 2014 silver fall back into the forward moves. Gold, silver and copper use raw front changes and volatility, retaining carry at switches. The previous adjustment is alongside as a check. Brent remains adjusted, with [large removed gaps](brent_switches.csv) flagged. [Every primary result before and after](primary_before_after.md) uses the original rules.
- [Hand checks](card_checks.md) show both the last close in the area and the third qualifying close that confirms the exit. The former requires hindsight. [Implementation and verification](implementation.md) records the order of work. [Completeness](completeness.md) covers limitations.

### Files by question

The top-level results use 0.5 ATR. [one_atr](one_atr) contains the same analysis at 1 ATR, descriptive throughout. Neither the wider margin nor a regime slice adds to the test family. Files ending in `.csv.gz` are gzip-compressed UTF-8 CSV. Open the large files locally or use the linked reading tables.

| Question | First stop | Detail |
|---|---|---|
| How unusual? | [Market rarity](rarity.csv) · [Classes](class_rarity.csv) | [Individual stays](stays.csv) · [Alternative definitions](sensitivity_rarity.csv.gz) |
| How do they end? | [Exits by age](age_exits.csv) · [Exits per session](hazard.csv) · [After the end](after_end.csv) | Per market [exits](market_exits.csv.gz), [hazard](market_hazard.csv.gz), [after the end](market_after_end.csv.gz) |
| What follows day k? | [Both periods and margins](horizons.md) · [Full distributions](bounce.csv.gz) | [Markets](market_bounce.csv.gz) · [Controls](market_controls.csv.gz) · [Metal checks](metal_bounce_check.csv.gz) |
| Does FX reach 60%? | [New York and other clocks](fx_clock.csv.gz) | [Votes by month](currency_months.csv.gz) · [Underlying entries](fx_dates.csv.gz) |
| What about triggers and evidence? | [Evidence by side](evidence_scan.md) · [All scans](tests.csv) | [Overlap](overlap.csv) · [Sensitivity](sensitivity.csv.gz) · [Stresses](scan_stress.csv.gz) · [Sparse cases](thin.csv.gz) |
| What was tested? | [Freeze](frozen.md) · [18 results](primary.csv) | [Arm dates](primary_dates.csv.gz) · [Eras](periods.csv) · [Stress tests](stress.csv) · [Common shifts](placebo.csv.gz) |
| What is on the screen? | [Card index](card_index.md) · [Full JSON](today.json) | [Groups](card_groups.md) · [Histories](card_dates.md) · [Wider groups](one_atr/card_groups.md) · [Wider histories](one_atr/card_dates.md) |
| Which regimes match? | [Sources and release lags](evidence_sources.md) · [Counts and moves](regime_views.csv.gz) | [Case-level tags](regime_cases.csv.gz) · [Our basket versus DXY](dollar_case_differences.csv.gz) · [Common dates](regime_overlap.csv) |
| What is the source? | [Coverage and exclusions](sources.md) · [Inventory](data_sources.csv) · [Sources by interval](source_segments.csv) | [Receipts](input_receipts.csv) · [Calendar checks](calendar_audit.csv) · [ATR calibration](atr_calibration.csv) · [CFTC](cftc_sources.csv) · [Macro inputs](regime_sources.csv) |
| How was the data fault handled? | [Dated change](data_correction.md) · [Comparison](primary_before_after.csv) | [All switches](switch_nights.csv) · [Both metal paths](metals_move_check.csv.gz) · [Prior results](before_correction) |

### Reading the columns

- **Dates.** Day one is the first hit. An entry at age k is the first qualifying close at k or later. Each stay contributes at most once per threshold or bucket. `first21` and `first41` in the stays file are eligible dates. Rarity also gives the calendar dates the elapsed ages were attained. `closes_outside` counts intervening closes beyond the tenth. `end` is the final inside close of a confirmed stay. `confirmed_on` is when that becomes knowable. An empty end is censored. Breaks between source segments censor open stays. The latest unfinished stay can have observed short-horizon moves in a study even though it never enters the card's prior completed history.
- **Clocks.** The price grid uses 63, 126, 252, 504 and 1,260 sessions. The first eligible 252-session observation has priority on cards, then 126, 504, 63, 1,260, RSI and MACD. Price entries use the outer 10%. `grace` uses the margin named in the file. `zero` is three strict closes outside with zero margin, `buffer` the older 25% exit, `strict` an uninterrupted run. Results for the main grid cell appear in the main files, remaining cells in the sensitivity tables.
- **Samples.** Use market, side, L and start to identify a stay within a margin. Starts from 2000 define the second history for rarity and card groups. For forward tests, filter by eligible entry date. Retain earlier warm-up and exclude forward windows straddling a period end. `start_year` and `source` identify the underlying history. Where supplied, `first_case_year` is the first actual contribution. A dagger or proxy count marks the use of estimated ranges.
- **Units.** Positive signed changes in the cards, dated rows and the ordinary `up` fields mean the quote rose. Market percentages use the absolute entry price, with the raw front as denominator on additive paths. Rates and curves use bp. In the bounce tables and `*_turn_s`, positive means toward reversal, up at lows and down at highs. A flat is neither. Normalised sizes divide by the sample SD of the 60 daily changes through entry times √h. Percent and bp distributions stay separate. Missing data are blank, null or NA, including an unobserved forward window.
- **Comparators.** `stays` counts each stay once. `all_in_zone_days` shows repeated qualifying days. `base` and `match` weight ordinary or comparable dates by the markets and characteristics of the cases. Use `matched_stays` for the covered subset. The control pool needs an observable outcome and, when matching, matching thirds of the prior 20-session move and distance from the 100-day average outside both zones. An off-zone control cannot have a stay end. `bounce_first` and `continue_first` use equal distances of one normal ten-session move. Neither means neither level had closed through by the stated horizon.
- **Tests.** In [tests.csv](tests.csv), `B`, `B_days` and `B_bucket` distinguish thresholds, repeated sessions and buckets. `C` includes individual, paired and common trigger populations. `C_live` includes breaks. `D` uses oscillator age and `D_price` holds price age fixed. `E` compares evidence at first eligibility, `E_any` a later first signal and `E_count` peer counts. `cases` counts occurrences and `n` the outcomes available at h. `primary_arm` identifies inputs. Only [primary.csv](primary.csv) carries primary inference. Its `effect` is the difference in bounce shares after own-market normal frequencies are removed. Multiply by 100 for percentage points. `matched_gap` uses matched excess instead. `effective_n` or `eff_a` and `eff_b` measure calendar-month concentration, distinct from the number of occupied months. [Grade gates](frozen.md) were set in advance.
- **Small groups.** Read each vector in [thin.csv.gz](thin.csv.gz) in the same order as `dates`. Counts of 2–9 are retained per instrument, side, signal, arm and period. `move10` gives native changes, `s10` scaled changes, `observed10` the number available. `p10` is a two-sided binomial comparison to that market's normal frequency, conditional on independent observations. Shared dates, overlapping outcomes and the number of cuts make it descriptive only.

### Daily integration

[code/stay.py](code/stay.py) is pure Python with no data fetch, dependency or clock access. Call `card_facts` with strictly increasing (ISO date, close) pairs. Supply aligned highs, lows, segment labels and a calibrated ATR ratio where available. For a close-only series with no paired observations, pass the class multiplier from [atr_calibration.csv](atr_calibration.csv). The bare-close fallback of one is marked uncalibrated. Supply aligned `values` for changes on a separate return basis. Omit it for raw front metals. The pure function covers price, oscillator and rarity facts. The research job joins external evidence, relative histories and regime tables in a separate pass.

`today.json` holds `regime_now`, `markets`, `stale`, `regime_classes` and a methods guide. On each market, `past_signal` selects the displayed clock. `groups` and `groups_class` include `ended_before`, `reached` and `conditional_on_reaching`. Compare `groups.comparators` at this exact age. `past` has the market's qualifying cases. When there are none, the longest earlier stays are shown with no invented entry. `relatives` stays separate. `since_2000` repeats that history. `one_margin` contains the 1 ATR price clocks. The zero-margin `reference` is for count checks. Additional active price and oscillator clocks carry their own panels. The oscillator definition is common to both margins.

The parent panel's `regime_views` contains the unfiltered count and individual filters on volatility, our dollar basket and the curve. Joint lists are [market, stay start, anchor date]. The two shorter-stay anchors refer to the same cases and must never be added. The curve's change over 63 sessions is a tag only. Look up classes via `regime_class_key`. A missing reading remains in unfiltered counts. `interesting` is decided from prior completed one-year lengths alone.

### Check the reported numbers without a provider cache

From `research/c23` the following checks need only Python's standard library. The first recomputes both margins' results from the dated arms, including the month concentration and uncertainty, and the 18 p values, q values and grades from the published draws. The next two also require local git history through the [original delivery at 4778297](https://github.com/mayank201181/Claudemacrotrades/tree/4778297ddc7a40207b5a729ccc56be8eac90caad/research/c23).

```sh
python3 -B -S code/audit/check_primary.py
python3 -B -S code/audit/check_primary.py --before
python3 -B -S code/audit/check_original.py
```

The second command recovers the earlier test statistics and compares the actual shift sequences. The third compares market and class groups, historical case dates, regime views and adjusted metal outcomes to the earlier files. See the [check record](implementation.md) for counts.

### Reproduction

Use a disposable checkout of this branch, CPython 3.12 and an external work directory. The complete rebuild writes the research tables in place. It needs the exact Technicals catalogue object as well as the repository code and supplied [basket](../c23_inputs/README.md). It does not need a database, secret or live dashboard.

```sh
# From the repository root
git fetch --depth=1 origin 42aca5a51022c8baa44376c2bfb3ae48fcd24445
cd research/c23
export C23_WORK="$(mktemp -d)"
python3.12 -m venv "$C23_WORK/venv"
export PYTHON="$C23_WORK/venv/bin/python"
export MPLCONFIGDIR="$C23_WORK/matplotlib"
"$PYTHON" -m pip install -r code/requirements.txt
./code/rebuild.sh --inputs
./code/audit/run.sh
```

- `--inputs` processes the dated public responses. The work cache uses `source/`, `cftc/` and `regime_inputs/` for inputs, `bars/` and `atr/` for derived market histories and `study/` and `study_one/` for intermediate arrays. Reserve at least 7 GB of free space plus the environment. No provider tape is committed. Supplying the same archived inputs permits an exact replay. With an empty directory the job requests public data. Yahoo hourly windows roll, dated contracts expire and official files can be revised. Changed data can fail the original-date assertions. Do not replace a missing quote with a made-up session or overwrite a reference digest.
- `--tapes` starts from a matching external `bars/` cache and committed receipts. It still needs the positioning, regime and source comparison inputs. Both modes use the saved [CFTC timing record](cftc_clock.csv). The historical HTTP headers are fixed for this edition. The optional variable `PLOT_PYTHON` selects a separate chart interpreter. `code/correction.py --capture` is only for regenerating the earlier reference extracts from commit 4778297 and is never needed in a normal run.
- [Independent replay](code/audit/run.sh) starts from the completed build and original responses. It checks the silver example, all metal changes and scales, Brent flags, individual card histories and indicators, seasonal conditions, analogs, positions and regime cutoffs without importing the study modules. The core tests alone run without any market files or installed packages using `python3 -B -S -m unittest discover -s code -p 'test_stay.py'`.
