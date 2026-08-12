"""End-to-end test for Phase 9 derived evidence (P2-DERIV-005).

Drives `AnalysisService.run_pipeline` for a real Phase 2 analysis end to
end (CV stage -> derived evidence generation -> scoring stage) and then
confirms the generated assets are retrievable through
`ReportService.get_visual_evidence_derived`, exactly the path
`GET /reports/{id}.visual_evidence.derived` uses (P2-DERIV-005's "full
pipeline verified end-to-end" acceptance criterion). A second scenario
covers the zero-derived-evidence case, confirming it degrades to an empty
list rather than blocking anything.
"""

from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.storage.local_storage import LocalFilesystemStorage
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import POSE_TYPES
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.repository import CURRENT_SCHEMA_VERSION, FacialAnalysisRepository
from app.modules.analysis.service import AnalysisService
from app.modules.capture.freeze import freeze_capture_set_and_create_analysis
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report.repository import ReportFileRepository
from app.modules.report.service import ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes


class _UnusedLLMClient:
    def generate(self, prompt_text: str) -> str:
        raise NotImplementedError


def _make_frozen_phase2_analysis(db_session: Session, storage_root: Path):
    user = User()
    db_session.add(user)
    db_session.flush()

    questionnaire = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    db_session.add(questionnaire)
    db_session.flush()

    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()

    image_repo = PoseImageRepository(db_session)
    backend = LocalFilesystemStorage(storage_root)
    for pose_type in POSE_TYPES:
        ref = f"poses/{capture_set.id}/{pose_type}.jpg"
        slot = image_repo.create_slot(
            capture_set.id,
            pose_type,
            storage_reference=ref,
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALID"
        backend.save(ref, make_synthetic_face_bytes())
    db_session.flush()

    analysis = freeze_capture_set_and_create_analysis(
        db_session,
        pose_capture_set_id=capture_set.id,
        user_id=user.id,
        questionnaire_response_id=questionnaire.id,
        schema_version=CURRENT_SCHEMA_VERSION,
    )
    assert analysis is not None
    return analysis, backend


class TestDerivedEvidenceEndToEnd:
    def test_generated_derived_evidence_is_retrievable_via_the_report_service(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        analysis, backend = _make_frozen_phase2_analysis(db_session, tmp_path)
        settings = Settings(cv_single_pose_exception_policy="graceful_degrade")
        service = AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=QuestionnaireRepository(db_session),
            image_repository=UploadedImageRepository(db_session),
            storage=backend,
            llm_client=_UnusedLLMClient(),
            db=db_session,
            capture_set_repository=PoseCaptureSetRepository(db_session),
            pose_image_repository=PoseImageRepository(db_session),
            settings=settings,
        )

        service.run_pipeline(analysis.id)

        derived_repo = AnalysisDerivedAssetRepository(db_session)
        generated_rows = derived_repo.list_generated_by_analysis(analysis.id)
        assert len(generated_rows) > 0, "at least one feature should have generated derived asset"

        # Unlock (bypassing Stripe — payment-gating is a different module's
        # concern) so the report-service read path is exercised the same
        # way `GET /reports/{id}` uses it.
        analysis.is_unlocked = True
        analysis.unlocked_at = datetime.now(UTC)
        db_session.flush()

        report_service = ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=ReportFileRepository(db_session),
            storage=ReportStorage(backend),
            image_repository=UploadedImageRepository(db_session),
            image_storage=backend,
            questionnaire_repository=QuestionnaireRepository(db_session),
            derived_asset_repository=derived_repo,
            pose_image_repository=PoseImageRepository(db_session),
        )

        descriptors = report_service.get_visual_evidence_derived(analysis.user_id, analysis.id)

        assert len(descriptors) == len(generated_rows)
        for descriptor in descriptors:
            assert descriptor["url"]
            assert descriptor["source_pose"] in POSE_TYPES
            assert "storage_reference" not in descriptor

    def test_zero_derived_evidence_never_blocks_report_access(
        self, db_session: Session, tmp_path: Path
    ) -> None:
        """An analysis with no generated derived assets at all (e.g. Phase 9
        never ran, or every generation attempt failed) must still resolve
        to a valid, empty result — never an error (P2-DERIV-005)."""
        analysis, backend = _make_frozen_phase2_analysis(db_session, tmp_path)
        analysis.is_unlocked = True
        analysis.unlocked_at = datetime.now(UTC)
        db_session.flush()

        report_service = ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=ReportFileRepository(db_session),
            storage=ReportStorage(backend),
            image_repository=UploadedImageRepository(db_session),
            image_storage=backend,
            questionnaire_repository=QuestionnaireRepository(db_session),
            derived_asset_repository=AnalysisDerivedAssetRepository(db_session),
            pose_image_repository=PoseImageRepository(db_session),
        )

        assert report_service.get_visual_evidence_derived(analysis.user_id, analysis.id) == []
