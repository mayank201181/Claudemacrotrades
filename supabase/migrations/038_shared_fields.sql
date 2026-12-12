-- A57-021. Limit both anonymous Themes projections to the same public metadata.
-- Reuse the card filter from 026. Owner reads and stored content are unchanged.
create or replace function dash.shared_theme_fields(t jsonb) returns jsonb
language sql immutable set search_path = pg_catalog, pg_temp as $$
  select jsonb_build_object(
    'n', case when jsonb_typeof(t->'n') = 'number' then t->'n' end,
    'title', coalesce(nullif(dash.share_strip(t->>'title'), ''), 'Theme'),
    'breadth', nullif(dash.share_strip(t->>'breadth'), ''))
$$;

revoke all on function dash.shared_theme_fields(jsonb) from public, anon, authenticated;

create or replace function public.dash_share_index(p_k text) returns jsonb
language plpgsql stable security definer set search_path = pg_catalog, pg_temp as $$
begin
  if not dash.share_ok(p_k) then raise exception 'not authorised'; end if;
  return jsonb_build_object(
    'digests', (select coalesce(jsonb_agg(jsonb_build_object(
        'model', g.model, 'd', g.d, 'subject', dash.share_strip(g.subject),
        'built', dash.share_strip(g.built),
        'themes', (select coalesce(jsonb_agg(dash.shared_theme_fields(t) order by o), '[]')
          from jsonb_array_elements(case when jsonb_typeof(g.themes)='array'
              then g.themes else '[]' end) with ordinality a(t,o)
          where jsonb_typeof(t)='object'))
        order by g.d desc, g.model), '[]')
      from dash.digests g where g.model in ('fable','opus')),
    'now', now());
end $$;

create or replace function public.dash_share_digest(p_k text, p_model text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = pg_catalog, pg_temp as $$
begin
  if not dash.share_ok(p_k) then raise exception 'not authorised'; end if;
  return (select jsonb_build_object(
    'model', g.model, 'd', g.d, 'subject', dash.share_strip(g.subject),
    'built', dash.share_strip(g.built),
    'sixty', (select coalesce(jsonb_agg(y order by o), '[]')
      from (select o, dash.share_strip(x #>> '{}') y
        from jsonb_array_elements(case when jsonb_typeof(g.sixty)='array'
          then g.sixty else '[]' end) with ordinality a(x,o)
        where jsonb_typeof(x)='string') clean where y <> ''),
    'themes', (select coalesce(jsonb_agg(
      dash.shared_theme_fields(t) || jsonb_build_object(
        'html', dash.share_strip(t->>'html'),
        'lean_html', dash.share_strip(t->>'lean_html')) order by o), '[]')
      from jsonb_array_elements(case when jsonb_typeof(g.themes)='array'
        then g.themes else '[]' end) with ordinality a(t,o)
      where jsonb_typeof(t)='object'),
    'sections', (select coalesce(jsonb_agg(jsonb_build_object(
        'key', case when s->>'key' = any(allowed) then s->>'key' else 'odds' end,
        'title', dash.share_strip(s->>'title'),
        'html', dash.share_strip(s->>'html')) order by o), '[]')
      from jsonb_array_elements(case when jsonb_typeof(g.sections)='array'
        then g.sections else '[]' end) with ordinality a(s,o)
      cross join (values (array['sixty_intro','radar','tape','ledger','synthesis','stances','odds'])) k(allowed)
      where s->>'key' = any(allowed) or s->>'title' ~* 'ODDS BOARD'))
    from dash.digests g
    where g.model=p_model and g.model in ('fable','opus') and g.d=p_d);
end $$;

revoke all on function public.dash_share_index(text) from public;
revoke all on function public.dash_share_digest(text, text, date) from public;
grant execute on function public.dash_share_index(text) to anon, authenticated;
grant execute on function public.dash_share_digest(text, text, date) to anon, authenticated;
