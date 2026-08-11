"""`pose_images.validation_details` read/write contract (P2-DB-003).

Implements the conceptual shape from `PHASE2_DATABASE.md` §3.2: this
JSONB column stores validation *results* (pass/fail per check),
never the numeric thresholds/methodology that produced them (§3.3).
Threshold values (blur cutoff, lighting minimum, angle tolerance) are
calibration/technical TBDs owned by application/CV configuration, not
schema or this serialization contract — `write_validation_details`
rejects any payload that isn't built through `build_validation_details`
below, so a threshold constant can never be smuggled into a sibling
key by accident.
"""

from typing import Any, TypedDict

# The fixed set of top-level keys `PHASE2_DATABASE.md` §3.2 defines —
# used to reject unknown keys (which could otherwise be a smuggled-in
# threshold/config value) and to guarantee every read/write round-trips
# the exact same shape.
_EXPECTED_KEYS = frozenset(
    {
        "pose_correctness",
        "face_detected",
        "single_usable_face",
        "sharpness",
        "lighting",
        "obstruction",
        "framing",
        "pose_specific_regions_visible",
        "duplicate_photo",
        "face_identity_consistent",
        "content_hash",
        "identity_signature",
        "overall_usable",
        "rejection_reasons",
    }
)


class PoseCorrectnessResult(TypedDict):
    passed: bool
    detected_pose: str | None


class PassFailResult(TypedDict):
    passed: bool


class PassFailWithDetail(TypedDict, total=False):
    passed: bool
    detail: str


class ValidationDetails(TypedDict):
    pose_correctness: PoseCorrectnessResult
    face_detected: bool
    single_usable_face: bool
    sharpness: PassFailResult
    lighting: PassFailResult
    obstruction: PassFailWithDetail
    framing: PassFailResult
    pose_specific_regions_visible: PassFailWithDetail
    duplicate_photo: PassFailWithDetail
    face_identity_consistent: PassFailWithDetail
    #: Perceptual average-hash (hex string) of this submission — stored so
    #: a *later* sibling submission can compare against it without
    #: re-reading this image's bytes from storage.
    content_hash: str
    #: Pose-family-scoped landmark-ratio identity signature (`None` for
    #: pose types with no comparable signature, e.g. `TOP_OF_HEAD`) —
    #: same "store so siblings can compare cheaply" reasoning as
    #: `content_hash`.
    identity_signature: list[float] | None
    overall_usable: bool
    rejection_reasons: list[str]


def build_validation_details(
    *,
    pose_correctness: PoseCorrectnessResult,
    face_detected: bool,
    single_usable_face: bool,
    sharpness: PassFailResult,
    lighting: PassFailResult,
    obstruction: PassFailWithDetail,
    framing: PassFailResult,
    pose_specific_regions_visible: PassFailWithDetail,
    duplicate_photo: PassFailWithDetail,
    face_identity_consistent: PassFailWithDetail,
    content_hash: str,
    identity_signature: list[float] | None,
    overall_usable: bool,
    rejection_reasons: list[str],
) -> ValidationDetails:
    """Construct a `validation_details` payload matching §3.2 exactly.

    This is the only supported way to build a payload for
    `write_validation_details` — keyword-only, so no caller can
    accidentally attach an extra (e.g. threshold) key positionally.
    """
    return ValidationDetails(
        pose_correctness=pose_correctness,
        face_detected=face_detected,
        single_usable_face=single_usable_face,
        sharpness=sharpness,
        lighting=lighting,
        obstruction=obstruction,
        framing=framing,
        pose_specific_regions_visible=pose_specific_regions_visible,
        duplicate_photo=duplicate_photo,
        face_identity_consistent=face_identity_consistent,
        content_hash=content_hash,
        identity_signature=identity_signature,
        overall_usable=overall_usable,
        rejection_reasons=rejection_reasons,
    )


def write_validation_details(details: ValidationDetails) -> dict[str, Any]:
    """Validate `details` against the §3.2 shape and return a JSONB-ready dict.

    Raises:
        ValueError: `details` is missing a required key or carries an
            unrecognized one (the latter is exactly how a stray
            threshold/config value would surface, per §3.3).
    """
    actual_keys = set(details.keys())
    missing = _EXPECTED_KEYS - actual_keys
    if missing:
        raise ValueError(f"validation_details missing required keys: {sorted(missing)}")
    unexpected = actual_keys - _EXPECTED_KEYS
    if unexpected:
        raise ValueError(f"validation_details has unrecognized keys: {sorted(unexpected)}")
    return dict(details)


def read_validation_details(raw: dict[str, Any]) -> ValidationDetails:
    """Parse a JSONB-sourced dict back into the typed §3.2 shape.

    Raises:
        ValueError: `raw` does not match the expected shape — treated as
            untrusted input per `CLAUDE.md` §13 ("never trust ... output
            ... until schema-validated"), even though this data
            originates from this application's own CV/validation stage
            rather than an LLM.
    """
    actual_keys = set(raw.keys())
    missing = _EXPECTED_KEYS - actual_keys
    if missing:
        raise ValueError(f"validation_details missing required keys: {sorted(missing)}")
    unexpected = actual_keys - _EXPECTED_KEYS
    if unexpected:
        raise ValueError(f"validation_details has unrecognized keys: {sorted(unexpected)}")
    return ValidationDetails(
        pose_correctness=raw["pose_correctness"],
        face_detected=raw["face_detected"],
        single_usable_face=raw["single_usable_face"],
        sharpness=raw["sharpness"],
        lighting=raw["lighting"],
        obstruction=raw["obstruction"],
        framing=raw["framing"],
        pose_specific_regions_visible=raw["pose_specific_regions_visible"],
        duplicate_photo=raw["duplicate_photo"],
        face_identity_consistent=raw["face_identity_consistent"],
        content_hash=raw["content_hash"],
        identity_signature=raw["identity_signature"],
        overall_usable=raw["overall_usable"],
        rejection_reasons=raw["rejection_reasons"],
    )
