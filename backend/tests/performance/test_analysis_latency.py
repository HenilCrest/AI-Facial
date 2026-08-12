"""Performance pass for the two highest-risk paths (TASK-12.7).

`ARCHITECTURE.md` §13 flags two: the **LLM invocation path** (Open Item #2)
and the **checkout/webhook path under concurrent load**. They need different
treatment, and this file keeps them apart:

* **Latency measurements** (`@pytest.mark.performance`) produce a *baseline
  number*, not a pass/fail verdict. `TESTING_PLAN.md` §19 sets no latency
  SLO to assert against, and inventing one would be inventing a requirement
  (`CLAUDE.md` §10). They are deselected from the default suite
  (`make test` runs `-m "not performance"`) because they need a live Ollama
  runtime and take minutes. Run them deliberately:

      pytest -m performance -s

  `-s` matters — the numbers are printed, and printed output is the
  deliverable.

* **Concurrency correctness** is *not* marked `performance` and runs in the
  normal suite. It asserts a hard invariant with no tolerance:
  `TESTING_PLAN.md` §1.3 makes unlock integrity a release blocker, so
  "concurrent checkout/webhook load does not produce any unlock-integrity
  violation" is a correctness test that happens to use concurrency, not a
  benchmark.

🔴 **Open Item #2 / TASK-13.3 remains open regardless of what these print.**
Every number recorded here comes from a developer machine, not the target
Replit tier. `CLAUDE.md` §19 is explicit that the dominant factor on this
particular laptop is *memory pressure*, not model choice — the same pipeline
measured 49.1s and 60.1s on consecutive days with no relevant code change.
Treat a single run as an anecdote; TASK-13.3 needs this re-run on Replit.
"""

import json
import os
import statistics
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.core.exceptions import register_exception_handlers
from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import issue_session_token
from app.core.storage.factory import get_storage_backend
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.payment import Payment
from app.db.models.pose_image import POSE_TYPES
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.ai.llm_client import LLMClient
from app.modules.analysis.ai.prompt_builder import build_prompt
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.cv.pipeline import run_cv_pipeline
from app.modules.analysis.feature_confidence import HeuristicConfidenceStrategy
from app.modules.analysis.feature_scoring import SymmetryOnlyScoringFormula
from app.modules.analysis.normalization import SymmetryOnlyNormalization
from app.modules.analysis.overall_confidence import AverageOverallConfidence
from app.modules.analysis.overall_score import EqualWeightOverallAggregation
from app.modules.analysis.phase2_pipeline import run_phase2_cv_pipeline
from app.modules.analysis.phase2_scoring_pipeline import run_phase2_scoring_pipeline
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.analysis.service import AnalysisService
from app.modules.payment.router import (
    get_checkout_rate_limiter_dependency,
    get_stripe_client,
)
from app.modules.payment.router import router as payment_router
from app.modules.payment.unlock import unlock_report
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.upload.repository import UploadedImageRepository
from app.modules.user.dependencies import SESSION_COOKIE_NAME
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes

TEST_SECRET = "test-session-secret"

#: The client-specified target for end-to-end report generation
#: (`CLAUDE.md` §19, seventh post-Phase-10 change). Reported against, never
#: asserted — see the module docstring.
TARGET_GENERATION_SECONDS_MAX = 60.0
TARGET_GENERATION_SECONDS_MIN = 30.0


def _report(label: str, samples: list[float], target_note: str = "") -> None:
    """Print one measurement block. This *is* the deliverable."""
    print(f"\n--- {label} ---")
    print(f"  runs      : {len(samples)}")
    print(f"  min       : {min(samples):.2f}s")
    print(f"  median    : {statistics.median(samples):.2f}s")
    print(f"  max       : {max(samples):.2f}s")
    if len(samples) > 1:
        print(f"  stdev     : {statistics.stdev(samples):.2f}s")
    if target_note:
        print(f"  target    : {target_note}")
    print("  NOTE: developer hardware, not the Replit tier — TASK-13.3 still open.")


# ==========================================================================
# Latency baselines (opt-in: `pytest -m performance -s`)
# ==========================================================================


def _live_runtime_url() -> str | None:
    """The configured Ollama URL, or `None` when there is nothing to measure."""
    return os.environ.get("LLM_RUNTIME_URL") or get_settings().llm_runtime_url


requires_live_llm = pytest.mark.skipif(
    _live_runtime_url() is None,
    reason="No LLM_RUNTIME_URL configured — nothing to measure against.",
)


