---
name: qa
description: Manual exploratory QA of the Thinker admin app, mobile views or web chat through a real browser, with screenshots and an evidence-based report. Use when asked to QA, smoke-test or verify a screen or user journey end to end in the browser.
argument-hint: "<scope: screen codes, journey, URL, or PR number>"
disable-model-invocation: true
---

Run manual exploratory QA through a real browser for this scope:

$ARGUMENTS

## Boundaries

- This is QA, not implementation. Do not fix application code, change credentials or backend selection, install dependencies, commit, push, open PRs, or deploy unless explicitly authorized.
- The browser does the work: navigation, clicks, fills, submission, reloads, observable assertions. Use the Claude in Chrome tools (`mcp__claude-in-chrome__*`; read the `claude-in-chrome` skill first). If the project later gains an installed Playwright CLI, it may be used instead — do not install one without permission.
- Do not replace user journeys with direct API calls, `fetch` from the console, database writes, mocked responses, or manually injected auth/localStorage.
- Backend logs (`make api` output, Railway logs), source inspection and read-only SQL may corroborate UI evidence; label them separately. Never expose secrets, auth tokens, raw `.env` files, or unredacted PII (phone numbers, emails) from network payloads.
- Use existing QA accounts and disposable QA data (unique names, e.g. `QA-<date>-<n>`). If the account, outlet, or target environment (local vs hosted demo) is unclear, ask. Stop before destructive or externally consequential actions (closing a real shift, voiding paid orders, sending invites to real emails, payments).
- Do not trigger browser `alert`/`confirm` dialogs without warning the user — they block the extension.

## Preparation

1. Read `CLAUDE.md`. For each screen in scope, look up its code in `design/WIREFRAME-TRACEABILITY.md` and open the matching PNG in `design/previews/` — the wireframe (layout, field order, labels, Bahasa copy, grey "Catatan perilaku" notes) is the expected result. Find the endpoints in `docs/architecture/screen-endpoint-map.md`.
2. Check `docs/qa/` for an existing report on the same journey; rerun and update it rather than starting fresh.
3. Pick the target:
   - **Local:** `make up` (Postgres + RabbitMQ), `make db-migrate` if needed, `make api` (:8000, check `curl localhost:8000/readyz`), `make admin` (:5170). Only start what isn't already running, and stop only the processes you started.
   - **Hosted demo:** use the URL the user gives; never point a local admin at the production API silently.
4. Write a short risk-based **journey contract** before executing: target URL, QA identity and role (owner/staff, no password), outlet, environment, preconditions, scope (screen codes), observable expected outcomes, and budget (default 30 actions per journey, 2 retries per action, 3 recovery attempts). List automation candidates; do not author test scripts.

## Execute and prove

1. Read a fresh page snapshot (`read_page` / `find`) before choosing elements. After each meaningful action, verify the resulting UI state; a tool call returning without error is not a pass.
2. Cover: the critical happy path, one failure/boundary case (required-field error in danger red, sold-out item, empty state), refresh/persistence, and role differences where relevant (staff sees only OPERASIONAL + "Absensi Saya"; owner-only screens are blocked for staff).
3. **Wireframe conformance:** compare each screen with its preview — sections, field order, labels, button copy, badges/colors from the CLAUDE.md token table. Mismatches are defects (wireframe is the source of truth).
4. **Server-driven actions:** order buttons must match `allowed_actions` from the API; check that an action not allowed in the current status is not shown.
5. **Mobile (M1–M6):** resize to 360 px wide; check hamburger header, filter chips, status tabs instead of kanban, bottom nav (Order, Counter, Bill, Reservasi, Stok), full-width bottom action bar, and **no horizontal scroll** (AC7.2).
6. **Web chat / QR pages (`/o/<slug>`, `/t/<token>`):** customer-facing copy is friendly Bahasa — no error codes, paths, or tokens on screen.
7. Capture screenshots at milestones and failures (use `gif_creator` for multi-step flows worth replaying). Check console errors and failed network requests (`read_console_messages`, `read_network_requests`) with redaction. Keep raw artifacts outside committed evidence; never capture a revealed password.
8. If execution blocks, capture evidence and report the first failing boundary. Do not silently switch account, environment or outlet, or use an API workaround to manufacture a pass.

## Report

Write or update `docs/qa/<YYYY-MM-DD>-<scope>.md` (create the folder if missing). Include:

- Environment (local/hosted, URLs), date/time, git revision (`git rev-parse --short HEAD`), account role and outlet.
- Journey contract.
- Test table: ID, screen code, steps, expected (cite the wireframe/endpoint map), actual, **PASS / FAIL / BLOCKED / NOT RUN**.
- Screenshot paths, order/bill/thread IDs, timings.
- Defects with severity, reproduction steps, impact, and the wireframe/spec reference.
- Keep three things apart: browser observations, runtime corroboration (logs, SQL), hypotheses.
- On a rerun, keep the history and mark what the retest supersedes.

End with the overall result, blockers and prioritized findings, evidence/report paths, and what was not tested. Never claim end-to-end success while persistence, role checks, mobile layout or another required boundary remains unverified. Do not fix findings during this skill.
