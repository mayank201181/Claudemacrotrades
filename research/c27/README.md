# C27 | Year-end FX and BoJ purchase schedules

**[Read the five findings](verdict.md)** · [Coverage and omissions](completeness.md) · [Research records](codex_research.json)

This is a dated research snapshot for 26 December 2026. The latest completed state and MOF marks are from 24 December. The latest BoJ schedule was released on 25 December. Nothing after the research cutoff enters the study.

| Question | Interpretation | Main data |
|---|---|---|
| Does EURAUD fall over the turn? | [FX evidence](fx.md), [priors](prior.md) | [All observations](tables/fx_turns.csv), [fresh grade](tables/fx_grade.csv), [search penalty](tables/fx_placebo.csv) |
| What changes at this Christmas? | [State and positioning](state.md) | [Snapshot](tables/state_snapshot.csv), [neighbours](tables/state_nearest.csv), [state cells](tables/state_cells.csv) |
| How did JGBs react? | [Event study](jgb.md), [dated sources](jp_sources.md) | [Releases](inputs/jp_events.csv), [individual windows](tables/jgb_windows.csv), [groups](tables/jgb_stats.csv) |

## Two reading tables

- [EURAUD by December year](tables/euraud_years.csv) puts the dates, both halves, leg contributions, equity and joint residuals, path, net result at a 5 bp cost assumption and 2026 state rank on one line per turn. The joint history uses the extended controls in 1991–2004 and Yahoo in 2005–25. Earlier blanks mean insufficient Shanghai history.
- [Japanese notices with D0 and D1](tables/jgb_notices.csv) starts with four comparison medians. Filter `row_type` to `observation` for the 103 dated records. Another 32 rows identify missing schedule periods. Filter `kind` to `schedule` and `change` to `cut` to isolate the 15 schedule cuts, including the censored one. Use `timing` for the cash classification. The reported clock can be a press time, as identified by `clock_type`. The cash count on a median row only applies to yields and the slope. See [individual counts](tables/jgb_stats.csv) for other markets.
- [The join script](code/reading_tables.py) copies values from the locked outputs. No rows from the two tables are used for inference.

## What was fixed when

The supplied task SHA-256 matches the file fetched from main at `c662d83d9041e178af0f8ae5adc6648f755cfc6a`. The [frozen rules and manifests](frozen.md) and [dated change log](changes.md) distinguish the original test from repairs, supplementary checks and reporting code. Read the log before interpreting the grade.

| Commit | Evidence recorded before the associated calculations |
|---|---|
| `c261fb5` | Five priors, rules, source panels, analytical code and synthetic tests. |
| `02d1e8f` | Quarantine of the failed RBA series after first inspection, locked BIS replacement and UK check, Osaka futures extension. |
| `4075f7a` | CFTC 2025 release-calendar sensitivity. |
| `99f8f86` | Extended 1984–2005 metals and 1990–2005 Shanghai panels, early relative tests. |
| `28c5598` | Exploratory search on risk-adjusted residuals. |
| `9ff55b8` | Japanese source ledger, clock classification and analysis code before any Japan reactions. |

## Reproduce

Run from `research/c27/` with Python 3.12.14. The tested library versions are recorded in [requirements.txt](requirements.txt). The core analysis uses NumPy, pandas, SciPy and Matplotlib. Only workbook and Parquet acquisition need xlrd and pyarrow. No SQL or credentials are used.

```bash
python -B code/replay.py
```

The default run is offline. It regenerates the core estimates, Japanese ledger, both figures and state tables, then runs the synthetic and independent read-back checks. All writes stay inside this folder. It uses fixed seeds and one numerical thread. The script compares file hashes before and after. Add `--strict` to fail on any byte change in inputs, tables or figures, including differences in rendering libraries. Use `--check-only` to verify existing outputs. Run `python -B code/replay.py --supplements --strict` to include the UK and SGX rebuilds when their pinned public files are accessible. The source scripts reject changed vintages where hashes are locked. Historical files can be revised.

- [FX read-back](code/fx_verify.py) independently checks annual dates, the cross identity, halves, month ends, perturbations, direct ranges, costs, factor dates, signs, arithmetic, false discoveries and grade.
- [State read-back](code/state_check.py) remeasures states, ranks and counts from the historical inputs. [Japan read-back](code/jgb_verify.py) checks the ledger, all windows and comparators, currencies, expiry restrictions and the mini appendix. With local SGX source files it also verifies their hashes and daily changes.
- [Release checks](code/verify.py) validate the task when present, all currently effective locked files, historical Git versions when present, local Markdown links, the JSON schema, CSV structures, chart dimensions and principal claims. The top-level script prints the number of historical versions found. A shallow checkout can lack the original commits.

