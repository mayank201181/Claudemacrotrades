-- 065: six writers on one set of notes, and all five readers on YouTube, Podcast and Substack (owner's ask, 28 Dec 2026,
-- 10:22 SGT). The mails "SIX WRITERS [Grok|Codex|Neon|Carbon|Antigravity|Opus] — <day>" become the 'takeaways' sources
-- <name>_writer (feeds.ts), which dash.owner_source() keeps off share links. Safe to run twice.
update dash.config c
   set value = c.value || jsonb_build_array(jsonb_build_object(
         'key', 'six_writers', 'match', '^SIX WRITERS \[(Grok|Codex|Neon|Carbon|Antigravity|Opus)\]',
         'query', split_part(m.spec->>'query', ' ', 1) || ' subject:"SIX WRITERS"'))
  from (select e as spec from dash.config, jsonb_array_elements(value) e where key = 'feeds' and e->>'key' = 'antigravity') m
 where c.key = 'feeds' and not c.value @> '[{"key": "six_writers"}]'::jsonb;
alter table dash.source_lists drop constraint if exists source_lists_family_check;
alter table dash.source_lists add constraint source_lists_family_check
  check (family ~ '^(youtube|podcast|substack)(_(grok|codex|carbon|neon))?$');
