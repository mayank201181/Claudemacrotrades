# D13b confirmation · 27 December 2026

**Three ideas selected from ten D13 topics, with many splits in each.** None passes the 10% joint false-discovery check. The evidence does not support treating the scan hit rates as forecasts.

[Read the three verdicts](verdicts.md) · [Coverage by test](completeness.md) · [Decision inputs](decisions.csv) · [Three-item JSON](codex_research.json) · [Frozen protocol](protocol.md)

| Study | Decision | Primary observations | Audit trail |
|---|---|---|---|
| Brent gaps | C | [Reports](oil/attacks.csv), [gaps and controls](oil/eligible_gaps.csv), [paths](oil/paths.csv), [Christmas news](oil/christmas_reports.csv) | [Design](oil/design.md), [named WTI tape](wti.md), [original search replay](oil/search_replay.md) |
| TTF cut-offs | D | [One row per cut-off](gas/all_cutoffs.csv), [instrument ledger](gas/ledger.csv), [daily paths](gas/paths.csv) | [Definitions](gas/protocol.md), [sources and table guide](gas/README.md), [policy dates](cutoff_evidence.csv) |
| Equity ranks | C | [Annual observations](equity/events.csv), [members](equity/members.csv), [paths](equity/paths.csv), [provisional ranks](equity/current.csv) | [Definitions](equity/methods.md), [calendar checks](equity/calendar_audit.csv), [published factors and other replications](equity/replications.csv) |

## What was fixed and when

The [task file](../../astra_tasks/D13b_confirm_2026-12-27.md) was read after fetching main and checking its SHA-256 against `7622176c2b69beac6b9be599091dfcd01d18604f861566352dfc526ccd5f1de1`. The initial main commit was `0511aba77c8b586d441ba32192dfd1cc7cb0e46f`. All source data for this study are public. D13's published counts were known at the start.

- `ddb09f3` fixed the rules, linked dates, direction tests and grading. `5aea244` implemented Benjamini–Hochberg. `204e6fe` fixed the named WTI test. `06996dc` committed the three analyses before their outcomes.
- `879f1f1` recorded item 1 first. The TTF input reader then needed a date-format fix for Gassco timestamps with and without fractional seconds, committed as `8e27195` before rerunning.
- Later checks were committed before their own execution and kept separate from the original grade. These include the second named WTI archive, all 2,425 original oil search rows, direct ICE gas histories, dated nickel prices, calendar-implied contract bridges and reconstructed equity sessions. The [weekday archive check](oil/wire_design.md) uses report keys and code fixed in `7afa5e7`. The [May heating-oil tape](oil/heating_tape.md) uses the endpoint and eligibility rules in `c96da53`. The [distinct controls](oil/distinct_matches.csv) follow the assignment in `274a655`. Commit `2e074d5` fixes the [equity balance check](equity/control_balance.csv) before measuring the weighted outcomes.
- The original search inputs are [D13 at 5205a4d](https://github.com/mayank201181/Claudemacrotrades/tree/5205a4d9ca2bd47aacc48511af12c3b03ad902cf/research/d13) and [C33 at b10de2c](https://github.com/mayank201181/Claudemacrotrades/tree/b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba/research/c33). The scripts read those objects with `git show`. No source branch needs to be checked out or written.

## Check the saved results offline

From the repository root, Python 3.12 alone can check the task hash, arithmetic, exact tails, joint grades, event and control counts, range multiples, contractual price threshold, storage and seasonal arithmetic, DXY switch, chart count and all relative links. The checks also compare the four assembled outputs with the reviewed source files. No download or package installation is needed for this step.

```sh
python -B research/d13b/verify.py
```

## Reproduce the calculations

Use a Python 3.12 environment with [these dependencies](requirements.txt). The historical D13 and C33 Git objects must be present locally. Missing objects can be fetched from origin with the first command. For an existing environment with a separate calendar interpreter, set `CALENDAR_PYTHON` to that executable. A full replay uses public internet access and local, ignored caches. The WTI audit downloads three identified Git LFS objects and checks their SHA-256 values. The historical weekday supplement downloads a 466 MB news archive, checks its hash and reads it as inert bytes.

```sh
git fetch --no-tags origin 5205a4d9ca2bd47aacc48511af12c3b03ad902cf b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba
cd research/d13b
python -m pip install -r requirements.txt
python -B named_wti.py
python -B wti_crosscheck.py
python -B oil/inputs.py
python -B oil/oil.py
python -B oil/price_checks.py
python -B oil/replay_inputs.py
python -B oil/search_replay.py
python -B oil/wire_history.py
python -B oil/heating_tape.py
python -B oil/distinct_matches.py
python -B oil/verify.py
python -B gas/inputs.py
python -B gas/run.py
python -B gas/ranges.py
python -B gas/nickel.py
python -B gas/direct_gas.py
python -B gas/audit.py
python -B gas/expiry.py
python -B gas/fixed_nbp.py
python -B gas/verify.py
python -B equity/study.py
python -B equity/range_support.py
python -B equity/calendar_recheck.py
python -B equity/early_calendar.py
python -B equity/control_balance.py
python -B equity/verify.py
python -B assemble.py
python -B verify.py
```

## How to interpret a replay

- `assemble.py --scores` reads the three numerical summaries, adjusts their unrounded search probabilities and applies the frozen grades. Without that flag it also joins each topic's reviewed `summary.md`, `report.md`, `checks.md` and `item.json`. The front page, checklist and digest must agree with the numerical grades. In the JSON, `n` counts the grouped qualifying cases in the original rule each time. `as_of` is the latest market date in that item. News includes later timestamped reports.
- Event coding, the [peace additions](oil/peace_additions.csv), Christmas chronology, legal text and study summaries are reviewed source material. Their provenance is in the ledgers, [news source receipts](oil/report_sources.csv) and linked public documents. These judgments are not regenerated from raw headlines.
- [Oil](oil/sources.csv), [WTI](wti_sources.csv), [full oil replay](oil/search_sources.csv), [gas](gas/sources.csv) and [equity](equity/sources.csv) have separate receipts. The source code or the local table guide identifies supplemental inputs. Raw vendor files and archives stay out of Git. Revisions to histories, rolling intraday retention limits and unavailable expired symbols can affect a later cold download. Check receipt hashes before interpreting a difference. The Markdown tables and summaries need a fresh review if inputs change.
- The [27 December archive check](source_check.csv) compares the newest accessible version of each of five news archives and one storage file against the original receipt hashes. Price dates and news timestamps differ. Christmas Friday had no Brent settlement. A Thursday-to-Sunday change is outside the frozen test. The 1 January LNG restriction is an import deadline. The current equity ranks and the DXY threshold remain conditional until the remaining December closes.
