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
from app.db.models.analysis_derived_asset import AnalysisDerivedAsset
from app.db.models.before_after_asset import BeforeAfterAsset
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.payment import Payment
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.pose_image import PoseImage
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.router import get_analysis_rate_limiter_dependency
from app.modules.analysis.router import router as analysis_router
from app.modules.capture.router import get_pose_upload_rate_limiter_dependency
from app.modules.capture.router import router as capture_router
from app.modules.payment.router import get_checkout_rate_limiter_dependency
from app.modules.payment.router import router as payment_router
from app.modules.questionnaire.router import router as questionnaire_router
from app.modules.report.router import get_before_after_retry_rate_limiter_dependency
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
    OwnedEndpoint("report feature crop", "GET", "/api/v1/reports/{id}/photo/eyes", "analysis_id"),
    OwnedEndpoint("before/after status", "GET", "/api/v1/reports/{id}/before-after", "analysis_id"),
    # Phase 15 (P2-SEC-001/008): seven-pose capture endpoints, addressed via
    # `Victim.capture_set_id` (the phase2 capture set seeded alongside the
    # legacy analysis below) rather than a second parallel table/fixture —
    # keeps this file's single "one table, one attack surface" design intact.
    OwnedEndpoint("capture set detail", "GET", "/api/v1/capture-sets/{id}", "capture_set_id"),
    OwnedEndpoint(
        "pose slot detail", "GET", "/api/v1/capture-sets/{id}/poses/FRONT_FACE", "capture_set_id"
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
    application.dependency_overrides[get_pose_upload_rate_limiter_dependency] = lambda: (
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
        capture_router,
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
    #: Phase 15 (P2-SEC-001/002/003/008): a second, Phase 2 capture set +
    #: analysis for the same victim user, alongside the legacy Phase 1
    #: analysis above — `capture_model` is the seam (`CLAUDE.md` §3.4.2),
    #: so the two coexist on one victim rather than needing a parallel
    #: fixture/table.
    capture_set_id: uuid.UUID
    phase2_analysis_id: uuid.UUID
    derived_asset_id: uuid.UUID
    before_after_asset_id: uuid.UUID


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

    # Phase 15: a second, Phase 2 (seven-pose) analysis for the same victim
    # — capture set + one VALID pose + one generated derived asset + one
    # generated Before/After asset, unlocked, so response-shape assertions
    # (P2-SEC-002/003) have real signed-URL-bearing rows to inspect.
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()

    pose_reference = storage.save(
        f"poses/{user.id}/{capture_set.id}/FRONT_FACE/victim.jpg", make_synthetic_face_bytes()
    )
    pose_image = PoseImage(
        pose_capture_set_id=capture_set.id,
        pose_type="FRONT_FACE",
        capture_source="upload",
        status="VALID",
        storage_reference=pose_reference,
        mime_type="image/jpeg",
        file_size_bytes=2048,
    )
    db_session.add(pose_image)
    db_session.flush()

    phase2_response = QuestionnaireResponse(
        user_id=user.id,
        responses={"q_gender": "Female", "q_notes": "VICTIM_PHASE2_QUESTIONNAIRE_CANARY"},
        completed_at=datetime.now(UTC),
    )
    db_session.add(phase2_response)
    db_session.flush()

    phase2_analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=phase2_response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="phase2-v1",
        status="completed",
        analysis_content={
            key: {"summary": f"{canary} for {key}."} for key in REQUIRED_FEATURE_KEYS
        },
    )
    phase2_analysis.is_unlocked = True
    phase2_analysis.unlocked_at = datetime.now(UTC)
    db_session.add(phase2_analysis)
    db_session.flush()

    derived_reference = storage.save(
        f"derived/{user.id}/{phase2_analysis.id}/eyes/crop/victim.png", make_synthetic_face_bytes()
    )
    derived_asset = AnalysisDerivedAsset(
        facial_analysis_id=phase2_analysis.id,
        feature="eyes",
        source_pose_image_id=pose_image.id,
        asset_type="crop",
        storage_reference=derived_reference,
        status="generated",
    )
    db_session.add(derived_asset)
    db_session.flush()

    generated_reference = storage.save(
        f"generated/{user.id}/{phase2_analysis.id}/skin/victim.png", make_synthetic_face_bytes()
    )
    before_after_asset = BeforeAfterAsset(
        facial_analysis_id=phase2_analysis.id,
        user_id=user.id,
        feature="skin",
        source_pose_image_id=pose_image.id,
        generated_storage_reference=generated_reference,
        status="generated",
        completed_at=datetime.now(UTC),
    )
    db_session.add(before_after_asset)
    db_session.flush()

    return Victim(
        user_id=user.id,
        response_id=response.id,
        image_id=image.id,
        analysis_id=analysis.id,
        payment_id=payment.id,
        canary=canary,
        capture_set_id=capture_set.id,
        phase2_analysis_id=phase2_analysis.id,
        derived_asset_id=derived_asset.id,
        before_after_asset_id=before_after_asset.id,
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

        assert response.status_code in (
            403,
            404,
        ), f"{endpoint.label} returned {response.status_code} to a non-owner"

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

        assert response.status_code in (
            200,
            202,
        ), f"{endpoint.label} denied its own owner ({response.status_code})"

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

        assert (
            response.status_code == 401
        ), f"{endpoint.label} returned {response.status_code} to an unauthenticated request"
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
        # The victim has both a legacy Phase 1 analysis and a Phase 2 one
        # (Phase 15 fixture extension) — the dashboard lists both uniformly.
        assert owner_listing["total"] == 2
        listed_ids = {report["id"] for report in owner_listing["reports"]}
        assert listed_ids == {str(victim.analysis_id), str(victim.phase2_analysis_id)}

    def test_a_pose_cannot_be_replaced_in_another_users_capture_set(
        self, attacker: TestClient, victim: Victim
    ) -> None:
        """P2-SEC-001: `PUT .../poses/{poseType}` re-verifies ownership too,
        not just the GET siblings already covered by `ENDPOINTS`."""
        response = attacker.put(
            f"/api/v1/capture-sets/{victim.capture_set_id}/poses/FRONT_FACE",
            files={"file": ("photo.jpg", make_synthetic_face_bytes(), "image/jpeg")},
            data={"capture_source": "upload"},
        )

        assert response.status_code == 403

    def test_a_pose_cannot_be_removed_from_another_users_capture_set(
        self, attacker: TestClient, victim: Victim
    ) -> None:
        response = attacker.delete(
            f"/api/v1/capture-sets/{victim.capture_set_id}/poses/FRONT_FACE"
        )

        assert response.status_code == 403

    def test_before_after_retry_cannot_be_started_for_another_users_analysis(
        self, attacker: TestClient, victim: Victim
    ) -> None:
        """P2-SEC-002: ownership is checked before the retryable-state check,
        so a non-owner is denied regardless of the target feature's status."""
        response = attacker.post(
            f"/api/v1/reports/{victim.phase2_analysis_id}/before-after/skin/retry"
        )

        assert response.status_code in (403, 404)


class TestNoExistenceLeakage:
    """`API_SPEC.md` §13 — report ownership must not leak via response differences."""

    @pytest.mark.parametrize(
        "template",
        [
            "/api/v1/reports/{id}",
            "/api/v1/reports/{id}/download",
            "/api/v1/reports/{id}/photo",
            "/api/v1/reports/{id}/photo/eyes",
            "/api/v1/reports/{id}/before-after",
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
        listed = {
            e.template.replace("/eyes", "/{feature_key}").replace(
                "/poses/FRONT_FACE", "/poses/{pose_type}"
            )
            for e in ENDPOINTS
        }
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
            # Phase 15: session-scoped lookup, same shape as `/reports` above
            # — no client-supplied id, so it cannot serve another user's row.
            "/api/v1/capture-sets/active",
        }

        live_get_paths = {
            path.replace("{analysis_id}", "{id}")
            .replace("{response_id}", "{id}")
            .replace("{image_id}", "{id}")
            .replace("{payment_id}", "{id}")
            .replace("{capture_set_id}", "{id}")
            for route in app.routes
            if (path := getattr(route, "path", "")).startswith("/api/v1")
            and "GET" in (getattr(route, "methods", None) or set())
        }

        unlisted = live_get_paths - listed - exempt

        assert not unlisted, f"Ownership-scoped endpoints missing from ENDPOINTS: {unlisted}"


class TestPhase2AssetAccessIsBrokeredThroughTheOwnedReport:
    """P2-SEC-002/003 (Phase 15): derived crops and Before/After images are
    never independently fetchable by a bare asset id, and their descriptors
    never leak the underlying opaque R2 key — only a freshly-generated
    signed-URL descriptor, matching `PHASE2_DATABASE.md` §15.3."""

    def test_no_route_exposes_a_derived_or_generated_asset_by_bare_id(
        self, app: FastAPI
    ) -> None:
        """Structural check: there must be no
        `/derived-assets/{id}`-shaped (or `/before-after-assets/{id}`-shaped)
        endpoint at all — the only path to either asset type is through its
        owning report (`GET /reports/{id}`, `GET /reports/{id}/before-after`)."""
        all_paths = {getattr(route, "path", "") for route in app.routes}

        for path in all_paths:
            assert "derived-asset" not in path, f"unexpected standalone asset route: {path}"
            assert "generated-asset" not in path, f"unexpected standalone asset route: {path}"

    def test_derived_evidence_descriptor_never_carries_the_raw_storage_key(
        self, owner: TestClient, victim: Victim
    ) -> None:
        response = owner.get(f"/api/v1/reports/{victim.phase2_analysis_id}")

        assert response.status_code == 200
        derived = response.json()["data"]["visual_evidence"]["derived"]
        assert len(derived) == 1
        entry = derived[0]
        assert entry["asset_id"] == str(victim.derived_asset_id)
        assert set(entry.keys()) == {
            "asset_id",
            "feature",
            "asset_type",
            "source_pose",
            "url",
            "expires_at",
        }
        assert "storage_reference" not in entry
        assert entry["url"] != victim.derived_asset_id

    def test_before_after_descriptor_never_carries_the_raw_storage_key(
        self, owner: TestClient, victim: Victim
    ) -> None:
        response = owner.get(f"/api/v1/reports/{victim.phase2_analysis_id}/before-after")

        assert response.status_code == 200
        entry = response.json()["data"]["before_after"]["skin"]
        assert entry["status"] == "generated"
        assert set(entry["after"].keys()) == {"asset_id", "url", "expires_at", "label"}
        assert entry["after"]["asset_id"] == str(victim.before_after_asset_id)
        assert "generated_storage_reference" not in entry["after"]
        if "before" in entry:
            assert "storage_reference" not in entry["before"]

    def test_locked_before_after_status_omits_urls_entirely(
        self, db_session: Session, victim: Victim, app: FastAPI
    ) -> None:
        """Pre-payment, `PHASE2_API_SPEC.md` §20.2's minimized contract must
        not leak a signed URL early — locking a resource must not merely
        hide it from the wrong *user*, but from the wrong *payment state*."""
        analysis = db_session.get(FacialAnalysis, victim.phase2_analysis_id)
        assert analysis is not None
        analysis.is_unlocked = False
        db_session.flush()

        client = TestClient(app, base_url="https://testserver")
        client.cookies.set(
            SESSION_COOKIE_NAME, issue_session_token(str(victim.user_id), TEST_SECRET)
        )
        response = client.get(f"/api/v1/reports/{victim.phase2_analysis_id}/before-after")

        entry = response.json()["data"]["before_after"]["skin"]
        assert entry == {"available": True, "is_locked": True}


class TestPhase2StructuralAssetSeparation:
    """P2-SEC-005 (Phase 15): originals/derived/generated are separate
    tables with no shared key path — documented as a completed static
    audit in `PHASE2_DATABASE.md` §4.5, enforced here as a standing
    regression check rather than a one-time review."""

    def test_no_model_shares_a_storage_column_name_across_asset_classes(self) -> None:
        pose_columns = set(PoseImage.__table__.columns.keys())
        derived_columns = set(AnalysisDerivedAsset.__table__.columns.keys())
        generated_columns = set(BeforeAfterAsset.__table__.columns.keys())

        # Each asset class's opaque-key column name is unique to that class
        # — a generated or derived reference can never be written into, or
        # confused with, an original pose's `storage_reference` column.
        assert "storage_reference" in pose_columns
        assert "storage_reference" in derived_columns
        assert "storage_reference" not in generated_columns
        assert "generated_storage_reference" in generated_columns
        assert "generated_storage_reference" not in pose_columns
        assert "generated_storage_reference" not in derived_columns

    def test_no_foreign_key_lets_a_derived_or_generated_row_masquerade_as_a_pose(
        self,
    ) -> None:
        pose_fk_targets = {fk.target_fullname for fk in PoseImage.__table__.foreign_keys}
        derived_fk_targets = {fk.target_fullname for fk in AnalysisDerivedAsset.__table__.foreign_keys}
        generated_fk_targets = {fk.target_fullname for fk in BeforeAfterAsset.__table__.foreign_keys}

        # `pose_images` has no foreign key into either generated table.
        assert not pose_fk_targets & {"analysis_derived_assets.id", "before_after_assets.id"}
        # Derived/generated assets reference a pose as *evidence*
        # (`source_pose_image_id`), never write back into `pose_images`.
        assert "pose_images.id" in derived_fk_targets
        assert "pose_images.id" in generated_fk_targets
        assert "analysis_derived_assets.id" not in pose_fk_targets
        assert "before_after_assets.id" not in pose_fk_targets


class TestPhase2NoRetentionOrDeletionLifecycleIsHardcoded:
    """P2-SEC-007 (Phase 15): the retention/consent policy is still
    BLK-01 — 🔴 Open (`PHASE2_TASKS.md` §25) — so no TTL, expiry, or
    soft/hard-delete mechanism may exist for any Phase 2 asset table.
    Documented default posture: minimal retention, restricted access,
    identical to Phase 1's existing (also-unresolved) posture — nothing
    is invented here pending product/legal sign-off."""

    @pytest.mark.parametrize(
        "model", [PoseImage, AnalysisDerivedAsset, BeforeAfterAsset], ids=lambda m: m.__tablename__
    )
    def test_no_ttl_or_expiry_column_exists(self, model: type) -> None:
        columns = set(model.__table__.columns.keys())
        forbidden_substrings = ("ttl", "expire", "expiry", "delete_at", "purge")
        offending = {
            column
            for column in columns
            for needle in forbidden_substrings
            if needle in column.lower()
        }
        assert not offending, f"{model.__tablename__} has an unexpected retention-shaped column"

    @pytest.mark.parametrize(
        "model", [PoseImage, AnalysisDerivedAsset, BeforeAfterAsset], ids=lambda m: m.__tablename__
    )
    def test_every_foreign_key_uses_restrict_not_cascade(self, model: type) -> None:
        """`PHASE2_DATABASE.md` §15.4: every new FK is `ON DELETE RESTRICT`,
        specifically because a cascade would be a de facto deletion
        mechanism for a policy that isn't confirmed yet."""
        for fk in model.__table__.foreign_keys:
            assert fk.ondelete in ("RESTRICT", None), (
                f"{model.__tablename__}.{fk.parent.name} uses ondelete={fk.ondelete!r}, "
                "which would silently implement a deletion policy BLK-01 hasn't confirmed"
            )

    def test_pose_removal_does_not_call_storage_delete(self) -> None:
        """`DELETE /capture-sets/{id}/poses/{poseType}` is documented as
        logical removal only (`PHASE2_TASKS.md` P2-API-006 note, line 966) —
        the guard function must never call the storage backend's `delete`."""
        import inspect

        from app.modules.capture.pose_mutation_guard import delete_pose_image_if_not_validating

        source = inspect.getsource(delete_pose_image_if_not_validating)
        assert ".delete(" not in source
