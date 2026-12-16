-- Gemini on the Themes-only code link (16 Dec 2026, owner's ask): ?view=th&k=<key> now also shows the Gemini model
-- button on Themes (Carbon, Neon, Pipeline Neon editions from dash.feeds family 'takeaways').
-- Only an approved Themes-code device ('<share_th_key>.<device>', migration 043) reads 'takeaways'; the open
-- share_themes_key link stays Grok-only, as before. What the visitor gets, per edition: the 60 seconds, themes, tape,
-- radar, synthesis and open questions, each run through dash.share_strip_g (drops sentences naming cards, R, EV,
-- entry/stop/target, "the book"). Whole sections titled TRADE BOOK, POSITIONS, PORTFOLIO or LEDGER (book P&L) are
-- left out, and so is the email intro; section titles and the subject go through the same filter. Gemini also names structural cards Sxx: dash.share_strip_g rewrites those ids
-- to a Pxx-shaped marker first, so dash.share_strip drops their sentences too (Codex P1 on PR #572).
begin;

create or replace function dash.share_strip_g(h text) returns text
language sql immutable set search_path = dash, public as $$
  select dash.share_strip(regexp_replace(h, '\mS[0-9]{1,3}\M', 'P0', 'g'));
$$;

create or replace function dash.th_pair_ok(p_k text) returns boolean
language sql stable security definer set search_path = dash, public as $$
  select coalesce(p_k ~ '^[0-9a-f]{24,64}\.[0-9A-Za-z]{24,64}$'
    and dash.th_key_ok(split_part(p_k, '.', 1))
    and exists (select 1 from dash.trade_access where id = md5('th:' || split_part(p_k, '.', 2)) and state = 'approved'), false);
$$;

create or replace function public.dash_share_feed_index(p_k text, p_family text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not ((p_family = 'grok' and dash.share_key_ok(p_k)) or (p_family = 'takeaways' and dash.th_pair_ok(p_k))) then
    raise exception 'not authorised';
  end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('d', d, 'sources', sources) order by d desc), '[]')
          from (select d, jsonb_agg(distinct source) sources from dash.feeds where family = p_family group by d) x);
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
            from dash.feeds f where f.family = 'takeaways' and f.d = p_d);
  end if;
  raise exception 'not authorised';
end $$;

revoke all on function dash.th_pair_ok(text) from public, anon, authenticated;
revoke all on function dash.share_strip_g(text) from public, anon, authenticated;
grant execute on function public.dash_share_feed_index(text, text) to anon, authenticated;
grant execute on function public.dash_share_feed(text, text, date) to anon, authenticated;

commit;
