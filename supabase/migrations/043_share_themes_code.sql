-- Themes-only link with a code (16 Dec 2026, owner's ask): https://macro-desk-lake.vercel.app/?view=th&k=<key>
-- The Themes tab alone, read only, behind the same name + 8-character code gate as the Trades, whole-dashboard and
-- Technicals scan links: the visitor types a name once, the owner gets the code by email (Access.gs, unchanged) and
-- in "Code link access" under his Countries tab, and that browser opens straight away after the code is typed.
-- Every open is logged ("Who opened the share links", tagged " · Themes") and counted on the access row.
-- Own key (dash.config share_th_key, never in this public repo); rotate it to cut everyone off:
--   update dash.config set value = to_jsonb(replace(gen_random_uuid()::text, '-', '')) where key = 'share_th_key';
-- Rows live in dash.trade_access (id = md5('th:' || device token), name tagged " · Themes").
-- Reads: the page sends p_k = '<key>.<device>' to the existing Themes read functions (dash_share_index,
-- dash_share_digest), which all check dash.share_ok(). share_ok now also accepts that pair when the device is
-- approved. The open key-only Themes link (share_themes_key) works exactly as before. Additive only.
begin;

insert into dash.config (key, value)
values ('share_th_key', to_jsonb(replace(gen_random_uuid()::text, '-', '')))
on conflict (key) do nothing;

create or replace function dash.th_key_ok(p_k text) returns boolean
language sql stable security definer set search_path = dash, public as $$
  select coalesce(length(p_k) >= 24 and p_k = (select value #>> '{}' from dash.config where key = 'share_th_key'), false);
$$;

create or replace function dash.share_ok(p_k text) returns boolean
language sql stable security definer set search_path = dash, public as $$
  select coalesce(
    (length(p_k) >= 24 and p_k = (select value #>> '{}' from dash.config where key = 'share_themes_key'))
    or (p_k ~ '^[0-9a-f]{24,64}\.[0-9A-Za-z]{24,64}$'
        and dash.th_key_ok(split_part(p_k, '.', 1))
        and exists (select 1 from dash.trade_access where id = md5('th:' || split_part(p_k, '.', 2)) and state = 'approved')),
    false);
$$;

-- Same states as the other code links: name | pending | approved | locked | revoked | busy.
create or replace function public.dash_th_access(p_k text, p_device text, p_name text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare
  nm text := left(btrim(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]]', '', 'g')), 60);
  rid text := md5('th:' || coalesce(p_device, ''));
  r dash.trade_access%rowtype;
begin
  if not dash.th_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = rid for update;
  if not found then
    if length(nm) < 1 then return 'name'; end if;
    if (select count(*) from dash.trade_access where state <> 'approved' and requested_at > now() - interval '1 hour') >= 10 then return 'busy'; end if;
    insert into dash.trade_access (id, name, code) values (rid, nm || ' · Themes', dash.share_code());
    return 'pending';
  end if;
  if r.state = 'approved' then
    update dash.trade_access set visits = visits + case when last_seen < now() - interval '30 minutes' then 1 else 0 end, last_seen = now() where id = r.id;
  end if;
  return r.state;
end $$;

create or replace function public.dash_th_unlock(p_k text, p_device text, p_code text) returns text
language plpgsql volatile security definer set search_path = dash, public as $$
declare r dash.trade_access%rowtype;
begin
  if not dash.th_key_ok(p_k) or coalesce(length(p_device), 0) not between 24 and 64 then raise exception 'not authorised'; end if;
  select * into r from dash.trade_access where id = md5('th:' || p_device) for update;
  if not found then return 'name'; end if;
  if r.state <> 'pending' then return r.state; end if;
  if dash.share_code_norm(p_code) = r.code then
    update dash.trade_access set state = 'approved', approved_at = now(), last_seen = now(), visits = 1 where id = r.id;
    return 'approved';
  end if;
  update dash.trade_access set tries = tries + 1, state = case when tries + 1 >= 5 then 'locked' else 'pending' end where id = r.id;
  return case when r.tries + 1 >= 5 then 'locked' else 'pending' end;
end $$;

revoke all on function dash.th_key_ok(text) from public, anon, authenticated;
revoke all on function dash.share_ok(text) from public, anon, authenticated;
grant execute on function public.dash_th_access(text, text, text) to anon, authenticated;
grant execute on function public.dash_th_unlock(text, text, text) to anon, authenticated;

commit;

-- Check: the link to send, key_ok true, old Themes key still opens, a bare new key does not, owner gate closed.
select 'https://macro-desk-lake.vercel.app/?view=th&k=' || (select value #>> '{}' from dash.config where key = 'share_th_key') as link,
       dash.th_key_ok((select value #>> '{}' from dash.config where key = 'share_th_key')) as key_ok,
       dash.share_ok((select value #>> '{}' from dash.config where key = 'share_themes_key')) as old_themes_link_ok,
       dash.share_ok((select value #>> '{}' from dash.config where key = 'share_th_key')) as bare_new_key_opens,
       dash.allowed() as allowed_without_link;
