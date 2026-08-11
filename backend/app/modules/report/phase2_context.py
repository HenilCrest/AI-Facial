"""Phase 2 report narrative context assembly primitives (P2-RPT-001–004,
`PHASE2_TASKS.md` §13).

Read-only assembly of report-generation *input context* — never a write path
back to `feature_scores`/`measurements`/the scoring engine, and never a
substitute for the scoring engine's own inputs (`PHASE2_REPORT_TEMPLATE.md`
§22.3, `PHASE2_SCORING_SPEC.md` §17). This module has no dependency on
`app.modules.analysis.phase2_scoring_pipeline` in either direction, by design
(P2-RPT-001 acceptance criterion).
"""

from __future__ import annotations

from typing import Any, TypedDict


class EvidenceContext(TypedDict):
    """P2-RPT-002 allowlisted evidence context.

    Reads only `explanation_inputs`/`measurements_used`/`signals` from
    `feature_scores.<feature>` — never the raw `measurements` JSONB directly
    (conservative default pending register BLK-18,
    `PHASE2_REPORT_DATA_MAPPING.md` §21 LLM Input Allowlist).
    """

    signals: list[str]
    measurements_used: list[str]
    explanation_inputs: dict[str, Any]


class ScoreContext(TypedDict):
    """P2-RPT-003 read-only score/confidence/status context for one feature."""

    scoring_status: str | None
    score: float | None
    confidence: str | None


class OverallScoreContext(TypedDict):
    """P2-RPT-003 read-only overall-score counterpart."""

    overall_score: float | None
    overall_confidence: str | None
    overall_score_contributing_features: list[str]


def assemble_questionnaire_context(
    questionnaire_responses: dict[str, Any] | None,
) -> dict[str, Any]:
    """P2-RPT-001: `questionnaire_responses.responses`, unchanged in source, as
    narrative/personalization context only.

    Callers must never pass this dict into any scoring-engine function — see
    `app.modules.analysis.phase2_scoring_pipeline`, which has no dependency on
    questionnaire data by design.
    """
    return dict(questionnaire_responses) if questionnaire_responses else {}


def assemble_evidence_context(feature_score: dict[str, Any] | None) -> EvidenceContext:
    """P2-RPT-002: allowlisted per-feature evidence context, read from one
    `feature_scores.<feature>` entry only.
    """
    feature_score = feature_score or {}
    return {
        "signals": list(feature_score.get("signals") or []),
        "measurements_used": list(feature_score.get("measurements_used") or []),
        "explanation_inputs": dict(feature_score.get("explanation_inputs") or {}),
    }


def assemble_score_context(feature_score: dict[str, Any] | None) -> ScoreContext:
    """P2-RPT-003: read-only score/confidence/status for one feature.

    `score: null` is passed through unchanged, never converted to a
    placeholder before reaching the narrative-generation layer
    (`PHASE2_REPORT_DATA_MAPPING.md` §9, §20).
    """
    feature_score = feature_score or {}
    return {
        "scoring_status": feature_score.get("scoring_status"),
        "score": feature_score.get("score"),
        "confidence": feature_score.get("confidence"),
    }


def assemble_overall_score_context(
    overall_score: float | None,
    overall_confidence: str | None,
    overall_score_contributing_features: list[str] | None,
) -> OverallScoreContext:
    """P2-RPT-003 (overall-score counterpart): read-only context sourced from
    `facial_analyses.overall_score`/`.overall_confidence`/
    `.overall_score_contributing_features` — never recalculated
    (`PHASE2_REPORT_TEMPLATE.md` §8.3, "the single most important rule").
    """
    return {
        "overall_score": float(overall_score) if overall_score is not None else None,
        "overall_confidence": overall_confidence,
        "overall_score_contributing_features": list(overall_score_contributing_features or []),
    }


def assemble_pose_context(feature_score: dict[str, Any] | None) -> list[str]:
    """P2-RPT-004: which poses actually contributed usable evidence for this
    feature (`feature_scores.<feature>.poses_used`), for the
    traceability-sentence generation rule (`PHASE2_REPORT_TEMPLATE.md` §17).
    """
    feature_score = feature_score or {}
    return list(feature_score.get("poses_used") or [])