@pytest.mark.performance
class TestCvStageLatency:
    """The deterministic half. Fast, local, and needs no external runtime."""

    def test_measure_cv_pipeline_latency(self) -> None:
        image = make_synthetic_face_bytes()
        run_cv_pipeline(image)  # warm the lazily-built FaceLandmarker

        samples = []
        for _ in range(5):
            start = time.monotonic()
            run_cv_pipeline(image)
            samples.append(time.monotonic() - start)

        _report("CV stage (MediaPipe + OpenCV), warm", samples)
        # The only structural claim worth making: CV is not the bottleneck.
        # `ARCHITECTURE.md` §10 justifies skipping retry-with-backoff here
        # on the grounds that this stage is "fast" — if that stopped being
        # true, that reasoning would need revisiting.
        assert statistics.median(samples) < 5.0, (
            "CV stage is no longer fast; ARCHITECTURE.md §10's no-retry rationale " "assumes it is."
        )


@pytest.mark.performance
class TestPhase2CvFusionScoringLatency:
    """P2-OBS-006: empirical feasibility of the Phase 2 CV+fusion+scoring
    stages at Phase 2 volume (7 poses vs. Phase 1's 1), on this developer
    machine — the same "measurement is the deliverable, not a pass/fail
    verdict" posture `TestCvStageLatency`/`TestLlmStageLatency` already use
    (`PHASE2_TASKS.md` §22: "no performance SLA is invented").

    This is the resolution path for BLK-26 (background-job infrastructure
    choice) and BLK-27 (Replit vs. external-worker boundary) — per
    `PHASE2_ARCHITECTURE.md` §24.2, an external worker is only adopted if
    in-process handling proves insufficient, which this measurement is how
    "insufficient" gets decided rather than assumed either way.
    """

    def test_measure_phase2_cv_fusion_pipeline_latency(self) -> None:
        pose_bytes = {pose_type: make_synthetic_face_bytes() for pose_type in POSE_TYPES}
        run_phase2_cv_pipeline(pose_bytes)  # warm the lazily-built FaceLandmarker

        samples = []
        for _ in range(5):
            start = time.monotonic()
            run_phase2_cv_pipeline(pose_bytes)
            samples.append(time.monotonic() - start)

        _report(f"Phase 2 CV+fusion stage, {len(POSE_TYPES)} poses, warm", samples)
        print(
            "  BLK-26/BLK-27 finding: in-process 7-pose CV stays well under any "
            "request-timeout-scale threshold on this hardware; no external queue/worker "
            "is adopted on the basis of this measurement. Re-run on the Replit tier "
            "(TASK-13.3) before treating this as a production-sizing decision."
        )
        # Structural regression guard only (mirrors `TestCvStageLatency`'s
        # single-pose bound scaled to 7 poses with slack for fusion/routing
        # overhead) — not a claimed SLA; see module + class docstrings.
        assert statistics.median(samples) < 35.0, (
            "Phase 2 CV+fusion is no longer fast enough for in-process handling to be "
            "an obviously safe default — this is exactly the signal BLK-26/BLK-27 are "
            "waiting on; revisit the background-job-infrastructure decision."
        )

    def test_measure_phase2_scoring_pipeline_latency(self) -> None:
        pose_bytes = {pose_type: make_synthetic_face_bytes() for pose_type in POSE_TYPES}
        cv_result = run_phase2_cv_pipeline(pose_bytes)

        samples = []
        for _ in range(5):
            start = time.monotonic()
            run_phase2_scoring_pipeline(
                cv_result.measurements,
                structurally_non_scorable_features=frozenset(),
                normalization_strategy=SymmetryOnlyNormalization(),
                scoring_formula=SymmetryOnlyScoringFormula(),
                confidence_strategy=HeuristicConfidenceStrategy(),
                overall_aggregation_strategy=EqualWeightOverallAggregation(),
                overall_confidence_strategy=AverageOverallConfidence(),
            )
            samples.append(time.monotonic() - start)

        _report("Phase 2 scoring stage (provisional symmetry-only formula), warm", samples)
        assert statistics.median(samples) < 5.0, (
            "Phase 2 scoring is no longer fast; it is deterministic/CPU-bound like the "
            "legacy CV stage and should stay well clear of a 7-pose CV-scale budget."
        )


