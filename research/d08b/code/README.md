# D08b · Audit and reproduction

[Verdicts](../verdicts.md) · [Full sample vs holdout](comparison.md) · [Trade clocks](../stands_out.md) · [Event statistics](scorecard.csv) · [All tests](tests.csv) · [Digest](../codex_research.json)

## What was fixed in advance

- [Task at 5d7abe6](https://github.com/mayank201181/Claudemacrotrades/blob/5d7abe6f5feb3868c26509124109bd2166378f8f/astra_tasks/D08b_confirm_2026-12-22.md) · SHA-256 `d4bd6ccf01a1da9dffcacbf9ccc0b2f2ec1415a7a120d1bd8f1e8c4ffa84cf8b`.
- The six reviews first logged 22 [prior research entries](../prior_research.csv) and the questions each left open in [bb1e1c2](https://github.com/mayank201181/Claudemacrotrades/commit/bb1e1c20518b8e860d4dcef3f056bc9679353a78).
- The [frozen rules](../rules.md) and [test plan](design.md) were committed at [7ee3a1668e652eeac7ec3bcd4e01f65bdaf26834](https://github.com/mayank201181/Claudemacrotrades/commit/7ee3a1668e652eeac7ec3bcd4e01f65bdaf26834) before loading the outcomes. The rules reproduce [D08 at 590753c](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/confirm_candidates.md) byte for byte. Their SHA-256 is `6e7bbc6235b8edea5ae2ce6a9d839f4c08f74909a7be31e03da7bca199012f6f`. The local links in that copy lead to D08b notes with the original D08 evidence linked above each note.
- D08 already used the end of the sample. The split checks stability. A genuinely new period is still needed. The 62 observations in the main ledgers measure changes in prices or required credits. The count of complete, executable packages is zero in every item.

## Evidence map

| Item · original rule | D08 code and checks | Main period and extension | What can be measured |
| --- | --- | --- | --- |
| [1 · rule 4](i1/README.md) | t05_inputs, t05, dated legs and rolls | 1990 onward, Brent from Aug 1989 and WTI from 1985 | [D’s M2](i1/paths.csv) from +1 to +20, all 20 marks. [Headline metadata](i1/headlines.csv) have incomplete early coverage. |
| [2 · rule 1](i2/README.md) | t18 ranking, joint calendars and inverse spot P&L | 2005–25 starts, [four-currency transfer](i2/prior_ex_IDR.csv) from 1998 | [Spot baskets](i2/events.csv) and a separate policy carry illustration. Check [same-month control overlap](i2/support.csv). |
| [3 · rule 2](i3/README.md) | t10, t10_inputs and C12 FX states | January exits from 2000, H.10 noon series for 1975–99 | Next-close [spot returns](i3/events.csv) and [minute checks](i3/minute_check.csv). Tom-next remains unpriced. |
| [4 · rule 3](i4/README.md) | t16 groups, CMT ingestion and offset grid | 1990 onward, H.15 back to 1962 | [Yield decline](i4/events.csv) in bp. Same-issue P&L would need benchmark quotes and financing. |
| [5 · rule 6](i5/README.md) | t09 news and spread panel, additional cash curves | 2016–25 reports, pre-2016 calendar placebo only | [Annual and quarterly spread moves](i5/events.csv). [Fixed issues](i5/funding.csv) available at noon in three years. |
| [6 · rule 5](i6/README.md) | t14 states, RV bounds and holiday clocks | 2000–25, earlier SPX and NDX | [Continuous-strike break-even](i6/timing.csv) with entry-time bounds. No realised option returns. |

## Inference

[scorecard.py](scorecard.py) independently reads the six event ledgers. Within each original series it sorts by date, allocates the first floor(0.7 × n) to fit, checks the remaining events against the holdout labels, and rejects overlapping primary windows. It recomputes all 18 sets of statistics. The overlap correction sums demeaned outcomes within connected sets of intersecting holding intervals and applies G/(G−1) to the sum of squared cluster totals. There is one cluster per observation in the six primary series. For ES the reported t is on required credit and the frequency is the fraction inside the idealised wings.

[assemble.py](assemble.py) builds one family of one-sided, shuffled-date probabilities. Each is (1 + number at least as favourable) / 1,001. The share strictly beaten is calculated out of 1,000. The matched and reselected probabilities refer to the same hypotheses. They are separate checks on the grade. Each method note gives the precise control calendar, trend, selection menu, seeds and treatment of sparse matches. The [wider Treasury search](i4/scan_menu.csv) generates an additional maximum under the null for the original rule. It supplies no additional fitted hypotheses. The supplemental holdout-only checks, including the late addition for US 10y, are in the pooled family.

The [register](tests.csv) contains 168 probabilities across 291 rows. Rows with no shuffle probability identify descriptive diagnostics or unavailable comparisons. Each item's `variants.csv` records the local details. Removing the best event, decade, prior week and trend splits serve as diagnostics. The selected series overlap one another and many controls. Interpret the 10% BH result with that dependence and the [limitations of the search replay](comparison.md) in view.

## Verification without market data

Use Python 3.12 and the [pinned dependencies](requirements.txt). Run from `research/d08b`. The published tables and notes are sufficient for these checks.

```sh
python code/verify.py
python code/i1/check.py
python code/i2/check.py
python -m unittest discover -s code/i6 -p test_es.py
```

[verify.py](verify.py) also verifies the digest schema and grades, all CSV widths, local links, charts, SHA-256 fingerprints, six event clocks, the 1,000-draw grid and all adjusted probabilities independently using SciPy and the direct BH step-up. With full PR ancestry and the D08 object, `python code/verify.py --history` also checks the base, prior literature, rule commit, original classification file and changed paths. All checks require Python assertions enabled.

## Rebuild from dated public inputs

Use a separate checkout of this draft. [rebuild.sh](rebuild.sh) writes the item outputs, charts, assembled report and digest. The Git object database must have D08 `590753c4ef3c796014085b8ae2d3c936c4069d47`, its base `ea075065a0e4f471628242a7786d8dd97de5fce5`, C12 `ba4d863e9534369c48c5da76053eee7df9c95d18` and the D08b freeze. The following commands use a cache and virtual environment outside the checkout. An existing cache for this vintage can be supplied as the argument to `rebuild.sh`.

```sh
git fetch origin 590753c4ef3c796014085b8ae2d3c936c4069d47 ba4d863e9534369c48c5da76053eee7df9c95d18
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
export PATH="$work/venv/bin:$PATH"
python -m pip install -r code/requirements.txt
bash code/rebuild.sh "$work"
python code/verify.py --history
```

- The scripts use the original Git objects and public sources listed in the item receipts. The 22 December 2026 downloads cover completed market closes through 21 December. Historical datasets can be revised, minute bars can expire, and response metadata can change. Pinned price discrepancies deliberately fail a rebuild. Only the original caches can guarantee exact recovery of transient inputs. No raw vendor panels or wire articles are committed.
- Each item emits an untracked `section.md` using links relative to the combined report. `assemble.py` publishes the corresponding evidence note and combines all six. On a clean checkout with no fragments it reads the published notes directly. `python code/assemble.py --check` is read-only. The optional `--items` argument was used for the interim pushes, which left pooled q blank.
- [context.py](context.py) rechecks eight [CFTC series](positioning.csv), four calendar snapshots, the last jointly traded January and February fed funds bars and the two volatility index marks. [Receipts](context_sources.csv) and [pricing](pricing.csv) retain their vintages and cutoffs. The [Singapore timetable](../stands_out.md) converts the local rule clocks and keeps unverified times conditional.
- Every item ends with **Sources wanted**. Missing prices and carry stay missing even when a public illustration of their likely size is available.
