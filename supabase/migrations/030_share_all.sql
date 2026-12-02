-- Whole-dashboard share link (2 Dec 2026, owner's ask): https://macro-desk-lake.vercel.app/?view=all&k=<key>
-- Every tab, read only, behind the same name + 4-letter code gate as the Trades link (027). Own key
-- (dash.config share_all_key, never in this public repo); rotate it to cut everyone off:
--   update dash.config set value = to_jsonb(replace(gen_random_uuid()::text, '-', '')) where key = 'share_all_key';
-- Requests live in dash.trade_access next to the Trades ones (row id = md5('all:' || device token), name tagged
-- " · whole dashboard"), so the existing code email (Access.gs) and the owner's list with Revoke/Allow cover it
-- unchanged. No owner-only or write function is reachable: dash_share_all calls only the read functions named below.
insert into dash.config (key, value)
values ('share_all_key', to_jsonb(replace(gen_random_uuid()::text, '-', '')))
on conflict (key) do nothing;

create or replace function dash.all_key_ok(p_k text) returns boolean
language sql stable security definer set search_path = dash, public as $$
  select coalesce(length(p_k) >= 24 and p_k = (select value #>> '{}' from dash.config where key = 'share_all_key'), false);
$$;

-- The read functions check dash.allowed(). dash_share_all sets a transaction-local flag after checking the key and
-- the approved device, then calls one whitelisted read; the flag ends with that request's transaction. Clients
-- cannot set it themselves (PostgREST sets only request.* settings; set_config is not exposed).
create or replace function dash.allowed() returns boolean
language sql stable security definer set search_path = dash, public as $$
  select coalesce(current_setting('dash.share_all', true) = 'on', false) or coalesce(exists (
    select 1 from auth.users u
    where u.id = auth.uid()
      and u.email_confirmed_at is not null
      and lower(u.email) in (select lower(jsonb_array_elements_text(value)) from dash.config where key = 'allowed_emails')
  ), false);
$$;

-- Same states as dash_trades_access: name | pending | approved | locked | revoked | busy.
create or replace function public.dash_all_access(p_k text, p_device text, p_name text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
  rid text := md5('all:' || coalesce(p_device, ''));
  r dash.trade_access%rowtype;
  u bytea;
  abc constant text := 'ABCDEFGHJKLMNPQRSTUVWXYZ';
begin
  if not dash.all_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = rid for update;
  if not found then
    if length(nm) < 1 then return 'name'; end if;
    if (select count(*) from dash.trade_access where state <> 'approved' and requested_at > now() - interval '1 hour') >= 10 then return 'busy'; end if;
    u := uuid_send(gen_random_uuid());
    insert into dash.trade_access (id, name, code) values (rid, nm || ' · whole dashboard',
      substr(abc, 1 + get_byte(u, 0) % 24, 1) || substr(abc, 1 + get_byte(u, 1) % 24, 1) ||
      substr(abc, 1 + get_byte(u, 2) % 24, 1) || substr(abc, 1 + get_byte(u, 3) % 24, 1));
    return 'pending';
  end if;
  if r.state = 'approved' then
    update dash.trade_access set visits = visits + case when last_seen < now() - interval '30 minutes' then 1 else 0 end, last_seen = now() where id = r.id;
  end if;
  return r.state;
end $$;

create or replace function public.dash_all_unlock(p_k text, p_device text, p_code text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare r dash.trade_access%rowtype;
begin
  if not dash.all_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = md5('all:' || p_device) for update;
  if not found then return 'name'; end if;
  if r.state <> 'pending' then return r.state; end if;
  if upper(btrim(coalesce(p_code, ''))) = r.code then
    update dash.trade_access set state = 'approved', approved_at = now(), last_seen = now(), visits = 1 where id = r.id;
    return 'approved';
  end if;
  update dash.trade_access set tries = tries + 1, state = case when tries + 1 >= 5 then 'locked' else 'pending' end where id = r.id;
  return case when r.tries + 1 >= 5 then 'locked' else 'pending' end;
end $$;

-- One entry point for every read the app makes. Volatile only because it sets the flag; it writes nothing.
create or replace function public.dash_share_all(p_k text, p_device text, p_fn text, p_args jsonb default '{}') returns jsonb
language plpgsql volatile security definer set search_path = dash, public as $$
declare a jsonb := coalesce(p_args, '{}'); out jsonb;
begin
  if not dash.all_key_ok(p_k)
     or not exists (select 1 from dash.trade_access where id = md5('all:' || coalesce(p_device, '')) and state = 'approved')
  then raise exception 'not authorised'; end if;
  perform set_config('dash.share_all', 'on', true);
  out := case p_fn
    when 'dash_index'              then public.dash_index()
    when 'dash_digest'             then public.dash_digest(a->>'p_model', (a->>'p_d')::date)
    when 'dash_trades'             then public.dash_trades(a->>'p_model')
    when 'dash_feed_index'         then public.dash_feed_index(a->>'p_family')
    when 'dash_feed'               then public.dash_feed(a->>'p_family', (a->>'p_d')::date)
    when 'dash_questions'          then public.dash_questions()
    when 'dash_voices'             then public.dash_voices(a->>'p_scope')
    when 'dash_voice'              then public.dash_voice(a->>'p_voice', a->>'p_scope')
    when 'dash_review'             then public.dash_review()
    when 'dash_drivers'            then public.dash_drivers((a->>'p_as_of')::date)
    when 'dash_positioning'        then public.dash_positioning()
    when 'dash_positioning_series' then public.dash_positioning_series(a->>'p_series')
    when 'dash_trend'              then public.dash_trend((a->>'p_run_date')::date)
  end;
  perform set_config('dash.share_all', 'off', true);
  if p_fn not in ('dash_index', 'dash_digest', 'dash_trades', 'dash_feed_index', 'dash_feed', 'dash_questions', 'dash_voices',
                  'dash_voice', 'dash_review', 'dash_drivers', 'dash_positioning', 'dash_positioning_series', 'dash_trend')
  then raise exception 'not shared'; end if;
  return out;
end $$;

revoke all on function dash.all_key_ok(text) from public, anon, authenticated;
grant execute on function public.dash_all_access(text, text, text) to anon, authenticated;
grant execute on function public.dash_all_unlock(text, text, text) to anon, authenticated;
grant execute on function public.dash_share_all(text, text, text, jsonb) to anon, authenticated;

-- Check: one row, key_ok true, functions 4, owner gate still closed (allowed false), and the link to send your friend.
select 'https://macro-desk-lake.vercel.app/?view=all&k=' || (select value #>> '{}' from dash.config where key = 'share_all_key') as link,
       dash.all_key_ok((select value #>> '{}' from dash.config where key = 'share_all_key')) as key_ok,
       (select count(*) from pg_proc where proname in ('all_key_ok', 'dash_all_access', 'dash_all_unlock', 'dash_share_all')) as functions,
       dash.allowed() as allowed_without_link;
