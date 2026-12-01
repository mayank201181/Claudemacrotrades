-- Trades share link: a friend's code now expires (1 Dec 2026, owner's ask). dash.config trades_code_days:
-- 1 = the code works for the rest of that Singapore day only; 7 = for 7 SGT days; 0 = never expires.
-- On the first open after expiry the same device gets a fresh code (emailed to the owner as before) and must type it.
insert into dash.config (key, value) values ('trades_code_days', to_jsonb(1))
on conflict (key) do update set value = excluded.value;

create or replace function dash.trades_fresh(p_at timestamptz) returns boolean
language sql stable security definer set search_path = dash, public as $$
  select case when d <= 0 then true
              else p_at is not null and (p_at at time zone 'Asia/Singapore')::date > (now() at time zone 'Asia/Singapore')::date - d end
  from (select coalesce((select (value #>> '{}')::int from dash.config where key = 'trades_code_days'), 0) as d) c;
$$;

create or replace function public.dash_trades_access(p_k text, p_device text, p_name text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
  r dash.trade_access%rowtype;
  u bytea := uuid_send(gen_random_uuid());
  abc constant text := 'ABCDEFGHJKLMNPQRSTUVWXYZ';
  cd text := substr(abc, 1 + get_byte(u, 0) % 24, 1) || substr(abc, 1 + get_byte(u, 1) % 24, 1) ||
             substr(abc, 1 + get_byte(u, 2) % 24, 1) || substr(abc, 1 + get_byte(u, 3) % 24, 1);
begin
  if not dash.trades_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = md5(p_device) for update;
  if not found then
    if length(nm) < 1 then return 'name'; end if;
    if (select count(*) from dash.trade_access where state <> 'approved' and requested_at > now() - interval '1 hour') >= 10 then return 'busy'; end if;
    insert into dash.trade_access (id, name, code) values (md5(p_device), nm, cd);
    return 'pending';
  end if;
  if r.state = 'approved' and not dash.trades_fresh(r.approved_at) then
    -- expired: a new code for the same device, mailed to the owner by Access.gs on its next minute
    update dash.trade_access set state = 'pending', code = cd, tries = 0, requested_at = now(), mailed_at = null, last_seen = now() where id = r.id;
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
  if upper(btrim(coalesce(p_code, ''))) = r.code then
    update dash.trade_access set state = 'approved', approved_at = now(), last_seen = now(), visits = visits + 1 where id = r.id;
    return 'approved';
  end if;
  update dash.trade_access set tries = tries + 1, state = case when tries + 1 >= 5 then 'locked' else 'pending' end where id = r.id;
  return case when r.tries + 1 >= 5 then 'locked' else 'pending' end;
end $$;

create or replace function public.dash_share_trades(p_k text, p_device text, p_model text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.trades_key_ok(p_k) or p_model not in ('fable', 'opus')
     or not exists (select 1 from dash.trade_access where id = md5(coalesce(p_device, '')) and state = 'approved'
                    and dash.trades_fresh(approved_at))
  then raise exception 'not authorised'; end if;
  return dash.trades_payload(p_model);
end $$;

-- Owner's Allow now starts a fresh period.
create or replace function public.dash_trade_access_set(p_id text, p_state text) returns void
language plpgsql volatile security definer set search_path = dash, public as $$
begin
  if not dash.allowed() or p_state not in ('approved', 'revoked') then raise exception 'not authorised'; end if;
  update dash.trade_access set state = p_state, approved_at = case when p_state = 'approved' then now() else approved_at end where id = p_id;
end $$;
revoke all on function dash.trades_fresh(timestamptz) from public, anon, authenticated;
