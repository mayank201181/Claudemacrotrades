-- 046: Deep dives tab (17 Dec 2026, owner's ask in thread "Add Deep dives tab and highlight formatting").
-- The Mon/Thu 16:37 SGT deep dive emails ("DEEP DIVE — <subject>: <lean> [Opus 5.5]") are stored as dash.feeds
-- family 'deepdive' (dated by the SGT send day) and shown on their own tab, newest first. Owner reads go through
-- dash_feed_index / dash_feed (003), which take any family behind dash.allowed(). The share RPCs (044) serve only
-- 'grok' and 'takeaways', so no share link can read this family; ?view=all (030) reads every family by design.
-- A new feeder key starts with a full backfill (Code.gs: no backfilled_deepdive property yet), so the 14 and 17 Dec
-- emails load on the next 10-minute run.
begin;
alter table dash.feeds drop constraint feeds_family_check;
alter table dash.feeds add constraint feeds_family_check
  check (family in ('youtube', 'podcast', 'grok', 'substack', 'takeaways', 'intraday', 'deepdive'));
-- The sender filter is copied from the existing 'macro' spec so no address is written in this public repo.
update dash.config c
   set value = c.value || jsonb_build_array(jsonb_build_object(
         'key', 'deepdive', 'match', '^DEEP DIVE\b',
         'query', split_part(m.spec->>'query', ' ', 1) || ' subject:"DEEP DIVE"'))
  from (select e as spec from dash.config, jsonb_array_elements(value) e
         where key = 'feeds' and e->>'key' = 'macro') m
 where c.key = 'feeds' and not c.value @> '[{"key": "deepdive"}]'::jsonb;
commit;
