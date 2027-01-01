-- 076: the Recent view of the Themes tab (owner's ask, 1 Jan 2027, 22:41 SGT): the comments of the last month, by day and theme.
--
-- It only adds; nothing is dropped or changed. One row, replaced by each day's upload: the daily program rebuilds the whole month.
--   dash_debates_recent()        the signed-in owner only; no share link gets it, the whole-dashboard link included.
--   dash_debates_recent_put(...) the upload door, opened by the same key as dash_debates_put (062, dash.debates_key).
-- Safe to run twice.
create table if not exists dash.debates_recent (
  id       int primary key default 1 check (id = 1),
  d        date not null,
  payload  jsonb not null check (jsonb_typeof(payload) = 'object'),
  built_at timestamptz not null default now()
);
alter table dash.debates_recent enable row level security;
revoke all on dash.debates_recent from public, anon, authenticated;

create or replace function public.dash_debates_recent_put(p_key text, p_d date, p_md5 text, p_body text)
returns jsonb language plpgsql security definer set search_path = dash, public as $$
declare v jsonb;
begin
  if not exists (select 1 from dash.debates_key
                 where valid_till > now()
                   and key_sha256 = encode(sha256(convert_to(coalesce(p_key, ''), 'UTF8')), 'hex')) then
    raise exception 'not authorised';
  end if;
  if p_d is null or p_d not between current_date - 60 and current_date + 1 then raise exception 'the day is out of range'; end if;
  if p_body is null or octet_length(p_body) > 4000000 then raise exception 'page missing or too large'; end if;
  if md5(p_body) is distinct from p_md5 then raise exception 'the page did not arrive whole (md5 differs)'; end if;
  v := p_body::jsonb;
  if jsonb_typeof(v) <> 'object' or jsonb_typeof(v->'rows') is distinct from 'array' or jsonb_typeof(v->'old') is distinct from 'array' then
    raise exception 'a page is one JSON object with rows and old';
  end if;
  if exists (select 1 from dash.debates_recent where d > p_d) then raise exception 'a later day is already there'; end if;
  insert into dash.debates_recent (id, d, payload) values (1, p_d, v)
  on conflict (id) do update set d = excluded.d, payload = excluded.payload, built_at = now();
  return jsonb_build_object('d', p_d, 'comments', jsonb_array_length(v->'rows'), 'bytes', octet_length(p_body));
end $$;
revoke all on function public.dash_debates_recent_put(text, date, text, text) from public, authenticated;
grant execute on function public.dash_debates_recent_put(text, date, text, text) to anon;

create or replace function public.dash_debates_recent() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() or coalesce(current_setting('dash.share_all', true), '') = 'on' then raise exception 'not authorised'; end if;
  return (select payload || jsonb_build_object('d', d, 'built_at', built_at) from dash.debates_recent where id = 1);
end $$;
revoke all on function public.dash_debates_recent() from public, anon;
grant execute on function public.dash_debates_recent() to authenticated;
