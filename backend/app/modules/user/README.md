# User Module

Minimal identity/session anchor. Every other module scopes data by user_id through this module. See ARCHITECTURE.md §4 and Open Item #1 (TASK-5.1 checkpoint).

## Checkpoint decision (TASK-5.1, Open Item #1) — resolved

**Decision:** fully anonymous, cookie-based session identity — option (a) from `TASKS.md` TASK-5.1. No password, email, or OAuth step. Confirmed with the human developer (not assumed) before implementation.

**How it works:** `get_current_user` (`dependencies.py`) reads a signed `session_token` (httpOnly cookie, or `Authorization: Bearer` as an equivalent per `API_SPEC.md` §4). No credential -> a new `users` row is bootstrapped transparently and the cookie is issued. An invalid/expired/tampered credential -> `401` (never silently re-bootstrapped, so a forged token can't be used to probe for another identity). `last_seen_at` is updated with a 5-minute debounce (TASK-5.2).

**Not yet possible:** the frontend cannot resolve/display the real `userId` client-side — there is no `GET /api/v1/users/me` (or equivalent) in `API_SPEC.md`, and the cookie is intentionally httpOnly. `useSession()` (frontend) reflects this: `userId` stays `null` until a future phase adds a confirmed identity-echoing endpoint.
