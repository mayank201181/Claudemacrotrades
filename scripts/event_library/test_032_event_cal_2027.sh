#!/usr/bin/env bash
# Runs supabase/migrations/032_event_cal_2027.sql twice on a scratch local Postgres 16 against a stub of
# dash.event_cal (column definitions of migration 016 = the live table, read 9 Dec 2026) holding the 27 rows the
# live table had from 10 Dec 2026 on, and checks: no error, 315 rows added, second run changes nothing, the rows
# that were there before are byte-identical, a pre-existing row with a colliding event_id is left alone, and a
# damaged row of this load is repaired by a rerun.   Usage: bash scripts/event_library/test_032_event_cal_2027.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; SQL="$HERE/../../supabase/migrations/032_event_cal_2027.sql"
BIN=/usr/lib/postgresql/16/bin; D="$(mktemp -d /tmp/pg032.XXXXXX)"; PORT=54932
cp "$SQL" "$D/032.sql"; chmod -R a+rX "$D"; mkdir "$D/data" "$D/sock"; chown -R postgres "$D/data" "$D/sock"
as_pg() { if [ "$(id -u)" = 0 ]; then runuser -u postgres -- "$@"; else "$@"; fi; }
as_pg $BIN/initdb -D "$D/data" -A trust -U postgres >/dev/null
as_pg $BIN/pg_ctl -D "$D/data" -o "-p $PORT -k $D/sock -c listen_addresses=''" -l "$D/sock/log" -w start >/dev/null
trap 'as_pg $BIN/pg_ctl -D "$D/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$D"' EXIT
P() { as_pg $BIN/psql -h "$D/sock" -p $PORT -U postgres -v ON_ERROR_STOP=1 -qAt "$@"; }
fail() { echo "FAIL: $*"; exit 1; }

P <<'SQL'
create schema dash;
create table dash.event_type (event_type text primary key);
insert into dash.event_type select unnest(string_to_array('AU_CPI AU_EMPLOYMENT AU_RBA CA_BOC CA_LFS CH_SNB CN_CPI CN_GDP CN_LPR CN_PMI_NBS CN_TRADE EZ_ECB EZ_HICP_FLASH ID_BI IN_RBI JP_BOJ JP_CPI JP_GDP JP_TANKAN KR_BOK KR_CPI KR_GDP MY_BNM NO_NORGES NZ_RBNZ OPEC_MEETING PH_BSP SE_RIKSBANK SG_MAS TH_BOT TW_CBC TW_CPI TW_GDP UK_BOE UK_CPI US_CPI US_EIA_CRUDE US_FOMC_DECISION US_FOMC_MINUTES US_GDP_ADV US_ISM_MFG US_JOLTS US_NFP US_PCE US_PPI US_REFUNDING_FINANCING US_REFUNDING_STATEMENT US_RETAIL_SALES', ' '));
create table dash.event_cal (
  event_id text primary key,
  event_type text not null references dash.event_type,
  local_date date not null,
  ts_utc timestamptz,
  ts_quality text,
  scheduled boolean not null default true,
  is_proxy boolean not null default false,
  notes text,
  run_id text
);
create index event_cal_type_date on dash.event_cal (event_type, local_date);
-- the live rows from 10 Dec 2026 on (read-only select, 9 Dec 2026): id, utc time (blank = date only), proxy
insert into dash.event_cal (event_id, event_type, local_date, ts_utc, ts_quality, is_proxy, run_id)
select f[1], regexp_replace(f[1], '_\d{8}$', ''), to_date(right(f[1], 8), 'YYYYMMDD'), nullif(f[2], '')::timestamptz,
  case when f[2] = '' then 'date_only' else 'standard_time' end, f[3] = '1', 'evlib_plain_20261012T0448Z'
from (select string_to_array(x, '|') f from unnest(array[
 'CH_SNB_20261210|2026-12-10 08:30+00|0','US_CPI_20261210|2026-12-10 13:30+00|0','US_PPI_20261215|2026-12-15 13:30+00|0',
 'ID_BI_20261216|2026-12-16 07:00+00|0','SE_RIKSBANK_20261216|2026-12-16 08:30+00|0','US_EIA_CRUDE_20261216|2026-12-16 15:30+00|0',
 'US_RETAIL_SALES_20261216|2026-12-16 13:30+00|0','EZ_ECB_20261217|2026-12-17 13:15+00|0','NO_NORGES_20261217|2026-12-17 09:00+00|0',
 'PH_BSP_20261217||0','TW_CBC_20261217|2026-12-17 08:30+00|0','UK_BOE_20261217|2026-12-17 12:00+00|0','JP_BOJ_20261218||0',
 'JP_CPI_20261218|2026-12-17 23:30+00|0','CN_LPR_20261221||1','TH_BOT_20261223|2026-12-23 07:00+00|0',
 'US_EIA_CRUDE_20261223|2026-12-23 15:30+00|0','US_PCE_20261223|2026-12-23 13:30+00|0','US_EIA_CRUDE_20261230|2026-12-30 15:30+00|0',
 'US_FOMC_MINUTES_20261230||1','CN_PMI_NBS_20261231|2026-12-31 01:30+00|0','US_ISM_MFG_20270104||1','US_ISM_MFG_20270105||1',
 'AU_CPI_20270106|2027-01-06 00:30+00|0','US_EIA_CRUDE_20270106||1','CA_LFS_20270108|2027-01-08 13:30+00|0',
 'US_NFP_20270108|2027-01-08 13:30+00|0']) x) s;
