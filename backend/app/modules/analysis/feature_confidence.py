"""Feature confidence computation (P2-SCORE-004, `PHASE2_TASKS.md` §12).

Status: ⛔ Blocked (Final Configuration) — `BLK-14` (`PHASE2_SCORING_SPEC.md`
§15 RV-09) leaves confidence-level numeric thresholds undefined. What
*may* proceed is the interface/pipeline stage: the confidence-derivation
function's inputs (image quality, pose-angle accuracy, landmark-detection
confidence, usable-view count, cross-view agreement, feature-specific
stability — §15) and its structural separation from `score` are
scaffolded here, mirroring `fusion.py`'s precedent.

Kept in its own module, distinct from `reliability.py` (P2-CV-003):
`reliability.py` assesses a single *measurement's* trustworthiness at CV
time; this module assesses a *feature score's* confidence at scoring
time, aggregating over potentially several measurements/poses. The two
are related (this module's inputs are partly derived from per-measurement
reliability) but are not the same computation.
"""

from typing import Protocol, TypedDict

CONFIDENCE_LEVELS = ("High", "Medium", "Low")


class ConfidenceInputs(TypedDict):
    # Whether the relevant pose(s)' image quality passed validation
    # (`PHASE2_REQUIREMENTS_ANALYSIS.md` §7) — a precondition, not itself
    # sufficient for high confidence (§15).
    image_quality_ok: bool
    # Whether the relevant pose(s) matched their expected capture angle
    # closely enough (pose-angle accuracy, §10/§15) — exact tolerance is
    # BLK-04/RV-04, a separate register item from this task's BLK-14.
    pose_angle_reliable: bool
    # The per-measurement reliability level(s) feeding this feature
    # (`reliability.assess_reliability`), summarized to the weakest
    # contributing level — never invented independently of that module.
    weakest_measurement_reliability: str
    # How many of the feature's relevant poses (`pose_routing.py`)
    # actually contributed usable evidence for this analysis.
    usable_view_count: int
    # `None` when cross-view agreement was never evaluated (fewer than
    # two contributing poses — `fusion.py`); otherwise whether a
    # disagreement was flagged.
    cross_view_disagreement_detected: bool | None
    # Feature-specific stability considerations noted per-feature in §12
    # (e.g. expression-sensitivity for Lips/Eyes) — `True` when no
    # feature-specific concern is flagged for this computation.
    feature_stability_ok: bool


class ConfidenceStrategy(Protocol):
    """The seam `phase2_scoring_pipeline.py` calls through for every
    feature that reaches a confidence computation (§15).

    `version` mirrors the provenance discipline every other Phase 6 seam
    already follows (`fusion.FusionStrategy.version`,
    `feature_scoring.FeatureScoringFormula.version`).
    """

    version: str

    def compute(self, feature: str, inputs: ConfidenceInputs) -> str | None: ...


class UnconfiguredConfidenceStrategy:
    """Default (and, until BLK-14 resolves, only) `ConfidenceStrategy`.

    Deliberately never assigns a `High`/`Medium`/`Low` level — the exact
    numeric thresholds a real assessment would need are 🔴 TBD (register
    `BLK-14`, RV-09), and no threshold is invented here. Always returns
    `None` ("confidence not yet computable"), which is structurally
    distinct from, and never merged into, whatever `score` value the
    caller pairs it with — satisfying this task's core acceptance
    criterion (score/confidence structural separation) regardless of
    whether a real threshold set is ever plugged in.
    """

    version = "phase6-confidence-unconfigured-v1"

    def compute(self, feature: str, inputs: ConfidenceInputs) -> str | None:
        return None


class HeuristicConfidenceStrategy:
    """Provisional `ConfidenceStrategy` (human-confirmed scope, 2026-08-06)
    — narrower than a real resolution of BLK-14.

    Unlike the scoring-formula problem (BLK-10), confidence is an
    evidence-quality assessment, not an aesthetic judgment — "how much do
    we trust this measurement," never "how good does this feature look."
    That makes a reasonable provisional heuristic much safer than
    inventing a proportion-scoring formula would be. The exact numeric
    thresholds `PHASE2_SCORING_SPEC.md` §15/RV-09 calls for remain 🔴
    open; the ordering below is a swappable default, not a confirmed
    final answer.
    """

    version = "phase6-confidence-heuristic-v1"

    def compute(self, feature: str, inputs: ConfidenceInputs) -> str | None:
        if not inputs["image_quality_ok"] or not inputs["pose_angle_reliable"]:
            return "Low"
        if inputs["weakest_measurement_reliability"] == "Low":
            return "Low"
        if inputs["cross_view_disagreement_detected"]:
            return "Low"
        if (
            inputs["weakest_measurement_reliability"] == "High"
            and inputs["usable_view_count"] >= 2
            and inputs["feature_stability_ok"]
        ):
            return "High"
        return "Medium"
