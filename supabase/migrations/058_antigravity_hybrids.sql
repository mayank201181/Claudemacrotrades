-- 058: the hybrid pages on the dashboard (owner's asks, 25 Dec 2026, 09:02 SGT: "can you wire those also into the dashboard",
-- and 09:05: "if you can put them all on the dashboard"). One model reads everything, another writes the page. The mails
-- "ANTIGRAVITY THEMES [Neon writes] — <day>", "ANTIGRAVITY THEMES [Opus writes]" and "GEMINI THEMES [Opus writes]" become the
-- 'takeaways' sources antigravity_neon_writer, antigravity_opus_writer and gemini_opus_writer (feeds.ts), three more buttons
-- on Themes > Gemini.
-- Share links keep what they had: the four functions below are unchanged except that they leave these sources out for
-- a visitor. The owner decides if that changes (docs/allowed.md, "Ask first").
begin;
update dash.config c
   set value = (select jsonb_agg(case when e->>'key' = 'antigravity'
                  then e || jsonb_build_object('match', '^ANTIGRAVITY THEMES \[(Neon|Neon writes|Opus writes)\]') else e end order by o)
                from jsonb_array_elements(c.value) with ordinality t(e, o))
 where c.key = 'feeds';
update dash.config c
   set value = c.value || jsonb_build_array(jsonb_build_object(
         'key', 'gemini_hybrid', 'match', '^GEMINI THEMES \[Opus writes\]',
         'query', split_part(m.spec->>'query', ' ', 1) || ' subject:"GEMINI THEMES"'))
  from (select e as spec from dash.config, jsonb_array_elements(value) e where key = 'feeds' and e->>'key' = 'antigravity') m
 where c.key = 'feeds' and not c.value @> '[{"key": "gemini_hybrid"}]'::jsonb;

create or replace function dash.owner_source(s text) returns boolean
language sql immutable set search_path = dash, public as $$ select coalesce(s ~ '_writer$', false) $$;
revoke all on function dash.owner_source(text) from public, anon, authenticated;

create or replace function public.dash_feed(p_family text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(to_jsonb(f) - 'stances' order by f.source, f.sent_at), '[]')
          from dash.feeds f where family = p_family and d = p_d
            and not (dash.owner_source(f.source) and coalesce(current_setting('dash.share_all', true), '') = 'on'));
end $$;

create or replace function public.dash_feed_index(p_family text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('d', d, 'sources', sources) order by d desc), '[]')
          from (select d, jsonb_agg(distinct source) sources from dash.feeds where family = p_family
                   and not (dash.owner_source(source) and coalesce(current_setting('dash.share_all', true), '') = 'on') group by d) x);
end $$;

create or replace function public.dash_share_feed_index(p_k text, p_family text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not ((p_family = 'grok' and dash.share_key_ok(p_k)) or (p_family = 'takeaways' and dash.th_pair_ok(p_k))) then
    raise exception 'not authorised';
  end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('d', d, 'sources', sources) order by d desc), '[]')
          from (select d, jsonb_agg(distinct source) sources from dash.feeds
                 where family = p_family and not dash.owner_source(source) group by d) x);
end $$;

create or replace function public.dash_share_feed(p_k text, p_family text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if p_family = 'grok' and dash.share_key_ok(p_k) then
    return (select coalesce(jsonb_agg(jsonb_build_object('family', f.family, 'source', f.source, 'd', f.d, 'subject', f.subject,
              'sent_at', f.sent_at, 'intro', f.intro, 'sections', f.sections) order by f.source, f.sent_at), '[]')
            from dash.feeds f where f.family = 'grok' and f.d = p_d);
  end if;
  if p_family = 'takeaways' and dash.th_pair_ok(p_k) then
    return (select coalesce(jsonb_agg(jsonb_build_object('family', f.family, 'source', f.source, 'd', f.d, 'subject', dash.share_strip_g(f.subject),
              'sent_at', f.sent_at, 'intro', null,
              'sections', (select coalesce(jsonb_agg(jsonb_build_object('title', dash.share_strip_g(s->>'title'), 'html', dash.share_strip_g(s->>'html')) order by o), '[]')
                           from jsonb_array_elements(case when jsonb_typeof(f.sections) = 'array' then f.sections else '[]' end) with ordinality e(s, o)
                           where coalesce(s->>'title', '') !~* 'TRADE BOOK|POSITIONS|PORTFOLIO|LEDGER'))
              order by f.source, f.sent_at), '[]')
            from dash.feeds f where f.family = 'takeaways' and f.d = p_d and not dash.owner_source(f.source));
  end if;
  raise exception 'not authorised';
end $$;
commit;
