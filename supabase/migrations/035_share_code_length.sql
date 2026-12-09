-- Share-link codes: 8 characters instead of 4 (9 Dec 2026 whole-desk review, STATUS.md Open items 0c).
-- The three code-gated links (?view=trades 027, ?view=all 030, ?view=scan 031) gave a visitor a 4-letter or 4-digit
-- code with five tries: about 1 chance in 66,000 (letters) or 1 in 2,000 (digits) per request, on links that open a
-- real-money book. New codes are 8 characters from 31 that cannot be misread (no 0 O 1 I L): five tries are then
-- about 1 chance in 170 billion.
--
-- Unchanged: the states (name | pending | approved | locked | revoked | busy), five wrong tries lock a request, ten
-- open requests an hour, the keys, the device ids, every signature and every grant. A device that is already
-- approved stays approved: its row is not touched and its code is never asked for again.
-- Changed: the three *_access functions take their code from dash.share_code(); the three *_unlock functions compare
-- the typed code without spaces, hyphens or case, so "abcd-efgh" opens ABCDEFGH; a request still waiting with a
-- 4-character code gets a new 8-character one (shown in the owner's list; it is not mailed again).
-- Safe to run twice: the functions are replaced with the same bodies and no waiting request has a short code left.

begin;

-- One code. Each character comes from one random byte of a v4 uuid (bytes 6 and 8 carry fixed bits and are skipped);
-- a byte of 248 or more is thrown away, since 248 = 8 x 31 and keeping it would favour the first characters.
create or replace function dash.share_code() returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  abc constant text := 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
  code text := '';
  u bytea;
  b integer;
begin
  while length(code) < 8 loop
    u := uuid_send(gen_random_uuid());
    for i in 0..15 loop
      continue when i in (6, 8);
      b := get_byte(u, i);
      continue when b >= 248;
      code := code || substr(abc, 1 + b % 31, 1);
      exit when length(code) = 8;
    end loop;
  end loop;
  return code;
end $$;

-- What the visitor typed, as stored codes are written: capitals and digits only.
create or replace function dash.share_code_norm(p_code text) returns text
language sql immutable set search_path = dash, public as $$
  select upper(regexp_replace(coalesce(p_code, ''), '[^A-Za-z0-9]', '', 'g'));
$$;

-- ---- Trades link (027) ----
create or replace function public.dash_trades_access(p_k text, p_device text, p_name text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
  r dash.trade_access%rowtype;
begin
  if not dash.trades_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = md5(p_device) for update;
  if not found then
    if length(nm) < 1 then return 'name'; end if;
    if (select count(*) from dash.trade_access where state <> 'approved' and requested_at > now() - interval '1 hour') >= 10 then return 'busy'; end if;
    insert into dash.trade_access (id, name, code) values (md5(p_device), nm, dash.share_code());
    return 'pending';
  end if;
  if r.state = 'approved' then
    update dash.trade_access set visits = visits + case when last_seen < now() - interval '30 minutes' then 1 else 0 end, last_seen = now() where id = r.id;
  end if;
  return r.state;
end $$;

create or replace function public.dash_trades_unlock(p_k text, p_device text, p_code text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare r dash.trade_access%rowtype;
begin
  if not dash.trades_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = md5(p_device) for update;
  if not found then return 'name'; end if;
  if r.state <> 'pending' then return r.state; end if;
  if dash.share_code_norm(p_code) = r.code then
    update dash.trade_access set state = 'approved', approved_at = now(), last_seen = now(), visits = 1 where id = r.id;
    return 'approved';
  end if;
  update dash.trade_access set tries = tries + 1, state = case when tries + 1 >= 5 then 'locked' else 'pending' end where id = r.id;
  return case when r.tries + 1 >= 5 then 'locked' else 'pending' end;
end $$;

-- ---- Whole-dashboard link (030) ----
create or replace function public.dash_all_access(p_k text, p_device text, p_name text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
  rid text := md5('all:' || coalesce(p_device, ''));
  r dash.trade_access%rowtype;
begin
  if not dash.all_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = rid for update;
  if not found then
    if length(nm) < 1 then return 'name'; end if;
    if (select count(*) from dash.trade_access where state <> 'approved' and requested_at > now() - interval '1 hour') >= 10 then return 'busy'; end if;
    insert into dash.trade_access (id, name, code) values (rid, nm || ' · whole dashboard', dash.share_code());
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
  if dash.share_code_norm(p_code) = r.code then
    update dash.trade_access set state = 'approved', approved_at = now(), last_seen = now(), visits = 1 where id = r.id;
    return 'approved';
  end if;
  update dash.trade_access set tries = tries + 1, state = case when tries + 1 >= 5 then 'locked' else 'pending' end where id = r.id;
  return case when r.tries + 1 >= 5 then 'locked' else 'pending' end;
end $$;

-- ---- Technicals scan link (031) ----
create or replace function public.dash_scan_access(p_k text, p_device text, p_name text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
  rid text := md5('scan:' || coalesce(p_device, ''));
  r dash.trade_access%rowtype;
begin
  if not dash.scan_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = rid for update;
  if not found then
    if length(nm) < 1 then return 'name'; end if;
    if (select count(*) from dash.trade_access where state <> 'approved' and requested_at > now() - interval '1 hour') >= 10 then return 'busy'; end if;
    insert into dash.trade_access (id, name, code) values (rid, nm || ' · Technicals scan', dash.share_code());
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
  if dash.share_code_norm(p_code) = r.code then
    update dash.trade_access set state = 'approved', approved_at = now(), last_seen = now(), visits = 1 where id = r.id;
    return 'approved';
  end if;
  update dash.trade_access set tries = tries + 1, state = case when tries + 1 >= 5 then 'locked' else 'pending' end where id = r.id;
  return case when r.tries + 1 >= 5 then 'locked' else 'pending' end;
end $$;

-- A request still waiting with a 4-character code gets an 8-character one. Its tries, its mail stamp and every
-- approved, locked or revoked row are left as they are.
update dash.trade_access set code = dash.share_code() where state = 'pending' and length(code) < 8;

revoke all on function dash.share_code() from public, anon, authenticated;
revoke all on function dash.share_code_norm(text) from public, anon, authenticated;
grant execute on function public.dash_trades_access(text, text, text) to anon, authenticated;
grant execute on function public.dash_trades_unlock(text, text, text) to anon, authenticated;
grant execute on function public.dash_all_access(text, text, text) to anon, authenticated;
grant execute on function public.dash_all_unlock(text, text, text) to anon, authenticated;
grant execute on function public.dash_scan_access(text, text, text) to anon, authenticated;
grant execute on function public.dash_scan_unlock(text, text, text) to anon, authenticated;

commit;

-- Check: one row. functions 8; sample is 8 characters from the alphabet; short_pending 0; approved is the number
-- of approved devices and must equal the number before this file ran.
select (select count(*) from pg_proc where proname in ('share_code', 'share_code_norm', 'dash_trades_access', 'dash_trades_unlock',
          'dash_all_access', 'dash_all_unlock', 'dash_scan_access', 'dash_scan_unlock')) as functions,
       dash.share_code() ~ '^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{8}$' as sample_ok,
       (select count(*) from dash.trade_access where state = 'pending' and length(code) < 8) as short_pending,
       (select count(*) from dash.trade_access where state = 'approved') as approved;
