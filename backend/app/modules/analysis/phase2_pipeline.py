"""Phase 5 — Multi-Pose Analysis Pipeline orchestrator (`PHASE2_TASKS.md` §11).

Composes, in `PHASE2_ARCHITECTURE.md` §6.1's order (steps D-I):

- D/P2-CV-002: per-pose CV extraction (`cv/phase2_extraction.py`), with
  per-pose exceptions caught here rather than crashing the whole run
  (P2-CV-007's *mechanism* — the final graceful-degrade-vs-fail-analysis
  *policy* is BLK-22, decided by the caller via
  `Settings.cv_single_pose_exception_policy`, not this module).
- E/F/P2-CV-003: reliability assessment (`reliability.py`) per measurement.
- G (routing)/P2-CV-004: pose-to-feature signal selection
  (`FEATURE_SIGNAL_SOURCES` below — a narrower "what's actually
  extractable today" subset of `pose_routing.POSE_FEATURE_ROUTING`'s
  full relevance table).
- G (fusion)/P2-CV-005: multi-view fusion boundary (`fusion.py`) — called
  whenever more than one pose contributes the same measurement type.
- I/P2-CV-006: structured evidence assembly, via
  `phase2_measurements.write_measurements` so the output can never carry
  a field the JSONB contract doesn't define.

Does not implement Phase 6 (Scoring) — `feature_scores`,
`overall_score`, and normalization are out of this phase's scope.
"""

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from app.core.observability import record_stage_failure
from app.core.report_features import REPORT_FEATURES
from app.modules.analysis.cv.mediapipe_service import CVError
from app.modules.analysis.cv.phase2_extraction import PoseExtractionError, extract_pose_signals
from app.modules.analysis.fusion import FusionStrategy, PassthroughFusionStrategy
from app.modules.analysis.phase2_measurements import (
    Measurement,
    build_measurement,
    write_measurements,
)
from app.modules.analysis.reliability import assess_reliability

logger = logging.getLogger(__name__)

# Versions the CV extraction methodology this module runs — distinct from
# `fusion.PassthroughFusionStrategy.version` (`facial_analyses.fusion_version`)
# since the two can evolve independently (`PHASE2_DATABASE.md` §6.3/§7).
CV_MEASUREMENT_VERSION = "phase5-cv-v1"

# P2-CV-004's "what's relevant" (pose_routing.POSE_FEATURE_ROUTING)
# narrowed to "what this codebase can currently derive a defensible
# signal for" (per `cv/phase2_extraction.py`'s feasibility scoping).
# `hair`, `ears`, and `neck` have no entry — §7.1 classifies their
# only-available signal types (non-geometric appearance, or a facial
# region MediaPipe's Face Mesh doesn't model at all) as 🔴 requiring
# validation / not modeled, so no measurement is fabricated for them;
# they still always appear in the assembled output with an empty
# `measurements` list (P2-CV-006's "all eleven features" criterion does
# not require every feature to have evidence, only to be present). `skin`
# *does* have an entry (explicit product direction, 2026-08-10 session,
# `cv/skin_measurements.py`) — a pixel-based left/right tone/texture
# comparison, not a landmark-geometry ratio like every other row here.
FEATURE_SIGNAL_SOURCES: dict[str, tuple[tuple[str, str], ...]] = {
    "brows": (
        ("FRONT_FACE", "brow_to_eye_gap_ratio"),
        ("LEFT_45", "brow_to_eye_gap_ratio"),
        ("RIGHT_45", "brow_to_eye_gap_ratio"),
    ),
    "eyes": (
        ("FRONT_FACE", "interocular_distance_ratio"),
        ("FRONT_FACE", "eye_width_ratio"),
        ("LEFT_45", "eye_width_ratio"),
        ("RIGHT_45", "eye_width_ratio"),
        ("SMILE", "eye_width_ratio"),
    ),
    "nose": (
        ("FRONT_FACE", "nose_width_ratio"),
        ("FRONT_FACE", "nose_length_ratio"),
        ("LEFT_45", "nose_width_ratio"),
        ("RIGHT_45", "nose_width_ratio"),
        ("LEFT_PROFILE", "nose_projection_ratio"),
        ("RIGHT_PROFILE", "nose_projection_ratio"),
    ),
    "cheeks": (
        ("FRONT_FACE", "face_width_to_height_ratio"),
        ("FRONT_FACE", "symmetry_score"),
        ("LEFT_45", "symmetry_score"),
        ("RIGHT_45", "symmetry_score"),
    ),
    "jaw": (
        ("FRONT_FACE", "jaw_width_ratio"),
        ("LEFT_45", "jaw_width_ratio"),
        ("RIGHT_45", "jaw_width_ratio"),
        ("LEFT_PROFILE", "jaw_angle_degrees"),
        ("RIGHT_PROFILE", "jaw_angle_degrees"),
    ),
    "lips": (
        ("FRONT_FACE", "mouth_width_ratio"),
        ("FRONT_FACE", "lip_fullness_ratio"),
        ("SMILE", "mouth_width_ratio"),
        ("SMILE", "lip_fullness_ratio"),
    ),
    "chin": (
        ("FRONT_FACE", "chin_width_ratio"),
        ("LEFT_PROFILE", "chin_projection_ratio"),
        ("RIGHT_PROFILE", "chin_projection_ratio"),
    ),
    "skin": (("FRONT_FACE", "skin_symmetry_score"),),
}

