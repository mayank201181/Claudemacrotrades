-- Stubs for a scratch Postgres 16: just enough of Supabase for migrations 001 to 020 to load.
-- Synthetic test scaffolding only; nothing here is applied to the live project.
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then create role anon; end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then create role authenticated; end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role') then create role service_role; end if;
end $$;
create schema if not exists auth;
create table if not exists auth.users (id uuid primary key, email text, email_confirmed_at timestamptz);
create or replace function auth.jwt() returns jsonb language sql stable as $$ select '{}'::jsonb $$;
create or replace function auth.uid() returns uuid language sql stable as $$ select null::uuid $$;
create schema if not exists cron;
create table if not exists cron.job_run_details (end_time timestamptz);
create or replace function cron.schedule(text, text, text) returns bigint language sql as $$ select 1::bigint $$;
create or replace function cron.unschedule(text) returns boolean language sql as $$ select true $$;
create schema if not exists net;
create or replace function net.http_post(url text, body jsonb default '{}', timeout_milliseconds int default 1000, headers jsonb default '{}')
  returns bigint language sql as $$ select 1::bigint $$;
-- the shadow book (its own project schema, not in supabase/migrations): the columns cuts.sql reads
create schema if not exists shadow;
create table if not exists shadow.trades (pipeline text, reason text, status text, result_r numeric);
create or replace function shadow.summary(p text, n int) returns jsonb language sql stable as $$ select '{}'::jsonb $$;
