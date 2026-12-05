-- A chart-only entitlement never opens a desk RPC. Only a database administrator
-- can assign it, for a named Auth user and a bounded period.
create schema if not exists a52_private;
revoke all on schema a52_private from public, anon, authenticated, service_role;
create table if not exists a52_private.chart_readers (
  user_id uuid primary key references auth.users(id) on delete cascade,
  expires_at timestamptz not null
);
revoke all on table a52_private.chart_readers from public, anon, authenticated, service_role;
alter table a52_private.chart_readers enable row level security;

create or replace function public.a52_chart_access(
  p_link_key text default null, p_device text default null
) returns boolean
language sql stable security definer set search_path = pg_catalog
as $$
  select
    (auth.uid() is not null and (
       dash.allowed() or exists (
         select 1 from a52_private.chart_readers r
         where r.user_id = auth.uid() and r.expires_at > now()
       )
    ))
    or (
      length(coalesce(p_device,'')) between 24 and 64
      and length(coalesce(p_link_key,'')) between 24 and 256
      and dash.all_key_ok(p_link_key)
      and exists (
        select 1 from dash.trade_access t
        where t.id = md5('all:' || p_device) and t.state = 'approved'
      )
    );
$$;
revoke all on function public.a52_chart_access(text,text) from public;
grant execute on function public.a52_chart_access(text,text) to anon, authenticated;
