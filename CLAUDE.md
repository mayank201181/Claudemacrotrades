# Claudemacrotrades

Start every session by reading `STATUS.md` (current state, open items, decisions), then `README.md`.
"Open items N" anywhere means `docs/status/N.md`; open only the ones you need.
Before ending a session, write what changed at the top of `docs/status/N.md` (a new item: next free number, own file,
one line in `docs/status/README.md`). `STATUS.md` stays one short page: one line for what is live, open or decided, changed
or removed when it ends, never a log.
Merge your own `STATUS.md` or docs-only pull request before the session ends; an open one is how this file went
stale in October 2026. Code that is deployed or running must be on `main` in the same session. A pull request that
would change something live and has not been deployed stays open, and is listed under Open items in `STATUS.md`.

- Branch from `main`.
- Before calling a live change or a morning run done, pass `docs/verify.md`. What needs no asking, and what does:
  `docs/allowed.md`.
- This repo is public: never commit trade, theme or digest data, or tokens.
- Self-written limits (owner's card yes, 24 Dec 2026, 21:52 SGT): a new limit on the work (never, ask first, skip, cap,
  leave out, low weight) goes into a repo file, memory, spec, prompt or `dash.rules` only with the owner's words or yes
  and the date beside it. Without them, propose it to him and carry on with the work he asked for.
- If you skipped, narrowed or declined any part of an ask, say so in the first lines of the reply, with the reason.
  These two lines do not touch the platform's own safety checks or the data and secrets rules above.
- Second review by Codex (owner's yes, 13 Dec 2026): before merging a pull request that touches live code
  (`supabase/`, `site/`, `scripts/`, `.github/workflows/`, or the data-job folders listed in `AGENTS.md`), post a PR
  comment `@codex review` (with the Claude Code footer) and wait for the `chatgpt-codex-connector` bot: a 👍 or
  "Didn't find any major issues" means clear; P0/P1 review comments must be fixed, or answered in the PR with the
  reason, before merge. It usually answers within a few minutes; if nothing comes in 20 minutes, merge and say so in
  `STATUS.md`. Docs-only and `STATUS.md` PRs skip it. Review rules for Codex live in `AGENTS.md`.
