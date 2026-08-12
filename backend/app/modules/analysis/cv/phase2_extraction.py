"""Per-pose deterministic CV extraction (P2-CV-002).

Extends Phase 1's frontal-photo pipeline (`mediapipe_service.py` +
`opencv_service.py`, "✅ ESTABLISHED IN PHASE 1" per
`PHASE2_ARCHITECTURE.md` §7.1) to run against each of the seven pose
types, per that same section's feasibility classification:

- `FRONT_FACE`: the existing, unchanged frontal pipeline.
- `SMILE`, `LEFT_45`, `RIGHT_45`: frontal-ish framing where the same
  landmark-ratio math is "🔵 likely feasible", reused as-is (bilateral
  comparison within a single image, §7.1).
- `LEFT_PROFILE`, `RIGHT_PROFILE`: a distinct, narrower measurement set
  (`cv/profile_measurements.py`) scoped exactly to the two capabilities
  §7.1 names as "🔵 likely feasible" for a single non-frontal pose
  (profile jaw angle; profile projection/protrusion).
- `TOP_OF_HEAD`: no landmark-based extraction is attempted. MediaPipe's
  Face Mesh has no crown/hairline model, and §7.1 classifies
  hair/appearance signals as "🔴 requires Phase 2 validation" — inventing
  a contour heuristic here would be exactly the kind of unbased
  assumption `CLAUDE.md` §10 prohibits. This mirrors
  `capture/pose_validation.py::_check_pose_specific_regions`'s identical
  treatment of `TOP_OF_HEAD` (accepted/skipped, not faked).

Achievable *precision* for every non-frontal pose is unvalidated
(`P2-CV-CAL-001`, `BLK-13`) — this module only has to run successfully
and produce a value; `reliability.py` is what reflects that the value's
trustworthiness is capped until calibration resolves it.

`FRONT_FACE` additionally carries `skin_symmetry_score`
(`cv/skin_measurements.py`, explicit product direction, 2026-08-10
session) — a pixel-based left/right cheek tone-and-texture comparison,
not a landmark-geometry ratio, so it's computed separately from
`compute_measurements` and only for this one pose (the most consistent
lighting/angle for a tone comparison; `SMILE`/`LEFT_45`/`RIGHT_45` don't
get it, to avoid a spurious cross-pose lighting difference reading as a
skin difference). A failure here (degenerate cheek region, undecodable
image) is caught locally and simply omits the signal — it never fails
`FRONT_FACE`'s other, unrelated geometric measurements.
"""

import logging
from typing import TypedDict

from app.db.models.pose_image import POSE_TYPES
from app.modules.analysis.cv.mediapipe_service import detect_landmarks
from app.modules.analysis.cv.opencv_service import FacialMeasurements, compute_measurements
from app.modules.analysis.cv.profile_measurements import compute_profile_measurements
from app.modules.analysis.cv.skin_measurements import SkinMeasurementError, compute_skin_symmetry

logger = logging.getLogger(__name__)

__all__ = [
    "PoseExtractionError",
    "PoseSignals",
    "extract_pose_signals",
]

# "🔵 likely feasible" frontal-ish poses per §7.1 — the existing frontal
# ratio math runs unmodified against each.
_FRONTAL_LIKE_POSES = frozenset({"FRONT_FACE", "SMILE", "LEFT_45", "RIGHT_45"})
_PROFILE_POSES = frozenset({"LEFT_PROFILE", "RIGHT_PROFILE"})
_NO_EXTRACTION_POSES = frozenset({"TOP_OF_HEAD"})

assert _FRONTAL_LIKE_POSES | _PROFILE_POSES | _NO_EXTRACTION_POSES == frozenset(POSE_TYPES)


class PoseExtractionError(Exception):
    """A per-pose CV extraction failure — degenerate geometry, not a `CVError`.

    Kept distinct from `CVError` (landmark-detection failures) so callers
    can catch "no measurement is possible for this pose" as one family
    regardless of which stage produced it, without conflating it with
    upstream image-decoding/model errors.
    """


class PoseSignals(TypedDict):
    pose_type: str
    values: dict[str, float]


def _flatten_frontal(measurements: FacialMeasurements) -> dict[str, float]:
    """Select the subset of Phase 1's flat ratio set carried into Phase 2 evidence.

    `face_shape` and `facial_thirds` are Phase 1 presentation-layer
    derivatives (a categorical label and a proportions breakdown), not
    themselves feature-routed numeric signals per `PHASE2_ARCHITECTURE.md`
    §8/§12 — omitted here, not lost (Phase 1's own `run_cv_pipeline` still
    produces them unchanged for legacy rows).
    """
    return {
        "brow_to_eye_gap_ratio": measurements["brow_to_eye_gap_ratio"],
        "interocular_distance_ratio": measurements["interocular_distance_ratio"],
        "eye_width_ratio": measurements["eye_width_ratio"],
        "nose_width_ratio": measurements["nose_width_ratio"],
        "nose_length_ratio": measurements["nose_length_ratio"],
        "mouth_width_ratio": measurements["mouth_width_ratio"],
        "lip_fullness_ratio": measurements["lip_fullness_ratio"],
        "jaw_width_ratio": measurements["jaw_width_ratio"],
        "chin_width_ratio": measurements["chin_width_ratio"],
        "face_width_to_height_ratio": measurements["face_width_to_height_ratio"],
        "symmetry_score": measurements["symmetry_score"],
    }


def extract_pose_signals(pose_type: str, image_bytes: bytes) -> PoseSignals:
    """Run per-pose deterministic CV extraction for one validated pose image.

    Args:
        pose_type: One of the seven confirmed `pose_type` values.
        image_bytes: Raw bytes of a previously-validated (`VALID`) pose image.

    Returns:
        `PoseSignals` — `values` is empty for `TOP_OF_HEAD` (no extraction
        attempted, see module docstring), never partially populated
        otherwise.

    Raises:
        ValueError: `pose_type` isn't one of the seven confirmed values.
        CVError: Landmark detection failed (unreadable image, no/multiple
            faces, missing model asset) — same exceptions Phase 1's
            pipeline raises.
        PoseExtractionError: Landmarks were detected but degenerated into
            an unusable geometry for this pose's measurement set (e.g. a
            near-zero denominator).
    """
    if pose_type not in POSE_TYPES:
        raise ValueError(f"Unknown pose_type: {pose_type!r}")

    if pose_type in _NO_EXTRACTION_POSES:
        return PoseSignals(pose_type=pose_type, values={})

    landmarks = detect_landmarks(image_bytes)

    try:
        if pose_type in _FRONTAL_LIKE_POSES:
            values = _flatten_frontal(compute_measurements(landmarks))
            if pose_type == "FRONT_FACE":
                try:
                    values["skin_symmetry_score"] = compute_skin_symmetry(image_bytes, landmarks)
                except SkinMeasurementError as exc:
                    # Local, not propagated — a skin-sampling failure must
                    # never take down FRONT_FACE's other, unrelated
                    # geometric measurements (module docstring).
                    logger.warning(
                        "Phase 2 CV: skin symmetry sampling failed for FRONT_FACE: %s", exc
                    )
        elif pose_type in _PROFILE_POSES:
            values = dict(compute_profile_measurements(landmarks))
        else:  # pragma: no cover - guarded by the module-level assert above
            raise ValueError(f"Unhandled pose_type: {pose_type!r}")
    except (ArithmeticError, ZeroDivisionError) as exc:
        raise PoseExtractionError(
            f"Degenerate landmark geometry for pose {pose_type!r}: {exc}"
        ) from exc

    return PoseSignals(pose_type=pose_type, values=values)
