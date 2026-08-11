"""Tests for measurement reliability assessment (P2-CV-003).

Per the task's Testing Notes: "verify reliability degrades appropriately
for a deliberately poor-quality sample image." `assess_reliability` takes
`validation_details` directly (not an image), so "poor-quality" here means
a `validation_details` payload whose quality gates read `False` — the
same shape Phase 4's `pose_images.validation_details` produces.
"""

import pytest

from app.modules.analysis.reliability import RELIABILITY_LEVELS, assess_reliability


class TestBaseReliabilityByPoseType:
    def test_frontal_pose_with_no_validation_details_is_high(self) -> None:
        assert assess_reliability("FRONT_FACE", None) == "High"

    @pytest.mark.parametrize(
        "pose_type",
        ["LEFT_PROFILE", "RIGHT_PROFILE", "LEFT_45", "RIGHT_45", "SMILE", "TOP_OF_HEAD"],
    )
    def test_non_frontal_pose_with_no_validation_details_is_medium(self, pose_type: str) -> None:
        assert assess_reliability(pose_type, None) == "Medium"

    def test_non_frontal_pose_never_reports_high_regardless_of_quality(self) -> None:
        good_details = {
            "sharpness": {"passed": True},
            "lighting": {"passed": True},
            "overall_usable": True,
        }
        assert assess_reliability("LEFT_PROFILE", good_details) == "Medium"


class TestQualityDowngrade:
    def test_frontal_pose_degrades_from_high_to_medium_on_poor_quality(self) -> None:
        poor_details = {
            "sharpness": {"passed": False},
            "lighting": {"passed": True},
            "overall_usable": True,
        }
        assert assess_reliability("FRONT_FACE", poor_details) == "Medium"

    def test_non_frontal_pose_degrades_from_medium_to_low_on_poor_quality(self) -> None:
        poor_details = {
            "sharpness": {"passed": True},
            "lighting": {"passed": False},
            "overall_usable": True,
        }
        assert assess_reliability("LEFT_45", poor_details) == "Low"

    def test_overall_usable_false_alone_triggers_downgrade(self) -> None:
        poor_details = {
            "sharpness": {"passed": True},
            "lighting": {"passed": True},
            "overall_usable": False,
        }
        assert assess_reliability("FRONT_FACE", poor_details) == "Medium"

    def test_downgrade_never_exceeds_the_lowest_level(self) -> None:
        poor_details = {
            "sharpness": {"passed": False},
            "lighting": {"passed": False},
            "overall_usable": False,
        }
        result = assess_reliability("LEFT_PROFILE", poor_details)
        assert result == "Low"
        assert result in RELIABILITY_LEVELS

    def test_missing_quality_keys_default_to_passed(self) -> None:
        assert assess_reliability("FRONT_FACE", {}) == "High"
