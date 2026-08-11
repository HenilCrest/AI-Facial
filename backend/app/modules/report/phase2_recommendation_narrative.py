"""Phase 2 recommendation content-assembly context (P2-RPT-007,
`PHASE2_REPORT_TEMPLATE.md` §19).
"""

from __future__ import annotations

from typing import Any, TypedDict

from app.modules.report.phase2_feature_narrative import FeatureNarrativeContext

# Existing Phase 1 three-tier priority system, reused unchanged — no fourth
# tier is introduced (`PHASE2_REPORT_TEMPLATE.md` §19.1, `REPORT_TEMPLATE.md`
# §8.1).
RECOMMENDATION_TIERS = ("priority", "recommended", "consider")


class RecommendationContext(TypedDict):
    feature: str
    scoring_status: str | None
    signals: list[str]
    explanation_inputs: dict[str, Any]
    questionnaire_context: dict[str, Any]
    allowed_tiers: tuple[str, ...]


def assemble_recommendation_context(context: FeatureNarrativeContext) -> RecommendationContext:
    """P2-RPT-007: recommendation-generation context for one feature, feeding
    the existing three-tier system unchanged.

    Does not itself decide whether a recommendation is warranted — an absent
    recommendation is a valid outcome (§19.5's "no fabricated filler
    recommendations" rule); that decision belongs to whatever narrative step
    consumes this context, not to this assembly function.
    """
    return {
        "feature": context.feature,
        "scoring_status": context.scoring_status,
        "signals": context.signals,
        "explanation_inputs": context.explanation_inputs,
        "questionnaire_context": context.questionnaire_context,
        "allowed_tiers": RECOMMENDATION_TIERS,
    }


def assemble_recommendation_contexts(
    feature_contexts: dict[str, FeatureNarrativeContext],
) -> dict[str, RecommendationContext]:
    """Assemble recommendation context for every feature in `feature_contexts`
    (typically all eleven, via P2-RPT-005's orchestrator).
    """
    return {
        feature: assemble_recommendation_context(context)
        for feature, context in feature_contexts.items()
    }
