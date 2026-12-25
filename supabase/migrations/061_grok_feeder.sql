-- 061: Grok's daytime mails now come from scripts/apps_script/Grok.gs (every 5 minutes; owner's ask 25 Dec 2026, 18:28 SGT),
-- so the 10-minute feeder stops searching for them too. Apply only once Grok.gs is running.
-- Undo: run the last statement of 060 again.
update dash.config c
   set value = (select jsonb_agg(e order by n) from jsonb_array_elements(c.value) with ordinality x(e, n) where e->>'key' <> 'grok_live')
 where c.key = 'feeds' and c.value @> '[{"key": "grok_live"}]'::jsonb;
