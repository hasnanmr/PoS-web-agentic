#!/usr/bin/env bash
# One-time data copy from the Supabase database to the on-prem database (ADR 0002).
# Runbook: docs/operations/onprem-database.md, "Copy the data from Supabase".
#
#   SOURCE_DB_URL=postgresql://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:5432/postgres \
#   TARGET_DB_URL=postgresql://postgres:<pw>@<on-prem host>:5432/<db> \
#   scripts/onprem/copy-from-supabase.sh [--verify-only]
#
# Before running:
# - TARGET is migrated to head (python -m app.tools.migrate) and holds no app data yet.
# - Writes are stopped (backend and worker scaled to 0), so SOURCE does not change mid-copy.
# - Both URLs use an owner/superuser role; TARGET must be a superuser for --disable-triggers
#   (append-only and audit triggers must not fire on copied rows).
# - pg_dump/psql are at least the SOURCE server's major version.
#
# Copies only schema `app` (data only: the schema comes from our migrations). Supabase Auth
# users stay in Supabase; app.users.id keeps matching their ids. Storage objects stay in
# Supabase Storage. Then compares the row count of every app table on both sides.
set -euo pipefail
: "${SOURCE_DB_URL:?set SOURCE_DB_URL (Supabase, owner role, session pooler :5432)}"
: "${TARGET_DB_URL:?set TARGET_DB_URL (on-prem, superuser)}"
verify_only=0
[ "${1:-}" = "--verify-only" ] && verify_only=1

q() { psql "$1" -v ON_ERROR_STOP=1 -X -q -tA -c "$2"; }

tables_sql="select format('%I.%I', schemaname, tablename) from pg_tables
            where schemaname = 'app' order by 1"

if [ "$verify_only" = 0 ]; then
  src_rev="$(q "$SOURCE_DB_URL" "select version_num from alembic.alembic_version")"
  dst_rev="$(q "$TARGET_DB_URL" "select version_num from alembic.alembic_version")"
  echo "source revision: $src_rev · target revision: $dst_rev"
  if [[ "$dst_rev" < "$src_rev" ]]; then
    echo "target is behind source: migrate the target to head first" >&2; exit 1
  fi
  if [ "$(q "$TARGET_DB_URL" "select (select count(*) from app.tenants) + (select count(*) from app.users)")" != 0 ]; then
    echo "target already has tenants or users: refusing to copy over existing data" >&2; exit 1
  fi

  dump="$(mktemp -t thinker-app-data.XXXXXX)"
  trap 'rm -f "$dump"' EXIT
  echo "dumping schema app from source…"
  pg_dump "$SOURCE_DB_URL" --data-only --schema=app --no-owner --no-privileges \
    --disable-triggers --format=plain --file="$dump" 2> >(grep -v "circular foreign-key\|detail: \|hint: " >&2)
  # A newer pg_dump than the target server emits settings the target does not know.
  sed -i.bak '/^SET transaction_timeout/d' "$dump" && rm -f "$dump.bak"
  echo "loading into target (one transaction)…"
  psql "$TARGET_DB_URL" -v ON_ERROR_STOP=1 -X -q --single-transaction -f "$dump" -o /dev/null
fi

echo "comparing row counts…"
fail=0
while read -r t; do
  [ -n "$t" ] || continue
  a="$(q "$SOURCE_DB_URL" "select count(*) from $t" 2>/dev/null || echo "missing")"
  b="$(q "$TARGET_DB_URL" "select count(*) from $t")"
  if [ "$a" = "$b" ] || { [ "$a" = missing ] && [ "$b" = 0 ]; }; then printf 'ok    %-45s %s\n' "$t" "$b"
  else printf 'DIFF  %-45s source=%s target=%s\n' "$t" "$a" "$b"; fail=1; fi
done < <(q "$TARGET_DB_URL" "$tables_sql")
[ "$fail" = 0 ] && echo "all app tables match" || { echo "row counts differ" >&2; exit 1; }
