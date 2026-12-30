# D16 • reproducing the 30 December scan

The [brief](../../../astra_tasks/D16_daily_2026-12-30.md) was verified from fetched main at `9db1f4c47caffe9928053b5cda4a5f7975409471` using SHA-256 `aa3ee5268b680becc91008f80bca25c5eab89ec0cc0e6ef2d7187a5d618b3bdd`. Public marks stop at 29 December 2026 in their respective markets. The forward window is 30 December 2026 through 29 January 2027 inclusive. The separately requested 30 December Spanish release check has no post-cutoff prices.

Use Python 3.12 with the [dependencies](requirements.txt) and Poppler’s `pdftotext` on the executable path for the official bond and payments documents. From the repository root, read the pinned public prior studies and run the common inputs first. No branch switch or database access is needed. Paths below write within this study. Historical raw responses stay in the ignored cache. Dated source receipts and derived observations are in the study. Live vendor revisions, expired intraday URLs and archive removals can prevent a byte-for-byte raw refresh. Run the offline checks directly on the committed tables.

```sh
git fetch --no-tags origin codex-inputs astra/c12-preevent astra/c21-jobs-lean-20261226 astra/c24-big-day-odds-20261226 astra/c45-europe-asia-leans-20261227 astra/c58-first-tier-20261228 astra/d15-daily-20261229 astra/d12-daily-20261226 astra/d13-daily-20261227 astra/c27-euraud-jgb-20261226 astra/d05-weekahead-20261219 astra/d08-daily-20261222
cd research/d16
mkdir -p .cache parts
export MPLCONFIGDIR="$PWD/.cache/mpl" OPENBLAS_NUM_THREADS=1
python code/common.py
```

## Clocks and state

