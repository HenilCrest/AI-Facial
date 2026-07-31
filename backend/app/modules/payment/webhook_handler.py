"""Stripe webhook handler (TASK-9.4) — the sole HTTP entry point permitted to
trigger a report unlock (`API_SPEC.md` §8.9, `ARCHITECTURE.md` §10).

Never raises for a business-level "nothing to apply" outcome — an unmatched
event (no corresponding `payments` row) or an already-applied duplicate
delivery are both logged and acknowledged rather than erroring loudly, since
Stripe retries delivery on any non-2xx response (`API_SPEC.md` §8.9 Business
Rules). Only payload/signature problems raise, so the router can map them to
`400`/`401` without processing anything further.
"""

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.logging import pipeline_trace
from app.db.models.payment import Payment
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.stripe_client import (
    StripeClient,
    StripeMalformedPayloadError,
    StripeSignatureVerificationError,
)
from app.modules.payment.unlock import unlock_report

logger = logging.getLogger(__name__)

# Card payments (the only method offered, per ARCHITECTURE.md §4.7/§8) settle
# synchronously, so `checkout.session.completed` is a reliable success
# signal on its own — no separate `payment_intent.succeeded` handling is
# needed for this phase's scope.
_SUCCESS_EVENT_TYPES = {"checkout.session.completed"}
_FAILURE_EVENT_TYPES = {"checkout.session.expired"}


class WebhookMalformedPayloadError(Exception):
    """The payload could not be parsed (`API_SPEC.md` §8.9 -> `400`)."""


class WebhookSignatureError(Exception):
    """The `Stripe-Signature` header did not verify (`API_SPEC.md` §8.9 -> `401`)."""


class WebhookHandler:
    """Verifies, resolves, and applies a single Stripe webhook event."""

    def __init__(
        self,
        db: Session,
        stripe_client: StripeClient,
        payment_repository: PaymentRepository,
        analysis_repository: FacialAnalysisRepository,
    ) -> None:
        # Held directly (rather than reaching into the repositories'
        # private session) only so `unlock_report` can manage its own
        # explicit commit/rollback boundary — see `unlock.py`'s docstring.
        self._db = db
        self._stripe_client = stripe_client
        self._payment_repository = payment_repository
        self._analysis_repository = analysis_repository

    def handle(self, payload: bytes, signature_header: str) -> UUID | None:
        """Verify `payload` and apply the event it carries, if any action is needed.

        Returns:
            The `facial_analysis_id` that should start report generation after
            a successful unlock, or `None` when no pipeline should run
            (unknown session, duplicate, failure, unhandled event type).

        Raises:
            WebhookMalformedPayloadError: `payload` isn't valid JSON.
            WebhookSignatureError: The signature doesn't verify against the
                configured webhook signing secret.
        """
        try:
            event = self._stripe_client.verify_and_parse_webhook_event(payload, signature_header)
        except StripeMalformedPayloadError as exc:
            raise WebhookMalformedPayloadError(str(exc)) from exc
        except StripeSignatureVerificationError as exc:
            raise WebhookSignatureError(str(exc)) from exc

        pipeline_trace(f"[Webhook] event type={event.type} id={event.id}")
        logger.info("Webhook event type=%s id=%s", event.type, event.id)

        # Only Checkout Session events carry a `cs_...` id we store on
        # `payments.provider_checkout_session_id`. Other Stripe events
        # (payment_intent.*, charge.*) use different object ids — looking
        # them up as checkout sessions always misses and is noisy.
        if event.type not in _SUCCESS_EVENT_TYPES | _FAILURE_EVENT_TYPES:
            pipeline_trace(
                f"[Webhook] ignoring unhandled type={event.type} (no unlock/generation)"
            )
            logger.info(
                "Webhook event %s (type=%s) is not handled by this integration; acknowledging.",
                event.id,
                event.type,
            )
            return None

        session_object = event.data.object
        checkout_session_id = session_object.id

        payment = self._payment_repository.get_by_checkout_session_id(checkout_session_id)
        if payment is None:
            pipeline_trace(
                f"[Webhook] no payment row for checkout session {checkout_session_id} "
                f"(type={event.type}) — acknowledging without unlock"
            )
            logger.warning(
                "Webhook event %s (type=%s) references unknown checkout session %s; "
                "acknowledging without action.",
                event.id,
                event.type,
                checkout_session_id,
            )
            return None

        if payment.status == "succeeded":
            pipeline_trace(
                f"[Webhook] duplicate for already-succeeded payment {payment.id} — "
                "not re-running generation"
            )
            logger.info(
                "Webhook event %s is a duplicate delivery for already-succeeded payment %s; "
                "acknowledging without reapplying.",
                event.id,
                payment.id,
            )
            return None

        if event.type in _SUCCESS_EVENT_TYPES:
            return self._apply_success(event.id, payment, session_object)
        if event.type in _FAILURE_EVENT_TYPES:
            self._payment_repository.mark_failed(payment)
            pipeline_trace(f"[Webhook] marked payment {payment.id} failed (type={event.type})")
            return None

        # Unreachable: the guard above already returned for any type outside
        # `_SUCCESS_EVENT_TYPES | _FAILURE_EVENT_TYPES`, so one of the two
        # branches always matches. Kept as a defensive total-return rather
        # than falling off the end implicitly, and excluded from coverage so
        # it does not read as an untested branch (TASK-12.1).
        return None  # pragma: no cover

    def _apply_success(
        self, event_id: str, payment: Payment, session_object: Any
    ) -> UUID | None:
        analysis = self._analysis_repository.get_by_id(payment.facial_analysis_id)
        if analysis is None:
            # facial_analyses is a RESTRICT-on-delete FK target of payments
            # (DATABASE.md §5.5), so this row cannot have been deleted out
            # from under an existing payment — defensive only. Mark the
            # payment failed rather than leaving it `pending` forever with
            # no failure transition and no recovery path (`ARCHITECTURE.md`
            # §10: no ambiguous payment state).
            logger.error(
                "Payment %s references missing facial_analysis %s; cannot unlock. "
                "Marking payment failed.",
                payment.id,
                payment.facial_analysis_id,
            )
            self._payment_repository.mark_failed(payment)
            return None

        payment_intent_id = getattr(session_object, "payment_intent", None)
        if payment_intent_id:
            payment.provider_payment_intent_id = payment_intent_id

        unlock_report(self._db, payment, analysis, datetime.now(UTC))
        logger.info(
            "Webhook event %s: payment %s succeeded, analysis unlocked; "
            "report generation will start next.",
            event_id,
            payment.id,
        )
        return analysis.id
