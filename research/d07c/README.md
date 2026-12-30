# D07c · Three trading decisions after the original scan

[Decision table](verdicts.md) · [Tuesday’s UK release](uk/tuesday.md) · [Option pricing](pricing.md) · [Positioning](positioning.md) · [Scan replay](selection/section.md) · [Prior work](literature/section.md) · [Machine-readable digest](codex_research.json)

The [assignment](../../astra_tasks/D07c_deeper_B_leads_2026-12-21.md) matched SHA-256 `1f702504104a423e71fd6977f763ce756755b3af544f9c74033e3bfa9c5e9bc9` at [f8ebf40](https://github.com/mayank201181/Claudemacrotrades/commit/f8ebf403905e9e1d56259a158e1cffec18c4a4ae) before work began. The [first UK section](https://github.com/mayank201181/Claudemacrotrades/blob/edad529f6a69347d13fdeb016ca2ce16d8117dd7/research/d07c/verdicts.md) was verified on the remote on Monday 21 December 2026 at 06:12 UTC. All three leads use that brief and the same [draft PR](https://github.com/mayank201181/Claudemacrotrades/pull/828).

## Evidence map

| Question | Methods and inputs | Decisions and data |
|---|---|---|
| How much does an upgrade move EURGBP after the first half hour? | [Protocol](uk/protocol.md) · [Outright M1 receipts](sources/cross.csv.gz) · [Calendar](uk/calendar_history.csv) | [Tuesday sheet](uk/tuesday.md) · [Events](uk/events.csv) · [Path and premium checks](uk/option_summary.csv) · [7,933 trials](uk/variants.csv.gz) |
| Could it be other news or quarter-end? | [Controls](controls/design.md) · [Additional splits](controls/addendum.md) · [Peer clocks](code/g10/peer_dates.py) · [US supplement](g10/us_protocol.md) | [Conditional tests](controls/section.md) · [65 controls](controls/variants.csv.gz) · [G10 results](g10/section.md) · [16 transfers](g10/variants.csv.gz) |
| Does the yield condition improve the gold calendar? | [Design](gold/definitions.md) · [Survey checks](gold/long_survey.md) · [Inputs](gold/README.md) | [Analysis](gold/section.md) · [Matched years](gold/filter.csv) · [Exact filter search](gold/yield_search.csv) · [6,238 trials](gold/variants.csv.gz) |
| Can foreign selling slow before a crash? | [Advance rule](korea/freeze.md) · [Clocks and prices](korea/README.md) · [NSDL history](korea/india.md) | [Analysis](korea/section.md) · [Slowing on identical dates](korea/slowing.md) · [Stress matches](korea/stress.md) · [8,838 trials](korea/variants.csv.gz) |
| How many chances were there to find a good rule? | [Selection design](selection/protocol.md) · [Original inputs](selection/inputs.csv) · [Correction audit](selection/impact.csv) | [Replay](selection/section.md) · [Original menu](selection/menu.csv.gz) · [All draws](selection/draws.csv.gz) |
| Which primaries survived? | [D07b grades and rules](https://github.com/mayank201181/Claudemacrotrades/blob/a7d86398af3d2053e7af209682407a7fab6d71f4/research/d07b/rules.md) · [Overlap](overlap.csv) | [Joint family](variants.csv.gz) · [Counts](counts.csv) · [Survivors](bh10.csv) · [Grade detail](grades.csv) |

## What was fixed and when

- [The earlier scan](https://github.com/mayank201181/Claudemacrotrades/pull/815) and [D07b](https://github.com/mayank201181/Claudemacrotrades/pull/820) had already seen the later years. The holdout measures stability after selection. D07’s editorial choices have no exact numerical replay. The documented search proxy uses the historical menu and frozen block draws. A second coverage pass added 229 archived comparisons without changing a prior observation or random weight.
- The narrower Korean test was [committed before joining new outcomes](https://github.com/mayank201181/Claudemacrotrades/commit/7e2fc724c19ac5cd086bbbf2d6e0a43f29a9f582). The [India extension](korea/india.md) and [stress matching](korea/stress_design.md) name the results that were already known. Additional checks for gold, sterling and the US are labeled where introduced. None changes the identity of a primary.
- For BH, the key `variant` joins every directional claim to its originating block. This includes unsuccessful, sparse and zero-event cells, options, proxies and clock pilots. The frozen local boxes exclude the primary. Null resamples, deletion and overlap diagnostics, valuation sensitivities on current marks and descriptive splits introduce no new trades. The historic D07 menu enters the selection replay separately.
- In [the joint ledger](variants.csv.gz), `n`, `mean`, `median`, `hits`, `se` and `t` describe each held series. Returns are signed net percentage points of initial spot notional unless the row gives another unit. A hit requires a strictly positive result. `p_for_bh` is the one-sided holdout test, set to 1 for fewer than three holds or no valid statistic. Only `q` is used for grading. `q_by` and `q_if_testable_only` are sensitivity checks. In the JSON, `n` is the count of completed held trades and `as_of` is the market date of the latest underlying close.
- The [37 original references plus 26 additions](prior_research.csv) retain D07b’s item numbers. The [review](literature/section.md) separates published findings from the claims tested here. The dates, locators, file hashes and failed probes appear beside each study.

## Reproducibility

Use Python 3.12 and the [dependency pins](code/requirements.txt) in a full clone. From the repository root the audit command below works without network access, a data cache or an earlier-study checkout. It verifies the task at the pinned Git object and on disk, reconstructs the four selection experiments and checks release clocks, payoffs, the trial tables, the joint adjustment, grades, links, figures and digest.

```sh
python3.12 -m venv /tmp/d07c-venv
. /tmp/d07c-venv/bin/activate
python -m pip install -r research/d07c/code/requirements.txt
bash research/d07c/code/rebuild.sh check
```

For the full numerical reconstruction, keep downloaded inputs outside the checkout. The optional `D07_PREVIOUS` variable can point to an existing clean checkout of the pinned D07b commit. Otherwise the driver creates a detached worktree inside the external cache. The shorter `bash research/d07c/code/sterling.sh check` runs only the early delivery and shared selection checks.

```sh
export D07_WORK="$(mktemp -d)"
bash research/d07c/code/rebuild.sh replay
```

[Commit pins](code/pins.py) · [Prior-study lineage](sources/lineage.csv) · [Shared public market inputs](sources/market.csv.gz) · [Normalized D07 panels](sources/panels.csv) · [UK source snapshots](sources/uk.csv.gz) · [Discovery probes](sources/checks.csv)

The replay verifies D07, D07b, C12 and the public input branch at fixed commits. It reuses D07b’s normalizers, cost inputs, placebo code, grade decision and BH implementation. The independent audit checks the family with SciPy and rebuilds all three primary t-statistics from dated prices. The 15 common price and yield panels end at the D07b cut. Korea’s later daily supplement is separate. Historical receipts keep their original timestamps.

Only successful public data requests are replayed. The [TWSE calendar differences](korea/twse_diffs.csv) preserve results of successful dated requests before access was denied. Those requests are not repeated. Mutable market sources and expiring intraday windows can prevent a later reconstruction from fresh downloads. The offline audit uses the public ledgers in this directory. See [Sources wanted](verdicts.md#sources-wanted) for remaining gaps.
