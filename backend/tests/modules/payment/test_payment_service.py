"""Integration tests for the payment orchestration service (TASK-9.3, TASK-9.6).

The Stripe SDK is faked (`CODING_STANDARDS.md` §15: external calls must be
mocked, never live) — everything else runs against the real database.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.service import PaymentService
from app.modules.payment.stripe_client import CheckoutSession

FRONTEND_BASE_URL = "http://localhost:3001"
AMOUNT_CENTS = 1999
CURRENCY = "USD"


class FakeStripeClient:
    """Duck-typed stand-in for `StripeClient` — records calls, returns a fresh session id each time.

    A real Stripe account never issues the same Checkout Session id twice;
    a fixed id here would spuriously collide with `payments`'s unique
    constraint on `provider_checkout_session_id` across repeated calls.
    """

    def __init__(self, url: str = "https://checkout.stripe.com/test") -> None:
        self._url = url
        self.calls: list[dict[str, Any]] = []

    def create_checkout_session(self, **kwargs: Any) -> CheckoutSession:
        self.calls.append(kwargs)
        return CheckoutSession(id=f"cs_test_{uuid.uuid4()}", url=self._url)


def _make_service(
    db_session: Session, stripe_client: FakeStripeClient | None = None
) -> tuple[PaymentService, FakeStripeClient]:
    client = stripe_client or FakeStripeClient()
    service = PaymentService(
        payment_repository=PaymentRepository(db_session),
        analysis_repository=FacialAnalysisRepository(db_session),
        stripe_client=client,  # type: ignore[arg-type]
        frontend_base_url=FRONTEND_BASE_URL,
        amount_cents=AMOUNT_CENTS,
        currency=CURRENCY,
    )
    return service, client


def _make_analysis(
    db_session: Session, *, status: str = "pending", user: User | None = None
) -> FacialAnalysis:
    owner = user or User()
    if user is None:
        db_session.add(owner)
        db_session.flush()

    questionnaire_response = QuestionnaireResponse(
        user_id=owner.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    image = UploadedImage(
        user_id=owner.id,
        storage_reference="images/user/token.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add_all([questionnaire_response, image])
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=owner.id,
        questionnaire_response_id=questionnaire_response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status=status,
        measurements={"a": 1} if status == "completed" else None,
        analysis_content={"hair": {"summary": "x"}} if status == "completed" else None,
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis


class TestCreateCheckout:
    def test_creates_a_pending_payment_for_a_pending_analysis(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        service, client = _make_service(db_session)

        result = service.create_checkout(analysis.user_id, analysis.id)

        assert result.payment.status == "pending"
        assert result.payment.facial_analysis_id == analysis.id
        assert result.checkout_url == "https://checkout.stripe.com/test"
        assert len(client.calls) == 1
        assert client.calls[0]["amount_cents"] == AMOUNT_CENTS
        assert client.calls[0]["currency"] == CURRENCY

    def test_missing_analysis_raises_not_found(self, db_session: Session) -> None:
        service, _ = _make_service(db_session)

        with pytest.raises(NotFoundError):
            service.create_checkout(uuid.uuid4(), uuid.uuid4())

    def test_analysis_owned_by_someone_else_raises_forbidden(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        other_user = User()
        db_session.add(other_user)
        db_session.flush()
        service, _ = _make_service(db_session)

        with pytest.raises(ForbiddenError):
            service.create_checkout(other_user.id, analysis.id)

    def test_processing_or_failed_analysis_raises_conflict(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session, status="processing")
        service, _ = _make_service(db_session)

        with pytest.raises(ConflictError):
            service.create_checkout(analysis.user_id, analysis.id)

    def test_already_succeeded_payment_raises_conflict(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        service, _ = _make_service(db_session)
        first = service.create_checkout(analysis.user_id, analysis.id)
        first.payment.status = "succeeded"
        first.payment.webhook_confirmed_at = datetime.now(UTC)
        db_session.flush()

        with pytest.raises(ConflictError):
            service.create_checkout(analysis.user_id, analysis.id)

    def test_repeated_calls_create_distinct_payment_rows(self, db_session: Session) -> None:
        """API_SPEC.md §8.8 Business Rules: retries create new rows, never reuse one."""
        analysis = _make_analysis(db_session)
        service, _ = _make_service(db_session)

        first = service.create_checkout(analysis.user_id, analysis.id)
        second = service.create_checkout(analysis.user_id, analysis.id)

        assert first.payment.id != second.payment.id


class TestGetPaymentStatus:
    def test_owner_can_fetch_status(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        service, _ = _make_service(db_session)
        result = service.create_checkout(analysis.user_id, analysis.id)

        fetched = service.get_payment_status(analysis.user_id, result.payment.id)

        assert fetched.id == result.payment.id

    def test_missing_id_raises_not_found(self, db_session: Session) -> None:
        service, _ = _make_service(db_session)

        with pytest.raises(NotFoundError):
            service.get_payment_status(uuid.uuid4(), uuid.uuid4())

    def test_non_owner_raises_forbidden(self, db_session: Session) -> None:
        analysis = _make_analysis(db_session)
        service, _ = _make_service(db_session)
        result = service.create_checkout(analysis.user_id, analysis.id)
        other_user = User()
        db_session.add(other_user)
        db_session.flush()

        with pytest.raises(ForbiddenError):
            service.get_payment_status(other_user.id, result.payment.id)
