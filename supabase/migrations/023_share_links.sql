-- Share link for the Themes tab: https://macro-desk-lake.vercel.app/?view=themes&k=<key>
-- No sign-in. The key lives only in dash.config (never in this public repo). Rotate it to revoke:
--   update dash.config set value = to_jsonb(replace(gen_random_uuid()::text, '-', '')) where key = 'share_themes_key';
-- Returns only what the Themes tab shows for Fable and Opus: 60 seconds, themes, radar, tape, ledger,
-- synthesis, stance shifts, odds board. Never the trade block, trade book, header or Gmail id.
insert into dash.config (key, value)
values ('share_themes_key', to_jsonb(replace(gen_random_uuid()::text, '-', '')))
on conflict (key) do nothing;

create or replace function dash.share_ok(p_k text) returns boolean
language sql stable security definer set search_path = dash, public as $$
  select coalesce(length(p_k) >= 24 and p_k = (select value #>> '{}' from dash.config where key = 'share_themes_key'), false);
$$;

create or replace function public.dash_share_index(p_k text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.share_ok(p_k) then raise exception 'not authorised'; end if;
  return jsonb_build_object(
    'digests', (select coalesce(jsonb_agg(jsonb_build_object('model', model, 'd', d, 'subject', subject, 'built', built,
                  'themes', (select jsonb_agg(jsonb_build_object('n', t->'n', 'title', t->'title', 'breadth', t->'breadth')) from jsonb_array_elements(themes) t))
                  order by d desc, model), '[]') from dash.digests where model in ('fable', 'opus')),
    'now', now());
end $$;

create or replace function public.dash_share_digest(p_k text, p_model text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.share_ok(p_k) then raise exception 'not authorised'; end if;
  return (select jsonb_build_object('model', g.model, 'd', g.d, 'subject', g.subject, 'built', g.built,
            'sixty', g.sixty, 'themes', g.themes,
            'sections', (select coalesce(jsonb_agg(s), '[]') from jsonb_array_elements(g.sections) s
                          where s->>'key' in ('sixty_intro', 'radar', 'tape', 'ledger', 'synthesis', 'stances', 'odds')
                             or coalesce(s->>'title', '') ~* 'ODDS BOARD'))
          from dash.digests g where g.model = p_model and g.model in ('fable', 'opus') and g.d = p_d);
end $$;

revoke all on function dash.share_ok(text) from public, anon, authenticated;
grant execute on function public.dash_share_index(text) to anon, authenticated;
grant execute on function public.dash_share_digest(text, text, date) to anon, authenticated;
