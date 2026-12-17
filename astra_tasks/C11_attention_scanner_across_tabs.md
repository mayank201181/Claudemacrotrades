TASK C11 (CODEX): ONE "UNUSUAL VS ITS OWN HISTORY" ATTENTION SCORE, AN ATTENTION STRIP ON FIVE TABS, AND A DESK-WIDE TOP 10.

Runs in Codex cloud, environment "Claudemacrotrades", Persistent mode. Written 17 Dec 2026 by the PM's supervisor (Claude), who
verifies, reviews and merges everything you deliver. The PM said yes to this build on 17 Dec. Public data only; never type a
price, date or result from memory; keep every script. Seed 20261217.

WHY
The Hybrid tab has an Attention Scanner (hybrid/attention.py, site/hybrid.js "Attention Scanner"; written 15 Dec, modelled on the
PM's office dashboard): a short ranked list of what changed most versus its own history, with a 0-100 score. The PM wants the same
"what deserves my eyes today" view on the other tabs, so he does not have to scan every table. The desk already has three partial
answers to the same question; this task makes them ONE answer:
  1. hybrid/attention.py (co-movement changes, score = 35 magnitude + 30 significance + 20 rarity + 15 depth);
  2. scripts/scanner/scanner.py, the extremes scanner (BB streak, 2.5 ATR stretch, RSI 75/25, Z20, with own-history reversion base
     rates and verdicts REVERTS / CONTINUES / NO EDGE / THIN);
  3. scripts/angle_sweep/moves.py (biggest moves ranked by z versus own 60-day sd, and whether any Takeaways explained them).
Read all three first, plus prior art (published "unusual activity" / "anomaly score" / "attention" scanners in finance dashboards and
papers; one short list in research/c11/prior_art.md, adopt what is better than ours, say why).

WHAT TO BUILD

A. Shared score library: attention/score.py (new top-level package, pure Python, no network).
   - One function family that takes a metric's current value, its own history (dated), and metadata, and returns: percentile of
     current vs own history (ties half), z vs own history (robust: median/MAD, also plain), change over 1w and 1m in own-sd units,
     rarity (distance of percentile from 50), a depth/evidence term (history length, n), freshness (observation date, age in
     sessions), and a 0-100 score using the SAME weights as hybrid/attention.py (35 magnitude, 30 significance, 20 rarity,
     15 depth) unless prior art clearly beats it (then change both, with tests showing hybrid ranks barely move).
   - A "signal" label vocabulary shared across tabs, e.g. EXTREME HIGH / EXTREME LOW (beyond 2nd/98th own pctl), SURGE / DROP (fast
     change >= 2 own-sd), FLIP (sign or label change), NEW (first time in N), with a short plain-English reason string per row
     ("CFTC JPY leveraged net short at 97th pctl of 10y, up 1.8 sd in 4 weeks").
   - Refactor hybrid/attention.py to use it WITHOUT changing its published fields or meaning (other readers depend on them; add
     fields only). Make scanner.py and moves.py able to emit rows in the same row schema (add an output, keep their current outputs).
   - Row schema (JSON, one row per item): tab, item id, label, signal, score, pctl, z, chg_1w_sd, chg_1m_sd, obs_date, age, reason,
     link (?view=<tab> deep link where the tab supports it), plus tab-specific extras under "x".
   - Unit tests with synthetic fixtures (look-ahead, ties, short history, stale observation, NaN, sign flip).

B. Attention strip on five tabs (NO new tabs): CFTC, Trend (including its momentum/TM1 states), Technicals, Countries, Analogs.
   - Each tab's existing data job (see .github/workflows/cftc.yml, trendlabels.yml, technicals.yml, countries.yml, analogs.yml and
     the matching folders) writes attention.json beside its current outputs on its own data branch: top 10 rows for that tab, the
     count of rows that passed, and as_of. Optional in the job: if attention fails, the job still publishes its normal outputs.
   - What "unusual" means per tab (use the tab's own measures; propose better ones in the PR if you find them):
     * CFTC: net positioning and its change by trader group, percentile vs own history (same lookbacks the tab already shows), big
       weekly changes in own-sd units, crowding flips.
     * Trend / momentum: label flips (trend or TM1 state changes), trend strength or momentum at own-history extremes, rare
       combinations (e.g. strong trend plus momentum turn), counts by asset class.
     * Technicals: indicators at own-history extremes per instrument (the tab's own indicator set and 4H frame), confluence of
       several extreme indicators on one instrument, fresh crosses that are rare for that instrument.
     * Countries: indicators whose latest print sits at an own-history extreme or moved most vs own history (use the comparisons
       the tab already computes: YoY, MoM, percentile, surprise where present). Never a raw level on its own (PM rule: every number
       has a comparison). India lines: read only, do not change the India publisher path.
     * Analogs: a small strip on closest-match QUALITY change: best-match distance now vs its own history, analog set turning over
       (new top analogs vs a week ago), and agreement/disagreement among the top analogs' forward paths changing. PERCEPTION only:
       no hit rates, no backtest claims on this tab (PM's words).
   - Site: one shared renderer site/attention-strip.js (+ small CSS), used by all five tabs: a compact strip at the top of the tab
     (collapsed by default to the top 5 rows on phones at 390 px, expandable to 10), each row = signal chip, label, score, pctl,
     reason, obs date; stale rows greyed with their age; clicking a row scrolls or filters to that item in the tab where the tab
     supports it. Reuse the Hybrid Attention Scanner styling so the desk looks consistent. Do not change share-link gating.

C. Desk-wide top 10 ("one answer").
   - attention/desk.py reads every tab's attention.json (the five above + hybrid's attention top rows + the extremes scanner rows +
     the angle-sweep moves rows where available), dedups the same instrument across sources (keep the highest score, list the other
     sources as "also flagged by"), caps any one tab at 4 of the 10, and writes desk_attention.json and desk_attention.txt (<= 2,500
     characters, dated, one line per row) to a new branch attention-data via a new workflow .github/workflows/attention.yml that runs
     after the morning data jobs and before 06:40 SGT (see desk-jobs-trigger.yml / desk-jobs-marker.yml for how the desk sequences
     jobs; add attention to that sequence rather than a bare cron if that is how the others do it). Also on demand (workflow_dispatch).
   - Takeaways read it: add a compact section to scripts/deskpack/deskpack.py (next free section letter; bounded size; prints the
     age and says STALE if > 30 h) and a line in scripts/bundle/bundle.py so all five Takeaways get the same top 10. Update
     docs/input_map.md (one row) and README sections that list data branches.
   - Optional small card on the Health tab or the top of the dashboard is NOT in scope; just the data + deskpack/bundle.

RULES
- Descriptive only: no buy/sell labels anywhere. A score says "unusual", never "trade".
- Every number has a comparison and an observation date; staleness visible.
- No raw vendor price series on public data branches (derived stats only, as the existing data branches do).
- Add fields only; never rename or change the meaning of existing published fields.
- Keep the jobs light (GitHub Actions minutes; this repo is public so they are free, but jobs must stay under their current timeouts).
- Tests: per tab a synthetic fixture + one real-data spot check (state the date); existing suites green before and after
  (pip holidays==0.111; jsdom for site render tests; `npx -y tsx --test supabase/functions/_shared/*.test.ts` only if you touch
  supabase, which you should not need to).
- No supabase/ changes, no SQL, no migrations.

BUDGET AND PARALLELISM
- Up to 120 subagents. Teams: A score library (+ red team on look-ahead and stale data), one builder + tester per tab (5), site UI
  (390 px phone width check), desk aggregator + deskpack/bundle, prior-art reader. Stop and deliver after 10 hours wall clock or when
  every item is done; commit intermediate work so an early stop loses little.

DELIVERY
- Draft PRs only, each under ~1,500 changed lines where possible: astra/c11-score (A + hybrid refactor + scanner/moves adapters),
  astra/c11-tabs-a (CFTC, Trend, Technicals), astra/c11-tabs-b (Countries, Analogs), astra/c11-site (shared strip + five tabs),
  astra/c11-desk (aggregator, workflow, deskpack, bundle, docs). State the merge order and dependencies between them.
- Do NOT mark ready, merge, push to main or data branches, deploy, change schedules outside the PR, or ask for logins/keys. This repo
  is PUBLIC: no positions, book levels, keys or private data.
- Final message: (1) PR table (branch, what it contains, tests, lines, merge order); (2) per tab: what "unusual" measures you used
  and why, and today's top 3 rows from a real-data run (with dates); (3) desk top 10 from a real-data run; (4) anything UNFINISHED
  with the reason.
