"""Unit tests for the Phase 2 measurements JSONB helpers (P2-DB-005)."""

import pytest

from app.modules.analysis.phase2_measurements import (
    build_measurement,
    read_measurements,
    write_measurements,
)


def test_round_trip_single_feature_single_measurement() -> None:
    measurement = build_measurement(
        id="jaw-angle-1",
        type="jaw_angle",
        raw_value=112.5,
        normalized_value=0.62,
        unit="degrees",
        source_poses=["FRONT_FACE"],
        reliability="High",
        fusion="single-pose",
        algorithm_version="cv-v1",
    )
    stored = write_measurements({"jaw": [measurement]})
    parsed = read_measurements(stored)
    assert parsed["jaw"]["measurements"][0]["id"] == "jaw-angle-1"


def test_round_trip_multi_pose_fused_with_cross_view_agreement() -> None:
    measurement = build_measurement(
        id="nose-width-1",
        type="nose_width",
        raw_value=34.2,
        normalized_value=None,
        unit="mm",
        source_poses=["FRONT_FACE", "LEFT_45", "RIGHT_45"],
        reliability="Medium",
        fusion="multi-pose-fused",
        algorithm_version="cv-v2",
        cross_view_agreement={"evaluated": True, "disagreement_detected": False},
    )
    stored = write_measurements({"nose": [measurement]})
    parsed = read_measurements(stored)
    assert parsed["nose"]["measurements"][0]["cross_view_agreement"] == {
        "evaluated": True,
        "disagreement_detected": False,
    }


def test_invalid_reliability_rejected() -> None:
    with pytest.raises(ValueError, match="reliability"):
        build_measurement(
            id="x",
            type="x",
            raw_value=1.0,
            normalized_value=None,
            unit=None,
            source_poses=["FRONT_FACE"],
            reliability="Extreme",
            fusion="single-pose",
            algorithm_version="v1",
        )


def test_invalid_fusion_rejected() -> None:
    with pytest.raises(ValueError, match="fusion"):
        build_measurement(
            id="x",
            type="x",
            raw_value=1.0,
            normalized_value=None,
            unit=None,
            source_poses=["FRONT_FACE"],
            reliability="High",
            fusion="triangulated",
            algorithm_version="v1",
        )


def test_unknown_source_pose_rejected() -> None:
    with pytest.raises(ValueError, match="source_poses"):
        build_measurement(
            id="x",
            type="x",
            raw_value=1.0,
            normalized_value=None,
            unit=None,
            source_poses=["BACK_OF_HEAD"],
            reliability="High",
            fusion="single-pose",
            algorithm_version="v1",
        )


def test_write_rejects_unrecognized_measurement_key() -> None:
    measurement = build_measurement(
        id="x",
        type="x",
        raw_value=1.0,
        normalized_value=None,
        unit=None,
        source_poses=["FRONT_FACE"],
        reliability="High",
        fusion="single-pose",
        algorithm_version="v1",
    )
    measurement["reference_ideal_value"] = 99.0  # type: ignore[typeddict-unknown-key]
    with pytest.raises(ValueError, match="unrecognized"):
        write_measurements({"jaw": [measurement]})


def test_multiple_features_round_trip() -> None:
    jaw = build_measurement(
        id="jaw-1",
        type="jaw_angle",
        raw_value=1.0,
        normalized_value=None,
        unit=None,
        source_poses=["FRONT_FACE"],
        reliability="High",
        fusion="single-pose",
        algorithm_version="v1",
    )
    nose = build_measurement(
        id="nose-1",
        type="nose_width",
        raw_value=2.0,
        normalized_value=None,
        unit=None,
        source_poses=["FRONT_FACE"],
        reliability="High",
        fusion="single-pose",
        algorithm_version="v1",
    )
    stored = write_measurements({"jaw": [jaw], "nose": [nose]})
    parsed = read_measurements(stored)
    assert set(parsed.keys()) == {"jaw", "nose"}
