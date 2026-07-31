"""Real-cryptography webhook signature tests (TASK-12.5).

The automated half of the Stripe test-mode pass. Every *other* payment test
in this repo fakes `StripeClient`, so the actual HMAC verification
`API_SPEC.md` §8.9 and `CLAUDE.md` §14 require has never been exercised —
only the code paths around it. This file signs payloads with the real
`stripe` SDK and sends them at the real endpoint, so the signature check
itself is under test rather than stubbed away.

Nothing here contacts Stripe over the network: `stripe.WebhookSignature`
computes the same HMAC-SHA256 locally that Stripe's servers do, using a
signing secret this test owns. The scenarios that genuinely need Stripe's
hosted UI (entering a test card, abandoning checkout) cannot be automated
and are the manual runbook's job — see
`tests/payment/test_stripe_test_mode_scenarios.md`.
"""

import json
import time
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import cast

import pytest
import stripe
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.payment import Payment
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.payment.router import router as payment_router

TEST_SECRET = "test-session-secret"
#: A signing secret shaped like Stripe's, but generated here — the value
#: `stripe listen` would print. Never a real one (`CLAUDE.md` §14).
WEBHOOK_SIGNING_SECRET = "whsec_test_contract_only_never_a_real_secret"


@pytest.fixture()
def settings(tmp_path: object) -> Settings:
    return Settings(
        database_url="unused-in-these-tests",
        session_secret=TEST_SECRET,
        stripe_secret_key="sk_test_not_a_real_key",
        stripe_webhook_secret=WEBHOOK_SIGNING_SECRET,
        local_storage_root=str(tmp_path),
        r2_account_id=None,
        r2_access_key_id=None,
        r2_secret_access_key=None,
        r2_images_bucket_name=None,
        r2_reports_bucket_name=None,
        llm_runtime_url=None,
    )


@pytest.fixture()
def app(db_session: Session, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    """The payment router with the **real** `StripeClient` (not a fake).

    Only the post-webhook background pipeline is stubbed — it would open its
    own `SessionLocal()`, invisible to this test's transaction.
    """
    import app.modules.analysis.router as analysis_router_module

    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    monkeypatch.setattr(analysis_router_module, "run_pipeline_in_background", lambda *a, **k: None)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = lambda: settings
    application.include_router(payment_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app, base_url="https://testserver")


def _seed_pending_payment(db: Session, checkout_session_id: str) -> tuple[Payment, FacialAnalysis]:
    user = User()
    db.add(user)
    db.flush()
    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/x.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db.add_all([response, image])
    db.flush()
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="pending",
    )
    db.add(analysis)
    db.flush()
    payment = Payment(
        facial_analysis_id=analysis.id,
        provider="stripe",
        provider_checkout_session_id=checkout_session_id,
        amount_cents=1999,
        currency="USD",
        status="pending",
    )
    db.add(payment)
    db.flush()
    return payment, analysis


def _event_payload(event_type: str, checkout_session_id: str) -> bytes:
    """A Stripe event body shaped like the real `checkout.session.*` webhook."""
    return json.dumps(
        {
            "id": f"evt_{uuid.uuid4().hex[:16]}",
            "object": "event",
            "type": event_type,
            "api_version": "2024-06-20",
            "created": int(time.time()),
            "data": {
                "object": {
                    "id": checkout_session_id,
                    "object": "checkout.session",
                    "payment_intent": f"pi_{uuid.uuid4().hex[:16]}",
                    "payment_status": "paid",
                    "status": "complete",
                }
            },
        }
    ).encode()


def _sign(
    payload: bytes, secret: str = WEBHOOK_SIGNING_SECRET, timestamp: int | None = None
) -> str:
    """Produce a genuine `Stripe-Signature` header for `payload`.

    Uses the SDK's own signing primitive, so what the endpoint verifies is
    the real HMAC-SHA256 scheme Stripe uses — not a test-only shortcut.
    """
    ts = timestamp if timestamp is not None else int(time.time())
    # The SDK's signing helper is private and unannotated, so mypy needs the
    # ignore; using it (rather than reimplementing HMAC-SHA256 here) is the
    # whole point — the test must sign exactly the way Stripe does, or it
    # proves nothing about the verification path.
    signer = cast(
        Callable[[str, str], str],
        stripe.WebhookSignature._compute_signature,  # noqa: SLF001
    )
    signature = signer(f"{ts}.{payload.decode()}", secret)
    return f"t={ts},v1={signature}"


