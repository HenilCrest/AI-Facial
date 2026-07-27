"""Constraint tests for payments (TASK-2.7, DATABASE.md §5.5)."""

import datetime as dt

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.payment import Payment
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User


def _make_analysis(db_session: Session) -> FacialAnalysis:
    user = User()
    db_session.add(user)
    db_session.flush()

    response = QuestionnaireResponse(user_id=user.id, responses={"skin_type": "oily"})
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/abc123.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
    )
    db_session.add_all([response, image])
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="v1",
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis


def _valid_kwargs(analysis: FacialAnalysis, checkout_session_id: str) -> dict[str, object]:
    return {
        "facial_analysis_id": analysis.id,
        "provider_checkout_session_id": checkout_session_id,
        "amount_cents": 4999,
        "currency": "USD",
    }


def test_valid_pending_payment_defaults(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    payment = Payment(**_valid_kwargs(analysis, "cs_test_1"))
    db_session.add(payment)
    db_session.flush()

    assert payment.provider == "stripe"
    assert payment.status == "pending"
    assert payment.webhook_confirmed_at is None


def test_multiple_pending_attempts_allowed(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    db_session.add(Payment(**_valid_kwargs(analysis, "cs_test_2a")))
    db_session.add(Payment(**_valid_kwargs(analysis, "cs_test_2b")))
    db_session.flush()  # must not raise — retries/abandoned checkouts expected


def test_second_succeeded_payment_on_same_analysis_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    now = dt.datetime.now(dt.UTC)

    first = Payment(**_valid_kwargs(analysis, "cs_test_3a"))
    first.status = "succeeded"
    first.webhook_confirmed_at = now
    db_session.add(first)
    db_session.flush()

    second = Payment(**_valid_kwargs(analysis, "cs_test_3b"))
    second.status = "succeeded"
    second.webhook_confirmed_at = now
    db_session.add(second)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_duplicate_checkout_session_id_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    db_session.add(Payment(**_valid_kwargs(analysis, "cs_test_dup")))
    db_session.flush()

    db_session.add(Payment(**_valid_kwargs(analysis, "cs_test_dup")))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_duplicate_payment_intent_id_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    first = Payment(**_valid_kwargs(analysis, "cs_test_4a"))
    first.provider_payment_intent_id = "pi_dup"
    db_session.add(first)
    db_session.flush()

    second = Payment(**_valid_kwargs(analysis, "cs_test_4b"))
    second.provider_payment_intent_id = "pi_dup"
    db_session.add(second)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_multiple_null_payment_intent_ids_allowed(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    db_session.add(Payment(**_valid_kwargs(analysis, "cs_test_5a")))
    db_session.add(Payment(**_valid_kwargs(analysis, "cs_test_5b")))
    db_session.flush()  # must not raise — partial unique index ignores NULLs


def test_succeeded_without_webhook_timestamp_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    payment = Payment(**_valid_kwargs(analysis, "cs_test_6"))
    payment.status = "succeeded"
    db_session.add(payment)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_zero_amount_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    kwargs = _valid_kwargs(analysis, "cs_test_7")
    kwargs["amount_cents"] = 0
    db_session.add(Payment(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_currency_format_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    kwargs = _valid_kwargs(analysis, "cs_test_8")
    kwargs["currency"] = "us"
    db_session.add(Payment(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_status_rejected(db_session: Session) -> None:
    analysis = _make_analysis(db_session)
    kwargs = _valid_kwargs(analysis, "cs_test_9")
    kwargs["status"] = "bogus"
    db_session.add(Payment(**kwargs))
    with pytest.raises(IntegrityError):
        db_session.flush()
