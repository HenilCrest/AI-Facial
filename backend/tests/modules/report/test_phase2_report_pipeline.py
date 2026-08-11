"""Integration tests for the Phase 2 report data-pipeline legacy/Phase 2
discriminator (P2-RPT-011)."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.core.report_features import REPORT_FEATURES
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_capture_set import PoseCaptureSet
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.feature_scores import build_feature_score, write_feature_scores
from app.modules.report.phase2_report_pipeline import assemble_report_narrative_context


def _make_user(db_session: Session) -> User:
    user = User()
    db_session.add(user)
    db_session.flush()
    return user


def _make_questionnaire_response(db_session: Session, user: User) -> QuestionnaireResponse:
    response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}, completed_at=datetime.now(UTC)
    )
    db_session.add(response)
    db_session.flush()
    return response


def _feature_scores_payload() -> dict:
    entry = build_feature_score(
        scoring_status="scorable_with_score",
        score=70.0,
        confidence="Medium",
        signals=["symmetry"],
        measurements_used=["jaw-1"],
        poses_used=["FRONT_FACE"],
        explanation_inputs={"reason": "example"},
    )
    return write_feature_scores({feature: entry for feature in REPORT_FEATURES})


def _make_legacy_analysis(db_session: Session, user: User) -> FacialAnalysis:
    response = _make_questionnaire_response(db_session, user)
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/abc.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add(image)
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        uploaded_image_id=image.id,
        schema_version="1.0",
        status="completed",
        analysis_content={"hair": {"summary": "Legacy summary."}},
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis


def _make_phase2_analysis(db_session: Session, user: User) -> FacialAnalysis:
    response = _make_questionnaire_response(db_session, user)
    capture_set = PoseCaptureSet(user_id=user.id)
    db_session.add(capture_set)
    db_session.flush()

    analysis = FacialAnalysis(
        user_id=user.id,
        questionnaire_response_id=response.id,
        pose_capture_set_id=capture_set.id,
        schema_version="1.0",
        status="processing",
        feature_scores=_feature_scores_payload(),
        overall_score=75.0,
        overall_confidence="High",
        overall_score_contributing_features=["jaw"],
    )
    db_session.add(analysis)
    db_session.flush()
    return analysis


class TestAssembleReportNarrativeContext:
    def test_legacy_row_returns_none(self, db_session: Session) -> None:
        user = _make_user(db_session)
        analysis = _make_legacy_analysis(db_session, user)

        assert assemble_report_narrative_context(analysis, {"q_gender": "Female"}) is None

    def test_phase2_row_returns_full_context(self, db_session: Session) -> None:
        user = _make_user(db_session)
        analysis = _make_phase2_analysis(db_session, user)

        context = assemble_report_narrative_context(analysis, {"q_gender": "Female"})

        assert context is not None
        assert set(context.features.keys()) == set(REPORT_FEATURES)
        assert set(context.recommendations.keys()) == set(REPORT_FEATURES)
        assert context.overview["overall_score_context"]["overall_score"] == 75.0
        assert context.closing["categories"] == (
            "key_takeaways",
            "strengths",
            "areas_for_improvement",
            "next_steps",
        )

    def test_phase2_row_with_no_scoring_yet_still_returns_all_eleven_features(
        self, db_session: Session
    ) -> None:
        user = _make_user(db_session)
        response = _make_questionnaire_response(db_session, user)
        capture_set = PoseCaptureSet(user_id=user.id)
        db_session.add(capture_set)
        db_session.flush()
        analysis = FacialAnalysis(
            user_id=user.id,
            questionnaire_response_id=response.id,
            pose_capture_set_id=capture_set.id,
            schema_version="1.0",
            status="processing",
        )
        db_session.add(analysis)
        db_session.flush()

        context = assemble_report_narrative_context(analysis, {})

        assert context is not None
        assert set(context.features.keys()) == set(REPORT_FEATURES)
        for feature_context in context.features.values():
            assert feature_context.scoring_status is None
            assert feature_context.score is None
