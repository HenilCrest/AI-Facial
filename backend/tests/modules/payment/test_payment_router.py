"""API tests for the payment router (TASK-9.3, TASK-9.4, TASK-9.6).

Mirrors the app-under-test pattern in `tests/modules/analysis/test_analysis_router.py`.
The Stripe SDK is faked at the `StripeClient` boundary via a dependency
override — no real network call is ever made (`CODING_STANDARDS.md` §15).
"""

import json
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import issue_session_token
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.router import (
    get_checkout_rate_limiter_dependency,
    get_stripe_client,
)
from app.modules.payment.router import (
    router as payment_router,
)
from app.modules.payment.stripe_client import (
    CheckoutSession,
    StripeMalformedPayloadError,
    StripeSignatureVerificationError,
)
from app.modules.user.dependencies import SESSION_COOKIE_NAME

TEST_SECRET = "test-session-secret"
VALID_SIGNATURE = "valid-test-signature"


class _FakeStripeObject:
    """Duck-typed stand-in for a Stripe `StripeObject` — attribute access only."""

    def __init__(self, **fields: Any) -> None:
        self.__dict__.update(fields)


class FakeStripeClient:
    """Duck-typed stand-in for `StripeClient`, configured per-test.

    `create_checkout_session` returns a fresh session id every call — a
    real Stripe account never repeats one, and a fixed id would spuriously
    collide with `payments`'s unique constraint across repeated calls in
    the same test.
    """

    def __init__(self) -> None:
        self.create_checkout_session_calls: list[dict[str, Any]] = []
        self.checkout_url = "https://checkout.stripe.com/router-test"
        self.next_event: _FakeStripeObject | None = None
        self.next_error: Exception | None = None

    def create_checkout_session(self, **kwargs: Any) -> CheckoutSession:
        self.create_checkout_session_calls.append(kwargs)
        return CheckoutSession(id=f"cs_test_router_{uuid.uuid4()}", url=self.checkout_url)

    def verify_and_parse_webhook_event(
        self, payload: bytes, signature_header: str
    ) -> _FakeStripeObject:
        if self.next_error is not None:
            raise self.next_error
        assert self.next_event is not None, "Test must set fake_stripe.next_event first."
        return self.next_event


def _make_fake_event(
    event_id: str, event_type: str, checkout_session_id: str, payment_intent: str | None = None
) -> _FakeStripeObject:
    session_object = _FakeStripeObject(id=checkout_session_id, payment_intent=payment_intent)
    data = _FakeStripeObject(object=session_object)
    return _FakeStripeObject(id=event_id, type=event_type, data=data)


@pytest.fixture()
def fake_stripe() -> FakeStripeClient:
    return FakeStripeClient()


