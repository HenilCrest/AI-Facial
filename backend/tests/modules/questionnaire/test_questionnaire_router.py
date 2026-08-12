"""API tests for the questionnaire router (TASK-6.2, TASK-6.6, TASK-6.7).

Mirrors the app-under-test pattern in `tests/modules/user/test_user_dependencies.py`:
a minimal FastAPI app mounting only the router under test, real exception
handlers, and `get_db`/`get_settings` overridden onto the transactional
`db_session` fixture.

TASK-5.3: `POST /questionnaire/responses` and
`GET /questionnaire/responses/{id}` are no longer guest-compatible
(`API_SPEC.md` §4) — tests that submit/fetch a response now authenticate
explicitly via `_authenticate` (a direct `User` row + pinned session
token) rather than relying on a bootstrap side effect of the first call.
"""

import uuid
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
from app.modules.questionnaire.router import router as questionnaire_router
from app.modules.user.dependencies import SESSION_COOKIE_NAME

TEST_SECRET = "test-session-secret"

VALID_COMPLETE_RESPONSES = {
    "q_name": "Alex",
    "q_gender": "Male",
    "q_age_range": "25-34",
    "q_goal": "General curiosity",
    "q_concern_areas": ["Jaw"],
    "q_concern_detail_1": ["Weak definition"],
    "q_procedure_openness": "Open to any options including surgical",
    "q_skin_type": "Not sure",
    "q_acne": "No",
    "q_aging_signs": "No",
    "q_skincare_routine": "No",
    "q_sunscreen_daily": "No",
    "q_hair_concern": "No",
    "q_facial_hair": "No",
    "q_lifestyle_habits": ["None of these"],
    "q_sleep_quality": "Good (7-9 hrs, restful)",
    "q_previous_procedures": ["None"],
}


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
    application.include_router(questionnaire_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _authenticate(client: TestClient, db_session: Session) -> uuid.UUID:
    """Create a `User` row and pin a valid session cookie for it directly."""
    user = User()
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


class TestGetQuestionnaireDefinition:
    def test_returns_the_spec_shaped_definition_without_auth(self, client: TestClient) -> None:
        response = client.get("/api/v1/questionnaire")

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["data"]["version"] == "2.1"
        assert len(body["data"]["questions"]) == 24
        assert body["data"]["questions"][0]["id"] == "q_name"
        # No session cookie should be issued for this unauthenticated, static endpoint.
        assert SESSION_COOKIE_NAME not in response.cookies


class TestSubmitQuestionnaireResponse:
    def test_complete_valid_path_returns_201(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = client.post(
            "/api/v1/questionnaire/responses",
            json={"responses": VALID_COMPLETE_RESPONSES, "completed": True},
        )

        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        assert body["data"]["id"]
        assert body["data"]["completed_at"] is not None

    def test_incomplete_branch_returns_422(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = client.post(
            "/api/v1/questionnaire/responses",
            json={"responses": {"q_gender": "Male"}, "completed": True},
        )

        assert response.status_code == 422
        body = response.json()
        assert body["success"] is False
        assert body["errors"][0]["code"] == "QUESTION_NOT_ANSWERED"
        assert body["errors"][0]["field"] == "q_name"

    def test_empty_responses_returns_422(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = client.post("/api/v1/questionnaire/responses", json={"responses": {}})

        assert response.status_code == 422

    def test_missing_session_returns_401(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/questionnaire/responses",
            json={"responses": {"q_gender": "Male"}},
        )

        assert response.status_code == 401

    def test_tampered_session_returns_401(self, client: TestClient) -> None:
        client.cookies.set(SESSION_COOKIE_NAME, "not-a-valid-token")

        response = client.post(
            "/api/v1/questionnaire/responses",
            json={"responses": {"q_gender": "Male"}},
        )

        assert response.status_code == 401

    def test_repeated_submission_creates_a_new_row_each_time(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)

        first = client.post(
            "/api/v1/questionnaire/responses", json={"responses": {"q_gender": "Male"}}
        )
        second = client.post(
            "/api/v1/questionnaire/responses", json={"responses": {"q_gender": "Male"}}
        )

        assert first.json()["data"]["id"] != second.json()["data"]["id"]

    def test_incomplete_when_not_marked_completed_still_returns_201(
        self, client: TestClient, db_session: Session
    ) -> None:
        """An in-progress (resumable) save doesn't require full-path completeness."""
        _authenticate(client, db_session)

        response = client.post(
            "/api/v1/questionnaire/responses",
            json={"responses": {"q_gender": "Male"}, "completed": False},
        )

        assert response.status_code == 201
        assert response.json()["data"]["completed_at"] is None


class TestGetQuestionnaireResponseById:
    def test_owner_can_retrieve_their_response(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)
        created = client.post(
            "/api/v1/questionnaire/responses",
            json={"responses": VALID_COMPLETE_RESPONSES, "completed": True},
        )
        response_id = created.json()["data"]["id"]

        response = client.get(f"/api/v1/questionnaire/responses/{response_id}")

        assert response.status_code == 200
        assert response.json()["data"]["responses"] == VALID_COMPLETE_RESPONSES

    def test_non_owner_gets_403(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post(
            "/api/v1/questionnaire/responses", json={"responses": {"q_gender": "Male"}}
        )
        response_id = created.json()["data"]["id"]
        client.cookies.clear()
        _authenticate(client, db_session)  # a different identity

        response = client.get(f"/api/v1/questionnaire/responses/{response_id}")

        assert response.status_code == 403

    def test_missing_id_gets_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = client.get(
            "/api/v1/questionnaire/responses/00000000-0000-0000-0000-000000000000"
        )

        assert response.status_code == 404

    def test_missing_session_gets_401(self, client: TestClient) -> None:
        response = client.get(
            "/api/v1/questionnaire/responses/00000000-0000-0000-0000-000000000000"
        )

        assert response.status_code == 401
