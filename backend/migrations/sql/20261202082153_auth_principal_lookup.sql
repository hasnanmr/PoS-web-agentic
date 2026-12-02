-- On-prem database (ADR 0002): Postgres no longer lives in the Supabase project, so the
-- Supabase custom access token hook can no longer read app.users. Supabase Auth now only
-- proves identity (`sub`); the backend finds the caller's tenant and role here, by user id,
-- with the same rules the hook had (T-113, Appendix B.2):
--   app.users row                → (tenant_id, role, is_active)
--   open owner invitation only   → (null, 'owner_pending', true)
--   neither                      → no row (API answers 403 account_not_invited)
-- SECURITY DEFINER because RLS on app.users needs the tenant, which is what we look up.
-- It returns only the caller's own tenant/role/active flag, keyed by the verified `sub`.

create function app.auth_principal(p_auth_user_id uuid)
returns table (tenant_id uuid, role text, is_active boolean)
language sql stable security definer set search_path = '' as $$
  select u.tenant_id, u.role::text, u.is_active
  from app.users u
  where u.id = p_auth_user_id
  union all
  select null::uuid, 'owner_pending', true
  where not exists (select 1 from app.users u where u.id = p_auth_user_id)
    and exists (select 1 from app.owner_invitations i
                where i.auth_user_id = p_auth_user_id
                  and i.accepted_at is null and i.revoked_at is null)
$$;

revoke execute on function app.auth_principal(uuid) from public;
grant execute on function app.auth_principal(uuid) to app_backend;

-- The hook is no longer called (disable it in Supabase: Authentication → Hooks).
drop function if exists app.custom_access_token_hook(jsonb);