class TestGenuinelySignedPayloadsAreAccepted:
    def test_a_correctly_signed_success_event_unlocks_the_report(
        self, client: TestClient, db_session: Session
    ) -> None:
        """Scenario 1 (successful payment), verified end-to-end through real HMAC."""
        session_id = f"cs_test_{uuid.uuid4().hex[:20]}"
        payment, analysis = _seed_pending_payment(db_session, session_id)
        payload = _event_payload("checkout.session.completed", session_id)

        response = client.post(
            "/api/v1/payments/webhook",
            content=payload,
            headers={"Stripe-Signature": _sign(payload)},
        )

        assert response.status_code == 200, response.text
        db_session.refresh(payment)
        db_session.refresh(analysis)
        assert payment.status == "succeeded"
        assert payment.webhook_confirmed_at is not None
        assert analysis.is_unlocked is True

    def test_a_correctly_signed_expired_event_marks_the_payment_failed_without_unlocking(
        self, client: TestClient, db_session: Session
    ) -> None:
        """Scenario 3 (abandoned checkout), as Stripe reports it.

        `checkout.session.expired` is what actually arrives when a customer
        walks away — the report must stay locked (`ARCHITECTURE.md` §10).
        """
        session_id = f"cs_test_{uuid.uuid4().hex[:20]}"
        payment, analysis = _seed_pending_payment(db_session, session_id)
        payload = _event_payload("checkout.session.expired", session_id)

        response = client.post(
            "/api/v1/payments/webhook",
            content=payload,
            headers={"Stripe-Signature": _sign(payload)},
        )

        assert response.status_code == 200
        db_session.refresh(payment)
        db_session.refresh(analysis)
        assert payment.status == "failed"
        assert analysis.is_unlocked is False

    def test_a_duplicate_delivery_of_the_same_signed_event_is_idempotent(
        self, client: TestClient, db_session: Session
    ) -> None:
        """Scenario 4 (duplicate webhook delivery).

        Stripe re-delivers on any non-2xx and can deliver at-least-once
        regardless; the second delivery must be acknowledged while changing
        nothing (`API_SPEC.md` §8.9).
        """
        session_id = f"cs_test_{uuid.uuid4().hex[:20]}"
        payment, analysis = _seed_pending_payment(db_session, session_id)
        payload = _event_payload("checkout.session.completed", session_id)
        headers = {"Stripe-Signature": _sign(payload)}

        def _deliver() -> int:
            return client.post(
                "/api/v1/payments/webhook", content=payload, headers=headers
            ).status_code

        assert _deliver() == 200
        db_session.refresh(analysis)
        first_unlocked_at = analysis.unlocked_at

        assert _deliver() == 200

        db_session.refresh(payment)
        db_session.refresh(analysis)
        assert payment.status == "succeeded"
        assert analysis.unlocked_at == first_unlocked_at, "Duplicate re-applied the unlock."


