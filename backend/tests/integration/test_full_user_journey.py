"""End-to-end user-journey integration test (TASK-12.2).

Exercises the whole chain from `PROJECT_OVERVIEW.md` §7 —
**questionnaire -> upload -> analysis -> payment -> report** — as one
continuous session against a **real test database**, with only the two
genuinely external systems stubbed: Stripe and the LLM runtime
(`CODING_STANDARDS.md` §15 — external calls are mocked, never live).

What makes this different from the per-module router tests in
`tests/modules/`: those each mount a single router in isolation and seed
their preconditions directly into the database. This one mounts **every**
router on one app, and every step's input is the previous step's real HTTP
response — so it catches the seams the isolated tests structurally cannot,
e.g. a `POST /analysis` that rejects the id shape `POST /images/upload`
actually returns.

The real MediaPipe/OpenCV CV stage runs unmocked (it is deterministic and
local, per `ARCHITECTURE.md` §6) against a procedurally-drawn synthetic
face — reusing the CV module's own fixture helper so no real person's
likeness enters a codebase whose subject is sensitive facial data
(`CLAUDE.md` §14).
"""

import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.modules.analysis.router as analysis_router_module
import app.modules.report.router as report_router_module
from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.rate_limit import InMemoryRateLimiter
from app.core.storage.factory import get_storage_backend
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.analysis.router import (
    get_analysis_rate_limiter_dependency,
    get_analysis_service,
)
from app.modules.analysis.router import router as analysis_router
from app.modules.analysis.service import AnalysisService
from app.modules.payment.repository import PaymentRepository
from app.modules.payment.router import (
    get_checkout_rate_limiter_dependency,
    get_stripe_client,
)
from app.modules.payment.router import router as payment_router
from app.modules.questionnaire.config import QuestionDefinition
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.questionnaire.router import router as questionnaire_router
from app.modules.questionnaire.service import _effective_options, _is_shown
from app.modules.report.repository import ReportFileRepository
from app.modules.report.router import get_report_service
from app.modules.report.router import router as report_router
from app.modules.report.service import ReportService
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository
from app.modules.upload.router import router as upload_router
from app.modules.user.router import router as auth_router
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

TEST_SECRET = "test-session-secret"
CHECKOUT_SESSION_ID = "cs_test_journey_1"
CHECKOUT_URL = "https://checkout.stripe.test/c/pay/cs_test_journey_1"
_SIGNUP_PASSWORD = "correct-horse-battery-staple"


# --------------------------------------------------------------------------
# External-system stubs (Stripe + LLM only)
# --------------------------------------------------------------------------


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


class FakeStripeClient:
    """Duck-typed `StripeClient`: issues one session, then replays it as a webhook.

    Deliberately keeps the metadata Stripe would echo back, so the webhook
    path resolves the payment through the same `provider_checkout_session_id`
    lookup production uses rather than a shortcut.
    """

    def __init__(self) -> None:
        self.created_sessions: list[dict[str, Any]] = []
        self.event_type = "checkout.session.completed"

    def create_checkout_session(self, **kwargs: Any) -> _CheckoutSession:
        self.created_sessions.append(kwargs)
        # A real Stripe account never reissues a session id, but this journey
        # only ever creates one per analysis; the abandoned-checkout test
        # below relies on a *new* id for its retry, hence the counter.
        session_id = f"{CHECKOUT_SESSION_ID}_{len(self.created_sessions)}"
        return _CheckoutSession(id=session_id, url=CHECKOUT_URL)

    def verify_and_parse_webhook_event(self, payload: bytes, signature_header: str) -> _FakeEvent:
        # Signature verification itself is covered in
        # `tests/modules/payment/test_stripe_client.py`; here the header is
        # assumed valid so the journey can proceed past it.
        session_object = _FakeStripeObject(
            id=f"{CHECKOUT_SESSION_ID}_1", payment_intent="pi_journey"
        )
        return _FakeEvent(
            id="evt_journey_1", type=self.event_type, data=_FakeStripeObject(object=session_object)
        )


class FakeLLMClient:
    """Duck-typed `LLMGenerator` returning schema-valid content for all 11 areas.

    Returns *structurally* valid output rather than any particular prose —
    `TESTING_PLAN.md` §1.5 is explicit that the generative stage is tested
    against structural contracts only, never exact text.
    """

    def __init__(self) -> None:
        self.call_count = 0
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.call_count += 1
        self.prompts.append(prompt)
        return json.dumps(
            {key: {"summary": f"Synthetic {key} summary."} for key in REQUIRED_FEATURE_KEYS}
        )


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


