-- Share link for the Grok tab (29 Nov 2026, owner's ask): https://macro-desk-lake.vercel.app/?view=grok&k=<key>
-- Same key as the Themes link (dash.config share_themes_key, never in this public repo); rotating it revokes both.
-- Returns only the Grok feed family, as the Grok tab shows it, without the Gmail id or stance text.
create or replace function public.dash_share_feed_index(p_k text, p_family text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.share_ok(p_k) or p_family is distinct from 'grok' then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('d', d, 'sources', sources) order by d desc), '[]')
          from (select d, jsonb_agg(distinct source) sources from dash.feeds where family = 'grok' group by d) x);
end $$;

create or replace function public.dash_share_feed(p_k text, p_family text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.share_ok(p_k) or p_family is distinct from 'grok' then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('family', f.family, 'source', f.source, 'd', f.d, 'subject', f.subject,
            'sent_at', f.sent_at, 'intro', f.intro, 'sections', f.sections) order by f.source, f.sent_at), '[]')
          from dash.feeds f where f.family = 'grok' and f.d = p_d);
end $$;

grant execute on function public.dash_share_feed_index(text, text) to anon, authenticated;
grant execute on function public.dash_share_feed(text, text, date) to anon, authenticated;

-- Check: both lines should say true.
select dash.share_ok((select value #>> '{}' from dash.config where key = 'share_themes_key')) as key_ok,
       jsonb_array_length(public.dash_share_feed_index((select value #>> '{}' from dash.config where key = 'share_themes_key'), 'grok')) > 0 as grok_ok;
