"""Phase 6 — Scoring Engine orchestrator (`PHASE2_TASKS.md` §12).

Composes, in `PHASE2_SCORING_SPEC.md` §8's pipeline order (the stages
after Phase 5's CV extraction/fusion, which already ran):

- Signal normalization (`normalization.py`, P2-SCORE-001)
- Scoring eligibility / `scoring_status` (`scoring_status.py`, P2-SCORE-002)
- Feature score computation (`feature_scoring.py`, P2-SCORE-003)
- Feature confidence computation (`feature_confidence.py`, P2-SCORE-004)
- Overall score aggregation (`overall_score.py`, P2-SCORE-005)
- Overall confidence computation (`overall_confidence.py`, P2-SCORE-006)

into the `feature_scores`/`overall_*` payload `repository.py`'s
`save_phase2_scoring_results` persists (P2-SCORE-007).

Every formula/weight/threshold-dependent stage is a versioned, swappable
seam (`Unconfigured*`/`Passthrough*` defaults produce no fabricated score
at all — every feature resolves to `not_scorable`/`insufficient_evidence`
with `score: null`), injectable via this function's keyword arguments
without touching this orchestration code, exactly as `fusion.FusionStrategy`
already demonstrates for Phase 5. `analysis/service.py::_run_phase2_scoring_stage`
is what actually decides which strategy set runs in this deployment —
see `configurable_scoring.py`'s docstring for the engine currently wired
in there (explicit product direction, 2026-08-10, superseding the
research-blocked default for the specific metrics it defines; features
with no defined metric still honestly resolve to `insufficient_evidence`,
never a fabricated score — `PHASE2_SCORING_SPEC.md` §16's hard rule still
holds end-to-end).
"""

import logging
from dataclasses import dataclass, field
from typing import Any

from app.core.report_features import REPORT_FEATURES
from app.modules.analysis.feature_confidence import (
    ConfidenceInputs,
    ConfidenceStrategy,
    UnconfiguredConfidenceStrategy,
)
from app.modules.analysis.feature_scores import (
    FeatureScore,
    build_feature_score,
    write_feature_scores,
)
from app.modules.analysis.feature_scoring import (
    FeatureScoringFormula,
    ScoringFormulaUnavailableError,
    UnconfiguredScoringFormula,
)
from app.modules.analysis.normalization import (
    NormalizationInput,
    NormalizationStrategy,
    UnboundedPassthroughNormalization,
)
from app.modules.analysis.overall_confidence import (
    OverallConfidenceStrategy,
    UnconfiguredOverallConfidence,
)
from app.modules.analysis.overall_score import (
    OverallAggregationStrategy,
    UnconfiguredOverallAggregation,
)
from app.modules.analysis.phase2_measurements import read_measurements
from app.modules.analysis.scoring_status import (
    ELIGIBLE_CANDIDATE,
    INSUFFICIENT_EVIDENCE,
    determine_eligibility,
)

logger = logging.getLogger(__name__)

# Versions the scoring methodology this module runs — distinct from
# `measurement_version`/`fusion_version` (Phase 5) since the scoring
# methodology can evolve on its own cadence (`PHASE2_DATABASE.md` §11).
#
# Composed from each seam's own `.version` (mirroring `fusion_version`'s
# precedent, `phase2_pipeline.py`: "correctly populated... from whichever
# strategy actually ran, rather than hardcoding... regardless of what was
# injected") rather than one hardcoded label — so `scoring_version`
# actually distinguishes "every stage unconfigured" from "the provisional
# symmetry-only path ran" for reproducibility (P2-SCORE-008). This module
# constant is exactly the all-default composite; `run_phase2_scoring_pipeline`
# recomputes the same join from whichever strategies it actually resolves.
SCORING_ENGINE_VERSION = "+".join(
    [
        UnboundedPassthroughNormalization.version,
        UnconfiguredScoringFormula.version,
        UnconfiguredConfidenceStrategy.version,
        UnconfiguredOverallAggregation.version,
        UnconfiguredOverallConfidence.version,
    ]
)

# A measurement `type` naming a bilateral (left/right) comparison —
# `phase2_pipeline.FEATURE_SIGNAL_SOURCES` names these `symmetry_score`;
# matched by substring so a future signal following the same naming
# convention is picked up without a code change here.
_BILATERAL_SIGNAL_MARKER = "symmetry"


@dataclass
class Phase2ScoringPipelineResult:
    feature_scores: dict[str, Any]
    overall_score: float | None
    overall_confidence: str | None
    overall_score_contributing_features: list[str]
    scoring_version: str
    unavailable_formula_features: list[str] = field(default_factory=list)


