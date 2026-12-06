-- Technicals scan share link (6 Dec 2026, owner's ask): https://macro-desk-lake.vercel.app/?view=scan&k=<key>
-- The Technicals tab alone, behind a name + 4-digit code gate: the visitor types a name once, the owner gets the code
-- by email (Access.gs, unchanged) and in his Countries tab list, and the device opens the page after the code is typed.
-- Own key (dash.config share_scan_key, never in this public repo); rotate it to cut everyone off:
--   update dash.config set value = to_jsonb(replace(gen_random_uuid()::text, '-', '')) where key = 'share_scan_key';
-- Rows live in dash.trade_access (id = md5('scan:' || device token), name tagged " · Technicals scan"). Additive only.
insert into dash.config (key, value)
values ('share_scan_key', to_jsonb(replace(gen_random_uuid()::text, '-', '')))
on conflict (key) do nothing;

create or replace function dash.scan_key_ok(p_k text) returns boolean
language sql stable security definer set search_path = dash, public as $$
  select coalesce(length(p_k) >= 24 and p_k = (select value #>> '{}' from dash.config where key = 'share_scan_key'), false);
$$;

-- Same states as dash_trades_access: name | pending | approved | locked | revoked | busy.
create or replace function public.dash_scan_access(p_k text, p_device text, p_name text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
  rid text := md5('scan:' || coalesce(p_device, ''));
  r dash.trade_access%rowtype;
  u bytea;
begin
  if not dash.scan_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = rid for update;
  if not found then
    if length(nm) < 1 then return 'name'; end if;
    if (select count(*) from dash.trade_access where state <> 'approved' and requested_at > now() - interval '1 hour') >= 10 then return 'busy'; end if;
    u := uuid_send(gen_random_uuid());
    insert into dash.trade_access (id, name, code) values (rid, nm || ' · Technicals scan',
      lpad(((get_byte(u, 0) * 256 * 256 + get_byte(u, 1) * 256 + get_byte(u, 2)) % 10000)::text, 4, '0'));
    return 'pending';
  end if;
  if r.state = 'approved' then
    update dash.trade_access set visits = visits + case when last_seen < now() - interval '30 minutes' then 1 else 0 end, last_seen = now() where id = r.id;
  end if;
  return r.state;
end $$;

create or replace function public.dash_scan_unlock(p_k text, p_device text, p_code text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare r dash.trade_access%rowtype;
begin
  if not dash.scan_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = md5('scan:' || p_device) for update;
  if not found then return 'name'; end if;
  if r.state <> 'pending' then return r.state; end if;
  if btrim(coalesce(p_code, '')) = r.code then
    update dash.trade_access set state = 'approved', approved_at = now(), last_seen = now(), visits = 1 where id = r.id;
    return 'approved';
  end if;
  update dash.trade_access set tries = tries + 1, state = case when tries + 1 >= 5 then 'locked' else 'pending' end where id = r.id;
  return case when r.tries + 1 >= 5 then 'locked' else 'pending' end;
end $$;

-- For the private chart API: true for an approved scan device, an error otherwise. Reads nothing else.
create or replace function public.dash_scan_ok(p_k text, p_device text) returns boolean
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.scan_key_ok(p_k)
     or not exists (select 1 from dash.trade_access where id = md5('scan:' || coalesce(p_device, '')) and state = 'approved')
  then raise exception 'not authorised'; end if;
  return true;
end $$;

revoke all on function dash.scan_key_ok(text) from public, anon, authenticated;
grant execute on function public.dash_scan_access(text, text, text) to anon, authenticated;
grant execute on function public.dash_scan_unlock(text, text, text) to anon, authenticated;
grant execute on function public.dash_scan_ok(text, text) to anon, authenticated;

-- Check: the link to send, key_ok true, functions 4, owner gate still closed (allowed false).
select 'https://macro-desk-lake.vercel.app/?view=scan&k=' || (select value #>> '{}' from dash.config where key = 'share_scan_key') as link,
       dash.scan_key_ok((select value #>> '{}' from dash.config where key = 'share_scan_key')) as key_ok,
       (select count(*) from pg_proc where proname in ('scan_key_ok', 'dash_scan_access', 'dash_scan_unlock', 'dash_scan_ok')) as functions,
       dash.allowed() as allowed_without_link;
