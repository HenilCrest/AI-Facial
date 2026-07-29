"""Payment record repository (TASK-9.1).

The only code path that touches the `payments` table directly
(`DATABASE.md` §5.5) — the service layer never issues raw SQLAlchemy
queries against it itself, matching the established pattern in every
other module's repository.
"""

import uuid

from sqlalchemy.orm import Session

from app.db.models.payment import Payment


class PaymentRepository:
    """Data access for the `payments` table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_pending(
        self,
        payment_id: uuid.UUID,
        facial_analysis_id: uuid.UUID,
        provider: str,
        provider_checkout_session_id: str,
        amount_cents: int,
        currency: str,
    ) -> Payment:
        """Persist a new `pending` payment row (`API_SPEC.md` §8.8).

        Always an insert, never an update — calling the checkout endpoint
        again for the same analysis creates a new row rather than reusing
        an earlier `pending`/`failed` one, per `API_SPEC.md` §8.8 Business
        Rules and `DATABASE.md` §5.5 Notes.

        Args:
            payment_id: Caller-supplied id, overriding the column's
                `gen_random_uuid()` server default (still just an
                application-supplied UUID primary key, not a departure from
                `DATABASE.md` §5.5's schema). The service layer must know
                this id *before* the row exists, to embed it in the Stripe
                Checkout Session's success/cancel redirect URLs — Stripe's
                hosted page carries no other channel back to the frontend
                for it, and TASK-9.8's post-checkout polling step needs it.
        """
        payment = Payment(
            id=payment_id,
            facial_analysis_id=facial_analysis_id,
            provider=provider,
            provider_checkout_session_id=provider_checkout_session_id,
            amount_cents=amount_cents,
            currency=currency,
        )
        self._db.add(payment)
        self._db.flush()
        return payment

    def get_by_id(self, payment_id: uuid.UUID) -> Payment | None:
        """Return the payment with `payment_id`, or `None` if it doesn't exist.

        Ownership is not checked here — that is the service layer's
        responsibility, matching the established pattern in every other
        module's repository (e.g. `analysis/repository.py`). A `payments`
        row has no `user_id` of its own; the service resolves ownership
        via the related `facial_analyses` row.
        """
        return self._db.get(Payment, payment_id)

    def get_by_checkout_session_id(self, provider_checkout_session_id: str) -> Payment | None:
        """Return the payment matching a Stripe checkout session id, or `None`.

        Used exclusively by the webhook handler (TASK-9.4) to resolve an
        incoming event back to the `payments` row it applies to — matches
        `provider_checkout_session_id`'s unique index (`DATABASE.md` §5.5).
        """
        return (
            self._db.query(Payment)
            .filter(Payment.provider_checkout_session_id == provider_checkout_session_id)
            .one_or_none()
        )

    def has_succeeded_payment(self, facial_analysis_id: uuid.UUID) -> bool:
        """Return whether a `succeeded` payment already exists for `facial_analysis_id`.

        Backs the `API_SPEC.md` §8.8 validation rule ("if a `succeeded`
        payment already exists for this analysis, the request is
        rejected") without requiring the caller to know the partial
        unique index exists.
        """
        return (
            self._db.query(Payment)
            .filter(
                Payment.facial_analysis_id == facial_analysis_id,
                Payment.status == "succeeded",
            )
            .first()
            is not None
        )

    def mark_failed(self, payment: Payment) -> Payment:
        """Transition `pending -> failed` (declined card, expired/abandoned checkout).

        Never touches `facial_analyses` — a failed payment leaves the
        analysis in a re-attemptable "pending payment" state
        (`ARCHITECTURE.md` §10), it just doesn't unlock it.
        """
        payment.status = "failed"
        self._db.flush()
        return payment
