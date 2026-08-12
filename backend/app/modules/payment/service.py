"""Payment orchestration service (TASK-9.3): checkout-session creation and
ownership-scoped status lookups. Never itself sets `is_unlocked` — that
invariant lives exclusively in `unlock.py` (TASK-9.5), invoked only from the
webhook path (`webhook_handler.py`), not from anything reachable here.
"""

import uuid
from dataclasses import dataclass

import stripe

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.db.models.payment import Payment
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.stripe_client import StripeClient

_REPORT_PRODUCT_NAME = "Facial Analysis Report"


@dataclass(frozen=True)
class CheckoutResult:
    """A newly created payment row plus the one-time Stripe URL to redirect to.

    The hosted checkout URL isn't persisted (`DATABASE.md` §5.5 has no such
    column — only Stripe's opaque session/intent ids are stored), so it can
    only ever be returned once, straight from session creation.
    """

    payment: Payment
    checkout_url: str


class PaymentService:
    """Business logic for the Payment Module."""

    def __init__(
        self,
        payment_repository: PaymentRepository,
        analysis_repository: FacialAnalysisRepository,
        stripe_client: StripeClient,
        frontend_base_url: str,
        amount_cents: int,
        currency: str,
    ) -> None:
        self._payment_repository = payment_repository
        self._analysis_repository = analysis_repository
        self._stripe_client = stripe_client
        self._frontend_base_url = frontend_base_url
        self._amount_cents = amount_cents
        self._currency = currency

    def create_checkout(self, user_id: uuid.UUID, facial_analysis_id: uuid.UUID) -> CheckoutResult:
        """Create a Checkout Session for an unpaid analysis (§8.8).

        Raises:
            NotFoundError: No analysis exists with that id.
            ForbiddenError: The analysis exists but belongs to someone else.
            ConflictError: The analysis already failed, is mid-generation, or
                a `succeeded` payment already exists for it.
        """
        analysis = self._analysis_repository.get_by_id(facial_analysis_id)
        if analysis is None:
            raise NotFoundError("No analysis was found with that id.")
        if analysis.user_id != user_id:
            raise ForbiddenError("You do not have access to this analysis.")
        # Pay-before-generation: checkout is allowed while the row is still
        # `pending` (no CV/LLM yet). Reject only terminal/in-flight states
        # that shouldn't open a new Stripe session.
        if analysis.status in {"processing", "failed"}:
            raise ConflictError(
                "This analysis cannot be paid for in its current state. "
                "Please start a new analysis."
            )
        if self._payment_repository.has_succeeded_payment(analysis.id):
            raise ConflictError("This analysis has already been paid for.")

        # Generated before the row exists so it can be embedded in the
        # redirect URLs below — Stripe's hosted checkout page is the only
        # channel back to the frontend once the browser leaves this site,
        # and TASK-9.8's post-checkout polling step needs this id to know
        # which payment to poll (see `PaymentRepository.create_pending`).
        payment_id = uuid.uuid4()
        try:
            session = self._stripe_client.create_checkout_session(
                amount_cents=self._amount_cents,
                currency=self._currency,
                product_name=_REPORT_PRODUCT_NAME,
                success_url=(
                    f"{self._frontend_base_url}/analysis/{analysis.id}"
                    f"?checkout=success&payment_id={payment_id}"
                ),
                cancel_url=(
                    f"{self._frontend_base_url}/analysis/{analysis.id}"
                    f"?checkout=cancelled&payment_id={payment_id}"
                ),
                metadata={"facial_analysis_id": str(analysis.id), "payment_id": str(payment_id)},
            )
        except stripe.AuthenticationError as exc:
            # Missing/invalid STRIPE_SECRET_KEY otherwise bubbles as an
            # unhandled SDK exception and becomes an opaque HTTP 500.
            raise BadRequestError(
                "Payment is not configured. Set STRIPE_SECRET_KEY and restart the API server."
            ) from exc
        except stripe.StripeError as exc:
            raise BadRequestError(
                "Unable to start checkout with the payment provider. Please try again."
            ) from exc

        payment = self._payment_repository.create_pending(
            payment_id=payment_id,
            facial_analysis_id=analysis.id,
            provider="stripe",
            provider_checkout_session_id=session.id,
            amount_cents=self._amount_cents,
            currency=self._currency,
        )
        return CheckoutResult(payment=payment, checkout_url=session.url)

    def get_payment_status(self, user_id: uuid.UUID, payment_id: uuid.UUID) -> Payment:
        """Fetch a payment the caller owns, for post-checkout polling (§8.10).

        Ownership is resolved via the related `facial_analyses` row — a
        `payments` row carries no `user_id` of its own (`DATABASE.md` §5.5).

        Raises:
            NotFoundError: No payment exists with that id.
            ForbiddenError: The payment exists but its analysis belongs to
                someone else.
        """
        payment = self._payment_repository.get_by_id(payment_id)
        if payment is None:
            raise NotFoundError("No payment was found with that id.")

        analysis = self._analysis_repository.get_by_id(payment.facial_analysis_id)
        if analysis is None or analysis.user_id != user_id:
            raise ForbiddenError("You do not have access to this payment.")
        return payment
