# Claudemacrotrades

Start every session by reading `STATUS.md` (current state, open items, decisions), then `README.md`.
Before ending a session, update `STATUS.md` with what changed and what is still open.
Merge your own `STATUS.md` or docs-only pull request before the session ends; an open one is how this file went
stale in October 2026. Code that is deployed or running must be on `main` in the same session. A pull request that
would change something live and has not been deployed stays open, and is listed under Open items in `STATUS.md`.

- Branch from `main`.
- Before calling a live change or a morning run done, pass `docs/verify.md`. What needs no asking, and what does:
  `docs/allowed.md`.
- This repo is public: never commit trade, theme or digest data, or tokens.
- Second review by Codex (owner's yes, 13 Dec 2026): before merging a pull request that touches live code
  (`supabase/`, `site/`, `scripts/`, `.github/workflows/`, or the data-job folders listed in `AGENTS.md`), post a PR
  comment `@codex review` (with the Claude Code footer) and wait for the `chatgpt-codex-connector` bot: a 👍 or
  "Didn't find any major issues" means clear; P0/P1 review comments must be fixed, or answered in the PR with the
  reason, before merge. It usually answers within a few minutes; if nothing comes in 20 minutes, merge and say so in
  `STATUS.md`. Docs-only and `STATUS.md` PRs skip it. Review rules for Codex live in `AGENTS.md`.
