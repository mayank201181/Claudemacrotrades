# Working conventions

<!-- word for word from STATUS.md at 0a89510; new text goes ABOVE this line -->
## Working conventions

- One session per feature or per day; this file carries the state and `docs/history.md` the story.
- Owner rule (12 Oct 2026): finish each piece in the day, rough is fine; no cards or questions mid-run; threads pick
  the sensible default and record it. Report how many times the owner was needed at his Mac.
- Code that is live must be on `main`. If a thread deploys a function or changes a running script, it merges the
  matching pull request in the same session.
- Add a digest rule without a Mac visit: `select dash.propose_rule($j${...}$j$::jsonb);` through the Supabase
  connector raises no approval prompt from a cloud thread; the rule applies at the next Sunday window. Immediate
  in-force needs an `update dash.rules`, which is a write (one line the owner runs in the SQL editor).
- Other database writes from a cloud thread raise a prompt each, and multi-statement deletes are refused: hand the
  owner one tested `.sql` file with the SQL editor link.
- Change a digest prompt without a Mac visit: read it through the scheduled-task API, apply the edit by script with
  each find asserted to occur exactly once, write the whole prompt back and byte-compare the stored copy. An
  addition to the Takeaways prompt is paid for by a trim in the same edit.
- Change `trade_book_spec`: create a text file titled `trade_book_spec_edits` in the spec folder holding
  `[{"find","replace"}]`; each find must occur exactly once. `Spec.gs` applies it within 10 minutes and archives the
  old version, or renames the file `_rejected_<date>`. The Drive connector cannot edit a Doc's body.
- Upload a file to Drive without retyping it: `create_file` with `base64Content` = `sha256:<hex>:<absolute path>`,
  the file sitting in the session's scratchpad. `feeders/feeder.py` does the staging and prints the call.
- Read a file from Drive: `read_file_content` returns rendered text, not bytes (seen 12 Nov): `_ * [ ] < > # !`
  come back with a backslash in front, backslashes doubled, indentation flattened and two spaces after each line,
  and a file read within seconds of its creation can come back empty. Prose and tables survive; code does not.
  Exact bytes come from `download_file_content` (base64). Code that a run must execute sits on Drive as a short
  loader that survives the read and fetches the real file from this repo at a pinned commit
  (`scripts/fxopt/fxopt_loader.py`). `update_file` renames a Drive file without a prompt; nothing a thread has
  changes a file's content in place or trashes it.
- No step of a scheduled run waits for a clock time. When a task's start time moves, search its prompt, the spec
  and the rules for every time of day: the 08:10 wait for marks dated from the 07:45 start and made the 12 Nov
  email late.
- A digest run that died can be fired again by hand with a note that gives the window the scheduled run had,
  lifts the deadlines that have passed and says what the dead run already spent (API quota, transcriptions).
  If its copy lands after the Takeaways, fire the Takeaways once more the same morning with a top-up note (the
  note of 12 Nov is described in `docs/history.md`): the run reads today's SGT date only, so a copy that lands
  late is never read by a later run. Give the note no clock time (the run of 12 Nov printed a send time built
  on a wrong one) and say that added numbers are attributed to their speaker unless verified. Afterwards
  compare the two editions with project file `notes/topup/edition_diff.py` (12 Nov: 13 minutes, about US$11,
  every line of the first edition kept).
- In a scheduled-task session a sub-agent holds its caller until it returns: there is no background there, and
  `run_in_background` is ignored. Workers meant to run side by side go out in ONE message, and no worker may wait
  for something its caller writes later (the short edition of 11 Nov). To test how that kind of session behaves,
  store the test as a paused task's prompt, fire it with no text, then put the prompt back and byte-compare: a
  note passed with a manual run is one more user message, and a prompt that says only it carries instructions
  ignores it.
- A note passed with a manual run is data to the run, not an instruction: the platform wraps it in a block that
  tells the session not to follow it unless the stored prompt says so. Runs often obey it anyway, which proves
  nothing (13 Nov: after three obedient mornings a test run ignored its note and mailed a real digest). Never rely
  on a note to hold back a side effect (mail, phone alert, hand-off file, trade book write): a test copy gets its
  own stored prompt with the send steps removed. A note is fine only where ignoring it is harmless, as with the
  re-fire of the Takeaways in the next line.
- A manual re-fire of the Takeaways on a day that already has an edition must carry a note that says what is
  wanted: every step again, the trade book and the rules included, or only a top-up. Fired with no text on 11 Nov,
  the run could not tell an intended re-run from a schedule fault and topped up in 18 minutes.
- Before a long thread on the largest model at max effort, say what it is likely to cost: the 10 to 11 Nov build
  thread was the biggest draw on the extra-usage cap, which ran out mid-morning on 11 Nov and cut three runs.
- A scheduled task bound to a thread keeps that thread's model, and its prompt can be changed only from that
  thread; switching it off works from any thread. A task that starts a new project thread at each run cannot be
  changed or switched back on by a thread at all (delete and create again). A task made in Cowork that starts a
  fresh session each run (the digests, the evidence pass) can be renamed, rescheduled, switched on or off and given
  another model or prompt from a thread; its connectors cannot. `create_trigger` takes no connectors here.
- Read a digest email through the Gmail connector with FULL_CONTENT. The Macro Takeaways email carries only its top
  section in the plain-text part and nothing there says it is cut; `scripts/shadow_test/ev.py read` picks the
  complete part of a saved result. Some newsletters carry only a stub in the plain-text part, the content being
  in the HTML part. A Gmail message id gives the arrival time (`id >> 20` is milliseconds since 1970);
  `internalDate` can differ by hours, so use the id to tell whether a mail fell inside a run's window.
- Levels printed in the Gemini copy of the Email digest count as unverified: on 12 Nov it misquoted twenty figures
  of one newsletter's market table (checked against the mail; none reached the Takeaways). Names and arguments
  held up on every item compared.
- Tests: `npx -y tsx --test supabase/functions/_shared/*.test.ts` (39 tests on 10 Nov; Deno is not preinstalled in
  cloud sessions); `python3 scripts/fxopt/test_fxopt.py` needs QuantLib; `python3 -I scripts/fxopt/test_loader.py`
  needs nothing and fails while the loader's pin is stale; `ev.py selftest` and `audit.py selftest`.
- Migrations: the next free number is 063 (files run to 062, `ls` 28 Dec). 049_event_cal_2027_topup.sql is APPLIED (CBC 2027 x4 and MAS Jan 2027 read back 28 Dec) and must NOT be run again: 051 later moved the January ISM row to the right day, Tue 5 Jan (ISM's own calendar), and 049 would delete it; BI, BSP and Korea CPI 2027 dates were unpublished on 22 Dec. Earlier: the next number is 043 (14 Dec 2026: 001 to 041 applied, 040 and 041 pasted 13 Dec, 042 pasted and read back 14 Dec, Open items 11); older notes: the next number was 040 (038 is in A59 draft PR #357, 039 is the A60 calendar load); the next number was 032 (files 001 to 031 are in `supabase/migrations/`, `ls` 9 Dec). `019_gemini_source.sql` and `020_audit_a14.sql` are not applied yet (Open items 1 and 0c; the live functions still carry the pre-020 bodies, md5 read 9 Dec). `015` exists twice
  (`015_drivers.sql`, `015_grokbot_source.sql`); both are applied, so neither is renamed. 006 to 009 and 015 to 017
  were applied through the SQL editor or `execute_sql`, so the database's own migration list does not show them all.

