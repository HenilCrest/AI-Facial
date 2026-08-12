"""Tests for Phase 9 derived-evidence generation (P2-DERIV-001/002).

Uses the same procedurally-drawn synthetic face fixture as the rest of the
CV test suite (`conftest.py`).
"""

import io

from PIL import Image

from app.core.report_features import REPORT_FEATURES
from app.modules.analysis.cv.derived_evidence import (
    ANNOTATION_ACCENT_COLOR,
    generate_derived_evidence,
)
from tests.modules.analysis.cv.conftest import make_blank_image_bytes, make_synthetic_face_bytes


def _front_and_profile_bytes() -> dict[str, bytes]:
    """Every pose a feature might route to as its *primary* pose
    (`pose_routing.POSE_FEATURE_ROUTING`'s first entry per feature) is
    either `FRONT_FACE` or `LEFT_PROFILE` — this fixture covers both.
    """
    return {
        "FRONT_FACE": make_synthetic_face_bytes(),
        "LEFT_PROFILE": make_synthetic_face_bytes(),
    }


class TestGenerateDerivedEvidence:
    def test_all_eleven_features_are_always_present(self) -> None:
        results = generate_derived_evidence(_front_and_profile_bytes())

        assert set(results) == set(REPORT_FEATURES)

    def test_features_with_an_available_primary_pose_produce_a_crop_and_annotation(self) -> None:
        results = generate_derived_evidence(_front_and_profile_bytes())

        for feature, result in results.items():
            assert result.crop is not None, f"{feature} crop should have been generated"
            assert result.annotation is not None, f"{feature} annotation should have been generated"

    def test_crop_bytes_decode_as_a_valid_png(self) -> None:
        results = generate_derived_evidence(_front_and_profile_bytes())

        image = Image.open(io.BytesIO(results["eyes"].crop))
        assert image.format == "PNG"
        assert image.size[0] > 0 and image.size[1] > 0

    def test_annotation_bytes_decode_as_a_valid_png_and_differ_from_the_plain_crop(self) -> None:
        results = generate_derived_evidence(_front_and_profile_bytes())

        annotation_image = Image.open(io.BytesIO(results["eyes"].annotation))
        assert annotation_image.format == "PNG"
        # The annotation draws the accent color over the crop, so the raw
        # bytes must differ from the plain crop of the same region.
        assert results["eyes"].annotation != results["eyes"].crop

    def test_annotation_contains_the_single_report_wide_accent_color(self) -> None:
        results = generate_derived_evidence(_front_and_profile_bytes())

        annotation_image = Image.open(io.BytesIO(results["eyes"].annotation)).convert("RGB")
        pixels = set(annotation_image.getdata())
        assert ANNOTATION_ACCENT_COLOR in pixels

    def test_missing_primary_pose_yields_none_for_its_features_without_raising(self) -> None:
        # Only FRONT_FACE available — every feature whose primary pose is
        # FRONT_FACE still succeeds; `ears` (primary pose LEFT_PROFILE) does not.
        results = generate_derived_evidence({"FRONT_FACE": make_synthetic_face_bytes()})

        assert results["eyes"].crop is not None
        assert results["ears"].crop is None
        assert results["ears"].annotation is None

    def test_no_face_detected_yields_none_without_raising(self) -> None:
        results = generate_derived_evidence({"FRONT_FACE": make_blank_image_bytes()})

        for result in results.values():
            assert result.crop is None
            assert result.annotation is None

    def test_empty_pose_bytes_yields_all_none_without_raising(self) -> None:
        results = generate_derived_evidence({})

        assert set(results) == set(REPORT_FEATURES)
        assert all(result.crop is None and result.annotation is None for result in results.values())

    def test_landmark_detection_runs_once_per_distinct_source_pose(self, monkeypatch) -> None:
        import app.modules.analysis.cv.derived_evidence as module

        calls: list[str] = []
        original = module.detect_landmarks

        def _counting_detect(image_bytes: bytes):
            calls.append(image_bytes[:8].hex())
            return original(image_bytes)

        monkeypatch.setattr(module, "detect_landmarks", _counting_detect)

        generate_derived_evidence(_front_and_profile_bytes())

        # Every feature whose primary pose is FRONT_FACE (all except `ears`)
        # shares one detection call; `ears` (LEFT_PROFILE) shares another —
        # two distinct source images, so at most two detection calls total.
        assert len(calls) <= 2
