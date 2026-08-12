"""Unit/integration tests for `ReportService` (TASK-10.4)."""

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.report_features import REPORT_FEATURES
from app.core.storage.base import StorageError
from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.analysis_derived_asset import AnalysisDerivedAsset
from app.db.models.before_after_asset import BeforeAfterAsset
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.feature_scores import build_feature_score, write_feature_scores
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.capture.repository import PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report import service as report_service_module
from app.modules.report.pdf_generator import ReportGenerationError
from app.modules.report.repository import ReportFileRepository
from app.modules.report.service import ReportFileMissingError, ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes


class _StubEnrichmentClient:
    """Satisfies `SupportsGenerate` structurally; never actually called in
    these tests since `enrich_analysis_content` itself is monkeypatched."""

    def generate(self, prompt_text: str) -> str:
        raise NotImplementedError


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


def _make_analysis(db_session: Session, user: User, *, is_unlocked: bool = False) -> FacialAnalysis:
    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/abc.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add_all([response, image])
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user.id,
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


@pytest.fixture()
def service(db_session: Session, tmp_path: Path) -> ReportService:
    # A single backend, rooted at the same tmp_path, serves both roles —
    # the `reports/` and `images/` key prefixes (`storage.py`/`upload/storage.py`)
    # already keep the two namespaces apart, matching production where
    # they're just two different buckets behind the same abstraction.
    backend = LocalFilesystemStorage(tmp_path)
    return ReportService(
        analysis_repository=FacialAnalysisRepository(db_session),
        report_file_repository=ReportFileRepository(db_session),
        storage=ReportStorage(backend),
        image_repository=UploadedImageRepository(db_session),
        image_storage=backend,
        questionnaire_repository=QuestionnaireRepository(db_session),
    )


