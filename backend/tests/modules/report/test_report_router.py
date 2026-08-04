"""API tests for the report router (TASK-10.5, TASK-10.6, TASK-10.7).

Mirrors the app-under-test pattern in `tests/modules/analysis/test_analysis_router.py`.
`_run_render_in_background` is monkeypatched to a no-op by default for the
same reason `_run_pipeline_in_background` is stubbed there: it would open a
second, independent `SessionLocal()` session against the real database,
invisible to this file's transactional `db_session` fixture. Tests that need
to observe the rendered result invoke `ReportService.render_and_store`
directly instead.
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
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.ai.llm_client import LLMClient
from app.modules.report.repository import ReportFileRepository
from app.modules.report.router import _build_enrichment_client, get_report_service
from app.modules.report.router import router as report_router
from app.modules.report.service import ReportService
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
            r2_account_id=None,
            r2_access_key_id=None,
            r2_secret_access_key=None,
            r2_images_bucket_name=None,
            r2_reports_bucket_name=None,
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
    from app.core.security import issue_session_token

    user = User()
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


def _seed_analysis(
    db_session: Session, user_id: uuid.UUID, *, is_unlocked: bool = False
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
    )
    if is_unlocked:
        analysis.is_unlocked = True
        analysis.unlocked_at = datetime.now(UTC)
    db_session.add(analysis)
    db_session.flush()
    return analysis


class TestListReports:
    def test_returns_only_the_caller_own_reports(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        mine = _seed_analysis(db_session, user_id)
        other_user = User()
        db_session.add(other_user)
        db_session.flush()
        _seed_analysis(db_session, other_user.id)

        response = client.get("/api/v1/reports")

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["total"] == 1
        assert body["data"]["reports"][0]["id"] == str(mine.id)
        assert body["data"]["page"] == 1
        assert body["data"]["page_size"] == 20

    def test_includes_locked_and_unlocked_reports(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        _seed_analysis(db_session, user_id, is_unlocked=False)
        _seed_analysis(db_session, user_id, is_unlocked=True)

        response = client.get("/api/v1/reports")

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["total"] == 2
        assert body["data"]["unlocked_count"] == 1
        assert body["data"]["locked_count"] == 1

    def test_empty_list_for_a_new_user(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.get("/api/v1/reports")

        assert response.status_code == 200
        assert response.json()["data"]["reports"] == []
        assert response.json()["data"]["total"] == 0

    def test_pagination_respects_page_size(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        for _ in range(3):
            _seed_analysis(db_session, user_id)

        response = client.get("/api/v1/reports", params={"page": 1, "page_size": 2})

        assert response.status_code == 200
        body = response.json()["data"]
        assert len(body["reports"]) == 2
        assert body["total"] == 3


class TestGetReport:
    def test_locked_report_returns_200_with_null_content(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=False)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["is_unlocked"] is False
        assert data["analysis_content"] is None

    def test_unlocked_report_returns_full_content(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["is_unlocked"] is True
        assert data["analysis_content"] == {"hair": {"summary": "Testing summary."}}
        assert data["schema_version"] == "1.0"
        assert data["unlocked_at"] is not None

    def test_nonexistent_report_returns_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{uuid.uuid4()}")

        assert response.status_code == 404

    def test_non_owner_gets_404_not_403(self, client: TestClient, db_session: Session) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, owner_id, is_unlocked=False)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert response.status_code == 404


class TestDownloadReport:
    def test_locked_report_returns_403(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=False)

        response = client.get(f"/api/v1/reports/{analysis.id}/download")

        assert response.status_code == 403

    def test_nonexistent_report_returns_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{uuid.uuid4()}/download")

        assert response.status_code == 404

    def test_non_owner_gets_404(self, client: TestClient, db_session: Session) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, owner_id, is_unlocked=True)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{analysis.id}/download")

        assert response.status_code == 404

    def test_first_request_returns_202_pending(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}/download")

        assert response.status_code == 202
        assert response.json()["data"]["status"] == "pending"

    def test_second_request_while_pending_also_returns_202(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)

        first = client.get(f"/api/v1/reports/{analysis.id}/download")
        second = client.get(f"/api/v1/reports/{analysis.id}/download")

        assert first.status_code == 202
        assert second.status_code == 202

    def test_ready_file_is_returned_as_a_pdf_binary(
        self, client: TestClient, db_session: Session, tmp_path: Path
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)
        # Drive an actual render synchronously (bypassing the stubbed
        # background task) to put a `generated` row in place. R2 *and*
        # enrichment fields are explicitly nulled out (mirroring the `app`
        # fixture's `_get_settings`) so this doesn't pick up real
        # credentials from the developer's own `backend/.env` via
        # pydantic-settings' dotenv fallback — R2 creds would silently
        # write to the real bucket instead of `tmp_path`, and a real
        # `GEMINI_API_KEY`/`LLM_RUNTIME_URL` would make this test actually
        # call Gemini and/or a real local Ollama instance (which can take
        # well over a minute per generation), rather than exercising the
        # module in isolation.
        settings = Settings(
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
        service: ReportService = get_report_service(db_session, settings)
        state = service.get_download(user_id, analysis.id)
        service.render_and_store(state.report_file.id, analysis.id)

        response = client.get(f"/api/v1/reports/{analysis.id}/download")

        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")

    def test_failed_render_is_retryable_on_next_request(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)
        repository = ReportFileRepository(db_session)
        failed = repository.create_pending(analysis.id, "1.0")
        repository.mark_failed(failed)

        response = client.get(f"/api/v1/reports/{analysis.id}/download")

        assert response.status_code == 202


class TestGetReportPhoto:
    def test_locked_report_returns_403(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=False)

        response = client.get(f"/api/v1/reports/{analysis.id}/photo")

        assert response.status_code == 403

    def test_nonexistent_report_returns_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{uuid.uuid4()}/photo")

        assert response.status_code == 404

    def test_non_owner_gets_404(self, client: TestClient, db_session: Session) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, owner_id, is_unlocked=True)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{analysis.id}/photo")

        assert response.status_code == 404

    def test_returns_the_original_photo_bytes(
        self, client: TestClient, db_session: Session, tmp_path: Path
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)
        # `_seed_analysis`'s `storage_reference` ("images/abc.jpg") doesn't
        # point at a real file by default — write one at that exact path so
        # this test exercises a real storage read, not the "missing photo"
        # degradation path.
        image_path = tmp_path / "images" / "abc.jpg"
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(b"fake-jpeg-bytes")

        response = client.get(f"/api/v1/reports/{analysis.id}/photo")

        assert response.status_code == 200
        assert response.headers["content-type"] == "image/jpeg"
        assert response.content == b"fake-jpeg-bytes"

    def test_missing_photo_file_returns_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)
        # storage_reference points nowhere on disk — the original photo is
        # unreadable, distinct from the locked-report 403 case above.

        response = client.get(f"/api/v1/reports/{analysis.id}/photo")

        assert response.status_code == 404


class TestGetReportFeaturePhoto:
    def test_locked_report_returns_403(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=False)

        response = client.get(f"/api/v1/reports/{analysis.id}/photo/eyes")

        assert response.status_code == 403

    def test_nonexistent_report_returns_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{uuid.uuid4()}/photo/eyes")

        assert response.status_code == 404

    def test_non_owner_gets_404(self, client: TestClient, db_session: Session) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, owner_id, is_unlocked=True)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{analysis.id}/photo/eyes")

        assert response.status_code == 404

    def test_unrecognized_feature_key_returns_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}/photo/not-a-real-area")

        assert response.status_code == 404

    def test_missing_photo_file_returns_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)
        # storage_reference points nowhere on disk.

        response = client.get(f"/api/v1/reports/{analysis.id}/photo/eyes")

        assert response.status_code == 404

    def test_no_detectable_face_returns_404(
        self, client: TestClient, db_session: Session, tmp_path: Path
    ) -> None:
        from tests.modules.analysis.cv.conftest import make_blank_image_bytes

        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)
        image_path = tmp_path / "images" / "abc.jpg"
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(make_blank_image_bytes())

        response = client.get(f"/api/v1/reports/{analysis.id}/photo/eyes")

        assert response.status_code == 404

    def test_returns_a_png_crop_for_a_valid_feature_area(
        self, client: TestClient, db_session: Session, tmp_path: Path
    ) -> None:
        from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)
        image_path = tmp_path / "images" / "abc.jpg"
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(make_synthetic_face_bytes())

        response = client.get(f"/api/v1/reports/{analysis.id}/photo/eyes")

        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert response.content.startswith(b"\x89PNG")


class TestBuildEnrichmentClient:
    """`_build_enrichment_client`: Ollama only when enrichment is opted in
    and the runtime is configured (Gemini removed 2026-07-30)."""

    def test_ollama_client_when_enabled_and_runtime_configured(self) -> None:
        settings = Settings(
            database_url="unused",
            session_secret="unused",
            report_enrichment_enabled=True,
            llm_runtime_url="http://localhost:11434",
        )

        client = _build_enrichment_client(settings)

        assert isinstance(client, LLMClient)

    def test_none_when_enrichment_disabled_even_if_runtime_configured(
        self,
    ) -> None:
        settings = Settings(
            database_url="unused",
            session_secret="unused",
            report_enrichment_enabled=False,
            llm_runtime_url="http://localhost:11434",
        )

        client = _build_enrichment_client(settings)

        assert client is None

    def test_none_when_runtime_is_not_configured(self) -> None:
        settings = Settings(
            database_url="unused",
            session_secret="unused",
            report_enrichment_enabled=True,
            llm_runtime_url=None,
        )

        client = _build_enrichment_client(settings)

        assert client is None


class _SharedTestSession:
    """Wrap the transactional test session so `prefetch_report_pdf`'s
    `SessionLocal()` / `close()` / `commit()` don't tear down the fixture."""

    def __init__(self, inner: Session) -> None:
        self._inner = inner

    def __getattr__(self, name: str) -> object:
        return getattr(self._inner, name)

    def close(self) -> None:
        return None

    def commit(self) -> None:
        self._inner.flush()

    def rollback(self) -> None:
        self._inner.flush()


