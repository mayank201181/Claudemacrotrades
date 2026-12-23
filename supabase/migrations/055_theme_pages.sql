-- 055: the new-format pages stand in the Fable and Opus buttons on Themes (owner's asks, 22 and 23 Dec 2026).
--
-- Replaces the first text of 055 (merged as 055_themes_test_put.sql, never applied). It only adds; nothing is dropped.
-- Pages stay in dash.themes_test, one per model and day (migrations 053 and 054): 'fable' and 'opus'.
--   dash_theme_pages()       which model has a page for which day, without the pages (a page is 100 to 400 KB)
--   dash_theme_page(m, d)    one page
-- Both answer the signed-in owner only. No share link calls them. dash_themes_test() of 053 stays until the test tab is gone.
--
-- The upload door: a page is too large to pass through an SQL call by hand without risk, so the door takes the file itself
-- over HTTPS, with the site's public key and an upload key. It is closed by default: it works only while
-- dash.themes_test_key holds the SHA-256 of that key with an end time in the future. The upload key is never in this repo.
-- To open: insert or update the row in dash.themes_test_key. To close: delete it. Safe to run twice.
create table if not exists dash.themes_test_key (
  id         int primary key default 1 check (id = 1),
  key_sha256 text not null check (key_sha256 ~ '^[0-9a-f]{64}$'),
  valid_till timestamptz not null
);
alter table dash.themes_test_key enable row level security;
revoke all on dash.themes_test_key from public, anon, authenticated;

create or replace function public.dash_themes_test_put(p_key text, p_d date, p_model text, p_md5 text, p_body text)
returns jsonb language plpgsql security definer set search_path = dash, public as $$
declare v jsonb;
begin
  if not exists (select 1 from dash.themes_test_key
                 where valid_till > now()
                   and key_sha256 = encode(sha256(convert_to(coalesce(p_key, ''), 'UTF8')), 'hex')) then
    raise exception 'not authorised';
  end if;
  if octet_length(p_body) > 2000000 then raise exception 'page too large'; end if;
  if md5(p_body) is distinct from p_md5 then raise exception 'the page did not arrive whole (md5 differs)'; end if;
  v := p_body::jsonb;
  if jsonb_typeof(v) <> 'object' then raise exception 'a page is one JSON object'; end if;
  insert into dash.themes_test (d, model, payload) values (p_d, p_model, v)
  on conflict (d, model) do update set payload = excluded.payload, built_at = now();
  return jsonb_build_object('d', p_d, 'model', p_model, 'bytes', octet_length(p_body));
end $$;
revoke all on function public.dash_themes_test_put(text, date, text, text, text) from public, authenticated;
grant execute on function public.dash_themes_test_put(text, date, text, text, text) to anon;

create or replace function public.dash_theme_pages() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return coalesce((select jsonb_agg(jsonb_build_object('d', d, 'model', model, 'built_at', built_at) order by d desc, model)
                   from dash.themes_test where model in ('fable', 'opus')), '[]'::jsonb);
end $$;
revoke all on function public.dash_theme_pages() from public, anon;
grant execute on function public.dash_theme_pages() to authenticated;

create or replace function public.dash_theme_page(p_model text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select payload || jsonb_build_object('d', d, 'model', model, 'built_at', built_at)
          from dash.themes_test where model = p_model and d = p_d and model in ('fable', 'opus'));
end $$;
revoke all on function public.dash_theme_page(text, date) from public, anon;
grant execute on function public.dash_theme_page(text, date) to authenticated;
