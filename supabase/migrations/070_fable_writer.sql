-- 070: a page by Fable 5.2 among the writers on one set of notes (owner's ask, 30 Dec 2026, 13:42 SGT, a one-day trial). The
-- mail "SIX WRITERS [Fable] — <day>" becomes the 'takeaways' source fable_writer (feeds.ts). Safe to run twice.
update dash.config c
   set value = (select jsonb_agg(case when e->>'key' = 'six_writers'
         then e || jsonb_build_object('match', '^SIX WRITERS \[(Grok|Codex|Neon|Carbon|Antigravity|Opus|Fable)\]') else e end order by n)
         from jsonb_array_elements(c.value) with ordinality x(e, n))
 where c.key = 'feeds';