assert set(FEATURE_SIGNAL_SOURCES) <= set(REPORT_FEATURES)


@dataclass
class Phase2CVPipelineResult:
    measurements: dict[str, Any]
    measurement_version: str
    fusion_version: str
    per_pose_errors: dict[str, str] = field(default_factory=dict)


def run_phase2_cv_pipeline(
    pose_bytes: dict[str, bytes],
    *,
    pose_validation_details: dict[str, dict[str, Any] | None] | None = None,
    fusion_strategy: FusionStrategy | None = None,
    disagreement_relative_threshold: float = 0.25,
) -> Phase2CVPipelineResult:
    """Run per-pose extraction, routing, fusion, and evidence assembly.

    Args:
        pose_bytes: `pose_type -> raw image bytes`, for however many of
            the seven poses were successfully loaded (P2-CV-001 is the
            caller's responsibility — a missing pose here is treated
            exactly like an extraction failure: the features that rely on
            it end up with less evidence, not a hard crash).
        pose_validation_details: `pose_type -> validation_details`
            (Phase 4's `pose_images.validation_details`), feeding
            `reliability.assess_reliability`.
        fusion_strategy: Defaults to `PassthroughFusionStrategy` — see
            `fusion.py` for why it never blends values.

    Returns:
        The assembled `measurements` JSONB payload (all eleven feature
        keys present), the versions that produced it, and any per-pose
        extraction failures (for the caller's BLK-22 policy decision).
    """
    pose_validation_details = pose_validation_details or {}
    strategy = fusion_strategy or PassthroughFusionStrategy(disagreement_relative_threshold)

    per_pose_signals: dict[str, dict[str, float]] = {}
    per_pose_errors: dict[str, str] = {}
    for pose_type, image_bytes in pose_bytes.items():
        try:
            signals = extract_pose_signals(pose_type, image_bytes)
        except (CVError, PoseExtractionError) as exc:
            logger.warning("Phase 2 CV: pose %s extraction failed: %s", pose_type, exc)
            per_pose_errors[pose_type] = str(exc)
            # P2-OBS-005: per-pose CV failure — the "CV processing failure
            # (single pose)" row in `PHASE2_ARCHITECTURE.md` §21. Counted
            # even though the pipeline degrades gracefully (BLK-22) rather
            # than raising, since a failure that's handled is still a
            # failure for operational monitoring purposes.
            record_stage_failure("phase2_cv_per_pose")
            continue
        per_pose_signals[pose_type] = signals["values"]

    features: dict[str, list[Measurement]] = {}
    for feature in REPORT_FEATURES:
        entries: list[Measurement] = []
        values_by_type: dict[str, dict[str, float]] = defaultdict(dict)
        for pose_type, signal_name in FEATURE_SIGNAL_SOURCES.get(feature, ()):
            pose_values = per_pose_signals.get(pose_type)
            if pose_values is None or signal_name not in pose_values:
                continue
            values_by_type[signal_name][pose_type] = pose_values[signal_name]

        for signal_name, values_by_pose in values_by_type.items():
            fusion_result = strategy.evaluate(feature, signal_name, values_by_pose)
            cross_view_agreement = (
                fusion_result["cross_view_agreement"]
                if fusion_result["cross_view_agreement"]["evaluated"]
                else None
            )
            for pose_type, raw_value in values_by_pose.items():
                reliability = assess_reliability(
                    pose_type, pose_validation_details.get(pose_type)
                )
                entries.append(
                    build_measurement(
                        id=f"{feature}.{signal_name}.{pose_type.lower()}",
                        type=signal_name,
                        raw_value=raw_value,
                        normalized_value=None,
                        unit=None,
                        source_poses=[pose_type],
                        reliability=reliability,
                        # Never "multi-pose-fused" — see fusion.py: BLK-16
                        # blocks any actual blending, so every measurement
                        # stays attributed to the single pose that produced it.
                        fusion="single-pose",
                        algorithm_version=CV_MEASUREMENT_VERSION,
                        cross_view_agreement=cross_view_agreement,
                    )
                )
        features[feature] = entries

    return Phase2CVPipelineResult(
        measurements=write_measurements(features),
        measurement_version=CV_MEASUREMENT_VERSION,
        fusion_version=strategy.version,
        per_pose_errors=per_pose_errors,
    )
