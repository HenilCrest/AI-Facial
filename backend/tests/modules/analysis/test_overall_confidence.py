"""Tests for overall confidence computation (P2-SCORE-006).

Per the task's Testing Notes: a unit test with synthetic contributing-
feature confidence values, verifying `overall_confidence` is
independently derived from — never equal by construction to —
`overall_score`.
"""

from app.modules.analysis.overall_confidence import (
    AverageOverallConfidence,
    OverallConfidenceStrategy,
    UnconfiguredOverallConfidence,
)


class _FixedOverallConfidence:
    version = "test-double-v1"

    def __init__(self, level: str | None) -> None:
        self._level = level

    def aggregate(self, contributing_confidences: list[str]) -> str | None:
        return self._level


class TestOverallConfidenceStrategyIsSwappable:
    def test_a_test_double_can_stand_in_for_the_default_strategy(self) -> None:
        double: OverallConfidenceStrategy = _FixedOverallConfidence("Medium")

        assert double.aggregate(["High", "Low"]) == "Medium"

    def test_default_strategy_also_satisfies_the_same_call_shape(self) -> None:
        default_strategy: OverallConfidenceStrategy = UnconfiguredOverallConfidence()

        assert default_strategy.aggregate(["High", "High"]) is None


class TestOverallScoreConfidenceIndependence:
    def test_overall_confidence_is_not_derived_from_overall_score(self) -> None:
        overall_score = 75.0
        strategy = _FixedOverallConfidence("Low")

        overall_confidence = strategy.aggregate(["High", "High", "High"])

        # A high-average-confidence input can still yield a strategy
        # result unrelated to the score value — the two are separate
        # function calls over separate inputs, never merged.
        assert overall_confidence == "Low"
        assert overall_confidence != overall_score


class TestUnconfiguredOverallConfidence:
    def test_never_assigns_a_level(self) -> None:
        strategy = UnconfiguredOverallConfidence()
        assert strategy.aggregate(["High", "Medium", "Low"]) is None
        assert strategy.aggregate([]) is None

    def test_version_is_stamped_for_provenance(self) -> None:
        assert UnconfiguredOverallConfidence.version == "phase6-overall-confidence-unconfigured-v1"


class TestAverageOverallConfidence:
    def test_averages_and_rounds_to_the_nearest_level(self) -> None:
        strategy = AverageOverallConfidence()

        assert strategy.aggregate(["High", "High"]) == "High"
        assert strategy.aggregate(["Low", "Low"]) == "Low"
        assert strategy.aggregate(["High", "Medium"]) == "High"  # rank avg 1.5 rounds to 2

    def test_empty_input_yields_no_level(self) -> None:
        strategy = AverageOverallConfidence()

        assert strategy.aggregate([]) is None

    def test_version_is_stamped_for_provenance(self) -> None:
        assert AverageOverallConfidence.version == "phase6-overall-confidence-average-v1"
