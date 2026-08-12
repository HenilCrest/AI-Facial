"""Phase 2 end-to-end happy-path journey test (P2-QA-006, `PHASE2_TASKS.md` §23).

Automates the confirmed Phase 2 journey — questionnaire -> seven-pose
capture -> validation -> Start Analysis -> payment -> enriched report ->
PDF download — against a **real test database**, mounting every module's
router on one app exactly like `test_full_user_journey.py` does for the
legacy path. Fixtures and step helpers are shared via `conftest.py` (see
its module docstring for the pose-image/validation-substitution rationale
and why Phase 2 rows never reach `status == "completed"`).
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models.pose_image import POSE_TYPES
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


class TestPhase2FullJourney:
    def test_questionnaire_to_capture_to_analysis_to_payment_to_enriched_report(
        self,
        client: TestClient,
        db_session: Session,
        settings: Settings,
    ) -> None:
        # --- 0. Sign up -----------------------------------------------------
        sign_up(client)

        # --- 1. Questionnaire -------------------------------------------------
        response_id = complete_questionnaire(client)

        # --- 2. Seven-pose capture ---------------------------------------------
        capture_set_id = create_capture_set(client)
        complete_all_seven_poses(client, db_session, settings, capture_set_id)

        progress = client.get(f"/api/v1/capture-sets/{capture_set_id}")
        assert progress.status_code == 200
        progress_data = progress.json()["data"]
        assert progress_data["poses_completed"] == 7
        assert progress_data["can_start_analysis"] is True
        for pose_type in POSE_TYPES:
            assert progress_data["poses"][pose_type]["status"] == "VALID"

        # --- 3. Start Analysis (freezes the capture set) -----------------------
        analysis_response = client.post(
            "/api/v1/analysis",
            json={"questionnaire_response_id": response_id, "pose_capture_set_id": capture_set_id},
        )
        assert analysis_response.status_code == 202, analysis_response.text
        analysis_data = analysis_response.json()["data"]
        assert analysis_data["status"] == "pending"
        analysis_id = str(analysis_data["id"])

        frozen_set = client.get(f"/api/v1/capture-sets/{capture_set_id}")
        assert frozen_set.json()["data"]["status"] == "frozen"

        # Pay-before-generation: nothing scored or unlocked yet.
        before_payment = client.get(f"/api/v1/analysis/{analysis_id}")
        assert before_payment.status_code == 200
        assert before_payment.json()["data"]["is_unlocked"] is False

        # --- 4. Payment ----------------------------------------------------
        payment_id = create_checkout(client, analysis_id)
        deliver_webhook(client)
        assert client.get(f"/api/v1/payments/{payment_id}").json()["data"]["status"] == "succeeded"

        # --- 5. Generation (CV + scoring; scheduled by the webhook in prod) ---
        run_pipeline_now(db_session, settings, analysis_id)

        # --- 6. Enriched report ----------------------------------------------
        report = client.get(f"/api/v1/reports/{analysis_id}")
        assert report.status_code == 200
        data = report.json()["data"]
        assert data["is_unlocked"] is True
        assert data["capture_model"] == "phase2"
        assert "scoring" in data, "Phase 6 scoring must have run and be exposed post-payment."
        scoring = data["scoring"]
        assert scoring["feature_scores"], "Every report feature should have a scoring entry."
        # No fabricated placeholder score anywhere (`PHASE2_API_SPEC.md` §16).
        for feature_score in scoring["feature_scores"].values():
            if feature_score["scoring_status"] != "scorable_with_score":
                assert feature_score["score"] is None

        # The report now appears on the dashboard list with its capture model.
        listing = client.get("/api/v1/reports")
        assert listing.status_code == 200
        entry = next(r for r in listing.json()["data"]["reports"] if r["id"] == analysis_id)
        assert entry["is_unlocked"] is True
        assert entry["capture_model"] == "phase2"

        # --- 7. PDF -------------------------------------------------------
        first_download = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert first_download.status_code == 202, "First download schedules generation."

        report_file = ReportFileRepository(db_session).get_latest(uuid.UUID(analysis_id))
        assert report_file is not None
        full_report_service(db_session, settings).render_and_store(
            report_file.id, uuid.UUID(analysis_id)
        )

        pdf = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert pdf.status_code == 200, pdf.text
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content.startswith(b"%PDF")
        assert len(pdf.content) > 1000, "PDF is implausibly small to hold a full enriched report."
