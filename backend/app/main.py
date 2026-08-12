"""FastAPI application entrypoint."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from sqlalchemy import text

from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.health import router as health_router
from app.core.logging import configure_logging
from app.core.middleware import register_middleware
from app.db.session import engine
from app.modules.analysis.router import router as analysis_router
from app.modules.capture.router import router as capture_router
from app.modules.payment.router import router as payment_router
from app.modules.questionnaire.router import router as questionnaire_router
from app.modules.report.router import router as report_router
from app.modules.upload.router import router as upload_router
from app.modules.user.router import router as auth_router

settings = get_settings()
configure_logging(settings.log_level)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Fail fast if the database is unreachable at boot (TASK-2.1).

    A full DB-backed health endpoint is built separately in TASK-3.10;
    this is only a minimal boot-time connectivity check.
    """
    # Re-read env on every process start. `.env` edits do not trigger
    # `--reload`, and `get_settings` is process-cached — without this,
    # an updated STRIPE_WEBHOOK_SECRET (from a new `stripe listen`) is
    # ignored until a full restart, which shows up as webhook 401s.
    get_settings.cache_clear()
    boot_settings = get_settings()

    # Re-apply after uvicorn's own logging setup so app INFO logs (webhook,
    # pipeline) actually reach the terminal.
    configure_logging(boot_settings.log_level)
    webhook_tail = (boot_settings.stripe_webhook_secret or "")[-6:] or "(unset)"
    if boot_settings.llm_use_hosted_api:
        llm_label = (
            f"hosted={boot_settings.llm_hosted_model_name} "
            f"base={boot_settings.llm_hosted_api_base_url}"
        )
    else:
        llm_label = f"ollama={boot_settings.llm_model_name} runtime={boot_settings.llm_runtime_url}"
    print(
        f"[AI Facial] Logging ready | {llm_label} webhook_secret=...{webhook_tail}",
        flush=True,
    )
    if boot_settings.llm_use_hosted_api:
        logger.info(
            "LLM config: hosted_api model=%s base=%s (LLM_USE_HOSTED_API=true)",
            boot_settings.llm_hosted_model_name,
            boot_settings.llm_hosted_api_base_url,
        )
    else:
        logger.info(
            "LLM config: ollama_model=%s runtime=%s",
            boot_settings.llm_model_name,
            boot_settings.llm_runtime_url,
        )
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    logger.info("Database connection verified.")
    yield


# Tags declared up front (TASK-3.11) so Swagger UI groups endpoints
# consistently as each module's router is added in later phases.
OPENAPI_TAGS = [
    {"name": "Health", "description": "Operational health/readiness checks."},
    {"name": "Questionnaire", "description": "Branching onboarding questionnaire."},
    {"name": "Upload", "description": "Facial photo upload and validation."},
    {"name": "Analysis", "description": "Computer-vision + AI facial analysis pipeline."},
    {"name": "Capture", "description": "Seven-pose guided capture (Phase 2)."},
    {"name": "Payment", "description": "Stripe checkout and payment status."},
    {"name": "Report", "description": "Report retrieval and PDF download."},
    {"name": "User", "description": "Identity/session and dashboard scoping."},
]

app = FastAPI(
    title="AI Facial Analysis Platform API",
    version="0.1.0",
    lifespan=lifespan,
    openapi_tags=OPENAPI_TAGS,
)

register_middleware(app, settings)
register_exception_handlers(app)

# Domain module routers (Phases 5-11) attach here, per API_SPEC.md §15's
# /api/v1 versioning requirement.
api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(questionnaire_router)
api_v1_router.include_router(upload_router)
api_v1_router.include_router(analysis_router)
api_v1_router.include_router(capture_router)
api_v1_router.include_router(payment_router)
api_v1_router.include_router(report_router)
app.include_router(api_v1_router)

# Deliberately unversioned — an ops/deployment endpoint, not a domain
# resource under the API_SPEC.md §15 contract.
app.include_router(health_router)


@app.get("/")
def read_root() -> dict[str, str]:
    return {"status": "ok"}
