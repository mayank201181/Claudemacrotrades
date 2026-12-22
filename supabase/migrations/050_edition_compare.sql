-- 050: Fable against Opus, one comparison per morning (owner's ask, 22 Dec 2026; runs to 3 Jan 2027).
--
-- One row per day holds which themes and items are in the Fable Takeaways and not in the Opus one, and the reverse.
-- It is written by a scheduled Opus 5.6 run after both editions land, and read only by the Comparison button on Themes.
-- It is kept out of dash.feeds and dash.digests on purpose: both books and the sweeps read those, and neither book may
-- see the other's edition of the same day. Owner sign-in only, no share link. Safe to run twice.
create table if not exists dash.edition_compare (
  d        date primary key,
  payload  jsonb       not null check (jsonb_typeof(payload) = 'object'),
  built_at timestamptz not null default now()
);
alter table dash.edition_compare enable row level security;
revoke all on dash.edition_compare from public, anon, authenticated;

create or replace function public.dash_edition_compare() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return coalesce((select jsonb_agg(payload || jsonb_build_object('d', d, 'built_at', built_at) order by d desc)
                   from dash.edition_compare), '[]'::jsonb);
end $$;
revoke all on function public.dash_edition_compare() from public, anon;
grant execute on function public.dash_edition_compare() to authenticated;
