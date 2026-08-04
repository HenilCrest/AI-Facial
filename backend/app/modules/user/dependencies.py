"""`get_current_user` session verification dependency (TASK-5.3).

**Rewritten from the anonymous-bootstrap design (TASK-5.1's original
resolution) per the confirmed account-based authentication decision**
(Open Item #1, resolved 2026-08-03 — `BRD.md` §9/§11, `ARCHITECTURE.md`
§4.2a/§9). A request with no session credential is no longer
transparently issued a new identity: it is rejected with `401`. Every
subsequent module's ownership checks (`ARCHITECTURE.md` §9) continue to
depend on this one function, unchanged at their call sites — only this
function's internal behavior on a missing credential changed.

**Invalid credential handling (unchanged from TASK-5.1):** a credential
that is present but malformed, expired, tampered with, or no longer
resolves to an existing user is rejected with `401`, per the
`API_SPEC.md` §10 status table ("Missing/invalid identity credential" ->
"Re-authenticate / re-establish session").

Bearer-token credentials are still accepted alongside the cookie, per the
mechanism-agnostic request shape `API_SPEC.md` §4 documents; the cookie is
the mechanism the backend itself issues (`auth/router.py`, TASK-5.5).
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
_MISSING_SESSION_MESSAGE = "Authentication is required."


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    """Provide a `UserService` bound to the request-scoped DB session."""
    return UserService(UserRepository(db))


def get_current_user(
    request: Request,
    service: UserService = Depends(get_user_service),
    settings: Settings = Depends(get_settings),
) -> User:
    """Resolve the authenticated identity for this request.

    Every subsequent module's ownership checks (`ARCHITECTURE.md` §9)
    should depend on this function, not a bespoke per-module check.

    Returns:
        The `User` row backing this request's authenticated session.

    Raises:
        UnauthorizedError: No credential was present, or the credential
            present is malformed, expired, tampered with, or no longer
            resolves to an existing user. There is no anonymous-bootstrap
            fallback — a missing credential is always rejected.
    """
    token = _extract_token(request)
    if token is None:
        raise UnauthorizedError(_MISSING_SESSION_MESSAGE)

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


def set_session_cookie(
    response: Response,
    user_id: uuid.UUID,
    secret: str,
    *,
    secure: bool = False,
) -> None:
    """Issue and attach the signed session cookie (used by `auth/router.py` on signup/signin).

    `httponly=True` so client-side JS can never read the token — an XSS bug
    must not be able to exfiltrate a credential that grants access to a
    user's report (`CLAUDE.md` §14 sensitive-data posture). `secure` is
    off for local HTTP (`Settings.session_cookie_secure`, default `False`)
    and on for production HTTPS. `samesite="lax"` (`API_SPEC.md` §4) is
    sufficient when the frontend and API share the same host (e.g. both
    `localhost`) — mixing `localhost` and `127.0.0.1` is cross-site and
    will drop this cookie on subsequent credentialed fetches.
    """
    token = issue_session_token(str(user_id), secret)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=SESSION_TOKEN_DEFAULT_TTL_SECONDS,
    )


def clear_session_cookie(response: Response, *, secure: bool = False) -> None:
    """Clear the session cookie (used by `auth/router.py` on signout)."""
    response.delete_cookie(key=SESSION_COOKIE_NAME, httponly=True, secure=secure, samesite="lax")
