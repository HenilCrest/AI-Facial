"""Project-wide cross-user access and secrets-exposure tests (TASK-12.6).

Extends TASK-10.8's report-only ownership tests across **every**
ownership-scoped resource. `API_SPEC.md` §14 requires ownership to be
"enforced uniformly across `questionnaire_responses`, `uploaded_images`,
`facial_analyses`, `payments`, and `report_files`" — uniformly is the word
this file tests, by driving the same attacks at all five rather than
trusting that a rule proven for one holds for the rest.

Two acceptance criteria from TASK-12.6 are enforced here:

1. **No endpoint returns another user's data under any tested condition.**
2. **No secret** (Stripe key, DB credential, session secret) appears in a
   client-visible payload.

The `ENDPOINTS` table below is the point: it enumerates every
ownership-scoped endpoint once, and each attack is parametrized over all of
them. Adding an endpoint without adding it there is caught by
`test_every_ownership_scoped_endpoint_is_listed`.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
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
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.router import get_analysis_rate_limiter_dependency
from app.modules.analysis.router import router as analysis_router
from app.modules.payment.router import get_checkout_rate_limiter_dependency
from app.modules.payment.router import router as payment_router
from app.modules.questionnaire.router import router as questionnaire_router
from app.modules.report.router import router as report_router
from app.modules.upload.router import router as upload_router
from app.modules.user.dependencies import SESSION_COOKIE_NAME
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

TEST_SECRET = "test-session-secret"

#: Deliberately distinctive so a substring search for them in a response
#: body is meaningful. Shaped like the real thing, but never real
#: (`CLAUDE.md` §14).
FAKE_STRIPE_SECRET_KEY = "sk_test_LEAKCANARY_stripe_secret_key_value"
FAKE_STRIPE_WEBHOOK_SECRET = "whsec_LEAKCANARY_webhook_signing_secret"
FAKE_DATABASE_URL = "postgresql://leakcanary_user:LEAKCANARY_db_password@db.internal:5432/prod"

SECRET_CANARIES = (
    FAKE_STRIPE_SECRET_KEY,
    FAKE_STRIPE_WEBHOOK_SECRET,
    FAKE_DATABASE_URL,
    "LEAKCANARY_db_password",
    TEST_SECRET,
)


@dataclass(frozen=True)
class OwnedEndpoint:
    """One ownership-scoped endpoint, and how to address the victim's resource."""

    label: str
    method: str
    template: str
    """`{id}` is substituted with the victim's resource id."""
    resource: str
    """Which seeded id fills `{id}`."""


