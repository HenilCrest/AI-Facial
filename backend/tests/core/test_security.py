"""Unit tests for session token primitives (TASK-3.7)."""

import time

import pytest

from app.core.security import (
    InvalidSessionTokenError,
    issue_session_token,
    verify_session_token,
)

SECRET = "test-signing-secret"


def test_issue_and_verify_round_trip() -> None:
    token = issue_session_token("user-123", SECRET)

    claims = verify_session_token(token, SECRET)

    assert claims.subject == "user-123"
    assert claims.expires_at > claims.issued_at


def test_tampered_token_is_rejected() -> None:
    token = issue_session_token("user-123", SECRET)
    body, signature = token.rsplit(".", 1)
    tampered = f"{body}.{signature[:-1]}{'a' if signature[-1] != 'a' else 'b'}"

    with pytest.raises(InvalidSessionTokenError):
        verify_session_token(tampered, SECRET)


def test_token_signed_with_different_secret_is_rejected() -> None:
    token = issue_session_token("user-123", SECRET)

    with pytest.raises(InvalidSessionTokenError):
        verify_session_token(token, "a-different-secret")


def test_expired_token_is_rejected() -> None:
    token = issue_session_token("user-123", SECRET, ttl_seconds=-1)
    # Guard against clock-resolution flakiness: ensure real time has moved
    # past the (already-expired) exp claim before verifying.
    time.sleep(0.01)

    with pytest.raises(InvalidSessionTokenError):
        verify_session_token(token, SECRET)


def test_malformed_token_is_rejected() -> None:
    with pytest.raises(InvalidSessionTokenError):
        verify_session_token("not-a-valid-token", SECRET)
