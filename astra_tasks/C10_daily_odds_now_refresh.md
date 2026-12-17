C10 (18 Dec 2026, the PM's card "Seen, feed odds_now to both books"): DAILY REFRESH OF THE C09 ODDS_NOW SNAPSHOT

Goal. research/c09/odds_now.csv (branch astra/c09-confirm-leads, draft PR #660) is a one-off snapshot at the 16 Dec 2026
cut. Build a small, self-contained daily evaluator that recomputes the status of the SAME 20 frozen questions (fresh /
continuing / cooldown / inactive / unknown, with the analogue counts, cautions and stale flags) from public data as of the
latest close, and nothing else. No new conditions, no re-estimation of grades or lifts: those stay frozen from odds_map.csv.

Build (draft PR only, branch astra/c10-odds-refresh):
- Package under scripts/c09_odds/ (next to compact.py): refresh.py + the minimum code ported from research/c09 (snapshot.py,
  run_history.py, month_end.py, panels_b, signals, detail, release clocks) to evaluate the 20 questions. Inputs only from
  allowlisted public sources the C09 run used (FRED/ALFRED, Fed G.17/H.15, Treasury, Yahoo, EIA, Philadelphia Fed, OECD,
  ISM via the same source C08 used). Cache inputs in a data branch-friendly folder; total runtime under 10 minutes on a
  GitHub-hosted runner; requirements pinned in scripts/c09_odds/requirements.txt.
- Output: odds_now.csv with the same columns as research/c09/odds_now.csv, then run compact.py to produce odds_now.md.
- Acceptance test (must pass, in tests/): with inputs truncated at the 16 Dec 2026 cut, refresh.py reproduces
  research/c09/odds_now.csv exactly on id, status, switched_on, analogue counts and caution fields for all 20 rows. Also a
  test that a question whose market state turns off (e.g. SPX back within 10% of its high) flips from fresh to inactive.
- Do NOT write .github/workflows: Claude adds the job (it will publish to a public data branch and copy odds_now.md to
  the bundle). Describe the needed job steps in scripts/c09_odds/README.md.
Guardrails as AGENTS.md: draft PR only, never merge or mark ready, no positions or levels, no trade data.
Budget: Persistent, up to 20 agents, 4 hours.