class TestListReports:
    def test_returns_only_the_caller_own_reports(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        other = _make_user(db_session)
        mine = _make_analysis(db_session, owner)
        _make_analysis(db_session, other)

        items, total = service.list_reports(owner.id, page=1, page_size=20)

        assert total == 1
        assert [item.id for item in items] == [mine.id]

    def test_orders_most_recent_first(self, db_session: Session, service: ReportService) -> None:
        # Postgres `now()` (facial_analyses' server default) returns the
        # *transaction* start time, so two rows inserted in the same
        # transaction get an identical `created_at` — an explicit, earlier
        # timestamp on `first` makes the DESC ordering under test unambiguous.
        owner = _make_user(db_session)
        first = _make_analysis(db_session, owner)
        first.created_at = datetime.now(UTC) - timedelta(minutes=5)
        db_session.flush()
        second = _make_analysis(db_session, owner)

        items, _total = service.list_reports(owner.id, page=1, page_size=20)

        assert [item.id for item in items] == [second.id, first.id]


class TestGetReportDetail:
    def test_owner_can_fetch_own_analysis(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner)

        result = service.get_report_detail(owner.id, analysis.id)

        assert result.id == analysis.id

    def test_nonexistent_analysis_raises_not_found(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)

        with pytest.raises(NotFoundError):
            service.get_report_detail(owner.id, uuid.uuid4())

    def test_non_owner_raises_the_same_not_found_error(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        other = _make_user(db_session)
        analysis = _make_analysis(db_session, owner)

        with pytest.raises(NotFoundError):
            service.get_report_detail(other.id, analysis.id)


class TestGetDownload:
    def test_locked_analysis_raises_forbidden(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=False)

        with pytest.raises(ForbiddenError):
            service.get_download(owner.id, analysis.id)

    def test_nonexistent_analysis_raises_not_found(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)

        with pytest.raises(NotFoundError):
            service.get_download(owner.id, uuid.uuid4())

    def test_non_owner_raises_the_same_not_found_error(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        other = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)

        with pytest.raises(NotFoundError):
            service.get_download(other.id, analysis.id)

    def test_first_call_creates_a_pending_row(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)

        state = service.get_download(owner.id, analysis.id)

        assert state.status == "pending"
        assert state.just_created is True
        assert state.report_file.status == "pending"

    def test_second_call_reuses_the_same_pending_row(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)

        first = service.get_download(owner.id, analysis.id)
        second = service.get_download(owner.id, analysis.id)

        assert second.status == "pending"
        assert second.just_created is False
        assert second.report_file.id == first.report_file.id

    def test_returns_ready_once_generated(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        report_file_repository = ReportFileRepository(db_session)
        report_file = report_file_repository.create_pending(analysis.id, "1.0")
        report_file_repository.mark_generated(report_file, "reports/x.pdf", 100)

        state = service.get_download(owner.id, analysis.id)

        assert state.status == "ready"
        assert state.report_file.id == report_file.id


class TestRenderAndStore:
    def test_success_marks_generated_and_saves_bytes(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        state = service.get_download(owner.id, analysis.id)

        service.render_and_store(state.report_file.id, analysis.id)

        refreshed = ReportFileRepository(db_session).get_latest_generated(analysis.id)
        assert refreshed is not None
        assert refreshed.storage_reference is not None
        assert service.read_pdf_bytes(refreshed).startswith(b"%PDF")

    def test_missing_original_photo_still_generates_a_pdf(
        self, db_session: Session, service: ReportService
    ) -> None:
        """`_make_analysis`'s `storage_reference` doesn't point at a real
        file — this is the everyday "no photo readable" degradation path,
        not a special case: it must still produce a valid PDF, just
        without feature-area images (image_crops.py's contract)."""
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        state = service.get_download(owner.id, analysis.id)

        service.render_and_store(state.report_file.id, analysis.id)

        refreshed = ReportFileRepository(db_session).get_latest_generated(analysis.id)
        assert refreshed is not None
        assert service.read_pdf_bytes(refreshed).startswith(b"%PDF")

    def test_real_photo_produces_a_larger_pdf_with_embedded_crops(
        self, db_session: Session, service: ReportService, tmp_path: Path
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        # Overwrite the fixture's placeholder image with a real, detectable
        # synthetic face at the exact storage_reference the analysis points to.
        image_path = tmp_path / "images" / "abc.jpg"
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(make_synthetic_face_bytes())
        state_without_photo = service.get_download(owner.id, analysis.id)

        service.render_and_store(state_without_photo.report_file.id, analysis.id)

        refreshed = ReportFileRepository(db_session).get_latest_generated(analysis.id)
        assert refreshed is not None
        pdf_bytes = service.read_pdf_bytes(refreshed)
        assert pdf_bytes.startswith(b"%PDF")
        # 11 embedded PNG crops make this meaningfully larger than a
        # text-only report (the no-photo case above is well under 20KB).
        assert len(pdf_bytes) > 40_000

    def test_rendering_failure_marks_failed_without_touching_analysis(
        self, db_session: Session, service: ReportService, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        state = service.get_download(owner.id, analysis.id)

        def _boom(**_kwargs: object) -> bytes:
            raise ReportGenerationError("simulated rendering failure")

        monkeypatch.setattr(report_service_module, "generate_report_pdf", _boom)

        service.render_and_store(state.report_file.id, analysis.id)

        db_session.refresh(state.report_file)
        db_session.refresh(analysis)
        assert state.report_file.status == "failed"
        assert analysis.status == "completed"
        assert analysis.analysis_content == {"hair": {"summary": "Testing summary."}}


class TestEnrichmentWiring:
    """`ReportService`'s use of `enrichment.py` — opt-in via enrichment
    client; on success, richer fields are persisted so the on-screen
    report matches the detailed PDF (client-directed 2026-08-03)."""

    def test_no_client_means_enrichment_is_never_attempted(
        self, db_session: Session, service: ReportService, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        state = service.get_download(owner.id, analysis.id)

        def _fail_if_called(*_args: object, **_kwargs: object) -> None:
            raise AssertionError("enrich_analysis_content should not be called without a client")

        monkeypatch.setattr(report_service_module, "enrich_analysis_content", _fail_if_called)

        service.render_and_store(state.report_file.id, analysis.id)

        refreshed = ReportFileRepository(db_session).get_latest_generated(analysis.id)
        assert refreshed is not None

    def test_enriched_content_is_used_in_the_pdf_when_available(
        self, db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        backend = LocalFilesystemStorage(tmp_path)
        service_with_enrichment = ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=ReportFileRepository(db_session),
            storage=ReportStorage(backend),
            image_repository=UploadedImageRepository(db_session),
            image_storage=backend,
            questionnaire_repository=QuestionnaireRepository(db_session),
            enrichment_client=_StubEnrichmentClient(),  # call itself is mocked below
        )
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        state = service_with_enrichment.get_download(owner.id, analysis.id)

        distinctive_text = "a wholly distinctive enriched observation string"
        enriched_payload = {
            key: {
                "summary": f"{key} summary",
                "observations": distinctive_text if key == "hair" else f"{key} observations",
                "strengths": f"{key} strength",
                "recommendations": [f"{key} tip"],
            }
            for key in (
                "hair",
                "brows",
                "eyes",
                "nose",
                "cheeks",
                "jaw",
                "lips",
                "chin",
                "skin",
                "neck",
                "ears",
            )
        }

        def _fake_enrich(**_kwargs: object) -> dict[str, Any]:
            return enriched_payload

        monkeypatch.setattr(report_service_module, "enrich_analysis_content", _fake_enrich)

        service_with_enrichment.render_and_store(state.report_file.id, analysis.id)

        refreshed = ReportFileRepository(db_session).get_latest_generated(analysis.id)
        assert refreshed is not None
        pdf_bytes = service_with_enrichment.read_pdf_bytes(refreshed)
        assert pdf_bytes.startswith(b"%PDF")
        # Enrichment is persisted so the on-screen report matches the PDF.
        db_session.refresh(analysis)
        assert analysis.analysis_content == enriched_payload
        assert analysis.analysis_content["hair"]["observations"] == distinctive_text

    def test_enrichment_failure_falls_back_to_original_content(
        self, db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        backend = LocalFilesystemStorage(tmp_path)
        service_with_enrichment = ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=ReportFileRepository(db_session),
            storage=ReportStorage(backend),
            image_repository=UploadedImageRepository(db_session),
            image_storage=backend,
            questionnaire_repository=QuestionnaireRepository(db_session),
            enrichment_client=_StubEnrichmentClient(),
        )
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        state = service_with_enrichment.get_download(owner.id, analysis.id)

        def _fake_enrich_returns_none(**_kwargs: object) -> None:
            return None

        monkeypatch.setattr(
            report_service_module, "enrich_analysis_content", _fake_enrich_returns_none
        )

        service_with_enrichment.render_and_store(state.report_file.id, analysis.id)

        refreshed = ReportFileRepository(db_session).get_latest_generated(analysis.id)
        assert refreshed is not None
        assert service_with_enrichment.read_pdf_bytes(refreshed).startswith(b"%PDF")
        db_session.refresh(analysis)
        assert analysis.analysis_content == {"hair": {"summary": "Testing summary."}}


class TestReadPdfBytes:
    def test_missing_storage_reference_raises_runtime_error(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        report_file = ReportFileRepository(db_session).create_pending(analysis.id, "1.0")
        report_file.status = "generated"  # storage_reference deliberately left unset

        with pytest.raises(RuntimeError):
            service.read_pdf_bytes(report_file)

    def test_unreadable_storage_marks_failed_and_raises_report_file_missing(
        self, db_session: Session, service: ReportService, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)
        state = service.get_download(owner.id, analysis.id)
        service.render_and_store(state.report_file.id, analysis.id)
        generated = ReportFileRepository(db_session).get_latest_generated(analysis.id)
        assert generated is not None

        def _boom(_storage_reference: str) -> bytes:
            raise StorageError("simulated: file deleted out-of-band")

        monkeypatch.setattr(service._storage, "read", _boom)

        with pytest.raises(ReportFileMissingError):
            service.read_pdf_bytes(generated)

        db_session.refresh(generated)
        assert generated.status == "failed"


def _full_feature_scores() -> dict[str, Any]:
    return write_feature_scores(
        {
            feature: build_feature_score(
                scoring_status="scorable_with_score",
                score=70.0,
                confidence="Medium",
                signals=["symmetry"],
                measurements_used=["measurement-1"],
                poses_used=["FRONT_FACE"],
                explanation_inputs={},
            )
            for feature in REPORT_FEATURES
        }
    )


def _make_phase2_analysis(
    db_session: Session, user: User, backend: LocalFilesystemStorage, *, is_unlocked: bool = True
) -> tuple[FacialAnalysis, PoseImage]:
    """A Phase 2 (seven-pose) analysis with one `VALID` pose image, scoring
    populated, and real bytes written to `backend` for that pose — the
    minimal fixture P2-PDF-002/004/005's data-gathering methods need.
    """
    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    capture_set = PoseCaptureSet(user_id=user.id)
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
    backend.save(pose_image.storage_reference, make_synthetic_face_bytes())

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="phase2-v1",
        status="completed",
        analysis_content={key: {"summary": f"{key} summary."} for key in REPORT_FEATURES},
        feature_scores=_full_feature_scores(),
        overall_score=75.0,
        overall_confidence="High",
        scoring_version="phase2-v1",
    )
    if is_unlocked:
        analysis.is_unlocked = True
        analysis.unlocked_at = datetime.now(UTC)
    db_session.add(analysis)
    db_session.flush()
    return analysis, pose_image


@pytest.fixture()
def phase2_service(db_session: Session, tmp_path: Path) -> tuple[ReportService, LocalFilesystemStorage]:
    backend = LocalFilesystemStorage(tmp_path)
    service = ReportService(
        analysis_repository=FacialAnalysisRepository(db_session),
        report_file_repository=ReportFileRepository(db_session),
        storage=ReportStorage(backend),
        image_repository=UploadedImageRepository(db_session),
        image_storage=backend,
        questionnaire_repository=QuestionnaireRepository(db_session),
        derived_asset_repository=AnalysisDerivedAssetRepository(db_session),
        pose_image_repository=PoseImageRepository(db_session),
        before_after_repository=BeforeAfterAssetRepository(db_session),
    )
    return service, backend


class TestPhase2PdfDataGathering:
    """Phase 13 (P2-PDF-001..008, `PHASE2_TASKS.md` §19): the data-gathering
    methods `render_and_store` uses to feed `generate_report_pdf` its
    Phase 2 content."""

    def test_scoring_block_matches_the_analysis_columns(
        self, db_session: Session, phase2_service: tuple[ReportService, LocalFilesystemStorage]
    ) -> None:
        service, _backend = phase2_service
        owner = _make_user(db_session)
        analysis, _pose_image = _make_phase2_analysis(db_session, owner, phase2_service[1])

        scoring = service._build_scoring_for_pdf(analysis)

        assert scoring is not None
        assert scoring["overall_score"] == 75.0
        assert scoring["overall_confidence"] == "High"
        assert scoring["feature_scores"]["hair"]["score"] == 70.0
        # `to_public_view` strips internal traceability fields (§9.2 of
        # `feature_scores.py`) — never leaked into the PDF-facing shape.
        assert "signals" not in scoring["feature_scores"]["hair"]

    def test_legacy_analysis_has_no_scoring_block(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)

        assert service._build_scoring_for_pdf(analysis) is None

    def test_pose_images_reads_only_valid_slots(
        self, db_session: Session, phase2_service: tuple[ReportService, LocalFilesystemStorage]
    ) -> None:
        service, backend = phase2_service
        owner = _make_user(db_session)
        analysis, pose_image = _make_phase2_analysis(db_session, owner, backend)
        # A second, not-yet-validated slot must never appear in the gallery.
        rejected = PoseImage(
            pose_capture_set_id=analysis.pose_capture_set_id,
            pose_type="SMILE",
            capture_source="upload",
            status="REJECTED",
        )
        db_session.add(rejected)
        db_session.flush()

        pose_images = service._build_pose_images_for_pdf(analysis)

        assert set(pose_images.keys()) == {"FRONT_FACE"}
        assert pose_images["FRONT_FACE"].startswith(b"\xff\xd8")  # JPEG magic bytes

    def test_legacy_analysis_has_no_pose_images(
        self, db_session: Session, service: ReportService
    ) -> None:
        owner = _make_user(db_session)
        analysis = _make_analysis(db_session, owner, is_unlocked=True)

        assert service._build_pose_images_for_pdf(analysis) == {}

    def test_derived_evidence_grouped_by_feature_with_source_pose_label(
        self, db_session: Session, phase2_service: tuple[ReportService, LocalFilesystemStorage]
    ) -> None:
        service, backend = phase2_service
        owner = _make_user(db_session)
        analysis, pose_image = _make_phase2_analysis(db_session, owner, backend)
        derived = AnalysisDerivedAsset(
            facial_analysis_id=analysis.id,
            feature="eyes",
            asset_type="crop",
            source_pose_image_id=pose_image.id,
            storage_reference="derived/eyes-crop.png",
            status="generated",
        )
        db_session.add(derived)
        db_session.flush()
        backend.save(derived.storage_reference, make_synthetic_face_bytes())

        result = service._build_derived_evidence_for_pdf(analysis)

        assert list(result.keys()) == ["eyes"]
        assert result["eyes"][0]["asset_type"] == "crop"
        assert result["eyes"][0]["source_pose"] == "FRONT_FACE"
        assert result["eyes"][0]["bytes"].startswith(b"\xff\xd8")

    def test_no_derived_assets_returns_empty_dict(
        self, db_session: Session, phase2_service: tuple[ReportService, LocalFilesystemStorage]
    ) -> None:
        service, backend = phase2_service
        owner = _make_user(db_session)
        analysis, _pose_image = _make_phase2_analysis(db_session, owner, backend)

        assert service._build_derived_evidence_for_pdf(analysis) == {}

    def test_before_after_included_when_unlocked_and_generated(
        self, db_session: Session, phase2_service: tuple[ReportService, LocalFilesystemStorage]
    ) -> None:
        service, backend = phase2_service
        owner = _make_user(db_session)
        analysis, pose_image = _make_phase2_analysis(db_session, owner, backend, is_unlocked=True)
        before_after = BeforeAfterAsset(
            facial_analysis_id=analysis.id,
            user_id=owner.id,
            feature="jaw",
            source_pose_image_id=pose_image.id,
            generated_storage_reference="generated/jaw-1.png",
            status="generated",
            completed_at=datetime.now(UTC),
        )
        db_session.add(before_after)
        db_session.flush()
        backend.save(before_after.generated_storage_reference, make_synthetic_face_bytes())

        result = service._build_before_after_for_pdf(analysis)

        assert list(result.keys()) == ["jaw"]
        assert result["jaw"]["before_bytes"].startswith(b"\xff\xd8")
        assert result["jaw"]["after_bytes"].startswith(b"\xff\xd8")
        assert result["jaw"]["label"] == report_service_module._BEFORE_AFTER_AI_LABEL

    def test_before_after_omitted_when_locked(
        self, db_session: Session, phase2_service: tuple[ReportService, LocalFilesystemStorage]
    ) -> None:
        """P2-PDF-005's core rule: Before/After never appears in a PDF
        generated pre-payment, even if a `generated` attempt already
        exists — gated on `analysis.is_unlocked`, not just on attempt status."""
        service, backend = phase2_service
        owner = _make_user(db_session)
        analysis, pose_image = _make_phase2_analysis(db_session, owner, backend, is_unlocked=False)
        before_after = BeforeAfterAsset(
            facial_analysis_id=analysis.id,
            user_id=owner.id,
            feature="jaw",
            source_pose_image_id=pose_image.id,
            generated_storage_reference="generated/jaw-1.png",
            status="generated",
            completed_at=datetime.now(UTC),
        )
        db_session.add(before_after)
        db_session.flush()
        backend.save(before_after.generated_storage_reference, make_synthetic_face_bytes())

        assert service._build_before_after_for_pdf(analysis) == {}

    def test_before_after_omits_non_generated_attempts(
        self, db_session: Session, phase2_service: tuple[ReportService, LocalFilesystemStorage]
    ) -> None:
        service, backend = phase2_service
        owner = _make_user(db_session)
        analysis, pose_image = _make_phase2_analysis(db_session, owner, backend, is_unlocked=True)
        pending = BeforeAfterAsset(
            facial_analysis_id=analysis.id,
            user_id=owner.id,
            feature="jaw",
            source_pose_image_id=pose_image.id,
            status="generating",
        )
        db_session.add(pending)
        db_session.flush()

        assert service._build_before_after_for_pdf(analysis) == {}

    def test_render_and_store_embeds_phase2_content_end_to_end(
        self, db_session: Session, phase2_service: tuple[ReportService, LocalFilesystemStorage]
    ) -> None:
        """Integration check for the full Phase 13 wiring: an unlocked
        Phase 2 analysis with pose images, derived evidence, and a
        generated Before/After attempt produces a larger, valid PDF that
        embeds all of it — exercising the exact path `render_and_store`
        (and, in production, `report/router.py`'s background task) uses."""
        service, backend = phase2_service
        owner = _make_user(db_session)
        analysis, pose_image = _make_phase2_analysis(db_session, owner, backend, is_unlocked=True)
        derived = AnalysisDerivedAsset(
            facial_analysis_id=analysis.id,
            feature="eyes",
            asset_type="crop",
            source_pose_image_id=pose_image.id,
            storage_reference="derived/eyes-crop.png",
            status="generated",
        )
        before_after = BeforeAfterAsset(
            facial_analysis_id=analysis.id,
            user_id=owner.id,
            feature="jaw",
            source_pose_image_id=pose_image.id,
            generated_storage_reference="generated/jaw-1.png",
            status="generated",
            completed_at=datetime.now(UTC),
        )
        db_session.add_all([derived, before_after])
        db_session.flush()
        backend.save(derived.storage_reference, make_synthetic_face_bytes())
        backend.save(before_after.generated_storage_reference, make_synthetic_face_bytes())

        state = service.get_download(owner.id, analysis.id)
        service.render_and_store(state.report_file.id, analysis.id)

        refreshed = ReportFileRepository(db_session).get_latest_generated(analysis.id)
        assert refreshed is not None
        pdf_bytes = service.read_pdf_bytes(refreshed)
        assert pdf_bytes.startswith(b"%PDF")

        from pypdf import PdfReader
        import io

        text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf_bytes)).pages)
        assert "Overall Score: 75.0" in text
        assert "Your Photo Evidence" in text
        assert "Additional Evidence" in text
        assert "AI-Generated Visualization" in text
        # The discreet Appendix metadata line (Scoring Version, etc.) was
        # removed from the rendered page — `report_files.template_version`
        # still tracks this in the database, just not on-page.
        assert "Scoring Version" not in text