### What is retained offline

The RBA quality and UK spot checks retain derived diagnostics. The SGX supplement retains dates, contract IDs, coverage flags and changes in points. The underlying vendor files for those supplements are outside the repository. The default run checks the saved tables without reconstructing the underlying supplements. The primary BIS and New York FX panels, risk controls, state inputs, MOF yields, dated standard futures and complete transcribed Japan ledger are in [inputs](inputs/).

The pinned [C18 observation file](https://github.com/mayank201181/Claudemacrotrades/blob/5ebdd803ee0c5f39d6aea6764f5180e471320acc/research/c18/tables/turns.csv) has SHA-256 `4f41c4caf672663bb1a438a13901f68952653e0aae678f97668b378448bab40e`. [The signed subset](inputs/fx_c18_legs.csv) contains 84 dated values. [The offline check](code/fx_c18.py) reconstructs both halves and verifies the annual composition. With the C18 Git object, [the original audit](code/fx_audit.py) also rebuilds the direct source comparison and clock pivot. Without that object, those two tables are retained. The historical MOF data come from [the public input file](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/jp/mof_jgb_yields.csv).

## Source provenance and optional rebuilds

Each acquisition script is independent of the scoring command. The public raw download cache is local and ignored. The C18 and `codex-inputs` Git objects are needed only for original-source reconstruction. Original downloads can require public network access. Public dataset mirrors carry source and vendor limitations. Use the dated panels for exact vintage comparisons.

| Inputs and receipts | Acquisition and checks |
|---|---|
| [FX, broker, H.10, Yahoo, RBA, policy rates](inputs/fx_receipts.csv) | `fx_acquire.py` then `fx_inputs.py`. [24 December NY bars](inputs/fx_latest.csv) show the last quote used for each leg. |
| [BIS conversion notes and UK spot](inputs/fx_quality_sources.csv) | `fx_quality.py` rebuilds BIS, [RBA diagnostics](tables/fx_rba_quality.csv) and the failed test. Pass `--score-uk` for the UK sensitivity. |
| [Legacy return indices and dated contract receipts](inputs/fx_legacy_sources.csv) | `fx_legacy_inputs.py` reconstructs the earlier controls. [Overlaps](inputs/fx_legacy_checks.csv) measure data differences. |
| [State, Treasury, Yahoo and CFTC](inputs/state_sources.csv) | `state_fetch.py` sources the historical panel and weekend-cut data. [2025 official calendar revision](tables/state_2025.csv) remains separate. |
| [MOF and original OSE series](inputs/jgb_sources.csv), [extension](inputs/jgb_extension_audit.csv) | `jgb_data.py` and `jgb_extension.py`. [Report receipts](inputs/jgb_report_receipts.csv) document the rejected later vintage. |
| [SGX expiries](inputs/jgb_sgx_sources.csv) | `jgb_sgx.py --score` after computing the main windows. This is a separate price series. |
| [Japanese releases and press locators](inputs/jp_documents.csv) | `jp_sources.py --verify` fetches and verifies text locators, with `pdftotext` for PDFs. `jp_sources_clocks.py` rebuilds the clock audit. Notice classification is a documented manual transcription. |

## Units and sample conventions

- FX dates are the dates of the chosen closes. Annual observations use the December year. USD legs are USD per unit of foreign currency. The study uses percentage net changes and additive log contributions in bp. A positive carry proxy accrues to the lower-EURAUD hypothesis. Cost scenarios are round trips in bp.
- The spent set is the 2005–25 discovery period. The earlier historical check covers 1985–2004. Reported clocks identify different observations of the same years. Unavailable inputs are blank. Never append the quarantined output to the main sample.
- Japanese schedule amounts are monthly rates in trillion yen in `jp_events` and billion yen in `jp_maturities`. MOF yields are percentages, their changes are bp, slope is 30y less 10y, futures are price points and USDJPY is percent. D0 and D1 are adjacent daily changes. D01 is their end-to-end move. No window extends to a second session after the publication date.
- The [group table](tables/jgb_stats.csv) distinguishes eligible windows from available outcomes by asset. Use `cut_schedule` for plan announcements, `cut_operation` for individual offers and `near_200bn` for the three comparable steps. Use `qe_no_cut` for the primary ordinary group. All groups overlap unless specifically partitioned. The Japan grade is a descriptive label. Only EURAUD has a two-gate grading rule.
