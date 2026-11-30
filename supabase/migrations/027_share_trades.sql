-- Share link for the Trades tab (30 Nov 2026, owner's ask): https://macro-desk-lake.vercel.app/?view=trades&k=<key>
-- Own key (dash.config share_trades_key, never in this public repo); rotate it to cut everyone off:
--   update dash.config set value = to_jsonb(replace(gen_random_uuid()::text, '-', '')) where key = 'share_trades_key';
-- A visitor types a name once; that creates a request with a 4-letter code that only the owner sees (emailed to
-- him by the Apps Script in scripts/apps_script/Access.gs, and listed under his Countries tab). The visitor's
-- device opens the tab only after that code is typed in. Five wrong tries lock the request.
insert into dash.config (key, value)
values ('share_trades_key', to_jsonb(replace(gen_random_uuid()::text, '-', '')))
on conflict (key) do nothing;

create table if not exists dash.trade_access (
  id           text primary key,             -- md5 of the device token; the token itself is never stored
  name         text not null,
  code         text not null,
  state        text not null default 'pending' check (state in ('pending', 'approved', 'locked', 'revoked')),
  tries        integer not null default 0,
  requested_at timestamptz not null default now(),
  mailed_at    timestamptz,
  approved_at  timestamptz,
  last_seen    timestamptz not null default now(),
  visits       integer not null default 0
);
alter table dash.trade_access enable row level security;  -- no policies: only the functions below touch it
revoke all on table dash.trade_access from public, anon, authenticated;

create or replace function dash.trades_key_ok(p_k text) returns boolean
language sql stable security definer set search_path = dash, public as $$
  select coalesce(length(p_k) >= 24 and p_k = (select value #>> '{}' from dash.config where key = 'share_trades_key'), false);
$$;

-- What the Trades tab shows for one model. The owner's function and the share function both return this,
-- so a change to the tab's data reaches the share link too.
create or replace function dash.trades_payload(p_model text) returns jsonb
language sql stable security definer set search_path = dash, public as $$
  select jsonb_build_object(
    'trades', (select coalesce(jsonb_agg(to_jsonb(t) || jsonb_build_object(
                  'marks', (select coalesce(jsonb_agg(to_jsonb(m) - 'model' - 'pid' order by m.d), '[]') from dash.trade_marks m where m.model = t.model and m.pid = t.pid),
                  'log', (select coalesce(jsonb_agg(jsonb_build_object('d', l.d, 'text', l.text) order by l.d), '[]') from dash.trade_log l where l.model = t.model and l.ref = t.pid),
                  'live', (select to_jsonb(lm) - 'model' - 'pid' from dash.live_marks lm where lm.model = t.model and lm.pid = t.pid))
                order by t.pid desc), '[]') from dash.trades t where t.model = p_model),
    'tested', (select coalesce(jsonb_agg(to_jsonb(x) || jsonb_build_object(
                  'outcome', (select to_jsonb(o) - 'model' - 'd' - 'idea' from dash.idea_outcomes o where o.model = x.model and o.d = x.d and o.idea = x.idea))
                order by x.d desc, x.seq), '[]') from dash.tested x where x.model = p_model),
    'book', (select to_jsonb(b) from dash.book_state b where b.model = p_model));
$$;

create or replace function public.dash_trades(p_model text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return dash.trades_payload(p_model);
end $$;

-- Called by the share page on every open. Returns name | pending | approved | locked | revoked | busy.
create or replace function public.dash_trades_access(p_k text, p_device text, p_name text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
  r dash.trade_access%rowtype;
  u bytea;
  abc constant text := 'ABCDEFGHJKLMNPQRSTUVWXYZ';
begin
  if not dash.trades_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = md5(p_device) for update;
  if not found then
    if length(nm) < 1 then return 'name'; end if;
    if (select count(*) from dash.trade_access where state <> 'approved' and requested_at > now() - interval '1 hour') >= 10 then return 'busy'; end if;
    u := uuid_send(gen_random_uuid());
    insert into dash.trade_access (id, name, code) values (md5(p_device), nm,
      substr(abc, 1 + get_byte(u, 0) % 24, 1) || substr(abc, 1 + get_byte(u, 1) % 24, 1) ||
      substr(abc, 1 + get_byte(u, 2) % 24, 1) || substr(abc, 1 + get_byte(u, 3) % 24, 1));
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
    update dash.trade_access set state = 'approved', approved_at = now(), last_seen = now(), visits = 1 where id = r.id;
    return 'approved';
  end if;
  update dash.trade_access set tries = tries + 1, state = case when tries + 1 >= 5 then 'locked' else 'pending' end where id = r.id;
  return case when r.tries + 1 >= 5 then 'locked' else 'pending' end;
end $$;

create or replace function public.dash_share_trades(p_k text, p_device text, p_model text) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.trades_key_ok(p_k) or p_model not in ('fable', 'opus')
     or not exists (select 1 from dash.trade_access where id = md5(coalesce(p_device, '')) and state = 'approved')
  then raise exception 'not authorised'; end if;
  return dash.trades_payload(p_model);
end $$;

-- For the owner's Apps Script (holds the ingest token): new requests not yet emailed, each returned once.
create or replace function public.dash_trades_mail(p_token text) returns jsonb
language plpgsql volatile security definer set search_path = dash, public as $$
declare out jsonb;
begin
  if coalesce(length(p_token), 0) < 16 or p_token is distinct from (select value #>> '{}' from dash.config where key = 'ingest_token')
  then raise exception 'not authorised'; end if;
  with u as (update dash.trade_access set mailed_at = now() where mailed_at is null and state = 'pending'
             returning name, code, requested_at)
  select coalesce(jsonb_agg(jsonb_build_object('name', name, 'code', code, 'at', requested_at) order by requested_at), '[]') into out from u;
  return out;
end $$;

-- Owner only (signed-in allow-listed account): the access list, and revoke / approve by hand.
create or replace function public.dash_trade_access_list() returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.allowed() then raise exception 'not authorised'; end if;
  return (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'name', name, 'state', state, 'tries', tries,
            'code', case when state = 'pending' then code end, 'requested', requested_at, 'last', last_seen, 'visits', visits)
            order by (state = 'pending') desc, last_seen desc), '[]') from dash.trade_access);
end $$;

create or replace function public.dash_trade_access_set(p_id text, p_state text) returns void
language plpgsql volatile security definer set search_path = dash, public as $$
begin
  if not dash.allowed() or p_state not in ('approved', 'revoked') then raise exception 'not authorised'; end if;
  update dash.trade_access set state = p_state, approved_at = case when p_state = 'approved' then coalesce(approved_at, now()) else approved_at end where id = p_id;
end $$;

revoke all on function dash.trades_key_ok(text) from public, anon, authenticated;
revoke all on function dash.trades_payload(text) from public, anon, authenticated;
revoke all on function public.dash_trades(text) from public, anon;
grant execute on function public.dash_trades(text) to authenticated;
grant execute on function public.dash_trades_access(text, text, text) to anon, authenticated;
grant execute on function public.dash_trades_unlock(text, text, text) to anon, authenticated;
grant execute on function public.dash_share_trades(text, text, text) to anon, authenticated;
grant execute on function public.dash_trades_mail(text) to anon, authenticated;
revoke all on function public.dash_trade_access_list() from public, anon;
revoke all on function public.dash_trade_access_set(text, text) from public, anon;
grant execute on function public.dash_trade_access_list() to authenticated;
grant execute on function public.dash_trade_access_set(text, text) to authenticated;

-- Check: one row, key_ok true, functions 8.
select dash.trades_key_ok((select value #>> '{}' from dash.config where key = 'share_trades_key')) as key_ok,
       (select count(*) from pg_proc where proname in ('dash_trades', 'dash_trades_access', 'dash_trades_unlock', 'dash_share_trades',
          'dash_trades_mail', 'dash_trade_access_list', 'dash_trade_access_set', 'trades_payload')) as functions;
