#!/usr/bin/env bash
# Migration 078 on a throwaway Postgres 16 (never a real database): 009's functions + 052, over made-up series.
# Run: bash tests/test_078_positioning_with_options.sh        PGBIN=/path/to/postgres/bin overrides the default.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
PGBIN="${PGBIN:-/usr/lib/postgresql/16/bin}"
dir="$(mktemp -d /tmp/positioning_options.XXXXXX)"
as_pg() { if [ "$(id -u)" = 0 ]; then runuser -u postgres -- "$@"; else "$@"; fi; }
trap 'as_pg "$PGBIN/pg_ctl" -D "$dir/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$dir"' EXIT
for f in pos_meta pos_market pos_rows pos_board pos_history positioning_extremes; do
  sed -n "/^create or replace function dash.$f(/,/^\\\$\\\$;/p" "$repo/supabase/migrations/009_positioning.sql"
done > "$dir/009.sql"
cp "$repo"/supabase/migrations/{052_positioning_wording,078_positioning_with_options}.sql "$dir/"
cat > "$dir/schema.sql" <<'SQL'
create role anon; create role authenticated;
create schema dash; create schema msd;
create table msd.series (series_id text primary key, frequency text, unit text, expected_lag_days int);
create table msd.markets (market_id text primary key, close_series_id text, close_sign int, asset_class text);
create table msd.positioning_measures (series_id text, market_id text, measure text, status text, gap_note text, sign_note text);
create table msd.observations (series_id text, as_of date, value numeric, vintage_date date default current_date);
SQL
cat > "$dir/data.sql" <<'SQL'
insert into msd.markets select market_id, null, 1, 'X' from dash.pos_market();
insert into msd.series select series_id || x, 'W', 'x', 3 from dash.pos_meta(), (values (''), ('_OPT')) v(x)
 where series_id ~ '\.POS_(COT|TFF|CFTC)_' or series_id = 'CM_BRENT.POS_ICE_COT_MM_NET';
-- Every Tuesday since mid-2015 (i = 0 is the newest): futures only falls to -i, with options it is 1000 higher.
insert into msd.observations (series_id, as_of, value)
select s.series_id, d.t - 7 * i, case when s.series_id ~ '_OPT$' then 1000 + i else i - 50 end
  from msd.series s, (select date_trunc('week', current_date)::date - 6 t) d, generate_series(0, 600) i;
-- A second report in the newest week, Thursday after the Tuesday: it must replace the Tuesday one, not count beside it.
insert into msd.observations (series_id, as_of, value)
select series_id, date_trunc('week', current_date)::date - 4, case when series_id ~ '_OPT$' then 999 else -51 end from msd.series;
SQL
cat > "$dir/check.sql" <<'SQL'
do $$
declare b jsonb := dash.pos_board(); r jsonb; h jsonb; e jsonb := dash.positioning_extremes(); n int := 0;
begin
  for r in select x from jsonb_array_elements(b->'rows') x loop
    n := n + 1;
    if r->>'id' !~ '_OPT$' or r->>'label' !~ 'futures and options' then raise exception 'row without options: %', r; end if;
    if (r->>'v')::int <> 999 or (r->'fut'->>'v')::int <> -51 then raise exception 'wrong newest report: %', r; end if;
    if not (r->>'split')::boolean then raise exception 'split not marked: %', r; end if;
    if (r->>'pct')::numeric <> 0 or (r->'fut'->>'pct')::numeric <> 0 then raise exception 'wrong percentile: %', r; end if;
    if r->>'id' ~ 'POS_(COT|TFF|CFTC)_' then
      if (r->>'n3')::int <> (r->'fut'->>'n3')::int then raise exception 'different windows: %', r; end if;
      if (r->>'d')::date - (r->>'d4')::date < 28 then raise exception 'two reports of one week counted: %', r; end if;
      h := dash.pos_history(r->>'id');
      if jsonb_array_length(h->'pts') <> (r->>'n3')::int then raise exception 'chart % v table %', jsonb_array_length(h->'pts'), r->>'n3'; end if;
    end if;
  end loop;
  if n <> 16 then raise exception '% rows', n; end if;
  if jsonb_array_length(e->'items') <> 16 or e->'items'->0->>'line' !~ 'futures only -51 \(3y pct 0\) ON THE OTHER SIDE' then raise exception 'extremes: %', e->'items'->0; end if;
  if dash.pos_beside('{"id":"EQ_SPX.POS_VIX_TERM","d":"2026-12-28","v":1}') <> '{"id":"EQ_SPX.POS_VIX_TERM","d":"2026-12-28","v":1}' then raise exception 'other rows must not change'; end if;
end $$;
SQL
chmod -R a+rX "$dir"; [ "$(id -u)" = 0 ] && chown postgres "$dir"
as_pg "$PGBIN/initdb" -D "$dir/data" -A trust >/dev/null
as_pg "$PGBIN/pg_ctl" -D "$dir/data" -o "-p 54420 -k $dir -c listen_addresses=''" -l "$dir/log" -w start >/dev/null
sql() { as_pg "$PGBIN/psql" -h "$dir" -p 54420 -X -q -v ON_ERROR_STOP=1 -d postgres "$@"; }
cd /
sql -f "$dir/schema.sql" -f "$dir/009.sql" -f "$dir/052_positioning_wording.sql" >/dev/null
if sql -f "$dir/078_positioning_with_options.sql" >/dev/null 2>"$dir/err"; then echo "GUARD FAILED"; exit 1; fi
grep -o "the backfill of 077 is not complete" "$dir/err"
sql -f "$dir/data.sql" -f "$dir/078_positioning_with_options.sql" -f "$dir/check.sql"
sql -f "$dir/078_positioning_with_options.sql" -f "$dir/check.sql"    # a second run changes nothing
echo "078 OK"
