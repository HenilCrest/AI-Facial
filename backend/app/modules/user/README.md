# User Module

Account-based identity/session anchor and authentication. Every other module
scopes data by `user_id` through this module. See `ARCHITECTURE.md` §4.2a/§9
and `BRD.md` §9/§11.

## Authentication decision (Open Item #1) — resolved 2026-08-03

**Decision:** account-based, session-cookie authentication (email + bcrypt
password hash). Supersedes the prior anonymous-session design (`TASKS.md`
TASK-5.1's original resolution) — see `CLAUDE.md` §19 "Tenth post-Phase-10
requirement change" for the full history.

**How it works:**

- `POST /auth/signup` / `POST /auth/signin` (`router.py`) create/verify an
  account and issue a signed `session_token` (httpOnly, `Secure`,
  `SameSite=lax` cookie; `Authorization: Bearer` accepted as an equivalent
  per `API_SPEC.md` §4).
- `get_current_user` (`dependencies.py`, TASK-5.3) reads that credential.
  **No credential -> `401`** — there is no anonymous-bootstrap fallback.
  An invalid/expired/tampered credential, or one that no longer resolves
  to an existing user, is also `401`.
- `POST /auth/signout` clears the cookie. `GET /auth/me` returns the
  current user, for the frontend to bootstrap signed-in/signed-out nav
  state.
- Passwords are hashed with bcrypt (`core/security.py::hash_password`);
  the plaintext is never persisted, logged, or returned.
- `last_seen_at` is updated with a 5-minute debounce.

**No endpoint is guest-compatible** except `GET /questionnaire`,
`POST /auth/signup`, `POST /auth/signin`, and the Stripe webhook
(`API_SPEC.md` §4).
