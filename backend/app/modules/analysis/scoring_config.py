"""Declarative configuration for the configurable scoring engine
(`configurable_scoring.py`).

**Explicit product direction, not an inferred resolution of BLK-08/10/11/12.**
This project's default posture is "never resolve a scoring blocker by
assumption" (`CLAUDE.md` §18) — that default was overridden here by an
explicit human instruction (2026-08-10 session) to replace the
Cheeks-only provisional path with a configurable engine covering every
feature that has a natural self-referential (left/right or equivalent)
paired measurement, rather than leaving the other ten features at
`insufficient_evidence` indefinitely. `SymmetryOnlyScoringFormula`/
`SymmetryOnlyNormalization`/`EqualWeightOverallAggregation` are left in
place, untouched, as the previous provisional path — this config and
`configurable_scoring.py` are an additive alternative wired in at the one
call site (`analysis/service.py::_run_phase2_scoring_stage`), not a
replacement of those classes.

Every metric here follows one principle: compare a measurement to its own
paired counterpart (the other side of the same face, or an already-
bilateral CV signal) — never an external "ideal" or population norm,
which is the golden-ratio/beauty-score framing `PHASE2_REQUIREMENTS_ANALYSIS.md`
§11 explicitly excludes. A measurement with no natural pair (e.g. a
single frontal-only ratio) is simply not made into a metric — see each
feature's entry below for what was deliberately left out and why.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class BilateralMetricConfig:
    """A metric comparing the same measurement type from two different poses
    (e.g. `jaw_width_ratio` from `LEFT_45` vs `RIGHT_45`).

    Scored via `configurable_scoring.py`'s one normalization rule:
    `100 * (1 - |a - b| / max(|a|, |b|, epsilon))`, clamped to `[0, 100]`.
    """

    name: str
    measurement_type: str
    pose_a: str
    pose_b: str
    weight: float = 1.0


@dataclass(frozen=True)
class DirectMetricConfig:
    """A metric using an already-bilateral raw signal directly — the
    signal itself (`cv/opencv_service.py::_symmetry_score` for `cheeks`,
    `cv/skin_measurements.py::compute_skin_symmetry` for `skin`) is
    already a left/right comparison computed at CV time, so there's
    nothing left to pair here, only to scale into the same 0-100 range.
    """

    name: str
    measurement_type: str
    pose: str
    scale: float = 100.0
    weight: float = 1.0


MetricConfig = BilateralMetricConfig | DirectMetricConfig


@dataclass(frozen=True)
class FeatureScoringConfig:
    """One feature's metric list plus its own aggregation/eligibility knobs."""

    metrics: tuple[MetricConfig, ...] = ()
    #: How many of `metrics` must actually be computable (both paired
    #: readings present and not flagged `cross_view_agreement.disagreement_detected`
    #: by Phase 5's fusion stage) for this feature to be scorable at all.
    min_metrics_required: int = 1
    #: This feature's weight in the overall-score aggregation
    #: (`ConfigurableOverallAggregation`) — irrelevant if the feature never
    #: reaches `scorable_with_score`.
    weight: float = 1.0


@dataclass(frozen=True)
class ScoringConfig:
    version: str
    features: dict[str, FeatureScoringConfig] = field(default_factory=dict)

    def feature_config(self, feature: str) -> FeatureScoringConfig | None:
        return self.features.get(feature)

    def weight_for(self, feature: str) -> float:
        entry = self.features.get(feature)
        return entry.weight if entry is not None else 0.0


