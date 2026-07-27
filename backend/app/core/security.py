"""Security primitives (session/auth support for TASK-5.1).

Mechanism-agnostic — issues and verifies an opaque, tamper-evident session
token (TASK-3.7). Deliberately does not implement password hashing, OAuth,
or email verification; which authentication mechanism ultimately consumes
this primitive is Open Item #1, resolved at the TASK-5.1 checkpoint.
"""

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any

SESSION_TOKEN_DEFAULT_TTL_SECONDS = 60 * 60 * 24 * 30  # 30 days


class InvalidSessionTokenError(Exception):
    """Raised when a session token is malformed, tampered with, or expired."""


@dataclass(frozen=True)
class SessionTokenClaims:
    """Decoded, verified claims from a session token."""

    subject: str
    issued_at: int
    expires_at: int


def issue_session_token(
    subject: str, secret: str, ttl_seconds: int = SESSION_TOKEN_DEFAULT_TTL_SECONDS
) -> str:
    """Issue an opaque, signed session token identifying `subject`.

    Args:
        subject: Opaque identity to embed (e.g. a user/session UUID string).
        secret: Signing secret (`Settings.session_secret`).
        ttl_seconds: Token lifetime in seconds.

    Returns:
        An opaque token string safe to store in a cookie or bearer header.
    """
    now = int(time.time())
    payload = {"sub": subject, "iat": now, "exp": now + ttl_seconds}
    return _encode(payload, secret)


def verify_session_token(token: str, secret: str) -> SessionTokenClaims:
    """Verify `token`'s signature and expiry, returning its decoded claims.

    Raises:
        InvalidSessionTokenError: If the token is malformed, its signature
            doesn't match, or it has expired.
    """
    try:
        payload = _decode(token, secret)
        subject = str(payload["sub"])
        issued_at = int(payload["iat"])
        expires_at = int(payload["exp"])
    except (ValueError, KeyError, TypeError) as exc:
        raise InvalidSessionTokenError("Malformed session token.") from exc

    if int(time.time()) > expires_at:
        raise InvalidSessionTokenError("Session token has expired.")

    return SessionTokenClaims(subject=subject, issued_at=issued_at, expires_at=expires_at)


def _encode(payload: dict[str, object], secret: str) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).rstrip(
        b"="
    )
    signature = _sign(body, secret)
    return f"{body.decode()}.{signature}"


def _decode(token: str, secret: str) -> dict[str, Any]:
    try:
        body_b64, signature = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("Token missing signature segment.") from exc

    expected_signature = _sign(body_b64.encode(), secret)
    if not hmac.compare_digest(signature, expected_signature):
        raise ValueError("Signature mismatch.")

    padded = body_b64 + "=" * (-len(body_b64) % 4)
    payload: dict[str, object] = json.loads(base64.urlsafe_b64decode(padded))
    return payload


def _sign(body: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode(), body, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
