"""Unit tests for Phase 2 report context-assembly primitives (P2-RPT-001–004)."""

from app.modules.report.phase2_context import (
    assemble_evidence_context,
    assemble_overall_score_context,
    assemble_pose_context,
    assemble_questionnaire_context,
    assemble_score_context,
)


class TestAssembleQuestionnaireContext:
    def test_returns_responses_unchanged(self) -> None:
        responses = {"q_gender": "Female", "q_skin_type": "oily"}

        assert assemble_questionnaire_context(responses) == responses

    def test_does_not_mutate_the_source_dict(self) -> None:
        responses = {"q_gender": "Female"}
        result = assemble_questionnaire_context(responses)
        result["injected"] = "value"

        assert "injected" not in responses

    def test_handles_none_gracefully(self) -> None:
        assert assemble_questionnaire_context(None) == {}


class TestAssembleEvidenceContext:
    def test_reads_only_allowlisted_fields(self) -> None:
        feature_score = {
            "scoring_status": "scorable_with_score",
            "score": 72.5,
            "signals": ["bilateral_symmetry"],
            "measurements_used": ["jaw-angle-1"],
            "poses_used": ["FRONT_FACE"],
            "explanation_inputs": {"reason": "profile-angle consistency"},
        }

        context = assemble_evidence_context(feature_score)

        assert context == {
            "signals": ["bilateral_symmetry"],
            "measurements_used": ["jaw-angle-1"],
            "explanation_inputs": {"reason": "profile-angle consistency"},
        }
        # Never leaks raw score/status/poses fields into the evidence context.
        assert "score" not in context
        assert "scoring_status" not in context
        assert "poses_used" not in context

    def test_handles_missing_feature_score_gracefully(self) -> None:
        assert assemble_evidence_context(None) == {
            "signals": [],
            "measurements_used": [],
            "explanation_inputs": {},
        }

    def test_handles_none_feature_score_dict_entries(self) -> None:
        assert assemble_evidence_context({}) == {
            "signals": [],
            "measurements_used": [],
            "explanation_inputs": {},
        }


class TestAssembleScoreContext:
    def test_scorable_feature(self) -> None:
        feature_score = {"scoring_status": "scorable_with_score", "score": 72.5, "confidence": "High"}

        assert assemble_score_context(feature_score) == {
            "scoring_status": "scorable_with_score",
            "score": 72.5,
            "confidence": "High",
        }

    def test_null_score_stays_null_never_becomes_a_placeholder(self) -> None:
        feature_score = {"scoring_status": "not_scorable", "score": None, "confidence": None}

        context = assemble_score_context(feature_score)

        assert context["score"] is None
        assert context["score"] != 0

    def test_handles_missing_feature_score_gracefully(self) -> None:
        context = assemble_score_context(None)

        assert context["scoring_status"] is None
        assert context["score"] is None
        assert context["confidence"] is None


class TestAssembleOverallScoreContext:
    def test_preserves_a_present_score(self) -> None:
        context = assemble_overall_score_context(81.0, "High", ["jaw", "eyes"])

        assert context == {
            "overall_score": 81.0,
            "overall_confidence": "High",
            "overall_score_contributing_features": ["jaw", "eyes"],
        }

    def test_null_overall_score_stays_null(self) -> None:
        context = assemble_overall_score_context(None, None, None)

        assert context["overall_score"] is None
        assert context["overall_score_contributing_features"] == []


class TestAssemblePoseContext:
    def test_returns_poses_used(self) -> None:
        assert assemble_pose_context({"poses_used": ["FRONT_FACE", "LEFT_45"]}) == [
            "FRONT_FACE",
            "LEFT_45",
        ]

    def test_handles_missing_feature_score_gracefully(self) -> None:
        assert assemble_pose_context(None) == []
