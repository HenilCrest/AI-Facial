"""Payment failure-path tests closing the last critical-tier gaps (TASK-12.1).

`TESTING_PLAN.md` §19 sets a **100%** coverage target on the payment
module's checkout/webhook/unlock logic. The Phase 9 module tests covered the
success and ownership paths; these cover what was left — the branches that
only run when Stripe itself misbehaves or sends something unexpected:

* checkout against an unconfigured/rejecting Stripe account, and
* webhook events this integration deliberately does not act on.

Both matter for the `CLAUDE.md` §18 invariant that a report is never unlocked
without a `succeeded` payment: an event that is acknowledged-but-ignored must
provably leave `is_unlocked` alone.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import pytest
import stripe
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.service import PaymentService
from app.modules.payment.webhook_handler import WebhookHandler

FRONTEND_BASE_URL = "http://localhost:3001"


def _seed_analysis(db_session: Session) -> FacialAnalysis:
    user = User()
    db_session.add(user)
    db_session.flush()
    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/a.jpg",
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
        status="pending",
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis


class _RaisingStripeClient:
    """Duck-typed `StripeClient` whose session-create always raises `error`."""

    def __init__(self, error: Exception) -> None:
        self._error = error

    def create_checkout_session(self, **kwargs: Any) -> Any:
        raise self._error


class TestCheckoutWhenStripeRejectsTheCall:
    """`payment/service.py` — Stripe SDK errors become actionable `400`s, not opaque `500`s."""

    def _service(self, db_session: Session, error: Exception) -> PaymentService:
        return PaymentService(
            payment_repository=PaymentRepository(db_session),
            analysis_repository=FacialAnalysisRepository(db_session),
            stripe_client=_RaisingStripeClient(error),  # type: ignore[arg-type]
            frontend_base_url=FRONTEND_BASE_URL,
            amount_cents=1999,
            currency="USD",
        )

    def test_unconfigured_stripe_key_surfaces_actionable_guidance(
        self, db_session: Session
    ) -> None:
        analysis = _seed_analysis(db_session)
        service = self._service(db_session, stripe.AuthenticationError("no key"))

        with pytest.raises(BadRequestError, match="STRIPE_SECRET_KEY"):
            service.create_checkout(analysis.user_id, analysis.id)

    def test_a_generic_stripe_error_surfaces_a_retryable_message(
        self, db_session: Session
    ) -> None:
        analysis = _seed_analysis(db_session)
        service = self._service(
            db_session,
            stripe.APIConnectionError("network down"),  # type: ignore[no-untyped-call]
        )

        with pytest.raises(BadRequestError, match="Please try again"):
            service.create_checkout(analysis.user_id, analysis.id)

    def test_no_payment_row_is_left_behind_when_stripe_never_issued_a_session(
        self, db_session: Session
    ) -> None:
        """A failed checkout must not strand a `pending` payment row.

        The row is only written *after* Stripe returns a session id
        (`service.py`), so a caller can retry cleanly — `ARCHITECTURE.md`
        §10's "no partial/inconsistent state should be visible".
        """
        analysis = _seed_analysis(db_session)
        service = self._service(db_session, stripe.AuthenticationError("no key"))

        with pytest.raises(BadRequestError):
            service.create_checkout(analysis.user_id, analysis.id)

        assert PaymentRepository(db_session).has_succeeded_payment(analysis.id) is False
        remaining = (
            db_session.query(FacialAnalysis).filter(FacialAnalysis.id == analysis.id).one()
        )
        assert remaining.is_unlocked is False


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

    def __init__(self, event_type: str, checkout_session_id: str = "cs_test_unknown") -> None:
        self._event_type = event_type
        self._checkout_session_id = checkout_session_id

    def verify_and_parse_webhook_event(
        self, payload: bytes, signature_header: str
    ) -> _FakeParsedEvent:
        session_object = _FakeStripeObject(id=self._checkout_session_id, payment_intent="pi_x")
        return _FakeParsedEvent(
            id="evt_test", type=self._event_type, data=_FakeStripeObject(object=session_object)
        )


class TestWebhookEventsThisIntegrationIgnores:
    """`webhook_handler.py` — unhandled types are acknowledged, never applied.

    Stripe retries any non-2xx delivery (`API_SPEC.md` §8.9 Business Rules),
    so an event this integration has no opinion about must return cleanly
    rather than erroring — while provably changing nothing.
    """

    def _handler(self, db_session: Session, event_type: str) -> WebhookHandler:
        return WebhookHandler(
            db=db_session,
            stripe_client=_EventTypeStripeClient(event_type),  # type: ignore[arg-type]
            payment_repository=PaymentRepository(db_session),
            analysis_repository=FacialAnalysisRepository(db_session),
        )

    @pytest.mark.parametrize(
        "event_type",
        [
            "payment_intent.succeeded",
            "payment_intent.payment_failed",
            "charge.refunded",
            "customer.created",
            "invoice.paid",
        ],
    )
    def test_unhandled_event_types_are_acknowledged_without_scheduling_generation(
        self, db_session: Session, event_type: str
    ) -> None:
        # `None` is the handler's "nothing to schedule" signal — the router
        # uses it to decide whether to queue the CV+LLM pipeline.
        assert self._handler(db_session, event_type).handle(b"{}", "sig") is None

    def test_a_success_event_for_an_unknown_checkout_session_unlocks_nothing(
        self, db_session: Session
    ) -> None:
        """No `payments` row matches, so there is nothing to unlock.

        Guards `CLAUDE.md` §18's invariant against an attacker-forged (but
        somehow signature-valid) event naming a session we never created.
        """
        analysis = _seed_analysis(db_session)

        result = self._handler(db_session, "checkout.session.completed").handle(b"{}", "sig")

        assert result is None
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False
