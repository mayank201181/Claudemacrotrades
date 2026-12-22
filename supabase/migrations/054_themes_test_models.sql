-- 054: Themes test, one page per model and day (owner's ask, 22 Dec 2026: Fable and Opus, old format next to new, for one day).
--
-- model 'fable' or 'opus' is that model's page in the new layout. model 'compare' is the day's list of stories with what each
-- of the four versions had. A page is written in parts to themes_test_load, checked against its md5, then put into themes_test.
-- Same rules as 053: owner sign-in only, content never in this public repo, neither book reads it. Safe to run twice.
alter table dash.themes_test add column if not exists model text not null default 'opus';
alter table dash.themes_test drop constraint if exists themes_test_model_check;
alter table dash.themes_test add constraint themes_test_model_check check (model in ('fable', 'opus', 'compare'));
alter table dash.themes_test drop constraint if exists themes_test_pkey;
alter table dash.themes_test add constraint themes_test_pkey primary key (d, model);

create table if not exists dash.themes_test_load (
  k    text not null,
  n    int  not null,
  body text not null,
  primary key (k, n)
);
alter table dash.themes_test_load enable row level security;
revoke all on dash.themes_test_load from public, anon, authenticated;

create or replace function public.dash_themes_test() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return coalesce((select jsonb_agg(payload || jsonb_build_object('d', d, 'model', model, 'built_at', built_at) order by d desc, model)
                   from dash.themes_test), '[]'::jsonb);
end $$;
revoke all on function public.dash_themes_test() from public, anon;
grant execute on function public.dash_themes_test() to authenticated;
