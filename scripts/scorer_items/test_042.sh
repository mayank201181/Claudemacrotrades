#!/usr/bin/env bash
# Tests migration 042 on a scratch local Postgres 16 (never the live project). Usage: bash scripts/scorer_items/test_042.sh
# Builds the weekly review's scratch schema (scripts/weekly_review/tests), applies 020's review_inputs and 036, then
# re-creates 036's body with CRLF line ends (as the live one is stored), loads synthetic rows, applies
# 042 twice (the second paste must change nothing) and checks the guard refuses an unknown body.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; REPO="$(cd "$HERE/../.." && pwd)"; WR="$REPO/scripts/weekly_review/tests"
PGBIN="${PGBIN:-/usr/lib/postgresql/16/bin}"; W="${SCORER_PG_DIR:-/tmp/scorer_pg_test}"; PORT="${SCORER_PG_PORT:-54737}"
AS=(); [ "$(id -u)" = 0 ] && AS=(runuser -u postgres --)
cd /tmp
if [ ! -d "$W/data" ]; then mkdir -p "$W"; [ "$(id -u)" = 0 ] && chown postgres "$W"; "${AS[@]}" "$PGBIN/initdb" -D "$W/data" -E UTF8 --locale=C >/dev/null; fi
"${AS[@]}" "$PGBIN/pg_isready" -q -h "$W" -p "$PORT" || "${AS[@]}" "$PGBIN/pg_ctl" -D "$W/data" -w -o "-p $PORT -k $W -c listen_addresses='' -c timezone=UTC" -l "$W/log" start >/dev/null
trap '"${AS[@]}" "$PGBIN/pg_ctl" -D "$W/data" -m fast stop >/dev/null 2>&1 || true' EXIT
PSQL=("${AS[@]}" "$PGBIN/psql" -h "$W" -p "$PORT" -X -q -v ON_ERROR_STOP=1)
M="$REPO/supabase/migrations"; TMP="$(mktemp -d)"; chmod 755 "$TMP"
python3 -I - "$M/020_audit_a14.sql" "$M/036_scorer_fixes.sql" "$TMP" <<'PY'
import sys
def cut(p):
    s = open(p, encoding='utf-8').read(); a = s.index('create or replace function dash.review_inputs'); b = s.index('end $fn$;', a) + len('end $fn$;')
    return s[a:b] + '\n'
open(sys.argv[3] + '/ri_020.sql', 'w').write(cut(sys.argv[1]))
open(sys.argv[3] + '/ri_036_crlf.sql', 'w', newline='').write(cut(sys.argv[2]).replace('\n', '\r\n'))
PY
chmod 644 "$TMP"/*.sql
cat > "$TMP/extra.sql" <<'SQL'
create table if not exists dash.q_events (model text not null, d date not null, kind text not null, qid text not null, body jsonb not null, primary key (model, d, kind, qid));
create table if not exists dash.trend_run (run_date date primary key);
insert into dash.config (key, value) values ('ingest_token', '"t"') on conflict do nothing;
insert into dash.trades (model, pid, status, tclass, opened, first_seen) values
  ('fable', 'X1', 'closed-stop', 'thematic', '2026-11-02 07:10 SGT', '2026-11-01'),
  ('fable', 'X2', 'closed-stop', 'thematic', '2026-11-02 07:10 SGT', '2026-11-02'),
  ('fable', 'X3', 'open', 'thematic', '2026-12-02 07:10 SGT', '2026-12-01'),
  ('fable', 'X4', 'open', 'macro', '2026-11-17', '2026-11-17');
insert into dash.bars (symbol, interval, ts, o, h, l, c) values ('HYG', '60m', '2026-11-04 20:30:00+00', 77.535, 77.57, 72.5, 77.5),
  ('^VIX', '60m', '2026-11-23 14:00:00+00', 31.16, 35.08, 15.39, 28.07), ('HYG', '60m', '2026-11-04 19:30:00+00', 77.5, 77.6, 77.4, 77.55);
SQL
chmod 644 "$TMP/extra.sql"
for db in s042 s042guard; do "${PSQL[@]}" -d postgres -c "drop database if exists $db" -c "create database $db" 2>/dev/null; done
for f in "$WR/stubs.sql" "$M/001_dash.sql" "$M/008_convexity.sql" "$M/017_exit_basis.sql" "$WR/test_schema.sql" "$TMP/ri_020.sql" "$M/036_scorer_fixes.sql" "$TMP/ri_036_crlf.sql" "$TMP/extra.sql"; do
  "${PSQL[@]}" -d s042 -f "$f" >/dev/null; done
"${PSQL[@]}" -d s042 -At -c "select 'crlf stored: ' || (prosrc like E'%\r%') from pg_proc where oid = 'dash.review_inputs'::regproc"
"${PSQL[@]}" -d s042 -f "$M/042_scorer_items.sql" > "$TMP/rb1.txt"
"${PSQL[@]}" -d s042 -f "$M/042_scorer_items.sql" > "$TMP/rb2.txt"
cat "$TMP/rb1.txt"; cmp "$TMP/rb1.txt" "$TMP/rb2.txt" && echo "second paste: same read-back"
"${PSQL[@]}" -d s042 -At -F' | ' -c "select pid, first_seen from dash.trades order by pid" \
  -c "select symbol, ts, l from dash.bars order by ts" -c "select jsonb_object_keys(dash.review_inputs(7)->'trades_linear')"
# guard
for f in "$WR/stubs.sql" "$M/001_dash.sql" "$M/008_convexity.sql" "$M/017_exit_basis.sql" "$WR/test_schema.sql"; do "${PSQL[@]}" -d s042guard -f "$f" >/dev/null; done
"${PSQL[@]}" -d s042guard -c "create function dash.review_inputs(p_days int default 7) returns jsonb language sql as \$\$ select '{}'::jsonb \$\$" >/dev/null
if "${PSQL[@]}" -d s042guard -f "$M/042_scorer_items.sql" >"$TMP/guard.txt" 2>&1; then echo "GUARD FAILED"; exit 1; fi
grep -q "neither the 036 body nor the 042 body" "$TMP/guard.txt" && echo "guard ok: unknown body refused, nothing applied"
