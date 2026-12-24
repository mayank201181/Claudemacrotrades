-- 057: Neon run wholly on Google Antigravity (owner's ask, 24 Dec 2026, 23:13 SGT: "the full should be deployed to
-- dashboard as antigravity neon"). The mails "ANTIGRAVITY THEMES [Neon] — <day>" are stored as dash.feeds family
-- 'takeaways', source 'antigravity_neon' (feeds.ts) and show as a fourth button on Themes > Gemini. When the page is too
-- long for the mail, the feeder takes the attached *_full.html instead of the mail body (Code.gs bodyOf_, R97).
-- Who can read it is unchanged: the same people who read the other Gemini editions.
begin;
-- The sender filter is copied from the existing 'macro' spec so no address is written in this public repo.
update dash.config c
   set value = c.value || jsonb_build_array(jsonb_build_object(
         'key', 'antigravity', 'match', '^ANTIGRAVITY THEMES \[Neon\]',
         'query', split_part(m.spec->>'query', ' ', 1) || ' subject:"ANTIGRAVITY THEMES"'))
  from (select e as spec from dash.config, jsonb_array_elements(value) e
         where key = 'feeds' and e->>'key' = 'macro') m
 where c.key = 'feeds' and not c.value @> '[{"key": "antigravity"}]'::jsonb;
commit;
