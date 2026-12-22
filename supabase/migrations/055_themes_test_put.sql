-- 055: an upload door for the Themes test tab (owner's ask, 22 Dec 2026: two pages and one list on the morning of 23 Dec).
--
-- A page is 100 to 300 KB, too much to pass through an SQL call by hand without risk. The door takes the file itself over
-- HTTPS, with the site's public key and an upload key. It is closed by default: it works only while dash.themes_test_key
-- holds the SHA-256 of that key with an end time in the future. The upload key is made for one morning, is never stored and
-- never in this repo. To open: insert or update the row in dash.themes_test_key. To close: delete it.
-- Replaces the staging table of 054, which nothing uses. Safe to run twice.
drop table if exists dash.themes_test_load;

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
