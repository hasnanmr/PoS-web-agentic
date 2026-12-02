# On-prem database (ADR 0002)

The app database is a Postgres server on our Linux machine. Railway services reach it only through the `postgres-proxy` service (Tailscale) at `postgres-proxy.railway.internal:<LISTEN_PORT>`. Supabase keeps Auth and Storage (`docs/operations/supabase-provisioning.md`).

## Server requirements

- PostgreSQL 16 or newer (CI tests on 16), with the contrib package (`btree_gist`).
- A database for the app (e.g. `thinker`). A superuser or owner role for migrations and the one-time copy.
- Daily backups and WAL archiving (PITR) set up by us: Supabase no longer does this.
- `listen_addresses` and `pg_hba.conf` allow the Tailscale address of `postgres-proxy` only, with `scram-sha-256`. Use `hostssl` if the server has a certificate.

## Railway variables

| Service | Variable | Value |
|---|---|---|
| `postgres-proxy` | `TARGET_ADDR`, `LISTEN_PORT`, `TS_AUTH_KEY`, `TS_HOSTNAME` | already set |
| `backend` | `DATABASE_URL` | `postgresql://app_backend:<pw>@postgres-proxy.railway.internal:<LISTEN_PORT>/<db>`: the API always connects as `app_backend` so RLS applies |
| `backend` | `MIGRATION_DATABASE_URL` | the same host with the owner role: used only by the pre-deploy command `python -m app.tools.migrate` |
| `worker` | `DATABASE_URL` | same as backend |

Railway service settings for `backend` (set them in the dashboard: `railway up` deploys did not apply `backend/railway.toml`, checked 2026-12-02):
- **Pre-deploy command:** `python -m app.tools.migrate`
- **Healthcheck path:** `/readyz`

Check after each deploy: `/readyz` returns `"checks": {"database": "ok", "migrations": "ok"}` and `"schema": {"database": …, "code": …}` with both at the same revision. `migrations: behind` (503) means the migrations did not run. The pre-deploy log starts with JSON lines `migrate start` (target host, database and user, no password) and ends with `migrate done` or `migrate failed`.

Unchanged: `SUPABASE_URL`, `SUPABASE_JWKS_URL`, `SUPABASE_JWT_ISSUER`, `SUPABASE_SERVICE_ROLE_KEY` (Auth admin API and Storage).

## First setup

1. Create the database. Run the migrations once by hand from a machine on the tailnet, or let the first backend deploy do it (pre-deploy):
   `MIGRATION_DATABASE_URL=<owner URL> uv run python -m app.tools.migrate`
2. Set the password of the role the migrations created: `alter role app_backend password '…';`. Put it in `DATABASE_URL`.
3. Do not run `supabase/tests/supabase_shim.sql` here. That shim is for CI only. Migrations skip the Supabase-only parts (`auth.users` foreign keys, the Storage bucket) on plain Postgres.

## Copy the data from Supabase (one time)

Run from a machine that reaches both databases (e.g. the Linux server itself), with `pg_dump`/`psql` at least the Supabase server's major version.

1. **Freeze writes:** scale `backend` and `worker` on Railway to 0 replicas (or put up maintenance). Do not touch Supabase Auth.
2. **Target at head:** step 1 of "First setup". The target must be empty (no tenants or users).
3. **Copy and check:**
   ```sh
   SOURCE_DB_URL='postgresql://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:5432/postgres' \
   TARGET_DB_URL='postgresql://postgres:<pw>@localhost:5432/<db>' \
   scripts/onprem/copy-from-supabase.sh
   ```
   It refuses if the target is behind the source or already has data. It loads in one transaction and compares row counts of every `app` table. `--verify-only` repeats only the check.
4. **Point the backend at on-prem:** set `DATABASE_URL` and `MIGRATION_DATABASE_URL` as above (backend and worker). Deploy this branch (merge to `main`). Scale back to 1.
5. **Turn off the Supabase hook right after the new backend is live:** Supabase dashboard → Authentication → Hooks → Custom Access Token → disable. Do it in this order: the old backend needs the hook's claims, the new one ignores them. While the hook is on, it reads the old Supabase copy of `app.users` and would block owners or staff invited after the cutover.
6. **Smoke test:** an owner and a staff member log in and see their data. An invited owner without a business sees O1. A deactivated staff member gets "Akun dinonaktifkan". Upload a menu photo (Storage still on Supabase).
7. **Keep the Supabase copy read-only for a week** as a fallback, then drop schema `app` there. Keep `auth` and `storage`.

**Rollback (before step 7):** set `DATABASE_URL` back to the Supabase pooler URL, re-enable the hook, and redeploy the previous backend. Writes made on-prem after the cutover would be lost, so decide within the maintenance window.
