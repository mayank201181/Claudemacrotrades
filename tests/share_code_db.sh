#!/usr/bin/env bash
# Runs tests/share_code_db.sql on a throwaway Postgres 16 (never a real database).
# Run: bash tests/share_code_db.sh        PGBIN=/path/to/postgres/bin overrides the default.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
PGBIN="${PGBIN:-/usr/lib/postgresql/16/bin}"
dir="$(mktemp -d /tmp/share_code_db.XXXXXX)"
as_pg() { if [ "$(id -u)" = 0 ]; then runuser -u postgres -- "$@"; else "$@"; fi; }
[ "$(id -u)" = 0 ] && chown postgres "$dir"
trap 'as_pg "$PGBIN/pg_ctl" -D "$dir/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$dir"' EXIT
as_pg "$PGBIN/initdb" -D "$dir/data" -A trust >/dev/null
as_pg "$PGBIN/pg_ctl" -D "$dir/data" -o "-p 54417 -k $dir -c listen_addresses=''" -l "$dir/log" -w start >/dev/null
as_pg "$PGBIN/psql" -h "$dir" -p 54417 -X -q -d postgres -c 'create database share_code_test' >/dev/null
cd /
as_pg "$PGBIN/psql" -h "$dir" -p 54417 -X -d share_code_test -f "$here/share_code_db.sql"
