-- Readiness reports whether the database is at the code's migration head (/readyz
-- "migrations"), so a deploy whose migrations never ran fails the smoke test instead of
-- serving on an old schema (on-prem DB, ADR 0002). app_backend has no access to schema
-- `alembic`; this function exposes only the revision id.

create function app.schema_revision() returns text
language sql stable security definer set search_path = '' as $$
  select version_num from alembic.alembic_version limit 1
$$;

revoke execute on function app.schema_revision() from public;
grant execute on function app.schema_revision() to app_backend;