class TestPrefetchReportPdf:
    """`prefetch_report_pdf` creates a pending row and schedules render once."""

    def test_schedules_render_when_no_file_exists(
        self, db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        scheduled: list[tuple[uuid.UUID, uuid.UUID]] = []

        def _capture(report_file_id: uuid.UUID, analysis_id: uuid.UUID, _settings: Settings) -> None:
            scheduled.append((report_file_id, analysis_id))

        monkeypatch.setattr(report_router_module, "_run_render_in_background", _capture)
        monkeypatch.setattr(
            report_router_module, "SessionLocal", lambda: _SharedTestSession(db_session)
        )

        user = User()
        db_session.add(user)
        db_session.flush()
        analysis = _seed_analysis(db_session, user.id, is_unlocked=True)

        settings = Settings(
            database_url="unused",
            session_secret=TEST_SECRET,
            local_storage_root=str(tmp_path),
            llm_runtime_url=None,
            report_enrichment_enabled=False,
        )
        report_router_module.prefetch_report_pdf(analysis.id, settings)

        assert len(scheduled) == 1
        assert scheduled[0][1] == analysis.id
        latest = ReportFileRepository(db_session).get_latest(analysis.id)
        assert latest is not None
        assert latest.status == "pending"
        assert latest.id == scheduled[0][0]

    def test_skips_when_generated_file_already_exists(
        self, db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        scheduled: list[object] = []
        monkeypatch.setattr(
            report_router_module,
            "_run_render_in_background",
            lambda *a, **k: scheduled.append(a),
        )
        monkeypatch.setattr(
            report_router_module, "SessionLocal", lambda: _SharedTestSession(db_session)
        )

        user = User()
        db_session.add(user)
        db_session.flush()
        analysis = _seed_analysis(db_session, user.id, is_unlocked=True)
        report_file = ReportFileRepository(db_session).create_pending(analysis.id, "1.1")
        ReportFileRepository(db_session).mark_generated(
            report_file, storage_reference="reports/ready.pdf", file_size_bytes=10
        )
        db_session.flush()

        settings = Settings(
            database_url="unused",
            session_secret=TEST_SECRET,
            local_storage_root=str(tmp_path),
            llm_runtime_url=None,
            report_enrichment_enabled=False,
        )
        report_router_module.prefetch_report_pdf(analysis.id, settings)

        assert scheduled == []
