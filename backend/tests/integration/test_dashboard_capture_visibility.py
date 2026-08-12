"""P2-DASH-004: an in-progress capture set never appears in `GET /api/v1/reports`
(`PHASE2_API_SPEC.md` §25) — it surfaces only via the separate
`GET /api/v1/capture-sets/active`-driven "Continue Analysis" entry point.

Mounts both the capture and report routers on one app, sharing the test's
transactional `db_session`, mirroring the pattern
`tests/modules/capture/test_router.py` and `tests/modules/report/test_report_router.py`
already establish individually for their own router-under-test.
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
from app.modules.capture.router import get_pose_upload_rate_limiter_dependency
from app.modules.capture.router import router as capture_router
from app.modules.report.router import get_before_after_retry_rate_limiter_dependency
from app.modules.report.router import router as report_router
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
            _env_file=None,  # type: ignore[call-arg]
            database_url="unused-in-these-tests",
            session_secret=TEST_SECRET,
            local_storage_root=str(tmp_path),
            r2_account_id=None,
            r2_access_key_id=None,
            r2_secret_access_key=None,
            r2_images_bucket_name=None,
            r2_reports_bucket_name=None,
            llm_runtime_url=None,
        )

    def _permissive_rate_limiter() -> InMemoryRateLimiter:
        return InMemoryRateLimiter(max_requests=1000, window_seconds=60)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.dependency_overrides[get_pose_upload_rate_limiter_dependency] = (
        _permissive_rate_limiter
    )
    application.dependency_overrides[get_before_after_retry_rate_limiter_dependency] = (
        _permissive_rate_limiter
    )
    application.include_router(capture_router, prefix="/api/v1")
    application.include_router(report_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _authenticate(client: TestClient, db_session: Session) -> uuid.UUID:
    from app.db.models.user import User

    user = User()
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


class TestInProgressCaptureNeverAppearsInReportList:
    def test_in_progress_capture_is_absent_from_reports_but_present_as_active(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)

        created = client.post("/api/v1/capture-sets")
        assert created.status_code == 201

        reports = client.get("/api/v1/reports")
        assert reports.status_code == 200
        assert reports.json()["data"]["reports"] == []
        assert reports.json()["data"]["total"] == 0

        active = client.get("/api/v1/capture-sets/active")
        assert active.status_code == 200
        assert active.json()["data"]["id"] == created.json()["data"]["id"]

    def test_user_with_no_capture_and_no_analyses_sees_both_empty(
        self, client: TestClient, db_session: Session
    ) -> None:
        _authenticate(client, db_session)

        reports = client.get("/api/v1/reports")
        active = client.get("/api/v1/capture-sets/active")

        assert reports.json()["data"]["reports"] == []
        assert active.json()["data"] is None
