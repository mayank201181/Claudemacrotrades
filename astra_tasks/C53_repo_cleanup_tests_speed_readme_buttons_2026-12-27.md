# C53: dead code, tests, speed, README, buttons

Owner's ask, 27 Dec 2026: five housekeeping jobs on this repo and its dashboard. Read `STATUS.md`, `README.md`, `AGENTS.md`, `docs/verify.md`
and `docs/allowed.md` first. Work from today's `main`. This is a check and a proposal: **nothing live changes**.

## Hard limits
- Do NOT delete, move or rename any existing file. Do NOT change behaviour in `site/`, `supabase/`, `scripts/`, `.github/workflows/` or a data-job folder.
  Page fixes and speed fixes are written up with a ready diff, never applied to a branch meant for merging.
- Do not mark ready, merge, push to `main` or a data branch, run or re-run workflows, run SQL, or ask for a login, key or network change.
- Public repo: no trade, theme, digest or position data, no names from emails, no keys. Test fixtures are made up, and look made up.
- Stage files by name. Never commit `node_modules`, downloads or browser traces.

## Output: three draft PRs against main
1. `astra/c53-report`: only new files under `research/c53/`: `summary.md` (one page, plain English), `dead.csv`, `dead.md`, `speed.md`, `buttons.csv`, `buttons.md`, `completeness.md`, and
   the small scripts that made them.
2. `astra/c53-tests`: only new test files and made-up fixtures.
3. `astra/c53-readme`: only `README.md` and new files under `docs/`.

## 1. Dead files and unused code
Whole repo, every tracked file and every function, CSS rule, RPC, SQL function, workflow and npm or pip dependency.
- Columns: path, kind (file / function / CSS / RPC / workflow / dependency), size, last commit date, why it looks dead, every place searched, what would break if wrong,
  verdict, confidence.
- Verdicts: `SAFE` (no reference anywhere and a removal test passes), `CHECK OUTSIDE` (nothing in the repo uses it, but something outside may), `KEEP` (looks dead, is not; say why).
- Things outside the repo that use it: deployed Supabase stubs import code from raw.githubusercontent.com at a PINNED commit; scheduled tasks run copies of `scripts/` from a private
  folder or fetch raw files by path; Apps Script files are pasted into Google by hand; `site/` files are loaded lazily by name built at run time; `dash.*` functions are called by pg_cron,
  by scheduled tasks and by share links. You cannot see these. So anything reachable by one of those routes is `CHECK OUTSIDE`, never `SAFE`.
- Paused is not dead: read the paused and off-on-purpose items in `STATUS.md`. Migrations and `docs/history.md` are records: `KEEP`.
- Removal test: in a scratch worktree remove the `SAFE` set, run the full Python, Node and TypeScript suites and open every tab in a local browser. Report the counts before and after.
- Look also at: files tracked by mistake, the same code in two places, files that differ only slightly, old branches (list only; group them by merged, closed, open).

## 2. Tests for the riskiest feature
- Rank the five riskiest features by evidence: what is damaged if it breaks (stored data lost or a wrong number shown as current is worst), how often it changed or broke
  (`docs/history.md`, git log), how thin its tests are (measure line and branch coverage). Show the table, choose number one, say why.
- Write characterisation tests for it: they pin what the code does TODAY. Cover: normal input, an older copy arriving after a newer one, the same message twice, a cut-off or empty message, a missing field, wrong
  order, one card's levels beside another's, dates across midnight Singapore and New York, a failure half way through a write.
- A test that shows a real bug stays in the PR marked as an expected failure with a plain note, and the bug is listed first in `summary.md`. Do not fix it.
- Prove that the tests bite: make at least 15 small deliberate breaks in the code, one at a time in a scratch copy, and list which the new tests catch and which the old ones already caught.
- Tests run offline, in under two minutes, with the runners the repo already uses. Give the exact command.

## 3. The slowest part, and three simple fixes
- Measure, do not guess. Serve `site/` locally with made-up RPC answers and the public data branches as they are. For first load and for each tab: requests, bytes over the wire and unpacked, time to first
  content, main-thread time, longest task. Phone (390 px, 4x CPU slowdown, 10 Mbit/s, 150 ms delay) and desktop, five runs each, medians and range, cold and warm cache.
- Also the slowest scheduled workflows, from the public Actions history of the last 14 days: median and worst time per workflow and which step takes it.
- Name the ONE slowest part a person feels. Then exactly three simple fixes, each: what, the diff, the time saved MEASURED by applying it in a scratch copy, the risk, how to undo. No framework change and no build step.

## 4. A clean README
- Rewrite `README.md` for someone who returns after six months: what this is, a small picture of how data flows, where each thing lives, how a day runs, how to run it and test it locally, how to change something safely,
  what to do when it breaks, where to read more. Under 200 lines. Plain English.
- Nothing is lost: every fact in today's README goes to the right page under `docs/` (a new page if none fits). Give `docs/readme_map.md`: each old paragraph and where it now lives. Check each fact against the code; mark
  what is out of date and correct it with the evidence.
- Do not edit `STATUS.md` (many threads write to it). In the report, propose how to bring it back to the 200 lines it asks of itself, with a list of what would move where.
- Every command in the new README must have been run by you, and every link and path checked by a script.

## 5. Every form and button
- List every button, link, form, select, toggle, sort header, chip, keyboard shortcut and share-link view on every tab, sub-tab and gate, by walking the page in a browser with made-up data, at 390 px and 1280 px,
  and by reading the code for the ones that only appear in some states. Give the count found by each route and explain the gap.
- For each: does it work; does it lead anywhere real (check internal targets; check external addresses with one polite request, and keep "blocked for robots" apart from "broken"); what happens when the call behind it
  fails, times out, is refused (401, 403), returns nothing or returns bad JSON; is there a message a person would understand; can it be pressed twice; does it stay stuck on "Loading"; is it reachable by keyboard and labelled.
- `buttons.csv` one row per control with the result of each check. `buttons.md`: faults only, worst first, each with how to repeat it, a screenshot name, and a ready diff of the fix with its message text in plain English.
- Login, name gate and access-code gate matter most: a wrong password, a wrong code, no network, an expired session.

## Way of working
Up to 20 agents, hard stop 3 hours, finish earlier if done. Prove each job on one small case first, then widen. Push early to the draft PRs. A second agent that has not seen the first one's work re-checks every `SAFE` row,
every fault in `buttons.md` and the three speed numbers. Report disagreements. `completeness.md` lists every item of this brief as done, partial (why) or not done (why).
