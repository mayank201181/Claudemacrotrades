-- 063: Grok's and Codex's News page on the dashboard (owner's ask, 28 Dec 2026, 09:55 SGT). Both write from the notes that
-- Hybrid is written from; the mails "ANTIGRAVITY THEMES [Grok writes] — <day>" and "ANTIGRAVITY THEMES [Codex writes]"
-- become the 'takeaways' sources grok_writer and codex_writer (feeds.ts). The names end in _writer, so dash.owner_source()
-- keeps them off every share link. "Opus max writes" (from 31 Dec) was known to feeds.ts but not yet looked for.
update dash.config c
   set value = (select jsonb_agg(case when e->>'key' = 'antigravity'
                  then e || jsonb_build_object('match', '^ANTIGRAVITY THEMES \[(Neon|(Neon|Opus|Opus max|Grok|Codex) writes)\]') else e end order by o)
                from jsonb_array_elements(c.value) with ordinality t(e, o))
 where c.key = 'feeds';
