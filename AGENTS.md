# AGENTS.md

Guidance for code agents (Codex, Astra, Claude) working in this repository. Read `STATUS.md` first, then `README.md`.
"Open items N" means `docs/status/N.md`; open only the ones you need.

## Code Review Rules

Codex reviews pull requests here as an independent second check before merge. Flag only real P0/P1 problems: a bug
that would break a live job, corrupt stored data, leak data or a secret, or show a stale or wrong number as current.
Skip style, naming and refactor suggestions.

### What is live

These paths run in production; a change to them deserves a full review:

- `supabase/functions/` (edge functions `dash-ingest`, `dash-mark`, `dash-trend`, `dash-history`, `dash-gdelt` and
  `_shared/`). Deployed stubs import this code from raw.githubusercontent.com at a pinned commit.
- `supabase/migrations/` (run by hand in the Supabase SQL editor against schema `dash`).
- `site/` (Vercel app, reads only the `dash_*` RPCs and the data branches).
- `scripts/` (Apps Script feeders under `scripts/apps_script/`, and Python the scheduled tasks run).
- `.github/workflows/` and the data-job code they run (`hybrid/`, `drivers_live/`, `technicals/`, `vol/`,
  `cftc_live/`, `countries/`, `nextdays/`, `flowcal/`).

### Check for

- Public repo: no trade, theme, position or digest data, no tokens, keys or credentials, no personal details, in
  code, fixtures, comments or workflow logs.
- Data integrity in `dash-ingest`: an older copy must never overwrite a newer digest or trade book; one message is
  written in one transaction; parsers must not attach one card's levels to another card or instrument.
- Timeliness: FX closes are taken at 17:00 New York; dates are Singapore dates; any series older than the previous
  close must be shown as "stale by N days", never as current. A live quote must not overwrite a completed close.
- Migrations: safe to re-run (`if not exists`, `create or replace`), no destructive statement without a clear note,
  row-level security and grants kept on new tables and RPCs; share-link RPCs keep their key and name gates.
- Edge functions stay inside the 2 s CPU limit of the worker (a silent timeout is reported by cron as success).
- Workflows: no secret echoed to logs, data-only branches do not trigger Vercel deployments, pinned action versions.
- Trade maths: R, EV and option premium (premium = 1R) signs and units; long/short and NDF-to-spot shifts the right
  way round.