#: The active configuration. Every weight below defaults to equal (1.0)
#: — configurable, not hardcoded into the formula itself
#: (`configurable_scoring.py` reads this structure; it contains no
#: per-feature logic of its own).
DEFAULT_SCORING_CONFIG = ScoringConfig(
    version="v1",
    features={
        "cheeks": FeatureScoringConfig(
            metrics=(
                # Replicates today's `SymmetryOnlyScoringFormula` output
                # exactly for Cheeks (regression-tested in
                # test_configurable_scoring.py): the old
                # dict-keyed-by-measurement-type normalization pipeline
                # silently collapsed the three symmetry_score entries
                # (FRONT_FACE, LEFT_45, RIGHT_45) down to whichever was
                # inserted last (RIGHT_45) rather than combining all
                # three — a pre-existing quirk, not a deliberate design
                # choice. Deliberately reproduced as-is here rather than
                # silently "fixed" alongside this change, per the
                # explicit "Cheeks' score stays unchanged" commitment;
                # averaging all three poses would be a reasonable
                # follow-up but is a separate decision.
                DirectMetricConfig(
                    name="cheek_symmetry", measurement_type="symmetry_score", pose="RIGHT_45"
                ),
            ),
        ),
        "brows": FeatureScoringConfig(
            metrics=(
                BilateralMetricConfig(
                    name="brow_gap_symmetry",
                    measurement_type="brow_to_eye_gap_ratio",
                    pose_a="LEFT_45",
                    pose_b="RIGHT_45",
                ),
            ),
        ),
        "eyes": FeatureScoringConfig(
            metrics=(
                BilateralMetricConfig(
                    name="eye_width_symmetry",
                    measurement_type="eye_width_ratio",
                    pose_a="LEFT_45",
                    pose_b="RIGHT_45",
                ),
            ),
        ),
        "nose": FeatureScoringConfig(
            metrics=(
                BilateralMetricConfig(
                    name="nose_width_symmetry",
                    measurement_type="nose_width_ratio",
                    pose_a="LEFT_45",
                    pose_b="RIGHT_45",
                ),
                BilateralMetricConfig(
                    name="nose_projection_symmetry",
                    measurement_type="nose_projection_ratio",
                    pose_a="LEFT_PROFILE",
                    pose_b="RIGHT_PROFILE",
                ),
            ),
        ),
        "jaw": FeatureScoringConfig(
            metrics=(
                BilateralMetricConfig(
                    name="jaw_width_symmetry",
                    measurement_type="jaw_width_ratio",
                    pose_a="LEFT_45",
                    pose_b="RIGHT_45",
                ),
                BilateralMetricConfig(
                    name="jaw_angle_symmetry",
                    measurement_type="jaw_angle_degrees",
                    pose_a="LEFT_PROFILE",
                    pose_b="RIGHT_PROFILE",
                ),
            ),
        ),
        "chin": FeatureScoringConfig(
            metrics=(
                BilateralMetricConfig(
                    name="chin_projection_symmetry",
                    measurement_type="chin_projection_ratio",
                    pose_a="LEFT_PROFILE",
                    pose_b="RIGHT_PROFILE",
                ),
            ),
        ),
        # `skin` (explicit product direction, 2026-08-10 session,
        # `cv/skin_measurements.py`): left/right cheek tone-and-texture
        # consistency, the same self-referential principle as every
        # geometric metric above, applied to pixels instead of landmark
        # distances since skin has no landmark-geometry measurement at
        # all. Scores *symmetry*, not "quality" — a face with uneven skin
        # equally on both sides still scores highly, since nothing here
        # compares against an absolute/external standard.
        "skin": FeatureScoringConfig(
            metrics=(
                DirectMetricConfig(
                    name="skin_tone_texture_symmetry",
                    measurement_type="skin_symmetry_score",
                    pose="FRONT_FACE",
                ),
            ),
        ),
        # `lips` (mouth_width_ratio/lip_fullness_ratio only have a
        # FRONT_FACE-vs-SMILE pair — an *expected* change from smiling,
        # not asymmetry, so scoring it would mean inventing a judgment
        # call) and `hair`/`neck`/`ears` (no CV measurement exists for
        # these at all) are left with no metrics — they honestly resolve
        # to `insufficient_evidence`, never a fabricated score.
        "lips": FeatureScoringConfig(metrics=()),
        "hair": FeatureScoringConfig(metrics=()),
        "neck": FeatureScoringConfig(metrics=()),
        "ears": FeatureScoringConfig(metrics=()),
    },
)
