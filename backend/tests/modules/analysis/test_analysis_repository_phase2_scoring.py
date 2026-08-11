"""Integration tests for the Phase 6 scoring write path (P2-SCORE-007/008)."""

import uuid

import pytest
from sqlalchemy.orm import Session

from app.db.models.questionnaire_response import QuestionnaireResponse
from app.db.models.uploaded_image import UploadedImage
from app.db.models.user import User
from app.modules.analysis.feature_scores import FEATURE_KEYS, build_feature_score, write_feature_scores
from app.modules.analysis.repository import (
    AnalysisAlreadyScoredError,
    FacialAnalysisRepository,
)


def _make_inputs(db_session: Session) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    user = User()
    db_session.add(user)
    db_session.flush()

    questionnaire_response = QuestionnaireResponse(
        user_id=user.id, responses={"q_gender": "Female"}
    )
    image = UploadedImage(
        user_id=user.id,
        storage_reference="images/user/token.jpg",
        mime_type="image/jpeg",
        file_size_bytes=1024,
        validation_status="valid",
    )
    db_session.add_all([questionnaire_response, image])
    db_session.flush()

    return user.id, questionnaire_response.id, image.id


def _feature_scores_payload() -> dict:
    entry = build_feature_score(
        scoring_status="insufficient_evidence",
        score=None,
        confidence=None,
        signals=[],
        measurements_used=[],
        poses_used=[],
        explanation_inputs={},
    )
    return write_feature_scores({feature: entry for feature in FEATURE_KEYS})


class TestSavePhase2ScoringResults:
    def test_persists_scoring_fields_without_completing_the_row(self, db_session: Session) -> None:
        repo = FacialAnalysisRepository(db_session)
        user_id, questionnaire_response_id, image_id = _make_inputs(db_session)
        analysis = repo.create_pending(user_id, questionnaire_response_id, image_id)

        repo.save_phase2_scoring_results(
            analysis,
            feature_scores=_feature_scores_payload(),
            overall_score=None,
            overall_confidence=None,
            overall_score_contributing_features=[],
            scoring_version="phase6-scoring-unconfigured-v1",
        )

        assert analysis.feature_scores is not None
        assert analysis.scoring_version == "phase6-scoring-unconfigured-v1"
        assert analysis.status == "pending"  # scoring alone never advances status

    def test_never_writes_analysis_content(self, db_session: Session) -> None:
        repo = FacialAnalysisRepository(db_session)
        user_id, questionnaire_response_id, image_id = _make_inputs(db_session)
        analysis = repo.create_pending(user_id, questionnaire_response_id, image_id)

        repo.save_phase2_scoring_results(
            analysis,
            feature_scores=_feature_scores_payload(),
            overall_score=74.0,
            overall_confidence="Medium",
            overall_score_contributing_features=["jaw"],
            scoring_version="phase6-scoring-unconfigured-v1",
        )

        assert analysis.analysis_content is None

    def test_second_write_on_the_same_row_is_rejected(self, db_session: Session) -> None:
        repo = FacialAnalysisRepository(db_session)
        user_id, questionnaire_response_id, image_id = _make_inputs(db_session)
        analysis = repo.create_pending(user_id, questionnaire_response_id, image_id)

        repo.save_phase2_scoring_results(
            analysis,
            feature_scores=_feature_scores_payload(),
            overall_score=None,
            overall_confidence=None,
            overall_score_contributing_features=[],
            scoring_version="phase6-scoring-unconfigured-v1",
        )

        with pytest.raises(AnalysisAlreadyScoredError):
            repo.save_phase2_scoring_results(
                analysis,
                feature_scores=_feature_scores_payload(),
                overall_score=99.0,
                overall_confidence="High",
                overall_score_contributing_features=[],
                scoring_version="phase6-scoring-unconfigured-v2",
            )

    def test_original_scoring_values_survive_a_rejected_rewrite(self, db_session: Session) -> None:
        repo = FacialAnalysisRepository(db_session)
        user_id, questionnaire_response_id, image_id = _make_inputs(db_session)
        analysis = repo.create_pending(user_id, questionnaire_response_id, image_id)

        repo.save_phase2_scoring_results(
            analysis,
            feature_scores=_feature_scores_payload(),
            overall_score=None,
            overall_confidence=None,
            overall_score_contributing_features=[],
            scoring_version="phase6-scoring-unconfigured-v1",
        )

        with pytest.raises(AnalysisAlreadyScoredError):
            repo.save_phase2_scoring_results(
                analysis,
                feature_scores=_feature_scores_payload(),
                overall_score=99.0,
                overall_confidence="High",
                overall_score_contributing_features=[],
                scoring_version="phase6-scoring-unconfigured-v2",
            )

        assert analysis.scoring_version == "phase6-scoring-unconfigured-v1"
        assert analysis.overall_score is None
