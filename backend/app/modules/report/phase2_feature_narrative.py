"""Phase 2 per-feature narrative context orchestration and evidence-traceability
enforcement (P2-RPT-005, P2-RPT-009, `PHASE2_TASKS.md` §13).

Scope note: this module assembles context and orchestrates the
narrative-generation *call*, per feature — it deliberately does not own the
actual prompt wording/copy (`PHASE2_REPORT_TEMPLATE.md` owns that; this
phase's own goal statement is "data flow, not prompt text itself"). The
default prompt serializer here exists only to make the orchestration
mechanics testable end to end; real callers should inject their own
`prompt_builder`.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from app.core.report_features import REPORT_FEATURES
from app.modules.report.phase2_context import (
    assemble_evidence_context,
    assemble_pose_context,
    assemble_questionnaire_context,
    assemble_score_context,
)

logger = logging.getLogger(__name__)


class SupportsGenerate(Protocol):
    """Same structural `generate(prompt_text) -> text` contract as
    `report.enrichment.SupportsGenerate` — kept local (duck-typed, no import)
    so the Phase 2 pipeline has no direct dependency on the Phase 1
    enrichment module.
    """

    def generate(self, prompt_text: str) -> str: ...


@dataclass(frozen=True)
class FeatureNarrativeContext:
    """All P2-RPT-001–004 context, assembled for one of the eleven fixed
    report features.
    """

    feature: str
    scoring_status: str | None
    score: float | None
    confidence: str | None
    signals: list[str]
    measurements_used: list[str]
    explanation_inputs: dict[str, Any]
    poses_used: list[str]
    questionnaire_context: dict[str, Any]


def assemble_feature_narrative_contexts(
    feature_scores: dict[str, Any] | None,
    questionnaire_responses: dict[str, Any] | None,
) -> dict[str, FeatureNarrativeContext]:
    """P2-RPT-005: assemble narrative context for all eleven fixed feature
    areas, always present regardless of `scoring_status` or evidence
    completeness (`PHASE2_REPORT_TEMPLATE.md` §13.4's "all eleven sections are
    always present" rule) — never silently skips a feature.
    """
    feature_scores = feature_scores or {}
    questionnaire_context = assemble_questionnaire_context(questionnaire_responses)
    contexts: dict[str, FeatureNarrativeContext] = {}
    for feature in REPORT_FEATURES:
        feature_score = feature_scores.get(feature) or {}
        score_ctx = assemble_score_context(feature_score)
        evidence_ctx = assemble_evidence_context(feature_score)
        contexts[feature] = FeatureNarrativeContext(
            feature=feature,
            scoring_status=score_ctx["scoring_status"],
            score=score_ctx["score"],
            confidence=score_ctx["confidence"],
            signals=evidence_ctx["signals"],
            measurements_used=evidence_ctx["measurements_used"],
            explanation_inputs=evidence_ctx["explanation_inputs"],
            poses_used=assemble_pose_context(feature_score),
            questionnaire_context=questionnaire_context,
        )
    return contexts


def _default_prompt_for_feature(context: FeatureNarrativeContext) -> str:
    """Minimal, allowlist-respecting serialization used only to exercise the
    per-feature orchestration mechanics — not the approved report copy.
    """
    lines = [f"Feature: {context.feature}", f"Scoring status: {context.scoring_status}"]
    if context.score is not None:
        lines.append(f"Score: {context.score}")
    if context.confidence is not None:
        lines.append(f"Confidence: {context.confidence}")
    if context.signals:
        lines.append(f"Signals: {', '.join(context.signals)}")
    if context.poses_used:
        lines.append(f"Poses used: {', '.join(context.poses_used)}")
    return "\n".join(lines)


def generate_feature_narratives(
    generator: SupportsGenerate,
    contexts: dict[str, FeatureNarrativeContext],
    *,
    prompt_builder: Callable[[FeatureNarrativeContext], str] = _default_prompt_for_feature,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, str | None]:
    """P2-RPT-005: invoke the narrative-generation call once per feature.

    Never raises — one retry after a fixed backoff (matching
    `report.enrichment`'s bounded-retry convention,
    `ARCHITECTURE.md` §10's "generative failures get bounded retry" rule);
    a feature that still fails degrades to `None` for that feature only and
    never blocks the other ten.
    """
    results: dict[str, str | None] = {}
    for feature, context in contexts.items():
        prompt = prompt_builder(context)
        try:
            results[feature] = generator.generate(prompt)
            continue
        except Exception:
            logger.warning(
                "Phase 2 narrative generation failed for feature=%s, retrying once.", feature
            )
        sleep(1.0)
        try:
            results[feature] = generator.generate(prompt)
        except Exception:
            logger.exception("Phase 2 narrative generation failed twice for feature=%s.", feature)
            results[feature] = None
    return results


def verify_evidence_traceability(
    contexts: dict[str, FeatureNarrativeContext],
    generated_narratives: dict[str, str | None],
) -> dict[str, bool]:
    """P2-RPT-009: verify every generated feature section references at least
    one pose from its assembled `poses_used` context
    (`PHASE2_REQUIREMENTS_ANALYSIS.md` §10 "clear traceability").

    A feature with no `poses_used` (e.g. not yet scored) trivially passes —
    there is nothing to trace to, and an unavailable pose is simply omitted
    rather than treated as a traceability failure (`PHASE2_REPORT_TEMPLATE.md`
    §13.4).
    """
    results: dict[str, bool] = {}
    for feature, context in contexts.items():
        if not context.poses_used:
            results[feature] = True
            continue
        narrative = generated_narratives.get(feature)
        if not narrative:
            results[feature] = False
            continue
        lowered = narrative.lower()
        results[feature] = any(
            pose.lower().replace("_", " ") in lowered for pose in context.poses_used
        )
    return results