#: Every endpoint that reads a user-owned resource. `POST` endpoints that
#: only *create* rows are excluded — they cannot return another user's data
#: because they take no id (the two that do reference ids,
#: `POST /analysis` and `POST /payments/checkout`, are covered separately in
#: `TestCrossUserWritesAreRejected`).
ENDPOINTS: list[OwnedEndpoint] = [
    OwnedEndpoint(
        "questionnaire response",
        "GET",
        "/api/v1/questionnaire/responses/{id}",
        "response_id",
    ),
    OwnedEndpoint("uploaded image", "GET", "/api/v1/images/{id}", "image_id"),
    OwnedEndpoint("analysis status", "GET", "/api/v1/analysis/{id}", "analysis_id"),
    OwnedEndpoint("payment status", "GET", "/api/v1/payments/{id}", "payment_id"),
    OwnedEndpoint("report detail", "GET", "/api/v1/reports/{id}", "analysis_id"),
    OwnedEndpoint("report PDF", "GET", "/api/v1/reports/{id}/download", "analysis_id"),
    OwnedEndpoint("report photo", "GET", "/api/v1/reports/{id}/photo", "analysis_id"),
    OwnedEndpoint(
        "report feature crop", "GET", "/api/v1/reports/{id}/photo/eyes", "analysis_id"
    ),
]


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    """Carries canary secrets, so any leak into a response body is detectable."""
    return Settings(
        database_url=FAKE_DATABASE_URL,
        session_secret=TEST_SECRET,
        stripe_secret_key=FAKE_STRIPE_SECRET_KEY,
        stripe_webhook_secret=FAKE_STRIPE_WEBHOOK_SECRET,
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
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    monkeypatch.setattr(report_router_module, "_run_render_in_background", lambda *a, **k: None)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_analysis_rate_limiter_dependency] = lambda: (
        InMemoryRateLimiter(max_requests=1000, window_seconds=60)
    )
    application.dependency_overrides[get_checkout_rate_limiter_dependency] = lambda: (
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


@dataclass
class Victim:
    """A fully-populated user whose resources the attacker will try to reach."""

    user_id: uuid.UUID
    response_id: uuid.UUID
    image_id: uuid.UUID
    analysis_id: uuid.UUID
    payment_id: uuid.UUID
    #: Text that appears in the victim's report and nowhere else.
    canary: str


@pytest.fixture()
def victim(db_session: Session, settings: Settings) -> Victim:
    """An *unlocked, completed* analysis — the most sensitive possible state.

    Locked resources are trivially uninformative; testing against a fully
    generated, paid-for report is what proves content cannot leak.
    """
    user = User()
    db_session.add(user)
    db_session.flush()

    response = QuestionnaireResponse(
        user_id=user.id,
        responses={"q_gender": "Female", "q_notes": "VICTIM_QUESTIONNAIRE_CANARY"},
        completed_at=datetime.now(UTC),
    )
    db_session.add(response)
    db_session.flush()

    storage = get_storage_backend(settings, settings.r2_images_bucket_name)
    reference = storage.save(f"images/{user.id}/victim.jpg", make_synthetic_face_bytes())
    image = UploadedImage(
        user_id=user.id,
        storage_reference=reference,
        mime_type="image/jpeg",
        file_size_bytes=2048,
        validation_status="valid",
    )
    db_session.add(image)
    db_session.flush()

    canary = "VICTIM_ANALYSIS_CONTENT_CANARY"
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="completed",
        analysis_content={
            key: {"summary": f"{canary} for {key}."} for key in REQUIRED_FEATURE_KEYS
        },
    )
    analysis.is_unlocked = True
    analysis.unlocked_at = datetime.now(UTC)
    db_session.add(analysis)
    db_session.flush()

    payment = Payment(
        facial_analysis_id=analysis.id,
        provider="stripe",
        provider_checkout_session_id=f"cs_victim_{uuid.uuid4()}",
        amount_cents=1999,
        currency="USD",
        status="succeeded",
        webhook_confirmed_at=datetime.now(UTC),
    )
    db_session.add(payment)
    db_session.flush()

    return Victim(
        user_id=user.id,
        response_id=response.id,
        image_id=image.id,
        analysis_id=analysis.id,
        payment_id=payment.id,
        canary=canary,
    )


def _client_for(app: FastAPI, user_id: uuid.UUID) -> TestClient:
    client = TestClient(app, base_url="https://testserver")
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(str(user_id), TEST_SECRET))
    return client


@pytest.fixture()
def attacker(app: FastAPI, db_session: Session) -> TestClient:
    """A legitimately authenticated user who simply owns nothing."""
    user = User()
    db_session.add(user)
    db_session.flush()
    return _client_for(app, user.id)


@pytest.fixture()
def owner(app: FastAPI, victim: Victim) -> TestClient:
    return _client_for(app, victim.user_id)


def _url(endpoint: OwnedEndpoint, victim: Victim) -> str:
    return endpoint.template.format(id=getattr(victim, endpoint.resource))


_ENDPOINT_IDS = [e.label for e in ENDPOINTS]


