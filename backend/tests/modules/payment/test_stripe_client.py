"""Unit tests for the Stripe SDK wrapper (TASK-12.1 coverage consolidation).

`TESTING_PLAN.md` §19 puts the payment module's checkout and webhook logic at
a **100% coverage** target, and `StripeClient` is the module's sole point of
contact with Stripe — the adapter both of those paths run through. It was the
one payment file left substantially uncovered by the Phase 9 module tests
(they fake the whole client), so it is covered here directly.

The `stripe` SDK is monkeypatched, never called for real
(`CODING_STANDARDS.md` §15) — these assert the wrapper's own translation
logic: what it passes to Stripe, and how it maps Stripe's exceptions onto the
module's own error types.
"""

import pytest
import stripe

from app.modules.payment.stripe_client import (
    StripeClient,
    StripeMalformedPayloadError,
    StripeSignatureVerificationError,
)

SECRET_KEY = "sk_test_fake"
SIGNING_SECRET = "whsec_fake"

CHECKOUT_KWARGS = {
    "amount_cents": 1999,
    "currency": "USD",
    "product_name": "Facial Analysis Report",
    "success_url": "http://localhost:3001/analysis/a1?checkout=success",
    "cancel_url": "http://localhost:3001/analysis/a1?checkout=cancelled",
    "metadata": {"facial_analysis_id": "a1", "payment_id": "p1"},
}


class _FakeSession:
    def __init__(
        self, id: str = "cs_test_123", url: str | None = "https://checkout.stripe.test"
    ) -> None:
        self.id = id
        self.url = url


