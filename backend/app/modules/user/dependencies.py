"""`get_current_user` dependency — session/identity resolution (TASK-5.1).

**Checkpoint decision (Open Item #1, TASK-5.1):** resolved as a fully
anonymous, cookie-based session — option (a) from `TASKS.md` TASK-5.1,
confirmed with the human developer rather than assumed. No password,
email, or OAuth step exists anywhere in this module. On first contact (no
valid session credential), a new `users` row is created transparently and
a signed session cookie is issued; on a returning request, the cookie's
signed subject resolves back to the same row. This matches the
guest-compatible design already fixed in `DATABASE.md` §5.1 (nullable
`email`) and `API_SPEC.md` §4.

**Invalid credential handling:** a *missing* credential (first visit) is
not an error — bootstrapping it is exactly what `API_SPEC.md` §4 requires
for guest-compatible endpoints. A *present but invalid* credential
(malformed, expired, or tampered signature, or a signature that verifies
but no longer maps to an existing user) is rejected with `401`, per the
`API_SPEC.md` §10 status table ("Missing/invalid identity credential" ->
"Re-authenticate / re-establish session"), rather than silently
re-bootstrapped — so a forged token can never be used to probe for or
impersonate another anonymous identity.

Bearer-token credentials are accepted alongside the cookie, matching the
mechanism-agnostic request shape `API_SPEC.md` §4 documents; the cookie is
the mechanism the backend itself issues.
"""

import uuid

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import UnauthorizedError
from app.core.security import (
    SESSION_TOKEN_DEFAULT_TTL_SECONDS,
    InvalidSessionTokenError,
    issue_session_token,
    verify_session_token,
)
from app.db.models.user import User
from app.modules.user.repository import UserRepository
from app.modules.user.service import UserService

SESSION_COOKIE_NAME = "session_token"

_INVALID_SESSION_MESSAGE = "Your session is invalid or has expired. Please try again."


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    """Provide a `UserService` bound to the request-scoped DB session."""
    return UserService(UserRepository(db))


def get_current_user(
    request: Request,
    response: Response,
    service: UserService = Depends(get_user_service),
    settings: Settings = Depends(get_settings),
) -> User:
    """Resolve, or transparently bootstrap, the anonymous session identity.

    Every subsequent module's ownership checks (`ARCHITECTURE.md` §9)
    should depend on this function, not a bespoke per-module check.

    Returns:
        The `User` row backing this request's identity.

    Raises:
        UnauthorizedError: The request carried a session credential that is
            malformed, expired, tampered with, or no longer resolves to an
            existing user.
    """
    token = _extract_token(request)

    if token is None:
        user = service.bootstrap_user()
        _set_session_cookie(response, user.id, settings.session_secret)
        service.touch_last_seen(user)
        return user

    try:
        claims = verify_session_token(token, settings.session_secret)
        subject = uuid.UUID(claims.subject)
    except (InvalidSessionTokenError, ValueError) as exc:
        raise UnauthorizedError(_INVALID_SESSION_MESSAGE) from exc

    existing_user = service.get_existing_user(subject)
    if existing_user is None:
        raise UnauthorizedError(_INVALID_SESSION_MESSAGE)

    service.touch_last_seen(existing_user)
    return existing_user


def _extract_token(request: Request) -> str | None:
    """Read the session credential from the `Authorization` header or cookie."""
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header.removeprefix("Bearer ")
    return request.cookies.get(SESSION_COOKIE_NAME)


def _set_session_cookie(response: Response, user_id: uuid.UUID, secret: str) -> None:
    """Issue and attach the signed session cookie for a newly bootstrapped user.

    `httponly=True` so client-side JS can never read the token — an XSS bug
    must not be able to exfiltrate a credential that grants access to a
    user's in-progress report (`CLAUDE.md` §14 sensitive-data posture).
    `secure=True` matches the HTTPS-everywhere posture (`ARCHITECTURE.md`
    §9); modern browsers treat `localhost` as a secure context, so this
    does not block local development over plain HTTP. `samesite="lax"`
    is sufficient since the cookie only needs to travel with same-site
    (frontend/backend share the `localhost` / production apex domain,
    differing only by port) top-level navigations and fetches.
    """
    token = issue_session_token(str(user_id), secret)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=SESSION_TOKEN_DEFAULT_TTL_SECONDS,
    )
