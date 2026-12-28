#!/usr/bin/env bash
# Runs tests/share_all_db.sql on a throwaway Postgres 16 (never a real database): what the whole-dashboard link serves since 067, and to whom since 068 (15 days).
# Run: bash tests/share_all_db.sh        PGBIN=/path/to/postgres/bin overrides the default.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
PGBIN="${PGBIN:-/usr/lib/postgresql/16/bin}"
dir="$(mktemp -d /tmp/share_all_db.XXXXXX)"
as_pg() { if [ "$(id -u)" = 0 ]; then runuser -u postgres -- "$@"; else "$@"; fi; }
[ "$(id -u)" = 0 ] && chown postgres "$dir"
trap 'as_pg "$PGBIN/pg_ctl" -D "$dir/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$dir"' EXIT
# The test reads the migrations, which the postgres user may not reach in a private checkout.
mkdir "$dir/repo" "$dir/repo/supabase" && cp -r "$here/../supabase/migrations" "$dir/repo/supabase/" && mkdir "$dir/repo/tests" && cp "$here/share_all_db.sql" "$dir/repo/tests/" && chmod -R a+rX "$dir/repo"
as_pg "$PGBIN/initdb" -D "$dir/data" -A trust >/dev/null
as_pg "$PGBIN/pg_ctl" -D "$dir/data" -o "-p 54418 -k $dir -c listen_addresses=''" -l "$dir/log" -w start >/dev/null
as_pg "$PGBIN/psql" -h "$dir" -p 54418 -X -q -d postgres -c 'create database share_all_test' >/dev/null
cd /
as_pg "$PGBIN/psql" -h "$dir" -p 54418 -X -d share_all_test -f "$dir/repo/tests/share_all_db.sql"
