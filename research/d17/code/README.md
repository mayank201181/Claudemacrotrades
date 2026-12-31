# D17 reproduction

The market cutoff is **30 December 2026** by local session. See [input conventions](../notes/common.md), [scan clocks](../notes/scan_inputs.md) and the [coverage ledger](../completeness.md). The report links to tables and the topic notes describe keys, units and case exclusions. Calendar labels in the file names refer to the 31 December study date. Blank outcomes include future dates and broken price paths. Never coerce them to zero.

## Verify the saved result

From `research/d17` in a full checkout of the research branch, use Python 3.12 with the [listed packages](requirements.txt). Set local paths so caches stay in the study directory. The first two checks below work on the committed ledgers and git objects alone.

```bash
mkdir -p .cache/mpl
export MPLCONFIGDIR="$PWD/.cache/mpl" TMPDIR="$PWD/.cache"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$PWD/code:$PWD/.cache/deps"
python code/verify_delivery.py
python code/verify_later.py
```

[Package verification](verify_delivery.py) checks the starting brief digest, first commit and unchanged rules, branch, paths, report links, schema, chart integrity and every row width. [Later topics](verify_later.py) recomputes the exclusive D16 denominator and exact count tails, VIX event summaries, currency identities, year-end compounding, metal and January hit counts. Its `--raw` option also reprices volatility and January windows. [Priority checks](verify_priority.py) independently reconstruct all S&P breakout dates, probability tails, trading-rule counts, margin publication dates and returns. The latter two raw checks need the common prices.

## Input provenance

- Main at registration was `817e782ee83be9af9166a3d0dcbe7ce2e2ea2fea`. The [protocol](../rules_frozen.md) was committed alone at `130efe1`. The first results commit, `a97d4a0`, covers 1–3. Subsequent sensitivity, execution, history and data-quality checks are identified separately in the evidence.
- D16 reproduction reads git objects from `173b257d30600dd44e8abeda7598ecd012220f6b`. FINRA and the payroll schedule read `55fe61521967e75be12c27cf8aa4107548578d0a` from codex-inputs. The scripts use `git show` without switching branches. The vintage H.6 and Federal Reserve bulletin extraction also uses Poppler’s `pdftotext`.
- [Core URLs and digests](../cases/common_sources.csv), [market spans](../cases/common_coverage.csv) and the topic-specific source ledgers identify the public inputs. The raw cache is excluded. HTTP data can be revised. A rolling intraday API can lose older observations, and a missing response or a changed digest can prevent an exact fresh rebuild. Compare receipts before interpreting a difference. The committed case, trigger and path files preserve the study snapshot.
- Source-refresh steps use direct public downloads and pinned repository objects. Use the permitted hosts only. Topic 8 includes a large instrument panel with failed and incomplete downloads recorded individually. Missing or unsupported marks stay absent. Use an isolated copy for a fresh rebuild to preserve the original receipts.

## Build order

Each invocation is a separate Python process. The topic-level verifiers are independent of the report assembly. A refresh will overwrite derived CSVs, charts and generated evidence pages. The short editorial sections, coverage explanations and JSON topic fragments were reviewed against this specific run.

```bash
set -e
for step in audit_inputs window_clock scan_inputs scan_extended positioning dow_history
do
    python "code/$step.py"
done

for step in t01_study t01_verify t01_chart t01_evidence q1_barriers q1_monitoring verify_monitoring
do
    python "code/$step.py"
done
for step in t02_hour t02_minute t02_earlier_hour t02_run t02_chart t02_report t02_verify
do
    python "code/$step.py"
done
for step in t03_inputs credit_overlap credit_rejection t03_study credit_clocks t03_chart t03_verify
do
    python "code/$step.py"
done
python code/verify_priority.py

for step in t04_study t04_diagnostics t04_supply t04_chart t04_verify
do
    python "code/$step.py"
done
python code/t05_study.py
python code/t05_chart.py
python code/t05_verify.py --raw

python code/t06_study.py
T06_EXTENDED=1 python code/t06_study.py
python code/t06_calendar.py
T06_EXTENDED=1 python code/t06_calendar.py
python code/t06_records.py
python code/t06_thin.py
python code/t06_chart.py
python code/t06_verify.py

for step in t07_study t07_aud t07_chart t07_verify
do
    python "code/$step.py"
done
python code/pmi_turn.py
python code/t08_study.py
python code/t08_chart.py
python code/t08_verify.py --raw

python code/verify_later.py --raw
python code/pmi_release.py --verify
python code/verify_receipts.py
python code/assemble.py --topics 8 --standardize
python code/verify_delivery.py --topics 8
```

The [31 December PMI check](../notes/pmi.md) is a separately timed observation. Run `python code/pmi_release.py --verify` to check the pinned public snapshots. It never changes a historical case, the late-December metals classification or the 30 December price cutoff.

[Receipt verification](verify_receipts.py) hashes cached source bytes and the staged FINRA object. It requires a populated cache and reads no network. It checks the URL host and retrieval time separately. The [audit](../cases/receipt_checks.csv) records accepted and excluded rows per ledger. Rows can duplicate an input shared between topics. Counts cover the named receipt ledgers only. Other documented failures and additional context appear in the topic notes. The `--write` option regenerates that audit after an intentional change of snapshot.

The release script keeps preview rows separate from post-09:30 SGT evidence. For the latter it checks the latest published archives, records a revision-specific URL and retains the calendar or news source time. The repository snapshots are pinned in [the check ledger](../cases/pmi_release_sources.csv). The historical PMI table deliberately keeps its pre-release December cell blank. The [month-end exercise](pmi_turn.py) reads only the historical tape.
