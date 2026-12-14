TASK C01 (CODEX PILOT): IN MACRO REGIMES LIKE TODAY'S, WHICH SIMPLE, PRE-REGISTERED SIGNAL FAMILIES HAD A REAL EDGE OVER THE NEXT 5 TO 60 DAYS, AND DOES CONDITIONING ON THE REGIME ADD ANYTHING OVER THE SAME SIGNAL UNCONDITIONED?

Runs in Codex cloud, environment for mayank201181/Claudemacrotrades, Persistent mode on. A discretionary macro PM wants regime-aware base rates to inform his judgment (growth, inflation, policy, dollar, volatility, positioning, price). This is a falsification study first: earlier desk studies found thin or no edge (A49 zero PASS, A50 trend portfolio failed out of sample, A47 no reversal pattern, A56 thin, A58 no tradable edge, A61 null). Expect NO EDGE to be the likely answer and report it plainly if so. Public data only. Write and run Python for everything; never type a price, a date of a decision or a result from memory; keep every script. Seed 20261214.

BUDGET AND PARALLELISM (hard limits; the PM pays for usage)
- Use as many subagents as genuinely help, up to 120 at any time. Suggested split: data builders per asset class, a regime builder, a positioning builder (CFTC), prior-research readers, cell runners, a statistics and placebo team, at least two independent replicators (each writes its own code from definitions.md only) and a red team that tries to break every candidate. The coordinator reconciles.
- Stop and write up after 12 hours of wall-clock time or when the frozen grid is done, whichever comes first. If you run out, deliver what is finished with a clear UNFINISHED list. Never widen the grid to use spare time or spare agents: more agents buy speed and checking, not more cells.
- The PM's supervisor may stop the task early if usage runs high; keep intermediate results committed to the branch so a stop loses little.

DESK STATE (optional input for section 8 only; public, no key)
The desk's dashboard publishes derived data on this repo's data branches (index in docs/astra/README.md, part 1; files at https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/<branch>/<path>): countries-data (20 economies), cftc-data, drivers-data, trend-data, hybrid-data, vol-data, technicals-data. Use them only to describe today's regime and signal states in section 8 and to cross-check your own regime inputs. They are never used in the backtest itself. Do not use part 2 of that README (private functions); no key is given.

0. WHAT WE ALREADY KNOW (repo main: technicals/definitions.md, statistics.md, base_rates.csv, family_results.csv, data_notes.md, a33_cost_map.csv; astra_tasks/A58_trend_momentum_states.md)
Reuse A49's data code (technicals/data.py, the Hybrid inventory), its 17:00 New York FX daily bars built from hourly data, its cleaning and coverage ledger and its cost map. Never use Yahoo daily FX OHLC. Do not re-run A49 or A58 cells; cite them.

1. PRIOR RESEARCH FIRST (desk rule)
Scan published work before computing: regime-conditioned factor returns (e.g. Ilmanen, Maloney and Ross 2014 "Exploring macroeconomic sensitivities"; Hurst, Ooi and Pedersen 2017; Baltas and Kosowski 2013; Moskowitz, Ooi and Pedersen 2012), FX carry and crash risk (Brunnermeier, Nagel and Pedersen 2008; Menkhoff, Sarno, Schmeling and Schrimpf 2012), COT positioning as a signal (e.g. Bessembinder and Chan 1992 onward; Dreesmann, Hoffmann and Sauer; any open-source COT backtests), growth/inflation quadrant allocation work, and the data-snooping toolkit (White 2000; Hansen 2005; Romano and Wolf 2005; Bailey and Lopez de Prado 2014; Harvey, Liu and Zhu 2016). Deliver prior_research.csv (title, authors, year, URL, sample, method, headline result in one line, comparison) and a PRIOR RESEARCH section at the top of study.md saying which parts are already answered and so only replicated. A working URL each; mark anything you could not open.

2. UNIVERSE (coverage per series in coverage.csv)
- FX: G10 USD pairs and the G10 crosses in the A49/A58 inventory (EURAUD, EURGBP, EURJPY, EURCHF, AUDJPY, AUDNZD, AUDCAD, GBPAUD, GBPJPY, CADJPY, NZDJPY, CHFJPY at least), plus USDJPY, USDCNH, USDKRW, USDSGD where clean.
- Equity indices: SPX, NDX, SX5E, DAX, NKY, HSI, KOSPI, ASX200.
- Rates: US 2Y and 10Y, DE 10Y, JP 10Y, UK 10Y, AU 10Y (outcomes in bp and ATR units, sign convention stated).
- Commodities: WTI, copper, gold.
- Dates: 2000-01-01 or first clean bar to the last completed bar before you start (state it).

3. SPLITS AND THE LOCKED HOLDOUT
- IS 2000-2014: the only data used to decide a signal's direction or anything else.
- VALIDATION 2015-2021: used to label PASS/WATCH candidates.
- HOLDOUT 2022-01-01 to end: LOCKED. No agent computes any outcome in it until candidates.csv (the IS+validation survivors) is written and its sha256 is recorded in manifest.json. Then one agent runs the holdout exactly once for those candidates and for the full grid median. Any re-run of the holdout must be reported with the reason.