-- a row somebody else loaded under an id this migration also carries: must survive untouched
insert into dash.event_cal (event_id, event_type, local_date, ts_utc, ts_quality, notes, run_id)
values ('US_NFP_20270205', 'US_NFP', '2027-02-05', '2027-02-05 13:31+00', 'standard_time', 'keep me', 'someone_else');
SQL
sum_old() { P -c "select count(*) || ':' || md5(string_agg(t::text, '|' order by event_id)) from dash.event_cal t where run_id is distinct from 'cal2027_032'"; }
sum_all() { P -c "select count(*) || ':' || md5(string_agg(t::text, '|' order by event_id)) from dash.event_cal t"; }
OLD0="$(sum_old)"; [ "${OLD0%%:*}" = 28 ] || fail "stub rows $OLD0"

P -f "$D/032.sql" > "$D/sock/run1.out" || fail "first run errored"
A1="$(sum_all)"; [ "$(sum_old)" = "$OLD0" ] || fail "first run changed pre-existing rows"
N1="$(P -c "select count(*) from dash.event_cal where run_id = 'cal2027_032'")"; [ "$N1" = 314 ] || fail "expected 314 new rows beside the colliding id, got $N1"
P -f "$D/032.sql" > "$D/sock/run2.out" || fail "second run errored"
[ "$(sum_all)" = "$A1" ] || fail "second run changed the table"
[ "$(sum_old)" = "$OLD0" ] || fail "second run changed pre-existing rows"
cmp -s "$D/sock/run1.out" "$D/sock/run2.out" || fail "read-back differs between runs"
[ "$(P -c "select notes from dash.event_cal where event_id = 'US_NFP_20270205'")" = 'keep me' ] || fail "colliding row was overwritten"

# without the colliding row the load is the full 315; a damaged row of this load is repaired by a rerun
P -c "delete from dash.event_cal where event_id = 'US_NFP_20270205'" ; P -f "$D/032.sql" >/dev/null
[ "$(P -c "select count(*) from dash.event_cal where run_id = 'cal2027_032'")" = 315 ] || fail "expected 315 rows"
A3="$(sum_all)"
P -c "update dash.event_cal set local_date = '2027-06-10', ts_utc = null where event_id = 'US_FOMC_DECISION_20270609'"; P -f "$D/032.sql" >/dev/null
[ "$(sum_all)" = "$A3" ] || fail "rerun did not repair a damaged row of this load"

P <<'SQL' | grep -v '^ok$' && fail "content checks" || true
select case when count(*) = 0 then 'ok' else 'dup ids' end from (select event_id from dash.event_cal group by 1 having count(*) > 1) d;
select case when count(*) = 0 then 'ok' else 'id does not match type and date: ' || min(event_id) end from dash.event_cal where event_id <> event_type || '_' || to_char(local_date, 'YYYYMMDD');
select case when count(*) = 0 then 'ok' else 'date_only row with a time or timed row without one: ' || min(event_id) end from dash.event_cal where (ts_quality = 'date_only') <> (ts_utc is null);
select case when count(*) = 0 then 'ok' else 'bad ts_quality: ' || min(event_id) end from dash.event_cal where ts_quality not in ('exact', 'standard_time', 'date_only');
select case when count(*) = 0 then 'ok' else 'utc time more than a day from the local date: ' || min(event_id) end from dash.event_cal where ts_utc is not null and abs(ts_utc::date - local_date) > 1;
select case when count(*) = 0 then 'ok' else 'row of this load without a note: ' || min(event_id) end from dash.event_cal where run_id = 'cal2027_032' and coalesce(notes, '') = '';
select case when count(*) = 0 then 'ok' else 'proxy row with a time: ' || min(event_id) end from dash.event_cal where run_id = 'cal2027_032' and is_proxy and ts_utc is not null;
select case when max(local_date) = date '2027-12-29' and min(local_date) filter (where run_id = 'cal2027_032') = date '2026-12-14' then 'ok' else 'range' end from dash.event_cal;
select case when count(*) = 7 and bool_and(extract(isodow from local_date) = 3) then 'ok' else 'FOMC 2027 is not 7 Wednesdays' end from dash.event_cal where event_type = 'US_FOMC_DECISION' and local_date >= '2027-01-01';
select case when count(*) = 0 then 'ok' else 'weekend row: ' || min(event_id) end from dash.event_cal where run_id = 'cal2027_032' and extract(isodow from local_date) > 5;
SQL
echo "--- read-back of the second run"; cat "$D/sock/run2.out"
echo "PASS: 032_event_cal_2027.sql ran twice, 315 rows, idempotent, earlier rows untouched"