class TestCrossUserReadsAreRejected:
    """TASK-12.6 criterion 1: no endpoint returns another user's data."""

    @pytest.mark.parametrize("endpoint", ENDPOINTS, ids=_ENDPOINT_IDS)
    def test_an_authenticated_stranger_is_denied(
        self, attacker: TestClient, victim: Victim, endpoint: OwnedEndpoint
    ) -> None:
        response = attacker.request(endpoint.method, _url(endpoint, victim))

        assert response.status_code in (403, 404), (
            f"{endpoint.label} returned {response.status_code} to a non-owner"
        )

    @pytest.mark.parametrize("endpoint", ENDPOINTS, ids=_ENDPOINT_IDS)
    def test_no_victim_content_appears_in_the_denial_body(
        self, attacker: TestClient, victim: Victim, endpoint: OwnedEndpoint
    ) -> None:
        """Not just the status code — the body must carry nothing either."""
        response = attacker.request(endpoint.method, _url(endpoint, victim))

        assert victim.canary not in response.text
        assert "VICTIM_QUESTIONNAIRE_CANARY" not in response.text

    @pytest.mark.parametrize("endpoint", ENDPOINTS, ids=_ENDPOINT_IDS)
    def test_the_owner_is_still_allowed(
        self, owner: TestClient, victim: Victim, endpoint: OwnedEndpoint
    ) -> None:
        """The negative tests above would pass trivially if everything 404'd."""
        response = owner.request(endpoint.method, _url(endpoint, victim))

        assert response.status_code in (200, 202), (
            f"{endpoint.label} denied its own owner ({response.status_code})"
        )

    @pytest.mark.parametrize("endpoint", ENDPOINTS, ids=_ENDPOINT_IDS)
    def test_an_unauthenticated_caller_is_denied(
        self, app: FastAPI, victim: Victim, endpoint: OwnedEndpoint
    ) -> None:
        """TASK-5.3/TASK-5.7: no anonymous-bootstrap fallback exists anymore.

        A request carrying no session credential at all must be rejected
        with exactly `401` — never transparently issued a new identity
        (which would previously have resolved to 200/403/404 depending on
        the endpoint, per the superseded anonymous-session design).
        """
        no_session = TestClient(app, base_url="https://testserver")

        response = no_session.request(endpoint.method, _url(endpoint, victim))

        assert response.status_code == 401, (
            f"{endpoint.label} returned {response.status_code} to an unauthenticated request"
        )
        assert victim.canary not in response.text

    @pytest.mark.parametrize("endpoint", ENDPOINTS, ids=_ENDPOINT_IDS)
    def test_a_forged_session_token_is_denied(
        self, app: FastAPI, victim: Victim, endpoint: OwnedEndpoint
    ) -> None:
        """The core attack the token's HMAC exists to stop.

        A token whose *body* names the victim but whose signature was made
        with a different secret must never resolve to the victim.
        """
        forged = issue_session_token(str(victim.user_id), "the-wrong-secret")
        client = TestClient(app, base_url="https://testserver")
        client.cookies.set(SESSION_COOKIE_NAME, forged)

        response = client.request(endpoint.method, _url(endpoint, victim))

        assert response.status_code == 401
        assert victim.canary not in response.text

    @pytest.mark.parametrize("endpoint", ENDPOINTS, ids=_ENDPOINT_IDS)
    def test_a_bearer_token_forged_the_same_way_is_denied(
        self, app: FastAPI, victim: Victim, endpoint: OwnedEndpoint
    ) -> None:
        """`API_SPEC.md` §4 accepts a bearer header too — same rule applies."""
        forged = issue_session_token(str(victim.user_id), "the-wrong-secret")
        client = TestClient(app, base_url="https://testserver")

        response = client.request(
            endpoint.method,
            _url(endpoint, victim),
            headers={"Authorization": f"Bearer {forged}"},
        )

        assert response.status_code == 401

    @pytest.mark.parametrize("endpoint", ENDPOINTS, ids=_ENDPOINT_IDS)
    def test_an_expired_session_token_is_denied(
        self, app: FastAPI, victim: Victim, endpoint: OwnedEndpoint
    ) -> None:
        """A correctly-signed but expired token must not still work."""
        expired = issue_session_token(str(victim.user_id), TEST_SECRET, ttl_seconds=-1)
        client = TestClient(app, base_url="https://testserver")
        client.cookies.set(SESSION_COOKIE_NAME, expired)

        response = client.request(endpoint.method, _url(endpoint, victim))

        assert response.status_code == 401


class TestCrossUserWritesAreRejected:
    """`API_SPEC.md` §14: no endpoint trusts a client-supplied resource id."""

    def test_an_analysis_cannot_be_created_over_another_users_inputs(
        self, attacker: TestClient, victim: Victim
    ) -> None:
        """Referencing someone else's questionnaire + photo must not work.

        Otherwise an attacker could have the pipeline analyse a stranger's
        photo and read the result from their own account.
        """
        response = attacker.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": str(victim.response_id),
                "uploaded_image_id": str(victim.image_id),
            },
        )

        assert response.status_code in (403, 404)

    def test_checkout_cannot_be_started_for_another_users_analysis(
        self, attacker: TestClient, victim: Victim
    ) -> None:
        response = attacker.post(
            "/api/v1/payments/checkout",
            json={"facial_analysis_id": str(victim.analysis_id)},
        )

        assert response.status_code in (403, 404, 409)

    def test_the_report_list_is_scoped_to_the_caller(
        self, attacker: TestClient, owner: TestClient, victim: Victim
    ) -> None:
        """`GET /api/v1/reports` takes no id — scoping is entirely server-side."""
        assert attacker.get("/api/v1/reports").json()["data"]["total"] == 0

        owner_listing = owner.get("/api/v1/reports").json()["data"]
        assert owner_listing["total"] == 1
        assert owner_listing["reports"][0]["id"] == str(victim.analysis_id)


