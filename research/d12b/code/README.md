# D12b reproduction

[Verdicts and tables](../verdicts.md) · [Frozen comparisons](../frozen.md) · [Completeness](../completeness.md) · [Machine-readable summary](../codex_research.json)

## History and inputs

These are three selections from an eight-topic scan with many splits. The brief and the scan are separate Git objects. No working-tree copy of D12 is required. The task was fetched from main and SHA-256 verified before it was read. [shared.py](shared.py) checks the pinned and local task on each run.

| Object | Role |
|---|---|
| [c368432](https://github.com/mayank201181/Claudemacrotrades/tree/c368432d55e52f913689bbaf3eccd394bcb9aa0c) | Fetched main, task SHA-256 `d114c9d5c0c94aea79a3506557e8084d457f131c840a4eeb8c15a5b0685c7f66` |
| [4cda3f5](https://github.com/mayank201181/Claudemacrotrades/tree/4cda3f50f4bffda443337e70f429acc256d8f292/research/d12) | D12 draft #1050. Public code, calendar, states, marks, reactions, split definitions and source manifests |
| [f17bd59](https://github.com/mayank201181/Claudemacrotrades/commit/f17bd59) | Frozen primary rules, direction criteria and chance design |
| [d47d6da](https://github.com/mayank201181/Claudemacrotrades/commit/d47d6da4d3ce459698bc54013e178ca1a3065561) | All three analysis pipelines, chance and grading committed before the first run |

Use Python 3.12 and Git. From the repository root, fetch the pinned objects if absent. The saved tables and checks work without network access once the Git objects and Python packages are present.

```bash
git fetch origin c368432d55e52f913689bbaf3eccd394bcb9aa0c
git fetch origin 4cda3f50f4bffda443337e70f429acc256d8f292
cd research/d12b
source code/env.sh
python -m pip install --target .cache/lib -r code/requirements.txt
python -B code/check.py
bash code/rebuild.sh --saved
```

- **Quick audit** runs [check.py](check.py) on the CSVs, digest, links, chart structure and coverage rows. It reconstructs surprises from running sums and squares, checks controls, year-end arithmetic, excursions and threshold grids, independently replays the three raw permutations using a global sort and verifies Benjamini–Hochberg with SciPy. For the two binary outcomes the audit also counts the exact raw tails. They are 0.16476% for India (draw seven of 25 without replacement) and 0.29099% for US 10y (allocate each year’s declines across miss, ordinary and beat dates, then combine years). Both shuffled estimates are within two Monte Carlo standard errors. The prespecified shuffle results remain the inputs to the search adjustment.
- **Saved replay** rechecks the Thai tables with `python -B code/i3.py --offline`, reconstructs the full search adjustment using the original D12 tables, then regrades the three tests. The [choice ledger](../tables/search_family.csv) records the counts, scope, reference, horizon, split and number of statistics for every comparison used. It deliberately omits a ranking of alternatives.
- **Public source replay** with `bash code/rebuild.sh --sources` rebuilds event tables, matches, paths, charts, chance and grades. Use a disposable checkout for a cold run. Dynamic services can revise data and Yahoo intraday history rolls away. The saved ledgers are the record of the dated observations. A missing or changed source can stop a cold replay. Never fill a missing timestamp with the first quote after release. Source downloads stay in the ignored `.cache/` directory. Narrative and the three-line digest are editorial, with consistency checks.
- **Independent price checks** with `python -B code/i1_verify.py` after the source replay compare 4,691 Nifty closes, 2,744 early Sensex closes, 150 TAIEX marks, the disputed SET dates and contract expiries. The TWSE check requests 50 official monthly files on a cold cache.

## Calculation map

| Item | D12 reused | New computation | Source records |
|---|---|---|---|
| 1 | Topic 5 close, actual NSE-session and front-month logic, scan windows and state tables | [Readers](i1_inputs.py), [tests](i1.py), [join audit](oil_audit.py), [chart](i1_chart.py) | [Public sources](../tables/i1_sources.csv) |
| 2 | Topic 7 ForexFactory score, calendar, dated cash endpoints and prior-week states. Topic 8 hourly tape reader | [Readers and clock checks](i2_sources.py), [tests](i2.py), [chart](i2_plot.py) | [Public sources](../tables/i2_sources.csv), [limited five-minute checkpoint](../tables/i2_tnx_bars.csv) |
| 3 | Topic 3 trade surveys, NY FX dating, timed spot and matched DXY windows | [Readers](i3_sources.py), [tests](i3.py), [country checks](i3_transfer.py), [chart](i3_chart.py) | [Public sources](../tables/i3_sources.csv) |

The [search code](chance.py) checks reconstructed group sizes against the D12 tabulations. The algorithm uses common ranks across panels, with the identity first and 19,999 draws after it. On a common set of dates the permutations match exactly. Where quotes are missing the order comes from the same random ranks restricted to the available dates. The assignment can then differ on overlapping dates. Eligible dates are determined separately at each horizon. The scan's unscored warm-up observations are excluded from surprise versus ordinary tests. Absolute median means the median of the individual absolute changes. Price returns are simple percentages and yield changes are basis points. [Grades](grade.py) implement the predeclared criteria and save [individual checks](../tables/fresh_votes.csv) and [decisions](../tables/grades.csv).

## Implementation audit

- After the pre-run commit, explicit nulls on closed exchange dates were removed only after validating the entire required date set. Two independent Bangkok files confirm the sessions missing from the exchange-calendar library. An additional public two-contract history extended the second rank from 21 to all 25 years. Its 50 front-contract November and December marks agree with D12. Only the second-rank sensitivity uses the extra observations. The [oil overlap audit](../tables/i1_oil_audit.csv) tests data continuity at the joins.
- The comparison ZN file has 398,572 unique ordered bars versus 281,561 reported in its metadata. Its start and end timestamps agree. The physical count, pinned digest and [clock audit](../tables/i2_zn_clock.csv) replace the failed metadata-count assertion. This comparison file checks time alignment. All historical futures tests use the separate TY file. The later 26 December survey snapshot left the headline forecast unchanged.
- The final full Thai session's daily range checks the incomplete minute archive. The live holiday indication remains outside the closed-window tests. The source ledger and charts retain the observation dates.

No primary cutoff, outcome, benchmark, matching rule or decision criterion was tuned after calculation.
