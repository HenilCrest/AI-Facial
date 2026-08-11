"""API tests for the capture router — `PHASE2_API_SPEC.md` §4, §6, §10 (P2-API-001–006, 011).

Mirrors the app-under-test pattern in `tests/modules/upload/test_upload_router.py`
and `tests/modules/analysis/test_analysis_router.py`: a minimal FastAPI app
mounting only the router under test, real exception handlers, and
`get_db`/`get_settings` overridden onto the transactional `db_session`
fixture and a `tmp_path`-scoped storage root.
"""

import uuid
from collections.abc import Iterator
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
from app.db.models.user import User
from app.modules.capture.repository import PoseImageRepository
from app.modules.capture.router import get_pose_upload_rate_limiter_dependency
from app.modules.capture.router import router as capture_router
from app.modules.user.dependencies import SESSION_COOKIE_NAME
from tests.modules.upload.conftest import make_image_bytes

TEST_SECRET = "test-session-secret"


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

    def _permissive_rate_limiter() -> InMemoryRateLimiter:
        return InMemoryRateLimiter(max_requests=1000, window_seconds=60)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.dependency_overrides[get_pose_upload_rate_limiter_dependency] = (
        _permissive_rate_limiter
    )
    application.include_router(capture_router, prefix="/api/v1")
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


def _put_pose(
    client: TestClient,
    capture_set_id: str,
    pose_type: str,
    data: bytes,
    capture_source: str = "upload",
    content_type: str = "image/jpeg",
):
    return client.put(
        f"/api/v1/capture-sets/{capture_set_id}/poses/{pose_type}",
        files={"file": ("photo.jpg", data, content_type)},
        data={"capture_source": capture_source},
    )


