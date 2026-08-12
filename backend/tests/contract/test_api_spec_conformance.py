"""API contract conformance suite (TASK-12.3).

Verifies the running application against `API_SPEC.md` on two axes:

1. **Shape** — every endpoint in `API_SPEC.md` §7 exists on the real app
   with the documented method and path, and nothing *undocumented* is
   exposed under `/api/v1` (the second half matters as much as the first:
   §7 states explicitly that no admin, chat, image-generation, PayPal or
   email endpoints exist in Phase 1).
2. **Status codes** — every status code documented in each endpoint's §8
   entry is reproduced by an actual request against the app.

`SPEC_STATUS_CODES` below transcribes §8's "HTTP Status Codes" lines
verbatim, and `test_every_documented_status_code_has_a_case` asserts the
case table is exhaustive against it — so the suite fails if `API_SPEC.md`
documents a code no test reproduces, rather than silently under-testing.

This is written to run on every future PR (TASK-12.3's stated deliverable):
adding an endpoint without documenting it, or documenting a status code
without implementing it, breaks this file.
"""

import io
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from PIL import Image
from sqlalchemy.orm import Session

import app.modules.report.router as report_router_module
from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import issue_session_token
from app.core.storage.factory import get_storage_backend
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.payment import Payment
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.analysis.router import (
    get_analysis_rate_limiter_dependency,
    get_analysis_service,
)
from app.modules.analysis.router import router as analysis_router
from app.modules.payment.router import (
    get_checkout_rate_limiter_dependency,
    get_payment_service,
    get_stripe_client,
    get_webhook_handler,
)
from app.modules.payment.router import router as payment_router
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.questionnaire.router import get_questionnaire_service
from app.modules.questionnaire.router import router as questionnaire_router
from app.modules.report.repository import ReportFileRepository
from app.modules.report.router import (
    get_before_after_retry_rate_limiter_dependency,
    get_report_service,
)
from app.modules.report.router import router as report_router
from app.modules.report.service import ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository
from app.modules.upload.router import get_upload_service
from app.modules.upload.router import router as upload_router
from app.modules.upload.validators import MAX_UPLOAD_SIZE_BYTES
from app.modules.user.dependencies import SESSION_COOKIE_NAME
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

TEST_SECRET = "test-session-secret"


# ==========================================================================
# The contract, transcribed from API_SPEC.md
# ==========================================================================

#: `API_SPEC.md` §7 — every endpoint, with the method and path it documents.
SPEC_ENDPOINTS: list[tuple[str, str]] = [
    # Questionnaire (§7 "Questionnaire")
    ("GET", "/api/v1/questionnaire"),
    ("POST", "/api/v1/questionnaire/responses"),
    ("GET", "/api/v1/questionnaire/responses/{id}"),
    # Images (§7 "Images")
    ("POST", "/api/v1/images/upload"),
    ("GET", "/api/v1/images/{id}"),
    # Analysis (§7 "Analysis")
    ("POST", "/api/v1/analysis"),
    ("GET", "/api/v1/analysis/{id}"),
    # Payments (§7 "Payments")
    ("POST", "/api/v1/payments/checkout"),
    ("POST", "/api/v1/payments/webhook"),
    ("GET", "/api/v1/payments/{id}"),
    # Reports (§7 "Reports")
    ("GET", "/api/v1/reports"),
    ("GET", "/api/v1/reports/{id}"),
    ("GET", "/api/v1/reports/{id}/download"),
    ("GET", "/api/v1/reports/{id}/photo"),
    ("GET", "/api/v1/reports/{id}/photo/{feature_key}"),
    # Reports — Phase 10 Before/After (`PHASE2_API_SPEC.md` §20, verbatim
    # per Phase 2's own confirmed-endpoint-copying rule).
    ("GET", "/api/v1/reports/{id}/before-after"),
    ("POST", "/api/v1/reports/{id}/before-after/{feature}/retry"),
]

#: `API_SPEC.md` §8.1-8.15 — each endpoint's documented "HTTP Status Codes".
SPEC_STATUS_CODES: dict[str, set[int]] = {
    "8.1 GET /questionnaire": {200, 500},
    "8.2 POST /questionnaire/responses": {201, 401, 422, 500},
    "8.3 GET /questionnaire/responses/{id}": {200, 401, 403, 404},
    "8.4 POST /images/upload": {201, 401, 413, 415, 422, 500},
    "8.5 GET /images/{id}": {200, 401, 403, 404},
    "8.6 POST /analysis": {202, 401, 404, 409, 422, 429, 500},
    "8.7 GET /analysis/{id}": {200, 401, 403, 404},
    "8.8 POST /payments/checkout": {200, 401, 403, 404, 409, 429, 500},
    "8.9 POST /payments/webhook": {200, 400, 401},
    "8.10 GET /payments/{id}": {200, 401, 403, 404},
    "8.11 GET /reports": {200, 401},
    "8.12 GET /reports/{id}": {200, 401, 403, 404},
    "8.13 GET /reports/{id}/download": {200, 202, 401, 403, 404, 500},
    "8.14 GET /reports/{id}/photo": {200, 401, 403, 404},
    "8.15 GET /reports/{id}/photo/{feature_key}": {200, 401, 403, 404},
    # `PHASE2_API_SPEC.md` §20.2/§20.3. Both endpoints resolve ownership via
    # `ReportService._get_owned_analysis_or_404` — the same uniform
    # anti-enumeration helper every other Report endpoint above uses, which
    # never distinguishes "someone else's report" from "no such report"
    # (`API_SPEC.md` §13, `CLAUDE.md` §14 "No existence leakage"). §20.2/
    # §20.3's own generic "Error Responses: 403, 404" line does not name a
    # code path producing 403 for either endpoint — both explicitly return
    # 200 with a locked-shape body for a not-yet-unlocked report (§20.2's
    # own "Success Response — 200 OK (locked)" example) rather than 403, so
    # no case exists for it here; a genuine future divergence would be
    # caught by `TestCaseTableCompleteness`.
    "20.2 GET /reports/{id}/before-after": {200, 401, 404},
    "20.3 POST /reports/{id}/before-after/{feature}/retry": {200, 202, 401, 404, 409, 429, 500},
}


