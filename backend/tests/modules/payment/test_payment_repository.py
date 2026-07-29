"""Integration tests for the payment repository (TASK-9.1)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.payment.repository import PaymentRepository


def _make_completed_analysis(db_session: Session) -> uuid.UUID:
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
        analysis_content={"hair": {"summary": "x"}},
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis.id


class TestCreatePending:
    def test_creates_a_pending_row(self, db_session: Session) -> None:
        analysis_id = _make_completed_analysis(db_session)
        repository = PaymentRepository(db_session)

        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis_id,
            provider="stripe",
            provider_checkout_session_id="cs_test_1",
            amount_cents=1999,
            currency="USD",
        )

        assert payment.id is not None
        assert payment.status == "pending"
        assert payment.webhook_confirmed_at is None
        assert payment.provider_checkout_session_id == "cs_test_1"

    def test_repeated_calls_create_distinct_rows(self, db_session: Session) -> None:
        """API_SPEC.md §8.8 Business Rules: retries create new rows, never reuse one."""
        analysis_id = _make_completed_analysis(db_session)
        repository = PaymentRepository(db_session)

        first = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis_id,
            provider="stripe",
            provider_checkout_session_id="cs_test_first",
            amount_cents=1999,
            currency="USD",
        )
        second = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis_id,
            provider="stripe",
            provider_checkout_session_id="cs_test_second",
            amount_cents=1999,
            currency="USD",
        )

        assert first.id != second.id


class TestGetById:
    def test_returns_none_for_a_missing_id(self, db_session: Session) -> None:
        repository = PaymentRepository(db_session)
        missing_id = uuid.UUID("00000000-0000-0000-0000-000000000000")

        assert repository.get_by_id(missing_id) is None

    def test_returns_the_row_for_a_known_id(self, db_session: Session) -> None:
        analysis_id = _make_completed_analysis(db_session)
        repository = PaymentRepository(db_session)
        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis_id,
            provider="stripe",
            provider_checkout_session_id="cs_test_get",
            amount_cents=1999,
            currency="USD",
        )

        assert repository.get_by_id(payment.id) is payment


class TestGetByCheckoutSessionId:
    def test_returns_none_for_an_unknown_session_id(self, db_session: Session) -> None:
        repository = PaymentRepository(db_session)

        assert repository.get_by_checkout_session_id("cs_does_not_exist") is None

    def test_returns_the_matching_row(self, db_session: Session) -> None:
        analysis_id = _make_completed_analysis(db_session)
        repository = PaymentRepository(db_session)
        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis_id,
            provider="stripe",
            provider_checkout_session_id="cs_test_lookup",
            amount_cents=1999,
            currency="USD",
        )

        found = repository.get_by_checkout_session_id("cs_test_lookup")

        assert found is not None
        assert found.id == payment.id


class TestHasSucceededPayment:
    def test_false_when_only_a_pending_payment_exists(self, db_session: Session) -> None:
        analysis_id = _make_completed_analysis(db_session)
        repository = PaymentRepository(db_session)
        repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis_id,
            provider="stripe",
            provider_checkout_session_id="cs_test_pending",
            amount_cents=1999,
            currency="USD",
        )

        assert repository.has_succeeded_payment(analysis_id) is False

    def test_true_once_a_payment_has_succeeded(self, db_session: Session) -> None:
        analysis_id = _make_completed_analysis(db_session)
        repository = PaymentRepository(db_session)
        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis_id,
            provider="stripe",
            provider_checkout_session_id="cs_test_succeeded",
            amount_cents=1999,
            currency="USD",
        )
        payment.status = "succeeded"
        payment.webhook_confirmed_at = datetime.now(UTC)
        db_session.flush()

        assert repository.has_succeeded_payment(analysis_id) is True


class TestMarkFailed:
    def test_transitions_to_failed(self, db_session: Session) -> None:
        analysis_id = _make_completed_analysis(db_session)
        repository = PaymentRepository(db_session)
        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis_id,
            provider="stripe",
            provider_checkout_session_id="cs_test_failed",
            amount_cents=1999,
            currency="USD",
        )

        repository.mark_failed(payment)

        assert payment.status == "failed"