class TestNoExistenceLeakage:
    """`API_SPEC.md` §13 — report ownership must not leak via response differences."""

    @pytest.mark.parametrize(
        "template",
        [
            "/api/v1/reports/{id}",
            "/api/v1/reports/{id}/download",
            "/api/v1/reports/{id}/photo",
            "/api/v1/reports/{id}/photo/eyes",
        ],
    )
    def test_a_real_foreign_report_is_indistinguishable_from_a_missing_one(
        self, attacker: TestClient, victim: Victim, template: str
    ) -> None:
        """Status *and* body must match, or the difference is the leak."""
        foreign = attacker.get(template.format(id=victim.analysis_id))
        missing = attacker.get(template.format(id=uuid.uuid4()))

        assert foreign.status_code == missing.status_code
        assert foreign.json() == missing.json()

    def test_timing_is_not_asserted_here(self) -> None:
        """Documents a deliberate scope boundary, so it reads as considered.

        A timing side channel (a foreign id taking measurably longer than a
        nonexistent one) is out of scope: `ARCHITECTURE.md` §9 specifies no
        constant-time requirement, and a meaningful measurement needs load
        conditions this suite does not create. Flagged rather than silently
        skipped (`CLAUDE.md` §11).
        """
        pytest.skip("Timing side channels are not in scope — see docstring.")


class TestNoSecretsInResponses:
    """TASK-12.6 criterion 2: no secret in any client-visible payload."""

    @pytest.mark.parametrize("endpoint", ENDPOINTS, ids=_ENDPOINT_IDS)
    def test_success_responses_carry_no_secret(
        self, owner: TestClient, victim: Victim, endpoint: OwnedEndpoint
    ) -> None:
        response = owner.request(endpoint.method, _url(endpoint, victim))

        for canary in SECRET_CANARIES:
            assert canary not in response.text, f"{endpoint.label} leaked a secret"

    @pytest.mark.parametrize("endpoint", ENDPOINTS, ids=_ENDPOINT_IDS)
    def test_denial_responses_carry_no_secret(
        self, attacker: TestClient, victim: Victim, endpoint: OwnedEndpoint
    ) -> None:
        """Error paths are the likelier leak — they often stringify state."""
        response = attacker.request(endpoint.method, _url(endpoint, victim))

        for canary in SECRET_CANARIES:
            assert canary not in response.text

    def test_an_unhandled_server_error_returns_a_generic_body(
        self, app: FastAPI, victim: Victim
    ) -> None:
        """`core/exceptions.py`'s catch-all must not expose internals.

        A stack trace or repr'd `Settings` in a `500` body is the classic
        way a connection string escapes.
        """
        from app.modules.report.router import get_report_service

        def _explode() -> None:
            raise RuntimeError(f"Boom while connecting to {FAKE_DATABASE_URL}")

        app.dependency_overrides[get_report_service] = _explode
        client = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)
        client.cookies.set(
            SESSION_COOKIE_NAME, issue_session_token(str(victim.user_id), TEST_SECRET)
        )

        response = client.get(f"/api/v1/reports/{victim.analysis_id}")

        assert response.status_code == 500
        assert response.json()["message"] == "An unexpected error occurred."
        for canary in SECRET_CANARIES:
            assert canary not in response.text
        assert "Traceback" not in response.text

    def test_the_openapi_schema_exposes_no_secret(self, app: FastAPI) -> None:
        """The schema is public documentation; defaults can leak into it."""
        import json as _json

        schema = _json.dumps(app.openapi())

        for canary in SECRET_CANARIES:
            assert canary not in schema


class TestEndpointTableCompleteness:
    def test_every_ownership_scoped_endpoint_is_listed(self, app: FastAPI) -> None:
        """A new id-taking GET must be added to `ENDPOINTS` or this fails.

        Without this, adding an endpoint would silently opt it out of every
        attack above — the exact way a uniform rule stops being uniform.
        """
        listed = {e.template.replace("/eyes", "/{feature_key}") for e in ENDPOINTS}
        # Endpoints that legitimately take no resource id, so they cannot
        # serve another user's row by id.
        exempt = {
            "/api/v1/questionnaire",
            "/api/v1/questionnaire/responses",
            "/api/v1/images/upload",
            "/api/v1/analysis",
            "/api/v1/payments/checkout",
            "/api/v1/payments/webhook",
            "/api/v1/reports",
        }

        live_get_paths = {
            path.replace("{analysis_id}", "{id}")
            .replace("{response_id}", "{id}")
            .replace("{image_id}", "{id}")
            .replace("{payment_id}", "{id}")
            for route in app.routes
            if (path := getattr(route, "path", "")).startswith("/api/v1")
            and "GET" in (getattr(route, "methods", None) or set())
        }

        unlisted = live_get_paths - listed - exempt

        assert not unlisted, f"Ownership-scoped endpoints missing from ENDPOINTS: {unlisted}"
