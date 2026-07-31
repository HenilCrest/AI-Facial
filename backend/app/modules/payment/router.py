"""Payment API router — `API_SPEC.md` §8.8-8.10 (TASK-9.3, TASK-9.4, TASK-9.6)."""

import logging
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import BadRequestError, UnauthorizedError
from app.core.logging import pipeline_trace
from app.core.rate_limit import InMemoryRateLimiter, get_checkout_rate_limiter
from app.core.responses import success_response
from app.db.models.user import User
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.schemas import (
    CheckoutCreatedSchema,
    CreateCheckoutRequestSchema,
    PaymentStatusSchema,
)
from app.modules.payment.service import PaymentService
from app.modules.payment.stripe_client import StripeClient
from app.modules.payment.webhook_handler import (
    WebhookHandler,
    WebhookMalformedPayloadError,
    WebhookSignatureError,
)
from app.modules.user.dependencies import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/payments", tags=["Payment"])


def get_stripe_client(settings: Settings = Depends(get_settings)) -> StripeClient:
    """Build a `StripeClient` from the configured secret/signing keys.

    `settings.stripe_secret_key`/`stripe_webhook_secret` stay `None` until
    Open Item #2's external credentials are provisioned (`core/config.py`);
    an empty string is passed through rather than failing app startup, so
    every other module keeps working — only payment endpoints would fail
    at call time in an environment missing these.
    """
    return StripeClient(
        secret_key=settings.stripe_secret_key or "",
        webhook_signing_secret=settings.stripe_webhook_secret or "",
    )


def get_payment_service(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    stripe_client: StripeClient = Depends(get_stripe_client),
) -> PaymentService:
    """Provide a `PaymentService` bound to the request-scoped DB session."""
    return PaymentService(
        payment_repository=PaymentRepository(db),
        analysis_repository=FacialAnalysisRepository(db),
        stripe_client=stripe_client,
        frontend_base_url=settings.frontend_base_url,
        amount_cents=settings.report_unlock_amount_cents,
        currency=settings.report_unlock_currency,
    )


def get_webhook_handler(
    db: Session = Depends(get_db),
    stripe_client: StripeClient = Depends(get_stripe_client),
) -> WebhookHandler:
    """Provide a `WebhookHandler` bound to the request-scoped DB session."""
    return WebhookHandler(
        db=db,
        stripe_client=stripe_client,
        payment_repository=PaymentRepository(db),
        analysis_repository=FacialAnalysisRepository(db),
    )


_shared_checkout_rate_limiter: InMemoryRateLimiter | None = None


def get_checkout_rate_limiter_dependency(
    settings: Settings = Depends(get_settings),
) -> InMemoryRateLimiter:
    """Return the process-wide checkout rate limiter, built once (TASK-9.3).

    Deliberately a singleton, matching `analysis/router.py`'s
    `get_analysis_rate_limiter_dependency` — a fresh limiter per request
    would never accumulate any state, defeating rate limiting entirely.
    """
    global _shared_checkout_rate_limiter
    if _shared_checkout_rate_limiter is None:
        _shared_checkout_rate_limiter = get_checkout_rate_limiter(settings)
    return _shared_checkout_rate_limiter


def check_checkout_rate_limit(
    request: Request,
    limiter: InMemoryRateLimiter = Depends(get_checkout_rate_limiter_dependency),
) -> None:
    """Rate-limit `POST /api/v1/payments/checkout` by caller IP (`ARCHITECTURE.md` §9)."""
    client_key = request.client.host if request.client else "unknown"
    limiter.check(client_key)


@router.post("/checkout", dependencies=[Depends(check_checkout_rate_limit)])
def create_checkout(
    payload: CreateCheckoutRequestSchema,
    user: User = Depends(get_current_user),
    service: PaymentService = Depends(get_payment_service),
) -> dict[str, Any]:
    """`POST /api/v1/payments/checkout` (§8.8) — starts a Stripe Checkout Session."""
    result = service.create_checkout(user.id, payload.facial_analysis_id)
    data = CheckoutCreatedSchema(
        payment_id=result.payment.id,
        checkout_url=result.checkout_url,
        status=result.payment.status,
    )
    return success_response(data.model_dump(mode="json"), "Checkout session created.")


@router.post("/webhook", status_code=status.HTTP_200_OK)
async def receive_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
    handler: WebhookHandler = Depends(get_webhook_handler),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """`POST /api/v1/payments/webhook` (§8.9) — signature-verified, idempotent.

    On a succeeded checkout, unlocks the report and schedules CV + LLM
    generation as a background task (pay-before-generation flow).
    """
    if stripe_signature is None:
        pipeline_trace("[Webhook] 401 missing Stripe-Signature header")
        raise UnauthorizedError("Missing Stripe-Signature header.")

    payload = await request.body()
    pipeline_trace(f"[Webhook] received {len(payload)} bytes — verifying signature…")
    try:
        analysis_id = handler.handle(payload, stripe_signature)
    except WebhookMalformedPayloadError as exc:
        pipeline_trace(f"[Webhook] 400 malformed payload: {exc}")
        raise BadRequestError(str(exc)) from exc
    except WebhookSignatureError as exc:
        # Almost always: STRIPE_WEBHOOK_SECRET in .env does not match the
        # `whsec_...` printed by `stripe listen` (or uvicorn wasn't restarted
        # after updating .env — Settings is cached for the process lifetime).
        pipeline_trace(
            "[Webhook] 401 signature failed — update STRIPE_WEBHOOK_SECRET "
            "to the whsec_ from `stripe listen`, then fully restart uvicorn."
        )
        logger.warning("Webhook signature verification failed: %s", exc)
        raise UnauthorizedError(str(exc)) from exc

    if analysis_id is not None:
        from app.modules.analysis.router import run_pipeline_in_background

        pipeline_trace(
            f"[Pipeline] Scheduling CV+LLM after payment unlock analysis_id={analysis_id}"
        )
        logger.info(
            "Scheduling analysis pipeline after payment unlock analysis_id=%s",
            analysis_id,
        )
        background_tasks.add_task(run_pipeline_in_background, analysis_id, settings)
    else:
        pipeline_trace("[Pipeline] Webhook processed — no analysis pipeline scheduled.")
        logger.info("Webhook processed with no analysis pipeline to schedule.")

    return success_response(None, "Webhook processed.")


@router.get("/{payment_id}")
def get_payment_status(
    payment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    service: PaymentService = Depends(get_payment_service),
) -> dict[str, Any]:
    """`GET /api/v1/payments/{id}` (§8.10) — ownership-scoped status poll."""
    payment = service.get_payment_status(user.id, payment_id)
    data = PaymentStatusSchema.model_validate(payment).model_dump(mode="json")
    return success_response(data, "")
