-- 045: intraday top lists on Themes (16 Dec 2026, owner's ask in thread "Run macro top list twice daily").
-- The Pre-London 13:00 and Pre-New York 19:00 SGT top-list emails ("MACRO TOP LIST [PRE-LONDON ...]",
-- "[PRE-NEW YORK ...]") are stored as dash.feeds family 'intraday' (sources prelondon / preny) and shown on Themes
-- behind the owner-only "Pre-London / Pre-NY" button. Owner reads go through dash_feed_index / dash_feed (003),
-- which take any family behind dash.allowed(). The share RPCs (044) serve only 'grok' and 'takeaways', so no share
-- link can read this family. The whole-dashboard link (030, ?view=all) reads every feed family by design, this one too.
begin;
alter table dash.feeds drop constraint feeds_family_check;
alter table dash.feeds add constraint feeds_family_check
  check (family in ('youtube', 'podcast', 'grok', 'substack', 'takeaways', 'intraday'));
-- The Apps Script feeder's Gmail search for these emails (config feeds list; added once).
-- The sender filter is copied from the existing 'macro' spec so no address is written in this public repo.
update dash.config c
   set value = c.value || jsonb_build_array(jsonb_build_object(
         'key', 'toplist', 'match', '^MACRO TOP LIST \[PRE-',
         'query', split_part(m.spec->>'query', ' ', 1) || ' subject:"MACRO TOP LIST"'))
  from (select e as spec from dash.config, jsonb_array_elements(value) e
         where key = 'feeds' and e->>'key' = 'macro') m
 where c.key = 'feeds' and not c.value @> '[{"key": "toplist"}]'::jsonb;
commit;
