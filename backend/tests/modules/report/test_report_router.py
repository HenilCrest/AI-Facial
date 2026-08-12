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
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.modules.report.router as report_router_module
from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.rate_limit import InMemoryRateLimiter
from app.db.models.analysis_derived_asset import AnalysisDerivedAsset
from app.db.models.before_after_asset import BeforeAfterAsset
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.ai.hosted_llm_client import HostedLLMClient
from app.modules.analysis.ai.llm_client import LLMClient
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.report.repository import ReportFileRepository
from app.modules.report.router import (
    _build_enrichment_client,
    get_before_after_retry_rate_limiter_dependency,
    get_report_service,
)
from app.modules.report.router import router as report_router
from app.modules.report.service import ReportService
from app.modules.user.dependencies import SESSION_COOKIE_NAME

TEST_SECRET = "test-session-secret"


@pytest.fixture(autouse=True)
def _stub_background_render(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(report_router_module, "_run_render_in_background", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def _stub_before_after_background_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """`run_before_after_attempt` opens its own `SessionLocal()`, invisible
    to this file's transactional `db_session` fixture — stubbed the same
    way `_run_render_in_background` is above. Tests that need to observe
    the generation result call `BeforeAfterAssetRepository`/the generation
    module directly instead."""
    monkeypatch.setattr(report_router_module, "run_before_after_attempt", lambda *a, **k: None)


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

    def _permissive_before_after_retry_rate_limiter() -> InMemoryRateLimiter:
        return InMemoryRateLimiter(max_requests=1000, window_seconds=60)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.dependency_overrides[get_before_after_retry_rate_limiter_dependency] = (
        _permissive_before_after_retry_rate_limiter
    )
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


def _seed_phase2_analysis(
    db_session: Session, user_id: uuid.UUID, *, is_unlocked: bool = False
) -> tuple[FacialAnalysis, PoseImage]:
    response = QuestionnaireResponse(
        user_id=user_id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    capture_set = PoseCaptureSet(user_id=user_id)
    db_session.add_all([response, capture_set])
    db_session.flush()

    pose_image = PoseImage(
        pose_capture_set_id=capture_set.id,
        pose_type="FRONT_FACE",
        capture_source="upload",
        status="VALID",
        storage_reference="poses/front.jpg",
    )
    db_session.add(pose_image)
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user_id,
        questionnaire_response_id=response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="phase2-v1",
        status="completed",
    )
    if is_unlocked:
        analysis.is_unlocked = True
        analysis.unlocked_at = datetime.now(UTC)
    db_session.add(analysis)
    db_session.flush()
    return analysis, pose_image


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
        assert body["data"]["reports"][0]["subject_name"] is None

    def test_includes_subject_name_from_questionnaire(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id)
        questionnaire = db_session.get(
            QuestionnaireResponse, analysis.questionnaire_response_id
        )
        assert questionnaire is not None
        questionnaire.responses = {**questionnaire.responses, "q_name": "Sam"}
        db_session.flush()

        response = client.get("/api/v1/reports")

        assert response.status_code == 200
        assert response.json()["data"]["reports"][0]["subject_name"] == "Sam"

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

    def test_pagination_respects_page_size(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        for _ in range(3):
            _seed_analysis(db_session, user_id)

        response = client.get("/api/v1/reports", params={"page": 1, "page_size": 2})

        assert response.status_code == 200
        body = response.json()["data"]
        assert len(body["reports"]) == 2
        assert body["total"] == 3

    def test_legacy_row_reports_defaults(self, client: TestClient, db_session: Session) -> None:
        """P2-DASH-001: a legacy row's three new fields all take their default shape."""
        user_id = _authenticate_as_new_user(client, db_session)
        _seed_analysis(db_session, user_id, is_unlocked=True)

        response = client.get("/api/v1/reports")

        row = response.json()["data"]["reports"][0]
        assert row["capture_model"] == "legacy"
        assert row["overall_score"] is None
        assert row["before_after_available"] is False

    def test_phase2_row_reports_capture_model_and_score(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        analysis.overall_score = 74
        db_session.flush()

        response = client.get("/api/v1/reports")

        row = response.json()["data"]["reports"][0]
        assert row["capture_model"] == "phase2"
        assert row["overall_score"] == 74
        assert row["before_after_available"] is False

    def test_phase2_row_reports_before_after_available_when_any_attempt_exists(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        db_session.add(
            BeforeAfterAsset(
                facial_analysis_id=analysis.id,
                user_id=user_id,
                feature="jaw",
                source_pose_image_id=pose_image.id,
            )
        )
        db_session.flush()

        response = client.get("/api/v1/reports")

        row = response.json()["data"]["reports"][0]
        assert row["before_after_available"] is True

    def test_list_response_omits_heavy_fields(self, client: TestClient, db_session: Session) -> None:
        """P2-DASH-001: no pose images, no `feature_scores` in the list response."""
        user_id = _authenticate_as_new_user(client, db_session)
        _seed_phase2_analysis(db_session, user_id, is_unlocked=True)

        response = client.get("/api/v1/reports")

        row = response.json()["data"]["reports"][0]
        assert "feature_scores" not in row
        assert "poses" not in row
        assert "visual_evidence" not in row

    def test_mixed_legacy_and_phase2_rows_in_one_list(
        self, client: TestClient, db_session: Session
    ) -> None:
        """P2-DASH-002: both row shapes returned from the same single call."""
        user_id = _authenticate_as_new_user(client, db_session)
        _seed_analysis(db_session, user_id, is_unlocked=True)
        _seed_phase2_analysis(db_session, user_id, is_unlocked=True)

        response = client.get("/api/v1/reports")

        assert response.status_code == 200
        rows = response.json()["data"]["reports"]
        capture_models = {row["capture_model"] for row in rows}
        assert capture_models == {"legacy", "phase2"}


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
        assert data["capture_model"] == "legacy"

    def test_unlocked_phase2_report_reports_capture_model(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert response.json()["data"]["capture_model"] == "phase2"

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


class TestGetReportScoring:
    """P2-SCORE-009: `scoring` is embedded in `GET /reports/{id}` post-payment only."""

    def test_unlocked_legacy_report_omits_scoring_entirely(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert "scoring" not in response.json()["data"]

    def test_unlocked_phase2_report_includes_scoring_public_view_only(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)
        analysis.feature_scores = {
            "hair": {
                "scoring_status": "not_scorable",
                "score": None,
                "confidence": None,
                "signals": ["internal-only"],
                "measurements_used": ["internal-only"],
                "poses_used": ["FRONT_FACE"],
                "explanation_inputs": {"internal": "only"},
            },
            "jaw": {
                "scoring_status": "scorable_with_score",
                "score": 80.0,
                "confidence": "High",
                "signals": [],
                "measurements_used": [],
                "poses_used": [],
                "explanation_inputs": {},
            },
        }
        analysis.overall_score = 80.0
        analysis.overall_confidence = "High"
        analysis.overall_score_contributing_features = ["jaw"]
        analysis.scoring_version = "phase6-scoring-unconfigured-v1"
        db_session.flush()

        response = client.get(f"/api/v1/reports/{analysis.id}")

        data = response.json()["data"]
        assert data["scoring"]["overall_score"] == 80.0
        assert data["scoring"]["overall_confidence"] == "High"
        assert data["scoring"]["overall_score_contributing_features"] == ["jaw"]
        assert data["scoring"]["scoring_version"] == "phase6-scoring-unconfigured-v1"
        assert data["scoring"]["feature_scores"]["jaw"] == {
            "scoring_status": "scorable_with_score",
            "score": 80.0,
            "confidence": "High",
        }
        # Internal-only traceability fields never reach the API boundary.
        assert "signals" not in data["scoring"]["feature_scores"]["hair"]
        assert "measurements_used" not in data["scoring"]["feature_scores"]["hair"]
        assert "poses_used" not in data["scoring"]["feature_scores"]["hair"]
        assert "explanation_inputs" not in data["scoring"]["feature_scores"]["hair"]

    def test_locked_phase2_report_never_exposes_scoring(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=False)
        analysis.feature_scores = {"jaw": {"scoring_status": "scorable_with_score", "score": 80.0}}
        db_session.flush()

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert "scoring" not in response.json()["data"]


class TestGetReportVisualEvidenceDerived:
    """P2-DERIV-004: `visual_evidence.derived` in `GET /reports/{id}`."""

    def test_legacy_unlocked_report_omits_visual_evidence_entirely(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert "visual_evidence" not in response.json()["data"]

    def test_locked_phase2_report_omits_visual_evidence(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=False)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert "visual_evidence" not in response.json()["data"]

    def test_unlocked_phase2_report_with_no_derived_assets_returns_empty_array(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        data = response.json()["data"]
        assert data["visual_evidence"] == {"derived": []}

    def test_unlocked_phase2_report_lists_generated_derived_assets(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        asset_repo = AnalysisDerivedAssetRepository(db_session)
        asset_repo.create_generated(
            analysis.id, "eyes", pose_image.id, "crop", "derived/eyes-crop.png"
        )
        asset_repo.create_failed(analysis.id, "jaw", pose_image.id, "crop")

        response = client.get(f"/api/v1/reports/{analysis.id}")

        derived = response.json()["data"]["visual_evidence"]["derived"]
        assert len(derived) == 1
        assert derived[0]["feature"] == "eyes"
        assert derived[0]["asset_type"] == "crop"
        assert derived[0]["source_pose"] == "FRONT_FACE"
        assert "url" in derived[0]
        assert "expires_at" in derived[0]
        assert "storage_reference" not in derived[0]


class TestGetReportBeforeAfterAvailableFeatures:
    """P2-PAY-002: `before_after_available_features` in `GET /reports/{id}`
    — post-payment only, the lightweight signal distinct from the detailed
    per-feature status served by `GET /reports/{id}/before-after` (§20)."""

    def test_legacy_unlocked_report_omits_the_field_entirely(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert "before_after_available_features" not in response.json()["data"]

    def test_locked_phase2_report_omits_the_field(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=False)
        BeforeAfterAssetRepository(db_session).start_attempt(
            analysis.id, user_id, "hair", pose_image.id
        )

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert "before_after_available_features" not in response.json()["data"]

    def test_unlocked_phase2_report_with_no_attempts_returns_empty_array(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert response.json()["data"]["before_after_available_features"] == []

    def test_unlocked_phase2_report_lists_features_with_any_attempt_regardless_of_status(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        generated = repo.start_attempt(analysis.id, user_id, "jaw", pose_image.id)
        repo.mark_generated(
            generated,
            storage_reference="generated/jaw-1.png",
            provider="stub",
            provider_model_version=None,
            generation_params={},
        )
        failed = repo.start_attempt(analysis.id, user_id, "nose", pose_image.id)
        repo.mark_failed(failed, failure_reason="x")

        response = client.get(f"/api/v1/reports/{analysis.id}")

        assert response.json()["data"]["before_after_available_features"] == ["jaw", "nose"]


class TestDownloadReport:
    def test_locked_report_returns_403(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_analysis(db_session, user_id, is_unlocked=False)

        response = client.get(f"/api/v1/reports/{analysis.id}/download")

        assert response.status_code == 403

    def test_locked_phase2_report_returns_403(
        self, client: TestClient, db_session: Session
    ) -> None:
        """P2-PAY-006: PDF download stays `403` pre-payment for a Phase 2
        analysis too — the gate is unchanged from Phase 1 and does not
        branch on `capture_model`."""
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose = _seed_phase2_analysis(db_session, user_id, is_unlocked=False)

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

    def test_first_request_returns_202_pending_for_phase2_report(
        self, client: TestClient, db_session: Session
    ) -> None:
        """P2-DASH-003: the download entry point behaves identically
        (generate-on-demand, `202` while pending) for a Phase 2 analysis —
        no branching on `capture_model`."""
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}/download")

        assert response.status_code == 202
        assert response.json()["data"]["status"] == "pending"

    def test_ready_file_is_returned_as_a_pdf_binary_for_phase2_report(
        self, client: TestClient, db_session: Session, tmp_path: Path
    ) -> None:
        """P2-DASH-003: once rendered, a Phase 2 report downloads as a PDF
        through the same unchanged entry point as a legacy report."""
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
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

    def test_missing_photo_file_returns_404(self, client: TestClient, db_session: Session) -> None:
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

    def test_missing_photo_file_returns_404(self, client: TestClient, db_session: Session) -> None:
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


class TestGetReportPhotoPhase2:
    """Regression coverage for a real bug: `get_report_photo`/
    `get_report_feature_photo` only ever checked the legacy
    `uploaded_image_id` field, so every Phase 2 (seven-pose) report's
    photo endpoints 404'd unconditionally — confirmed against a real
    generated analysis, 2026-08-10."""

    def test_header_photo_comes_from_the_front_face_pose(
        self, client: TestClient, db_session: Session, tmp_path: Path
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        image_path = tmp_path / "poses" / "front.jpg"
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(b"fake-front-face-bytes")

        response = client.get(f"/api/v1/reports/{analysis.id}/photo")

        assert response.status_code == 200
        assert response.content == b"fake-front-face-bytes"

    def test_no_valid_front_face_pose_returns_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        pose_image.status = "REJECTED"
        db_session.flush()

        response = client.get(f"/api/v1/reports/{analysis.id}/photo")

        assert response.status_code == 404

    def test_feature_photo_comes_from_the_generated_crop_asset(
        self, client: TestClient, db_session: Session, tmp_path: Path
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        crop = AnalysisDerivedAsset(
            facial_analysis_id=analysis.id,
            feature="eyes",
            source_pose_image_id=pose_image.id,
            asset_type="crop",
            storage_reference="derived/eyes-crop.png",
            status="generated",
        )
        db_session.add(crop)
        db_session.flush()
        crop_path = tmp_path / "derived" / "eyes-crop.png"
        crop_path.parent.mkdir(parents=True, exist_ok=True)
        crop_path.write_bytes(b"fake-crop-bytes")

        response = client.get(f"/api/v1/reports/{analysis.id}/photo/eyes")

        assert response.status_code == 200
        assert response.content == b"fake-crop-bytes"

    def test_annotation_type_asset_is_not_used_as_a_crop(
        self, client: TestClient, db_session: Session, tmp_path: Path
    ) -> None:
        """Only `asset_type == "crop"` satisfies this endpoint's "close-up
        crop" contract — an `annotation` asset for the same feature must
        not be silently substituted."""
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        annotation = AnalysisDerivedAsset(
            facial_analysis_id=analysis.id,
            feature="eyes",
            source_pose_image_id=pose_image.id,
            asset_type="annotation",
            storage_reference="derived/eyes-annotation.png",
            status="generated",
        )
        db_session.add(annotation)
        db_session.flush()

        response = client.get(f"/api/v1/reports/{analysis.id}/photo/eyes")

        assert response.status_code == 404

    def test_no_generated_crop_for_the_feature_returns_404(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}/photo/eyes")

        assert response.status_code == 404


class TestGetBeforeAfter:
    def test_locked_report_returns_available_and_locked_only(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=False)
        BeforeAfterAssetRepository(db_session).start_attempt(
            analysis.id, user_id, "hair", pose_image.id
        )

        response = client.get(f"/api/v1/reports/{analysis.id}/before-after")

        assert response.status_code == 200
        data = response.json()["data"]["before_after"]
        assert data == {"hair": {"available": True, "is_locked": True}}

    def test_no_attempts_returns_empty_map(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)

        response = client.get(f"/api/v1/reports/{analysis.id}/before-after")

        assert response.status_code == 200
        assert response.json()["data"]["before_after"] == {}

    def test_unlocked_failed_attempt_returns_generic_message(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        asset = repo.start_attempt(analysis.id, user_id, "hair", pose_image.id)
        repo.mark_failed(asset, failure_reason="internal detail")

        response = client.get(f"/api/v1/reports/{analysis.id}/before-after")

        entry = response.json()["data"]["before_after"]["hair"]
        assert entry == {
            "status": "failed",
            "failure_message": "This visualization could not be generated.",
        }

    def test_nonexistent_report_returns_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{uuid.uuid4()}/before-after")

        assert response.status_code == 404

    def test_non_owner_gets_404(self, client: TestClient, db_session: Session) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose = _seed_phase2_analysis(db_session, owner_id, is_unlocked=True)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/reports/{analysis.id}/before-after")

        assert response.status_code == 404


class TestRetryBeforeAfter:
    def test_failed_attempt_returns_202_and_starts_a_new_attempt(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        first = repo.start_attempt(analysis.id, user_id, "hair", pose_image.id)
        # Postgres `now()` is transaction-scoped, so an explicit, earlier
        # timestamp makes the "latest attempt" ordering under test
        # unambiguous (see `test_before_after_repository.py`).
        first.requested_at = datetime.now(UTC) - timedelta(minutes=5)
        repo.mark_failed(first, failure_reason="x")

        response = client.post(f"/api/v1/reports/{analysis.id}/before-after/hair/retry")

        assert response.status_code == 202
        assert response.json()["data"]["status"] == "generating"
        latest = repo.get_latest_by_feature(analysis.id, "hair")
        assert latest.id != first.id
        assert latest.status == "generating"

    def test_no_prior_attempt_returns_409(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, _pose = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)

        response = client.post(f"/api/v1/reports/{analysis.id}/before-after/hair/retry")

        assert response.status_code == 409

    def test_generated_attempt_returns_409(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        asset = repo.start_attempt(analysis.id, user_id, "hair", pose_image.id)
        repo.mark_generated(
            asset,
            storage_reference="generated/hair-1.png",
            provider="stub",
            provider_model_version=None,
            generation_params={},
        )

        response = client.post(f"/api/v1/reports/{analysis.id}/before-after/hair/retry")

        assert response.status_code == 409

    def test_generating_attempt_returns_200_noop(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=True)
        repo = BeforeAfterAssetRepository(db_session)
        in_flight = repo.start_attempt(analysis.id, user_id, "hair", pose_image.id)

        response = client.post(f"/api/v1/reports/{analysis.id}/before-after/hair/retry")

        assert response.status_code == 200
        assert repo.get_latest_by_feature(analysis.id, "hair").id == in_flight.id

    def test_does_not_require_unlock(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis, pose_image = _seed_phase2_analysis(db_session, user_id, is_unlocked=False)
        repo = BeforeAfterAssetRepository(db_session)
        failed = repo.start_attempt(analysis.id, user_id, "hair", pose_image.id)
        repo.mark_failed(failed, failure_reason="x")

        response = client.post(f"/api/v1/reports/{analysis.id}/before-after/hair/retry")

        assert response.status_code == 202
        # P2-PAY-002: retry has no write path to `is_unlocked` — generation
        # lifecycle and payment visibility are independent gates.
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False

    def test_nonexistent_report_returns_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.post(f"/api/v1/reports/{uuid.uuid4()}/before-after/hair/retry")

        assert response.status_code == 404


class TestBuildEnrichmentClient:
    """`_build_enrichment_client`: Ollama only when enrichment is opted in
    and the runtime is configured (Gemini removed 2026-07-30)."""

    def test_ollama_client_when_enabled_and_runtime_configured(self) -> None:
        settings = Settings(
            database_url="unused",
            session_secret="unused",
            report_enrichment_enabled=True,
            llm_runtime_url="http://localhost:11434",
            # Explicit so this test is deterministic regardless of a
            # developer's local `.env` hosted-API toggle.
            llm_use_hosted_api=False,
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
            llm_use_hosted_api=False,
        )

        client = _build_enrichment_client(settings)

        assert client is None

    def test_hosted_client_when_toggled_on_and_key_configured(self) -> None:
        settings = Settings(
            database_url="unused",
            session_secret="unused",
            report_enrichment_enabled=True,
            llm_use_hosted_api=True,
            llm_hosted_api_key="sk-test",
        )

        client = _build_enrichment_client(settings)

        assert isinstance(client, HostedLLMClient)

    def test_none_when_hosted_api_toggled_on_but_key_missing(self) -> None:
        settings = Settings(
            database_url="unused",
            session_secret="unused",
            report_enrichment_enabled=True,
            llm_use_hosted_api=True,
            llm_hosted_api_key=None,
            # Ollama runtime configured too, but should NOT be used as a
            # silent fallback once the hosted-API toggle is on.
            llm_runtime_url="http://localhost:11434",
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

        def _capture(
            report_file_id: uuid.UUID, analysis_id: uuid.UUID, _settings: Settings
        ) -> None:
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
