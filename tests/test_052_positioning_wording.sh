#!/usr/bin/env bash
# Migration 052 on a throwaway Postgres 16 (never a real database): 009's positioning functions over made-up series.
# Run: bash tests/test_052_positioning_wording.sh        PGBIN=/path/to/postgres/bin overrides the default.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
PGBIN="${PGBIN:-/usr/lib/postgresql/16/bin}"
dir="$(mktemp -d /tmp/positioning_wording.XXXXXX)"
as_pg() { if [ "$(id -u)" = 0 ]; then runuser -u postgres -- "$@"; else "$@"; fi; }
trap 'as_pg "$PGBIN/pg_ctl" -D "$dir/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$dir"' EXIT
sed -n '/^create or replace function dash.pos_meta()/,/^\$\$;/p;/^create or replace function dash.pos_market()/,/^\$\$;/p;/^create or replace function dash.pos_rows()/,/^\$\$;/p;/^create or replace function dash.positioning_extremes()/,/^\$\$;/p' \
  "$repo/supabase/migrations/009_positioning.sql" > "$dir/009.sql"
cp "$repo/supabase/migrations/052_positioning_wording.sql" "$dir/052.sql"
cat > "$dir/schema.sql" <<'SQL'
create schema dash; create schema msd;
create table msd.series (series_id text primary key, frequency text, unit text, expected_lag_days int);
create table msd.markets (market_id text primary key, close_series_id text, close_sign int, asset_class text);
create table msd.positioning_measures (series_id text, market_id text, status text, gap_note text, sign_note text);
create table msd.observations (series_id text, as_of date, value numeric, vintage_date date default current_date);
SQL
cat > "$dir/data.sql" <<'SQL'
-- 158 weekly readings per series: 1..158 in order, then the latest one is overwritten.
create function pg_temp.feed(id text, latest numeric, shift numeric default 0) returns void language sql as $$
  insert into msd.series values (id, 'W', 'x', 3);
  insert into msd.observations (series_id, as_of, value)
  select id, current_date - 7 * (158 - i), case when i = 158 then latest else i + shift end from generate_series(1, 158) i;
$$;
insert into msd.markets select market_id, null, 1, 'X' from dash.pos_market();
select pg_temp.feed('EQ_NDX.POS_TFF_LEV_NET_NQ', 150.5);                 -- long, 7 readings higher
select pg_temp.feed('EQ_SPX.POS_TFF_LEV_NET_ES', -10.5, -168);           -- short, every other reading lower
select pg_temp.feed('CM_WTI.POS_CFTC_MM_NET', -165.5, -168);             -- short, 2 readings lower
select pg_temp.feed('CM_HH.POS_CFTC_MM_NET', -500, -168);                -- short, nothing lower
select pg_temp.feed('CM_GOLD.POS_CFTC_MM_NET', 80.5);                    -- mid-range
select pg_temp.feed('EQ_N225.POS_JPX_FOREIGN_NET_W', -165.5, -168);      -- outflow, 2 bigger ones
select pg_temp.feed('RT_JGB10.POS_JSDA_INVESTOR_NET_M', -10.5, -168);    -- still an outflow, the smallest
select pg_temp.feed('FX_USDINR.POS_INR_IV_RR25_1M_FBIL', 3.5);           -- INR upside (lean -1), 3 lower
select pg_temp.feed('RT_UST10.POS_TFF_LEV_NET_TY', -165.5, -168);        -- basis trade, 2 lower
select pg_temp.feed('EQ_SPX.POS_AAII_BULL_BEAR', 153.5);                 -- bullish, 4 higher
SQL
cat > "$dir/check.sql" <<'SQL'
do $$
declare r record; got text;
begin
  for r in select * from (values
    ('EQ_NDX.POS_TFF_LEV_NET_NQ', 'among the most long Nasdaq 100 in 3 years (8th of 157 readings)'),
    ('EQ_SPX.POS_TFF_LEV_NET_ES', 'least short S&P 500 in 3 years'),
    ('CM_WTI.POS_CFTC_MM_NET', 'among the most short WTI in 3 years (2nd of 157 readings)'),
    ('CM_HH.POS_CFTC_MM_NET', 'most short Henry Hub in 3 years'),
    ('CM_GOLD.POS_CFTC_MM_NET', null),
    ('EQ_N225.POS_JPX_FOREIGN_NET_W', 'among the biggest outflows from Nikkei in 3 years (2nd of 157 readings)'),
    ('RT_JGB10.POS_JSDA_INVESTOR_NET_M', 'smallest outflow from JGBs in 3 years'),
    ('FX_USDINR.POS_INR_IV_RR25_1M_FBIL', 'options price the most INR upside in 3 years except for 2 of 157 readings'),
    ('RT_UST10.POS_TFF_LEV_NET_TY', 'leveraged funds among the most short in 3 years (2nd of 157 readings): basis trade near its largest'),
    ('EQ_SPX.POS_AAII_BULL_BEAR', 'among the most bullish on S&P 500 in 3 years (5th of 157 readings)')) v(id, want)
  loop
    select x->>'read' into got from dash.pos_rows() x where x->>'id' = r.id;
    if got is distinct from r.want then raise exception '% reads "%", expected "%"', r.id, got, r.want; end if;
  end loop;
end $$;
SQL
chmod -R a+rX "$dir"; [ "$(id -u)" = 0 ] && chown postgres "$dir"
as_pg "$PGBIN/initdb" -D "$dir/data" -A trust >/dev/null
as_pg "$PGBIN/pg_ctl" -D "$dir/data" -o "-p 54419 -k $dir -c listen_addresses=''" -l "$dir/log" -w start >/dev/null
sql() { as_pg "$PGBIN/psql" -h "$dir" -p 54419 -X -q -v ON_ERROR_STOP=1 -d postgres "$@"; }
cd /
sql -f "$dir/schema.sql" -f "$dir/009.sql" -f "$dir/data.sql" >/dev/null
sql -At -c "create table before as select r from dash.pos_rows() r"
sql -f "$dir/052.sql"
sql -f "$dir/check.sql"
# Everything but the wording is untouched, and the same rows still carry the words R02 and R09 match on.
sql -At -c "select 'fields changed besides read: ' || count(*) from (select r - 'read' from before except select r - 'read' from dash.pos_rows() r) x"
sql -At -c "select 'rows whose rule words changed: ' || string_agg(b.r->>'id', ', ') from before b join dash.pos_rows() n on n->>'id' = b.r->>'id'
  where substring(b.r->>'read' from 'most long|most short|least long|least short|biggest inflow|biggest outflow|most bullish|most bearish|options price the most')
        is distinct from substring(n->>'read' from 'most long|most short|least long|least short|biggest inflow|biggest outflow|most bullish|most bearish|options price the most')"
sql -f "$dir/052.sql" 2>&1 | grep -o "already applied"
sql -c "create or replace function dash.pos_rows() returns setof jsonb language sql as 'select null::jsonb'"
if sql -f "$dir/052.sql" >/dev/null 2>"$dir/err"; then echo "GUARD FAILED"; exit 1; fi
grep -o "not the 009 body, nothing changed" "$dir/err"
echo "052 OK"
