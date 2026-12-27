# Inbox macro sweep (29 Nov 2026)

Owner's ask (thread "Have Takeaways scan the whole inbox"): every Macro Takeaways edition, Fable, Opus, Gemini Carbon,
Gemini Neon and Pipeline Neon, should go through all the email he received for anything macro-related, not only the
digest emails.

## What each edition read before

- Fable and Opus: only named inputs (digest emails, DESK INPUT, MSD brief, EconVitals, peer Takeaways, his replies);
  spec 1.4 excluded "any ordinary inbox mail". His other mail reached them second-hand through the ChatGPT Work and
  Gemini Email Digests, which do scan the whole inbox but as triage summaries (Gemini's printed levels have been wrong
  before). The Claude Email Digest has been off since the 13 Nov model test.
- Gemini Carbon and Neon, Pipeline Neon: the same digest emails.

## What runs now

- Task "Inbox macro sweep [Claude]" (`trig_01MHVCjekquBoCbYU8LG5ULc`, 06:02 SGT, a new project thread per run on the
  project's default model, resolves itself). Prompt: `scripts/inbox_sweep/sweep_prompt.txt` (keep identical; such a
  task cannot be edited, only deleted and re-created). It lists every received email of the last 25 hours or more in
  category slices (the Gmail connector returns at most 50 threads per search and no page token), triages by sender,
  subject and snippet, opens every mail with market content in full, and writes Drive `inbox_sweep_latest` (folder
  `1LLeu…`, a new file each day, run key `INBOXSWEEP-CLAUDE-<YYYYMMDD>`, first line `window_end_epoch=`). Private mail
  is counted, never described. The file stays on Drive only: it is not copied to project files or the repo.
- Fable and Opus: rule R49 (scope both): the file is the Claude copy of the Email feed, plus a late-mail check for mail
  after its cut-off; footer "Inbox sweep: ...".
- Gemini Carbon and Neon: a "NEW INPUT — INBOX SWEEP" paragraph appended to both prompts (built-in browser).
- Pipeline Neon: macro-pipeline-digest PR #6 (`inbox_sweep_doc_from_drive`, first among the written docs).

## Gotchas found

- Deleted mail counts (owner's words, 27 Dec 2026): every search passes `includeTrash: true`; without it the connector
  leaves the Trash out.
- `after:<epoch seconds>` returns nothing through the Gmail connector; use `newer_than:<d>d` and cut by message id
  (`int(id, 16) >> 20` = arrival milliseconds).
- search_threads returns at most 50 threads and never a page token here; the first test (one search) saw 22 of about
  100 received mails. Slices by category and size fix it.
