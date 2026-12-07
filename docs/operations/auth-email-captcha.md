# Auth email (SMTP) and CAPTCHA setup

Needed for owner self sign-up (PRD v0.26, FR1.7, T-154/T-155). Supabase stays the Auth provider (ADR 0002); these are settings in the Supabase dashboard plus one frontend variable.

## Why our own SMTP

Supabase's built-in email sender is for testing: it sends only a few emails per hour, only to addresses of the project's team members, and gives no delivery guarantees. Public sign-up sends a verification email to anyone, so it needs our own SMTP sender. Staff and owner invitations go through the same sender.

## 1. Pick a provider and verify a domain

Recommended: **Resend** (free tier 3,000 emails/month, 100/day; enough for an early launch). Alternatives: Brevo (300/day free), Amazon SES (cheapest at volume, needs a production-access request), Postmark.

1. Use a domain we control, e.g. `thinker.id`. A sender on `gmail.com` will not pass SPF/DKIM and lands in spam.
2. In Resend: **Domains → Add domain** → add the DNS records it shows (SPF `TXT`, DKIM `TXT`/`CNAME`, optional MX for bounces) at the DNS provider → wait for **Verified**.
3. Add a DMARC record if the domain has none: `_dmarc` `TXT` `v=DMARC1; p=none; rua=mailto:<postmaster address>`.
4. **API Keys → Create API key** with "Sending access" only for that domain. This key is the SMTP password; store it in the password manager, never in the repo.

## 2. Connect it to Supabase

Supabase dashboard → **Authentication → Emails → SMTP Settings** → enable **Custom SMTP**:

| Field | Resend value |
|---|---|
| Sender email | `no-reply@<domain>` |
| Sender name | `Thinker` |
| Host | `smtp.resend.com` |
| Port | `465` |
| Username | `resend` |
| Password | the API key from step 1.4 |
| Minimum interval between emails | 60 seconds (matches Kirim ulang on O1b) |

Then **Authentication → Rate Limits**: raise "Rate limit for sending emails" from the default to what the provider allows (e.g. 60/hour to start).

Test: **Authentication → Users → Invite user** to your own address, check it arrives and is not in spam.

## 3. Email templates (Bahasa Indonesia)

**Authentication → Emails → Templates**:

- **Confirm signup** — subject `Verifikasi email akun Thinker`; body with the owner's greeting and a button to `{{ .ConfirmationURL }}`, plus "Kalau kamu tidak mendaftar, abaikan email ini."
- **Invite user**, **Reset password** — translate the same way (existing invite flows keep working).

## 4. URL configuration

**Authentication → URL Configuration**:

- Site URL: `<ADMIN_APP_URL>` (owner area).
- Redirect URLs: `<ADMIN_APP_URL>` and `<ADMIN_APP_URL>/admin` (already there for invitations, `supabase-provisioning.md` step 11). The verification link returns to the owner root.

## 5. CAPTCHA (Cloudflare Turnstile)

1. Cloudflare dashboard → **Turnstile → Add widget**: name `Thinker admin`, hostnames = the admin app domain(s) (+ `localhost` for development), mode **Managed**. Copy the **site key** and **secret key**.
2. Frontend: set `VITE_TURNSTILE_SITE_KEY=<site key>` on the Railway `admin` service (public value; it is built into the page).
3. Supabase → **Authentication → Attack Protection → Enable CAPTCHA protection** → provider Turnstile → paste the **secret key**.

**Order matters.** Once CAPTCHA is on, Supabase refuses *every* login, sign-up, resend and password reset that has no CAPTCHA token, including existing owners and staff (token refresh and invitation links are not affected). Turn it on in step 3 only **after** the T-155 frontend (which sends the token on login too) is deployed.

## 6. Disable the old access token hook

Supabase → **Authentication → Hooks** → **Customize Access Token (JWT) Claims**: disable it (and delete `app.custom_access_token_hook` from the Supabase database if it is still there). Since ADR 0002 the backend reads tenant and role from the on-prem database, and the old hook reads the stale Supabase copy: for a new sign-up it answers `account_not_invited` and Supabase refuses the login. Check: a freshly verified test account must get a session.

## 7. Turn on sign-up

Supabase → **Authentication → Sign In / Providers → Email**: **Allow new users to sign up** = on, **Confirm email** = on. Keep this off until T-154 is deployed, otherwise a sign-up reaches `GET /me` before the backend accepts it.

Local development mirrors this in `supabase/config.toml` (`[auth] enable_signup`, `[auth.email] enable_confirmations`, `[auth.captcha]`), updated by T-154.

## Go-live order

1. SMTP + templates + URLs (steps 1–4) — safe any time; improves invitation delivery today.
2. Deploy T-154 (backend) and T-155 (frontend with Turnstile on login).
3. Old access token hook disabled (step 6).
4. Turnstile secret in Supabase (step 5.3).
5. Allow new users to sign up (step 7).
6. Smoke test: sign up with a new address → email arrives → link → Buat profil bisnis → dashboard; existing owner and staff still log in.
