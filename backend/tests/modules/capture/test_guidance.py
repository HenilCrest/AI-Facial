"""Tests for `validation_details` -> API `validation`/`user_guidance` translation (P2-API-005)."""

from app.modules.capture.guidance import build_validation_response, derive_user_guidance
from app.modules.capture.validation_details import build_validation_details


def _all_pass_details():
    return build_validation_details(
        pose_correctness={"passed": True, "detected_pose": "LEFT_PROFILE"},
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
        identity_signature=[0.1, 0.2],
        overall_usable=True,
        rejection_reasons=[],
    )


class TestBuildValidationResponse:
    def test_strips_internal_only_rejection_reasons_key(self) -> None:
        details = _all_pass_details()

        response = build_validation_response(details)

        assert "rejection_reasons" not in response
        assert response["overall_usable"] is True
        assert response["pose_correctness"] == {"passed": True, "detected_pose": "LEFT_PROFILE"}

    def test_passes_through_every_other_key_unchanged(self) -> None:
        details = _all_pass_details()

        response = build_validation_response(details)

        for key in (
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
        ):
            assert key in response


class TestDeriveUserGuidance:
    def test_no_guidance_when_everything_passes(self) -> None:
        details = _all_pass_details()

        assert derive_user_guidance(details) == []

    def test_pose_correctness_failure_produces_guidance(self) -> None:
        details = _all_pass_details()
        details["pose_correctness"] = {"passed": False, "detected_pose": "LEFT_45"}

        guidance = derive_user_guidance(details)

        assert len(guidance) == 1
        assert "pose" in guidance[0].lower()

    def test_face_not_detected_produces_guidance(self) -> None:
        details = _all_pass_details()
        details["face_detected"] = False

        guidance = derive_user_guidance(details)

        assert len(guidance) == 1
        assert "face" in guidance[0].lower()

    def test_multiple_failures_produce_multiple_sentences(self) -> None:
        details = _all_pass_details()
        details["sharpness"] = {"passed": False}
        details["lighting"] = {"passed": False}

        guidance = derive_user_guidance(details)

        assert len(guidance) == 2

    def test_no_internal_thresholds_or_detail_leak_into_guidance(self) -> None:
        details = _all_pass_details()
        details["sharpness"] = {"passed": False, "detail": "blur_score=0.42 threshold=0.6"}

        guidance = derive_user_guidance(details)

        joined = " ".join(guidance)
        assert "blur_score" not in joined
        assert "threshold" not in joined
