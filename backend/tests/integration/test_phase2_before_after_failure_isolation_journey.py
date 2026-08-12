"""Before/After failure-isolation E2E test (P2-QA-009, `PHASE2_TASKS.md` §23).

`PHASE2_TASKS.md` §23 pairs this with a legacy-regression E2E scenario —
that half is already satisfied by `test_full_user_journey.py`, which
automates the complete, unmodified Phase 1 single-photo journey end-to-end
(questionnaire -> upload -> analysis -> payment -> report -> PDF) with no
Phase 2 involvement at all; duplicating it here would just be the same
test under a different name. This file covers the second, Phase
2-specific half: a full Phase 2 journey through payment and scoring, with
Before/After generation forced to fail, confirming the report and PDF
both remain fully deliverable regardless (`PHASE2_ARCHITECTURE.md` §21 —
Before/After is a strictly optional enhancement, never a core failure).

**Why the failure needs no injected fault:** BLK-07 (`PHASE2_TASKS.md`
§25) is still open — no real image-generation provider has been selected,
so `before_after_provider.py`'s stub provider always settles as `failed`
in every environment today. This test relies on that already-guaranteed
outcome rather than injecting an artificial one.

**Why `analysis.status`/`analysis_content` are seeded directly:**
Before/After eligibility reads recommendations from `analysis_content`
(`before_after_eligibility.py`), which the real Phase 2 pipeline never
populates yet — narrative generation is a later stage this task set
doesn't build (`AnalysisService.run_pipeline`'s own docstring: a Phase 2
row never reaches `completed`). `test_phase14_optional_enhancement_isolation.py`
already established this exact substitution — "simulating the point once
the LLM narrative stage exists" — as the correct way to exercise
Before/After against a Phase 2 row today; this test reuses it rather than
inventing a second convention.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.modules.analysis.before_after_generation as before_after_generation
from app.core.config import Settings
from app.modules.analysis.before_after_generation import generate_before_after_for_analysis
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.report.repository import ReportFileRepository
from tests.integration.conftest import (
    complete_all_seven_poses,
    complete_questionnaire,
    create_capture_set,
    create_checkout,
    deliver_webhook,
    full_report_service,
    run_pipeline_now,
    sign_up,
)


class _SharedTestSession:
    """Makes `before_after_generation`'s own `SessionLocal()` calls
    transparent wrappers around this test's fixture-managed transaction
    (identical technique to `test_phase14_optional_enhancement_isolation.py`).
    """

    def __init__(self, inner: Session) -> None:
        self._inner = inner

    def __getattr__(self, name: str) -> object:
        return getattr(self._inner, name)

    def close(self) -> None:
        return None

    def commit(self) -> None:
        self._inner.flush()

    def rollback(self) -> None:
        self._inner.flush()


class TestBeforeAfterFailureIsolationJourney:
    def test_a_failed_before_after_attempt_still_leaves_a_complete_deliverable_report(
        self,
        client: TestClient,
        db_session: Session,
        settings: Settings,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # --- 1. The real Phase 2 journey through payment + scoring -----------
        sign_up(client)
        response_id = complete_questionnaire(client)
        capture_set_id = create_capture_set(client)
        complete_all_seven_poses(client, db_session, settings, capture_set_id)

        analysis_response = client.post(
            "/api/v1/analysis",
            json={
                "questionnaire_response_id": response_id,
                "pose_capture_set_id": capture_set_id,
            },
        )
        assert analysis_response.status_code == 202, analysis_response.text
        analysis_id = str(analysis_response.json()["data"]["id"])

        create_checkout(client, analysis_id)
        deliver_webhook(client)
        run_pipeline_now(db_session, settings, analysis_id)

        analysis = FacialAnalysisRepository(db_session).get_by_id(uuid.UUID(analysis_id))
        assert analysis is not None
        assert analysis.status == "completed"
        assert analysis.feature_scores is not None

        # --- 2. Simulate the not-yet-built narrative stage's content -----
        # (status is already "completed" via the real pipeline now — the
        # LLM narrative stage still doesn't exist, so `analysis_content`
        # itself still needs a manual stand-in for eligibility determination.)
        analysis.analysis_content = {"hair": {"recommendations": ["Try a shorter, textured cut."]}}
        db_session.flush()

        # --- 3. Force the real Before/After orchestrator to run and fail -----
        monkeypatch.setattr(
            before_after_generation, "SessionLocal", lambda: _SharedTestSession(db_session)
        )
        generate_before_after_for_analysis(uuid.UUID(analysis_id), settings)

        latest = BeforeAfterAssetRepository(db_session).list_latest_by_analysis(
            uuid.UUID(analysis_id)
        )
        assert latest, "The eligible 'hair' recommendation should have started an attempt."
        assert (
            latest["hair"].status == "failed"
        ), "BLK-07's stub provider always fails today — see module docstring."

        # --- 4. The report is still fully unlocked and deliverable -----------
        report = client.get(f"/api/v1/reports/{analysis_id}")
        assert report.status_code == 200, report.text
        data = report.json()["data"]
        assert data["is_unlocked"] is True
        assert data["capture_model"] == "phase2"
        assert data["scoring"]["feature_scores"], "Scoring output is unaffected by the failure."
        assert data["analysis_content"] is not None

        before_after = client.get(f"/api/v1/reports/{analysis_id}/before-after")
        assert before_after.status_code == 200, before_after.text
        assert before_after.json()["data"]["before_after"]["hair"]["status"] == "failed"

        # --- 5. The PDF still renders and downloads without corruption -------
        first_download = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert first_download.status_code == 202, first_download.text

        report_file = ReportFileRepository(db_session).get_latest(uuid.UUID(analysis_id))
        assert report_file is not None
        full_report_service(db_session, settings).render_and_store(
            report_file.id, uuid.UUID(analysis_id)
        )

        pdf = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert pdf.status_code == 200, pdf.text
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content.startswith(b"%PDF")
        assert len(pdf.content) > 1000
