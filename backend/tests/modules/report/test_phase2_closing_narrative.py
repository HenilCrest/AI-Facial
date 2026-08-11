"""Unit tests for Phase 2 Closing Summary context assembly (P2-RPT-008)."""

from app.modules.report.phase2_closing_narrative import (
    CLOSING_SUMMARY_CATEGORIES,
    assemble_closing_context,
)


class TestAssembleClosingContext:
    def test_has_exactly_the_four_fixed_categories_unchanged_names(self) -> None:
        context = assemble_closing_context(
            {},
            {},
            {"overall_score": None, "overall_confidence": None, "overall_score_contributing_features": []},
        )

        assert context["categories"] == (
            "key_takeaways",
            "strengths",
            "areas_for_improvement",
            "next_steps",
        )
        assert context["categories"] == CLOSING_SUMMARY_CATEGORIES
        assert len(context["categories"]) == 4

    def test_carries_feature_and_recommendation_contexts_through_unmodified(self) -> None:
        feature_contexts = {"jaw": object()}
        recommendation_contexts = {"jaw": object()}

        context = assemble_closing_context(
            feature_contexts,
            recommendation_contexts,
            {"overall_score": 80.0, "overall_confidence": "High", "overall_score_contributing_features": []},
        )

        assert context["feature_contexts"] is feature_contexts
        assert context["recommendation_contexts"] is recommendation_contexts