def run_phase2_scoring_pipeline(
    measurements: dict[str, Any],
    *,
    structurally_non_scorable_features: frozenset[str] = frozenset(),
    normalization_strategy: NormalizationStrategy | None = None,
    scoring_formula: FeatureScoringFormula | None = None,
    confidence_strategy: ConfidenceStrategy | None = None,
    overall_aggregation_strategy: OverallAggregationStrategy | None = None,
    overall_confidence_strategy: OverallConfidenceStrategy | None = None,
) -> Phase2ScoringPipelineResult:
    """Run normalization, eligibility, scoring, confidence, and aggregation.

    Args:
        measurements: the Phase 5 CV-stage output
            (`facial_analyses.measurements`, `phase2_measurements.py`
            shape) — all eleven feature keys present, each with zero or
            more measurement entries.
        structurally_non_scorable_features: the methodology-level
            determination from `P2-SCORE-CAL-002` (register `BLK-11`).
            Defaults to empty — see `scoring_status.determine_eligibility`
            for why that is the only honest default pending calibration.
        normalization_strategy, scoring_formula, confidence_strategy,
            overall_aggregation_strategy, overall_confidence_strategy:
            default to each module's `Unconfigured*`/`Passthrough*`
            implementation — see module docstring.

    Returns:
        The assembled, write-validated `feature_scores` payload
        (`feature_scores.write_feature_scores`), the overall aggregation
        result, and the scoring methodology version that produced them.
    """
    normalization_strategy = normalization_strategy or UnboundedPassthroughNormalization()
    scoring_formula = scoring_formula or UnconfiguredScoringFormula()
    confidence_strategy = confidence_strategy or UnconfiguredConfidenceStrategy()
    overall_aggregation_strategy = overall_aggregation_strategy or UnconfiguredOverallAggregation()
    overall_confidence_strategy = overall_confidence_strategy or UnconfiguredOverallConfidence()

    parsed = read_measurements(measurements)

    feature_entries: dict[str, FeatureScore] = {}
    unavailable_formula_features: list[str] = []

    for feature in REPORT_FEATURES:
        entries = parsed[feature]["measurements"] if feature in parsed else []
        signals = sorted({entry["type"] for entry in entries})
        measurements_used = sorted({entry["id"] for entry in entries})
        poses_used = sorted({pose for entry in entries for pose in entry.get("source_poses", [])})

        status = determine_eligibility(
            feature=feature,
            structurally_non_scorable_features=structurally_non_scorable_features,
            has_usable_evidence=bool(entries),
        )

        score: float | None = None
        confidence: str | None = None
        explanation_inputs: dict[str, Any] = {"eligibility": status}

        if status == ELIGIBLE_CANDIDATE:
            normalized_signals: dict[str, float] = {}
            for entry in entries:
                normalization_input = NormalizationInput(
                    measurement_type=entry["type"],
                    raw_value=entry["raw_value"],
                    reference_value=None,
                    is_bilateral_difference=_BILATERAL_SIGNAL_MARKER in entry["type"],
                )
                result = normalization_strategy.normalize(normalization_input)
                explanation_inputs.setdefault("normalization_approach", {})[entry["type"]] = result[
                    "approach"
                ]
                if result["normalized_value"] is not None:
                    normalized_signals[entry["type"]] = result["normalized_value"]

            try:
                score = scoring_formula.compute(feature, normalized_signals, entries)
            except ScoringFormulaUnavailableError as exc:
                # BLK-10: no approved formula exists yet — downgrade to
                # per-instance insufficient evidence rather than fabricate
                # a number (see module docstring / scoring_status.py).
                status = INSUFFICIENT_EVIDENCE
                explanation_inputs["blocked_by"] = "BLK-10"
                explanation_inputs["reason"] = str(exc)
                unavailable_formula_features.append(feature)
            else:
                confidence_inputs = ConfidenceInputs(
                    image_quality_ok=True,
                    pose_angle_reliable=True,
                    weakest_measurement_reliability=_weakest_reliability(entries),
                    usable_view_count=len(poses_used),
                    cross_view_disagreement_detected=_any_disagreement(entries),
                    feature_stability_ok=True,
                )
                confidence = confidence_strategy.compute(feature, confidence_inputs)

        feature_entries[feature] = build_feature_score(
            scoring_status=status,
            score=score,
            confidence=confidence,
            signals=signals,
            measurements_used=measurements_used,
            poses_used=poses_used,
            explanation_inputs=explanation_inputs,
        )

    numerically_scorable = {
        feature: entry["score"]
        for feature, entry in feature_entries.items()
        if entry["scoring_status"] == ELIGIBLE_CANDIDATE and entry["score"] is not None
    }
    aggregation = overall_aggregation_strategy.aggregate(numerically_scorable)
    contributing_features = aggregation["contributing_features"]
    for feature in contributing_features:
        if feature_entries[feature]["scoring_status"] != ELIGIBLE_CANDIDATE:
            raise ValueError(
                f"Overall aggregation strategy included non-scorable feature {feature!r} "
                "(PHASE2_SCORING_SPEC.md §13: never silently include a "
                "structurally_non_scorable or insufficient_evidence feature)."
            )

    contributing_confidences = [
        confidence
        for feature in contributing_features
        if (confidence := feature_entries[feature]["confidence"]) is not None
    ]
    overall_confidence = overall_confidence_strategy.aggregate(contributing_confidences)

    logger.info(
        "Phase 6 scoring pipeline: %d feature(s) evaluated, %d eligible-but-unscored "
        "(BLK-10), %d contributing to overall score.",
        len(feature_entries),
        len(unavailable_formula_features),
        len(contributing_features),
    )

    scoring_version = "+".join(
        [
            normalization_strategy.version,
            scoring_formula.version,
            confidence_strategy.version,
            overall_aggregation_strategy.version,
            overall_confidence_strategy.version,
        ]
    )

    return Phase2ScoringPipelineResult(
        feature_scores=write_feature_scores(feature_entries),
        overall_score=aggregation["overall_score"],
        overall_confidence=overall_confidence,
        overall_score_contributing_features=contributing_features,
        scoring_version=scoring_version,
        unavailable_formula_features=unavailable_formula_features,
    )


def _weakest_reliability(entries: list[dict[str, Any]]) -> str:
    order = {"Low": 0, "Medium": 1, "High": 2}
    levels = [entry["reliability"] for entry in entries if "reliability" in entry]
    if not levels:
        return "Low"
    return min(levels, key=lambda level: order.get(level, 0))


def _any_disagreement(entries: list[dict[str, Any]]) -> bool | None:
    evaluated = [
        entry["cross_view_agreement"]
        for entry in entries
        if entry.get("cross_view_agreement") is not None
    ]
    if not evaluated:
        return None
    return any(agreement["disagreement_detected"] for agreement in evaluated)
