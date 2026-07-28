"""Integration tests for `get_current_user` (TASK-5.1 checkpoint).

Exercised through a minimal FastAPI app + `TestClient`, mirroring the
pattern already used for `rate_limit_dependency` in `tests/core/test_rate_limit.py`
— a real request/response cycle is the only way to observe cookie
issuance and the 401 mapping from the global exception handler.
"""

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
from app.modules.user.dependencies import SESSION_COOKIE_NAME, get_current_user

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


def test_first_visit_bootstraps_a_user_and_sets_a_session_cookie(client: TestClient) -> None:
    response = client.get("/whoami")

    assert response.status_code == 200
    assert SESSION_COOKIE_NAME in response.cookies
    assert response.json()["user_id"]


def test_returning_visit_resolves_the_same_user(client: TestClient) -> None:
    first = client.get("/whoami")
    # The cookie is issued with `Secure`, which the test transport (plain
    # http://testserver, not https) won't auto-replay — real browsers make
    # an exception for `localhost` (a "potentially trustworthy origin"),
    # but httpx's cookie jar does not. Carry it forward explicitly to
    # exercise the real returning-visit resolution path.
    client.cookies.set(SESSION_COOKIE_NAME, first.cookies[SESSION_COOKIE_NAME])

    second = client.get("/whoami")

    assert first.json()["user_id"] == second.json()["user_id"]


def test_tampered_session_cookie_is_rejected(client: TestClient) -> None:
    client.cookies.set(SESSION_COOKIE_NAME, "not-a-valid-token")

    response = client.get("/whoami")

    assert response.status_code == 401


def test_session_cookie_for_a_nonexistent_user_is_rejected(client: TestClient) -> None:
    token = issue_session_token("00000000-0000-0000-0000-000000000000", TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)

    response = client.get("/whoami")

    assert response.status_code == 401


def test_bearer_token_credential_is_also_accepted(client: TestClient) -> None:
    bootstrap = client.get("/whoami")
    user_id = bootstrap.json()["user_id"]
    token = issue_session_token(user_id, TEST_SECRET)
    client.cookies.clear()

    response = client.get("/whoami", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["user_id"] == user_id
