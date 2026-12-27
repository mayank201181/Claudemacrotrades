-- 062: the lasting Themes tab (owner's ask, 27 Dec 2026, 09:03, 09:36 and 09:44 SGT): standing market debates, who stands
-- on each side, and the reasons they give. The page that was called Themes is now called News.
--
-- It only adds; nothing is dropped or changed. One row per day, so the page of any day can be compared with today's.
--   dash_debates()        the newest day. The signed-in owner only: no share link gets it, the whole-dashboard link included.
--   dash_debates_put(...) the upload door, for the daily program. It has a key of its own that opens nothing else and works
--                         only while dash.debates_key holds the key's SHA-256 with an end time in the future. The key is
--                         never in this repo. To close the door: delete that row.
-- Safe to run twice.
create table if not exists dash.debates (
  d        date primary key,
  payload  jsonb not null check (jsonb_typeof(payload) = 'object'),
  built_at timestamptz not null default now()
);
alter table dash.debates enable row level security;
revoke all on dash.debates from public, anon, authenticated;

create table if not exists dash.debates_key (
  id         int primary key default 1 check (id = 1),
  key_sha256 text not null check (key_sha256 ~ '^[0-9a-f]{64}$'),
  valid_till timestamptz not null
);
alter table dash.debates_key enable row level security;
revoke all on dash.debates_key from public, anon, authenticated;

create or replace function public.dash_debates_put(p_key text, p_d date, p_md5 text, p_body text)
returns jsonb language plpgsql security definer set search_path = dash, public as $$
declare v jsonb; n int;
begin
  if not exists (select 1 from dash.debates_key
                 where valid_till > now()
                   and key_sha256 = encode(sha256(convert_to(coalesce(p_key, ''), 'UTF8')), 'hex')) then
    raise exception 'not authorised';
  end if;
  if p_d is null or p_d not between current_date - 60 and current_date + 1 then raise exception 'the day is out of range'; end if;
  if p_body is null or octet_length(p_body) > 1500000 then raise exception 'page missing or too large'; end if;
  if md5(p_body) is distinct from p_md5 then raise exception 'the page did not arrive whole (md5 differs)'; end if;
  v := p_body::jsonb;
  if jsonb_typeof(v) <> 'object' or jsonb_typeof(v->'themes') is distinct from 'array' then raise exception 'a page is one JSON object with themes'; end if;
  n := jsonb_array_length(v->'themes');
  if n = 0 then raise exception 'a page needs at least one theme'; end if;
  insert into dash.debates (d, payload) values (p_d, v)
  on conflict (d) do update set payload = excluded.payload, built_at = now();
  return jsonb_build_object('d', p_d, 'themes', n, 'bytes', octet_length(p_body));
end $$;
revoke all on function public.dash_debates_put(text, date, text, text) from public, authenticated;
grant execute on function public.dash_debates_put(text, date, text, text) to anon;

create or replace function public.dash_debates() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() or coalesce(current_setting('dash.share_all', true), '') = 'on' then raise exception 'not authorised'; end if;
  return (select payload || jsonb_build_object('d', d, 'built_at', built_at) from dash.debates order by d desc limit 1);
end $$;
revoke all on function public.dash_debates() from public, anon;
grant execute on function public.dash_debates() to authenticated;