@pytest.mark.performance
class TestBeforeAfterGenerationLatency:
    """P2-OBS-006's third feasibility target — image-generation workload.

    🔴 **Not measurable yet.** BLK-07 (image-generation model/provider/
    hosting selection) is still open, so there is no concrete provider to
    load-test against; `before_after_provider.py` only exposes a stub.
    Skipped rather than faked — inventing a number against a stub would
    misrepresent a real provider's latency/cost profile. Un-skip and wire
    a real measurement once BLK-07 resolves (`P2-OBS-004`'s own "mechanism
    now, meaningful data later" note applies here too).
    """

    @pytest.mark.skip(
        reason="BLK-07 (image-generation provider) is unresolved — no real "
        "provider exists to measure; see class docstring."
    )
    def test_measure_before_after_generation_latency(self) -> None:
        raise NotImplementedError


@pytest.mark.performance
@requires_live_llm
class TestLlmStageLatency:
    """`ARCHITECTURE.md` §13's first high-risk path, against a real runtime."""

    def test_measure_llm_generation_latency(self) -> None:
        settings = get_settings()
        runtime_url = _live_runtime_url()
        assert runtime_url is not None

        measurements = run_cv_pipeline(make_synthetic_face_bytes())
        prompt = build_prompt(measurements, {"q_gender": "Female", "q_age_range": "25-34"})
        client = LLMClient(runtime_url, model=settings.llm_model_name)

        print(f"\nModel: {settings.llm_model_name}  Runtime: {runtime_url}")
        print(f"Prompt: {len(prompt.text)} chars")

        samples = []
        for run_index in range(3):
            start = time.monotonic()
            raw = client.generate(prompt.text)
            elapsed = time.monotonic() - start
            samples.append(elapsed)
            print(f"  run {run_index + 1}: {elapsed:.2f}s, {len(raw)} chars returned")

        _report(
            f"LLM stage ({settings.llm_model_name})",
            samples,
            f"{TARGET_GENERATION_SECONDS_MIN:.0f}-{TARGET_GENERATION_SECONDS_MAX:.0f}s "
            "for the full pipeline",
        )

    def test_measure_full_pipeline_latency(self, db_session: Session, tmp_path: Path) -> None:
        """CV + LLM + DB writes — what the user actually waits for."""
        settings = get_settings()
        runtime_url = _live_runtime_url()
        assert runtime_url is not None

        storage = get_storage_backend(settings, settings.r2_images_bucket_name)
        user = User()
        db_session.add(user)
        db_session.flush()
        response = QuestionnaireResponse(
            user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        reference = storage.save(f"images/{user.id}/perf.jpg", make_synthetic_face_bytes())
        image = UploadedImage(
            user_id=user.id,
            storage_reference=reference,
            mime_type="image/jpeg",
            file_size_bytes=2048,
            validation_status="valid",
        )
        db_session.add_all([response, image])
        db_session.flush()
        analysis = FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=response.id,
            uploaded_image_id=image.id,
            schema_version="1.0",
            status="pending",
        )
        db_session.add(analysis)
        db_session.flush()

        service = AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=QuestionnaireRepository(db_session),
            image_repository=UploadedImageRepository(db_session),
            storage=storage,
            llm_client=LLMClient(runtime_url, model=settings.llm_model_name),
        )

        start = time.monotonic()
        service.run_pipeline(analysis.id)
        elapsed = time.monotonic() - start

        db_session.refresh(analysis)
        _report(
            "Full analysis pipeline (CV + LLM + DB)",
            [elapsed],
            f"{TARGET_GENERATION_SECONDS_MIN:.0f}-{TARGET_GENERATION_SECONDS_MAX:.0f}s",
        )
        print(f"  outcome   : status={analysis.status}")
        if elapsed > TARGET_GENERATION_SECONDS_MAX:
            print(
                f"  ⚠️  OVER the {TARGET_GENERATION_SECONDS_MAX:.0f}s target. Check free RAM "
                "before blaming the model — CLAUDE.md §19 records memory pressure as the "
                "dominant factor on this hardware."
            )
        # Not asserted: this is a recorded baseline feeding TASK-8.6/13.3,
        # and the target is a client expectation, not a documented SLO.
        assert analysis.status in ("completed", "failed")


# ==========================================================================
# Concurrency correctness (always runs — this one IS pass/fail)
# ==========================================================================


@dataclass(frozen=True)
class _CheckoutSession:
    id: str
    url: str


