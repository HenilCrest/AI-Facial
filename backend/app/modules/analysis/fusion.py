"""Multi-view evidence fusion boundary (P2-CV-005, `PHASE2_ARCHITECTURE.md` §9, ADR-P2-06).

Status per `PHASE2_TASKS.md`: ⛔ Blocked. `BLK-16` (the fusion algorithm
itself) and `BLK-15` (cross-view disagreement thresholds) are both
unresolved. What *may* proceed — and is what this module implements — is
the versioned, swappable seam: the orchestrator (`phase2_pipeline.py`)
always calls a `FusionStrategy` through this interface, never an inline
algorithm, so a real strategy can be swapped in later (once BLK-16
resolves) without touching orchestration code.

`PassthroughFusionStrategy` is the only implementation today. It never
blends/averages values from multiple poses into one fused number — doing
so would be exactly the "hardcoded fusion algorithm" this task's
acceptance criteria forbid. Every measurement is emitted single-pose
(`phase2_measurements.FUSION_TYPES`'s `"single-pose"` value only,
`orchestrator`-side — see `phase2_pipeline.py`); this strategy's only job
is to evaluate `cross_view_agreement` (a same-type-measurement spread
check across poses) using a *tunable, unconfirmed* threshold
(`Settings.cv_fusion_disagreement_relative_threshold`), which
`PHASE2_ARCHITECTURE.md` §9 explicitly asks to be recorded "even before
the disagreement-threshold research is resolved" — recording a flag is
not the same as inventing the blending algorithm itself.
"""

from typing import Protocol, TypedDict


class CrossViewAgreement(TypedDict):
    evaluated: bool
    disagreement_detected: bool


class FusionResult(TypedDict):
    # Always `False` until a real strategy resolves BLK-16 — see module
    # docstring. Kept as an explicit field (not inferred) so a future
    # strategy can flip it without changing this shape.
    fused: bool
    cross_view_agreement: CrossViewAgreement


class FusionStrategy(Protocol):
    """The seam `PHASE2_ARCHITECTURE.md` §9 / ADR-P2-06 requires.

    Called once per (feature, measurement type) that has more than one
    contributing pose. `values_by_pose` maps pose type -> raw value for
    that single measurement type only (never mixes different measurement
    types together).

    `version` lets the orchestrator record `facial_analyses.fusion_version`
    from whichever strategy actually ran (P2-CV-005's "correctly populated
    on every analysis" acceptance criterion), rather than hardcoding
    `PassthroughFusionStrategy`'s own version regardless of what was
    injected.
    """

    version: str

    def evaluate(
        self, feature: str, measurement_type: str, values_by_pose: dict[str, float]
    ) -> FusionResult: ...


class PassthroughFusionStrategy:
    """Default (and, until BLK-16 resolves, only) `FusionStrategy`.

    Version-tagged so `facial_analyses.fusion_version` always reflects
    which strategy actually ran, even though this one performs no
    blending.
    """

    version = "phase5-fusion-passthrough-v1"

    def __init__(self, disagreement_relative_threshold: float) -> None:
        self._disagreement_relative_threshold = disagreement_relative_threshold

    def evaluate(
        self, feature: str, measurement_type: str, values_by_pose: dict[str, float]
    ) -> FusionResult:
        if len(values_by_pose) < 2:
            return FusionResult(
                fused=False,
                cross_view_agreement=CrossViewAgreement(
                    evaluated=False, disagreement_detected=False
                ),
            )

        values = list(values_by_pose.values())
        mean = sum(values) / len(values)
        spread = (max(values) - min(values)) / max(abs(mean), 1e-6)
        disagreement_detected = spread > self._disagreement_relative_threshold

        return FusionResult(
            fused=False,
            cross_view_agreement=CrossViewAgreement(
                evaluated=True, disagreement_detected=disagreement_detected
            ),
        )