class TestCreateCaptureSet:
    def test_first_call_returns_201(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = client.post("/api/v1/capture-sets")

        assert response.status_code == 201
        body = response.json()
        assert body["data"]["status"] == "in_progress"
        assert body["data"]["poses_completed"] == 0
        assert body["data"]["poses_total"] == 7

    def test_second_call_returns_200_with_same_set(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)
        first = client.post("/api/v1/capture-sets")

        second = client.post("/api/v1/capture-sets")

        assert second.status_code == 200
        assert second.json()["data"]["id"] == first.json()["data"]["id"]

    def test_without_session_returns_401(self, client: TestClient) -> None:
        response = client.post("/api/v1/capture-sets")

        assert response.status_code == 401


class TestGetActiveCaptureSet:
    def test_returns_null_when_none_exists(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = client.get("/api/v1/capture-sets/active")

        assert response.status_code == 200
        assert response.json()["data"] is None

    def test_returns_the_in_progress_set(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")

        response = client.get("/api/v1/capture-sets/active")

        assert response.status_code == 200
        assert response.json()["data"]["id"] == created.json()["data"]["id"]
        assert "poses" in response.json()["data"]
        assert len(response.json()["data"]["poses"]) == 7

    def test_frozen_set_is_not_returned_as_active(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        capture_set = PoseCaptureSet(user_id=user_id)
        db_session.add(capture_set)
        db_session.flush()
        capture_set.status = "frozen"
        capture_set.frozen_at = capture_set.created_at
        db_session.flush()

        response = client.get("/api/v1/capture-sets/active")

        assert response.json()["data"] is None

    def test_another_users_in_progress_set_is_never_returned(
        self, client: TestClient, db_session: Session
    ) -> None:
        """P2-DASH-005: `/capture-sets/active` is scoped server-side, same
        as every other dashboard query — a second user's in-progress set
        never leaks into the caller's own lookup."""
        other_user_id = uuid.uuid4()
        db_session.add(User(id=other_user_id))
        db_session.flush()
        db_session.add(PoseCaptureSet(user_id=other_user_id))
        db_session.flush()

        _authenticate(client, db_session)

        response = client.get("/api/v1/capture-sets/active")

        assert response.status_code == 200
        assert response.json()["data"] is None


class TestGetCaptureSet:
    def test_owner_can_read(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]

        response = client.get(f"/api/v1/capture-sets/{capture_set_id}")

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["can_start_analysis"] is False
        assert set(data["poses"].keys()) == {
            "FRONT_FACE",
            "LEFT_PROFILE",
            "RIGHT_PROFILE",
            "LEFT_45",
            "RIGHT_45",
            "SMILE",
            "TOP_OF_HEAD",
        }

    def test_non_owner_gets_403(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]
        client.cookies.clear()
        _authenticate(client, db_session)

        response = client.get(f"/api/v1/capture-sets/{capture_set_id}")

        assert response.status_code == 403

    def test_missing_id_gets_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = client.get(f"/api/v1/capture-sets/{uuid.uuid4()}")

        assert response.status_code == 404


class TestSubmitPose:
    def test_valid_submission_returns_202(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]

        response = _put_pose(
            client, capture_set_id, "FRONT_FACE", make_image_bytes(400, 400, "JPEG")
        )

        assert response.status_code == 202
        data = response.json()["data"]
        assert data["status"] == "VALIDATING"
        assert data["pose_type"] == "FRONT_FACE"
        assert data["capture_source"] == "upload"

    def test_progress_reflects_the_submission(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]
        _put_pose(client, capture_set_id, "FRONT_FACE", make_image_bytes(400, 400, "JPEG"))

        response = client.get(f"/api/v1/capture-sets/{capture_set_id}")

        assert response.json()["data"]["poses"]["FRONT_FACE"]["status"] == "VALIDATING"

    def test_invalid_pose_type_returns_422(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]

        response = _put_pose(
            client, capture_set_id, "NOT_A_POSE", make_image_bytes(400, 400, "JPEG")
        )

        assert response.status_code == 422
        assert response.json()["errors"][0]["code"] == "INVALID_POSE_TYPE"

    def test_submission_against_frozen_set_returns_409(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate(client, db_session)
        capture_set = PoseCaptureSet(user_id=user_id)
        db_session.add(capture_set)
        db_session.flush()
        capture_set.status = "frozen"
        capture_set.frozen_at = capture_set.created_at
        db_session.flush()

        response = _put_pose(
            client, str(capture_set.id), "FRONT_FACE", make_image_bytes(400, 400, "JPEG")
        )

        assert response.status_code == 409
        assert response.json()["errors"][0]["code"] == "CAPTURE_SET_FROZEN"

    def test_submission_while_validating_returns_409(
        self, client: TestClient, db_session: Session
    ) -> None:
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

        response = _put_pose(
            client, str(capture_set.id), "FRONT_FACE", make_image_bytes(400, 400, "JPEG")
        )

        assert response.status_code == 409
        assert response.json()["errors"][0]["code"] == "POSE_STILL_VALIDATING"

    def test_missing_capture_set_returns_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)

        response = _put_pose(
            client, str(uuid.uuid4()), "FRONT_FACE", make_image_bytes(400, 400, "JPEG")
        )

        assert response.status_code == 404

    def test_oversized_file_returns_413(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]

        response = _put_pose(client, capture_set_id, "FRONT_FACE", b"a" * (10 * 1024 * 1024 + 1))

        assert response.status_code == 413

    def test_unsupported_format_returns_415(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]

        response = _put_pose(
            client,
            capture_set_id,
            "FRONT_FACE",
            make_image_bytes(300, 300, "JPEG"),
            content_type="image/gif",
        )

        assert response.status_code == 415

    def test_without_session_returns_401(self, client: TestClient, db_session: Session) -> None:
        response = _put_pose(
            client, str(uuid.uuid4()), "FRONT_FACE", make_image_bytes(400, 400, "JPEG")
        )

        assert response.status_code == 401

    def test_non_owner_gets_403(self, client: TestClient, db_session: Session) -> None:
        """P2-SEC-001: ownership is re-verified for the mutating upload path
        too, not just the read-only siblings covered elsewhere in this file."""
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]
        client.cookies.clear()
        _authenticate(client, db_session)

        response = _put_pose(
            client, capture_set_id, "FRONT_FACE", make_image_bytes(400, 400, "JPEG")
        )

        assert response.status_code == 403


class TestGetPoseDetail:
    def test_untouched_slot_returns_pending(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]

        response = client.get(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["status"] == "PENDING"
        assert data["validation"] is None

    def test_after_submission_returns_validating_with_no_validation_yet(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]
        _put_pose(client, capture_set_id, "FRONT_FACE", make_image_bytes(400, 400, "JPEG"))

        response = client.get(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")

        data = response.json()["data"]
        assert data["status"] == "VALIDATING"
        assert data["validation"] is None

    def test_non_owner_gets_403(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]
        client.cookies.clear()
        _authenticate(client, db_session)

        response = client.get(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")

        assert response.status_code == 403


class TestRemovePose:
    def test_removing_untouched_slot_is_a_no_op_success(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]

        response = client.delete(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")

        assert response.status_code == 200
        assert response.json()["data"]["status"] == "PENDING"

    def test_removing_a_submitted_slot_returns_it_to_pending(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]
        _put_pose(client, capture_set_id, "FRONT_FACE", make_image_bytes(400, 400, "JPEG"))

        # Slot is VALIDATING right after submission — settle it first
        # (removal while VALIDATING is a documented 409, exercised below).
        image_repo = PoseImageRepository(db_session)
        slot = image_repo.get_slot(uuid.UUID(capture_set_id), "FRONT_FACE")
        assert slot is not None
        slot.status = "VALID"
        # `status='VALID'` requires a non-null `storage_reference` (CHECK
        # constraint) — real rows only reach `VALID` via `run_validation_pipeline`,
        # which sets this as part of the same transition.
        slot.storage_reference = "poses/test-forced-valid.jpg"
        db_session.flush()

        response = client.delete(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")

        assert response.status_code == 200
        follow_up = client.get(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")
        assert follow_up.json()["data"]["status"] == "PENDING"

    def test_removing_while_validating_returns_409(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]
        _put_pose(client, capture_set_id, "FRONT_FACE", make_image_bytes(400, 400, "JPEG"))

        response = client.delete(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")

        assert response.status_code == 409
        assert response.json()["errors"][0]["code"] == "POSE_STILL_VALIDATING"

    def test_non_owner_gets_403(self, client: TestClient, db_session: Session) -> None:
        _authenticate(client, db_session)
        created = client.post("/api/v1/capture-sets")
        capture_set_id = created.json()["data"]["id"]
        client.cookies.clear()
        _authenticate(client, db_session)

        response = client.delete(f"/api/v1/capture-sets/{capture_set_id}/poses/FRONT_FACE")

        assert response.status_code == 403
