# ADR 0002: App database on-prem, Supabase for Auth and Storage only

- **Status:** Accepted (2026-12-02, product owner).
- **Supersedes:** the "Supabase hosts Postgres" parts of T-079 (`docs/operations/supabase-provisioning.md` steps 5–7, 9) and T-113 Appendix B.2 (custom access token hook).
- **Related:** ADR 0001 (data residency).

## Context

All application data (schema `app`, Alembic history in schema `alembic`) moves from the Supabase project to a Postgres server on our own Linux machine. Railway reaches that server through the `postgres-proxy` service, a Tailscale proxy on Railway's private network (`postgres-proxy.railway.internal`). The database has no public endpoint.

Supabase stays for:
- **Auth:** invite-only email/password login, invite emails, password reset, JWT signing (JWKS). Login with Google or another OAuth provider, if added later, also stays here.
- **Storage:** the private `menu-photos` bucket (signed URLs, `backend/app/storage.py`).

## Decision

1. **Tenant and role come from our database, not from JWT claims.** The Supabase custom access token hook ran inside the Supabase database and read `app.users`, which now lives on-prem. It is removed (migration `20261202082153_auth_principal_lookup.sql`). The backend verifies the token as before (JWKS, `iss`, `aud`, `exp`), takes only `sub`, and resolves the caller with the SECURITY DEFINER function `app.auth_principal(user_id)`: tenant, role and active status for a user, or `owner_pending` for an open owner invitation. Then it reads the live `app.users` row under RLS as before. `tenant_id`/`app_role` claims, if a token still carries them, are ignored.
2. **Migrations run as the backend's Railway pre-deploy command** (`backend/railway.toml`), because GitHub runners cannot reach the database. They run before the new deployment takes traffic. If they fail, the deploy stops and the previous deployment keeps serving. The GitHub secret `SUPABASE_DB_URL` is no longer used.
3. **Existing data is copied once** from Supabase to on-prem with `scripts/onprem/copy-from-supabase.sh` (data-only dump of schema `app` into a database already migrated to head, then a row count check per table). Runbook: `docs/operations/onprem-database.md`.

## Consequences

- One extra small query per authenticated request (`app.auth_principal`). The API already read `app.users` on every request (Appendix B.7).
- No token refresh is needed after onboarding: the next request already sees the new tenant.
- A Supabase user who was never invited can still get a Supabase token, but every API call answers `403 account_not_invited` (before, the hook refused the login). Public sign-up stays disabled in Supabase.
- `app.users.id` still equals the Supabase Auth user id, but there is no foreign key across the two systems. Deleting a Supabase user no longer cascades: deactivate in the app (O4) instead.
- The backend service now holds an owner-role URL (`MIGRATION_DATABASE_URL`) for the pre-deploy step, next to the `app_backend` URL the API uses.
- Backups, PITR, monitoring and upgrades of the database are now our job, not Supabase's.
- Data residency (ADR 0001): app data now lives wherever the Linux server is. Supabase Auth still stores user emails, and Storage still holds menu photos, in the Supabase region. Update ADR 0001 once the server's location is recorded.
