# C02: UK labour (Tue 15 Dec) and UK CPI (Wed 16 Dec) bottom-up nowcasts

You are the coordinating agent. Fan out to subagents (up to 40) as you see fit. Hard stop: 6 hours wall clock.
Deliver before 05:00 UTC Tue 15 Dec if at all possible (the labour release is 07:00 UK time that day).

## Goal
Build bottom-up nowcasts, from component proxies, for the next two UK releases, and measure honestly whether they
beat naive benchmarks out of sample. The edge we want is a better forecast than a naive model before the print.

1. Labour market (ONS release 15 Dec 2026, reference period Aug-Oct 2026 for LFS, Nov 2026 flash for payrolls):
   - AWE regular pay growth, whole economy and private sector (3m yoy, % and single month)
   - LFS unemployment rate (3m)
   - PAYE RTI payrolled employees, monthly change (flash) and the revision to the prior month
   - Claimant count change
2. CPI (ONS release 16 Dec 2026, reference month Nov 2026):
   - CPI headline yoy and mom NSA, core (ex energy, food, alcohol, tobacco), services, goods
   - Build from COICOP divisions/classes with their CPI weights for the year (in MM23). Model each component's mom
     with its own seasonal pattern (same-month history over the last ~15 years), known drivers and proxies:
     motor fuels from the weekly DESNZ pump prices (exact mechanics: ONS collects around the second or third Tuesday;
     state the collection-day assumption), household energy from the Ofgem cap if it changed, airfares and package
     holidays seasonal pattern by month and Easter/half-term timing, tobacco/alcohol duty changes, rents
     (slow-moving private rents index in MM23), base effects from Nov 2025.
   - Report the contribution of each component to the yoy change versus last month (percentage points).

## Data (public only)
- Staged ONS files, unmodified, on the codex-inputs branch:
  https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/codex-inputs/uk/mm23.csv.gz (CPI, to Oct 2026)
  .../uk/lms.csv.gz (labour market), .../uk/ppi.csv.gz (PPI, input and output prices), .../uk/fuel_2003_2017.csv,
  .../uk/fuel_2018on.csv (weekly pump prices to 7 Dec 2026). Read the README on that branch first.
- Any other host on the environment allowlist (FRED/ALFRED for UK series mirrors, BoE, ECB, OECD, BIS, EIA, Yahoo).
  If a source you want is blocked, list it under "Sources wanted" in results; never work around a block.
- Vintage discipline: for back-testing, use only data that would have been known before each historical release.
  Where real-time vintages are unavailable (most ONS series are revised), say so and estimate the bias it creates.

## Method gates (same spirit as C01)
1. Before computing any out-of-sample error, write definitions.md (each model, inputs, publication lags, the
   benchmark set) and commit it. Commit candidates.csv (the full list of model variants). Record their sha256 in
   manifest.json. Do not edit either afterwards.
2. Benchmarks: random walk (last print), seasonal random walk for mom, AR(1) on the target, and for CPI the
   component-level seasonal-mean model without proxies. A model only counts if it beats the best benchmark.
3. Out of sample: rolling-origin, one-step-ahead, 2012-2026 (skip 2020-05..2021-12 as a stated robustness check,
   report both). Error metrics: RMSE, MAE, hit rate on the sign of the surprise versus the previous print, and
   Diebold-Mariano against the best benchmark. Holdout: 2024-01 onward, run once, last.
4. Report every variant you tried, not only the best. Labels: EDGE (beats best benchmark in holdout, DM p<0.10),
   WATCH, NO EDGE.

## Outputs
One draft PR on branch astra/c02-uk-nowcast, files only under research/c02/:
- definitions.md, candidates.csv, manifest.json, checks.csv (gate pass/fail with evidence)
- results.md: first line = the two nowcasts in one sentence each with a 68% interval. Then: a table per release
  (target, nowcast, interval, best benchmark's forecast, holdout RMSE model vs benchmark, label); CPI component
  contribution table; what would make the print miss the nowcast; data limits; Sources wanted.
- nowcast.json: machine-readable nowcasts (target, value, lo68, hi68, label, as_of).
- Code under research/c02/code/ that re-runs end to end from the staged files.
- Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