- [Common receipts](../common_sources.csv) include UTC retrieval times and content checksums. Treasury par rates from 1990 and earlier Federal Reserve H.15 were compared over more than 8,000 joint observations. The common US two- and ten-year histories end on 29 December. On 22–29 December the five open days have prices. The 25th and weekend were closed. The dated publications may differ from executable closes.
- [C12 definitions](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/definitions.md) and [D15 implementation](https://github.com/mayank201181/Claudemacrotrades/blob/6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac/research/d15/code/common.py) underpin [common.py](common.py). Use 5- and 21-session moves, distances from trailing 50- and 200-session arithmetic means, 20-session log-return volatility relative to the preceding 252 such volatilities, and five- and 21-observation changes in the two-year yield. Use differences for yields, in bp. Zero belongs to the nonpositive side unless stated. An unknown scheduled close invalidates any dependent window. Year-end legs meet at the 31 December close or the final scheduled close on or before that date if shut. A provisional 29 December setup can change before its event.
- [CFTC publication gates](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/code/tff_calendar.csv) through 14 December, then [16 December](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf121626.htm) published on the 18th and [21 December](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf122126.htm) on the 23rd. TFF futures-only leveraged funds, long less short, native contract direction, last report released by the applicable close. A long yen contract has the opposite sign to USDJPY. Rank is a midrank in the previous three calendar years including current, 52 reports minimum. The historical backfill enters the rank only from 3 December 2010. Publication delays can leave a known position old. Early venues conservatively lag US data. The C12 release calendar can approximate non-FX timing.
- Standard proximity uses five blocks of available run-up, trend, rates, positioning and volatility data. For each target field scale differences by historical sample SD. Ignore absent target fields and constants, assign a unit squared penalty to missing candidate fields, average within and then across blocks, and take the square root. Require three overlapping blocks. Sort ascending, then recent date. No subsequent return enters distance. Missing releases, tied surprises, coverage and scenario eligibility are distinct.
- Common USDJPY uses OANDA opening stamps at 17:00 New York, assigned to the next local calendar date through September 2026. From October, use Yahoo’s hourly bar beginning at 16:00 New York on the close date. Overlap check requires more than 250 observations with the 95th percentile absolute proportional gap below 0.2%. Keep the weekday grid except New Year’s Day and Christmas, with blank expected dates left blank. Other FX feeds and clocks are identified by topic.
- The [item ledger](../completeness.md) records source failures, missing coverage and proxy use. Historical frequency references use the specified comparable sample and are descriptive. A one-sided independent-draw chance calculation is illustrative when the cell is thin. Event clustering, simultaneous news, selection and small samples all limit interpretation.

## Priority releases

Run the listed scripts in order with `python code/<script>.py`. Keep the separate forecast fields and timestamps. A forecast in a free calendar is a proxy unless a survey panel is documented. A missing poll is never imputed from the last release.

1. **China** • `t01_inputs`, `t01_roster`, `t01_marks`, `t01_scan`, `t01_check`, `t01_tables`, `t01_chart`, `t01_components`. [Additional orders audit](../details/t01_components.md) uses the locked event table and produces separate counts. [Roster, publication order, component coverage and source clocks](../details/t01.md). C45 at `c5eb9eb991690498ea564976d4d2f9cb5cb62b54`.
2. **ISM** • `t02_inputs`, `t02_events`, `t02_marks`, `t02_clock`, `t02_tables`, `t02_chart`, `t02_report`, `t02_verify`. [Receipts](../details/t02_sources.csv). The 2014 correction and 2015 disputed release clock remain in the calendar but are excluded from reactions. The last week of December was checked separately from the last observed release.
3. **Euro inflation** • `t03_events`, `t03_inputs`, `t03_markets`, `t03_state`, `t03_report`, `t03_tables`, `t03_calendar`, `t03_check`. [Country roster](../details/t03_events.csv) and [tape dates](../details/t03_endpoints.csv). The provisional state reads [twelve New York closing marks](../details/t03_recent_ny.csv) from the separate topic 12 archive. Run `t03_recent` after `t12_inputs` to audit the archive and regenerate just those marks. C58 at `c3ae427be5ee379b78ad69f7af66540829126ee5`.
4. **Jobs** • use the shared ISM downloads. Run `t04_roster`, `t04_prices`, `t04_tables`, `t04_matrix`, `t04_future`. The final step reads topic 1’s four pre-cutoff calendar receipts. [Clock checks, cash and futures boundaries](../details/t04_notes.md). The roster is checked again before prices. C21 at `7c2d526b037382f7bd6031206dfe3449eb6b4f6c`, D15 at `6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac`, codex-inputs at `7347b50e9ea982b251341c058608c93cbc1b2d0a`. Historical studies are inputs solely for public data, dated methods and checks.

## Calendar and episode studies

After the four releases, use the order **5 → 6 → 8 → 10 → 11 → 9 → 7 → 12** to share the archived news and market tapes. News searches inspect archived text only. No original article links are followed by the scripts.

5. **Credit** • `t05_inputs`, `t05_freeze`, `t05_scan`, `t05_tables`, `t05_chart`, `t05_verify`. [Episode rules and source vintages](../details/t05.md).
6. **Commodities** • `t06_inputs`, `t06_calendar`, `t06_weights`, `t06_farms`, `t06_windows`, `t06_chart`. [Calendars, inference limits and scenarios](../details/t06_notes.md). D12 at `4cda3f50f4bffda443337e70f429acc256d8f292`.
7. **January corporate supply** • `t07_inputs`, `t07_wires`, `t07_early`, `t07_market`, `t07_freeze`, `t07_scan`, `t07_tables`, `t07_chart`, `t07_verify`. [Rate clocks, payrolls and issuance forecast search](../details/t07.md). Uses the jobs roster and the topic 9 and 10 news archives.
8. **Dollar funding** • `t08_inputs`, `t08_calendar`, `t08_marks`, `t08_turns`, `t08_tables`, `t08_chart`, after the euro and common inputs. [Effective dates and coverage](../details/t08_notes.md). D05 at `5c360926425611cf7117ed200e3d19459bcc9025`.
9. **Sovereign plans** • `t09_inputs`, `t09_japan`, `t09_early`, `t09_news`, `t09_roster`, `t09_windows`, `t09_report`. Run after 10 and 11. [Plan definitions, documents and country-year search](../details/t09_notes.md). D08 at `590753c4ef3c796014085b8ae2d3c936c4069d47`.
10. **China buying** • `t10_inputs`, `t10_search`, `t10_wire`, `t10_roster`, `t10_scan`, `t10_report` after the PMI downloads. [Search limits](../details/t10.md). D13 at `7ca615b072d241188df8533797212739fd9c3918`.
11. **Japanese auctions** • `t11_roster`, `t11_windows`, `t11_report`, `t11_crosscheck`. [MOF sales and clocks](../details/t11_notes.md). C27 at `4a10de3a9f53ac256c8c67fccc5097e8358c1712`.
12. **Hong Kong payments** • `t12_inputs`, `t12_news`, `t12_roster`, `t12_scan`, `t12_crosscheck`, `t12_report`. Run last. [Case definitions, alternative timestamps and balance check](../details/t12.md).

## Check the saved study offline

With the base commit present locally and the Python dependencies installed, run from `research/d16` without the raw cache.

```sh
python code/verify.py
```

The [checks](verify.py) inspect the task hash, tables, figure files, section and digest structure, ledger rows, local links and selected calculations for each topic. They use the derived observations in this PR. Source-replay scripts above use vendor files and are a separate check. The editorial findings, digest, ledger and candidate rules are written against this dated snapshot and do not update automatically with vendor revisions.