@pytest.fixture()
def stripe_client() -> FakeStripeClient:
    return FakeStripeClient()


@pytest.fixture()
def llm_client() -> FakeLLMClient:
    return FakeLLMClient()


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    """Settings pinned to a temp local-filesystem storage root.

    Every R2 and LLM field is explicitly nulled: `backend/.env` carries real
    credentials on developer machines, and `Settings` would otherwise read
    them and make this test hit live services (the same leak already fixed
    once in `tests/modules/report/test_report_router.py`).
    """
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
def app(
    db_session: Session,
    settings: Settings,
    stripe_client: FakeStripeClient,
    llm_client: FakeLLMClient,
    monkeypatch: pytest.MonkeyPatch,
) -> FastAPI:
    """Every module's router on one app, sharing the test's single DB session."""
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    def _get_settings() -> Settings:
        return settings

    def _permissive_limiter() -> InMemoryRateLimiter:
        # Rate limiting is verified in the per-module tests; a real limit
        # here would make the journey's request count load-bearing.
        return InMemoryRateLimiter(max_requests=1000, window_seconds=60)

    def _get_analysis_service() -> AnalysisService:
        return AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=QuestionnaireRepository(db_session),
            image_repository=UploadedImageRepository(db_session),
            storage=get_storage_backend(settings, settings.r2_images_bucket_name),
            llm_client=llm_client,
        )

    def _get_report_service() -> ReportService:
        return ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=ReportFileRepository(db_session),
            storage=ReportStorage(get_storage_backend(settings, settings.r2_reports_bucket_name)),
            image_repository=UploadedImageRepository(db_session),
            image_storage=get_storage_backend(settings, settings.r2_images_bucket_name),
            questionnaire_repository=QuestionnaireRepository(db_session),
            # Enrichment is a PDF-only embellishment layer, skipped here so
            # this test does not depend on a live Ollama runtime.
            enrichment_client=None,
        )

    # Both background tasks open their *own* `SessionLocal()`, which cannot
    # see this test's uncommitted transaction. They are stubbed out and the
    # equivalent work is invoked directly on the test session instead — the
    # same technique `tests/modules/report/test_report_router.py` documents.
    monkeypatch.setattr(analysis_router_module, "run_pipeline_in_background", lambda *a, **k: None)
    monkeypatch.setattr(report_router_module, "_run_render_in_background", lambda *a, **k: None)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.dependency_overrides[get_stripe_client] = lambda: stripe_client
    application.dependency_overrides[get_analysis_rate_limiter_dependency] = _permissive_limiter
    application.dependency_overrides[get_checkout_rate_limiter_dependency] = _permissive_limiter
    application.dependency_overrides[get_analysis_service] = _get_analysis_service
    application.dependency_overrides[get_report_service] = _get_report_service

    for module_router in (
        auth_router,
        questionnaire_router,
        upload_router,
        analysis_router,
        payment_router,
        report_router,
    ):
        application.include_router(module_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return _new_session(app)


def _new_session(app: FastAPI) -> TestClient:
    """A fresh browser session with no account/session yet.

    `base_url` must be **https** so the identity cookie actually sticks:
    `user/dependencies.py::set_session_cookie` issues it with
    `secure=True` (the HTTPS-everywhere posture in `ARCHITECTURE.md` §9),
    and httpx's cookie jar correctly refuses to store a `Secure` cookie
    received over plain `http://testserver`. The per-module router tests
    sidestep this by pinning a token directly; this test deliberately does
    not, because exercising the real signup-then-cookie-carries-forward
    flow (`API_SPEC.md` §4/§8.0.1) is part of what an end-to-end journey
    is for. Every journey must call `_sign_up` before any other step —
    TASK-5.3 removed the anonymous-bootstrap fallback this session used to
    rely on.
    """
    return TestClient(app, base_url="https://testserver")


def _sign_up(client: TestClient, email: str | None = None) -> str:
    """Step 0: create an account and start the session the whole journey rides on."""
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "email": email or f"journey-{uuid.uuid4()}@example.com",
            "password": _SIGNUP_PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    return str(response.json()["data"]["id"])


# --------------------------------------------------------------------------
# Journey steps — each returns what the next step consumes
# --------------------------------------------------------------------------


def _build_complete_answers(questions: list[dict[str, Any]]) -> dict[str, Any]:
    """Answer every question shown on one valid path through the definition.

    Built by walking the served definition rather than hardcoding a fixture,
    so this survives a questionnaire revision — the server enforces that a
    `completed` submission answers every *shown, required* question
    (`questionnaire/service.py::_validate_responses`), and reuses that
    module's own `_is_shown`/`_effective_options` here so the test's notion
    of "shown" cannot drift from the server's.
    """
    answers: dict[str, Any] = {}
    for question in questions:
        typed = cast(QuestionDefinition, question)
        if not question["required"] or not _is_shown(typed, answers):
            continue

        if question["type"] == "text":
            answers[question["id"]] = "Integration test answer."
            continue

        options = _effective_options(typed, answers)
        assert options, f"Question {question['id']} is shown but has no selectable options."
        if question["type"] == "multi_select":
            # `q_concern_areas` feeds the concern-detail slots; taking two
            # options exercises more than the single-slot path.
            limit = question.get("max_selections") or len(options)
            answers[question["id"]] = options[: min(2, limit)]
        else:
            answers[question["id"]] = options[0]
    return answers


def _complete_questionnaire(client: TestClient) -> str:
    """Step 1: submit a fully completed questionnaire; returns its response id."""
    definition = client.get("/api/v1/questionnaire")
    assert definition.status_code == 200, definition.text

    questions = definition.json()["data"]["questions"]
    assert questions, "The questionnaire definition returned no questions."

    response = client.post(
        "/api/v1/questionnaire/responses",
        json={"responses": _build_complete_answers(questions), "completed": True},
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["completed_at"] is not None, "Submission was not recorded as completed."
    return str(data["id"])


def _upload_photo(client: TestClient) -> str:
    """Step 2: upload a valid synthetic face photo; returns the image id."""
    response = client.post(
        "/api/v1/images/upload",
        files={"file": ("face.jpg", make_synthetic_face_bytes(), "image/jpeg")},
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["validation_status"] == "valid", data
    return str(data["id"])


def _create_analysis(client: TestClient, response_id: str, image_id: str) -> str:
    """Step 3: create the analysis; returns its id. No CV/LLM runs yet."""
    response = client.post(
        "/api/v1/analysis",
        json={"questionnaire_response_id": response_id, "uploaded_image_id": image_id},
    )
    assert response.status_code == 202, response.text
    data = response.json()["data"]
    assert data["status"] == "pending"
    return str(data["id"])


def _create_checkout(client: TestClient, analysis_id: str) -> str:
    """Step 4a: create a Stripe Checkout Session; returns the payment id."""
    response = client.post("/api/v1/payments/checkout", json={"facial_analysis_id": analysis_id})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["checkout_url"] == CHECKOUT_URL
    assert data["status"] == "pending"
    return str(data["payment_id"])


def _deliver_webhook(client: TestClient) -> None:
    """Step 4b: Stripe confirms payment — the only path that may unlock."""
    response = client.post(
        "/api/v1/payments/webhook",
        content=b'{"id": "evt_journey_1"}',
        headers={"Stripe-Signature": "t=1,v1=fake-but-accepted-by-the-stub"},
    )
    assert response.status_code == 200, response.text


def _run_pipeline_now(
    db_session: Session, settings: Settings, llm_client: object, analysis_id: str
) -> None:
    """Step 5: run the CV+LLM pipeline synchronously on the test's session.

    Production schedules this as a `BackgroundTasks` callback from the
    webhook; that callback opens its own `SessionLocal()`, invisible to this
    test's open transaction — so the identical service call is made here
    directly instead (`analysis/router.py::run_pipeline_in_background`).
    """
    AnalysisService(
        analysis_repository=FacialAnalysisRepository(db_session),
        questionnaire_repository=QuestionnaireRepository(db_session),
        image_repository=UploadedImageRepository(db_session),
        storage=get_storage_backend(settings, settings.r2_images_bucket_name),
        llm_client=llm_client,  # type: ignore[arg-type]
        retry_backoff_seconds=0.0,
        retry_sleep=lambda _seconds: None,
    ).run_pipeline(uuid.UUID(analysis_id))


# --------------------------------------------------------------------------
# The journey
# --------------------------------------------------------------------------


class TestFullUserJourney:
    def test_questionnaire_to_upload_to_analysis_to_payment_to_report(
        self,
        client: TestClient,
        db_session: Session,
        settings: Settings,
        llm_client: FakeLLMClient,
    ) -> None:
        """The complete `PROJECT_OVERVIEW.md` §7 journey, in one session."""
        # --- 0. Sign up (TASK-5.3: no anonymous-bootstrap fallback) ------
        _sign_up(client)

        # --- 1. Questionnaire --------------------------------------------
        response_id = _complete_questionnaire(client)

        # --- 2. Upload ----------------------------------------------------
        image_id = _upload_photo(client)

        status = client.get(f"/api/v1/images/{image_id}")
        assert status.status_code == 200
        assert status.json()["data"]["validation_status"] == "valid"

        # --- 3. Analysis --------------------------------------------------
        analysis_id = _create_analysis(client, response_id, image_id)

        # Pay-before-generation: nothing is generated or unlocked yet.
        before_payment = client.get(f"/api/v1/analysis/{analysis_id}")
        assert before_payment.status_code == 200
        assert before_payment.json()["data"]["is_unlocked"] is False
        assert llm_client.call_count == 0

        # The report is fetchable but locked, and carries no content.
        locked = client.get(f"/api/v1/reports/{analysis_id}")
        assert locked.status_code == 200
        assert locked.json()["data"] == {
            "id": analysis_id,
            "is_unlocked": False,
            "analysis_content": None,
        }

        # --- 4. Payment ---------------------------------------------------
        payment_id = _create_checkout(client, analysis_id)

        pending_payment = client.get(f"/api/v1/payments/{payment_id}")
        assert pending_payment.status_code == 200
        assert pending_payment.json()["data"]["status"] == "pending"

        _deliver_webhook(client)

        succeeded = client.get(f"/api/v1/payments/{payment_id}")
        assert succeeded.json()["data"]["status"] == "succeeded"

        # --- 5. Generation (scheduled by the webhook in production) -------
        _run_pipeline_now(db_session, settings, llm_client, analysis_id)
        assert llm_client.call_count == 1, "The LLM stage should run exactly once."

        # --- 6. Report ----------------------------------------------------
        unlocked = client.get(f"/api/v1/reports/{analysis_id}")
        assert unlocked.status_code == 200
        report = unlocked.json()["data"]
        assert report["is_unlocked"] is True
        assert report["unlocked_at"] is not None
        assert report["schema_version"] == "1.0"

        # All 11 confirmed feature areas are present with real summaries.
        content = report["analysis_content"]
        assert set(content) >= set(REQUIRED_FEATURE_KEYS)
        for key in REQUIRED_FEATURE_KEYS:
            assert content[key]["summary"].strip()

        # The report now appears on the dashboard list (§8.11).
        listing = client.get("/api/v1/reports")
        assert listing.status_code == 200
        listed = listing.json()["data"]
        assert listed["total"] >= 1
        entry = next(r for r in listed["reports"] if r["id"] == analysis_id)
        assert entry["is_unlocked"] is True
        assert entry["status"] == "completed"

        # --- 7. PDF -------------------------------------------------------
        first_download = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert first_download.status_code == 202, "First download schedules generation."
        assert first_download.json()["data"]["status"] == "pending"

        # Render synchronously, for the same background-session reason as
        # the pipeline above.
        report_file = ReportFileRepository(db_session).get_latest(uuid.UUID(analysis_id))
        assert report_file is not None
        ReportService(
            analysis_repository=FacialAnalysisRepository(db_session),
            report_file_repository=ReportFileRepository(db_session),
            storage=ReportStorage(get_storage_backend(settings, settings.r2_reports_bucket_name)),
            image_repository=UploadedImageRepository(db_session),
            image_storage=get_storage_backend(settings, settings.r2_images_bucket_name),
            questionnaire_repository=QuestionnaireRepository(db_session),
            enrichment_client=None,
        ).render_and_store(report_file.id, uuid.UUID(analysis_id))

        pdf = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert pdf.status_code == 200, pdf.text
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content.startswith(b"%PDF"), "Response body is not a real PDF."
        assert len(pdf.content) > 1000, "PDF is implausibly small to hold a full report."

    def test_an_abandoned_checkout_leaves_the_report_re_attemptable(
        self, client: TestClient
    ) -> None:
        """`ARCHITECTURE.md` §10's payment row: an abandoned checkout unlocks nothing.

        The user leaves Stripe's hosted page without paying, so no webhook
        ever arrives. The analysis must stay locked *and* still be payable —
        not wedged in a state that blocks a second attempt.
        """
        _sign_up(client)
        response_id = _complete_questionnaire(client)
        image_id = _upload_photo(client)
        analysis_id = _create_analysis(client, response_id, image_id)

        payment_id = _create_checkout(client, analysis_id)
        # ...and then nothing. No webhook is delivered.

        assert client.get(f"/api/v1/payments/{payment_id}").json()["data"]["status"] == "pending"
        assert client.get(f"/api/v1/reports/{analysis_id}").json()["data"]["is_unlocked"] is False

        # Re-attemptable: a second checkout is still permitted.
        retry = client.post("/api/v1/payments/checkout", json={"facial_analysis_id": analysis_id})
        assert retry.status_code == 200, retry.text

    def test_a_duplicate_webhook_delivery_does_not_unlock_twice(
        self, client: TestClient, db_session: Session
    ) -> None:
        """`API_SPEC.md` §8.9 — webhook processing is idempotent.

        Stripe retries delivery on any non-2xx, and can also deliver the
        same event more than once. A second delivery must be acknowledged
        (`200`, so Stripe stops retrying) while changing nothing.
        """
        _sign_up(client)
        response_id = _complete_questionnaire(client)
        image_id = _upload_photo(client)
        analysis_id = _create_analysis(client, response_id, image_id)
        payment_id = _create_checkout(client, analysis_id)

        _deliver_webhook(client)
        first_unlocked_at = client.get(f"/api/v1/reports/{analysis_id}").json()["data"][
            "unlocked_at"
        ]

        _deliver_webhook(client)

        second = client.get(f"/api/v1/reports/{analysis_id}").json()["data"]
        assert second["is_unlocked"] is True
        assert second["unlocked_at"] == first_unlocked_at, "Duplicate re-applied the unlock."
        assert client.get(f"/api/v1/payments/{payment_id}").json()["data"]["status"] == "succeeded"
        assert PaymentRepository(db_session).has_succeeded_payment(uuid.UUID(analysis_id)) is True

    def test_a_failed_pipeline_leaves_a_paid_report_visible_as_failed(
        self, client: TestClient, db_session: Session, settings: Settings
    ) -> None:
        """A generative failure after payment must not hide or corrupt state.

        `ARCHITECTURE.md` §10's LLM row: on repeated failure, surface an
        explicit failed state. The payment stays `succeeded` and the
        analysis stays unlocked — the user paid, so a retry must remain
        possible without paying again.
        """

        class _AlwaysFailingLLM:
            def generate(self, prompt: str) -> str:
                return "this is not JSON at all"

        _sign_up(client)
        response_id = _complete_questionnaire(client)
        image_id = _upload_photo(client)
        analysis_id = _create_analysis(client, response_id, image_id)
        payment_id = _create_checkout(client, analysis_id)
        _deliver_webhook(client)

        _run_pipeline_now(db_session, settings, _AlwaysFailingLLM(), analysis_id)

        analysis = FacialAnalysisRepository(db_session).get_by_id(uuid.UUID(analysis_id))
        assert analysis is not None
        assert analysis.status == "failed"
        # Never partially persisted — "no silent failures" (`CLAUDE.md` §15).
        assert analysis.analysis_content is None
        # The user paid; that stands, and the report stays unlocked.
        assert analysis.is_unlocked is True
        assert client.get(f"/api/v1/payments/{payment_id}").json()["data"]["status"] == "succeeded"

    def test_a_second_users_report_is_invisible_to_the_first(
        self, client: TestClient, app: FastAPI
    ) -> None:
        """Cross-session isolation across the whole journey (`API_SPEC.md` §13).

        The narrow version of this lives in the report module's tests; here
        the two users' rows are created through the real journey, so the
        check covers ownership as actually established end-to-end.
        """
        _sign_up(client)
        response_id = _complete_questionnaire(client)
        image_id = _upload_photo(client)
        owner_analysis_id = _create_analysis(client, response_id, image_id)

        # A completely separate account (its own session, its own signup).
        other = _new_session(app)
        _sign_up(other)
        assert other.get(f"/api/v1/reports/{owner_analysis_id}").status_code == 404
        assert other.get(f"/api/v1/analysis/{owner_analysis_id}").status_code in (403, 404)
        assert other.get("/api/v1/reports").json()["data"]["total"] == 0