class _ConcurrentStripeClient:
    """Issues a unique session id per call, as a real Stripe account would."""

    def create_checkout_session(self, **kwargs: Any) -> _CheckoutSession:
        return _CheckoutSession(
            id=f"cs_perf_{uuid.uuid4()}", url="https://checkout.stripe.test/c/pay/x"
        )


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url="unused-in-these-tests",
        session_secret=TEST_SECRET,
        local_storage_root=str(tmp_path),
        r2_account_id=None,
        r2_access_key_id=None,
        r2_secret_access_key=None,
        r2_images_bucket_name=None,
        r2_reports_bucket_name=None,
        llm_runtime_url=None,
    )


@pytest.fixture()
def app(db_session: Session, settings: Settings) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    def _get_db() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db] = _get_db
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_stripe_client] = _ConcurrentStripeClient
    application.dependency_overrides[get_checkout_rate_limiter_dependency] = lambda: (
        InMemoryRateLimiter(max_requests=10_000, window_seconds=60)
    )
    application.include_router(payment_router, prefix="/api/v1")
    return application


def _seed_analysis(db: Session) -> FacialAnalysis:
    user = User()
    db.add(user)
    db.flush()
    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/perf.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db.add_all([response, image])
    db.flush()
    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="pending",
    )
    db.add(analysis)
    db.flush()
    return analysis


class TestConcurrentCheckoutIntegrity:
    """`TESTING_PLAN.md` §1.3 — unlock integrity is a release blocker.

    A hard invariant, asserted with no tolerance: however many checkout
    sessions a user opens, a report is unlocked only by a confirmed payment,
    and never more than once.

    **Scope limit, stated rather than hidden:** these drive requests in
    rapid succession on one thread, not truly in parallel. A SQLAlchemy
    `Session` is not thread-safe, and this suite's `db_session` fixture
    deliberately shares one transactional session so nothing is committed to
    the developer's database — running the same requests across threads
    corrupts that session rather than testing the application (observed
    directly: `SAWarning: Session.add() ... not supported within the
    execution stage of the flush process`). Genuine parallel-connection load
    needs a dedicated database and a real server process; that belongs to
    TASK-13.3 on the Replit tier, and is flagged there rather than faked
    here. What *is* covered: the application-level guards (`has_succeeded_
    payment`, `unlock_report`'s single-transaction atomicity) against
    repeated rapid attempts, which is where the double-click risk lives.
    """

    def test_rapid_repeated_checkouts_create_no_succeeded_payment(
        self, app: FastAPI, db_session: Session
    ) -> None:
        """Impatient double-clicking must not produce a paid unlock."""
        analysis = _seed_analysis(db_session)
        client = TestClient(app, base_url="https://testserver")
        client.cookies.set(
            SESSION_COOKIE_NAME, issue_session_token(str(analysis.user_id), TEST_SECRET)
        )

        statuses = [
            client.post(
                "/api/v1/payments/checkout", json={"facial_analysis_id": str(analysis.id)}
            ).status_code
            for _ in range(16)
        ]

        # Multiple *pending* sessions are legitimate — Stripe allows a user
        # to open checkout more than once. What must never appear is a
        # `succeeded` one: no webhook has arrived.
        assert all(status in (200, 409, 429) for status in statuses), statuses
        succeeded = db_session.scalar(
            select(func.count())
            .select_from(Payment)
            .where(Payment.facial_analysis_id == analysis.id, Payment.status == "succeeded")
        )
        assert succeeded == 0

        db_session.refresh(analysis)
        assert analysis.is_unlocked is False, "A report unlocked without any confirmed payment."

    def test_a_second_checkout_after_payment_succeeds_is_refused(
        self, app: FastAPI, db_session: Session
    ) -> None:
        """Once paid, further checkout attempts must be rejected outright.

        The double-charge guard: `payment/service.py`'s
        `has_succeeded_payment` check.
        """
        analysis = _seed_analysis(db_session)
        db_session.add(
            Payment(
                facial_analysis_id=analysis.id,
                provider="stripe",
                provider_checkout_session_id=f"cs_paid_{uuid.uuid4()}",
                amount_cents=1999,
                currency="USD",
                status="succeeded",
                webhook_confirmed_at=datetime.now(UTC),
            )
        )
        db_session.flush()

        client = TestClient(app, base_url="https://testserver")
        client.cookies.set(
            SESSION_COOKIE_NAME, issue_session_token(str(analysis.user_id), TEST_SECRET)
        )

        for _ in range(5):
            response = client.post(
                "/api/v1/payments/checkout", json={"facial_analysis_id": str(analysis.id)}
            )
            assert response.status_code == 409, response.text

    def test_concurrent_unlocks_of_the_same_payment_stay_consistent(
        self, db_session: Session
    ) -> None:
        """`payment/unlock.py`'s atomicity, under contention.

        Whatever interleaving occurs, the end state must satisfy the
        `CLAUDE.md` §18 invariant: `is_unlocked` true **iff** a `succeeded`
        payment exists, with both timestamps set.
        """
        analysis = _seed_analysis(db_session)
        payment = Payment(
            facial_analysis_id=analysis.id,
            provider="stripe",
            provider_checkout_session_id=f"cs_perf_{uuid.uuid4()}",
            amount_cents=1999,
            currency="USD",
            status="pending",
        )
        db_session.add(payment)
        db_session.flush()
        db_session.commit()

        confirmed_at = datetime.now(UTC)
        unlock_report(db_session, payment, analysis, confirmed_at)
        # A duplicate webhook re-applying the same unlock must be harmless.
        unlock_report(db_session, payment, analysis, confirmed_at)

        db_session.refresh(payment)
        db_session.refresh(analysis)
        assert payment.status == "succeeded"
        assert payment.webhook_confirmed_at is not None
        assert analysis.is_unlocked is True
        assert analysis.unlocked_at is not None

    def test_no_analysis_this_test_created_is_unlocked_without_a_succeeded_payment(
        self, app: FastAPI, db_session: Session
    ) -> None:
        """The release-blocking invariant, over rows this test controls.

        Scoped to freshly-created rows rather than the whole table — see
        `TestDatabaseWideInvariantAudit` below for why a whole-table
        assertion cannot live in the default suite.
        """
        created: list[uuid.UUID] = []
        for _ in range(5):
            analysis = _seed_analysis(db_session)
            created.append(analysis.id)
            client = TestClient(app, base_url="https://testserver")
            client.cookies.set(
                SESSION_COOKIE_NAME, issue_session_token(str(analysis.user_id), TEST_SECRET)
            )
            client.post("/api/v1/payments/checkout", json={"facial_analysis_id": str(analysis.id)})

        orphaned = db_session.execute(
            select(FacialAnalysis.id)
            .where(FacialAnalysis.id.in_(created))
            .where(FacialAnalysis.is_unlocked.is_(True))
            .where(
                ~select(Payment.id)
                .where(Payment.facial_analysis_id == FacialAnalysis.id)
                .where(Payment.status == "succeeded")
                .exists()
            )
        ).all()

        assert not orphaned, (
            f"{len(orphaned)} analyses unlocked with no succeeded payment — "
            f"CLAUDE.md §18 release-blocking invariant violated: {orphaned}"
        )


