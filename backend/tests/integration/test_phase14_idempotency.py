"""P2-ERR-007 (Phase 14 exit gate): cross-stage idempotency regression suite.

Consolidated verification that no retryable Phase 2 operation produces:

1. Duplicate analysis records (Start Analysis double-submit / pipeline re-entry).
2. Duplicate generated assets (Before/After retry).
3. Duplicate payment unlocks (webhook duplicate delivery).
4. Inconsistent scoring versions (scoring stage re-entry) — plus PDF
   regeneration, `PHASE2_ARCHITECTURE.md` §22's "report_files" model.

Each guarantee already has dedicated coverage elsewhere (P2-API-007,
P2-BA-010, the webhook duplicate-delivery tests, `AnalysisAlreadyScoredError`);
this file is the one place all of them are exercised together, per
P2-ERR-007's own Testing Notes ("This is the Phase 14 exit gate").
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.storage.base import StorageBackend
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.repository import CURRENT_SCHEMA_VERSION, FacialAnalysisRepository
from app.modules.analysis.service import AnalysisService
from app.modules.capture.freeze import freeze_capture_set_and_create_analysis
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.webhook_handler import WebhookHandler
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report.repository import ReportFileRepository
from app.modules.report.service import BeforeAfterRetryState, ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

_POSE_TYPES = (
    "FRONT_FACE",
    "LEFT_PROFILE",
    "RIGHT_PROFILE",
    "LEFT_45",
    "RIGHT_45",
    "SMILE",
    "TOP_OF_HEAD",
)


class _UnusedLLMClient:
    def generate(self, prompt_text: str) -> str:
        raise NotImplementedError


class InMemoryStorage(StorageBackend):
    def __init__(self, contents: dict[str, bytes] | None = None) -> None:
        self._contents = dict(contents or {})

    def save(self, key: str, data: bytes) -> str:
        self._contents[key] = data
        return key

    def read(self, storage_reference: str) -> bytes:
        return self._contents[storage_reference]

    def get_url(self, storage_reference: str) -> str:
        return f"https://example.test/{storage_reference}"

    def delete(self, storage_reference: str) -> None:
        self._contents.pop(storage_reference, None)

    def exists(self, storage_reference: str) -> bool:
        return storage_reference in self._contents


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


def _make_ready_capture_set(db_session: Session, user: User) -> PoseCaptureSet:
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()
    image_repo = PoseImageRepository(db_session)
    for pose_type in _POSE_TYPES:
        slot = image_repo.create_slot(
            capture_set.id,
            pose_type,
            storage_reference=f"poses/{pose_type}.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALID"
    db_session.flush()
    return capture_set


def _make_completed_questionnaire(db_session: Session, user: User) -> QuestionnaireResponse:
    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    db_session.add(response)
    db_session.flush()
    return response


def _make_analysis_service(db_session: Session, storage: StorageBackend) -> AnalysisService:
    return AnalysisService(
        analysis_repository=FacialAnalysisRepository(db_session),
        questionnaire_repository=QuestionnaireRepository(db_session),
        image_repository=UploadedImageRepository(db_session),
        storage=storage,
        llm_client=_UnusedLLMClient(),
        db=db_session,
        capture_set_repository=PoseCaptureSetRepository(db_session),
        pose_image_repository=PoseImageRepository(db_session),
        settings=Settings(cv_single_pose_exception_policy="graceful_degrade"),
    )


class TestStartAnalysisNeverDuplicatesAnalysisRecords:
    """P2-API-007 double-submit -> exactly one `facial_analyses` row."""

    def test_repeated_start_analysis_calls_produce_one_row(self, db_session: Session) -> None:
        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        capture_set = _make_ready_capture_set(db_session, user)
        service = _make_analysis_service(db_session, InMemoryStorage())

        first, first_created = service.create_phase2_analysis(
            user.id, questionnaire.id, capture_set.id
        )
        second, second_created = service.create_phase2_analysis(
            user.id, questionnaire.id, capture_set.id
        )
        third, third_created = service.create_phase2_analysis(
            user.id, questionnaire.id, capture_set.id
        )

        assert first_created is True
        assert second_created is False
        assert third_created is False
        assert first.id == second.id == third.id
        rows = (
            db_session.query(FacialAnalysis)
            .filter(FacialAnalysis.pose_capture_set_id == capture_set.id)
            .all()
        )
        assert len(rows) == 1


class TestPipelineReentryNeverProducesInconsistentScoringVersions:
    """Re-invoking `run_pipeline` on a non-`pending` row is a no-op — the
    `AnalysisAlreadyScoredError` guard is never even reached because the
    top-level status check (`run_pipeline`) already stops CV/scoring from
    running twice, so no retry can ever mix two `scoring_version`s."""

    def test_second_run_pipeline_call_changes_nothing(self, db_session: Session) -> None:
        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        capture_set = _make_ready_capture_set(db_session, user)
        storage_contents = {
            f"poses/{pose_type}.jpg": make_synthetic_face_bytes() for pose_type in _POSE_TYPES
        }
        service = _make_analysis_service(db_session, InMemoryStorage(storage_contents))
        analysis, _created = service.create_phase2_analysis(
            user.id, questionnaire.id, capture_set.id
        )

        service.run_pipeline(analysis.id)
        db_session.refresh(analysis)
        first_measurement_version = analysis.measurement_version
        first_fusion_version = analysis.fusion_version
        first_scoring_version = analysis.scoring_version
        first_feature_scores = analysis.feature_scores
        assert analysis.status == "completed"
        assert first_scoring_version is not None

        # Simulates a Stripe webhook retry (or any duplicate trigger)
        # re-invoking the orchestrator for the same analysis id.
        service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "completed"
        assert analysis.measurement_version == first_measurement_version
        assert analysis.fusion_version == first_fusion_version
        assert analysis.scoring_version == first_scoring_version
        assert analysis.feature_scores == first_feature_scores

    def test_third_run_pipeline_call_also_changes_nothing(self, db_session: Session) -> None:
        """Not just "twice is safe" — any number of re-entries stay a no-op."""
        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        capture_set = _make_ready_capture_set(db_session, user)
        storage_contents = {
            f"poses/{pose_type}.jpg": make_synthetic_face_bytes() for pose_type in _POSE_TYPES
        }
        service = _make_analysis_service(db_session, InMemoryStorage(storage_contents))
        analysis, _created = service.create_phase2_analysis(
            user.id, questionnaire.id, capture_set.id
        )

        for _ in range(3):
            service.run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "completed"
        assert analysis.scoring_version is not None
        rows = db_session.query(FacialAnalysis).filter(FacialAnalysis.id == analysis.id).all()
        assert len(rows) == 1


class TestBeforeAfterRetryNeverDuplicatesGeneratedAssets:
    """P2-BA-010: a second retry against an in-flight attempt returns the
    existing row rather than starting a competing one."""

    def _make_phase2_report_service(
        self, db_session: Session, backend: InMemoryStorage
    ) -> ReportService:
        return ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=ReportFileRepository(db_session),
            storage=ReportStorage(backend),
            image_repository=UploadedImageRepository(db_session),
            image_storage=backend,
            questionnaire_repository=QuestionnaireRepository(db_session),
            before_after_repository=BeforeAfterAssetRepository(db_session),
        )

    def _make_unlocked_phase2_analysis(self, db_session: Session):
        user = _make_user(db_session)
        response = _make_completed_questionnaire(db_session, user)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        image_repo = PoseImageRepository(db_session)
        pose_image = image_repo.create_slot(
            capture_set.id,
            "FRONT_FACE",
            storage_reference="poses/front.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        pose_image.status = "VALID"
        analysis = FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=response.id,
            pose_capture_set_id=capture_set.id,
            schema_version="phase2-v1",
            status="completed",
            analysis_content={"hair": {"recommendations": ["Try a shorter, textured cut."]}},
            is_unlocked=True,
            unlocked_at=datetime.now(UTC),
        )
        db_session.add(analysis)
        db_session.flush()
        return analysis, pose_image

    def test_repeated_retry_against_an_in_flight_attempt_reuses_the_same_row(
        self, db_session: Session
    ) -> None:
        analysis, pose_image = self._make_unlocked_phase2_analysis(db_session)
        before_after_repository = BeforeAfterAssetRepository(db_session)
        # First attempt already failed once (the only way into a
        # retryable state, `report/service.py::request_before_after_retry`).
        first_attempt = before_after_repository.start_attempt(
            analysis.id, analysis.user_id, "hair", pose_image.id
        )
        before_after_repository.mark_failed(first_attempt, failure_reason="simulated")
        # `get_latest_by_feature` orders by `requested_at DESC` with no
        # secondary tiebreaker — back-date this failed attempt so the
        # retry-created row below is unambiguously "latest", rather than
        # this test flaking on same-millisecond timestamps.
        first_attempt.requested_at = datetime.now(UTC) - timedelta(seconds=5)
        db_session.flush()

        service = self._make_phase2_report_service(db_session, InMemoryStorage())

        first_retry: BeforeAfterRetryState = service.request_before_after_retry(
            analysis.user_id, analysis.id, "hair"
        )
        second_retry: BeforeAfterRetryState = service.request_before_after_retry(
            analysis.user_id, analysis.id, "hair"
        )

        assert first_retry.just_created is True
        assert second_retry.just_created is False
        assert second_retry.asset_id == first_retry.asset_id
        generating_rows = [
            asset
            for asset in db_session.query(type(first_attempt))
            .filter_by(facial_analysis_id=analysis.id, feature="hair")
            .all()
            if asset.status == "generating"
        ]
        assert len(generating_rows) == 1


class TestPdfRegenerationNeverDuplicatesGeneratedReportFiles:
    """`report_files`' existing "latest successful artifact" model
    (`PHASE2_ARCHITECTURE.md` §22): repeated download requests against an
    already-`generated` report never trigger a second render."""

    def test_repeated_get_download_after_success_returns_the_same_generated_row(
        self, db_session: Session
    ) -> None:
        user = _make_user(db_session)
        response = _make_completed_questionnaire(db_session, user)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        analysis = FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=response.id,
            pose_capture_set_id=capture_set.id,
            schema_version="phase2-v1",
            status="completed",
            analysis_content={"hair": {"summary": "x"}},
            is_unlocked=True,
            unlocked_at=datetime.now(UTC),
        )
        db_session.add(analysis)
        db_session.flush()

        report_file_repository = ReportFileRepository(db_session)
        generated = report_file_repository.create_pending(analysis.id, "1.0")
        report_file_repository.mark_generated(generated, "reports/x.pdf", 100)

        service = ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=report_file_repository,
            storage=ReportStorage(InMemoryStorage()),
            image_repository=UploadedImageRepository(db_session),
            image_storage=InMemoryStorage(),
            questionnaire_repository=QuestionnaireRepository(db_session),
        )

        first = service.get_download(user.id, analysis.id)
        second = service.get_download(user.id, analysis.id)

        assert first.status == second.status == "ready"
        assert first.report_file.id == second.report_file.id == generated.id
        generated_rows = (
            db_session.query(type(generated))
            .filter_by(facial_analysis_id=analysis.id, status="generated")
            .all()
        )
        assert len(generated_rows) == 1

    def test_repeated_pending_download_reuses_the_same_row_before_render_completes(
        self, db_session: Session
    ) -> None:
        user = _make_user(db_session)
        response = _make_completed_questionnaire(db_session, user)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        analysis = FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=response.id,
            pose_capture_set_id=capture_set.id,
            schema_version="phase2-v1",
            status="completed",
            analysis_content={"hair": {"summary": "x"}},
            is_unlocked=True,
            unlocked_at=datetime.now(UTC),
        )
        db_session.add(analysis)
        db_session.flush()

        service = ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=ReportFileRepository(db_session),
            storage=ReportStorage(InMemoryStorage()),
            image_repository=UploadedImageRepository(db_session),
            image_storage=InMemoryStorage(),
            questionnaire_repository=QuestionnaireRepository(db_session),
        )

        first = service.get_download(user.id, analysis.id)
        second = service.get_download(user.id, analysis.id)

        assert first.report_file.id == second.report_file.id
        assert first.just_created is True
        assert second.just_created is False


class TestWebhookDuplicateDeliveryNeverDuplicatesPaymentUnlocks:
    """Extends P2-ERR-005's duplicate-delivery test with an explicit
    row-count assertion: at most one `succeeded` payment ever exists for
    a given analysis, matching `ix_payments_one_succeeded_per_analysis`
    (`DATABASE.md` §5.5)."""

    def test_duplicate_success_delivery_leaves_exactly_one_succeeded_payment(
        self, db_session: Session
    ) -> None:
        from dataclasses import dataclass

        user = _make_user(db_session)
        questionnaire = _make_completed_questionnaire(db_session, user)
        capture_set = _make_ready_capture_set(db_session, user)
        analysis = freeze_capture_set_and_create_analysis(
            db_session,
            pose_capture_set_id=capture_set.id,
            user_id=user.id,
            questionnaire_response_id=questionnaire.id,
            schema_version=CURRENT_SCHEMA_VERSION,
        )
        assert analysis is not None
        payment_repository = PaymentRepository(db_session)
        payment_repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis.id,
            provider="stripe",
            provider_checkout_session_id="cs_exit_gate",
            amount_cents=1999,
            currency="USD",
        )
        db_session.flush()

        class _FakeStripeObject:
            def __init__(self, **fields: object) -> None:
                self.__dict__.update(fields)

        @dataclass(frozen=True)
        class _FakeParsedEvent:
            id: str
            type: str
            data: object

        class _AlwaysSuccessStripeClient:
            def verify_and_parse_webhook_event(
                self, payload: bytes, signature_header: str
            ) -> _FakeParsedEvent:
                session_object = _FakeStripeObject(id="cs_exit_gate", payment_intent="pi_exit_gate")
                return _FakeParsedEvent(
                    id="evt_exit_gate",
                    type="checkout.session.completed",
                    data=_FakeStripeObject(object=session_object),
                )

        handler = WebhookHandler(
            db=db_session,
            stripe_client=_AlwaysSuccessStripeClient(),  # type: ignore[arg-type]
            payment_repository=payment_repository,
            analysis_repository=FacialAnalysisRepository(db_session),
        )

        for _ in range(3):
            handler.handle(b"{}", "sig")

        db_session.refresh(analysis)
        assert analysis.is_unlocked is True

        from app.db.models.payment import Payment

        succeeded_rows = (
            db_session.query(Payment)
            .filter(Payment.facial_analysis_id == analysis.id, Payment.status == "succeeded")
            .all()
        )
        assert len(succeeded_rows) == 1
