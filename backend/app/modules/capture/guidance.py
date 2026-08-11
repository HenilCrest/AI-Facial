"""`validation_details` -> API `validation`/`user_guidance` translation (P2-API-005).

`PHASE2_API_SPEC.md` §6.4/§7: the API-facing single-slot detail response
reuses `pose_images.validation_details` (`validation_details.py`, P2-DB-003)
field-for-field, minus the internal-only `rejection_reasons` key, plus a
derived `user_guidance` array of actionable sentences built from whichever
checks failed. §7 explicitly leaves "the exact translation logic (code ->
sentence)" as an implementation detail not fixed by the contract — the
messages below are this implementation's choice, not a confirmed product
copy deck.
"""

from typing import Any

from app.modules.capture.validation_details import ValidationDetails

#: One human-readable sentence per named check, used when that check's
#: `passed` is `False`. Order matches `ValidationDetails`' key order so
#: `user_guidance` reads front-to-back the same way the checklist does.
_GUIDANCE_MESSAGES: dict[str, str] = {
    "pose_correctness": (
        "This image doesn't clearly match the requested pose. Please retake it "
        "following the on-screen pose guide."
    ),
    "face_detected": (
        "No face could be detected in this image. Please retake it with your face clearly visible."
    ),
    "single_usable_face": (
        "More than one face was detected in this image. Please retake it with only "
        "yourself in frame."
    ),
    "sharpness": (
        "This image is too blurry to analyze. Please retake it in a steady, well-focused shot."
    ),
    "lighting": (
        "This image's lighting isn't sufficient. Please retake it in even, well-lit conditions."
    ),
    "obstruction": (
        "Something is obstructing your face in this image (hair, glasses, a hand, etc.). "
        "Please retake it with your face fully visible."
    ),
    "framing": (
        "Your face isn't correctly framed in this image. Please retake it centered and at "
        "the right distance."
    ),
    "pose_specific_regions_visible": (
        "A region required for this pose isn't clearly visible. Please retake it following "
        "the on-screen pose guide."
    ),
    "duplicate_photo": (
        "This photo looks like it's already been used for another pose. Please take a new, "
        "distinct photo for this pose — see the validation detail for which pose it matches."
    ),
    "face_identity_consistent": (
        "The face in this photo doesn't appear to match your other submitted poses. Please "
        "make sure all 7 photos are of the same person from the same session."
    ),
}

#: The API-facing `validation` shape omits `rejection_reasons` — that key is
#: internal-facing (implementation codes/free text, §3.3); `user_guidance`
#: is its client-facing translation.
_VALIDATION_RESPONSE_KEYS = (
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
    "overall_usable",
)


def build_validation_response(details: ValidationDetails) -> dict[str, Any]:
    """Translate `details` into the API-facing `validation` object (§6.4/§7).

    Strips the internal-only `rejection_reasons` key; every other key
    passes through unchanged (no numeric thresholds ever appear in this
    structure to begin with — `validation_details.py`'s own contract).
    """
    return {key: details[key] for key in _VALIDATION_RESPONSE_KEYS}  # type: ignore[literal-required]


def derive_user_guidance(details: ValidationDetails) -> list[str]:
    """Build the `user_guidance` sentence array from `details`' failing checks (§7).

    Iterates the named boolean/pass-fail checks in a fixed order so the
    array is stable across calls for the same input; a check's own
    `detail` string (when present) is not surfaced verbatim — the fixed
    message table is the sole source of user-facing wording, keeping
    internal check names/detail strings out of the API response.
    """
    guidance: list[str] = []

    pose_correctness = details["pose_correctness"]
    if not pose_correctness["passed"]:
        guidance.append(_GUIDANCE_MESSAGES["pose_correctness"])

    if not details["face_detected"]:
        guidance.append(_GUIDANCE_MESSAGES["face_detected"])

    if not details["single_usable_face"]:
        guidance.append(_GUIDANCE_MESSAGES["single_usable_face"])

    for key in ("sharpness", "lighting", "framing"):
        check = details[key]  # type: ignore[literal-required]
        if not check["passed"]:
            guidance.append(_GUIDANCE_MESSAGES[key])

    for key in (
        "obstruction",
        "pose_specific_regions_visible",
        "duplicate_photo",
        "face_identity_consistent",
    ):
        check = details[key]  # type: ignore[literal-required]
        if not check["passed"]:
            guidance.append(_GUIDANCE_MESSAGES[key])

    return guidance
