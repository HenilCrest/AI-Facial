"""Phase 2 report Overview/Introduction narrative context assembly (P2-RPT-006,
`PHASE2_REPORT_TEMPLATE.md` §7–§8).
"""

from __future__ import annotations

from typing import Any, TypedDict

from app.modules.report.phase2_context import (
    OverallScoreContext,
    assemble_overall_score_context,
    assemble_questionnaire_context,
)

# `PHASE2_REPORT_TEMPLATE.md` §7.2's required statement that the analysis
# uses multiple validated facial views (the seven-pose capture), not a single
# photo — "the primary Phase 2 addition to this section."
MULTI_POSE_EVIDENCE_STATEMENT = (
    "This analysis is based on multiple validated facial views captured across "
    "seven poses, not a single photo."
)

# §7.2: "a statement that the report covers the same eleven feature areas."
REPORT_FEATURE_AREAS_STATEMENT = (
    "This report covers eleven feature areas: Hair, Brows, Eyes, Nose, Cheeks, "
    "Jaw, Lips, Chin, Skin, Neck, and Ears."
)


class OverviewContext(TypedDict):
    multi_pose_evidence_statement: str
    report_feature_areas_statement: str
    overall_score_context: OverallScoreContext
    questionnaire_context: dict[str, Any]


def assemble_overview_context(
    overall_score: float | None,
    overall_confidence: str | None,
    overall_score_contributing_features: list[str] | None,
    questionnaire_responses: dict[str, Any] | None,
) -> OverviewContext:
    """P2-RPT-006: Introduction/Overview narrative context, distinct from the
    per-feature context (`PHASE2_REPORT_TEMPLATE.md` §7–§8) — never a mere
    concatenation of the eleven per-feature contexts (§8.4 hard rule).
    """
    return {
        "multi_pose_evidence_statement": MULTI_POSE_EVIDENCE_STATEMENT,
        "report_feature_areas_statement": REPORT_FEATURE_AREAS_STATEMENT,
        "overall_score_context": assemble_overall_score_context(
            overall_score, overall_confidence, overall_score_contributing_features
        ),
        "questionnaire_context": assemble_questionnaire_context(questionnaire_responses),
    }
