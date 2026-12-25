-- 059: Antigravity's own summaries as a third button on the YouTube, Podcast and Substack tabs (owner's ask, 25 Dec 2026, 17:30 SGT).
--
-- It only adds; nothing is dropped or changed. One list per day and tab: the one or two sentences that Antigravity's readers
-- write about each show or newsletter, grouped by theme by code.
--   dash_source_lists()            which lists there are, without the lists themselves
--   dash_source_list(family, d)    one list
-- Both answer the signed-in owner only. No share link calls them, and dash_feed does not know the lists.
--   dash_source_list_put(...)      the upload door, for the daily program. It has a key of its own that opens nothing else and
--                                  works only while dash.source_lists_key holds the key's SHA-256 with an end time in the
--                                  future. The key is never in this repo. To close the door: delete that row.
-- Safe to run twice.
create table if not exists dash.source_lists (
  d        date not null,
  family   text not null check (family in ('youtube', 'podcast', 'substack')),
  payload  jsonb not null check (jsonb_typeof(payload) = 'object'),
  built_at timestamptz not null default now(),
  primary key (d, family)
);
alter table dash.source_lists enable row level security;
revoke all on dash.source_lists from public, anon, authenticated;

create table if not exists dash.source_lists_key (
  id         int primary key default 1 check (id = 1),
  key_sha256 text not null check (key_sha256 ~ '^[0-9a-f]{64}$'),
  valid_till timestamptz not null
);
alter table dash.source_lists_key enable row level security;
revoke all on dash.source_lists_key from public, anon, authenticated;

create or replace function public.dash_source_list_put(p_key text, p_d date, p_family text, p_md5 text, p_body text)
returns jsonb language plpgsql security definer set search_path = dash, public as $$
declare v jsonb;
begin
  if not exists (select 1 from dash.source_lists_key
                 where valid_till > now()
                   and key_sha256 = encode(sha256(convert_to(coalesce(p_key, ''), 'UTF8')), 'hex')) then
    raise exception 'not authorised';
  end if;
  if p_d is null or p_d not between current_date - 60 and current_date + 1 then raise exception 'the day is out of range'; end if;
  if p_body is null or octet_length(p_body) > 1500000 then raise exception 'list missing or too large'; end if;
  if md5(p_body) is distinct from p_md5 then raise exception 'the list did not arrive whole (md5 differs)'; end if;
  v := p_body::jsonb;
  if jsonb_typeof(v) <> 'object' or jsonb_typeof(v->'groups') is distinct from 'array' then raise exception 'a list is one JSON object with groups'; end if;
  insert into dash.source_lists (d, family, payload) values (p_d, p_family, v)
  on conflict (d, family) do update set payload = excluded.payload, built_at = now();
  return jsonb_build_object('d', p_d, 'family', p_family, 'bytes', octet_length(p_body));
end $$;
revoke all on function public.dash_source_list_put(text, date, text, text, text) from public, authenticated;
grant execute on function public.dash_source_list_put(text, date, text, text, text) to anon;

create or replace function public.dash_source_lists() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return coalesce((select jsonb_agg(jsonb_build_object('d', d, 'family', family, 'built_at', built_at)
                                    order by d desc, family) from dash.source_lists), '[]'::jsonb);
end $$;
revoke all on function public.dash_source_lists() from public, anon;
grant execute on function public.dash_source_lists() to authenticated;

create or replace function public.dash_source_list(p_family text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select payload || jsonb_build_object('d', d, 'family', family, 'built_at', built_at)
          from dash.source_lists where family = p_family and d = p_d);
end $$;
revoke all on function public.dash_source_list(text, date) from public, anon;
grant execute on function public.dash_source_list(text, date) to authenticated;
