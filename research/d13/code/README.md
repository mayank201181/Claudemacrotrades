# D13 reproduction notes

[Read the scan](../stands_out.md) · [Scope and omissions](../completeness.md) · [Rules for later work](../confirm_candidates.md)

## Offline check

Run from `research/d13` in the repository. The existing tables and charts are sufficient for these checks. The verifier reads the original brief from the pinned Git object when the repository is available.

```bash
export PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$PWD/.cache/mpl"
python code/verify.py
python code/t04_verify.py
python code/t08_verify.py
```

The first script checks the brief digest, internal links, Markdown and CSV structure, all ten chart files and digest entries, split denominators, thin labels, return calculations, calendar splits, PMI standardisation and MYR decomposition identities. It recomputes the quoted comparisons from the exports. None of these checks establish causality, the completeness of a news search or first-wire timing.

## Evidence

- The task comes from `9c165acd67e6403f3b6f64e9d5028fac84828e91`. The source tree also needs three public-input or research objects for a full rebuild. The [C12 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/tff_calendar.csv) controls availability of published TFF positions. The [C33 roll calendar](https://github.com/mayank201181/Claudemacrotrades/blob/b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba/research/c33/roll_days.csv) flags front futures transitions. The non-US release calendar is read from `codex-inputs` at `7347b50e9ea982b251341c058608c93cbc1b2d0a`. The scripts read these objects with `git show`.
- [Market checks](../data/market_dates.csv) give the first and last usable dates and the four 22–25 December marks. The common [download register](../data/source_receipts.csv) records access times, addresses, sizes and hashes for the shared cache, including alternative series checked during collection. It is a receipt register. Use each topic’s linked sources to identify the series actually used. Some separately acquired archives have their own hashes and dates.
- The [oil ledger](../data/oil_events.csv), [capacity reports](../data/t02_sources.csv), [additional capacity reports](../data/t02_wire_sources.csv) and [official support reports](../data/t03_sources.csv) are hand-reviewed inputs. The study scripts require them. Chinese source checkers verify the saved date and text anchors. The source notes and review decisions are retained as inputs. Public headline archives do not establish exchange publication times. No underlying news archive or bulk price database is redistributed.
- [Outcome windows](daily.py) use scheduled rows, retain blanks and require every intervening price. Clock, holiday, roll and delayed-market rules differ by venue. Each topic documents its controls. A missing source record without a calendar can be indistinguishable from a closure. A later provider revision can change a rebuild.
- [Pre-event states](states.py) adapt C12 to the available pre-close marks. The common panel uses 5 and 21 sessions, the 50- and 200-close means, 5- and 21-session US 2y changes in bp and 20-log-return realised volatility relative to its previous 252-observation median. Yield and spread adaptations are local to their studies. TFF is futures-only leveraged-fund net, change and three-year percentile on the publication clock. An unavailable series stays unknown. Nearest cases use standardised distances with equal weight by available block. The common implementation requires three blocks and assigns one squared-distance unit for a missing historical component.
- [Year-turn run-ups](../data/pre_event_turns.csv) identify the original CSV by file name, one-based data row excluding header and field. Two lines meet at the final December close. Alternative clocks have their own rows. The oil–yield, ranking, survey, gas and budget studies also use their own formation or turn files. Price legs compound and bp legs add. A complete setup can have an incomplete outcome.
- In [split tables](event_stats.py), `above` counts values strictly above the named threshold. A value of one for a retention or fade flag already encodes its inclusive half-gap criterion. The `base_` fields use the stated comparable universe. `ordinary_` in the PMI tables uses the ordinary-surprise subset. The one-sided binomial references for small groups treat the displayed base as fixed and the dates as independent. Clustering, alternative timing and selection make those strong assumptions. In the ranking files the small-cell chance uses the same season without the filter, and dates identify formation months. In the forecast grades it uses the same pair and direction replayed through eligible December turns. Forecast state splits compare with the corresponding unfiltered group.

## Rebuild from reviewed inputs

The run used Python 3.12 with pandas, NumPy, SciPy, Matplotlib, Pillow, python-dateutil, pyarrow, openpyxl and xlrd. The ranking study uses exchange_calendars in the interpreter selected by `CALENDAR_PYTHON` or its configured fallback. The local `.cache/` is ignored. With an empty cache the scripts need network access to the public sources and the pinned Git objects above. Public links can expire or be blocked, especially intraday windows. Keep a failed observation missing and consult [Sources wanted](../completeness.md#sources-wanted).

The commands below rebuild numerical results and figures. The short interpretive sections, audit rows, digest fragments and source classifications include editorial judgments. Recheck them against any changed inputs before assembling. The last two scripts combine the reviewed files and check the output.

```bash
set -e
export PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$PWD/.cache/mpl"
python code/t01.py
python code/t01_quotes.py
python code/t01_report.py
python code/t02_receipts.py
python code/t03_receipts.py
python code/t02_study.py
python code/t02_expanded.py
python code/t02_tables.py
python code/t02_chart.py
python code/t03_study.py
python code/t03_display.py
python code/t04.py
python code/t04_verify.py
python code/t05_report.py
python code/t06.py
python code/t07.py
python code/t07_report.py
python code/t08.py
python code/t08_verify.py
python code/t09.py
python code/t09_tables.py
python code/t09_verify.py
python code/t10.py
python code/t10_report.py
python code/state_legs.py
python code/receipts.py
python code/assemble.py
python code/verify.py
```
