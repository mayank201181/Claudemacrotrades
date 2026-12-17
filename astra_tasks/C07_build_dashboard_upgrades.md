TASK C07 (CODEX): BUILD ALL 38 UPGRADE PROPOSALS FROM THE C06 AUDIT INTO THE MACRO DESK DASHBOARD.

Runs in Codex cloud, environment "Claudemacrotrades", Persistent mode. Written 17 Dec 2026 by the PM's supervisor (Claude), who verifies, reviews and merges everything you deliver. The PM chose "build all" on 17 Dec. Public data only; never type a price, date or result from memory; keep every script. Seed 20261217.

SOURCE OF THE SPECS
Branch astra/c06-audit (draft PR #598, unmerged): research/c06/findings.csv rows with type=upgrade (38 rows; G2-11 is already built and merged in #601, so build the other 37), each with its one-paragraph spec in the "proposed fix" column and the group pages research/c06/g*/page.md. All C06 fix PRs (#600-#610) are merged on main: build on main as it is now.

BUDGET AND PARALLELISM
- Up to 120 subagents. One builder team per tab group (G1 Technicals/Trend, G2 Seasonality, G3 Analogs, G4 Countries, G5 Hybrid/Vol, G6 Drivers/laggards/flows, G7 CFTC/Positioning, G8 Alt data/Asia flows, G9 History/YTD/Health, G10 Supabase-backed tabs), each with a tester and a red team that tries to break every new number (look-ahead, stale bar, wrong sign, wrong unit, mixed samples). One UI team (390 px phone width).
- Stop and deliver after 12 hours wall clock or when every item is done. Commit intermediate work so an early stop loses little.

RULES FOR EVERY UPGRADE
- Descriptive only: no buy/sell labels, no backtest or hit-rate claims on Analogs (PERCEPTION only, owner's words).
- Every new number gets a comparison (own-history percentile, z, change vs 1w/1m, same point last year) and its observation date; staleness visible.
- No raw vendor price series on public data branches (derived stats, distances, percentiles only).
- Add fields only; never rename or change the meaning of existing published fields (digest rules and other tabs read them).
- Where an upgrade needs a source that refuses cloud IPs or needs a paid feed, skip it and list it as UNFINISHED with the reason.
- India lines in countries/: another thread owns them; G4 upgrades may add India rows only through the existing India publisher path, never change it.
- G10 (Supabase-backed tabs): site/ code is fine; any change under supabase/functions must be small, tested with `npx -y tsx --test supabase/functions/_shared/*.test.ts`, and called out in the PR body (it needs a separate deploy). No SQL, no migrations.
- If an upgrade belongs in what the five digests read, add a compact line to scripts/deskpack/deskpack.py and scripts/bundle/ (bounded size, dated).

DELIVERY
- Draft PRs only, one per tab group: branches astra/c07-<group> (e.g. astra/c07-countries). Each under ~1,500 changed lines where possible (split into -a/-b if larger). Tests per upgrade (synthetic fixture + one real-data spot check); existing suites green before and after (pip holidays==0.111; jsdom for site render tests).
- Do NOT mark ready, merge, push to main or data branches, deploy, run SQL, change schedules, or ask for logins/keys. This repo is PUBLIC: no positions, book levels, keys or private data.
- Final message: (1) PR table (branch, upgrades built by id, tests, lines); (2) per upgrade: built / partly built / skipped with reason; (3) anything in supabase/ needing deploy; (4) UNFINISHED list.
