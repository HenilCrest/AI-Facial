"""Tests for overall score aggregation (P2-SCORE-005).

Per the task's Testing Notes: a reproducibility test at the overall-score
level, plus coverage that the default strategy never invents a weighting
scheme or a default "all features" assumption (BLK-12).
"""

from app.modules.analysis.overall_score import (
    EqualWeightOverallAggregation,
    OverallAggregationResult,
    OverallAggregationStrategy,
    UnconfiguredOverallAggregation,
)


class _RecordingAggregationStrategy:
    """A test double proving `OverallAggregationStrategy` is a swappable interface."""

    version = "test-double-v1"

    def __init__(self) -> None:
        self.calls: list[dict[str, float]] = []

    def aggregate(self, numerically_scorable_features: dict[str, float]) -> OverallAggregationResult:
        self.calls.append(dict(numerically_scorable_features))
        return OverallAggregationResult(
            overall_score=sum(numerically_scorable_features.values())
            / len(numerically_scorable_features),
            contributing_features=sorted(numerically_scorable_features),
        )


class TestOverallAggregationStrategyIsSwappable:
    def test_a_test_double_can_stand_in_for_the_default_strategy(self) -> None:
        double: OverallAggregationStrategy = _RecordingAggregationStrategy()

        result = double.aggregate({"jaw": 80.0, "nose": 70.0})

        assert result["overall_score"] == 75.0
        assert result["contributing_features"] == ["jaw", "nose"]
        assert double.calls == [{"jaw": 80.0, "nose": 70.0}]

    def test_default_strategy_also_satisfies_the_same_call_shape(self) -> None:
        default_strategy: OverallAggregationStrategy = UnconfiguredOverallAggregation()

        result = default_strategy.aggregate({"jaw": 80.0})

        assert result["overall_score"] is None


class TestUnconfiguredOverallAggregation:
    def test_never_combines_scores_even_when_given_candidates(self) -> None:
        strategy = UnconfiguredOverallAggregation()

        result = strategy.aggregate({"jaw": 80.0, "nose": 70.0, "eyes": 90.0})

        assert result["overall_score"] is None

    def test_never_defaults_to_including_every_candidate(self) -> None:
        strategy = UnconfiguredOverallAggregation()

        result = strategy.aggregate({"jaw": 80.0, "nose": 70.0, "eyes": 90.0})

        assert result["contributing_features"] == []

    def test_reproducible_for_identical_input(self) -> None:
        strategy = UnconfiguredOverallAggregation()
        candidates = {"jaw": 80.0, "nose": 70.0}

        first = strategy.aggregate(candidates)
        second = strategy.aggregate(dict(candidates))

        assert first == second

    def test_empty_candidate_set_is_handled(self) -> None:
        strategy = UnconfiguredOverallAggregation()

        result = strategy.aggregate({})

        assert result == {"overall_score": None, "contributing_features": []}

    def test_version_is_stamped_for_provenance(self) -> None:
        assert (
            UnconfiguredOverallAggregation.version == "phase6-overall-aggregation-unconfigured-v1"
        )


class TestEqualWeightOverallAggregation:
    def test_averages_every_candidate_equally(self) -> None:
        strategy = EqualWeightOverallAggregation()

        result = strategy.aggregate({"cheeks": 80.0, "jaw": 60.0})

        assert result["overall_score"] == 70.0
        assert result["contributing_features"] == ["cheeks", "jaw"]

    def test_single_candidate_is_the_overall_score(self) -> None:
        strategy = EqualWeightOverallAggregation()

        result = strategy.aggregate({"cheeks": 87.0})

        assert result["overall_score"] == 87.0
        assert result["contributing_features"] == ["cheeks"]

    def test_empty_candidate_set_yields_no_overall_score(self) -> None:
        strategy = EqualWeightOverallAggregation()

        result = strategy.aggregate({})

        assert result == {"overall_score": None, "contributing_features": []}

    def test_version_is_stamped_for_provenance(self) -> None:
        assert EqualWeightOverallAggregation.version == "phase6-overall-aggregation-equal-weight-v1"