# ==========================================================================
# Test doubles for the two external systems
# ==========================================================================


@dataclass(frozen=True)
class _CheckoutSession:
    id: str
    url: str


class _FakeStripeObject:
    def __init__(self, **fields: object) -> None:
        self.__dict__.update(fields)


@dataclass(frozen=True)
class _FakeEvent:
    id: str
    type: str
    data: object


class _FakeStripeClient:
    """Issues unique session ids; always verifies the webhook signature."""

    def create_checkout_session(self, **kwargs: Any) -> _CheckoutSession:
        return _CheckoutSession(
            id=f"cs_contract_{uuid.uuid4()}", url="https://checkout.stripe.test/c/pay/x"
        )

    def verify_and_parse_webhook_event(self, payload: bytes, signature_header: str) -> _FakeEvent:
        # References a checkout session no `payments` row matches, so the
        # handler acknowledges (`200`) without unlocking anything — the
        # documented success status without a side effect this suite would
        # then have to unwind.
        return _FakeEvent(
            id="evt_contract",
            type="checkout.session.completed",
            data=_FakeStripeObject(
                object=_FakeStripeObject(id="cs_contract_unknown", payment_intent="pi_x")
            ),
        )


# ==========================================================================
# Fixtures
# ==========================================================================


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    """Nulls every external credential so `backend/.env` cannot leak in."""
    return Settings(
        database_url="unused-in-these-tests",
        session_secret=TEST_SECRET,
        local_storage_root=str(tmp_path),
        frontend_base_url="http://localhost:3001",
        r2_account_id=None,
        r2_access_key_id=None,
        r2_secret_access_key=None,
        r2_images_bucket_name=None,
        r2_reports_bucket_name=None,
        llm_runtime_url=None,
    )


@pytest.fixture()
def app(db_session: Session, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    """The full `/api/v1` surface on one app, matching `main.py`'s wiring."""
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    monkeypatch.setattr(report_router_module, "_run_render_in_background", lambda *a, **k: None)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_stripe_client] = _FakeStripeClient
    application.dependency_overrides[get_analysis_rate_limiter_dependency] = lambda: (
        InMemoryRateLimiter(max_requests=1000, window_seconds=60)
    )
    application.dependency_overrides[get_checkout_rate_limiter_dependency] = lambda: (
        InMemoryRateLimiter(max_requests=1000, window_seconds=60)
    )
    application.dependency_overrides[get_before_after_retry_rate_limiter_dependency] = lambda: (
        InMemoryRateLimiter(max_requests=1000, window_seconds=60)
    )

    for module_router in (
        questionnaire_router,
        upload_router,
        analysis_router,
        payment_router,
        report_router,
    ):
        application.include_router(module_router, prefix="/api/v1")
    return application


def _session_for(app: FastAPI, user_id: uuid.UUID) -> TestClient:
    """A client authenticated as `user_id` via a real signed session token.

    `base_url` is https so the `secure=True` session cookie is retained by
    httpx's jar (`user/dependencies.py::_set_session_cookie`).
    """
    client = TestClient(app, base_url="https://testserver")
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(str(user_id), TEST_SECRET))
    return client


@dataclass
class Ctx:
    """Everything a status-code case needs: clients, seeded ids, and plumbing."""

    app: FastAPI
    db: Session
    settings: Settings
    owner: TestClient
    other: TestClient
    """A different authenticated user — for the `403`/`404` ownership cases."""
    unauthenticated: TestClient
    """Carries a *tampered* session cookie — `get_current_user` rejects it with `401`.

    A *missing* cookie is deliberately not a `401`: `API_SPEC.md` §4 has
    guest-compatible endpoints bootstrap an identity transparently on first
    contact, so an invalid credential is the only thing that produces the
    documented `401` (`user/dependencies.py`).
    """
    owner_id: uuid.UUID
    response_id: uuid.UUID
    image_id: uuid.UUID
    locked_analysis_id: uuid.UUID
    unlocked_analysis_id: uuid.UUID
    payment_id: uuid.UUID
    missing_id: uuid.UUID


def _seed_user(db: Session) -> uuid.UUID:
    user = User()
    db.add(user)
    db.flush()
    return user.id