@pytest.fixture()
def app(db_session: Session, tmp_path: Path, fake_stripe: FakeStripeClient) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    def _get_settings() -> Settings:
        return Settings(
            database_url="unused-in-these-tests",
            session_secret=TEST_SECRET,
            local_storage_root=str(tmp_path),
            r2_account_id=None,
            r2_access_key_id=None,
            r2_secret_access_key=None,
            r2_images_bucket_name=None,
            r2_reports_bucket_name=None,
            stripe_secret_key="sk_test_fake",
            stripe_webhook_secret="whsec_fake",
        )

    def _permissive_rate_limiter() -> InMemoryRateLimiter:
        return InMemoryRateLimiter(max_requests=1000, window_seconds=60)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.dependency_overrides[get_stripe_client] = lambda: fake_stripe
    application.dependency_overrides[get_checkout_rate_limiter_dependency] = (
        _permissive_rate_limiter
    )
    application.include_router(payment_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _authenticate_as_new_user(client: TestClient, db_session: Session) -> uuid.UUID:
    user = User()
    db_session.add(user)
    db_session.flush()
    token = issue_session_token(str(user.id), TEST_SECRET)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


def _seed_completed_analysis(db_session: Session, user_id: uuid.UUID) -> FacialAnalysis:
    questionnaire_response = QuestionnaireResponse(
        user_id=user_id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    image = UploadedImage(
        user_id=user_id,
        storage_reference="images/user/token.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add_all([questionnaire_response, image])
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user_id,
        questionnaire_response_id=questionnaire_response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="completed",
        measurements={"a": 1},
        analysis_content={"hair": {"summary": "x"}},
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis


class TestCreateCheckout:
    def test_valid_analysis_returns_200_with_checkout_url(
        self, client: TestClient, db_session: Session, fake_stripe: FakeStripeClient
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)

        response = client.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(analysis.id)}
        )

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["data"]["status"] == "pending"
        assert body["data"]["checkout_url"] == "https://checkout.stripe.com/router-test"
        assert "payment_id" in body["data"]

    def test_missing_analysis_returns_404(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(uuid.uuid4())}
        )

        assert response.status_code == 404

    def test_analysis_owned_by_someone_else_returns_403(
        self, client: TestClient, db_session: Session
    ) -> None:
        owner_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, owner_id)
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        response = client.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(analysis.id)}
        )

        assert response.status_code == 403

    def test_incomplete_analysis_returns_409(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        analysis.status = "processing"
        db_session.flush()

        response = client.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(analysis.id)}
        )

        assert response.status_code == 409

    def test_already_paid_analysis_returns_409(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        repository = PaymentRepository(db_session)
        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis.id,
            provider="stripe",
            provider_checkout_session_id="cs_existing",
            amount_cents=1999,
            currency="USD",
        )
        payment.status = "succeeded"
        payment.webhook_confirmed_at = datetime.now(UTC)
        db_session.flush()

        response = client.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(analysis.id)}
        )

        assert response.status_code == 409

    def test_malformed_body_returns_422(self, client: TestClient, db_session: Session) -> None:
        _authenticate_as_new_user(client, db_session)

        response = client.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": "not-a-uuid"}
        )

        assert response.status_code == 422

    def test_repeated_calls_create_distinct_payments(
        self, client: TestClient, db_session: Session
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        body = {"facial_analysis_id": str(analysis.id)}

        first = client.post("/api/v1/payments/checkout", json=body)
        second = client.post("/api/v1/payments/checkout", json=body)

        assert first.json()["data"]["payment_id"] != second.json()["data"]["payment_id"]

    def test_exceeding_the_rate_limit_returns_429(
        self, db_session: Session, tmp_path: Path, fake_stripe: FakeStripeClient
    ) -> None:
        application = FastAPI()
        register_exception_handlers(application)

        def _get_db() -> Iterator[Session]:
            yield db_session

        def _get_settings() -> Settings:
            return Settings(
                database_url="unused-in-these-tests",
                session_secret=TEST_SECRET,
                local_storage_root=str(tmp_path),
                r2_account_id=None,
                r2_access_key_id=None,
                r2_secret_access_key=None,
                r2_images_bucket_name=None,
                r2_reports_bucket_name=None,
                stripe_secret_key="sk_test_fake",
                stripe_webhook_secret="whsec_fake",
            )

        strict_limiter = InMemoryRateLimiter(max_requests=1, window_seconds=60)

        application.dependency_overrides[get_db] = _get_db
        application.dependency_overrides[get_settings] = _get_settings
        application.dependency_overrides[get_stripe_client] = lambda: fake_stripe
        application.dependency_overrides[get_checkout_rate_limiter_dependency] = (
            lambda: strict_limiter
        )
        application.include_router(payment_router, prefix="/api/v1")
        client = TestClient(application)

        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        body = {"facial_analysis_id": str(analysis.id)}

        first = client.post("/api/v1/payments/checkout", json=body)
        second = client.post("/api/v1/payments/checkout", json=body)

        assert first.status_code == 200
        assert second.status_code == 429


class TestGetPaymentStatus:
    def test_owner_can_poll_status(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        created = client.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(analysis.id)}
        )
        payment_id = created.json()["data"]["payment_id"]

        response = client.get(f"/api/v1/payments/{payment_id}")

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["id"] == payment_id
        assert body["data"]["status"] == "pending"
        assert body["data"]["facial_analysis_id"] == str(analysis.id)

    def test_non_owner_gets_403(self, client: TestClient, db_session: Session) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        created = client.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(analysis.id)}
        )
        payment_id = created.json()["data"]["payment_id"]
        client.cookies.clear()
        _authenticate_as_new_user(client, db_session)

        response = client.get(f"/api/v1/payments/{payment_id}")

        assert response.status_code == 403

    def test_missing_id_returns_404(self, client: TestClient) -> None:
        response = client.get(f"/api/v1/payments/{uuid.uuid4()}")

        assert response.status_code == 404


