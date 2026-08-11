"""Per-feature signal normalization (P2-SCORE-001, `PHASE2_TASKS.md` §12).

Status: ⛔ Blocked (Final Configuration) — `BLK-08` (`PHASE2_SCORING_SPEC.md`
§11 RV-01) leaves the bounded-transformation mapping function undefined.
What *may* proceed, per the task's own Implementation Status, is the
interface/pipeline stage: the face-relative and bilateral-difference
normalization staging §11 actually describes, scaffolded as a versioned,
swappable seam that `phase2_scoring_pipeline.py` always calls through —
never an inline formula — mirroring `fusion.py`'s precedent for the same
"scaffold now, plug the blocked research item in later" treatment.

`UnboundedPassthroughNormalization` is the only strategy today. It
classifies each signal by *which* normalization approach §11 says applies
(face-relative vs. bilateral-difference) but never applies the bounded
mapping itself — doing so would mean inventing the exact function BLK-08
defers to research. Every result's `normalized_value` is left `None`, a
value `phase2_measurements.Measurement.normalized_value` already accepts
(it was written as `None` at CV time — `phase2_pipeline.py`), rather than
a fabricated bounded number.
"""

from typing import Protocol, TypedDict

FACE_RELATIVE = "face-relative"
BILATERAL_DIFFERENCE = "bilateral-difference"
NONE_APPLICABLE = "none"

NORMALIZATION_APPROACHES = (FACE_RELATIVE, BILATERAL_DIFFERENCE, NONE_APPLICABLE)


class NormalizationInput(TypedDict):
    measurement_type: str
    raw_value: float
    # A stable in-image reference measurement for face-relative
    # normalization (§11), when one is available — `None` when not.
    reference_value: float | None
    # Whether this signal is itself a left/right bilateral comparison
    # (§11's "bilateral-difference normalization"), distinct from a
    # face-relative single-side measurement.
    is_bilateral_difference: bool


class NormalizationResult(TypedDict):
    normalized_value: float | None
    approach: str


class NormalizationStrategy(Protocol):
    """The seam `phase2_scoring_pipeline.py` calls through for every signal.

    `version` lets the pipeline record which strategy actually produced a
    given normalized value, the same provenance discipline
    `fusion.FusionStrategy.version` already established for Phase 5.
    """

    version: str

    def normalize(self, signal: NormalizationInput) -> NormalizationResult: ...


class UnboundedPassthroughNormalization:
    """Default (and, until BLK-08 resolves, only) `NormalizationStrategy`.

    Deterministic and reproducible for identical input — reruns of the
    same `NormalizationInput` always classify to the same `approach` and
    the same `normalized_value` (`None`), satisfying this task's
    reproducibility acceptance criterion without inventing a mapping.
    """

    version = "phase6-normalization-unbounded-v1"

    def normalize(self, signal: NormalizationInput) -> NormalizationResult:
        if signal["is_bilateral_difference"]:
            approach = BILATERAL_DIFFERENCE
        elif signal["reference_value"] is not None:
            approach = FACE_RELATIVE
        else:
            approach = NONE_APPLICABLE

        # The bounded-mapping function itself (BLK-08 / RV-01) is not
        # defined upstream and is not invented here — see module docstring.
        return NormalizationResult(normalized_value=None, approach=approach)


class SymmetryOnlyNormalization:
    """Provisional `NormalizationStrategy` (human-confirmed scope, 2026-08-06)
    — narrower than a real resolution of BLK-08.

    `symmetry_score` (`cv/opencv_service.py::_symmetry_score`) already
    produces a bounded `[0, 1]` value ("1.0 = perfectly mirror-symmetric
    about the vertical midline") computed by comparing one face's left
    side to its own right side — no external reference/ideal value is
    involved, so bounding it does not require inventing the
    reference-proportion model `PHASE2_SCORING_SPEC.md` §5/§9/§22
    prohibits. Every other measurement type (`*_ratio`) has no defined
    "ideal" — normalizing those toward a score would mean inventing an
    implicit ideal-proportions model, i.e. exactly the excluded
    golden-ratio/beauty-score framing (`PHASE2_REQUIREMENTS_ANALYSIS.md`
    §11) — so they are left unnormalized (`normalized_value: None`),
    identically to `UnboundedPassthroughNormalization`. This class does
    not claim BLK-08 is resolved for any signal beyond `symmetry_score`.
    """

    version = "phase6-normalization-symmetry-only-v1"

    def normalize(self, signal: NormalizationInput) -> NormalizationResult:
        if signal["measurement_type"] == "symmetry_score":
            bounded = max(0.0, min(1.0, signal["raw_value"]))
            return NormalizationResult(normalized_value=bounded, approach=BILATERAL_DIFFERENCE)

        if signal["is_bilateral_difference"]:
            approach = BILATERAL_DIFFERENCE
        elif signal["reference_value"] is not None:
            approach = FACE_RELATIVE
        else:
            approach = NONE_APPLICABLE
        return NormalizationResult(normalized_value=None, approach=approach)
