-- 056: more than one page a day from the same model, told apart by effort (owner's ask, 23 Dec 2026: on 24 Dec Opus 5.6
-- and Fable 5.2 each make a page at max and at high effort, to be read side by side).
--
-- It only adds; nothing is dropped. The pages move to a table whose key holds the effort: 'max', 'high', or '' for a page
-- that is not told apart. The two pages of 22 and 23 Dec are copied. dash.themes_test keeps its rows and is no longer read.
--   dash_theme_pages()          which pages there are, without the pages themselves
--   dash_theme_page(m, d, e)    one page
--   dash_theme_page(m, d)       the same for a copy of the app opened before this change: the first of max, high, ''
-- All three answer the signed-in owner only. No share link calls them.
-- The upload door is the one of 055 with the effort added, closed unless dash.themes_test_key holds a valid key; the old
-- door is shut. Safe to run twice.
create table if not exists dash.theme_pages (
  d        date not null,
  model    text not null check (model in ('fable', 'opus')),
  effort   text not null default '' check (effort in ('', 'high', 'max')),
  payload  jsonb not null check (jsonb_typeof(payload) = 'object'),
  built_at timestamptz not null default now(),
  primary key (d, model, effort)
);
alter table dash.theme_pages enable row level security;
revoke all on dash.theme_pages from public, anon, authenticated;

insert into dash.theme_pages (d, model, effort, payload, built_at)
select d, model, case when d = date '2026-12-23' then 'high' else '' end, payload, built_at
from dash.themes_test where model in ('fable', 'opus') and d <= date '2026-12-23'
on conflict do nothing;

create or replace function dash.effort_rank(e text) returns int language sql immutable as
$$ select case e when 'max' then 1 when 'high' then 2 else 3 end $$;
revoke all on function dash.effort_rank(text) from public, anon, authenticated;

create or replace function public.dash_theme_page_put(p_key text, p_d date, p_model text, p_effort text, p_md5 text, p_body text)
returns jsonb language plpgsql security definer set search_path = dash, public as $$
declare v jsonb;
begin
  if not exists (select 1 from dash.themes_test_key
                 where valid_till > now()
                   and key_sha256 = encode(sha256(convert_to(coalesce(p_key, ''), 'UTF8')), 'hex')) then
    raise exception 'not authorised';
  end if;
  if p_body is null or octet_length(p_body) > 2000000 then raise exception 'page missing or too large'; end if;
  if md5(p_body) is distinct from p_md5 then raise exception 'the page did not arrive whole (md5 differs)'; end if;
  v := p_body::jsonb;
  if jsonb_typeof(v) <> 'object' then raise exception 'a page is one JSON object'; end if;
  insert into dash.theme_pages (d, model, effort, payload) values (p_d, p_model, coalesce(p_effort, ''), v)
  on conflict (d, model, effort) do update set payload = excluded.payload, built_at = now();
  return jsonb_build_object('d', p_d, 'model', p_model, 'effort', coalesce(p_effort, ''), 'bytes', octet_length(p_body));
end $$;
revoke all on function public.dash_theme_page_put(text, date, text, text, text, text) from public, authenticated;
grant execute on function public.dash_theme_page_put(text, date, text, text, text, text) to anon;
revoke all on function public.dash_themes_test_put(text, date, text, text, text) from public, anon, authenticated;

create or replace function public.dash_theme_pages() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return coalesce((select jsonb_agg(jsonb_build_object('d', d, 'model', model, 'effort', effort, 'built_at', built_at)
                                    order by d desc, model, dash.effort_rank(effort)) from dash.theme_pages), '[]'::jsonb);
end $$;
revoke all on function public.dash_theme_pages() from public, anon;
grant execute on function public.dash_theme_pages() to authenticated;

create or replace function public.dash_theme_page(p_model text, p_d date, p_effort text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select payload || jsonb_build_object('d', d, 'model', model, 'effort', effort, 'built_at', built_at)
          from dash.theme_pages where model = p_model and d = p_d and effort = p_effort);
end $$;
revoke all on function public.dash_theme_page(text, date, text) from public, anon;
grant execute on function public.dash_theme_page(text, date, text) to authenticated;

create or replace function public.dash_theme_page(p_model text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select payload || jsonb_build_object('d', d, 'model', model, 'effort', effort, 'built_at', built_at)
          from dash.theme_pages where model = p_model and d = p_d order by dash.effort_rank(effort) limit 1);
end $$;
revoke all on function public.dash_theme_page(text, date) from public, anon;
grant execute on function public.dash_theme_page(text, date) to authenticated;