class TestForgedOrTamperedPayloadsAreRejected:
    """`CLAUDE.md` §14: unverified payloads are rejected, never processed."""

    def test_a_payload_with_no_signature_header_is_rejected(
        self, client: TestClient, db_session: Session
    ) -> None:
        session_id = f"cs_test_{uuid.uuid4().hex[:20]}"
        _, analysis = _seed_pending_payment(db_session, session_id)
        payload = _event_payload("checkout.session.completed", session_id)

        response = client.post("/api/v1/payments/webhook", content=payload)

        assert response.status_code == 401
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False

    def test_a_payload_signed_with_the_wrong_secret_is_rejected(
        self, client: TestClient, db_session: Session
    ) -> None:
        """The attack this check exists to stop: a forged unlock event.

        Anyone can guess the payload shape; only the signing secret makes it
        acceptable.
        """
        session_id = f"cs_test_{uuid.uuid4().hex[:20]}"
        _, analysis = _seed_pending_payment(db_session, session_id)
        payload = _event_payload("checkout.session.completed", session_id)

        response = client.post(
            "/api/v1/payments/webhook",
            content=payload,
            headers={"Stripe-Signature": _sign(payload, secret="whsec_attacker_guess")},
        )

        assert response.status_code == 401
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False, "A forged signature unlocked a report."

    def test_a_body_modified_after_signing_is_rejected(
        self, client: TestClient, db_session: Session
    ) -> None:
        """A man-in-the-middle swapping the checkout session id mid-flight."""
        session_id = f"cs_test_{uuid.uuid4().hex[:20]}"
        _, analysis = _seed_pending_payment(db_session, session_id)
        original = _event_payload("checkout.session.completed", session_id)
        header = _sign(original)
        tampered = original.replace(b'"payment_status": "paid"', b'"payment_status": "unpaid"')

        response = client.post(
            "/api/v1/payments/webhook",
            content=tampered,
            headers={"Stripe-Signature": header},
        )

        assert response.status_code == 401
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False

    def test_a_replayed_signature_outside_the_tolerance_window_is_rejected(
        self, client: TestClient, db_session: Session
    ) -> None:
        """Stripe's default 5-minute tolerance bounds replay attacks.

        A signature captured today must not still unlock a report tomorrow.
        """
        session_id = f"cs_test_{uuid.uuid4().hex[:20]}"
        _, analysis = _seed_pending_payment(db_session, session_id)
        payload = _event_payload("checkout.session.completed", session_id)
        stale_timestamp = int(time.time()) - 60 * 60 * 24  # 24 hours ago

        response = client.post(
            "/api/v1/payments/webhook",
            content=payload,
            headers={"Stripe-Signature": _sign(payload, timestamp=stale_timestamp)},
        )

        assert response.status_code == 401
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False

    @pytest.mark.parametrize(
        "header",
        ["", "garbage", "t=1", "v1=abc", "t=notanumber,v1=abc"],
        ids=["empty", "garbage", "timestamp only", "signature only", "non-numeric timestamp"],
    )
    def test_a_malformed_signature_header_is_rejected(
        self, client: TestClient, db_session: Session, header: str
    ) -> None:
        session_id = f"cs_test_{uuid.uuid4().hex[:20]}"
        _, analysis = _seed_pending_payment(db_session, session_id)
        payload = _event_payload("checkout.session.completed", session_id)

        response = client.post(
            "/api/v1/payments/webhook",
            content=payload,
            headers={"Stripe-Signature": header} if header else {},
        )

        assert response.status_code == 401
        db_session.refresh(analysis)
        assert analysis.is_unlocked is False

    def test_a_correctly_signed_but_unparseable_body_is_rejected_as_malformed(
        self, client: TestClient
    ) -> None:
        """`API_SPEC.md` §8.9 -> `400`, distinct from a signature failure."""
        payload = b"this is signed, but it is not JSON"

        response = client.post(
            "/api/v1/payments/webhook",
            content=payload,
            headers={"Stripe-Signature": _sign(payload)},
        )

        assert response.status_code == 400

    def test_no_secret_leaks_into_the_rejection_response(
        self, client: TestClient, db_session: Session
    ) -> None:
        """TASK-12.6 overlap: an error body must never echo a credential."""
        session_id = f"cs_test_{uuid.uuid4().hex[:20]}"
        _seed_pending_payment(db_session, session_id)
        payload = _event_payload("checkout.session.completed", session_id)

        response = client.post(
            "/api/v1/payments/webhook",
            content=payload,
            headers={"Stripe-Signature": _sign(payload, secret="whsec_attacker_guess")},
        )

        assert WEBHOOK_SIGNING_SECRET not in response.text
        assert "sk_test_not_a_real_key" not in response.text
