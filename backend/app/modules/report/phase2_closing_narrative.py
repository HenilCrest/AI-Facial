"""Phase 2 Closing Summary context assembly (P2-RPT-008,
`PHASE2_REPORT_TEMPLATE.md` §21).
"""

from __future__ import annotations

from typing import TypedDict

from app.modules.report.phase2_context import OverallScoreContext
from app.modules.report.phase2_feature_narrative import FeatureNarrativeContext
from app.modules.report.phase2_recommendation_narrative import RecommendationContext

# Unchanged four-category structure from Phase 1 (`REPORT_TEMPLATE.md` §5.16,
# restated at `PHASE2_REPORT_TEMPLATE.md` §21.1).
CLOSING_SUMMARY_CATEGORIES = (
    "key_takeaways",
    "strengths",
    "areas_for_improvement",
    "next_steps",
)


class ClosingContext(TypedDict):
    categories: tuple[str, ...]
    feature_contexts: dict[str, FeatureNarrativeContext]
    recommendation_contexts: dict[str, RecommendationContext]
    overall_score_context: OverallScoreContext


def assemble_closing_context(
    feature_contexts: dict[str, FeatureNarrativeContext],
    recommendation_contexts: dict[str, RecommendationContext],
    overall_score_context: OverallScoreContext,
) -> ClosingContext:
    """P2-RPT-008: Closing Summary context reusing Phase 1's four fixed
    categories, unchanged names, now optionally informed by scoring as one
    signal — never a ranking formula the LLM invents itself
    (`PHASE2_REPORT_TEMPLATE.md` §21.2).
    """
    return {
        "categories": CLOSING_SUMMARY_CATEGORIES,
        "feature_contexts": feature_contexts,
        "recommendation_contexts": recommendation_contexts,
        "overall_score_context": overall_score_context,
    }