@pytest.fixture()
def ctx(app: FastAPI, db_session: Session, settings: Settings) -> Ctx:
    owner_id = _seed_user(db_session)
    other_id = _seed_user(db_session)

    response = QuestionnaireResponse(
        user_id=owner_id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    db_session.add(response)
    db_session.flush()

    # A real, storable photo so the `/photo` endpoints can return `200`.
    storage = get_storage_backend(settings, settings.r2_images_bucket_name)
    reference = storage.save(f"images/{owner_id}/contract.jpg", make_synthetic_face_bytes())
    image = UploadedImage(
        user_id=owner_id,
        storage_reference=reference,
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add(image)
    db_session.flush()

    locked = FacialAnalysis(
        user_id=owner_id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="pending",
    )
    unlocked = FacialAnalysis(
        user_id=owner_id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="completed",
        analysis_content={key: {"summary": f"{key} summary."} for key in REQUIRED_FEATURE_KEYS},
    )
    unlocked.is_unlocked = True
    unlocked.unlocked_at = datetime.now(UTC)
    db_session.add_all([locked, unlocked])
    db_session.flush()

    payment = Payment(
        facial_analysis_id=locked.id,
        provider="stripe",
        provider_checkout_session_id=f"cs_seed_{uuid.uuid4()}",
        amount_cents=1999,
        currency="USD",
        status="pending",
    )
    db_session.add(payment)
    db_session.flush()

    tampered = TestClient(app, base_url="https://testserver")
    tampered.cookies.set(SESSION_COOKIE_NAME, "not-a-valid-signed-token")

    return Ctx(
        app=app,
        db=db_session,
        settings=settings,
        owner=_session_for(app, owner_id),
        other=_session_for(app, other_id),
        unauthenticated=tampered,
        owner_id=owner_id,
        response_id=response.id,
        image_id=image.id,
        locked_analysis_id=locked.id,
        unlocked_analysis_id=unlocked.id,
        payment_id=payment.id,
        missing_id=uuid.uuid4(),
    )


# ==========================================================================
# Axis 1 — endpoint shape
# ==========================================================================

#: FastAPI names path params after the handler argument; `API_SPEC.md` §7
#: writes them generically as `{id}`. Normalised so this compares routes,
#: not variable naming. `{feature_key}` is preserved — §7 names it too.
_PARAM_ALIASES = ("{analysis_id}", "{response_id}", "{image_id}", "{payment_id}")


def _normalise(path: str) -> str:
    for param in _PARAM_ALIASES:
        path = path.replace(param, "{id}")
    return path


def _live_routes(app: FastAPI) -> set[tuple[str, str]]:
    """Every (method, path) the app actually serves under `/api/v1`."""
    routes: set[tuple[str, str]] = set()
    for route in app.routes:
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None)
        if not path or not methods or not path.startswith("/api/v1"):
            continue
        for method in methods:
            if method in {"HEAD", "OPTIONS"}:
                continue
            routes.add((method, _normalise(path)))
    return routes


class TestEndpointShape:
    def test_every_documented_endpoint_exists(self, app: FastAPI) -> None:
        """`API_SPEC.md` §7 — each documented method+path is served."""
        missing = sorted(set(SPEC_ENDPOINTS) - _live_routes(app))

        assert not missing, f"Endpoints documented in API_SPEC.md §7 but not served: {missing}"

    def test_no_undocumented_endpoints_are_exposed(self, app: FastAPI) -> None:
        """§7 — no admin, chat, image-generation, PayPal or email endpoints.

        Guards `CLAUDE.md` §18's "never implement Phase 2 features in Phase 1"
        rule at the wire level: a Phase 2 endpoint added early fails here.
        """
        extra = sorted(_live_routes(app) - set(SPEC_ENDPOINTS))

        assert not extra, f"Endpoints served but not documented in API_SPEC.md §7: {extra}"

    def test_the_openapi_schema_documents_the_same_surface(self, app: FastAPI) -> None:
        """The generated OpenAPI schema is the client-facing contract artifact."""
        documented = {
            (method.upper(), _normalise(path))
            for path, operations in app.openapi()["paths"].items()
            for method in operations
            if path.startswith("/api/v1")
        }

        assert documented == set(SPEC_ENDPOINTS)


class TestResponseEnvelope:
    """`API_SPEC.md` §6 — one envelope for every endpoint, success or error."""

    def test_success_responses_use_the_documented_envelope(self, ctx: Ctx) -> None:
        body = ctx.owner.get("/api/v1/questionnaire").json()

        assert body["success"] is True
        assert isinstance(body["message"], str)
        # "`data` is always an object ... never a bare array" (§6).
        assert isinstance(body["data"], dict)

    def test_error_responses_use_the_documented_envelope(self, ctx: Ctx) -> None:
        body = ctx.owner.get(f"/api/v1/reports/{ctx.missing_id}").json()

        assert body["success"] is False
        assert isinstance(body["message"], str)
        # "`errors` is always an array, even when there is exactly one" (§6).
        assert isinstance(body["errors"], list)

    def test_list_endpoints_wrap_their_array_under_a_named_key(self, ctx: Ctx) -> None:
        data = ctx.owner.get("/api/v1/reports").json()["data"]

        assert isinstance(data, dict)
        assert isinstance(data["reports"], list)


# ==========================================================================
# Axis 2 — status codes
# ==========================================================================

_PNG_BUFFER = io.BytesIO()
Image.new("RGB", (400, 400), (200, 180, 160)).save(_PNG_BUFFER, format="PNG")
_PNG_BYTES = _PNG_BUFFER.getvalue()


def _partial_questionnaire_body() -> dict[str, Any]:
    """A structurally valid but *incomplete* submission (`completed: false`).

    Avoids re-deriving the full question path here — completeness
    validation is covered end-to-end in `tests/integration/`.
    """
    return {"responses": {"q_gender": "Female"}, "completed": False}


def _raise_unexpected() -> Any:
    """A dependency that blows up, to reach the generic `500` handler."""
    raise RuntimeError("Simulated unexpected failure.")


def _with_broken_dependency(ctx: Ctx, dependency: Callable[..., Any]) -> TestClient:
    """A client whose app has `dependency` replaced by an exploding one.

    `raise_server_exceptions=False` lets the registered `Exception` handler
    produce the documented `500` envelope instead of the exception
    propagating into the test.
    """
    ctx.app.dependency_overrides[dependency] = _raise_unexpected
    client = TestClient(ctx.app, base_url="https://testserver", raise_server_exceptions=False)
    client.cookies.update(ctx.owner.cookies)
    return client


def _rate_limited_client(ctx: Ctx, dependency: Callable[..., Any]) -> TestClient:
    """A client whose app has `dependency`'s limiter pinned to a single request."""
    exhausted = InMemoryRateLimiter(max_requests=1, window_seconds=60)
    ctx.app.dependency_overrides[dependency] = lambda: exhausted
    client = TestClient(ctx.app, base_url="https://testserver")
    client.cookies.update(ctx.owner.cookies)
    return client


# --- Case helpers needing more than one statement -------------------------


def _analysis_conflict(ctx: Ctx) -> Response:
    """`409` — the referenced questionnaire response was never completed."""
    incomplete = QuestionnaireResponse(
        user_id=ctx.owner_id, responses={"q_gender": "Female"}, completed_at=None
    )
    ctx.db.add(incomplete)
    ctx.db.flush()
    return ctx.owner.post(
        "/api/v1/analysis",
        json={
            "questionnaire_response_id": str(incomplete.id),
            "uploaded_image_id": str(ctx.image_id),
        },
    )


def _analysis_rate_limited(ctx: Ctx) -> Response:
    """`429` — second request inside the window (`ARCHITECTURE.md` §9)."""
    client = _rate_limited_client(ctx, get_analysis_rate_limiter_dependency)
    body = {
        "questionnaire_response_id": str(ctx.response_id),
        "uploaded_image_id": str(ctx.image_id),
    }
    client.post("/api/v1/analysis", json=body)
    return client.post("/api/v1/analysis", json=body)


def _checkout_conflict(ctx: Ctx) -> Response:
    """`409` — this analysis already has a `succeeded` payment."""
    paid = Payment(
        facial_analysis_id=ctx.unlocked_analysis_id,
        provider="stripe",
        provider_checkout_session_id=f"cs_paid_{uuid.uuid4()}",
        amount_cents=1999,
        currency="USD",
        status="succeeded",
        # `ck_payments_webhook_confirmed_at_required_when_succeeded`
        # (`DATABASE.md` §5.5) — a `succeeded` payment must record the
        # webhook that confirmed it, so this cannot be seeded without one.
        webhook_confirmed_at=datetime.now(UTC),
    )
    ctx.db.add(paid)
    ctx.db.flush()
    return ctx.owner.post(
        "/api/v1/payments/checkout", json={"facial_analysis_id": str(ctx.unlocked_analysis_id)}
    )


def _checkout_rate_limited(ctx: Ctx) -> Response:
    client = _rate_limited_client(ctx, get_checkout_rate_limiter_dependency)
    body = {"facial_analysis_id": str(ctx.locked_analysis_id)}
    client.post("/api/v1/payments/checkout", json=body)
    return client.post("/api/v1/payments/checkout", json=body)


def _seed_before_after_analysis(ctx: Ctx, *, status: str) -> tuple[uuid.UUID, str]:
    """Seed a fresh, unlocked Phase 2 analysis with one `before_after_assets`
    row already in `status`, for the retry endpoint's status-code cases
    (`PHASE2_API_SPEC.md` §20.3-§20.4). A dedicated analysis per call, not
    `ctx.unlocked_analysis_id` (a legacy Phase 1 row with no pose capture
    set for `before_after_assets.source_pose_image_id` to reference).
    """
    capture_set = PoseCaptureSet(user_id=ctx.owner_id)
    ctx.db.add(capture_set)
    ctx.db.flush()
    pose_image = PoseImage(
        pose_capture_set_id=capture_set.id,
        pose_type="FRONT_FACE",
        capture_source="upload",
        status="VALID",
        storage_reference="poses/contract-before-after.jpg",
    )
    ctx.db.add(pose_image)
    ctx.db.flush()
    analysis = FacialAnalysis(
        user_id=ctx.owner_id,
        questionnaire_response_id=ctx.response_id,
        pose_capture_set_id=capture_set.id,
        schema_version="phase2-v1",
        status="completed",
    )
    analysis.is_unlocked = True
    analysis.unlocked_at = datetime.now(UTC)
    ctx.db.add(analysis)
    ctx.db.flush()

    repository = BeforeAfterAssetRepository(ctx.db)
    feature = "hair"
    asset = repository.start_attempt(analysis.id, ctx.owner_id, feature, pose_image.id)
    if status == "failed":
        repository.mark_failed(asset, failure_reason="contract-test seed")
    ctx.db.flush()
    return analysis.id, feature


def _before_after_retry_failed(ctx: Ctx) -> Response:
    """`202` — a genuine retry from a `failed` attempt (§20.4)."""
    analysis_id, feature = _seed_before_after_analysis(ctx, status="failed")
    return ctx.owner.post(f"/api/v1/reports/{analysis_id}/before-after/{feature}/retry")


def _before_after_retry_generating(ctx: Ctx) -> Response:
    """`200` — idempotent no-op against an already-`generating` attempt (§20.3)."""
    analysis_id, feature = _seed_before_after_analysis(ctx, status="generating")
    return ctx.owner.post(f"/api/v1/reports/{analysis_id}/before-after/{feature}/retry")


def _before_after_retry_rate_limited(ctx: Ctx) -> Response:
    analysis_id, feature = _seed_before_after_analysis(ctx, status="failed")
    client = _rate_limited_client(ctx, get_before_after_retry_rate_limiter_dependency)
    path = f"/api/v1/reports/{analysis_id}/before-after/{feature}/retry"
    client.post(path)
    return client.post(path)


def _webhook_malformed(ctx: Ctx) -> Response:
    """`400` — the payload does not parse (`API_SPEC.md` §8.9)."""
    from app.modules.payment.webhook_handler import WebhookMalformedPayloadError

    class _MalformedRejectingHandler:
        def handle(self, payload: bytes, signature: str) -> None:
            raise WebhookMalformedPayloadError("Invalid payload")

    ctx.app.dependency_overrides[get_webhook_handler] = _MalformedRejectingHandler
    return ctx.owner.post(
        "/api/v1/payments/webhook",
        content=b"not json",
        headers={"Stripe-Signature": "t=1,v1=x"},
    )


def _download_ready(ctx: Ctx) -> Response:
    """`200` — render the PDF first, then fetch it.

    The render is invoked directly rather than via the background task for
    the usual reason: that callback opens its own `SessionLocal()`, which
    cannot see this test's open transaction.
    """
    ctx.owner.get(f"/api/v1/reports/{ctx.unlocked_analysis_id}/download")  # creates the pending row
    report_file = ReportFileRepository(ctx.db).get_latest(ctx.unlocked_analysis_id)
    assert report_file is not None
    ReportService(
        analysis_repository=FacialAnalysisRepository(ctx.db),
        report_file_repository=ReportFileRepository(ctx.db),
        storage=ReportStorage(
            get_storage_backend(ctx.settings, ctx.settings.r2_reports_bucket_name)
        ),
        image_repository=UploadedImageRepository(ctx.db),
        image_storage=get_storage_backend(ctx.settings, ctx.settings.r2_images_bucket_name),
        questionnaire_repository=QuestionnaireRepository(ctx.db),
        enrichment_client=None,
    ).render_and_store(report_file.id, ctx.unlocked_analysis_id)
    return ctx.owner.get(f"/api/v1/reports/{ctx.unlocked_analysis_id}/download")


# Each case: (endpoint key, expected status, request callable).
# `endpoint key` must match a key of SPEC_STATUS_CODES — enforced below.
STATUS_CASES: list[tuple[str, int, Callable[[Ctx], Response]]] = [
    # --- 8.1 GET /questionnaire ------------------------------------------
    ("8.1 GET /questionnaire", 200, lambda c: c.owner.get("/api/v1/questionnaire")),
    (
        "8.1 GET /questionnaire",
        500,
        lambda c: _with_broken_dependency(c, get_questionnaire_service).get(
            "/api/v1/questionnaire"
        ),
    ),
    # --- 8.2 POST /questionnaire/responses -------------------------------
    (
        "8.2 POST /questionnaire/responses",
        201,
        lambda c: c.owner.post(
            "/api/v1/questionnaire/responses", json=_partial_questionnaire_body()
        ),
    ),
    (
        "8.2 POST /questionnaire/responses",
        401,
        lambda c: c.unauthenticated.post(
            "/api/v1/questionnaire/responses", json=_partial_questionnaire_body()
        ),
    ),
    (
        "8.2 POST /questionnaire/responses",
        422,
        # `responses` is required by the request schema.
        lambda c: c.owner.post("/api/v1/questionnaire/responses", json={"completed": True}),
    ),
    (
        "8.2 POST /questionnaire/responses",
        500,
        lambda c: _with_broken_dependency(c, get_questionnaire_service).post(
            "/api/v1/questionnaire/responses", json=_partial_questionnaire_body()
        ),
    ),
    # --- 8.3 GET /questionnaire/responses/{id} ---------------------------
    (
        "8.3 GET /questionnaire/responses/{id}",
        200,
        lambda c: c.owner.get(f"/api/v1/questionnaire/responses/{c.response_id}"),
    ),
    (
        "8.3 GET /questionnaire/responses/{id}",
        401,
        lambda c: c.unauthenticated.get(f"/api/v1/questionnaire/responses/{c.response_id}"),
    ),
    (
        "8.3 GET /questionnaire/responses/{id}",
        403,
        lambda c: c.other.get(f"/api/v1/questionnaire/responses/{c.response_id}"),
    ),
    (
        "8.3 GET /questionnaire/responses/{id}",
        404,
        lambda c: c.owner.get(f"/api/v1/questionnaire/responses/{c.missing_id}"),
    ),
    # --- 8.4 POST /images/upload -----------------------------------------
    (
        "8.4 POST /images/upload",
        201,
        # _PNG_BYTES is a blank, faceless image — unsuitable here since the
        # real upload pipeline validates face detection before returning 201.
        # make_synthetic_face_bytes() encodes as JPEG, so declare it as such.
        lambda c: c.owner.post(
            "/api/v1/images/upload",
            files={"file": ("f.jpg", make_synthetic_face_bytes(), "image/jpeg")},
        ),
    ),
    (
        "8.4 POST /images/upload",
        401,
        lambda c: c.unauthenticated.post(
            "/api/v1/images/upload", files={"file": ("f.png", _PNG_BYTES, "image/png")}
        ),
    ),
    (
        "8.4 POST /images/upload",
        413,
        lambda c: c.owner.post(
            "/api/v1/images/upload",
            files={"file": ("big.png", b"\x00" * (MAX_UPLOAD_SIZE_BYTES + 1), "image/png")},
        ),
    ),
    (
        "8.4 POST /images/upload",
        415,
        lambda c: c.owner.post(
            "/api/v1/images/upload",
            files={"file": ("doc.pdf", b"%PDF-1.4 not an image", "application/pdf")},
        ),
    ),
    (
        "8.4 POST /images/upload",
        422,
        # Declared as a supported type, but the bytes are not a decodable image.
        lambda c: c.owner.post(
            "/api/v1/images/upload",
            files={"file": ("fake.png", b"definitely not an image", "image/png")},
        ),
    ),
    (
        "8.4 POST /images/upload",
        500,
        lambda c: _with_broken_dependency(c, get_upload_service).post(
            "/api/v1/images/upload", files={"file": ("f.png", _PNG_BYTES, "image/png")}
        ),
    ),
    # --- 8.5 GET /images/{id} --------------------------------------------
    ("8.5 GET /images/{id}", 200, lambda c: c.owner.get(f"/api/v1/images/{c.image_id}")),
    ("8.5 GET /images/{id}", 401, lambda c: c.unauthenticated.get(f"/api/v1/images/{c.image_id}")),
    ("8.5 GET /images/{id}", 403, lambda c: c.other.get(f"/api/v1/images/{c.image_id}")),
    ("8.5 GET /images/{id}", 404, lambda c: c.owner.get(f"/api/v1/images/{c.missing_id}")),
    # --- 8.6 POST /analysis ----------------------------------------------
    (
        "8.6 POST /analysis",
        202,
        lambda c: c.owner.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(c.response_id),
                "uploaded_image_id": str(c.image_id),
            },
        ),
    ),
    (
        "8.6 POST /analysis",
        401,
        lambda c: c.unauthenticated.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(c.response_id),
                "uploaded_image_id": str(c.image_id),
            },
        ),
    ),
    (
        "8.6 POST /analysis",
        404,
        lambda c: c.owner.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(c.missing_id),
                "uploaded_image_id": str(c.image_id),
            },
        ),
    ),
    ("8.6 POST /analysis", 409, _analysis_conflict),
    (
        "8.6 POST /analysis",
        422,
        lambda c: c.owner.post("/api/v1/analysis", json={"uploaded_image_id": str(c.image_id)}),
    ),
    ("8.6 POST /analysis", 429, _analysis_rate_limited),
    (
        "8.6 POST /analysis",
        500,
        lambda c: _with_broken_dependency(c, get_analysis_service).post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(c.response_id),
                "uploaded_image_id": str(c.image_id),
            },
        ),
    ),
    # --- 8.7 GET /analysis/{id} ------------------------------------------
    (
        "8.7 GET /analysis/{id}",
        200,
        lambda c: c.owner.get(f"/api/v1/analysis/{c.locked_analysis_id}"),
    ),
    (
        "8.7 GET /analysis/{id}",
        401,
        lambda c: c.unauthenticated.get(f"/api/v1/analysis/{c.locked_analysis_id}"),
    ),
    (
        "8.7 GET /analysis/{id}",
        403,
        lambda c: c.other.get(f"/api/v1/analysis/{c.locked_analysis_id}"),
    ),
    ("8.7 GET /analysis/{id}", 404, lambda c: c.owner.get(f"/api/v1/analysis/{c.missing_id}")),
    # --- 8.8 POST /payments/checkout -------------------------------------
    (
        "8.8 POST /payments/checkout",
        200,
        lambda c: c.owner.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(c.locked_analysis_id)}
        ),
    ),
    (
        "8.8 POST /payments/checkout",
        401,
        lambda c: c.unauthenticated.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(c.locked_analysis_id)}
        ),
    ),
    (
        "8.8 POST /payments/checkout",
        403,
        lambda c: c.other.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(c.locked_analysis_id)}
        ),
    ),
    (
        "8.8 POST /payments/checkout",
        404,
        lambda c: c.owner.post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(c.missing_id)}
        ),
    ),
    ("8.8 POST /payments/checkout", 409, _checkout_conflict),
    ("8.8 POST /payments/checkout", 429, _checkout_rate_limited),
    (
        "8.8 POST /payments/checkout",
        500,
        lambda c: _with_broken_dependency(c, get_payment_service).post(
            "/api/v1/payments/checkout", json={"facial_analysis_id": str(c.locked_analysis_id)}
        ),
    ),
    # --- 8.9 POST /payments/webhook --------------------------------------
    (
        "8.9 POST /payments/webhook",
        200,
        lambda c: c.owner.post(
            "/api/v1/payments/webhook",
            content=b"{}",
            headers={"Stripe-Signature": "t=1,v1=accepted-by-the-stub"},
        ),
    ),
    ("8.9 POST /payments/webhook", 400, _webhook_malformed),
    (
        "8.9 POST /payments/webhook",
        401,
        # `CLAUDE.md` §14: a payload with no signature header is never processed.
        lambda c: c.owner.post("/api/v1/payments/webhook", content=b"{}"),
    ),
    # --- 8.10 GET /payments/{id} -----------------------------------------
    ("8.10 GET /payments/{id}", 200, lambda c: c.owner.get(f"/api/v1/payments/{c.payment_id}")),
    (
        "8.10 GET /payments/{id}",
        401,
        lambda c: c.unauthenticated.get(f"/api/v1/payments/{c.payment_id}"),
    ),
    ("8.10 GET /payments/{id}", 403, lambda c: c.other.get(f"/api/v1/payments/{c.payment_id}")),
    ("8.10 GET /payments/{id}", 404, lambda c: c.owner.get(f"/api/v1/payments/{c.missing_id}")),
    # --- 8.11 GET /reports -----------------------------------------------
    ("8.11 GET /reports", 200, lambda c: c.owner.get("/api/v1/reports")),
    ("8.11 GET /reports", 401, lambda c: c.unauthenticated.get("/api/v1/reports")),
    # --- 8.12 GET /reports/{id} ------------------------------------------
    (
        "8.12 GET /reports/{id}",
        200,
        lambda c: c.owner.get(f"/api/v1/reports/{c.unlocked_analysis_id}"),
    ),
    (
        "8.12 GET /reports/{id}",
        401,
        lambda c: c.unauthenticated.get(f"/api/v1/reports/{c.unlocked_analysis_id}"),
    ),
    # §13 deliberately makes a non-owner indistinguishable from a missing
    # report on this endpoint, so its `403` is the *locked-state* one from
    # §13's own state table, raised by the gated `/download` sub-resource.
    # See `TestAntiEnumeration` for the rule this trades against.
    (
        "8.12 GET /reports/{id}",
        403,
        lambda c: c.owner.get(f"/api/v1/reports/{c.locked_analysis_id}/download"),
    ),
    ("8.12 GET /reports/{id}", 404, lambda c: c.owner.get(f"/api/v1/reports/{c.missing_id}")),
    # --- 8.13 GET /reports/{id}/download ---------------------------------
    ("8.13 GET /reports/{id}/download", 200, _download_ready),
    (
        "8.13 GET /reports/{id}/download",
        202,
        lambda c: c.owner.get(f"/api/v1/reports/{c.unlocked_analysis_id}/download"),
    ),
    (
        "8.13 GET /reports/{id}/download",
        401,
        lambda c: c.unauthenticated.get(f"/api/v1/reports/{c.unlocked_analysis_id}/download"),
    ),
    (
        "8.13 GET /reports/{id}/download",
        403,
        lambda c: c.owner.get(f"/api/v1/reports/{c.locked_analysis_id}/download"),
    ),
    (
        "8.13 GET /reports/{id}/download",
        404,
        lambda c: c.owner.get(f"/api/v1/reports/{c.missing_id}/download"),
    ),
    (
        "8.13 GET /reports/{id}/download",
        500,
        lambda c: _with_broken_dependency(c, get_report_service).get(
            f"/api/v1/reports/{c.unlocked_analysis_id}/download"
        ),
    ),
    # --- 8.14 GET /reports/{id}/photo ------------------------------------
    (
        "8.14 GET /reports/{id}/photo",
        200,
        lambda c: c.owner.get(f"/api/v1/reports/{c.unlocked_analysis_id}/photo"),
    ),
    (
        "8.14 GET /reports/{id}/photo",
        401,
        lambda c: c.unauthenticated.get(f"/api/v1/reports/{c.unlocked_analysis_id}/photo"),
    ),
    (
        "8.14 GET /reports/{id}/photo",
        403,
        lambda c: c.owner.get(f"/api/v1/reports/{c.locked_analysis_id}/photo"),
    ),
    (
        "8.14 GET /reports/{id}/photo",
        404,
        lambda c: c.owner.get(f"/api/v1/reports/{c.missing_id}/photo"),
    ),
    # --- 8.15 GET /reports/{id}/photo/{feature_key} ----------------------
    (
        "8.15 GET /reports/{id}/photo/{feature_key}",
        200,
        lambda c: c.owner.get(f"/api/v1/reports/{c.unlocked_analysis_id}/photo/eyes"),
    ),
    (
        "8.15 GET /reports/{id}/photo/{feature_key}",
        401,
        lambda c: c.unauthenticated.get(f"/api/v1/reports/{c.unlocked_analysis_id}/photo/eyes"),
    ),
    (
        "8.15 GET /reports/{id}/photo/{feature_key}",
        403,
        lambda c: c.owner.get(f"/api/v1/reports/{c.locked_analysis_id}/photo/eyes"),
    ),
    (
        "8.15 GET /reports/{id}/photo/{feature_key}",
        404,
        # An unrecognised feature area, per `report/service.py`.
        lambda c: c.owner.get(f"/api/v1/reports/{c.unlocked_analysis_id}/photo/not_a_feature"),
    ),
    # --- 20.2 GET /reports/{id}/before-after ------------------------------
    (
        "20.2 GET /reports/{id}/before-after",
        200,
        lambda c: c.owner.get(f"/api/v1/reports/{c.unlocked_analysis_id}/before-after"),
    ),
    (
        "20.2 GET /reports/{id}/before-after",
        401,
        lambda c: c.unauthenticated.get(f"/api/v1/reports/{c.unlocked_analysis_id}/before-after"),
    ),
    (
        "20.2 GET /reports/{id}/before-after",
        404,
        lambda c: c.owner.get(f"/api/v1/reports/{c.missing_id}/before-after"),
    ),
    # --- 20.3 POST /reports/{id}/before-after/{feature}/retry -------------
    ("20.3 POST /reports/{id}/before-after/{feature}/retry", 202, _before_after_retry_failed),
    ("20.3 POST /reports/{id}/before-after/{feature}/retry", 200, _before_after_retry_generating),
    (
        "20.3 POST /reports/{id}/before-after/{feature}/retry",
        401,
        lambda c: c.unauthenticated.post(
            f"/api/v1/reports/{c.unlocked_analysis_id}/before-after/hair/retry"
        ),
    ),
    (
        "20.3 POST /reports/{id}/before-after/{feature}/retry",
        404,
        lambda c: c.owner.post(f"/api/v1/reports/{c.missing_id}/before-after/hair/retry"),
    ),
    (
        "20.3 POST /reports/{id}/before-after/{feature}/retry",
        409,
        # No prior attempt at all for this feature — not in `failed` state.
        lambda c: c.owner.post(f"/api/v1/reports/{c.unlocked_analysis_id}/before-after/hair/retry"),
    ),
    ("20.3 POST /reports/{id}/before-after/{feature}/retry", 429, _before_after_retry_rate_limited),
    (
        "20.3 POST /reports/{id}/before-after/{feature}/retry",
        500,
        lambda c: _with_broken_dependency(c, get_report_service).post(
            f"/api/v1/reports/{c.unlocked_analysis_id}/before-after/hair/retry"
        ),
    ),
]


