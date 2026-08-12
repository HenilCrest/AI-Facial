"""Shared fixtures/helpers for the Phase 2 E2E journey suite (P2-QA-006–010,
`PHASE2_TASKS.md` §23).

Centralizing these here — rather than in `test_phase2_full_journey.py` and
importing its symbols from sibling test files — is a plain `conftest.py`
fixture-sharing setup: pytest auto-discovers fixtures defined here for
every test module in this directory, with no import needed and no `client`/
`settings` parameter-name collision with an imported fixture function
(`ruff` F811) the way importing fixtures across test modules would cause.

**Pose images:** every slot is submitted through the real
`PUT .../poses/{poseType}` endpoint and resolved through the real
`run_pose_validation_pipeline` (face detection, sharpness, lighting,
framing, obstruction all genuinely evaluated — `pose_correctness` itself is
always a BLK-06 pass-through placeholder in every environment, not just
this test). The one deliberate substitution is `_check_pose_specific_regions`
— the yaw-offset-banded region-visibility check — for the four turned
poses (`LEFT_PROFILE`/`RIGHT_PROFILE`/`LEFT_45`/`RIGHT_45`): the
procedurally-drawn synthetic face this suite uses everywhere else
(`tests.modules.analysis.cv.conftest.make_synthetic_face_bytes`) is drawn
dead-on frontal, so it genuinely passes `FRONT_FACE`/`SMILE` (frontal-ish
banding) and `TOP_OF_HEAD` (accepted unconditionally, also pending BLK-06)
without help — but is geometrically banded out for the four turned poses,
which have no public injection seam the way `pose_correctness` does.
Generating four more procedural images with defensible yaw geometry would
only re-test what `tests/modules/capture/test_pose_validation.py` already
covers exhaustively at the unit level; this journey's job is the *wiring*,
so those four patch `_check_pose_specific_regions` to pass for the
duration of their own submission only.

Phase 2 rows reach `facial_analyses.status = 'completed'` through the real
pipeline once CV+scoring both succeed (`AnalysisService.run_pipeline` ->
`_run_phase2_scoring_stage` -> `mark_phase2_processing_complete`) — but
`analysis_content` stays `None`, since the LLM narrative stage (Phase 7+)
still doesn't exist for Phase 2. Journey tests that need enriched
narrative content (e.g. for Before/After eligibility) still set
`analysis.analysis_content` manually as a stand-in for that not-yet-built
stage; they no longer need to set `status` themselves.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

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
from app.db.models.pose_image import POSE_TYPES
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.analysis.router import get_analysis_rate_limiter_dependency, get_analysis_service
from app.modules.analysis.router import router as analysis_router
from app.modules.analysis.service import AnalysisService
from app.modules.capture.pose_mutation_guard import finalize_pose_validation_if_still_validating
from app.modules.capture.pose_validation import (
    SiblingSignature,
    build_pose_validation_config,
    run_pose_validation_pipeline,
)
from app.modules.capture.repository import PoseCaptureSetRepository, PoseImageRepository
from app.modules.capture.router import get_pose_upload_rate_limiter_dependency
from app.modules.capture.router import router as capture_router
from app.modules.capture.service import VALIDATION_VERSION
from app.modules.capture.storage import PoseImageStorage
from app.modules.capture.validation_details import read_validation_details, write_validation_details
from app.modules.payment.router import get_checkout_rate_limiter_dependency, get_stripe_client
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
CHECKOUT_SESSION_ID = "cs_test_phase2_journey_1"
CHECKOUT_URL = "https://checkout.stripe.test/c/pay/cs_test_phase2_journey_1"
SIGNUP_PASSWORD = "correct-horse-battery-staple"

#: `FRONT_FACE`/`SMILE` pass the real frontal region check; `TOP_OF_HEAD`
#: is accepted unconditionally (pending BLK-06) — see module docstring.
#: The remaining four turned poses need `_check_pose_specific_regions`
#: patched for a dead-on-frontal synthetic image to resolve `VALID`.
TURNED_POSES = frozenset({"LEFT_PROFILE", "RIGHT_PROFILE", "LEFT_45", "RIGHT_45"})


# --------------------------------------------------------------------------
# External-system stub (Stripe only — Phase 2 rows never reach the LLM)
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
    def __init__(self) -> None:
        self.created_sessions: list[dict[str, Any]] = []

    def create_checkout_session(self, **kwargs: Any) -> _CheckoutSession:
        self.created_sessions.append(kwargs)
        session_id = f"{CHECKOUT_SESSION_ID}_{len(self.created_sessions)}"
        return _CheckoutSession(id=session_id, url=CHECKOUT_URL)

    def verify_and_parse_webhook_event(self, payload: bytes, signature_header: str) -> _FakeEvent:
        session_object = _FakeStripeObject(
            id=f"{CHECKOUT_SESSION_ID}_1", payment_intent="pi_phase2_journey"
        )
        return _FakeEvent(
            id="evt_phase2_journey_1",
            type="checkout.session.completed",
            data=_FakeStripeObject(object=session_object),
        )


class UnusedLLMClient:
    """Phase 2 rows never reach the LLM stage — see module docstring."""

    def generate(self, prompt_text: str) -> str:
        raise NotImplementedError("Phase 2 analyses must never invoke the LLM stage.")


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


@pytest.fixture()
def stripe_client() -> FakeStripeClient:
    return FakeStripeClient()


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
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
    monkeypatch: pytest.MonkeyPatch,
) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    def _get_settings() -> Settings:
        return settings

    def _permissive_limiter() -> InMemoryRateLimiter:
        return InMemoryRateLimiter(max_requests=1000, window_seconds=60)

    def _get_analysis_service() -> AnalysisService:
        return AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=QuestionnaireRepository(db_session),
            image_repository=UploadedImageRepository(db_session),
            storage=get_storage_backend(settings, settings.r2_images_bucket_name),
            llm_client=UnusedLLMClient(),
            db=db_session,
            capture_set_repository=PoseCaptureSetRepository(db_session),
            pose_image_repository=PoseImageRepository(db_session),
            settings=settings,
        )

    def _get_report_service() -> ReportService:
        return full_report_service(db_session, settings)

    monkeypatch.setattr(analysis_router_module, "run_pipeline_in_background", lambda *a, **k: None)
    monkeypatch.setattr(report_router_module, "_run_render_in_background", lambda *a, **k: None)

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = _get_settings
    application.dependency_overrides[get_stripe_client] = lambda: stripe_client
    application.dependency_overrides[get_analysis_rate_limiter_dependency] = _permissive_limiter
    application.dependency_overrides[get_checkout_rate_limiter_dependency] = _permissive_limiter
    application.dependency_overrides[get_pose_upload_rate_limiter_dependency] = _permissive_limiter
    application.dependency_overrides[get_analysis_service] = _get_analysis_service
    application.dependency_overrides[get_report_service] = _get_report_service

    for module_router in (
        auth_router,
        questionnaire_router,
        upload_router,
        capture_router,
        analysis_router,
        payment_router,
        report_router,
    ):
        application.include_router(module_router, prefix="/api/v1")
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app, base_url="https://testserver")


# --------------------------------------------------------------------------
# Shared journey-step helpers
# --------------------------------------------------------------------------


def sign_up(client: TestClient) -> str:
    response = client.post(
        "/api/v1/auth/signup",
        json={"email": f"phase2-journey-{uuid.uuid4()}@example.com", "password": SIGNUP_PASSWORD},
    )
    assert response.status_code == 201, response.text
    return str(response.json()["data"]["id"])


def _build_complete_answers(questions: list[dict[str, Any]]) -> dict[str, Any]:
    answers: dict[str, Any] = {}
    for question in questions:
        typed: QuestionDefinition = question  # type: ignore[assignment]
        if not question["required"] or not _is_shown(typed, answers):
            continue
        if question["type"] == "text":
            answers[question["id"]] = "Phase 2 journey test answer."
            continue
        options = _effective_options(typed, answers)
        assert options, f"Question {question['id']} is shown but has no selectable options."
        if question["type"] == "multi_select":
            limit = question.get("max_selections") or len(options)
            answers[question["id"]] = options[: min(2, limit)]
        else:
            answers[question["id"]] = options[0]
    return answers


def complete_questionnaire(client: TestClient) -> str:
    definition = client.get("/api/v1/questionnaire")
    assert definition.status_code == 200, definition.text
    questions = definition.json()["data"]["questions"]

    response = client.post(
        "/api/v1/questionnaire/responses",
        json={"responses": _build_complete_answers(questions), "completed": True},
    )
    assert response.status_code == 201, response.text
    return str(response.json()["data"]["id"])


def create_capture_set(client: TestClient) -> str:
    response = client.post("/api/v1/capture-sets")
    assert response.status_code == 201, response.text
    return str(response.json()["data"]["id"])


def pose_image_id(db_session: Session, capture_set_id: str, pose_type: str) -> str:
    slot = PoseImageRepository(db_session).get_slot(uuid.UUID(capture_set_id), pose_type)
    assert slot is not None
    return str(slot.id)


#: A distinct marker index per pose type so `complete_all_seven_poses`
#: never submits byte-identical images across slots — real seven-pose
#: captures never would either, and the cross-slot `duplicate_photo` check
#: (`capture/pose_validation.py`) would otherwise reject every pose after
#: the first for exactly that reason.
_POSE_MARKER_INDEXES: dict[str, int] = {
    pose_type: index for index, pose_type in enumerate(POSE_TYPES)
}


def submit_and_finalize_pose(
    client: TestClient,
    db_session: Session,
    settings: Settings,
    capture_set_id: str,
    pose_type: str,
) -> None:
    """Submit `pose_type` through the real API, then resolve it to `VALID`.

    Every check runs for real (face detection, sharpness, lighting,
    framing, cross-slot duplicate/identity); only `_check_pose_specific_regions`
    is patched for the four turned poses (`TURNED_POSES`) — see module
    docstring for why. Validation runs here directly (not via the
    background task the real API schedules — see `_pose_image_id`'s
    comment) so this stays deterministic and synchronous for E2E setup.
    """
    image_bytes = make_synthetic_face_bytes(marker_index=_POSE_MARKER_INDEXES[pose_type])
    response = client.put(
        f"/api/v1/capture-sets/{capture_set_id}/poses/{pose_type}",
        files={"file": (f"{pose_type.lower()}.jpg", image_bytes, "image/jpeg")},
        data={"capture_source": "upload"},
    )
    assert response.status_code == 202, response.text
    # The PUT response itself carries no `pose_image_id` (§6.2's response
    # shape is capture_set_id/pose_type/status/capture_source only), so the
    # row is looked up the same way `GET .../poses/{poseType}` would.
    image_id = uuid.UUID(pose_image_id(db_session, capture_set_id, pose_type))

    # Nothing is uploaded to storage by the PUT itself (validate-before-
    # upload) — build the same cross-slot signatures
    # `CaptureService.run_validation_pipeline` would from this capture
    # set's other already-VALID slots.
    image_repo = PoseImageRepository(db_session)
    sibling_signatures = tuple(
        SiblingSignature(
            pose_type=sibling.pose_type,
            content_hash=read_validation_details(sibling.validation_details)["content_hash"],
            identity_signature=read_validation_details(sibling.validation_details)[
                "identity_signature"
            ],
        )
        for sibling in image_repo.list_by_capture_set(uuid.UUID(capture_set_id))
        if sibling.id != image_id
        and sibling.status == "VALID"
        and sibling.validation_details is not None
    )

    config = build_pose_validation_config(settings)
    if pose_type in TURNED_POSES:
        with patch(
            "app.modules.capture.pose_validation._check_pose_specific_regions",
            return_value={"passed": True, "detail": "stubbed for E2E journey wiring test"},
        ):
            details = run_pose_validation_pipeline(
                pose_type, image_bytes, config, sibling_signatures=sibling_signatures
            )
    else:
        details = run_pose_validation_pipeline(
            pose_type, image_bytes, config, sibling_signatures=sibling_signatures
        )
    assert (
        details["overall_usable"] is True
    ), f"{pose_type} unexpectedly failed real validation: {details['rejection_reasons']}"

    capture_set = PoseCaptureSetRepository(db_session).get_by_id(uuid.UUID(capture_set_id))
    assert capture_set is not None
    storage = PoseImageStorage(get_storage_backend(settings, settings.r2_images_bucket_name))
    storage_reference = storage.save(
        capture_set.user_id, uuid.UUID(capture_set_id), pose_type, "image/jpeg", image_bytes
    )
    payload = write_validation_details(details)
    applied = finalize_pose_validation_if_still_validating(
        db_session,
        pose_image_id=image_id,
        validation_details=payload,
        validation_version=VALIDATION_VERSION,
        overall_usable=True,
        rejection_reason=None,
        storage_reference=storage_reference,
    )
    assert applied is True
    db_session.commit()


def complete_all_seven_poses(
    client: TestClient, db_session: Session, settings: Settings, capture_set_id: str
) -> None:
    for pose_type in POSE_TYPES:
        submit_and_finalize_pose(client, db_session, settings, capture_set_id, pose_type)


def create_checkout(client: TestClient, analysis_id: str) -> str:
    response = client.post("/api/v1/payments/checkout", json={"facial_analysis_id": analysis_id})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["status"] == "pending"
    return str(data["payment_id"])


def deliver_webhook(client: TestClient) -> None:
    response = client.post(
        "/api/v1/payments/webhook",
        content=b'{"id": "evt_phase2_journey_1"}',
        headers={"Stripe-Signature": "t=1,v1=fake-but-accepted-by-the-stub"},
    )
    assert response.status_code == 200, response.text


def full_report_service(db_session: Session, settings: Settings) -> ReportService:
    """A `ReportService` with every optional repository wired, matching
    `report/router.py::get_report_service`'s production wiring exactly —
    without this, `visual_evidence`/`before_after` silently degrade to
    empty rather than genuinely exercising those sections."""
    return ReportService(
        analysis_repository=FacialAnalysisRepository(db_session),
        report_file_repository=ReportFileRepository(db_session),
        storage=ReportStorage(get_storage_backend(settings, settings.r2_reports_bucket_name)),
        image_repository=UploadedImageRepository(db_session),
        image_storage=get_storage_backend(settings, settings.r2_images_bucket_name),
        questionnaire_repository=QuestionnaireRepository(db_session),
        enrichment_client=None,
        derived_asset_repository=AnalysisDerivedAssetRepository(db_session),
        pose_image_repository=PoseImageRepository(db_session),
        before_after_repository=BeforeAfterAssetRepository(db_session),
    )


def run_pipeline_now(db_session: Session, settings: Settings, analysis_id: str) -> None:
    """Run the real Phase 2 CV+scoring pipeline synchronously (background-task
    substitution, same rationale as `test_full_user_journey.py`'s helper)."""
    AnalysisService(
        analysis_repository=FacialAnalysisRepository(db_session),
        questionnaire_repository=QuestionnaireRepository(db_session),
        image_repository=UploadedImageRepository(db_session),
        storage=get_storage_backend(settings, settings.r2_images_bucket_name),
        llm_client=UnusedLLMClient(),
        db=db_session,
        capture_set_repository=PoseCaptureSetRepository(db_session),
        pose_image_repository=PoseImageRepository(db_session),
        settings=settings,
    ).run_pipeline(uuid.UUID(analysis_id))