class TestCreateCheckoutSession:
    def test_fails_fast_when_no_secret_key_is_configured(self) -> None:
        """An unset `STRIPE_SECRET_KEY` must not reach the SDK as an empty key.

        `payment/service.py` maps this to a `400` with actionable text
        rather than letting it surface as an opaque `500`.
        """
        client = StripeClient(secret_key="", webhook_signing_secret=SIGNING_SECRET)

        with pytest.raises(stripe.AuthenticationError, match="STRIPE_SECRET_KEY"):
            client.create_checkout_session(**CHECKOUT_KWARGS)  # type: ignore[arg-type]

    def test_builds_a_one_time_hosted_payment_session(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """`API_SPEC.md` §8.8 — a one-time payment, not a subscription."""
        captured: dict[str, object] = {}

        def _fake_create(**kwargs: object) -> _FakeSession:
            captured.update(kwargs)
            return _FakeSession()

        monkeypatch.setattr(stripe.checkout.Session, "create", _fake_create)
        client = StripeClient(secret_key=SECRET_KEY, webhook_signing_secret=SIGNING_SECRET)

        session = client.create_checkout_session(**CHECKOUT_KWARGS)  # type: ignore[arg-type]

        assert session.id == "cs_test_123"
        assert session.url == "https://checkout.stripe.test"
        # One-time payment only — `CLAUDE.md` §18 records subscriptions as
        # explicitly out of Phase 1 scope.
        assert captured["mode"] == "payment"
        assert captured["success_url"] == CHECKOUT_KWARGS["success_url"]
        assert captured["cancel_url"] == CHECKOUT_KWARGS["cancel_url"]
        assert captured["metadata"] == CHECKOUT_KWARGS["metadata"]

    def test_passes_the_key_per_call_rather_than_setting_a_module_global(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The secret is scoped to the call, never assigned to `stripe.api_key`.

        Documented in this module's docstring as a deliberate choice — a
        module-global key would leak across every other SDK user in-process.
        """
        captured: dict[str, object] = {}
        monkeypatch.setattr(
            stripe.checkout.Session,
            "create",
            lambda **kwargs: (captured.update(kwargs), _FakeSession())[1],
        )
        client = StripeClient(secret_key=SECRET_KEY, webhook_signing_secret=SIGNING_SECRET)

        client.create_checkout_session(**CHECKOUT_KWARGS)  # type: ignore[arg-type]

        assert captured["api_key"] == SECRET_KEY

    def test_sends_the_amount_and_lowercased_currency_as_a_single_line_item(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Stripe requires a lowercase ISO 4217 code; config stores `"USD"`."""
        captured: dict[str, object] = {}
        monkeypatch.setattr(
            stripe.checkout.Session,
            "create",
            lambda **kwargs: (captured.update(kwargs), _FakeSession())[1],
        )
        client = StripeClient(secret_key=SECRET_KEY, webhook_signing_secret=SIGNING_SECRET)

        client.create_checkout_session(**CHECKOUT_KWARGS)  # type: ignore[arg-type]

        line_items = captured["line_items"]
        assert isinstance(line_items, list)
        assert len(line_items) == 1
        price_data = line_items[0]["price_data"]
        assert price_data["currency"] == "usd"
        assert price_data["unit_amount"] == 1999
        assert line_items[0]["quantity"] == 1

    def test_rejects_a_session_stripe_returned_without_a_checkout_url(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A URL-less session would give the frontend nothing to redirect to."""
        monkeypatch.setattr(
            stripe.checkout.Session, "create", lambda **kwargs: _FakeSession(url=None)
        )
        client = StripeClient(secret_key=SECRET_KEY, webhook_signing_secret=SIGNING_SECRET)

        with pytest.raises(AssertionError, match="did not return a checkout URL"):
            client.create_checkout_session(**CHECKOUT_KWARGS)  # type: ignore[arg-type]


class TestVerifyAndParseWebhookEvent:
    def test_returns_the_parsed_event_when_the_signature_verifies(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sentinel = object()
        captured: dict[str, object] = {}

        def _fake_construct(payload: bytes, sig: str, secret: str) -> object:
            captured.update({"payload": payload, "sig": sig, "secret": secret})
            return sentinel

        monkeypatch.setattr(stripe.Webhook, "construct_event", _fake_construct)
        client = StripeClient(secret_key=SECRET_KEY, webhook_signing_secret=SIGNING_SECRET)

        result = client.verify_and_parse_webhook_event(b'{"id":"evt_1"}', "t=1,v1=abc")

        assert result is sentinel
        assert captured == {
            "payload": b'{"id":"evt_1"}',
            "sig": "t=1,v1=abc",
            "secret": SIGNING_SECRET,
        }

    def test_maps_unparseable_json_to_the_malformed_payload_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """`API_SPEC.md` §8.9 -> `400`, never processed "just in case"."""

        def _raise(payload: bytes, sig: str, secret: str) -> object:
            raise ValueError("Invalid payload")

        monkeypatch.setattr(stripe.Webhook, "construct_event", _raise)
        client = StripeClient(secret_key=SECRET_KEY, webhook_signing_secret=SIGNING_SECRET)

        with pytest.raises(StripeMalformedPayloadError, match="Invalid payload"):
            client.verify_and_parse_webhook_event(b"not-json", "t=1,v1=abc")

    def test_maps_a_bad_signature_to_the_signature_verification_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """`API_SPEC.md` §8.9 -> `401`. `CLAUDE.md` §14: unverified payloads are rejected."""

        def _raise(payload: bytes, sig: str, secret: str) -> object:
            raise stripe.SignatureVerificationError(  # type: ignore[no-untyped-call]
                "No signatures found", "t=1,v1=bad"
            )

        monkeypatch.setattr(stripe.Webhook, "construct_event", _raise)
        client = StripeClient(secret_key=SECRET_KEY, webhook_signing_secret=SIGNING_SECRET)

        with pytest.raises(StripeSignatureVerificationError, match="No signatures found"):
            client.verify_and_parse_webhook_event(b'{"id":"evt_1"}', "t=1,v1=bad")

    def test_does_not_expose_either_secret_in_the_error_text(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """`CLAUDE.md` §14 / TASK-12.6: no secret reaches a client-visible payload."""

        def _raise(payload: bytes, sig: str, secret: str) -> object:
            raise stripe.SignatureVerificationError(  # type: ignore[no-untyped-call]
                "No signatures found", "t=1,v1=bad"
            )

        monkeypatch.setattr(stripe.Webhook, "construct_event", _raise)
        client = StripeClient(secret_key=SECRET_KEY, webhook_signing_secret=SIGNING_SECRET)

        with pytest.raises(StripeSignatureVerificationError) as exc_info:
            client.verify_and_parse_webhook_event(b'{"id":"evt_1"}', "t=1,v1=bad")

        assert SIGNING_SECRET not in str(exc_info.value)
        assert SECRET_KEY not in str(exc_info.value)
