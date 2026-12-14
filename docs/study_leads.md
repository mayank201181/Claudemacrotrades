# Study leads (R81)

Built 13 Dec 2026 on the owner's ask (thread "Turn study calls into trades"): every study and pattern call the desk
produces (desk study analogs, the extremes scanner, seasonal windows, CFTC extremes, the Gemini analog engine's
CONTRADICTIONS candidates, manual leads) goes into one daily file, and BOTH Macro Takeaways must test every lead. A
lead ends either as a card whose rationale names it ("[lead <id>, <source>]", after R66's basis sentence) or as a
TESTED line ending "[lead <id>]" with the reason it was not carded, so `dash.tested_ideas` (R78, migration 040) holds
the rejected ones and the January review can score each source. No new trade categories; duplicates across the two
books are fine; nothing changes the EV gate or any other rule.

| Piece | Where |
|---|---|
| Builder | `scripts/study_leads/build_leads.py` = project files `study_leads/build_leads.py` (keep identical). Standard library, no network, reads files, writes one file |
| Task | `trig_01SLK6skSFgVuKEKMFpUc4nB`, 06:31 SGT daily, fresh session (project thread), prompt `scripts/study_leads/study_leads_prompt.txt` |
| Output | Drive `study_leads_latest` (folder `1LLeu…`, a new file each day) + project files `study_leads/leads/study_leads_<date>.txt`, `study_leads/status.csv` |
| Manual leads | project files `study_leads/manual_leads.txt` (private): one line per lead, same columns plus status; a line with a generated id overrides its fields (kill levels for desk study calls), status KILLED/DROPPED/CLOSED removes it |
| Rule | R81, in force from the Mon 14 Dec 2026 editions (owner's yes 13 Dec), `supabase/rules/R81_study_leads.sql`, review 31 Jan 2027 |
| Tests | `python3 -I tests/test_study_leads.py` (synthetic inputs only) |

Inputs and what becomes a lead:

- `desk_study_log` (Drive, weekly desk study): every dated call except NO READ and STUDY lines, live until origin +
  the call's longest horizon; a later field "score: wrong" (or killed/stopped/closed) drops it. Log format from 20 Dec:
  `date | market | call | horizon | level at call | kill: <level or event> | why: <one line> | email line`
  (`docs/desk_study.md`); older lines without kill/why get them from the manual file.
- `extremes_latest` (06:10 feeder): section A verdict REVERTS (fade) or CONTINUES (with the move), kill at the file's
  20-day fade-path 95th percentile; section C crowded lines with a REVERTS or CONTINUES verdict. THIN and NO EDGE are
  never leads. Section B windows marked CLEARS PLACEBO are printed as SEASONAL CONTEXT (not leads, since 14 Dec: ten a
  day crowded the TESTED lines and none has a catalyst of its own) and joined to the reason of a lead on the same asset.
  Used only when built today.
- `gaid_analogs_current` (Gemini, ~04:00): each CONTRADICTIONS "CANDIDATE" line with its Direction, Structure and
  Invalidation; used only when its run_key is today's; numbers unverified (R64 point 2).
- Brandt study and Astra verdicts give no dated signals: the file says so; R79 (proposed) and R62's reference card
  carry them.

Ids: `DS-<origin>-<market>` desk study, `SC-<asset>-<dir>` scanner, `CF-` CFTC, `GA-<date>-<n>` Gemini,
manual ids are free (`MA-<date>-<asset>` suggested). Scanner and CFTC leads keep their first-seen date
through the previous day's file.

Checks: `study_leads/status.csv` shows each morning's build; the Takeaways footers print "Study leads: ...".

First morning, Mon 14 Dec 2026: the task built 19 leads at 06:31 SGT. Fable printed the STUDY LEADS line and footer, tested
all 19 (0 carded, 2 covered by P56/P43, 17 rejected) but folded 13 into "+13 more tested, in the file" (10 seasonal windows),
so only 6 reached `dash.tested_ideas`; hence seasonal windows became context the same day. Opus skipped R81 along with its
other MUST RUN reads (pricer, sweep): a run-wide time problem, not this rule.
