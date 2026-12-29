# C59 · Cut STATUS.md to one short page

Owner's yes, 29 Dec 2026, 07:49 SGT: STATUS.md becomes one short page that holds what is live, what is open and the
owner's standing decisions. Everything else moves word for word into an archive that is opened only when needed.

Work on branch `claude/project-thread-pxlzb1`, not on `main`: `git fetch origin claude/project-thread-pxlzb1` and check
it out. The word-for-word move is already done there by a script: `docs/status/<number>.md` holds each open item, and
`docs/status/{header,where,what_runs,rules_in_force,trade_book_spec,decisions,guardrails,working_conventions}.md` the
other sections. DO NOT edit any file under `docs/status/` except the new index named below, and touch no code.

This is a public repository: no trade, position, theme or digest data, no tokens, no personal details.

## Write two files

**1. `STATUS.md`, replaced.** At most 200 lines and 25,000 characters; shorter is better. Plain words, SGT times. Sections,
in this order:

1. `# Macro Desk — status`, then three to five lines: what the page is, "Open items N" anywhere (code, notes, tasks, old
   pull requests) means `docs/status/N.md`, index in `docs/status/README.md`, and the rule for new entries:
   - Detail of an item goes into `docs/status/N.md`, above the word-for-word line. A new item takes the next free number
     and its own file, plus one line in the index.
   - This page gets a line only for something live, open or decided, one line each, and the line is removed or changed
     when that ends. No "Last updated" log here.
   - Decisions: one line at the top of `docs/status/decisions.md`; here only if it is a standing rule still in force.
   - Changes to what runs: `docs/status/what_runs.md`, and here if the short table changes.
2. `## What is live`: a compact table of the pieces that run NOW (morning pages and their writers and readers, feeders,
   dashboard, database functions with version and pinned commit, scheduled jobs), with time and state, and separately what
   is paused or off ON PURPOSE with the date and, where known, until when.
3. `## Open`: every item that still waits for something: a build, a check, a date, the owner's answer. One line each: number,
   what is open, what or whom it waits for, date. Items waiting for the owner first. Sort the rest by date.
4. `## Standing decisions and rules`: the owner's decisions still in force, one line each with date, grouped (what the desk
   is for, news and themes, trades, models and usage, email, code and pull requests, privacy). Include guardrails and the
   working conventions a thread needs every day; link the rest.
5. `## Where to look`: a few links (`README.md`, `docs/status/`, `docs/history.md`, `docs/verify.md`, `docs/allowed.md`).

**2. `docs/status/README.md`, new index.** One table row per number (0, 0b, 0c, 1, 1a, 1b, 2 ... 158): link to the file, short
title, state (`open`, `live`, `off`, `closed`), one short remark. Then the section files.

## How to judge

- Read every file under `docs/status/` to the end. Do not sample. Later text wins over earlier text, and an item can be
  overtaken by another one: follow it. Many entries are out of date: a "CHECK Thu 10 Dec" whose result is recorded, or whose
  subject was later switched off, is not open. The old Takeaways emails stopped on 23 Dec, new trades are paused since
  22 Dec and trade upkeep since 27 Dec, so checks that only concern those are not open; the pauses themselves belong under
  "paused on purpose".
- A date that has passed with no recorded result, on something still live: list it as open and say "no result recorded".
- Check against the repository where you can: files, workflows and their schedules, merged pull requests, pinned commits.
- When two places disagree and you cannot settle it, list it in the report. Never guess, and never invent a number, date or
  commit: each fact on the page must stand in `docs/status/` or in the repository.
- Do not add a rule of your own. Quote a decision's sense exactly; keep its date.

## Report

`research/c59/report.md`, at most 150 lines: (a) every item you put under Open with the file and the words that show it is
open; (b) every item that LOOKS open in the old text and that you closed, with the reason; (c) contradictions you could not
settle; (d) facts on the page that need a check against the live system (Supabase, scheduled tasks), as a list.

Commit to a new branch `astra/c59-short-status-20261229` that starts from `claude/project-thread-pxlzb1`, push it, open a draft
pull request against `claude/project-thread-pxlzb1` titled `C59 | Short STATUS page and index`. Do not merge.
