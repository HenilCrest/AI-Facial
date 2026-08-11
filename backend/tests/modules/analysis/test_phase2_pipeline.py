"""Integration tests for the Phase 5 CV orchestrator (P2-CV-006).

Per the task's Testing Notes: "integration test running the full CV
pipeline end-to-end against a seeded frozen capture set." Here that's a
seeded `pose_bytes` dict (the pipeline's own input boundary — loading the
bytes from R2 is P2-CV-001, covered at the service layer in
`test_analysis_service_phase2.py`).
"""

from app.core.report_features import REPORT_FEATURES
from app.db.models.pose_image import POSE_TYPES
from app.modules.analysis.fusion import FusionResult, PassthroughFusionStrategy
from app.modules.analysis.phase2_pipeline import (
    CV_MEASUREMENT_VERSION,
    FEATURE_SIGNAL_SOURCES,
    run_phase2_cv_pipeline,
)
from tests.modules.analysis.cv.conftest import make_blank_image_bytes, make_synthetic_face_bytes


def _all_seven_pose_bytes() -> dict[str, bytes]:
    image = make_synthetic_face_bytes()
    return {pose_type: image for pose_type in POSE_TYPES}


class TestRunPhase2CvPipeline:
    def test_assembles_evidence_for_all_eleven_features(self) -> None:
        result = run_phase2_cv_pipeline(_all_seven_pose_bytes())

        assert set(result.measurements) == set(REPORT_FEATURES)
        for feature in REPORT_FEATURES:
            assert "measurements" in result.measurements[feature]

    def test_features_with_signal_sources_get_populated_measurements(self) -> None:
        result = run_phase2_cv_pipeline(_all_seven_pose_bytes())

        for feature in FEATURE_SIGNAL_SOURCES:
            assert len(result.measurements[feature]["measurements"]) > 0

    def test_features_without_signal_sources_stay_present_but_empty(self) -> None:
        result = run_phase2_cv_pipeline(_all_seven_pose_bytes())

        features_without_sources = set(REPORT_FEATURES) - set(FEATURE_SIGNAL_SOURCES)
        assert features_without_sources  # sanity: hair/skin/ears/neck per module docstring
        for feature in features_without_sources:
            assert result.measurements[feature]["measurements"] == []

    def test_records_measurement_and_fusion_versions(self) -> None:
        result = run_phase2_cv_pipeline(_all_seven_pose_bytes())

        assert result.measurement_version == CV_MEASUREMENT_VERSION
        assert result.fusion_version == PassthroughFusionStrategy.version

    def test_no_per_pose_errors_when_every_pose_extracts_cleanly(self) -> None:
        result = run_phase2_cv_pipeline(_all_seven_pose_bytes())
        assert result.per_pose_errors == {}

    def test_missing_pose_reduces_evidence_without_crashing(self) -> None:
        pose_bytes = _all_seven_pose_bytes()
        del pose_bytes["LEFT_45"]
        del pose_bytes["RIGHT_45"]

        result = run_phase2_cv_pipeline(pose_bytes)

        # brows only draws from FRONT_FACE/LEFT_45/RIGHT_45 — losing both
        # 45s should still leave the FRONT_FACE-derived entry.
        brow_sources = {m["source_poses"][0] for m in result.measurements["brows"]["measurements"]}
        assert brow_sources == {"FRONT_FACE"}

    def test_extraction_failure_is_captured_not_raised(self) -> None:
        pose_bytes = _all_seven_pose_bytes()
        pose_bytes["FRONT_FACE"] = make_blank_image_bytes()

        result = run_phase2_cv_pipeline(pose_bytes)

        assert "FRONT_FACE" in result.per_pose_errors
        # Every other pose's evidence is unaffected by one pose's failure.
        assert result.measurements["nose"]["measurements"]

    def test_multi_pose_measurements_are_never_marked_fused(self) -> None:
        result = run_phase2_cv_pipeline(_all_seven_pose_bytes())

        nose_entries = result.measurements["nose"]["measurements"]
        assert len(nose_entries) > 1
        assert all(entry["fusion"] == "single-pose" for entry in nose_entries)

    def test_cross_view_agreement_evaluated_for_multi_source_signals(self) -> None:
        result = run_phase2_cv_pipeline(_all_seven_pose_bytes())

        nose_width_entries = [
            m
            for m in result.measurements["nose"]["measurements"]
            if m["type"] == "nose_width_ratio"
        ]
        assert len(nose_width_entries) > 1
        assert all(entry["cross_view_agreement"] is not None for entry in nose_width_entries)
        assert all(
            entry["cross_view_agreement"]["evaluated"] is True for entry in nose_width_entries
        )

    def test_fusion_strategy_is_injectable(self) -> None:
        class _AlwaysDisagreeStrategy:
            version = "test-double-v1"

            def evaluate(
                self, feature: str, measurement_type: str, values_by_pose: dict[str, float]
            ) -> FusionResult:
                return FusionResult(
                    fused=False,
                    cross_view_agreement={"evaluated": True, "disagreement_detected": True},
                )

        result = run_phase2_cv_pipeline(
            _all_seven_pose_bytes(), fusion_strategy=_AlwaysDisagreeStrategy()
        )

        nose_width_entries = [
            m
            for m in result.measurements["nose"]["measurements"]
            if m["type"] == "nose_width_ratio"
        ]
        assert all(
            entry["cross_view_agreement"]["disagreement_detected"] is True
            for entry in nose_width_entries
        )
        assert result.fusion_version == "test-double-v1"  # reflects whichever strategy ran

    def test_reliability_reflects_validation_details_per_pose(self) -> None:
        pose_bytes = _all_seven_pose_bytes()
        poor_quality = {"sharpness": {"passed": False}, "overall_usable": True}

        result = run_phase2_cv_pipeline(
            pose_bytes, pose_validation_details={"FRONT_FACE": poor_quality}
        )

        nose_entries = result.measurements["nose"]["measurements"]
        front_entries = [e for e in nose_entries if e["source_poses"] == ["FRONT_FACE"]]
        assert all(e["reliability"] == "Medium" for e in front_entries)

    def test_empty_pose_bytes_still_returns_all_eleven_features_empty(self) -> None:
        result = run_phase2_cv_pipeline({})

        assert set(result.measurements) == set(REPORT_FEATURES)
        for feature in REPORT_FEATURES:
            assert result.measurements[feature]["measurements"] == []
