"""Unit tests for Phase 2 recommendation context assembly (P2-RPT-007)."""

from app.core.report_features import REPORT_FEATURES
from app.modules.report.phase2_feature_narrative import FeatureNarrativeContext
from app.modules.report.phase2_recommendation_narrative import (
    RECOMMENDATION_TIERS,
    assemble_recommendation_context,
    assemble_recommendation_contexts,
)


def _context(feature: str = "jaw") -> FeatureNarrativeContext:
    return FeatureNarrativeContext(
        feature=feature,
        scoring_status="scorable_with_score",
        score=70.0,
        confidence="Medium",
        signals=["symmetry"],
        measurements_used=["jaw-1"],
        explanation_inputs={"reason": "example"},
        poses_used=["FRONT_FACE"],
        questionnaire_context={"q_goal": "confidence"},
    )


class TestAssembleRecommendationContext:
    def test_exposes_exactly_the_existing_three_tiers(self) -> None:
        context = assemble_recommendation_context(_context())

        assert context["allowed_tiers"] == ("priority", "recommended", "consider")
        assert context["allowed_tiers"] == RECOMMENDATION_TIERS
        assert len(context["allowed_tiers"]) == 3

    def test_carries_evidence_and_questionnaire_context(self) -> None:
        context = assemble_recommendation_context(_context())

        assert context["signals"] == ["symmetry"]
        assert context["explanation_inputs"] == {"reason": "example"}
        assert context["questionnaire_context"] == {"q_goal": "confidence"}


class TestAssembleRecommendationContexts:
    def test_produces_one_entry_per_input_feature(self) -> None:
        feature_contexts = {feature: _context(feature) for feature in REPORT_FEATURES}

        contexts = assemble_recommendation_contexts(feature_contexts)

        assert set(contexts.keys()) == set(REPORT_FEATURES)
