"""PDF smoke test (P2-QA-010, `PHASE2_TASKS.md` §23).

`tests/modules/report/test_pdf_generator.py` already exhaustively covers
`generate_report_pdf`'s structure against hand-built fixture content
(chart geometry, pose gallery, Before/After, per-feature sections, page
counts). This test's distinct job — "automate generation of a
representative enriched-report PDF" — is to prove the *real* end-to-end
pipeline (seven-pose capture -> payment -> CV -> scoring -> render)
actually reaches `generate_report_pdf` with genuine content and produces
a structurally sound, uncorrupted document, not just that isolated calls
to the generator function work.
"""

import io
import uuid

from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.report_features import REPORT_FEATURES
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

#: Section markers spanning cover through closing summary
#: (`REPORT_TEMPLATE.md` structure, `pdf_generator.py`'s own headings).
_EXPECTED_SECTION_MARKERS = (
    "Facial Analysis Report",  # Cover
    "About This Report",
    "Overview",
    "Your Photo Evidence",  # Pose gallery (Phase 2 only)
    "Recommendations",  # Closing summary
    "Appendix",
)


class TestEnrichedReportPdfSmoke:
    def test_a_real_phase2_pipeline_run_produces_an_uncorrupted_pdf_with_every_section(
        self, client: TestClient, db_session: Session, settings: Settings
    ) -> None:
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

        first_download = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert first_download.status_code == 202, first_download.text

        report_file = ReportFileRepository(db_session).get_latest(uuid.UUID(analysis_id))
        assert report_file is not None
        full_report_service(db_session, settings).render_and_store(
            report_file.id, uuid.UUID(analysis_id)
        )

        pdf_response = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert pdf_response.status_code == 200, pdf_response.text
        assert pdf_response.headers["content-type"] == "application/pdf"

        # --- Opens without corruption -----------------------------------
        reader = PdfReader(io.BytesIO(pdf_response.content))
        assert len(reader.pages) >= 12, (
            "An 11-report-feature enriched PDF (cover + overview + 11 feature "
            "sections + closing + appendix) should be substantially multi-page."
        )

        full_text = "\n".join(page.extract_text() or "" for page in reader.pages)

        # --- Contains every expected section, cover through closing ------
        missing = [marker for marker in _EXPECTED_SECTION_MARKERS if marker not in full_text]
        assert not missing, f"PDF is missing expected sections: {missing}"

        # --- The eleven confirmed report-feature areas are all present ---
        # (`pdf_generator.py::_FEATURE_DISPLAY_NAMES` — every key is its
        # own simple title-cased display name).
        for feature in REPORT_FEATURES:
            assert (
                feature.title() in full_text
            ), f"Feature section for {feature!r} not found in rendered PDF text."
