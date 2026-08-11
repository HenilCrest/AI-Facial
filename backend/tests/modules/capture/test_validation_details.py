"""Unit tests for the validation_details read/write contract (P2-DB-003)."""

import pytest

from app.modules.capture.validation_details import (
    ValidationDetails,
    build_validation_details,
    read_validation_details,
    write_validation_details,
)


def _sample_passing() -> ValidationDetails:
    return build_validation_details(
        pose_correctness={"passed": True, "detected_pose": "FRONT_FACE"},
        face_detected=True,
        single_usable_face=True,
        sharpness={"passed": True},
        lighting={"passed": True},
        obstruction={"passed": True},
        framing={"passed": True},
        pose_specific_regions_visible={"passed": True},
        duplicate_photo={"passed": True},
        face_identity_consistent={"passed": True},
        content_hash="a" * 64,
        identity_signature=[0.1, 0.2, 0.3],
        overall_usable=True,
        rejection_reasons=[],
    )


def _sample_rejected() -> ValidationDetails:
    return build_validation_details(
        pose_correctness={"passed": False, "detected_pose": None},
        face_detected=True,
        single_usable_face=True,
        sharpness={"passed": False},
        lighting={"passed": True},
        obstruction={"passed": False, "detail": "hand covering chin"},
        framing={"passed": True},
        pose_specific_regions_visible={"passed": False, "detail": "left ear not visible"},
        duplicate_photo={"passed": False, "detail": "matches SMILE"},
        face_identity_consistent={"passed": True},
        content_hash="b" * 64,
        identity_signature=None,
        overall_usable=False,
        rejection_reasons=["blurry", "obstruction", "duplicate_photo"],
    )


def test_round_trip_passing_sample() -> None:
    built = _sample_passing()
    stored = write_validation_details(built)
    parsed = read_validation_details(stored)
    assert parsed == built


def test_round_trip_rejected_sample() -> None:
    built = _sample_rejected()
    stored = write_validation_details(built)
    parsed = read_validation_details(stored)
    assert parsed == built


def test_write_rejects_missing_key() -> None:
    payload = dict(_sample_passing())
    del payload["overall_usable"]
    with pytest.raises(ValueError, match="missing required keys"):
        write_validation_details(payload)  # type: ignore[arg-type]


def test_write_rejects_unexpected_key() -> None:
    payload = dict(_sample_passing())
    payload["blur_threshold"] = 0.42  # smuggled-in threshold value, per §3.3
    with pytest.raises(ValueError, match="unrecognized keys"):
        write_validation_details(payload)  # type: ignore[arg-type]


def test_read_rejects_missing_key() -> None:
    payload = dict(_sample_passing())
    del payload["face_detected"]
    with pytest.raises(ValueError, match="missing required keys"):
        read_validation_details(payload)


def test_no_numeric_threshold_ever_serialized() -> None:
    """Code-review-style guard: every stored value is a bool, str, dict, or list —
    never a bare number, which is exactly the shape a threshold constant would take.
    """
    stored = write_validation_details(_sample_rejected())
    for key, value in stored.items():
        assert not isinstance(value, int | float) or isinstance(
            value, bool
        ), f"{key} stored a bare numeric value: {value!r}"
