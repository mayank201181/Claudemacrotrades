# C44 · What moved energy curves

Start with the [five-line verdict](verdict.md), [current spread states](energy_state.json) and [completion and blind checks](completeness.md). The [specification](frozen.md) and original scoring code were committed in [bf1be49](https://github.com/mayank201181/Claudemacrotrades/commit/bf1be493d1e5897844b2a06d5e9e4426683eda19). [b4571a8](https://github.com/mayank201181/Claudemacrotrades/commit/b4571a809ab1fb03acdeea2bdc0386a3d38a5929) corrects exact decimal ties found in the blind check. The [prior survey](prior_research.csv) records the earlier evidence and compares it with this run.

## Read the evidence

| Question | Where to look |
|---|---|
| Did it move on the news, or afterward? | [Tests](tests.csv), then filter [cases](cases.csv.gz) by the integer ID. A date appears at most once per test. |
| What is today's state? | [26 spreads](energy_state.json) with mark times, delivery pairs, seasonal ranks and both horizons. [Daily context](today.json) gives market z, physical facts and positioning with separate clocks. |
| Were stocks already tight? | [Binned response](kink.csv), [physical history and vintages](facts.csv.gz), [coverage by era](coverage.csv), [COT clock](position_clock.csv). |
| What held after a disruption? | [Event eligibility](news.csv), [same-date retention](paired_shocks.csv), [path by date](shock_paths.csv). |
| How much came back after a forecast turn? | [Summary](giveback.csv) and [paths](weather_paths.csv). |
| Which leg changed? | [Leg means](legs.csv.gz) and individual effects in the case file. |
| When did the macro response turn? | [Prior-state crossings](regime_dates.csv), [rolling 20-event medians](rolling_regime.csv) with flip flags. |
| What happened in January? | [Every year](january.csv), including missing windows, the scheduled roll days, December information, subsequent Gulf Coast changes and prior gas weather where available. |
| How much could be chance? | [All thin cases](thin.csv), [2,000 common shifts](shifts.csv) and [class omissions](class_cut.csv). See each test's q and year deletions. |
| What did the second calculation find? | [Raw-data replica](independent.py), [all 66 triggers](independent_dates.csv), [comparison code](reconcile.py) and [before and after fields](numerical_audit.csv.gz). |
| Can the input clocks and omissions be traced? | [Market ledger](markets.csv), [switch dates](roll_days.csv), [FX date tests](fx_check.csv), [source overlaps](market_checks.csv), [delivery checks](contract_checks.csv), [normal-day counts](normal_counts.csv), [daily standardized changes](market_z.csv.gz) and [download receipts](receipts.csv.gz). |

### Fields that affect interpretation

- In [energy_state.json](energy_state.json), the top-level grade for each spread is the 20-session grade when a current mark and seasonal band are available. Otherwise it is C for description only. Each horizon retains its own historical grade at the printed mark date. For example, TTF M1−M12 has no current quote and its 28 May 2026 comparison was D. The two grades answer different questions.
- `target` follows the quoted direction. `WTI_1_6` means WTI front minus sixth month. `RB_WTI` and `HO_WTI` are dollars per barrel. `NG` is Henry Hub, `TTF` the Dutch price and `ICE` the separate Endex check. `JF` and `MA` denote fixed winter contracts. `US2` is a yield. `BE5` and `BE10` are nominal less real Treasury par yields.
- `date` is the anchor in the response market. `obs` records the source observation when it differs. `fact` gives the signal's information date where applicable. `entry` and `exit` identify the price or physical interval. `known` dates the completed outcome. `event/0` covers the publication or the same day's co-move. `event/5` starts at that close. `next/5` starts at the next close. `calendar/10` includes the first scheduled session. The hourly bar has both endpoints on the same day.
- `anchors` counts eligible triggers before testing paths. `n` counts complete unique dates. `normal_n` counts all comparable windows. `ordinary_n` counts the narrower donor set before bucket matching. `matched_n` counts anchors with at least five donors each. `pre_` ends in 2018 and `post_` begins in 2019. The two samples use the same rules.
- `z` is the trigger z where defined. A calendar or news row can report the contemporaneous market z as context. `day_z` is the market response z on that date. `response_z` divides the window change by one prior daily scale, without annualizing. `condition` and `prior` give ranks or earlier swings. Ranks in the case ledger run from zero to one.
- `y`, `median`, `normal` and `matched` are gross in the quoted direction. `side` is the prespecified sign. `oriented` uses that sign. `rt` is a base round trip, `cost` includes switches, and `net` pays the event cost. `edge` and `matched_edge` are medians of paired differences. Subtracting two reported medians need not recover them. `hit_pct` and `base_pct` use 0–100. `base_rate` in the standalone JSON uses 0–1.
- `p` is the two-sided rotation result, `q` the full-grid adjustment and `p_max` a more conservative maximum-statistic comparison. `fdr` also checks direction. `split` and `beat_match` use cost. `drop_best` and `drop_crises` recompute excess. An omitted-class q is blank if the row used that class. `pre_` and `post_` in the leg and kink summaries identify earlier and later periods. Thin rows can recur for different sample labels. A blank countable result means no complete path. Raw price histories are excluded from the checkout.

## Reproduce

Use Linux, Python 3.12, Git, Poppler's `pdftotext` and an external directory. The pinned objects supply readers, event calendars, references and permitted inputs. Open draft branches can move. These object IDs fix what was read. From the repository root run the following in a dedicated environment.

```sh
git fetch --no-tags origin \
  5ebdd803ee0c5f39d6aea6764f5180e471320acc \
  b4c4555ac7683de6496729f564091696234231bc \
  85e0eaee1f104a1478f2aaca121d048fb825d427 \
  bbdcb0a69eeeb47621f85adeb3a6f2a21cda634c \
  65ad3d107d51e7077e38ecf4d6c87c9c2107ebb2 \
  b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba \
  7347b50e9ea982b251341c058608c93cbc1b2d0a
python -m pip install -r research/c44/requirements.txt
python -m pytest -q research/c44 -p no:cacheprovider
python -m research.c44.audit research/c44
WORK=$(mktemp -d)
python -m research.c44.run --work "$WORK/raw" --out "$WORK/results" --fetch
python -m research.c44.audit "$WORK/results"
python -m research.c44.charts "$WORK/results"
python research/c44/independent.py "$WORK/raw/energy/raw" > "$WORK/blind.json"
python -m research.c44.reconcile "$WORK/results" "$WORK/blind.json"
```

For the original verified cache, omit `--fetch` and point `--work` at that cache. The published tables support the audit and chart commands without vendor access. The run produces the numerical ledgers and state JSONs. The verdict, completion log, literature comparisons and standalone headline are editorial summaries. A later fresh collection cannot guarantee the original snapshot. Expired Yahoo contracts can disappear, hourly windows move and archives can revise history. Check URLs and content hashes before comparing.

To recreate the numerical audit, replay the frozen version in a separate checkout with the same inputs. A blank pair of before/after fields denotes no change or no available number. The audit compares selected scoring fields for all 6,065 rows and includes only affected IDs. It checks that the hypotheses, targets, directions, horizons and charge schedules agree.

```sh
git worktree add --detach "$WORK/freeze" bf1be493d1e5897844b2a06d5e9e4426683eda19
(cd "$WORK/freeze" && python -m research.c44.run --work "$WORK/raw" --out "$WORK/initial")
python -m research.c44.reconcile "$WORK/results" "$WORK/blind.json" --before "$WORK/initial"
```

[Contract and position notes](energy_sources.md) · [US issues](physical_sources.md) · [Gas, weather and freight](external_sources.md) · [Other markets](markets/market_sources.md)