@pytest.mark.parametrize(
    ("endpoint", "expected_status", "make_request"),
    STATUS_CASES,
    ids=[f"{endpoint} -> {status}" for endpoint, status, _ in STATUS_CASES],
)
def test_documented_status_code_is_reproducible(
    ctx: Ctx, endpoint: str, expected_status: int, make_request: Callable[[Ctx], Response]
) -> None:
    """Each `API_SPEC.md` §8 status code, reproduced against the real app."""
    response = make_request(ctx)

    assert response.status_code == expected_status, (
        f"{endpoint}: expected {expected_status}, got {response.status_code} "
        f"— {response.text[:300]}"
    )


class TestCaseTableCompleteness:
    """Meta-tests keeping `STATUS_CASES` honest against `SPEC_STATUS_CODES`."""

    def test_every_documented_status_code_has_a_case(self) -> None:
        """TASK-12.3's acceptance criterion, enforced mechanically."""
        covered: dict[str, set[int]] = {}
        for endpoint, status, _ in STATUS_CASES:
            covered.setdefault(endpoint, set()).add(status)

        gaps = {
            endpoint: sorted(codes - covered.get(endpoint, set()))
            for endpoint, codes in SPEC_STATUS_CODES.items()
            if codes - covered.get(endpoint, set())
        }

        assert not gaps, f"Documented status codes with no reproducing test: {gaps}"

    def test_no_case_claims_an_undocumented_status_code(self) -> None:
        """A case asserting a code §8 never documents means one of them is wrong."""
        extras = {
            endpoint: sorted({s for e, s, _ in STATUS_CASES if e == endpoint} - codes)
            for endpoint, codes in SPEC_STATUS_CODES.items()
            if {s for e, s, _ in STATUS_CASES if e == endpoint} - codes
        }

        assert not extras, f"Cases asserting codes not in API_SPEC.md §8: {extras}"

    def test_every_case_names_a_known_endpoint(self) -> None:
        unknown = sorted({e for e, _, _ in STATUS_CASES} - set(SPEC_STATUS_CODES))

        assert not unknown, f"Cases referencing endpoints absent from SPEC_STATUS_CODES: {unknown}"

    def test_the_endpoint_tables_agree_with_each_other(self) -> None:
        """§7's endpoint list and §8's per-endpoint entries describe the same API."""
        assert len(SPEC_STATUS_CODES) == len(SPEC_ENDPOINTS)


class TestAntiEnumeration:
    """`API_SPEC.md` §13 — report ownership must not leak through status codes."""

    @pytest.mark.parametrize("path_suffix", ["", "/download", "/photo", "/photo/eyes"])
    def test_a_non_owner_cannot_be_distinguished_from_a_missing_report(
        self, ctx: Ctx, path_suffix: str
    ) -> None:
        """Another user's report responds identically to one that doesn't exist.

        §13: "A report belonging to another user returns `403`/`404`
        identically to a nonexistent report" — so a real, someone-else-owned
        id and a random id must match in both status and body.
        """
        others = ctx.other.get(f"/api/v1/reports/{ctx.unlocked_analysis_id}{path_suffix}")
        nonexistent = ctx.other.get(f"/api/v1/reports/{ctx.missing_id}{path_suffix}")

        assert others.status_code == nonexistent.status_code
        assert others.json() == nonexistent.json()
