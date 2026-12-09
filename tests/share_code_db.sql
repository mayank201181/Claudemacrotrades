-- Share-link codes at 8 characters (supabase/migrations/035_share_code_length.sql), exercised on a scratch Postgres.
-- Run: bash tests/share_code_db.sh      (starts its own throwaway Postgres 16; nothing here touches a real database)
-- It replays 001, 027, 029, 030, 031 on stubs of the Supabase roles and auth schema, makes requests with the OLD
-- functions (approved, waiting, locked), applies 035 twice, then walks request -> code -> unlock -> wrong tries ->
-- lock and the ten-an-hour limit on all three links as the `anon` role. Every name and device below is made up.
\set ON_ERROR_STOP 1
\set QUIET 1
set client_min_messages = warning;

create role anon nologin; create role authenticated nologin; create role service_role nologin;
create schema auth;
create table auth.users (id uuid primary key, email text, email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$ select null::uuid $$;
create function auth.jwt() returns jsonb language sql stable as $$ select '{}'::jsonb $$;
grant usage on schema auth to anon, authenticated;

\ir ../supabase/migrations/001_dash.sql
\ir ../supabase/migrations/027_share_trades.sql
\ir ../supabase/migrations/029_share_trades_gemini.sql
\ir ../supabase/migrations/030_share_all.sql
\ir ../supabase/migrations/031_share_scan.sql

create function public.t_ok(p boolean, what text) returns text language plpgsql as $$
begin if p is not true then raise exception 'FAIL %', what; end if; return 'ok ' || what; end $$;
grant execute on function public.t_ok(boolean, text) to public;
-- true when the statement raises 'not authorised' for the calling role
create function public.t_refused(q text) returns boolean language plpgsql as $$
begin execute q; return false; exception when others then return sqlerrm = 'not authorised'; end $$;
grant execute on function public.t_refused(text) to public;
\pset tuples_only on
\pset format unaligned

select value #>> '{}' as kt from dash.config where key = 'share_trades_key' \gset
select value #>> '{}' as ka from dash.config where key = 'share_all_key' \gset
select value #>> '{}' as ks from dash.config where key = 'share_scan_key' \gset
-- device tokens (24 to 64 characters)
\set d_old_t  'device-old-trades-approved-000001'
\set d_old_a  'device-old-all-approved-00000002'
\set d_old_s  'device-old-scan-approved-0000003'
\set d_wait_t 'device-old-trades-waiting-000004'
\set d_wait_s 'device-old-scan-waiting-00000005'
\set d_lock_s 'device-old-scan-locked-000000006'

-- ---------- before 035: the 4-character world ----------
set role anon;
select t_ok(public.dash_trades_access(:'kt', :'d_old_t', 'Ann') = 'pending', 'old: trades request');
select t_ok(public.dash_all_access(:'ka', :'d_old_a', 'Bob') = 'pending', 'old: whole-dashboard request');
select t_ok(public.dash_scan_access(:'ks', :'d_old_s', 'Cy') = 'pending', 'old: scan request');
select t_ok(public.dash_trades_access(:'kt', :'d_wait_t', 'Dee') = 'pending', 'old: trades request left waiting');
select t_ok(public.dash_scan_access(:'ks', :'d_wait_s', 'Eve') = 'pending', 'old: scan request left waiting');
select t_ok(public.dash_scan_access(:'ks', :'d_lock_s', 'Flo') = 'pending', 'old: scan request to lock');
reset role;
select code as c_old_t from dash.trade_access where id = md5(:'d_old_t') \gset
select code as c_old_a from dash.trade_access where id = md5('all:' || :'d_old_a') \gset
select code as c_old_s from dash.trade_access where id = md5('scan:' || :'d_old_s') \gset
select code as c_wait_t from dash.trade_access where id = md5(:'d_wait_t') \gset
select code as c_wait_s from dash.trade_access where id = md5('scan:' || :'d_wait_s') \gset
select t_ok(:'c_old_t' ~ '^[A-Z]{4}$' and :'c_old_s' ~ '^[0-9]{4}$', 'old: codes are 4 letters / 4 digits');
set role anon;
select t_ok(public.dash_trades_unlock(:'kt', :'d_old_t', :'c_old_t') = 'approved', 'old: trades device approved');
select t_ok(public.dash_all_unlock(:'ka', :'d_old_a', :'c_old_a') = 'approved', 'old: whole-dashboard device approved');
select t_ok(public.dash_scan_unlock(:'ks', :'d_old_s', :'c_old_s') = 'approved', 'old: scan device approved');
select public.dash_scan_unlock(:'ks', :'d_lock_s', 'zzzz') from generate_series(1, 5) \g /dev/null
select t_ok(public.dash_scan_access(:'ks', :'d_lock_s', '') = 'locked', 'old: five wrong tries locked a scan request');
select public.dash_trades_unlock(:'kt', :'d_wait_t', '----') \g /dev/null
reset role;
create table public.t_before as select * from dash.trade_access;
select set_config('t.acl_before', (select string_agg(proname || coalesce(proacl::text, '-'), ';' order by proname) from pg_proc
  where proname ~ '^dash_(trades|all|scan)_(access|unlock)$'), false) \g /dev/null

-- ---------- 035, twice ----------
\pset tuples_only off
\ir ../supabase/migrations/035_share_code_length.sql
create table public.t_after1 as select * from dash.trade_access;
\ir ../supabase/migrations/035_share_code_length.sql
\pset tuples_only on
set client_min_messages = warning;

select t_ok((select count(*) from dash.trade_access a join t_after1 b using (id) where a is not distinct from b) = (select count(*) from t_after1)
            and (select count(*) from dash.trade_access) = (select count(*) from t_after1), '035 run twice: second run changes no row');
select t_ok((select count(*) from dash.trade_access a join t_before b using (id) where a.state <> 'pending' and a is not distinct from b) = 4,
            '035: the 3 approved rows and the locked row are byte-for-byte as before');
select t_ok((select count(*) from dash.trade_access a join t_before b using (id) where a.state = 'pending' and a.code <> b.code
              and a.code ~ '^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{8}$' and a.tries = b.tries and a.requested_at = b.requested_at
              and a.mailed_at is not distinct from b.mailed_at and a.name = b.name) = 2, '035: the 2 waiting requests got 8-character codes, nothing else changed');
select t_ok(current_setting('t.acl_before') = (select string_agg(proname || coalesce(proacl::text, '-'), ';' order by proname) from pg_proc
  where proname ~ '^dash_(trades|all|scan)_(access|unlock)$'), '035: grants on the six functions unchanged');
select t_ok(not has_function_privilege('anon', 'dash.share_code()', 'execute') and not has_function_privilege('authenticated', 'dash.share_code()', 'execute')
            and not has_schema_privilege('anon', 'dash', 'usage') and not has_table_privilege('anon', 'dash.trade_access', 'select'),
            'anon cannot call dash.share_code() or read the requests table');

-- ---------- already-approved devices keep working ----------
set role anon;
select t_ok(public.dash_trades_access(:'kt', :'d_old_t', '') = 'approved', 'approved trades device still opens');
select t_ok(public.dash_share_trades(:'kt', :'d_old_t', 'gemini') ? 'trades', 'approved trades device still reads the book');
select t_ok(public.dash_all_access(:'ka', :'d_old_a', '') = 'approved', 'approved whole-dashboard device still opens');
select t_ok(public.dash_scan_access(:'ks', :'d_old_s', '') = 'approved' and public.dash_scan_ok(:'ks', :'d_old_s'), 'approved scan device still opens');
select t_ok(public.dash_scan_access(:'ks', :'d_lock_s', '') = 'locked', 'locked request stays locked');
-- a waiting request: the old 4-character code no longer opens it (and counts as a wrong try), the new one does
select t_ok(public.dash_scan_unlock(:'ks', :'d_wait_s', :'c_wait_s') = 'pending', 'old 4-digit code no longer opens a waiting scan request');
select t_ok(public.dash_trades_unlock(:'kt', :'d_wait_t', :'c_wait_t') = 'pending', 'old 4-letter code no longer opens a waiting trades request');
reset role;
select code as c_new_t from dash.trade_access where id = md5(:'d_wait_t') \gset
select code as c_new_s from dash.trade_access where id = md5('scan:' || :'d_wait_s') \gset
select t_ok((select tries from dash.trade_access where id = md5(:'d_wait_t')) = 2, 'tries kept across 035 (1 before + 1 after)');
set role anon;
select t_ok(public.dash_trades_unlock(:'kt', :'d_wait_t', :'c_new_t') = 'approved', 'waiting trades request opens with its new 8-character code');
select t_ok(public.dash_scan_unlock(:'ks', :'d_wait_s', lower(substr(:'c_new_s', 1, 4)) || '-' || lower(substr(:'c_new_s', 5)) || ' ') = 'approved',
            'waiting scan request opens with its new code typed in lower case with a hyphen');
reset role;
update dash.trade_access set requested_at = now() - interval '2 hours';   -- clear the hourly window for the next part

-- ---------- new requests on each link: request -> code -> wrong tries -> unlock / lock ----------
\set n_t 'device-new-trades-0000000000011'
\set n_a 'device-new-all-000000000000012'
\set n_s 'device-new-scan-00000000000013'
\set n_l 'device-new-to-lock-0000000000014'
set role anon;
select t_ok(public.dash_trades_access(:'kt', :'n_t', '') = 'name', 'new: no name, no request');
select t_ok(public.dash_trades_access(:'kt', :'n_t', 'Gus') = 'pending' and public.dash_all_access(:'ka', :'n_a', 'Hal') = 'pending'
            and public.dash_scan_access(:'ks', :'n_s', 'Ida') = 'pending' and public.dash_all_access(:'ka', :'n_l', 'Jo') = 'pending', 'new: four requests made');
reset role;
select code as c_t from dash.trade_access where id = md5(:'n_t') \gset
select code as c_a from dash.trade_access where id = md5('all:' || :'n_a') \gset
select code as c_s from dash.trade_access where id = md5('scan:' || :'n_s') \gset
select code as c_l from dash.trade_access where id = md5('all:' || :'n_l') \gset
select t_ok(:'c_t' ~ '^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{8}$' and :'c_a' ~ '^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{8}$' and :'c_s' ~ '^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{8}$',
            'new: all three links issue 8 characters from the unambiguous alphabet');
select t_ok((select name from dash.trade_access where id = md5('scan:' || :'n_s')) = 'Ida · Technicals scan'
            and (select name from dash.trade_access where id = md5('all:' || :'n_a')) = 'Hal · whole dashboard', 'new: link tags on the names kept');
set role anon;
select t_ok(t_refused(format('select public.dash_share_trades(%L, %L, %L)', :'kt', :'n_t', 'fable')), 'new: a waiting device cannot read the book');
select t_ok(t_refused(format('select public.dash_scan_ok(%L, %L)', :'ks', :'n_s')), 'new: a waiting scan device is refused by dash_scan_ok');
select t_ok(t_refused(format('select public.dash_trades_unlock(%L, %L, %L)', 'wrong-key-wrong-key-wrong-key-00', :'n_t', :'c_t')), 'new: right code with a wrong link key is refused');
-- a code is tied to its own link and device
select t_ok(public.dash_trades_unlock(:'kt', :'n_t', :'c_a') = 'pending', 'new: another request''s code does not open this one (wrong try 1)');
select t_ok(public.dash_trades_unlock(:'kt', :'n_t', substr(:'c_t', 1, 4)) = 'pending', 'new: the first 4 characters alone do not open it (wrong try 2)');
select t_ok(public.dash_trades_unlock(:'kt', :'n_t', '') = 'pending', 'new: an empty code does not open it (wrong try 3)');
select t_ok(public.dash_trades_unlock(:'kt', :'n_t', :'c_t' || 'A') = 'pending', 'new: the code with a 9th character does not open it (wrong try 4)');
select t_ok(public.dash_trades_unlock(:'kt', :'n_t', ' ' || lower(:'c_t')) = 'approved', 'new: trades opens on the right code after 4 wrong tries');
select t_ok(public.dash_share_trades(:'kt', :'n_t', 'fable') ? 'trades', 'new: the approved trades device reads the book');
select t_ok(public.dash_all_unlock(:'ka', :'n_a', :'c_a') = 'approved', 'new: whole dashboard opens on its code');
select t_ok(public.dash_scan_unlock(:'ks', :'n_s', :'c_s') = 'approved', 'new: scan opens on its code');
select t_ok(public.dash_scan_ok(:'ks', :'n_s'), 'new: the approved scan device passes dash_scan_ok');
select t_ok(public.dash_all_unlock(:'ka', :'n_a', 'XXXXXXXX') = 'approved', 'new: unlock on an approved device changes nothing');
-- five wrong tries lock; the right code no longer helps
select t_ok((select array_agg(public.dash_all_unlock(:'ka', :'n_l', 'WRONG' || g) order by g) from generate_series(1, 5) g)
            = array['pending', 'pending', 'pending', 'pending', 'locked'], 'lock: tries 1 to 4 stay pending, the 5th locks');
select t_ok(public.dash_all_unlock(:'ka', :'n_l', :'c_l') = 'locked' and public.dash_all_access(:'ka', :'n_l', 'Jo') = 'locked', 'lock: the right code after the lock is refused');
select t_ok(t_refused(format('select public.dash_share_all(%L, %L, %L)', :'ka', :'n_l', 'dash_index')), 'lock: a locked device reads nothing');
reset role;
select t_ok((select tries from dash.trade_access where id = md5('all:' || :'n_l')) = 5 and (select tries from dash.trade_access where id = md5(:'n_t')) = 4, 'lock: tries counted as 5 and 4');

-- ---------- ten open requests an hour, shared by the three links ----------
update dash.trade_access set requested_at = now() - interval '2 hours';
set role anon;
select t_ok((select count(*) filter (where public.dash_trades_access(:'kt', 'device-rate-trades-00000000' || lpad(g::text, 4, '0'), 'R' || g) = 'pending') from generate_series(1, 4) g) = 4
        and (select count(*) filter (where public.dash_all_access(:'ka', 'device-rate-all-00000000000' || lpad(g::text, 4, '0'), 'R' || g) = 'pending') from generate_series(1, 3) g) = 3
        and (select count(*) filter (where public.dash_scan_access(:'ks', 'device-rate-scan-0000000000' || lpad(g::text, 4, '0'), 'R' || g) = 'pending') from generate_series(1, 3) g) = 3,
        'rate: ten requests in the hour are taken');
select t_ok(public.dash_trades_access(:'kt', 'device-rate-eleventh-trades-0001', 'X') = 'busy' and public.dash_all_access(:'ka', 'device-rate-eleventh-all-0000001', 'X') = 'busy'
        and public.dash_scan_access(:'ks', 'device-rate-eleventh-scan-000001', 'X') = 'busy', 'rate: the eleventh is busy on every link');
select t_ok(public.dash_trades_access(:'kt', :'d_old_t', '') = 'approved', 'rate: an approved device is not held up by the limit');
reset role;
select t_ok((select count(*) from dash.trade_access where id in (md5('device-rate-eleventh-trades-0001'), md5('all:device-rate-eleventh-all-0000001'), md5('scan:device-rate-eleventh-scan-000001'))) = 0, 'rate: a busy answer stores nothing');

-- ---------- the generator ----------
create temp table t_codes as select dash.share_code() c from generate_series(1, 20000);
select t_ok((select bool_and(c ~ '^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{8}$') from t_codes), 'generator: 20,000 codes, each 8 characters, none of 0 O 1 I L');
select t_ok((select count(distinct c) from t_codes) = 20000, 'generator: 20,000 codes, no repeat');
select t_ok((select count(*) = 31 and min(n) > 4600 and max(n) < 5750 from (select ch, count(*) n from t_codes, regexp_split_to_table(c, '') ch group by ch) x),
            'generator: all 31 characters used, each within 10% of an even share (160,000 draws)');
select t_ok((select count(*) = 8 and min(k) = 31 from (select pos, count(distinct substr(c, pos, 1)) k from t_codes, generate_series(1, 8) pos group by pos) x), 'generator: every position uses all 31 characters');
select t_ok(dash.share_code_norm(' ab-cd ef_gh. ') = 'ABCDEFGH' and dash.share_code_norm(null) = '', 'normaliser: spaces, hyphens, punctuation and case dropped');
select 'ALL PASSED';
