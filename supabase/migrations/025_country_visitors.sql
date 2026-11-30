-- Name gate on the Countries share link (/?view=countries), owner's ask 30 Nov 2026.
-- Not security: a visitor types a name once per device; the page logs it here so the owner sees who opened it.
create table if not exists dash.country_visitors (
  device_id  text primary key,
  name       text not null,
  first_seen timestamptz not null default now(),
  last_seen  timestamptz not null default now(),
  visits     integer not null default 1
);
alter table dash.country_visitors enable row level security;  -- no policies: only the functions below touch it

-- Called by the share page on every open. A repeat open within 30 minutes does not add a visit.
create or replace function public.dash_country_visit(p_name text, p_device text) returns void
language plpgsql volatile security definer set search_path = dash, public as $$
declare nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
begin
  if length(nm) < 1 or coalesce(length(p_device), 0) not between 16 and 64 then return; end if;
  insert into dash.country_visitors as v (device_id, name) values (p_device, nm)
  on conflict (device_id) do update
    set name = excluded.name,
        visits = v.visits + case when v.last_seen < now() - interval '30 minutes' then 1 else 0 end,
        last_seen = now();
end $$;

-- Owner only (signed-in allow-listed account): the visitor list for the app.
create or replace function public.dash_country_visitors() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('name', name, 'first', first_seen, 'last', last_seen, 'visits', visits)
            order by last_seen desc), '[]') from dash.country_visitors);
end $$;

revoke all on table dash.country_visitors from public, anon, authenticated;
grant execute on function public.dash_country_visit(text, text) to anon, authenticated;
revoke all on function public.dash_country_visitors() from public, anon;
grant execute on function public.dash_country_visitors() to authenticated;

select 'ok' as visitors_ready,
       (select count(*) from pg_proc where proname in ('dash_country_visit', 'dash_country_visitors')) as functions;
