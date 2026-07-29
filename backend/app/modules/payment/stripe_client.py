"""Stripe API client wrapper (TASK-9.2).

Isolates the third-party Stripe SDK from the rest of the payment module,
matching the "checkout adapter" abstraction `ARCHITECTURE.md` §14
anticipates for a future additional provider (e.g. PayPal) — only this
file would need to change. Exposes exactly the two operations this phase
needs (`API_SPEC.md` §8.8-8.9): creating a Checkout Session and
verifying+parsing a webhook event.

The secret/webhook-signing keys are held per-instance and passed directly
to each SDK call rather than assigned to the module-global `stripe.api_key`
— they are never logged and never returned to a caller.
"""

from dataclasses import dataclass

import stripe


class StripeMalformedPayloadError(Exception):
    """The webhook payload could not be parsed (`API_SPEC.md` §8.9 -> `400`)."""


class StripeSignatureVerificationError(Exception):
    """The webhook payload's `Stripe-Signature` did not verify (`API_SPEC.md` §8.9 -> `401`)."""


@dataclass(frozen=True)
class CheckoutSession:
    """The subset of a Stripe Checkout Session this module needs."""

    id: str
    url: str


class StripeClient:
    """Thin wrapper around the Stripe SDK — the module's sole point of contact with Stripe."""

    def __init__(self, secret_key: str, webhook_signing_secret: str) -> None:
        self._secret_key = secret_key
        self._webhook_signing_secret = webhook_signing_secret

    def create_checkout_session(
        self,
        *,
        amount_cents: int,
        currency: str,
        product_name: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, str],
    ) -> CheckoutSession:
        """Create a one-time-payment, Stripe-hosted Checkout Session (`API_SPEC.md` §8.8).

        Args:
            amount_cents: Charge amount in the smallest currency unit.
            currency: ISO 4217 currency code (e.g. `"usd"`).
            product_name: Line-item name shown on Stripe's hosted page.
            success_url: Where Stripe redirects the browser after a
                successful payment.
            cancel_url: Where Stripe redirects the browser if the customer
                abandons checkout.
            metadata: Opaque key/value pairs echoed back on the webhook
                event — used to carry the internal `payment_id` so the
                webhook handler can resolve it without an extra lookup.

        Returns:
            The new session's id and hosted checkout URL.

        Raises:
            stripe.AuthenticationError: `STRIPE_SECRET_KEY` is missing/empty.
            stripe.StripeError: Stripe rejected the session-create call.
        """
        if not self._secret_key:
            raise stripe.AuthenticationError(
                "Stripe secret key is not configured. Set STRIPE_SECRET_KEY "
                "in the environment and restart the API server."
            )

        session = stripe.checkout.Session.create(
            mode="payment",
            payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": currency.lower(),
                        "unit_amount": amount_cents,
                        "product_data": {"name": product_name},
                    },
                    "quantity": 1,
                }
            ],
            success_url=success_url,
            cancel_url=cancel_url,
            metadata=metadata,
            api_key=self._secret_key,
        )
        # `url` is only ever unset for Stripe's `ui_mode="embedded"`/"custom"
        # session types, neither of which this module requests — a
        # `mode="payment"`, default (hosted-page) session always gets one.
        assert session.url is not None, "Stripe did not return a checkout URL."
        return CheckoutSession(id=session.id, url=session.url)

    def verify_and_parse_webhook_event(
        self, payload: bytes, signature_header: str
    ) -> stripe.Event:
        """Verify `Stripe-Signature` and return the parsed event (`API_SPEC.md` §8.9).

        Raises:
            StripeMalformedPayloadError: `payload` is not valid JSON —
                the caller maps this to `400` without processing further.
            StripeSignatureVerificationError: The signature does not
                verify against the configured signing secret — the caller
                maps this to `401` without processing further.
        """
        try:
            # `construct_event` itself carries no type annotations in the
            # SDK (unlike the rest of the package) — the explicit return
            # annotation above is this wrapper's actual type contract.
            return stripe.Webhook.construct_event(  # type: ignore[no-any-return, no-untyped-call]
                payload, signature_header, self._webhook_signing_secret
            )
        except ValueError as exc:
            raise StripeMalformedPayloadError(str(exc)) from exc
        except stripe.SignatureVerificationError as exc:
            raise StripeSignatureVerificationError(str(exc)) from exc
