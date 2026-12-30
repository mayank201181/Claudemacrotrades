# C25  |  After a big move

[Five-line answer and verdict](verdict.md) · [Market by market](markets.md) · [Current cases](today.json) · [Completion and independent checks](completeness.md)

The study covers public observations through **25 December 2026**, fetched on 26 December UTC. Start with the [protocol](frozen.md) at [aa4965f](https://github.com/mayank201181/Claudemacrotrades/commit/aa4965f20d706fc35a746e5a1505a345840ecb9e). The independent implementation, verification and Markdown rendering were added after the freeze. The [completion record](completeness.md) accounts for subsequent changes.

## Reading the results

| Question | Readable view | Data |
|---|---|---|
| Which signs paid after charges? | [Markets](markets.md) · [Sizes and horizons](horizons.md) · [Figure 1](01-direction.png) | [Sign, grade, fee, early and late](markets.csv) · [Full direction tables](directions.csv.gz) · [Same-event gap](entry_gap.csv.gz) |
| What traded along the way? | [Touch rates](02-touches.png) · [Path tables](horizons.md) | [OHLC and walk](paths.csv.gz) · [Fixings only](fixing_paths.csv.gz) · [Adverse excursions](losses.csv.gz) |
| How much realised, and versus what? | [Realised against prior and implied](03-volatility.png) | [All 5, 10 and 21-session windows](volatility.csv.gz) · [Alternate benchmarks](alternate_iv.csv) · [IV histories](iv_coverage.csv) |
| Which facts mattered? | [Every state, two eras and two entries](conditions.md) · [Calendar scope](calendar_notes.md) | [Release and policy dates](calendar_events.csv) · [Carry sign transitions](carry_states.csv) · [Synchronous fixing check](common_fixing.csv) |
| Which results survived? | [Verdict](verdict.md) · [Five early warnings](donts.csv) | [All tests](tests.csv) · [Every deletion](stresses.csv.gz) · [Calendar offsets](rotations.csv.gz) · [Thin cases](thin.csv) |
| Can I reconstruct a case? | [Session order](cutoffs.md) · [Live five-session screen](today.json) | [Case-level data](events.csv.gz) · [Annual counts](years.csv) · [Raw reconstruction agreement](independent_check.csv) · [Independent feed check](current_fx_check.csv) |

The compressed files are standard gzip CSV. All downloadable tables contain dates, descriptions, counts, modelled charges or derived quantities. Source response bodies and raw market histories stay outside Git.

### Cell keys and units

- `All/both/all` pools only the 46 requested native series. `USCash/down/all` is SPX, NDX and RUT after declines. `FX/up/3-4` means a rise in the **displayed rate**, so both USDJPY higher and EURUSD higher qualify. Only breadth reorients quotes to the same USD direction. `Rates` follows yields. `Supplement` holds 11 additional indices. See the [universe](config.py) for codes.
- A single market uses its short key, for example `CNH/down/4+`. `Prefix-`, `Fix-`, `Delayed` and `FXproxy` identify different observation bases. The four limited-hour currencies use their short names for proxy histories. `Managed` and `Float` use NY closes, `AllManaged` and `AllFloat` include reference histories. `BothHit` requires both groups to have an event on the same date before outcome censoring.
- A comparison key reads left minus right. `All/both/finish/extreme minus All/both/finish/gave-half` is the difference between the two conditional effects. Arithmetic uses both legs separately. The count on a comparison is the smaller count. A missing row has no observation on the required support. A blank field is unavailable. No absent estimate is filled with zero.
- `N` is the normal day known before the move. `mean_h` and `median_h` are signed N. Returns > 0 continue the original move. `same_h` and `fade_h` count strict signs, leaving unchanged closes outside both. A share of 0.53 means 53%. Signs and barriers have no assumed binary premium. Only marked returns and IV gaps carry a round trip.
- `full`, `half` and `one` use barriers fixed at the big close. `t_*` is conditional time in sessions. `race_*` is the extension-first share minus the retracement-first share. An opening breach takes priority over a possible later crossing. `rw_*` uses the pre-event scale. `rvwalk_*` is a diagnostic using the subsequent squared moves. `gap_*` counts an opening breach, `alive_*` conditions on survival, `further_from_entry` resets just the extension to one N from entry. All three unconditional hit rates can sum to more than one.
- `rv_prior_h` and `rv_iv_h` in the hypothesis file are **ratios minus one**. The separate volatility table presents ratios, point differences where compatible, and fractions of IV. `net_sell_over_iv` is the mean of (IV − RV − buffer)/IV. `short_loss_tail` is the opposite margin averaged over its most adverse tenth. `variance_gap` compares squared volatilities before cost. Those quantities are diagnostics of pricing, with no option path, hedging P&L or tradable variance-strip assumption.
- `IV/on-time` filters to marks already available at entry and `IV/after-cut` shows delayed marks separately. `IV/Evening` bins by same-date IV versus prior RV without claiming that the stock closing auction was still open. `IV/OnTime` applies that split after the availability test. A later IV mark is never a state input for a preceding cash decision. The VIX cash series has no direct spot execution. ETF-linked indices, basket MOVE and VVIX versus spot VIX have basis risk.

### Inference and audit trail

- In [tests.csv](tests.csv) each row is one cell, clock and statistic. Unsuffixed columns pool all years. `_early` ends in 2018, `_late` begins in 2019. `n` counts observations, `dates` counts votes, `n_match` counts dates with a resolved comparison. The matched subset can have a different distribution from the whole cell.
- `raw` is the estimate, `reference` its direct benchmark, `cost` the hurdle, and `early` and `late` the two raw gaps to that benchmark. `matched_raw` and `ordinary` are on paired observations. `effect` is the date-weighted paired difference. For median tests the paired median can differ from subtraction of two medians. `fee_gap` is the additional cost of the event relative to the ordinary comparison. There is no synthetic execution charge on differences of states.
- `null05` and `null95` describe the placebo distribution. They do not measure estimation uncertainty. `draws` counts usable rotations out of 2,000. Missing draws count against a tail claim. `p` tests the matched difference against the rotated one. `q` covers all eligible tests from both entry clocks in that window. Only `q_early` sets the cut. An A on RV persistence says nothing about excess returns over implied. A B on a sign share says nothing about a net mean.
- [Stresses](stresses.csv.gz) recompute `gap` (raw less direct reference), `cost` and `vs_ordinary`. `best-two` lists the omitted calendar years in contribution order. These are deletion diagnostics on the frozen estimates. [Thin cases](thin.csv) repeats each 3–9 case observation once per affected metric and period. `shifted_p` uses controls where available. `raw_shift_p` uses the unpaired calendar shifts. `fair_sign_p` is a simple exact binomial diagnostic dropping flats. None constitutes proof.
- [Events](events.csv.gz) has one row per big close per entry. It includes matching dates, exit dates when available, z, type flags, source clocks, signed outcomes, first hits, adverse excursions, walk controls and matched outcomes. `entry=open` can have a blank outcome on a fixing-only record. `open_gap` is a subsequent measurement on a close-entry row. It was unavailable at the decision. State flags are 1 for the first label and 0 for the second label in [STATES](panel.py).
- A high hit probability and a good terminal outcome answer different questions. No-touch and digital payoffs additionally need tenor, monitoring, skew, discounting and actual premiums. The database contains no investor positioning measure. The empirical comparisons are with matched ordinary observations, walks and the observed option benchmarks.

## Coverage and provenance

| Inputs | Sources and reconstruction | Verification |
|---|---|---|
| Spot FX | [FX clocks](fx_notes.md) · [131 receipts](fx_sources.csv) | [Three-way dating](fx_dating.csv) · [Current feed comparison](current_fx_check.csv) |
| Yield and commodity marks | [Source and linking conventions](curves_notes.md) · [43 receipts](curves_sources.csv) | [Every adjusted or reset roll](rolls.csv) |
| Equity indices and vol benchmarks | [Reader](cash.py) · [56 receipts](cash_sources.csv) | [Independent history comparisons](identity_checks.csv) · [Index coverage](iv_coverage.csv) |
| Releases, decisions and carry | [Timing and limitations](calendar_notes.md) · [42 receipts](calendar_sources.csv) | [Dated releases](calendar_events.csv) · [Sign changes](carry_states.csv) |
| Cross-market | [History and charges per basis](coverage.csv) · [UTC order](cutoffs.md) | [Every clock](clocks.csv) · [History by year](years.csv) · [Prior work](prior_research.csv) |

All captures are dated in UTC. Quote histories can be revised. Yahoo indicates an unrelated short name for the MOVE ticker, so the reader requires an independent BIS overlap. All 163 daily observations in the December 2022 BIS chart match within 0.051 point, and 218 of 234 monthly means match the September chart within 0.50 point. That check establishes historical identity on the overlap. It cannot authenticate every later update. VIX observations start with the 2003 methodology. EVZ ends on 11 March 2025. Missing implied data are never forward-filled for RV comparisons.

The calendar reader uses the public `codex-inputs` files at [7347b50](https://github.com/mayank201181/Claudemacrotrades/tree/7347b50e9ea982b251341c058608c93cbc1b2d0a). Main-branch C13, C14 and C15 supply the chart client, calendars and trailing window. The [C18 archives](https://github.com/mayank201181/Claudemacrotrades/tree/5ebdd803ee0c5f39d6aea6764f5180e471320acc/research/c18), [C19](https://github.com/mayank201181/Claudemacrotrades/tree/eba8be1011363e3f2a1e04b293cc72281d870445/research/c19) and [C20](https://github.com/mayank201181/Claudemacrotrades/tree/0f2aefc744891f269ef71faa49b48a39a5ffa1ae/research/c20) calendar work and [C23 checks](https://github.com/mayank201181/Claudemacrotrades/tree/b4c4555ac7683de6496729f564091696234231bc/research/c23) supply pins or reader logic. The code also uses the repository's public-only Analogs, Technicals, BIS and Cboe readers.

## Reproduce

Use a clean checkout, Python 3.12, the packages in [requirements.txt](requirements.txt) and an external cache. From repository root the following commands reproduce the analysis. The reference run used four CPU threads. All reader commands accept `--offline` with an existing complete cache. The FX archive inventory is a Git object on the cited draft.

```bash
git fetch origin astra/c18-layered-dollar-20261226 codex-inputs
cd research/c25
export C25_CACHE=/workspace/scratch/c25
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=4
python -m pytest -q -p no:cacheprovider .
python calendar_input.py --export
python fx.py --audit
python curves.py
python cash.py --export
python run.py
python verify.py --raw
python independent.py --raw-dir "$C25_CACHE/cash/yahoo/2026-12-25"
python reconcile.py
python current_audit.py
python readouts.py
python charts.py
python verify.py
```

Use `python run.py --reuse` for an interrupted run on the same frozen code. A digest limits reuse to matching tapes, draws, eligibility, cohort membership and controls. The case-level files enable local inspection even without the raw cache. `python verify.py` checks those exports, including a second implementation of the false-discovery adjustment. `python verify.py --raw` additionally rehashes the 272 original inputs against the receipts committed here. The independent script can run using only the three Yahoo responses and the exchange calendar.

A later internet fetch cannot guarantee a byte-exact historical replay. Rolling hourly endpoints, unversioned agency files, time-dependent metadata and expired dated futures can change or disappear. The hash check is expected to flag such differences. No raw quotes, credentials, SQL or writes to production systems are required to read the results.
