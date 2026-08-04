"""API tests for the auth router — `API_SPEC.md` §8.0.1-8.0.4 (TASK-5.5)."""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.security import issue_session_token
from app.db.models.user import User
from app.modules.user.dependencies import SESSION_COOKIE_NAME
from app.modules.user.router import router as auth_router

TEST_SECRET = "test-session-secret"


@pytest.fixture()
def app(db_session: Session) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    def _get_settings() -> Settings:
        return Settings(database_url="unused-in-these-tests", session_secret=TEST_SECRET)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.include_router(auth_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def test_signup_creates_an_account_and_sets_a_session_cookie(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/signup",
        json={"email": "jane@example.com", "password": "correct-horse-battery"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["email"] == "jane@example.com"
    assert "password" not in body["data"]
    assert "password_hash" not in body["data"]
    assert SESSION_COOKIE_NAME in response.cookies


def test_signup_rejects_a_duplicate_email(client: TestClient) -> None:
    payload = {"email": "jane@example.com", "password": "correct-horse-battery"}
    client.post("/api/v1/auth/signup", json=payload)

    response = client.post("/api/v1/auth/signup", json=payload)

    assert response.status_code == 409
    assert response.json()["errors"] == [{"field": "email", "code": "EMAIL_ALREADY_REGISTERED"}]


def test_signup_rejects_an_invalid_email(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/signup", json={"email": "not-an-email", "password": "correct-horse-battery"}
    )

    assert response.status_code == 422


def test_signup_rejects_a_too_short_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/signup", json={"email": "jane@example.com", "password": "short"}
    )

    assert response.status_code == 422


def test_signin_with_correct_credentials_starts_a_session(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/signup",
        json={"email": "jane@example.com", "password": "correct-horse-battery"},
    )
    client.cookies.clear()

    response = client.post(
        "/api/v1/auth/signin",
        json={"email": "jane@example.com", "password": "correct-horse-battery"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["email"] == "jane@example.com"
    assert SESSION_COOKIE_NAME in response.cookies


def test_signin_with_unknown_email_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/signin", json={"email": "nobody@example.com", "password": "whatever"}
    )

    assert response.status_code == 401


def test_signin_with_wrong_password_matches_unknown_email_response_shape(
    client: TestClient,
) -> None:
    client.post(
        "/api/v1/auth/signup",
        json={"email": "jane@example.com", "password": "correct-horse-battery"},
    )
    client.cookies.clear()

    wrong_password = client.post(
        "/api/v1/auth/signin", json={"email": "jane@example.com", "password": "wrong-password"}
    )
    unknown_email = client.post(
        "/api/v1/auth/signin", json={"email": "nobody@example.com", "password": "whatever"}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json()["message"] == unknown_email.json()["message"]
    assert wrong_password.json()["errors"] == unknown_email.json()["errors"]


def test_me_returns_the_authenticated_user(client: TestClient, db_session: Session) -> None:
    user = User(email="jane@example.com", password_hash="hashed-value")
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json()["data"]["email"] == "jane@example.com"


def test_me_without_a_session_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_signout_succeeds_for_an_authenticated_session_and_clears_the_cookie(
    client: TestClient,
) -> None:
    signup_response = client.post(
        "/api/v1/auth/signup",
        json={"email": "jane@example.com", "password": "correct-horse-battery"},
    )
    # The cookie is issued `Secure`, which the test transport (plain
    # http://testserver, not https) won't auto-replay — carry it forward
    # explicitly, matching `test_user_dependencies.py`'s same workaround.
    client.cookies.set(SESSION_COOKIE_NAME, signup_response.cookies[SESSION_COOKIE_NAME])

    response = client.post("/api/v1/auth/signout")

    assert response.status_code == 200
    assert response.json()["data"] is None
    set_cookie_header = response.headers.get("set-cookie", "")
    assert SESSION_COOKIE_NAME in set_cookie_header
    # An expired Max-Age is how `Response.delete_cookie` clears a cookie.
    assert "Max-Age=0" in set_cookie_header


def test_signout_without_a_session_is_rejected(client: TestClient) -> None:
    response = client.post("/api/v1/auth/signout")

    assert response.status_code == 401
