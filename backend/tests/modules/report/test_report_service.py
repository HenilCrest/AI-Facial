"""Unit/integration tests for `ReportService` (TASK-10.4)."""

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.storage.base import StorageError
from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report import service as report_service_module
from app.modules.report.pdf_generator import ReportGenerationError
from app.modules.report.repository import ReportFileRepository
from app.modules.report.service import ReportFileMissingError, ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes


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
            enrichment_client=object(),  # any non-None client — the call itself is mocked below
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

        def _fake_enrich(**_kwargs: object) -> dict:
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
            enrichment_client=object(),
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
