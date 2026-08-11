"""Phase 2 Seven-Pose Backend API contract tests (P2-API-009, P2-API-010).

Two axes, mirroring `test_api_spec_conformance.py`'s Phase 1 suite:

1. **Route-inventory boundary** (P2-API-009, `PHASE2_API_SPEC.md` §14/§37):
   no CV/fusion/scoring-internal stage is exposed as a standalone public
   route, and the capture-set/pose/analysis routes this phase built match
   `PHASE2_API_SPEC.md` §36 exactly (scoped to what's actually built —
   the enriched-report/Before-After surface is a later phase, out of
   scope here).
2. **Error contract** (P2-API-010, `PHASE2_API_SPEC.md` §28): every new
   Phase 2 error code this phase's endpoints can actually trigger is
   reproduced with its exact documented HTTP status.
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
from app.modules.analysis.router import get_analysis_rate_limiter_dependency
from app.modules.analysis.router import router as analysis_router
from app.modules.capture.repository import PoseImageRepository
from app.modules.capture.router import get_pose_upload_rate_limiter_dependency
from app.modules.capture.router import router as capture_router
from app.modules.user.dependencies import SESSION_COOKIE_NAME
from tests.modules.upload.conftest import make_image_bytes

TEST_SECRET = "test-session-secret"

# ==========================================================================
# Axis 1 — route inventory (P2-API-009)
# ==========================================================================

#: The Phase 2 Seven-Pose Backend API routes actually built in this phase
#: (`PHASE2_API_SPEC.md` §36, scoped to §8's endpoints — the report/scoring/
#: Before-After surface is a later phase and intentionally absent here).
BUILT_PHASE2_ENDPOINTS: set[tuple[str, str]] = {
    ("POST", "/api/v1/capture-sets"),
    ("GET", "/api/v1/capture-sets/active"),
    ("GET", "/api/v1/capture-sets/{capture_set_id}"),
    ("PUT", "/api/v1/capture-sets/{capture_set_id}/poses/{pose_type}"),
    ("GET", "/api/v1/capture-sets/{capture_set_id}/poses/{pose_type}"),
    ("DELETE", "/api/v1/capture-sets/{capture_set_id}/poses/{pose_type}"),
    ("POST", "/api/v1/analysis"),
    ("GET", "/api/v1/analysis/{analysis_id}"),
}

#: Internal orchestrator stages (`PHASE2_API_SPEC.md` §14, §37) that must
#: never be reachable as a standalone public route.
_FORBIDDEN_INTERNAL_PATH_FRAGMENTS = (
    "mediapipe",
    "opencv",
    "run-cv",
    "cv-extract",
    "fuse",
    "fusion",
    "scoring-internal",
    "run-scoring",
    "run-llm",
)


def _live_routes(app: FastAPI) -> set[tuple[str, str]]:
    routes: set[tuple[str, str]] = set()
    for route in app.routes:
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None)
        if path is None or methods is None:
            continue
        for method in methods:
            if method == "HEAD":
                continue
            routes.add((method, path))
    return routes


def _phase2_app() -> FastAPI:
    application = FastAPI()
    application.include_router(capture_router, prefix="/api/v1")
    application.include_router(analysis_router, prefix="/api/v1")
    return application


class TestRouteInventory:
    def test_no_internal_cv_fusion_or_scoring_routes_are_exposed(self) -> None:
        app = _phase2_app()

        for _method, path in _live_routes(app):
            lowered = path.lower()
            for fragment in _FORBIDDEN_INTERNAL_PATH_FRAGMENTS:
                assert fragment not in lowered, f"internal-stage route leaked publicly: {path}"

    def test_every_built_endpoint_matches_the_spec(self) -> None:
        app = _phase2_app()

        live = _live_routes(app)
        missing = BUILT_PHASE2_ENDPOINTS - live
        assert (
            not missing
        ), f"endpoints documented in PHASE2_API_SPEC.md §36 but not live: {missing}"

    def test_no_undocumented_capture_or_analysis_endpoints_exist(self) -> None:
        app = _phase2_app()

        live = _live_routes(app)
        # Every live route under /capture-sets or /analysis must be one of
        # the documented §36 endpoints — nothing extra is exposed.
        capture_or_analysis_routes = {
            (method, path)
            for method, path in live
            if path.startswith("/api/v1/capture-sets") or path.startswith("/api/v1/analysis")
        }
        extra = capture_or_analysis_routes - BUILT_PHASE2_ENDPOINTS
        assert not extra, f"undocumented capture/analysis routes exposed: {extra}"


# ==========================================================================
# Axis 2 — error contract (P2-API-010)
# ==========================================================================


@pytest.fixture()
def app(db_session: Session, tmp_path: Path) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    def _get_settings() -> Settings:
        return Settings(
            _env_file=None,  # type: ignore[call-arg]
            database_url="unused-in-these-tests",
            session_secret=TEST_SECRET,
            local_storage_root=str(tmp_path),
            r2_account_id=None,
            r2_access_key_id=None,
            r2_secret_access_key=None,
            r2_images_bucket_name=None,
            r2_reports_bucket_name=None,
        )

    def _permissive_limiter() -> InMemoryRateLimiter:
        return InMemoryRateLimiter(max_requests=1000, window_seconds=60)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.dependency_overrides[get_pose_upload_rate_limiter_dependency] = _permissive_limiter
    application.dependency_overrides[get_analysis_rate_limiter_dependency] = _permissive_limiter
    application.include_router(capture_router, prefix="/api/v1")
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


class TestErrorContract:
    """Table-driven per `PHASE2_API_SPEC.md` §28 — one case per code this phase's endpoints
    trigger."""

    def test_capture_set_not_found_is_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = client.get(f"/api/v1/capture-sets/{uuid.uuid4()}")

        assert response.status_code == 404
        assert response.json()["errors"][0]["code"] == "CAPTURE_SET_NOT_FOUND"

    def test_capture_set_frozen_is_409(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate(client, db_session)
        capture_set = PoseCaptureSet(user_id=user_id)
        db_session.add(capture_set)
        db_session.flush()
        capture_set.status = "frozen"
        capture_set.frozen_at = capture_set.created_at
        db_session.flush()

        response = client.put(
            f"/api/v1/capture-sets/{capture_set.id}/poses/FRONT_FACE",
            files={"file": ("p.jpg", make_image_bytes(400, 400, "JPEG"), "image/jpeg")},
            data={"capture_source": "upload"},
        )

        assert response.status_code == 409
        assert response.json()["errors"][0]["code"] == "CAPTURE_SET_FROZEN"

    def test_invalid_pose_type_is_422(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate(client, db_session)
        capture_set = PoseCaptureSet(user_id=user_id)
        db_session.add(capture_set)
        db_session.flush()

        response = client.put(
            f"/api/v1/capture-sets/{capture_set.id}/poses/SIDEWAYS",
            files={"file": ("p.jpg", make_image_bytes(400, 400, "JPEG"), "image/jpeg")},
            data={"capture_source": "upload"},
        )

        assert response.status_code == 422
        assert response.json()["errors"][0]["code"] == "INVALID_POSE_TYPE"

    def test_pose_still_validating_is_409(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate(client, db_session)
        capture_set = PoseCaptureSet(user_id=user_id)
        db_session.add(capture_set)
        db_session.flush()
        image_repo = PoseImageRepository(db_session)
        slot = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/x.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALIDATING"
        db_session.flush()

        response = client.delete(f"/api/v1/capture-sets/{capture_set.id}/poses/FRONT_FACE")

        assert response.status_code == 409
        assert response.json()["errors"][0]["code"] == "POSE_STILL_VALIDATING"

    def test_capture_not_ready_is_409(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate(client, db_session)
        questionnaire = QuestionnaireResponse(
            user_id=user_id, responses={"q": "a"}, completed_at=datetime.now(UTC)
        )
        capture_set = PoseCaptureSet(user_id=user_id)
        db_session.add_all([questionnaire, capture_set])
        db_session.flush()
        # No pose_images rows at all — zero of seven VALID.

        response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(questionnaire.id),
                "pose_capture_set_id": str(capture_set.id),
            },
        )

        assert response.status_code == 409
        assert response.json()["errors"][0]["code"] == "CAPTURE_NOT_READY"

    def test_both_or_neither_analysis_input_is_422(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        questionnaire = QuestionnaireResponse(
            user_id=user_id, responses={"q": "a"}, completed_at=datetime.now(UTC)
        )
        db_session.add(questionnaire)
        db_session.flush()

        response = client.post(
            "/api/v1/analysis", json={"questionnaire_response_id": str(questionnaire.id)}
        )

        assert response.status_code == 422

    def test_missing_session_is_401(self, client: TestClient) -> None:
        response = client.post("/api/v1/capture-sets")

        assert response.status_code == 401

    def test_non_owner_is_403(self, client: TestClient, db_session: Session) -> None:
        owner_id = _authenticate(client, db_session)
        capture_set = PoseCaptureSet(user_id=owner_id)
        db_session.add(capture_set)
        db_session.flush()
        client.cookies.clear()
        _authenticate(client, db_session)

        response = client.get(f"/api/v1/capture-sets/{capture_set.id}")

        assert response.status_code == 403
