"""Tests for the configurable scoring engine (`scoring_config.py`/
`configurable_scoring.py`) — explicit product direction, 2026-08-10.
"""

import pytest

from app.modules.analysis.configurable_scoring import (
    ConfigurableOverallAggregation,
    ConfigurableScoringFormula,
)
from app.modules.analysis.feature_scoring import (
    ScoringFormulaUnavailableError,
    SymmetryOnlyScoringFormula,
)
from app.modules.analysis.scoring_config import (
    BilateralMetricConfig,
    DirectMetricConfig,
    FeatureScoringConfig,
    ScoringConfig,
)


def _entry(
    measurement_type: str, pose: str, raw_value: float, *, disagreement: bool = False
) -> dict:
    return {
        "type": measurement_type,
        "raw_value": raw_value,
        "source_poses": [pose],
        "cross_view_agreement": {"evaluated": True, "disagreement_detected": disagreement},
    }


class TestBilateralMetricMath:
    def test_identical_readings_score_100(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [
            _entry("jaw_width_ratio", "LEFT_45", 0.70),
            _entry("jaw_width_ratio", "RIGHT_45", 0.70),
        ]

        score = formula.compute("jaw", {}, entries)

        # jaw also has jaw_angle_symmetry, absent here — only jaw_width_symmetry
        # is computable, so it alone determines the (weighted-average-of-one) score.
        assert score == 100.0

    def test_readings_half_apart_score_50(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [
            _entry("brow_to_eye_gap_ratio", "LEFT_45", 0.5),
            _entry("brow_to_eye_gap_ratio", "RIGHT_45", 1.0),
        ]

        score = formula.compute("brows", {}, entries)

        assert score == 50.0

    def test_score_is_clamped_to_0_100(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [
            _entry("eye_width_ratio", "LEFT_45", -5.0),
            _entry("eye_width_ratio", "RIGHT_45", 5.0),
        ]

        score = formula.compute("eyes", {}, entries)

        assert 0.0 <= score <= 100.0


class TestMinimumEvidenceGating:
    def test_missing_one_paired_reading_raises(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [_entry("eye_width_ratio", "LEFT_45", 0.5)]  # RIGHT_45 missing

        with pytest.raises(ScoringFormulaUnavailableError):
            formula.compute("eyes", {}, entries)

    def test_flagged_disagreement_excludes_the_metric(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [
            _entry("chin_projection_ratio", "LEFT_PROFILE", 0.02, disagreement=True),
            _entry("chin_projection_ratio", "RIGHT_PROFILE", 0.22),
        ]

        with pytest.raises(ScoringFormulaUnavailableError):
            formula.compute("chin", {}, entries)

    def test_no_entries_at_all_raises(self) -> None:
        formula = ConfigurableScoringFormula()

        with pytest.raises(ScoringFormulaUnavailableError):
            formula.compute("nose", {}, [])

    def test_feature_with_no_configured_metrics_always_raises(self) -> None:
        """`lips`/`hair`/`neck`/`ears` — no natural pair or no CV
        measurement at all, per `scoring_config.py`'s documented exclusions.
        `skin` is deliberately not in this list — see `TestSkinScoring`."""
        formula = ConfigurableScoringFormula()
        entries = [
            _entry("mouth_width_ratio", "FRONT_FACE", 0.37),
            _entry("mouth_width_ratio", "SMILE", 0.44),
        ]

        with pytest.raises(ScoringFormulaUnavailableError):
            formula.compute("lips", {}, entries)


class TestSkinScoring:
    """`skin` (explicit product direction, 2026-08-10 session) — a
    `DirectMetricConfig` over `skin_symmetry_score`, the same shape as
    `cheeks`' `symmetry_score`, just a pixel-based signal instead of a
    landmark-geometry one."""

    def test_perfectly_symmetric_reading_scores_100(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [_entry("skin_symmetry_score", "FRONT_FACE", 1.0)]

        score = formula.compute("skin", {}, entries)

        assert score == 100.0

    def test_scales_linearly_with_the_bounded_raw_value(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [_entry("skin_symmetry_score", "FRONT_FACE", 0.75)]

        score = formula.compute("skin", {}, entries)

        assert score == 75.0

    def test_missing_the_measurement_raises(self) -> None:
        formula = ConfigurableScoringFormula()

        with pytest.raises(ScoringFormulaUnavailableError):
            formula.compute("skin", {}, [])

    def test_disagreement_flag_excludes_it(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [_entry("skin_symmetry_score", "FRONT_FACE", 0.9, disagreement=True)]

        with pytest.raises(ScoringFormulaUnavailableError):
            formula.compute("skin", {}, entries)


class TestMultiMetricFeatureAveraging:
    def test_averages_both_available_metrics(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [
            _entry("nose_width_ratio", "LEFT_45", 0.28),
            _entry("nose_width_ratio", "RIGHT_45", 0.28),  # symmetric -> 100
            _entry("nose_projection_ratio", "LEFT_PROFILE", 0.20),
            _entry("nose_projection_ratio", "RIGHT_PROFILE", 0.10),  # -> 50
        ]

        score = formula.compute("nose", {}, entries)

        assert score == 75.0  # equal-weighted mean of 100 and 50

    def test_uses_only_the_available_metric_when_the_other_is_missing(self) -> None:
        formula = ConfigurableScoringFormula()
        entries = [
            _entry("jaw_width_ratio", "LEFT_45", 0.70),
            _entry("jaw_width_ratio", "RIGHT_45", 0.70),
            # jaw_angle_degrees pair entirely absent.
        ]

        score = formula.compute("jaw", {}, entries)

        assert score == 100.0


class TestCheeksRegressionParity:
    """Cheeks must keep scoring exactly as `SymmetryOnlyScoringFormula` already
    does today — this is a deliberate backward-compatibility commitment,
    not incidental."""

    def test_matches_symmetry_only_formula_bit_for_bit(self) -> None:
        configurable = ConfigurableScoringFormula()
        legacy = SymmetryOnlyScoringFormula()
        entries = [
            _entry("face_width_to_height_ratio", "FRONT_FACE", 1.2164),
            _entry("symmetry_score", "FRONT_FACE", 0.9909),
            _entry("symmetry_score", "LEFT_45", 0.8351),
            _entry("symmetry_score", "RIGHT_45", 0.8607),
        ]

        configurable_score = configurable.compute("cheeks", {}, entries)
        legacy_score = legacy.compute("cheeks", {"symmetry_score": 0.8607})

        assert configurable_score == legacy_score == 86.1


class TestConfigurableScoringFormulaVersion:
    def test_version_reflects_the_active_config(self) -> None:
        formula = ConfigurableScoringFormula()

        assert formula.version == "phase6-scoring-configurable-v1"


class TestConfigurableOverallAggregation:
    def test_equal_weighted_average_by_default(self) -> None:
        strategy = ConfigurableOverallAggregation()

        result = strategy.aggregate({"cheeks": 80.0, "jaw": 60.0})

        assert result["overall_score"] == 70.0
        assert result["contributing_features"] == ["cheeks", "jaw"]

    def test_empty_input_yields_no_overall_score(self) -> None:
        strategy = ConfigurableOverallAggregation()

        result = strategy.aggregate({})

        assert result == {"overall_score": None, "contributing_features": []}

    def test_a_feature_absent_from_the_config_is_excluded(self) -> None:
        config = ScoringConfig(
            version="test-v1",
            features={"cheeks": FeatureScoringConfig(metrics=(), weight=1.0)},
        )
        strategy = ConfigurableOverallAggregation(config)

        result = strategy.aggregate({"cheeks": 80.0, "not_in_config": 40.0})

        assert result["overall_score"] == 80.0
        assert result["contributing_features"] == ["cheeks"]

    def test_custom_weights_are_respected(self) -> None:
        config = ScoringConfig(
            version="test-v1",
            features={
                "cheeks": FeatureScoringConfig(metrics=(), weight=3.0),
                "jaw": FeatureScoringConfig(metrics=(), weight=1.0),
            },
        )
        strategy = ConfigurableOverallAggregation(config)

        result = strategy.aggregate({"cheeks": 100.0, "jaw": 0.0})

        # (100*3 + 0*1) / 4 = 75
        assert result["overall_score"] == 75.0

    def test_version_reflects_the_active_config(self) -> None:
        strategy = ConfigurableOverallAggregation()

        assert strategy.version == "phase6-overall-aggregation-configurable-v1"


class TestDirectMetricConfig:
    def test_bounds_raw_value_to_0_1_before_scaling(self) -> None:
        formula = ConfigurableScoringFormula()
        config = ScoringConfig(
            version="test-v1",
            features={
                "cheeks": FeatureScoringConfig(
                    metrics=(
                        DirectMetricConfig(
                            name="cheek_symmetry",
                            measurement_type="symmetry_score",
                            pose="RIGHT_45",
                        ),
                    )
                )
            },
        )
        formula = ConfigurableScoringFormula(config)
        entries = [_entry("symmetry_score", "RIGHT_45", 1.5)]  # out-of-range raw value

        score = formula.compute("cheeks", {}, entries)

        assert score == 100.0

    def test_disagreement_flag_excludes_a_direct_metric_too(self) -> None:
        config = ScoringConfig(
            version="test-v1",
            features={
                "cheeks": FeatureScoringConfig(
                    metrics=(
                        DirectMetricConfig(
                            name="cheek_symmetry",
                            measurement_type="symmetry_score",
                            pose="RIGHT_45",
                        ),
                    )
                )
            },
        )
        formula = ConfigurableScoringFormula(config)
        entries = [_entry("symmetry_score", "RIGHT_45", 0.9, disagreement=True)]

        with pytest.raises(ScoringFormulaUnavailableError):
            formula.compute("cheeks", {}, entries)


class TestBilateralMetricConfigWeights:
    def test_metric_weight_influences_the_feature_average(self) -> None:
        config = ScoringConfig(
            version="test-v1",
            features={
                "nose": FeatureScoringConfig(
                    metrics=(
                        BilateralMetricConfig(
                            name="a",
                            measurement_type="nose_width_ratio",
                            pose_a="LEFT_45",
                            pose_b="RIGHT_45",
                            weight=3.0,
                        ),
                        BilateralMetricConfig(
                            name="b",
                            measurement_type="nose_projection_ratio",
                            pose_a="LEFT_PROFILE",
                            pose_b="RIGHT_PROFILE",
                            weight=1.0,
                        ),
                    )
                )
            },
        )
        formula = ConfigurableScoringFormula(config)
        entries = [
            _entry("nose_width_ratio", "LEFT_45", 1.0),
            _entry("nose_width_ratio", "RIGHT_45", 1.0),  # -> 100
            _entry("nose_projection_ratio", "LEFT_PROFILE", 0.0),
            _entry("nose_projection_ratio", "RIGHT_PROFILE", 1.0),  # -> 0
        ]

        score = formula.compute("nose", {}, entries)

        # (100*3 + 0*1) / 4 = 75
        assert score == 75.0
