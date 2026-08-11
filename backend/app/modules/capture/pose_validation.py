"""Phase 4 pose/image-quality validation pipeline (P2-VAL-001–006, PHASE2_TASKS.md §10).

Implements the two-layer pipeline `PHASE2_ARCHITECTURE.md` §4 diagrams:
face detection -> pose correctness (Layer A) -> image-quality checks
(Layer B: sharpness, lighting, obstruction, framing) -> pose-specific
required-region visibility -> `overall_usable` aggregation. Basic file
validation (type/size, P2-VAL-001) already runs earlier, synchronously,
in `capture/service.py::submit_pose` (reusing Phase 1's mechanism per
P2-API-012) — this module only ever sees a file that already passed that
check.

Every numeric threshold below is a `PoseValidationConfig` field sourced
from `Settings`, never a hardcoded constant — `BLK-06` leaves the actual
pose-angle/blur/lighting/framing/region-visibility production values
unresolved pending calibration against a labeled dataset (P2-VAL-CAL-001,
a separate, not-yet-startable task: it requires real photographs and a
human calibration decision, not something this pipeline can invent). The
defaults in `Settings` are sized against this repo's own synthetic-face
test fixture, not a calibration dataset, exactly like `P2-VAL-004`/`005`'s
own "mechanism may proceed, final configuration blocked" status describes.

Layer A (pose correctness) has no classification approach selected
upstream either (`BLK-06`) — `_default_pose_correctness_classifier` is a
pass-through placeholder, not a decision. `run_pose_validation_pipeline`
accepts a `pose_correctness_classifier` override so a real classifier can
be plugged in later without touching any other pipeline code.

Two further checks run alongside the original six, added on top of this
pipeline rather than part of its original scope: `duplicate_photo`
(cross-slot — the same photo must not be submitted for two different pose
slots in one capture set) and `face_identity_consistent` (cross-slot — all
seven poses must be geometrically consistent with being the same person).
Both compare the current submission against `sibling_signatures`, cheap
signatures (`content_hash`, `identity_signature`) already computed and
stored on each of that capture set's other `VALID` slots — no re-read of
sibling image bytes from storage is needed. Like the six original checks,
their numeric tolerances (`duplicate_hash_max_distance`,
`identity_max_ratio_deviation`) are uncalibrated `Settings`-sourced
defaults, not confirmed production values — no labeled dataset exists for
these either. `face_identity_consistent` deliberately uses a landmark-ratio
geometry proxy rather than a dedicated face-recognition embedding model,
to avoid adding a new dependency and its resource cost on this deployment
(`CLAUDE.md` §19 open item #2's Replit resource-constraint concern applies
just as much to a face-recognition model as to a self-hosted LLM) — this
is a best-effort proxy, not a certified biometric identity check.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from typing import Protocol, TypedDict

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from app.core.config import Settings
from app.modules.analysis.cv.mediapipe_service import (
    CVError,
    FaceLandmarks,
    ModelNotAvailableError,
    MultipleFacesDetectedError,
    NoFaceDetectedError,
    detect_landmarks,
)
from app.modules.analysis.cv.opencv_service import LANDMARK_INDICES
from app.modules.analysis.cv.profile_measurements import compute_profile_measurements
from app.modules.capture.validation_details import (
    PassFailResult,
    PassFailWithDetail,
    PoseCorrectnessResult,
    ValidationDetails,
    build_validation_details,
)

logger = logging.getLogger(__name__)

_FRONTALISH_POSES = frozenset({"FRONT_FACE", "SMILE"})
_ANGLE45_POSES = frozenset({"LEFT_45", "RIGHT_45"})
_PROFILE_POSES = frozenset({"LEFT_PROFILE", "RIGHT_PROFILE"})
# TOP_OF_HEAD has no frontal-landmark analogue — see
# `_check_pose_specific_regions`'s docstring.

#: Pose families for `face_identity_consistent` comparisons — a frontal
#: ratio vector isn't comparable to a profile one, so identity is only
#: ever compared within a family. `TOP_OF_HEAD` belongs to neither.
_IDENTITY_FRONTAL_FAMILY = _FRONTALISH_POSES | _ANGLE45_POSES
_IDENTITY_PROFILE_FAMILY = _PROFILE_POSES

_NO_LANDMARKS_DETAIL = "Could not evaluate — no usable face landmarks."


class SiblingSignature(TypedDict):
    """One other pose slot's stored signature, for cross-slot comparison.

    Built by the caller (`capture/service.py`) from the `content_hash`/
    `identity_signature` already stored in each `VALID` sibling's
    `validation_details` — never requires reading a sibling's image bytes
    back from storage.
    """

    pose_type: str
    content_hash: str
    identity_signature: list[float] | None


@dataclass(frozen=True)
class PoseValidationConfig:
    """Externally configurable thresholds for Layer B / region checks (BLK-06).

    Every field maps 1:1 to a `Settings.pose_validation_*` value — no
    numeric threshold is ever hardcoded in the check functions below, per
    `P2-VAL-004`/`P2-VAL-005`'s explicit acceptance criteria.
    """

    sharpness_min_variance: float
    lighting_min_mean_luma: float
    lighting_max_mean_luma: float
    lighting_max_side_luma_ratio: float
    min_face_height_frac: float
    max_face_height_frac: float
    min_face_width_frac: float
    max_face_width_frac: float
    min_eye_span_frac: float
    frontal_max_yaw_offset: float
    angle45_min_yaw_offset: float
    angle45_max_yaw_offset: float
    profile_min_yaw_offset: float
    duplicate_hash_max_distance: int
    identity_max_ratio_deviation: float


def build_pose_validation_config(settings: Settings) -> PoseValidationConfig:
    """Build a `PoseValidationConfig` from the process-wide `Settings`."""
    return PoseValidationConfig(
        sharpness_min_variance=settings.pose_validation_sharpness_min_variance,
        lighting_min_mean_luma=settings.pose_validation_lighting_min_mean_luma,
        lighting_max_mean_luma=settings.pose_validation_lighting_max_mean_luma,
        lighting_max_side_luma_ratio=settings.pose_validation_lighting_max_side_luma_ratio,
        min_face_height_frac=settings.pose_validation_min_face_height_frac,
        max_face_height_frac=settings.pose_validation_max_face_height_frac,
        min_face_width_frac=settings.pose_validation_min_face_width_frac,
        max_face_width_frac=settings.pose_validation_max_face_width_frac,
        min_eye_span_frac=settings.pose_validation_min_eye_span_frac,
        frontal_max_yaw_offset=settings.pose_validation_frontal_max_yaw_offset,
        angle45_min_yaw_offset=settings.pose_validation_angle45_min_yaw_offset,
        angle45_max_yaw_offset=settings.pose_validation_angle45_max_yaw_offset,
        profile_min_yaw_offset=settings.pose_validation_profile_min_yaw_offset,
        duplicate_hash_max_distance=settings.pose_validation_duplicate_hash_max_distance,
        identity_max_ratio_deviation=settings.pose_validation_identity_max_ratio_deviation,
    )


class PoseCorrectnessClassifier(Protocol):
    """Layer-A classifier interface (`{ passed, detected_pose }`, P2-VAL-003)."""

    def __call__(
        self, pose_type: str, landmarks: FaceLandmarks | None
    ) -> PoseCorrectnessResult: ...


def _default_pose_correctness_classifier(
    pose_type: str, landmarks: FaceLandmarks | None
) -> PoseCorrectnessResult:
    """Placeholder Layer-A classifier (P2-VAL-003) — always passes.

    No pose-classification model/approach or angle-tolerance has been
    selected upstream (`BLK-06`), so this default does not attempt to
    classify anything: `detected_pose: None` means "not yet classified",
    not "classified as unknown". Actual pose-mismatch rejection stays
    unavailable until `BLK-06` resolves via `P2-VAL-CAL-001` and a real
    classifier is passed to `run_pose_validation_pipeline`.
    """
    return PoseCorrectnessResult(passed=True, detected_pose=None)


def _face_dims(landmarks: FaceLandmarks) -> tuple[float, float]:
    """Return `(face_width_frac, face_height_frac)` — already image-normalized."""
    forehead = landmarks.points[LANDMARK_INDICES["forehead_top"]]
    chin = landmarks.points[LANDMARK_INDICES["chin_bottom"]]
    left = landmarks.points[LANDMARK_INDICES["face_edge_a"]]
    right = landmarks.points[LANDMARK_INDICES["face_edge_b"]]
    return abs(right.x - left.x), abs(chin.y - forehead.y)


def _face_crop(rgb: np.ndarray, landmarks: FaceLandmarks) -> np.ndarray | None:
    """Return the pixel-space bounding-box crop around `landmarks`, or `None` if degenerate."""
    h, w, _ = rgb.shape
    xs = [point.x * w for point in landmarks.points]
    ys = [point.y * h for point in landmarks.points]
    x0 = max(0, int(min(xs)) - 4)
    x1 = min(w, int(max(xs)) + 4)
    y0 = max(0, int(min(ys)) - 4)
    y1 = min(h, int(max(ys)) + 4)
    if x1 <= x0 or y1 <= y0:
        return None
    return rgb[y0:y1, x0:x1]


def _check_sharpness(
    rgb: np.ndarray, landmarks: FaceLandmarks, config: PoseValidationConfig
) -> PassFailResult:
    """Blur/sharpness check via Laplacian variance on the face crop (Layer B)."""
    crop = _face_crop(rgb, landmarks)
    if crop is None:
        return PassFailResult(passed=False)
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    variance = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    return PassFailResult(passed=variance >= config.sharpness_min_variance)


def _check_lighting(
    rgb: np.ndarray, landmarks: FaceLandmarks, config: PoseValidationConfig
) -> PassFailResult:
    """Lighting-adequacy check: mean luminance band + left/right balance (Layer B)."""
    crop = _face_crop(rgb, landmarks)
    if crop is None:
        return PassFailResult(passed=False)
    luma = 0.299 * crop[:, :, 0] + 0.587 * crop[:, :, 1] + 0.114 * crop[:, :, 2]
    mean = float(np.mean(luma))
    if not (config.lighting_min_mean_luma <= mean <= config.lighting_max_mean_luma):
        return PassFailResult(passed=False)
    mid = crop.shape[1] // 2
    if mid < 1:
        return PassFailResult(passed=True)
    left = float(np.mean(luma[:, :mid]))
    right = float(np.mean(luma[:, mid:]))
    ratio = max(left, right) / max(min(left, right), 1.0)
    return PassFailResult(passed=ratio <= config.lighting_max_side_luma_ratio)


def _check_obstruction(
    landmarks: FaceLandmarks,
    config: PoseValidationConfig,
    *,
    pose_type: str,
) -> PassFailWithDetail:
    """Obstruction-detection proxy: eyes must span a plausible width (Layer B).

    Sunglasses/hair/a hand over the eyes typically collapse or distort the
    eye landmarks MediaPipe reports — the same proxy Phase 1's "clear"
    guideline check uses (`upload/guideline_checks.py`), reimplemented
    here with an externally configurable tolerance rather than that
    module's hardcoded constants.

    Frontal poses require *both* eyes to meet the span floor. For 45° and
    profile poses the far-side eye is foreshortened even when fully
    visible, so only the larger (near) eye is required — requiring both
    produced false `obstruction` rejects on clear turned photos.
    """
    eye_a_outer = landmarks.points[LANDMARK_INDICES["eye_a_outer"]]
    eye_a_inner = landmarks.points[LANDMARK_INDICES["eye_a_inner"]]
    eye_b_outer = landmarks.points[LANDMARK_INDICES["eye_b_outer"]]
    eye_b_inner = landmarks.points[LANDMARK_INDICES["eye_b_inner"]]
    eye_a_span = abs(eye_a_inner.x - eye_a_outer.x)
    eye_b_span = abs(eye_b_inner.x - eye_b_outer.x)
    if pose_type in _FRONTALISH_POSES:
        eyes_ok = (
            eye_a_span >= config.min_eye_span_frac and eye_b_span >= config.min_eye_span_frac
        )
    else:
        # TOP_OF_HEAD / 45° / profile: near-eye proxy only.
        eyes_ok = max(eye_a_span, eye_b_span) >= config.min_eye_span_frac
    if eyes_ok:
        return PassFailWithDetail(passed=True)
    return PassFailWithDetail(
        passed=False, detail="Eyes look obscured — remove sunglasses, hats, or hair over the face."
    )


def _check_framing(
    face_width: float, face_height: float, config: PoseValidationConfig
) -> PassFailResult:
    """Framing check: face bounding box must fall within a plausible size band (Layer B)."""
    passed = (
        config.min_face_height_frac <= face_height <= config.max_face_height_frac
        and config.min_face_width_frac <= face_width <= config.max_face_width_frac
    )
    return PassFailResult(passed=passed)


def _check_pose_specific_regions(
    pose_type: str, landmarks: FaceLandmarks, face_width: float, config: PoseValidationConfig
) -> PassFailWithDetail:
    """Per-pose-type required-region visibility check (P2-VAL-005).

    Uses nose-offset-from-midline (yaw) as a best-effort proxy for head
    turn — the same geometric quantity Phase 1's "facing" guideline check
    derives, banded differently per pose type. `TOP_OF_HEAD` has no
    frontal-face-landmark analogue (its required region is the crown, not
    a facial feature MediaPipe's Face Mesh models), so it is accepted
    unconditionally with an explicit "not yet assessed" detail rather than
    inventing a heuristic with no defensible basis — the real approach for
    that pose type is part of `BLK-06`'s resolution, same as every other
    numeric tolerance here.
    """
    if pose_type == "TOP_OF_HEAD":
        return PassFailWithDetail(
            passed=True,
            detail=(
                "Top-of-head region visibility is not yet assessed by an automated "
                "check — accepted pending calibration (BLK-06)."
            ),
        )

    nose = landmarks.points[LANDMARK_INDICES["nose_tip"]]
    left = landmarks.points[LANDMARK_INDICES["face_edge_a"]]
    right = landmarks.points[LANDMARK_INDICES["face_edge_b"]]
    mid_x = (left.x + right.x) / 2.0
    yaw_offset = abs(nose.x - mid_x) / max(face_width, 1e-6)

    if pose_type in _FRONTALISH_POSES:
        passed = yaw_offset <= config.frontal_max_yaw_offset
        detail = "Face doesn't look straight-on enough for this pose."
    elif pose_type in _ANGLE45_POSES:
        passed = config.angle45_min_yaw_offset <= yaw_offset <= config.angle45_max_yaw_offset
        detail = "Head turn doesn't look like a 45° angle for this pose."
    elif pose_type in _PROFILE_POSES:
        passed = yaw_offset >= config.profile_min_yaw_offset
        detail = "Head isn't turned far enough to show a full profile."
    else:
        raise ValueError(f"Unknown pose_type: {pose_type!r}")

    if passed:
        return PassFailWithDetail(passed=True)
    return PassFailWithDetail(passed=False, detail=detail)


def _compute_average_hash(rgb: np.ndarray, hash_size: int = 16) -> str:
    """Perceptual average-hash ("aHash") of the whole image (cross-slot duplicate check).

    Resizes to `hash_size` x `hash_size` grayscale and thresholds each
    pixel against the mean, packing the result into a hex string —
    dependency-free (PIL/OpenCV/numpy only), so two submissions of
    visually the same photo hash close together in Hamming distance even
    if re-compressed/resized slightly differently, while two genuinely
    different photos hash far apart. Deliberately whole-image rather than
    face-crop-only, so it also catches same-file reuse regardless of
    framing/crop.
    """
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    small = cv2.resize(gray, (hash_size, hash_size), interpolation=cv2.INTER_AREA)
    mean = float(np.mean(small))
    bits = (small.flatten() > mean).astype(np.uint8)
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return format(value, f"0{(hash_size * hash_size + 3) // 4}x")


def _hamming_distance(hash_a: str, hash_b: str) -> int:
    """Bit-level Hamming distance between two same-length hex hash strings.

    Returns `-1` (never a match) if either hash is missing/malformed —
    e.g. a sibling submission that was rejected before a hash could be
    computed.
    """
    if not hash_a or not hash_b or len(hash_a) != len(hash_b):
        return -1
    try:
        return bin(int(hash_a, 16) ^ int(hash_b, 16)).count("1")
    except ValueError:
        return -1


def _check_duplicate(
    content_hash: str,
    sibling_signatures: tuple[SiblingSignature, ...],
    config: PoseValidationConfig,
) -> PassFailWithDetail:
    """Reject a submission that is (near-)identical to another slot's photo.

    Each of the seven poses must be a distinct photo — compares this
    image's perceptual hash against every other pose slot already `VALID`
    in the same capture set.
    """
    for sibling in sibling_signatures:
        distance = _hamming_distance(content_hash, sibling["content_hash"])
        if distance != -1 and distance <= config.duplicate_hash_max_distance:
            return PassFailWithDetail(
                passed=False,
                detail=(
                    f"This photo looks like it's already been used for the "
                    f"{sibling['pose_type']} pose. Please take a new, distinct photo."
                ),
            )
    return PassFailWithDetail(passed=True)


def _identity_family(pose_type: str) -> str | None:
    """Return which identity-comparison family `pose_type` belongs to, or `None`.

    A frontal-ish ratio vector isn't comparable to a profile one, so
    `face_identity_consistent` only ever compares within a family.
    `TOP_OF_HEAD` belongs to neither (no facial landmarks exist for it).
    """
    if pose_type in _IDENTITY_FRONTAL_FAMILY:
        return "frontal"
    if pose_type in _IDENTITY_PROFILE_FAMILY:
        return "profile"
    return None


def _face_identity_signature(
    pose_type: str, landmarks: FaceLandmarks, face_width: float, face_height: float
) -> list[float] | None:
    """Best-effort, pose-family-scoped facial-geometry proxy for identity consistency.

    Not a certified biometric/face-recognition embedding — see the module
    docstring for why a landmark-ratio proxy was chosen over a dedicated
    face-recognition model. Returns `None` when no comparable signature
    exists for `pose_type` (`TOP_OF_HEAD`) or the face bounding box is
    degenerate.
    """
    family = _identity_family(pose_type)
    if family == "frontal":
        if face_width <= 1e-6 or face_height <= 1e-6:
            return None
        eye_a_outer = landmarks.points[LANDMARK_INDICES["eye_a_outer"]]
        eye_b_outer = landmarks.points[LANDMARK_INDICES["eye_b_outer"]]
        nose_a = landmarks.points[LANDMARK_INDICES["nose_alar_a"]]
        nose_b = landmarks.points[LANDMARK_INDICES["nose_alar_b"]]
        jaw_a = landmarks.points[LANDMARK_INDICES["jaw_a"]]
        jaw_b = landmarks.points[LANDMARK_INDICES["jaw_b"]]
        mouth_a = landmarks.points[LANDMARK_INDICES["mouth_corner_a"]]
        mouth_b = landmarks.points[LANDMARK_INDICES["mouth_corner_b"]]
        return [
            round(abs(eye_b_outer.x - eye_a_outer.x) / face_width, 4),
            round(abs(nose_b.x - nose_a.x) / face_width, 4),
            round(abs(jaw_b.x - jaw_a.x) / face_width, 4),
            round(abs(mouth_b.x - mouth_a.x) / face_width, 4),
            round(face_width / face_height, 4),
        ]
    if family == "profile":
        try:
            measurements = compute_profile_measurements(landmarks)
        except ZeroDivisionError:
            return None
        return [
            measurements["nose_projection_ratio"],
            measurements["chin_projection_ratio"],
        ]
    return None


def _check_identity(
    identity_signature: list[float] | None,
    pose_type: str,
    sibling_signatures: tuple[SiblingSignature, ...],
    config: PoseValidationConfig,
) -> PassFailWithDetail:
    """Reject a submission whose face doesn't geometrically match earlier poses.

    Only compares against siblings in the same pose family (see
    `_face_identity_signature`). A submission with no comparable signature
    (`TOP_OF_HEAD`, or a degenerate detection) is accepted unconditionally
    with an explicit "not yet assessed" detail — the same treatment
    `_check_pose_specific_regions` already gives `TOP_OF_HEAD`, rather than
    inventing a heuristic with no defensible basis.
    """
    if identity_signature is None:
        return PassFailWithDetail(
            passed=True,
            detail=(
                "Face-identity consistency is not yet assessed for this pose — "
                "accepted pending a dedicated check."
            ),
        )
    family = _identity_family(pose_type)
    for sibling in sibling_signatures:
        sibling_vector = sibling["identity_signature"]
        if sibling_vector is None or _identity_family(sibling["pose_type"]) != family:
            continue
        # Left vs right profile use mirrored projection geometry — the
        # nose/chin ratios are not comparable within the current 0.12
        # tolerance even for the same person (measured on this repo's
        # dummy-poses set). Only compare profile slots to the same
        # pose_type; frontal/45° family members remain cross-comparable.
        if family == "profile" and sibling["pose_type"] != pose_type:
            continue
        if len(sibling_vector) != len(identity_signature):
            continue
        deviations = [
            abs(a - b) / max(abs(b), 1e-6)
            for a, b in zip(identity_signature, sibling_vector, strict=True)
        ]
        if (sum(deviations) / len(deviations)) > config.identity_max_ratio_deviation:
            return PassFailWithDetail(
                passed=False,
                detail=(
                    f"This photo's face doesn't match your {sibling['pose_type']} pose. "
                    "Make sure all 7 photos are of the same person from the same session."
                ),
            )
    return PassFailWithDetail(passed=True)


def _rejected_details(
    *,
    pose_correctness: PoseCorrectnessResult,
    face_detected: bool,
    single_usable_face: bool,
    content_hash: str,
) -> ValidationDetails:
    """Build a fully-rejected `ValidationDetails` for the "no usable landmarks" branch."""
    no_landmarks = PassFailWithDetail(passed=False, detail=_NO_LANDMARKS_DETAIL)
    checks = {
        "pose_correctness": pose_correctness["passed"],
        "face_detected": face_detected,
        "single_usable_face": single_usable_face,
        "sharpness": False,
        "lighting": False,
        "obstruction": False,
        "framing": False,
        "pose_specific_regions_visible": False,
        "duplicate_photo": False,
        "face_identity_consistent": False,
    }
    return build_validation_details(
        pose_correctness=pose_correctness,
        face_detected=face_detected,
        single_usable_face=single_usable_face,
        sharpness=PassFailResult(passed=False),
        lighting=PassFailResult(passed=False),
        obstruction=no_landmarks,
        framing=PassFailResult(passed=False),
        pose_specific_regions_visible=no_landmarks,
        duplicate_photo=no_landmarks,
        face_identity_consistent=no_landmarks,
        content_hash=content_hash,
        identity_signature=None,
        overall_usable=False,
        rejection_reasons=[key for key, passed in checks.items() if not passed],
    )


def run_pose_validation_pipeline(
    pose_type: str,
    image_bytes: bytes,
    config: PoseValidationConfig,
    *,
    pose_correctness_classifier: PoseCorrectnessClassifier = _default_pose_correctness_classifier,
    sibling_signatures: tuple[SiblingSignature, ...] = (),
) -> ValidationDetails:
    """Run the full Layer A + Layer B + region-visibility pipeline for one submission.

    Order matches `PHASE2_ARCHITECTURE.md` §4's diagram: face detection ->
    pose correctness -> image-quality checks -> pose-specific region
    visibility -> cross-slot duplicate/identity checks -> `overall_usable`
    aggregation (P2-VAL-002 through P2-VAL-006, plus the cross-slot checks
    added on top — see module docstring). Never raises for an ordinary
    bad-photo case (unreadable file, no face, multiple faces, poor
    quality) — those are terminal `REJECTED` outcomes, not exceptions;
    only truly unexpected failures propagate to the caller.

    `sibling_signatures` is the caller-supplied set of this capture set's
    other already-`VALID` slots (see `SiblingSignature`) — empty for the
    first pose submitted, or when the caller doesn't have this context.
    """
    try:
        rgb = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
    except (UnidentifiedImageError, OSError):
        pose_correctness = pose_correctness_classifier(pose_type, None)
        return _rejected_details(
            pose_correctness=pose_correctness,
            face_detected=False,
            single_usable_face=False,
            content_hash="",
        )

    content_hash = _compute_average_hash(rgb)

    landmarks: FaceLandmarks | None
    try:
        landmarks = detect_landmarks(image_bytes)
        face_detected = True
        single_usable_face = True
    except NoFaceDetectedError:
        landmarks = None
        face_detected = False
        single_usable_face = False
    except MultipleFacesDetectedError:
        landmarks = None
        face_detected = True
        single_usable_face = False
    except ModelNotAvailableError:
        logger.error("Pose validation: FaceLandmarker model missing.", exc_info=True)
        landmarks = None
        face_detected = False
        single_usable_face = False
    except CVError:
        logger.warning("Pose validation: face detection failed.", exc_info=True)
        landmarks = None
        face_detected = False
        single_usable_face = False

    pose_correctness = pose_correctness_classifier(pose_type, landmarks)

    if landmarks is None:
        return _rejected_details(
            pose_correctness=pose_correctness,
            face_detected=face_detected,
            single_usable_face=single_usable_face,
            content_hash=content_hash,
        )

    face_width, face_height = _face_dims(landmarks)
    sharpness = _check_sharpness(rgb, landmarks, config)
    lighting = _check_lighting(rgb, landmarks, config)
    obstruction = _check_obstruction(landmarks, config, pose_type=pose_type)
    framing = _check_framing(face_width, face_height, config)
    regions = _check_pose_specific_regions(pose_type, landmarks, face_width, config)
    duplicate_photo = _check_duplicate(content_hash, sibling_signatures, config)
    identity_signature = _face_identity_signature(pose_type, landmarks, face_width, face_height)
    face_identity_consistent = _check_identity(
        identity_signature, pose_type, sibling_signatures, config
    )

    checks = {
        "pose_correctness": pose_correctness["passed"],
        "face_detected": face_detected,
        "single_usable_face": single_usable_face,
        "sharpness": sharpness["passed"],
        "lighting": lighting["passed"],
        "obstruction": obstruction["passed"],
        "framing": framing["passed"],
        "pose_specific_regions_visible": regions["passed"],
        "duplicate_photo": duplicate_photo["passed"],
        "face_identity_consistent": face_identity_consistent["passed"],
    }
    overall_usable = all(checks.values())

    return build_validation_details(
        pose_correctness=pose_correctness,
        face_detected=face_detected,
        single_usable_face=single_usable_face,
        sharpness=sharpness,
        lighting=lighting,
        obstruction=obstruction,
        framing=framing,
        pose_specific_regions_visible=regions,
        duplicate_photo=duplicate_photo,
        face_identity_consistent=face_identity_consistent,
        content_hash=content_hash,
        identity_signature=identity_signature,
        overall_usable=overall_usable,
        rejection_reasons=[key for key, passed in checks.items() if not passed],
    )