4. SIGNAL FAMILIES (freeze in definitions.md and hash into manifest.json BEFORE any outcome is computed)
All known at the close of day t. Exactly these, no others:
- TSMOM: sign of the 21-, 63- and 252-day return.
- Short reversal: sign of minus the 5-day return.
- Trend + momentum: the A58 headline cell only, T(5, 35, SMA) with w = 5, states M0/M1/M2.
- Carry (FX only): sign of the policy-rate differential (central bank policy rates from official or FRED/BIS series, dated at the decision); rates and commodities have no carry family here.
- Positioning (where a CFTC contract exists): non-commercial (or leveraged funds for financial futures) net position as a z-score against its trailing 156 weeks, released on Friday for Tuesday data, usable only from the next trading day after release; signals: follow if |z| < 1.5, fade if z > 2 or < -2 (both variants frozen).

5. REGIMES (each known at t, publication lags respected; use ALFRED/first-release vintages where available and state where you could not)
- Growth: US (and where available OECD aggregate) composite leading indicator 3-month change > 0 vs < 0, usable one month after the reference month.
- Inflation: US CPI YoY 6-month change > 0 vs < 0, usable from the release date.
- Growth x inflation quadrant (4 buckets).
- Fed cycle: hiking / on hold / cutting from fed funds target changes, dated at the decision.
- Dollar: DXY 63-day change up vs down.
- Volatility: VIX above vs below its trailing 252-day median.
- Write today's regime (every split) in current_regime.csv with the date each input was last released.

6. OUTCOMES
- Forward returns h in {5, 20, 60} trading days from the next open, in ATR20 units and in % (bp for yields), net of a33_cost_map.csv costs. Non-overlapping samples or HAC / stationary block bootstrap (state block length).
- For every signal x series x regime bucket x h cell: mean, median, hit rate, 5th and 95th percentile, count, and THE KEY NUMBER: conditional minus unconditional (the same signal on the same series and horizon over all dates). A regime only matters if that difference is significant.
- EV in R for the desk's gate: trade at the next open in the signal's IS direction, stop 1.5 x ATR20 on the close, exit at h; EV gross and net.

7. STATISTICS, PLACEBOS AND LABELS
- Count every cell run (all families, series, buckets, horizons, variants) and report the total in study.md and manifest.json. Every cell counts in the corrections; none is dropped.
- Placebo A (does the regime add anything?): 1,000 block permutations of the regime labels (block length 63 days) per cell; report the percentile of the conditional-minus-unconditional difference.
- Placebo B (is the signal better than random entries?): 1,000 random date sets matched on series, split, regime bucket and vol tercile, same count and horizon.
- Multiple testing over all cells: Romano-Wolf stepdown (stationary bootstrap), Hansen SPA per family per asset class, Benjamini-Hochberg q, and the deflated Sharpe ratio for every candidate with the number of trials = all cells.
- PASS = holdout net EV in R > 0 with the same sign as IS and validation, above the 95th percentile of both placebos, Romano-Wolf p < 0.10 over all cells, BH q < 0.10, deflated Sharpe > 0, at least 30 holdout trades, and the conditional-minus-unconditional difference positive in holdout. WATCH = same sign IS, validation and holdout and above both placebo medians, failing one of the rest. REGIME-ONLY = works in one bucket of one split only. Otherwise NO EDGE. Per-asset PASS that fails in its class pool is ISOLATED.

8. CURRENT READING (information only, no recommendation)
current_signals.csv: for every series, today's value of each signal, today's regime buckets, and the frozen base rates (IS, validation, holdout, label) of that exact cell. No commentary, no trade ideas.

9. CHECKS (checks.csv: check, PASS/FAIL, detail)
(a) definitions.md hash recorded before the first outcome file's timestamp; (b) candidates.csv hash recorded before the first holdout outcome; (c) the independent replicator recomputes 25 random cells and every PASS/WATCH cell from definitions.md with its own code, identical within 1e-9; (d) no look-ahead on 25 random dates (signals and regimes to t, release lags respected, outcomes from t+1 open); (e) placebos and Romano-Wolf reproduce with the seed; (f) two clean rebuilds from raw downloads give identical cell files; (g) the red team's list of attempted breaks and what happened.

10. DELIVERY AND GUARDRAILS
- Open ONE DRAFT pull request from a branch named astra/c01-regime-signals. It holds code under research/c01/, definitions.md, study.md (PRIOR RESEARCH, method, total cells, the result table, labels, UNFINISHED list), manifest.json, checks.csv, coverage.csv, prior_research.csv, the summary cell tables, current_regime.csv and current_signals.csv. Do not commit raw downloaded price files. If you cannot open a pull request yourself, leave every deliverable in the task's final diff; the supervisor opens the draft PR from it.
- Do NOT mark the pull request ready, merge it, push to main or any other branch, run or edit GitHub workflows, touch site/, supabase/, scripts/ or any data branch, run SQL, or ask for any login or key. Do not circumvent a source that refuses you (Investing.com and RBNZ refuse cloud IPs; mark them source_blocked).
- No trade recommendations, no market commentary beyond current_signals.csv.
