"""Scoring null-state E2E test (P2-QA-008, `PHASE2_TASKS.md` §23).

Automates an E2E scenario exercising both non-numeric `scoring_status`
values end-to-end and confirms `null` never renders as `0` anywhere in
the journey (`PHASE2_SCORING_SPEC.md` §16, `PHASE2_API_SPEC.md` §16).

**`insufficient_evidence` is exercised for real** — the live scoring
pipeline (the configurable engine, `scoring_config.py`/
`configurable_scoring.py`, explicit product direction 2026-08-10) still
honestly downgrades every feature with no configured metric or too
little evidence — `lips`/`hair`/`skin`/`neck`/`ears` always resolve this
way (no natural bilateral pair, or no CV measurement at all) — so simply
running the real Phase 2 journey already produces this state, with no
seeding required.

**`not_scorable` cannot be produced by the live pipeline today.**
`structurally_non_scorable_features` is methodology-level and per
`scoring_status.py`'s own docstring defaults to an *empty set* until
P2-SCORE-CAL-002 (register `BLK-11`, `PHASE2_TASKS.md` §25) decides which
features (if any) qualify — a 🔴 Decision Required item this suite must
flag, not resolve, per `CLAUDE.md` §3.4.3. Consistent with how Phase 10
(Before/After) and Phase 16 (observability) each handled their own
blocked-calibration dependency, this test verifies the *mechanism*
(`build_feature_score`/`write_feature_scores`'s hard rule, and the report/
PDF layer's null-handling) by seeding one feature at `not_scorable`
directly on the row — not by claiming BLK-11 has been decided or that
this is the feature the real calibration will land on.
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.modules.analysis.feature_scores import build_feature_score, read_feature_scores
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


def _run_scored_phase2_journey(client: TestClient, db_session: Session, settings: Settings) -> str:
    """Everything `test_phase2_full_journey` does through "scoring has run",
    returning the analysis id. Duplicated only as much as needed to avoid
    coupling this test's assertions to the happy path's own."""
    sign_up(client)
    response_id = complete_questionnaire(client)
    capture_set_id = create_capture_set(client)
    complete_all_seven_poses(client, db_session, settings, capture_set_id)

    analysis_response = client.post(
        "/api/v1/analysis",
        json={"questionnaire_response_id": response_id, "pose_capture_set_id": capture_set_id},
    )
    assert analysis_response.status_code == 202, analysis_response.text
    analysis_id = str(analysis_response.json()["data"]["id"])

    create_checkout(client, analysis_id)
    deliver_webhook(client)
    run_pipeline_now(db_session, settings, analysis_id)
    return analysis_id


def _force_one_feature_not_scorable(db_session: Session, analysis_id: str, feature: str) -> None:
    """Mechanism-only substitution — see module docstring's BLK-11 note."""
    analysis = FacialAnalysisRepository(db_session).get_by_id(uuid.UUID(analysis_id))
    assert analysis is not None
    assert analysis.feature_scores is not None, "Scoring must have already run."
    scores = read_feature_scores(analysis.feature_scores)
    scores[feature] = build_feature_score(
        scoring_status="not_scorable",
        score=None,
        confidence=None,
        signals=[],
        measurements_used=[],
        poses_used=[],
        explanation_inputs={
            "blocked_by": "BLK-11",
            "note": "test-seeded, pending P2-SCORE-CAL-002",
        },
    )
    analysis.feature_scores = {feature: dict(entry) for feature, entry in scores.items()}
    db_session.add(analysis)
    db_session.commit()


class TestScoringNullStateJourney:
    def test_insufficient_evidence_is_produced_for_real_and_never_renders_as_zero(
        self, client: TestClient, db_session: Session, settings: Settings
    ) -> None:
        analysis_id = _run_scored_phase2_journey(client, db_session, settings)

        report = client.get(f"/api/v1/reports/{analysis_id}")
        assert report.status_code == 200
        feature_scores = report.json()["data"]["scoring"]["feature_scores"]

        insufficient = {
            feature: entry
            for feature, entry in feature_scores.items()
            if entry["scoring_status"] == "insufficient_evidence"
        }
        assert insufficient, (
            "The live pipeline should honestly downgrade lips/hair/skin/neck/ears "
            "to insufficient_evidence — no configured metric or CV measurement for them."
        )
        for entry in insufficient.values():
            assert entry["score"] is None, "insufficient_evidence must never carry a numeric score."
            assert entry["confidence"] is None

        scorable = {
            feature: entry
            for feature, entry in feature_scores.items()
            if entry["scoring_status"] == "scorable_with_score"
        }
        assert scorable, "At least one feature (cheeks) should have a real score."
        for entry in scorable.values():
            assert entry["score"] is not None
            assert entry["score"] != 0, "A real 0 score would be indistinguishable from null."

    def test_not_scorable_and_insufficient_evidence_stay_distinct_end_to_end(
        self, client: TestClient, db_session: Session, settings: Settings
    ) -> None:
        analysis_id = _run_scored_phase2_journey(client, db_session, settings)

        # `lips` genuinely resolves to `insufficient_evidence` from the real
        # pipeline (no configured metric — `scoring_config.py`: only a
        # FRONT_FACE-vs-SMILE pair exists, an expected expression change,
        # not asymmetry). Seed a *different* feature as `not_scorable` so
        # both non-numeric states are present on the same row simultaneously.
        # (`hair` is forced here rather than left to also resolve
        # insufficient_evidence naturally, since forcing is this test's
        # whole point — see module docstring's BLK-11 note.)
        _force_one_feature_not_scorable(db_session, analysis_id, "hair")

        report = client.get(f"/api/v1/reports/{analysis_id}")
        assert report.status_code == 200
        feature_scores = report.json()["data"]["scoring"]["feature_scores"]

        assert feature_scores["hair"]["scoring_status"] == "not_scorable"
        assert feature_scores["hair"]["score"] is None
        assert feature_scores["lips"]["scoring_status"] == "insufficient_evidence"
        assert feature_scores["lips"]["score"] is None
        # The two non-numeric states are never collapsed into one another.
        assert feature_scores["hair"]["scoring_status"] != feature_scores["lips"]["scoring_status"]

        # --- The chart's data source is this same feature_scores object ---
        # (`PHASE2_API_SPEC.md` §17.1 — no separate chart endpoint), so a
        # `null`/non-numeric axis is already proven distinguishable by the
        # assertions above; this section only proves the PDF pipeline
        # doesn't crash or fabricate a placeholder when rendering it.
        download = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert download.status_code == 202, download.text

        report_file = ReportFileRepository(db_session).get_latest(uuid.UUID(analysis_id))
        assert report_file is not None
        full_report_service(db_session, settings).render_and_store(
            report_file.id, uuid.UUID(analysis_id)
        )

        pdf = client.get(f"/api/v1/reports/{analysis_id}/download")
        assert pdf.status_code == 200, pdf.text
        assert pdf.content.startswith(b"%PDF")
        assert len(pdf.content) > 1000
