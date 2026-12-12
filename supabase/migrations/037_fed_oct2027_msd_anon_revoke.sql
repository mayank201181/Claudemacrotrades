-- Answers of 12 Dec 2026, items 2 and 3. One paste; safe to run more than once.
-- (2) Adds the Fed meeting of 26-27 October 2027 to dash.event_cal.
-- (3) Removes the public (anon) key's unused read grants on schema msd. Logged-in users and the routines are untouched.
begin;

insert into dash.event_cal (event_id, event_type, local_date, ts_utc, ts_quality, scheduled, is_proxy, notes, run_id)
values ('US_FOMC_DECISION_20271027', 'US_FOMC_DECISION', date '2027-10-27', timestamptz '2027-10-27 18:00:00+00', 'standard_time', true, false,
        'added 2026-12-12 on the owner''s yes; https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (read 2026-12-12, page last updated 2026-12-09) lists October 26-27 with the label Monetary Policy Strategy Meeting; a 14:00 ET statement is assumed, not confirmed by the page',
        'cal2027_032b')
on conflict (event_id) do update set event_type = excluded.event_type, local_date = excluded.local_date, ts_utc = excluded.ts_utc,
  ts_quality = excluded.ts_quality, scheduled = excluded.scheduled, is_proxy = excluded.is_proxy, notes = excluded.notes
  where dash.event_cal.run_id = 'cal2027_032b';

revoke all on all tables in schema msd from anon;
revoke all on all functions in schema msd from anon;
revoke usage on schema msd from anon;
alter default privileges for role postgres in schema msd revoke select on tables from anon;

commit;

-- Read-back. Expected: fed_oct_2027 = 1, cal_rows = 535, and the four anon_* columns all 0.
select (select count(*) from dash.event_cal where event_id = 'US_FOMC_DECISION_20271027' and local_date = date '2027-10-27') as fed_oct_2027,
       (select count(*) from dash.event_cal) as cal_rows,
       (select count(*) from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'msd' and c.relkind in ('r','v','m','p','f')
          and has_table_privilege('anon', c.oid, 'select,insert,update,delete,truncate,references,trigger')) as anon_relations,
       has_schema_privilege('anon', 'msd', 'usage')::int as anon_schema_usage,
       (select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'msd' and p.proacl::text ~ '(^|[{,])anon=') as anon_function_grants,
       (select count(*) from pg_default_acl d join pg_namespace n on n.oid = d.defaclnamespace where n.nspname = 'msd' and d.defaclacl::text ~ '(^|[{,])anon=') as anon_default_acl;
