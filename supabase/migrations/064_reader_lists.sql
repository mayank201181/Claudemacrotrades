-- 064: Grok's and Codex's own notes on the night's shows, a button each on YouTube and Podcast (owner's ask, 28 Dec 2026,
-- 10:08 SGT). They are lists like Antigravity's (059), under the names youtube_grok, podcast_grok, youtube_codex and
-- podcast_codex, through the same door with the same key. Owner sign-in only, as before. Safe to run twice.
alter table dash.source_lists drop constraint if exists source_lists_family_check;
alter table dash.source_lists add constraint source_lists_family_check
  check (family ~ '^(youtube|podcast|substack)(_(grok|codex))?$');