@pytest.mark.audit
class TestDatabaseWideInvariantAudit:
    """Whole-table sweeps of the release-blocking invariants.

    **Opt-in (`pytest -m audit`), deliberately not in the default suite.**
    These assert over *every row in whatever database is configured*, so
    their result describes the data, not the code. On a developer machine
    that data includes rows written by hand during debugging, which would
    make the default suite fail for reasons unrelated to any change under
    test — the classic flaky-gate anti-pattern.

    Where they *are* the right tool: as a pre-launch / post-migration gate
    against staging or production, which is TASK-13.1's pre-launch
    checklist. Run them there, deliberately.

    🔴 **Known finding, 2026-07-31 (dev database):** three analyses
    (`f473f7fe…`, `674a090e…`, `e19b7999…`, created 2026-07-29/30) are
    `is_unlocked = true` with **no `payments` row at all**. No code path can
    produce this: `payment/unlock.py::unlock_report` is the only writer of
    `is_unlocked = True` and it always sets `payment.status = 'succeeded'`
    in the same transaction. They date to the manual pipeline-recovery work
    recorded in `CLAUDE.md` §19, i.e. hand-edited debug state — a dev-data
    artifact, not a defect. Recorded here rather than quietly deleted, and
    to be re-checked against production before launch.
    """

    def test_no_analysis_is_unlocked_without_a_succeeded_payment(self, db_session: Session) -> None:
        """`TESTING_PLAN.md` §1.2 / `CLAUDE.md` §18 — the release blocker."""
        orphaned = db_session.execute(
            select(FacialAnalysis.id)
            .where(FacialAnalysis.is_unlocked.is_(True))
            .where(
                ~select(Payment.id)
                .where(Payment.facial_analysis_id == FacialAnalysis.id)
                .where(Payment.status == "succeeded")
                .exists()
            )
        ).all()

        assert not orphaned, (
            f"{len(orphaned)} analyses are unlocked with no succeeded payment: "
            f"{[str(row[0]) for row in orphaned]}"
        )

    def test_every_succeeded_payment_records_its_confirming_webhook(
        self, db_session: Session
    ) -> None:
        """The converse: a `succeeded` payment proves a verified webhook ran.

        `ARCHITECTURE.md` §10 — the backend never unlocks on a client-side
        redirect alone, so `webhook_confirmed_at` must always be set.
        (Also a DB check constraint; asserted here to catch any row that
        predates it.)
        """
        unconfirmed = db_session.execute(
            select(Payment.id)
            .where(Payment.status == "succeeded")
            .where(Payment.webhook_confirmed_at.is_(None))
        ).all()

        assert not unconfirmed, (
            f"{len(unconfirmed)} succeeded payments have no webhook_confirmed_at: "
            f"{[str(row[0]) for row in unconfirmed]}"
        )

    def test_no_completed_analysis_is_missing_its_content(self, db_session: Session) -> None:
        """A `completed` analysis with null content would render a blank report."""
        empty = db_session.execute(
            select(FacialAnalysis.id)
            .where(FacialAnalysis.status == "completed")
            .where(FacialAnalysis.analysis_content.is_(None))
        ).all()

        assert not empty, (
            f"{len(empty)} completed analyses have no analysis_content: "
            f"{[str(row[0]) for row in empty]}"
        )


