"""P2-ERR-005 (Phase 14): payment/webhook failure handling regression.

`PHASE2_ARCHITECTURE.md` §21: payment/webhook failure handling is
"unchanged from Phase 1" — `webhook_handler.py::_apply_success` and
`unlock.py::unlock_report` operate on `facial_analyses`/`payments`
generically and have no branch on `uploaded_image_id` vs
`pose_capture_set_id`. This file re-runs the same failure-mode assertions
`tests/modules/payment/test_webhook_handler.py` and
`test_payment_failure_paths.py` already establish for a legacy analysis,
against a Phase 2 (seven-pose) analysis instead, to confirm the behavior
is genuinely identical rather than merely "not obviously broken."
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.user import User
from app.modules.analysis.repository import CURRENT_SCHEMA_VERSION, FacialAnalysisRepository
from app.modules.capture.freeze import freeze_capture_set_and_create_analysis
from app.modules.capture.repository import PoseImageRepository
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.webhook_handler import WebhookHandler

_POSE_TYPES = (
    "FRONT_FACE",
    "LEFT_PROFILE",
    "RIGHT_PROFILE",
    "LEFT_45",
    "RIGHT_45",
    "SMILE",
    "TOP_OF_HEAD",
)


def _seed_phase2_analysis(db_session: Session) -> FacialAnalysis:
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
    for pose_type in _POSE_TYPES:
        slot = image_repo.create_slot(
            capture_set.id,
            pose_type,
            storage_reference=f"poses/{capture_set.id}/{pose_type}.jpg",
            mime_type="image/jpeg",
            file_size_bytes=10,
            capture_source="upload",
        )
        slot.status = "VALID"
    db_session.flush()

    analysis = freeze_capture_set_and_create_analysis(
        db_session,
        pose_capture_set_id=capture_set.id,
        user_id=user.id,
        questionnaire_response_id=questionnaire.id,
        schema_version=CURRENT_SCHEMA_VERSION,
    )
    assert analysis is not None
    # Payment is created against a still-`pending` analysis in the real
    # flow (the pipeline is deferred until after Stripe succeeds,
    # `analysis/service.py::run_pipeline`'s docstring) — freezing leaves
    # it `pending` already, matching the legacy fixture's starting state.
    return analysis


def _seed_pending_payment(
    db_session: Session, analysis: FacialAnalysis, checkout_session_id: str
):
    payment = PaymentRepository(db_session).create_pending(
        payment_id=uuid.uuid4(),
        facial_analysis_id=analysis.id,
        provider="stripe",
        provider_checkout_session_id=checkout_session_id,
        amount_cents=1999,
        currency="USD",
    )
    db_session.flush()
    return payment


class _FakeStripeObject:
    def __init__(self, **fields: object) -> None:
        self.__dict__.update(fields)


@dataclass(frozen=True)
class _FakeParsedEvent:
    id: str
    type: str
    data: object


class _EventTypeStripeClient:
    """Duck-typed `StripeClient` returning one fixed, always-verifying event."""

    def __init__(self, event_type: str, checkout_session_id: str) -> None:
        self._event_type = event_type
        self._checkout_session_id = checkout_session_id

    def verify_and_parse_webhook_event(
        self, payload: bytes, signature_header: str
    ) -> _FakeParsedEvent:
        session_object = _FakeStripeObject(id=self._checkout_session_id, payment_intent="pi_phase2")
        return _FakeParsedEvent(
            id="evt_test", type=self._event_type, data=_FakeStripeObject(object=session_object)
        )


def _handler(db_session: Session, event_type: str, checkout_session_id: str) -> WebhookHandler:
    return WebhookHandler(
        db=db_session,
        stripe_client=_EventTypeStripeClient(event_type, checkout_session_id),  # type: ignore[arg-type]
        payment_repository=PaymentRepository(db_session),
        analysis_repository=FacialAnalysisRepository(db_session),
    )


class TestPhase2WebhookSuccessMatchesLegacyBehavior:
    def test_success_event_unlocks_a_phase2_analysis(self, db_session: Session) -> None:
        analysis = _seed_phase2_analysis(db_session)
        _seed_pending_payment(db_session, analysis, "cs_phase2_success")

        result = _handler(db_session, "checkout.session.completed", "cs_phase2_success").handle(
            b"{}", "sig"
        )

        assert result == analysis.id
        db_session.refresh(analysis)
        assert analysis.is_unlocked is True
        assert analysis.unlocked_at is not None
        payment = PaymentRepository(db_session).get_by_checkout_session_id("cs_phase2_success")
        assert payment.status == "succeeded"

    def test_duplicate_success_delivery_does_not_reapply(self, db_session: Session) -> None:
        analysis = _seed_phase2_analysis(db_session)
        _seed_pending_payment(db_session, analysis, "cs_phase2_dup")
        first = _handler(db_session, "checkout.session.completed", "cs_phase2_dup").handle(
            b"{}", "sig"
        )
        assert first == analysis.id
        db_session.refresh(analysis)
        first_unlocked_at = analysis.unlocked_at

        second = _handler(db_session, "checkout.session.completed", "cs_phase2_dup").handle(
            b"{}", "sig"
        )

        assert second is None
        db_session.refresh(analysis)
        assert analysis.is_unlocked is True
        assert analysis.unlocked_at == first_unlocked_at

    def test_failure_event_marks_payment_failed_without_unlocking(
        self, db_session: Session
    ) -> None:
        analysis = _seed_phase2_analysis(db_session)
        _seed_pending_payment(db_session, analysis, "cs_phase2_expired")

        result = _handler(
            db_session, "checkout.session.expired", "cs_phase2_expired"
        ).handle(b"{}", "sig")

        assert result is None
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False
        payment = PaymentRepository(db_session).get_by_checkout_session_id("cs_phase2_expired")
        assert payment.status == "failed"
        # A failed payment leaves the analysis in a re-attemptable state,
        # not stuck — same "pending payment" posture as the legacy path.
        assert analysis.status == "pending"

    def test_unknown_checkout_session_unlocks_nothing(self, db_session: Session) -> None:
        analysis = _seed_phase2_analysis(db_session)

        result = _handler(
            db_session, "checkout.session.completed", "cs_never_created"
        ).handle(b"{}", "sig")

        assert result is None
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False

    def test_unhandled_event_type_is_acknowledged_without_action(
        self, db_session: Session
    ) -> None:
        analysis = _seed_phase2_analysis(db_session)
        _seed_pending_payment(db_session, analysis, "cs_phase2_unhandled")

        result = _handler(
            db_session, "payment_intent.succeeded", "cs_phase2_unhandled"
        ).handle(b"{}", "sig")

        assert result is None
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False
