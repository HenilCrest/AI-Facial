"""Null/missing-data graceful degradation for the Phase 2 report data-assembly
layer (P2-RPT-010, `PHASE2_REPORT_DATA_MAPPING.md` §20).

Governing principle, carried unchanged from Phase 1 (`REPORT_TEMPLATE.md`
§12, restated at `PHASE2_REPORT_TEMPLATE.md` §24.3): *"Missing evidence
should reduce specificity, not increase speculation."*
"""

from __future__ import annotations

from typing import Any, Literal

NarrativeScoreState = Literal[
    "scorable", "structurally_non_scorable", "insufficient_evidence", "unknown"
]

# The actual implemented `feature_scores.<feature>.scoring_status` enum
# (`app.modules.analysis.feature_scores.SCORING_STATUSES`) — not the
# illustrative doc values. `PHASE2_REPORT_DATA_MAPPING.md` §9 flags the exact
# strings as 🔴 GAP/TBD; this module maps to the code's own settled naming
# rather than assuming equivalence with the doc's illustrative examples.
_SCORABLE_WITH_SCORE = "scorable_with_score"
_NOT_SCORABLE = "not_scorable"
_INSUFFICIENT_EVIDENCE = "insufficient_evidence"


def narrative_score_state(scoring_status: str | None) -> NarrativeScoreState:
    """Classify a feature's `scoring_status` into one of the three narrative
    states (`PHASE2_REPORT_TEMPLATE.md` §9.3) — states B and C are never
    collapsed into each other, and neither is ever mapped to a numeric
    placeholder (`PHASE2_REPORT_DATA_MAPPING.md` §9 hard rules).
    """
    if scoring_status == _SCORABLE_WITH_SCORE:
        return "scorable"
    if scoring_status == _NOT_SCORABLE:
        return "structurally_non_scorable"
    if scoring_status == _INSUFFICIENT_EVIDENCE:
        return "insufficient_evidence"
    return "unknown"


def is_questionnaire_field_present(questionnaire_responses: dict[str, Any], field: str) -> bool:
    """A missing questionnaire field — a designed branch-skip or an unanswered
    optional field — is never an error condition
    (`PHASE2_REPORT_DATA_MAPPING.md` §20 row "Optional questionnaire context
    absent"). Explicit predicate so narrative-assembly callers don't scatter
    ad hoc `in`/`is None` checks.
    """
    return field in questionnaire_responses and questionnaire_responses[field] is not None


def has_derived_evidence(derived_assets: list[Any] | None) -> bool:
    """Derived evidence (crop/annotation) absence is a normal, valid state —
    never rendered as "unavailable"/"failed" text (`PHASE2_REPORT_TEMPLATE.md`
    §18.3 hard rule). Callers use this to decide whether to include
    derived-evidence content at all, never to decide whether to emit an
    apology for its absence.
    """
    return bool(derived_assets)
