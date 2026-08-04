"""Integration tests for `get_current_user` (TASK-5.3).

Exercised through a minimal FastAPI app + `TestClient`, mirroring the
pattern already used for `rate_limit_dependency` in
`tests/core/test_rate_limit.py` — a real request/response cycle is the
only way to observe the 401 mapping from the global exception handler.
"""

import uuid
from collections.abc import Iterator

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.security import issue_session_token
from app.db.models.user import User
from app.modules.user.dependencies import (
    SESSION_COOKIE_NAME,
    get_current_user,
    set_session_cookie,
)

TEST_SECRET = "test-session-secret"


def _test_settings() -> Settings:
    return Settings(database_url="unused-in-these-tests", session_secret=TEST_SECRET)


@pytest.fixture()
def app(db_session: Session) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _test_settings

    @application.get("/whoami")
    def _whoami(user: User = Depends(get_current_user)) -> dict[str, str]:
        return {"user_id": str(user.id)}

    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _create_user_and_token(db_session: Session) -> tuple[User, str]:
    user = User(email="jane@example.com", password_hash="hashed-value")
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    return user, token


def test_no_credential_is_rejected_not_bootstrapped(client: TestClient) -> None:
    response = client.get("/whoami")

    assert response.status_code == 401
    assert SESSION_COOKIE_NAME not in response.cookies


def test_valid_session_cookie_resolves_the_correct_user(
    client: TestClient, db_session: Session
) -> None:
    user, token = _create_user_and_token(db_session)
    client.cookies.set(SESSION_COOKIE_NAME, token)

    response = client.get("/whoami")

    assert response.status_code == 200
    assert response.json()["user_id"] == str(user.id)


def test_tampered_session_cookie_is_rejected(client: TestClient) -> None:
    client.cookies.set(SESSION_COOKIE_NAME, "not-a-valid-token")

    response = client.get("/whoami")

    assert response.status_code == 401


def test_session_cookie_for_a_nonexistent_user_is_rejected(client: TestClient) -> None:
    token = issue_session_token("00000000-0000-0000-0000-000000000000", TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)

    response = client.get("/whoami")

    assert response.status_code == 401


def test_bearer_token_credential_is_also_accepted(
    client: TestClient, db_session: Session
) -> None:
    user, token = _create_user_and_token(db_session)

    response = client.get("/whoami", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["user_id"] == str(user.id)


def test_set_session_cookie_issues_an_httponly_cookie() -> None:
    from fastapi import Response

    response = Response()

    set_session_cookie(response, uuid.uuid4(), TEST_SECRET)

    set_cookie_header = response.headers.get("set-cookie", "")
    assert SESSION_COOKIE_NAME in set_cookie_header
    assert "HttpOnly" in set_cookie_header
