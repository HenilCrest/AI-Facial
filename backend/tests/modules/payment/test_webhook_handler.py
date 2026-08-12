"""Unit tests for `WebhookHandler._apply_success`'s missing-analysis path.

Exercises `WebhookHandler` directly (not through the router) so the
"payment references a facial_analysis that can't be found" branch can be
triggered without fighting the `payments.facial_analysis_id` FK — a
duck-typed fake `FacialAnalysisRepository` simply returns `None`.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.webhook_handler import WebhookHandler


class _FakeStripeObject:
    def __init__(self, **fields: object) -> None:
        self.__dict__.update(fields)


@dataclass(frozen=True)
class _FakeParsedEvent:
    id: str
    type: str
    data: object


class _FakeStripeClient:
    """Always verifies successfully and returns a fixed `checkout.session.completed` event."""

    def __init__(self, checkout_session_id: str) -> None:
        self._checkout_session_id = checkout_session_id

    def verify_and_parse_webhook_event(
        self, payload: bytes, signature_header: str
    ) -> _FakeParsedEvent:
        session_object = _FakeStripeObject(id=self._checkout_session_id, payment_intent="pi_x")
        data = _FakeStripeObject(object=session_object)
        return _FakeParsedEvent(id="evt_orphan", type="checkout.session.completed", data=data)


class _FakeAnalysisRepositoryReturningNone:
    """Duck-typed `FacialAnalysisRepository` stand-in whose lookup always misses."""

    def get_by_id(self, analysis_id: uuid.UUID) -> None:
        return None


def _seed_pending_payment(
    db_session: Session, checkout_session_id: str
) -> tuple[uuid.UUID, PaymentRepository]:
    user = User()
    db_session.add(user)
    db_session.flush()
    questionnaire_response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/user/token.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add_all([questionnaire_response, image])
    db_session.flush()
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=questionnaire_response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="completed",
        measurements={"a": 1},
        analysis_content={"eyes": {"summary": "x"}},
        prompt_version="1.0",
    )
    db_session.add(analysis)
    db_session.flush()

    payment_repository = PaymentRepository(db_session)
    payment = payment_repository.create_pending(
        payment_id=uuid.uuid4(),
        # A real row (satisfies the FK) — the handler's analysis lookup is
        # faked to miss regardless, reproducing the "defensive only" branch
        # `webhook_handler.py` itself notes can't happen via a real delete.
        facial_analysis_id=analysis.id,
        provider="stripe",
        provider_checkout_session_id=checkout_session_id,
        amount_cents=1999,
        currency="USD",
    )
    db_session.flush()
    return payment.id, payment_repository


class TestApplySuccessWithMissingAnalysis:
    def test_marks_payment_failed_instead_of_leaving_it_pending_forever(
        self, db_session: Session
    ) -> None:
        payment_id, payment_repository = _seed_pending_payment(db_session, "cs_orphan")
        handler = WebhookHandler(
            db=db_session,
            stripe_client=_FakeStripeClient("cs_orphan"),  # type: ignore[arg-type]
            payment_repository=payment_repository,
            analysis_repository=_FakeAnalysisRepositoryReturningNone(),  # type: ignore[arg-type]
        )

        handler.handle(payload=b"{}", signature_header="sig")

        payment = payment_repository.get_by_id(payment_id)
        assert payment is not None
        assert payment.status == "failed"