class TestWebhook:
    def test_missing_signature_header_returns_401(self, client: TestClient) -> None:
        response = client.post("/api/v1/payments/webhook", content=b"{}")

        assert response.status_code == 401

    def test_invalid_signature_returns_401_without_processing(
        self, client: TestClient, db_session: Session, fake_stripe: FakeStripeClient
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        repository = PaymentRepository(db_session)
        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis.id,
            provider="stripe",
            provider_checkout_session_id="cs_bad_sig",
            amount_cents=1999,
            currency="USD",
        )
        db_session.flush()
        fake_stripe.next_error = StripeSignatureVerificationError("bad signature")

        response = client.post(
            "/api/v1/payments/webhook",
            content=b"{}",
            headers={"Stripe-Signature": "bad-signature"},
        )

        assert response.status_code == 401
        assert payment.status == "pending"

    def test_malformed_payload_returns_400(
        self, client: TestClient, fake_stripe: FakeStripeClient
    ) -> None:
        fake_stripe.next_error = StripeMalformedPayloadError("bad json")

        response = client.post(
            "/api/v1/payments/webhook",
            content=b"not json",
            headers={"Stripe-Signature": VALID_SIGNATURE},
        )

        assert response.status_code == 400

    def test_checkout_completed_unlocks_the_report(
        self, client: TestClient, db_session: Session, fake_stripe: FakeStripeClient
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        repository = PaymentRepository(db_session)
        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis.id,
            provider="stripe",
            provider_checkout_session_id="cs_success_1",
            amount_cents=1999,
            currency="USD",
        )
        db_session.flush()
        fake_stripe.next_event = _make_fake_event(
            "evt_1", "checkout.session.completed", "cs_success_1", payment_intent="pi_123"
        )

        response = client.post(
            "/api/v1/payments/webhook",
            content=json.dumps({"id": "evt_1"}).encode(),
            headers={"Stripe-Signature": VALID_SIGNATURE},
        )

        assert response.status_code == 200
        assert payment.status == "succeeded"
        assert payment.webhook_confirmed_at is not None
        assert payment.provider_payment_intent_id == "pi_123"
        assert analysis.is_unlocked is True
        assert analysis.unlocked_at is not None

    def test_duplicate_delivery_is_acknowledged_without_reapplying(
        self, client: TestClient, db_session: Session, fake_stripe: FakeStripeClient
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        repository = PaymentRepository(db_session)
        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis.id,
            provider="stripe",
            provider_checkout_session_id="cs_dup",
            amount_cents=1999,
            currency="USD",
        )
        db_session.flush()
        fake_stripe.next_event = _make_fake_event(
            "evt_dup_1", "checkout.session.completed", "cs_dup"
        )
        first_response = client.post(
            "/api/v1/payments/webhook",
            content=json.dumps({"id": "evt_dup_1"}).encode(),
            headers={"Stripe-Signature": VALID_SIGNATURE},
        )
        assert first_response.status_code == 200
        first_confirmed_at = payment.webhook_confirmed_at
        assert first_confirmed_at is not None

        fake_stripe.next_event = _make_fake_event(
            "evt_dup_2", "checkout.session.completed", "cs_dup"
        )
        second_response = client.post(
            "/api/v1/payments/webhook",
            content=json.dumps({"id": "evt_dup_2"}).encode(),
            headers={"Stripe-Signature": VALID_SIGNATURE},
        )

        assert second_response.status_code == 200
        assert payment.status == "succeeded"
        assert payment.webhook_confirmed_at == first_confirmed_at

    def test_unmatched_checkout_session_is_acknowledged_without_error(
        self, client: TestClient, fake_stripe: FakeStripeClient
    ) -> None:
        fake_stripe.next_event = _make_fake_event(
            "evt_unknown", "checkout.session.completed", "cs_never_created"
        )

        response = client.post(
            "/api/v1/payments/webhook",
            content=json.dumps({"id": "evt_unknown"}).encode(),
            headers={"Stripe-Signature": VALID_SIGNATURE},
        )

        assert response.status_code == 200

    def test_checkout_session_expired_marks_payment_failed(
        self, client: TestClient, db_session: Session, fake_stripe: FakeStripeClient
    ) -> None:
        user_id = _authenticate_as_new_user(client, db_session)
        analysis = _seed_completed_analysis(db_session, user_id)
        repository = PaymentRepository(db_session)
        payment = repository.create_pending(
            payment_id=uuid.uuid4(),
            facial_analysis_id=analysis.id,
            provider="stripe",
            provider_checkout_session_id="cs_expired",
            amount_cents=1999,
            currency="USD",
        )
        db_session.flush()
        fake_stripe.next_event = _make_fake_event(
            "evt_expired", "checkout.session.expired", "cs_expired"
        )

        response = client.post(
            "/api/v1/payments/webhook",
            content=json.dumps({"id": "evt_expired"}).encode(),
            headers={"Stripe-Signature": VALID_SIGNATURE},
        )

        assert response.status_code == 200
        assert payment.status == "failed"
        assert analysis.is_unlocked is False
