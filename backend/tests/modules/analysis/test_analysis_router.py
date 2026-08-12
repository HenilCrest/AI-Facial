"""API tests for the analysis router (TASK-8.10, TASK-8.11, TASK-8.12).

Mirrors the app-under-test pattern in `tests/modules/upload/test_upload_router.py`.
CV/LLM pipeline work is no longer started from `POST /analysis` (it runs
only after Stripe payment succeeds), so these HTTP tests never need to
stub a background task. The pipeline itself is exercised directly in
`test_analysis_service.py`.
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import issue_session_token
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.analysis.router import (
    get_analysis_rate_limiter_dependency,
)
from app.modules.analysis.router import (
    router as analysis_router,
)
from app.modules.user.dependencies import SESSION_COOKIE_NAME

TEST_SECRET = "test-session-secret"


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
            r2_account_id=None,
            r2_access_key_id=None,
            r2_secret_access_key=None,
            r2_images_bucket_name=None,
            r2_reports_bucket_name=None,
        )

    def _permissive_rate_limiter() -> InMemoryRateLimiter:
        return InMemoryRateLimiter(max_requests=1000, window_seconds=60)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.dependency_overrides[get_analysis_rate_limiter_dependency] = (
        _permissive_rate_limiter
    )
    application.include_router(analysis_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _authenticate_as_new_user(client: TestClient, db_session: Session) -> uuid.UUID:
    """Create a `User` row and pin a valid session cookie for it directly.

    This router has no endpoint that both succeeds unauthenticated *and*
    triggers `get_current_user`'s bootstrap-and-set-cookie path (unlike
    upload's `POST /upload` or questionnaire's `POST /responses`) — every
    route here either requires pre-existing owned rows (`POST /analysis`)
    or 404s for a fresh identity with no rows yet (`GET /analysis/{id}`).
    A cookie set by `get_current_user` on a request that then raises an
    `AppError` is never merged into the exception handler's separate
    response, so bootstrapping via a deliberately-404ing call doesn't
    work here — this issues a real, valid token directly instead.
    """
    user = User()
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


def _seed_valid_inputs(db_session: Session, user_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    questionnaire_response = QuestionnaireResponse(
        user_id=user_id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    image = UploadedImage(
        user_id=user_id,
        storage_reference="images/user/token.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add_all([questionnaire_response, image])
    db_session.flush()
    return questionnaire_response.id, image.id


class TestCreateAnalysis:
    def test_valid_inputs_return_202_pending(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        response_id, image_id = _seed_valid_inputs(db_session, user_id)

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "uploaded_image_id": str(image_id),
            },
        )

        assert response.status_code == 202
        body = response.json()
        assert body["success"] is True
        assert body["data"]["status"] == "pending"
        assert "id" in body["data"]

    def test_missing_questionnaire_response_returns_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        _, image_id = _seed_valid_inputs(db_session, user_id)

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(uuid.uuid4()),
                "uploaded_image_id": str(image_id),
            },
        )

        assert response.status_code == 404

    def test_questionnaire_owned_by_someone_else_returns_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        response_id, image_id = _seed_valid_inputs(db_session, user_id)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)  # a different identity

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "uploaded_image_id": str(image_id),
            },
        )

        assert response.status_code == 404

    def test_incomplete_questionnaire_returns_409(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        questionnaire_response = QuestionnaireResponse(
            user_id=user_id, responses={"q_gender": "Female"}, completed_at=None
        )
        image = UploadedImage(
            user_id=user_id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(questionnaire_response.id),
                "uploaded_image_id": str(image.id),
            },
        )

        assert response.status_code == 409

    def test_unvalidated_image_returns_409(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        questionnaire_response = QuestionnaireResponse(
            user_id=user_id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        image = UploadedImage(
            user_id=user_id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="pending",
        )
        db_session.add_all([questionnaire_response, image])
        db_session.flush()

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(questionnaire_response.id),
                "uploaded_image_id": str(image.id),
            },
        )

        assert response.status_code == 409

    def test_malformed_body_returns_422(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.post("/api/v1/analysis", json={"questionnaire_response_id": "not-a-uuid"})

        assert response.status_code == 422

    def test_repeated_calls_create_distinct_rows(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        response_id, image_id = _seed_valid_inputs(db_session, user_id)
        body = {
            "questionnaire_response_id": str(response_id),
            "uploaded_image_id": str(image_id),
        }

        first = client.post("/api/v1/analysis", json=body)
        second = client.post("/api/v1/analysis", json=body)

        assert first.json()["data"]["id"] != second.json()["data"]["id"]


class TestGetAnalysisStatus:
    def test_pending_status(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        response_id, image_id = _seed_valid_inputs(db_session, user_id)
        created = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "uploaded_image_id": str(image_id),
            },
        )
        analysis_id = created.json()["data"]["id"]

        response = client.get(f"/api/v1/analysis/{analysis_id}")

        assert response.status_code == 200
        assert response.json()["data"]["status"] == "pending"
        assert "preview" not in response.json()["data"]
        assert "failure_reason" not in response.json()["data"]

    def test_completed_status_includes_preview_but_never_full_content(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        response_id, image_id = _seed_valid_inputs(db_session, user_id)
        repository = FacialAnalysisRepository(db_session)
        analysis = repository.create_pending(user_id, response_id, image_id)
        repository.mark_processing(analysis)
        repository.mark_completed(
            analysis,
            measurements={"a": 1},
            analysis_content={"hair": {"summary": "full secret content"}},
            prompt_version="1.0",
        )

        response = client.get(f"/api/v1/analysis/{analysis.id}")

        body = response.json()
        assert body["data"]["status"] == "completed"
        assert body["data"]["is_unlocked"] is False
        assert "preview" in body["data"]
        assert "measurements" not in body["data"]
        assert "analysis_content" not in body["data"]
        assert "full secret content" not in response.text

    def test_completed_phase2_status_exposes_overall_score_preview_pre_payment(
        self, client: TestClient, db_session: Session
    ) -> None:
        """P2-PAY-001: `preview.overall_score`/`overall_confidence`/
        `scoring_version` are visible pre-payment for a scored Phase 2
        analysis, while feature scores, the chart, and Before/After remain
        entirely absent from this endpoint (available only via
        `GET /reports/{id}`, per `PHASE2_API_SPEC.md` §13.1)."""
        user_id = _authenticate_as_new_user(client, db_session)
        response_id, _image_id = _seed_valid_inputs(db_session, user_id)
        capture_set = PoseCaptureSet(user_id=user_id)
        db_session.add(capture_set)
        db_session.flush()
        analysis = FacialAnalysis(
            user_id=user_id,
            questionnaire_response_id=response_id,
            pose_capture_set_id=capture_set.id,
            schema_version="phase2-v1",
            status="completed",
            overall_score=74,
            overall_confidence="Medium",
            scoring_version="phase2-v1",
        )
        db_session.add(analysis)
        db_session.flush()

        response = client.get(f"/api/v1/analysis/{analysis.id}")

        body = response.json()
        assert body["data"]["is_unlocked"] is False
        preview = body["data"]["preview"]
        assert preview["overall_score"] == 74.0
        assert preview["overall_confidence"] == "Medium"
        assert preview["scoring_version"] == "phase2-v1"
        assert "feature_scores" not in body["data"]
        assert "scoring" not in body["data"]
        assert "before_after" not in body["data"]

    def test_completed_phase2_status_without_scoring_yet_omits_score_fields(
        self, client: TestClient, db_session: Session
    ) -> None:
        """A Phase 2 analysis whose scoring stage hasn't run yet omits the
        score fields entirely rather than exposing `null` placeholders."""
        user_id = _authenticate_as_new_user(client, db_session)
        response_id, _image_id = _seed_valid_inputs(db_session, user_id)
        capture_set = PoseCaptureSet(user_id=user_id)
        db_session.add(capture_set)
        db_session.flush()
        analysis = FacialAnalysis(
            user_id=user_id,
            questionnaire_response_id=response_id,
            pose_capture_set_id=capture_set.id,
            schema_version="phase2-v1",
            status="completed",
        )
        db_session.add(analysis)
        db_session.flush()

        response = client.get(f"/api/v1/analysis/{analysis.id}")

        preview = response.json()["data"]["preview"]
        assert "overall_score" not in preview
        assert "overall_confidence" not in preview
        assert "scoring_version" not in preview

    def test_failed_status_includes_failure_reason(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        response_id, image_id = _seed_valid_inputs(db_session, user_id)
        repository = FacialAnalysisRepository(db_session)
        analysis = repository.create_pending(user_id, response_id, image_id)
        repository.mark_processing(analysis)
        repository.mark_failed(analysis)

        response = client.get(f"/api/v1/analysis/{analysis.id}")

        assert response.json()["data"]["status"] == "failed"
        assert response.json()["data"]["failure_reason"]

    def test_non_owner_gets_403(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        response_id, image_id = _seed_valid_inputs(db_session, user_id)
        created = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "uploaded_image_id": str(image_id),
            },
        )
        analysis_id = created.json()["data"]["id"]
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/analysis/{analysis_id}")

        assert response.status_code == 403

    def test_missing_id_gets_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/analysis/{uuid.uuid4()}")

        assert response.status_code == 404


class TestRateLimit:
    def test_exceeding_the_limit_returns_429(self, db_session: Session, tmp_path: Path) -> None:
        application = FastAPI()
        register_exception_handlers(application)

        def _get_db() -> Iterator[Session]:
            yield db_session

        def _get_settings() -> Settings:
            return Settings(
                database_url="unused-in-these-tests",
                session_secret=TEST_SECRET,
                local_storage_root=str(tmp_path),
                r2_account_id=None,
                r2_access_key_id=None,
                r2_secret_access_key=None,
                r2_images_bucket_name=None,
                r2_reports_bucket_name=None,
            )

        # Built once, outside the override, so its `_hits` state persists
        # across requests within this test — an override that built a
        # fresh limiter per call would never accumulate anything.
        strict_limiter = InMemoryRateLimiter(max_requests=1, window_seconds=60)

        def _strict_rate_limiter() -> InMemoryRateLimiter:
            return strict_limiter

        application.dependency_overrides[get_db] = _get_db
        application.dependency_overrides[get_settings] = _get_settings
        application.dependency_overrides[get_analysis_rate_limiter_dependency] = (
            _strict_rate_limiter
        )
        application.include_router(analysis_router, prefix="/api/v1")
        client = TestClient(application)

        user_id = _authenticate_as_new_user(client, db_session)
        response_id, image_id = _seed_valid_inputs(db_session, user_id)
        body = {
            "questionnaire_response_id": str(response_id),
            "uploaded_image_id": str(image_id),
        }

        first = client.post("/api/v1/analysis", json=body)
        second = client.post("/api/v1/analysis", json=body)

        assert first.status_code == 202
        assert second.status_code == 429