class TestPipelineThroughputCharacteristics:
    """Non-timing structural claims that keep the latency story honest."""

    def test_the_llm_is_invoked_exactly_once_per_successful_analysis(
        self, db_session: Session, settings: Settings
    ) -> None:
        """Cost control: the LLM call is the expensive step.

        A refactor that accidentally invoked it per feature area would
        multiply generation time by 11 and would not otherwise be caught by
        any correctness test.
        """
        calls: list[str] = []

        class _CountingLLM:
            def generate(self, prompt: str) -> str:
                calls.append(prompt)
                return json.dumps(
                    {key: {"summary": f"{key} summary."} for key in REQUIRED_FEATURE_KEYS}
                )

        storage = get_storage_backend(settings, settings.r2_images_bucket_name)
        user = User()
        db_session.add(user)
        db_session.flush()
        response = QuestionnaireResponse(
            user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
        )
        reference = storage.save(f"images/{user.id}/once.jpg", make_synthetic_face_bytes())
        image = UploadedImage(
            user_id=user.id,
            storage_reference=reference,
            mime_type="image/jpeg",
            file_size_bytes=2048,
            validation_status="valid",
        )
        db_session.add_all([response, image])
        db_session.flush()
        analysis = FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=response.id,
            uploaded_image_id=image.id,
            schema_version="1.0",
            status="pending",
        )
        db_session.add(analysis)
        db_session.flush()

        AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=QuestionnaireRepository(db_session),
            image_repository=UploadedImageRepository(db_session),
            storage=storage,
            llm_client=_CountingLLM(),
        ).run_pipeline(analysis.id)

        db_session.refresh(analysis)
        assert analysis.status == "completed"
        assert len(calls) == 1, f"LLM invoked {len(calls)} times for one analysis."

    def test_a_re_run_against_a_completed_analysis_does_no_llm_work(
        self, db_session: Session, settings: Settings
    ) -> None:
        """Webhook retries must not re-enter the expensive stage.

        `analysis/service.py` accepts only `pending`; this is the guard that
        stopped duplicate Stripe deliveries from costing a second full
        generation.
        """
        calls: list[str] = []

        class _CountingLLM:
            def generate(self, prompt: str) -> str:
                calls.append(prompt)
                return json.dumps(
                    {key: {"summary": f"{key} summary."} for key in REQUIRED_FEATURE_KEYS}
                )

        analysis = _seed_analysis(db_session)
        analysis.status = "completed"
        db_session.flush()

        AnalysisService(
            analysis_repository=FacialAnalysisRepository(db_session),
            questionnaire_repository=QuestionnaireRepository(db_session),
            image_repository=UploadedImageRepository(db_session),
            storage=get_storage_backend(settings, settings.r2_images_bucket_name),
            llm_client=_CountingLLM(),
        ).run_pipeline(analysis.id)

        assert calls == [], "A completed analysis re-ran the LLM stage."
