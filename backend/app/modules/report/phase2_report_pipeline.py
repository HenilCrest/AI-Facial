"""Phase 2 report data-pipeline entrypoint — legacy/Phase 2 branching
(P2-RPT-011, `PHASE2_REPORT_DATA_MAPPING.md` §1, §19).

Single discriminator check at the top of the data-assembly pipeline: a
`capture_model: legacy` analysis is routed to the unmodified Phase 1 path
(`report.enrichment.enrich_analysis_content`, untouched by this module) and a
`capture_model: phase2` analysis is routed to this Phase 2 assembly path in
full. Never a hybrid (§19.3) — `assemble_report_narrative_context` either
returns a complete `Phase2ReportContext` or `None`, with no partial
in-between state.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.db.models.facial_analysis import FacialAnalysis
from app.modules.capture.capture_model import PHASE2, derive_capture_model
from app.modules.report.phase2_closing_narrative import ClosingContext, assemble_closing_context
from app.modules.report.phase2_context import assemble_overall_score_context
from app.modules.report.phase2_feature_narrative import (
    FeatureNarrativeContext,
    assemble_feature_narrative_contexts,
)
from app.modules.report.phase2_overview_narrative import OverviewContext, assemble_overview_context
from app.modules.report.phase2_recommendation_narrative import (
    RecommendationContext,
    assemble_recommendation_contexts,
)


@dataclass(frozen=True)
class Phase2ReportContext:
    """The complete set of Phase 2 report narrative context, ready to drive
    per-section narrative generation (Phase 8, Enriched Report UI — out of
    this phase's scope).
    """

    overview: OverviewContext
    features: dict[str, FeatureNarrativeContext]
    recommendations: dict[str, RecommendationContext]
    closing: ClosingContext


def assemble_report_narrative_context(
    analysis: FacialAnalysis,
    questionnaire_responses: dict[str, Any] | None,
) -> Phase2ReportContext | None:
    """P2-RPT-011: route `analysis` to exactly one mapping system.

    Returns `None` for a `capture_model: legacy` analysis — callers keep
    using the existing, unmodified Phase 1 path
    (`PHASE2_REPORT_DATA_MAPPING.md` §19.1: never fabricate seven poses,
    feature scores, or scoring statuses for a legacy row). Returns a fully
    assembled `Phase2ReportContext` for a `capture_model: phase2` analysis
    (§19.2). No code path partially applies both systems to the same
    analysis (§19.3).
    """
    if derive_capture_model(analysis) != PHASE2:
        return None

    feature_contexts = assemble_feature_narrative_contexts(
        analysis.feature_scores, questionnaire_responses
    )
    recommendation_contexts = assemble_recommendation_contexts(feature_contexts)
    overall_score_context = assemble_overall_score_context(
        analysis.overall_score,
        analysis.overall_confidence,
        analysis.overall_score_contributing_features,
    )
    overview = assemble_overview_context(
        analysis.overall_score,
        analysis.overall_confidence,
        analysis.overall_score_contributing_features,
        questionnaire_responses,
    )
    closing = assemble_closing_context(feature_contexts, recommendation_contexts, overall_score_context)

    return Phase2ReportContext(
        overview=overview,
        features=feature_contexts,
        recommendations=recommendation_contexts,
        closing=closing,
    )
