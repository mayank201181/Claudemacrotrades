#!/usr/bin/env bash
# Scorer tests on a scratch local Postgres 16 (never the live project). Usage: bash scripts/weekly_review/tests/run_tests.sh
# Builds two databases from the repo's own files: scorer_base (the review_inputs body of migration 020, which is what
# the live database runs since 9 Dec 2026) and scorer_new (the same, then 036 applied twice), loads synthetic cards
# into both and runs test_scorer.py. Needs root (runuser) or a postgres login; PGBIN overrides the binaries' folder.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"
PGBIN="${PGBIN:-/usr/lib/postgresql/16/bin}"; W="${SCORER_PG_DIR:-/tmp/scorer_pg_test}"; PORT="${SCORER_PG_PORT:-54737}"
AS=(); [ "$(id -u)" = 0 ] && AS=(runuser -u postgres --)
cd /tmp
if [ ! -d "$W/data" ]; then
  mkdir -p "$W"; [ "$(id -u)" = 0 ] && chown postgres "$W"
  "${AS[@]}" "$PGBIN/initdb" -D "$W/data" -E UTF8 --locale=C >/dev/null
fi
"${AS[@]}" "$PGBIN/pg_isready" -q -h "$W" -p "$PORT" || "${AS[@]}" "$PGBIN/pg_ctl" -D "$W/data" -w -o "-p $PORT -k $W -c listen_addresses='' -c timezone=UTC" -l "$W/log" start >/dev/null
trap '"${AS[@]}" "$PGBIN/pg_ctl" -D "$W/data" -m fast stop >/dev/null 2>&1 || true' EXIT
PSQL=("${AS[@]}" "$PGBIN/psql" -h "$W" -p "$PORT" -X -q -v ON_ERROR_STOP=1)
M="$REPO/supabase/migrations"
TMP="$(mktemp -d)"; chmod 755 "$TMP"
# the 020 body of dash.review_inputs, cut verbatim out of the migration file
python3 -I - "$M/020_audit_a14.sql" > "$TMP/ri_020.sql" <<'PY'
import sys
s = open(sys.argv[1], encoding='utf-8').read()
a = s.index('create or replace function dash.review_inputs'); b = s.index('end $fn$;', a) + len('end $fn$;')
sys.stdout.write(s[a:b] + '\n')
PY
chmod 644 "$TMP/ri_020.sql"
for db in scorer_base scorer_new; do
  "${PSQL[@]}" -d postgres -c "drop database if exists $db" -c "create database $db" 2>/dev/null
  for f in "$HERE/stubs.sql" "$M/001_dash.sql" "$M/008_convexity.sql" "$M/017_exit_basis.sql" "$HERE/test_schema.sql" "$TMP/ri_020.sql" "$HERE/fixtures.sql"; do
    "${PSQL[@]}" -d "$db" -f "$f" >/dev/null
  done
done
# 036 twice on scorer_new: the second paste must change nothing and must not fail
"${PSQL[@]}" -d scorer_new -f "$M/036_scorer_fixes.sql" > "$TMP/readback1.txt"
"${PSQL[@]}" -d scorer_new -f "$M/036_scorer_fixes.sql" > "$TMP/readback2.txt"
cat "$TMP/readback2.txt"
cmp "$TMP/readback1.txt" "$TMP/readback2.txt"
# the guard: a body that is neither 020's nor 036's must stop the paste
"${PSQL[@]}" -d postgres -c "drop database if exists scorer_guard" -c "create database scorer_guard" 2>/dev/null
for f in "$HERE/stubs.sql" "$M/001_dash.sql" "$M/008_convexity.sql" "$M/017_exit_basis.sql" "$HERE/test_schema.sql"; do "${PSQL[@]}" -d scorer_guard -f "$f" >/dev/null; done
"${PSQL[@]}" -d scorer_guard -c "create function dash.review_inputs(p_days int default 7) returns jsonb language sql as \$\$ select '{}'::jsonb \$\$" >/dev/null
if "${PSQL[@]}" -d scorer_guard -f "$M/036_scorer_fixes.sql" >"$TMP/guard.txt" 2>&1; then echo "GUARD FAILED: 036 ran over an unknown body"; exit 1; fi
grep -q "neither the 020 body nor the 036 body" "$TMP/guard.txt" && echo "guard ok: unknown body refused"
[ "$("${PSQL[@]}" -d scorer_guard -At -c "select count(*) from pg_proc where proname = 'card_same_bar'")" = 0 ] && echo "guard ok: nothing left behind"
SCORER_PSQL="${AS[*]} $PGBIN/psql -h $W -p $PORT -X -q -At -v ON_ERROR_STOP=1" SCORER_REPO="$REPO" python3 -I "$HERE/test_scorer.py" -v
