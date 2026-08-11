"""API tests for the Phase 2 extension of `POST /analysis` and `GET /analysis/{id}`
(P2-API-007, P2-API-008, `PHASE2_API_SPEC.md` §12.2, §13.1).

Mirrors `test_analysis_router.py`'s app-under-test pattern; seeds
`pose_capture_sets`/`pose_images` rows directly via the ORM (no need to
mount the capture router for these tests).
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
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.analysis.router import get_analysis_rate_limiter_dependency
from app.modules.analysis.router import router as analysis_router
from app.modules.capture.repository import PoseImageRepository
from app.modules.user.dependencies import SESSION_COOKIE_NAME

TEST_SECRET = "test-session-secret"

_ALL_POSE_TYPES = (
    "FRONT_FACE",
    "LEFT_PROFILE",
    "RIGHT_PROFILE",
    "LEFT_45",
    "RIGHT_45",
    "SMILE",
    "TOP_OF_HEAD",
)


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


def _authenticate(client: TestClient, db_session: Session) -> uuid.UUID:
    user = User()
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


def _make_completed_questionnaire(db_session: Session, user_id: uuid.UUID) -> uuid.UUID:
    response = QuestionnaireResponse(
        user_id=user_id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    db_session.add(response)
    db_session.flush()
    return response.id


def _make_ready_capture_set(
    db_session: Session, user_id: uuid.UUID, *, all_valid: bool = True
) -> uuid.UUID:
    capture_set = PoseCaptureSet(user_id=user_id)
    db_session.add(capture_set)
    db_session.flush()
    image_repo = PoseImageRepository(db_session)
    for index, pose_type in enumerate(_ALL_POSE_TYPES):
        slot = image_repo.create_slot(
            capture_set.id,
            pose_type,
            storage_reference=f"poses/{pose_type}.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALID" if (all_valid or index < 6) else "REJECTED"
    db_session.flush()
    return capture_set.id


class TestCreatePhase2Analysis:
    def test_all_seven_valid_returns_202(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)
        capture_set_id = _make_ready_capture_set(db_session, user_id)

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "pose_capture_set_id": str(capture_set_id),
            },
        )

        assert response.status_code == 202
        body = response.json()
        assert body["data"]["status"] == "pending"

    def test_both_inputs_provided_returns_422(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)
        capture_set_id = _make_ready_capture_set(db_session, user_id)

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "uploaded_image_id": str(uuid.uuid4()),
                "pose_capture_set_id": str(capture_set_id),
            },
        )

        assert response.status_code == 422

    def test_neither_input_provided_returns_422(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)

        response = client.post(
            "/api/v1/analysis", json={"questionnaire_response_id": str(response_id)}
        )

        assert response.status_code == 422

    def test_not_all_seven_valid_returns_409(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)
        capture_set_id = _make_ready_capture_set(db_session, user_id, all_valid=False)

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "pose_capture_set_id": str(capture_set_id),
            },
        )

        assert response.status_code == 409
        assert response.json()["errors"][0]["code"] == "CAPTURE_NOT_READY"

    def test_repeat_call_returns_200_with_existing_analysis(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)
        capture_set_id = _make_ready_capture_set(db_session, user_id)
        body = {
            "questionnaire_response_id": str(response_id),
            "pose_capture_set_id": str(capture_set_id),
        }
        first = client.post("/api/v1/analysis", json=body)

        second_response_id = _make_completed_questionnaire(db_session, user_id)
        second = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(second_response_id),
                "pose_capture_set_id": str(capture_set_id),
            },
        )

        assert first.status_code == 202
        assert second.status_code == 200
        assert second.json()["data"]["id"] == first.json()["data"]["id"]

    def test_missing_capture_set_returns_404(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "pose_capture_set_id": str(uuid.uuid4()),
            },
        )

        assert response.status_code == 404

    def test_capture_set_owned_by_someone_else_returns_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        """P2-SEC-001: Start Analysis re-verifies capture-set ownership
        server-side — a real capture set belonging to another user must be
        indistinguishable from a nonexistent one (matches the report
        module's anti-enumeration convention for this call, `service.py`'s
        `create_phase2_analysis` raising `NotFoundError` either way)."""
        other_user_id = uuid.uuid4()
        db_session.add(User(id=other_user_id))
        db_session.flush()
        capture_set_id = _make_ready_capture_set(db_session, other_user_id)

        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "pose_capture_set_id": str(capture_set_id),
            },
        )

        assert response.status_code == 404

    def test_legacy_path_is_unaffected(self, client: TestClient, db_session: Session) -> None:
        """Backward-compat pin: legacy `uploaded_image_id` requests still work unchanged."""
        from app.db.models.uploaded_image import UploadedImage

        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)
        image = UploadedImage(
            user_id=user_id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add(image)
        db_session.flush()

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(response_id),
                "uploaded_image_id": str(image.id),
            },
        )

        assert response.status_code == 202


class TestPhase2AnalysisPreview:
    def test_completed_phase2_analysis_includes_score_when_populated(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)
        capture_set_id = _make_ready_capture_set(db_session, user_id)
        analysis_repository = FacialAnalysisRepository(db_session)

        from app.modules.capture.freeze import freeze_capture_set_and_create_analysis

        analysis = freeze_capture_set_and_create_analysis(
            db_session,
            pose_capture_set_id=capture_set_id,
            user_id=user_id,
            questionnaire_response_id=response_id,
            schema_version="phase2-v1",
        )
        assert analysis is not None
        analysis_repository.mark_processing(analysis)
        analysis_repository.mark_completed(
            analysis, measurements={}, analysis_content={}, prompt_version="1.0"
        )
        analysis.overall_score = 74
        analysis.overall_confidence = "Medium"
        analysis.scoring_version = "phase2-v1"
        db_session.commit()

        response = client.get(f"/api/v1/analysis/{analysis.id}")

        preview = response.json()["data"]["preview"]
        assert preview["overall_score"] == 74
        assert preview["overall_confidence"] == "Medium"
        assert preview["scoring_version"] == "phase2-v1"

    def test_completed_phase2_analysis_omits_score_when_not_yet_computed(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)
        capture_set_id = _make_ready_capture_set(db_session, user_id)
        analysis_repository = FacialAnalysisRepository(db_session)

        from app.modules.capture.freeze import freeze_capture_set_and_create_analysis

        analysis = freeze_capture_set_and_create_analysis(
            db_session,
            pose_capture_set_id=capture_set_id,
            user_id=user_id,
            questionnaire_response_id=response_id,
            schema_version="phase2-v1",
        )
        assert analysis is not None
        analysis_repository.mark_processing(analysis)
        analysis_repository.mark_completed(
            analysis, measurements={}, analysis_content={}, prompt_version="1.0"
        )

        response = client.get(f"/api/v1/analysis/{analysis.id}")

        preview = response.json()["data"]["preview"]
        assert "overall_score" not in preview
        assert "overall_confidence" not in preview
        assert "scoring_version" not in preview

    def test_legacy_analysis_never_shows_score_fields(
        self, client: TestClient, db_session: Session
    ) -> None:
        from app.db.models.uploaded_image import UploadedImage

        user_id = _authenticate(client, db_session)
        response_id = _make_completed_questionnaire(db_session, user_id)
        image = UploadedImage(
            user_id=user_id,
            storage_reference="images/user/token.jpg",
            mime_type="image/jpeg",
            file_size_bytes=1024,
            validation_status="valid",
        )
        db_session.add(image)
        db_session.flush()
        analysis_repository = FacialAnalysisRepository(db_session)
        analysis = analysis_repository.create_pending(user_id, response_id, image.id)
        analysis_repository.mark_processing(analysis)
        analysis_repository.mark_completed(
            analysis, measurements={}, analysis_content={}, prompt_version="1.0"
        )

        response = client.get(f"/api/v1/analysis/{analysis.id}")

        preview = response.json()["data"]["preview"]
        assert "overall_score" not in preview
        assert "overall_confidence" not in preview
        assert "scoring_version" not in preview
