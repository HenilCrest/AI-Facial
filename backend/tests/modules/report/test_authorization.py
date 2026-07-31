"""Dedicated authorization cross-check across all report endpoints (TASK-10.8).

`API_SPEC.md` §13: "a report belonging to another user returns `403`/`404`
identically to a nonexistent report" — every assertion below compares the
non-owner response to the genuinely-nonexistent-id response directly,
rather than merely asserting a status code, so a future change that makes
them diverge (e.g. a different error message) is caught here too.
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.modules.report.router as report_router_module
from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.security import issue_session_token
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.report.router import router as report_router
from app.modules.user.dependencies import SESSION_COOKIE_NAME

TEST_SECRET = "test-session-secret"


@pytest.fixture(autouse=True)
def _stub_background_render(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report_router_module, "_run_render_in_background", lambda *a, **k: None)


@pytest.fixture()
def app(db_session: Session, tmp_path: Path) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    def _get_settings() -> Settings:
        return Settings(
            database_url="unused-in-these-tests",
            session_secret=TEST_SECRET,
            local_storage_root=str(tmp_path),
            llm_runtime_url=None,
        )

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.include_router(report_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _authenticate_as_new_user(client: TestClient, db_session: Session) -> uuid.UUID:
    user = User()
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


def _seed_analysis(
    db_session: Session, user_id: uuid.UUID, *, is_unlocked: bool
) -> FacialAnalysis:
    response = QuestionnaireResponse(
        user_id=user_id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    image = UploadedImage(
        user_id=user_id,
        storage_reference="images/abc.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add_all([response, image])
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user_id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="completed",
        analysis_content={"hair": {"summary": "Testing summary."}},
        is_unlocked=is_unlocked,
        unlocked_at=datetime.now(UTC) if is_unlocked else None,
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis


@pytest.mark.parametrize("is_unlocked", [False, True])
class TestGetReportAntiEnumeration:
    def test_non_owner_and_nonexistent_return_identical_responses(
        self, client: TestClient, db_session: Session, is_unlocked: bool
    ) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, owner_id, is_unlocked=is_unlocked)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        non_owner_response = client.get(f"/api/v1/reports/{analysis.id}")
        nonexistent_response = client.get(f"/api/v1/reports/{uuid.uuid4()}")

        assert non_owner_response.status_code == nonexistent_response.status_code == 404
        assert non_owner_response.json() == nonexistent_response.json()


@pytest.mark.parametrize("is_unlocked", [False, True])
class TestDownloadReportAntiEnumeration:
    def test_non_owner_and_nonexistent_return_identical_responses(
        self, client: TestClient, db_session: Session, is_unlocked: bool
    ) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, owner_id, is_unlocked=is_unlocked)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        non_owner_response = client.get(f"/api/v1/reports/{analysis.id}/download")
        nonexistent_response = client.get(f"/api/v1/reports/{uuid.uuid4()}/download")

        assert non_owner_response.status_code == nonexistent_response.status_code == 404
        assert non_owner_response.json() == nonexistent_response.json()


@pytest.mark.parametrize("is_unlocked", [False, True])
class TestGetReportPhotoAntiEnumeration:
    def test_non_owner_and_nonexistent_return_identical_responses(
        self, client: TestClient, db_session: Session, is_unlocked: bool
    ) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, owner_id, is_unlocked=is_unlocked)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        non_owner_response = client.get(f"/api/v1/reports/{analysis.id}/photo")
        nonexistent_response = client.get(f"/api/v1/reports/{uuid.uuid4()}/photo")

        assert non_owner_response.status_code == nonexistent_response.status_code == 404
        assert non_owner_response.json() == nonexistent_response.json()


class TestListReportsNeverLeaksOtherUsersData:
    def test_list_is_scoped_strictly_to_the_caller(
        self, client: TestClient, db_session: Session
    ) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        _seed_analysis(db_session, owner_id, is_unlocked=True)
        client.cookies.clear()
        other_id = _authenticate_as_new_user(client, db_session)
        _seed_analysis(db_session, other_id, is_unlocked=True)

        response = client.get("/api/v1/reports")

        assert response.status_code == 200
        reports = response.json()["data"]["reports"]
        assert len(reports) == 1


class TestDownloadLockedIsForbiddenNotEnumeration:
    def test_owned_locked_analysis_is_403_not_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        """A locked-but-owned analysis is a distinct, expected 403 — the
        anti-enumeration rule only applies to *ownership*, not to the
        unlocked/locked business state."""
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, owner_id, is_unlocked=False)

        response = client.get(f"/api/v1/reports/{analysis.id}/download")

        assert response.status_code == 403


class TestGetReportPhotoLockedIsForbiddenNotEnumeration:
    def test_owned_locked_analysis_is_403_not_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, owner_id, is_unlocked=False)

        response = client.get(f"/api/v1/reports/{analysis.id}/photo")

        assert response.status_code == 403
