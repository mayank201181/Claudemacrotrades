-- 053: Themes test, one day's items in the new Themes layout (owner's ask, 22 Dec 2026: "create a tab called themes test").
--
-- One row per day holds the whole page: every item with its age, its tags and its sources. It is written by hand in SQL while
-- the layout is on trial and read only by the Themes test tab. Its content never goes into this public repo.
-- It is kept out of dash.feeds and dash.digests on purpose: both books and the sweeps read those.
-- Owner sign-in only, no share link. Safe to run twice.
create table if not exists dash.themes_test (
  d        date primary key,
  payload  jsonb       not null check (jsonb_typeof(payload) = 'object'),
  built_at timestamptz not null default now()
);
alter table dash.themes_test enable row level security;
revoke all on dash.themes_test from public, anon, authenticated;

create or replace function public.dash_themes_test() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return coalesce((select jsonb_agg(payload || jsonb_build_object('d', d, 'built_at', built_at) order by d desc)
                   from dash.themes_test), '[]'::jsonb);
end $$;
revoke all on function public.dash_themes_test() from public, anon;
grant execute on function public.dash_themes_test() to authenticated;
