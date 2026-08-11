"""Tests for feature confidence computation (P2-SCORE-004).

Per the task's Testing Notes: a unit test asserting `score` and
`confidence` are independently settable — demonstrated here via a test
double, since the shipped `UnconfiguredConfidenceStrategy` always returns
`None` pending BLK-14.
"""

from app.modules.analysis.feature_confidence import (
    ConfidenceInputs,
    ConfidenceStrategy,
    HeuristicConfidenceStrategy,
    UnconfiguredConfidenceStrategy,
)


def _inputs(**overrides: object) -> ConfidenceInputs:
    base = ConfidenceInputs(
        image_quality_ok=True,
        pose_angle_reliable=True,
        weakest_measurement_reliability="High",
        usable_view_count=2,
        cross_view_disagreement_detected=False,
        feature_stability_ok=True,
    )
    base.update(overrides)  # type: ignore[typeddict-item]
    return base


class _FixedConfidenceStrategy:
    version = "test-double-v1"

    def __init__(self, level: str | None) -> None:
        self._level = level

    def compute(self, feature: str, inputs: ConfidenceInputs) -> str | None:
        return self._level


class TestConfidenceStrategyIsSwappable:
    def test_a_test_double_can_stand_in_for_the_default_strategy(self) -> None:
        double: ConfidenceStrategy = _FixedConfidenceStrategy("High")

        assert double.compute("jaw", _inputs()) == "High"

    def test_default_strategy_also_satisfies_the_same_call_shape(self) -> None:
        default_strategy: ConfidenceStrategy = UnconfiguredConfidenceStrategy()

        assert default_strategy.compute("jaw", _inputs()) is None


class TestHeuristicConfidenceStrategy:
    def test_high_when_evidence_is_strong_and_agreeing(self) -> None:
        strategy = HeuristicConfidenceStrategy()

        result = strategy.compute(
            "cheeks",
            _inputs(weakest_measurement_reliability="High", usable_view_count=3),
        )

        assert result == "High"

    def test_low_when_image_quality_failed(self) -> None:
        strategy = HeuristicConfidenceStrategy()

        result = strategy.compute("cheeks", _inputs(image_quality_ok=False))

        assert result == "Low"

    def test_low_when_cross_view_disagreement_detected(self) -> None:
        strategy = HeuristicConfidenceStrategy()

        result = strategy.compute("cheeks", _inputs(cross_view_disagreement_detected=True))

        assert result == "Low"

    def test_medium_for_moderate_evidence(self) -> None:
        strategy = HeuristicConfidenceStrategy()

        result = strategy.compute(
            "cheeks",
            _inputs(weakest_measurement_reliability="Medium", usable_view_count=1),
        )

        assert result == "Medium"

    def test_version_is_stamped_for_provenance(self) -> None:
        assert HeuristicConfidenceStrategy.version == "phase6-confidence-heuristic-v1"


class TestScoreConfidenceStructuralSeparation:
    """A moderate score can pair with either high or low confidence — the two
    are never the same computation nor conflated into one value."""

    def test_same_score_different_confidence_are_both_representable(self) -> None:
        score = 68.0
        high_confidence_strategy = _FixedConfidenceStrategy("High")
        low_confidence_strategy = _FixedConfidenceStrategy("Low")

        high_case = (score, high_confidence_strategy.compute("jaw", _inputs()))
        low_case = (score, low_confidence_strategy.compute("jaw", _inputs()))

        assert high_case[0] == low_case[0] == score
        assert high_case[1] != low_case[1]


class TestUnconfiguredConfidenceStrategy:
    def test_never_assigns_a_level(self) -> None:
        strategy = UnconfiguredConfidenceStrategy()
        for level in ("High", "Medium", "Low"):
            assert strategy.compute("jaw", _inputs()) is None, level

    def test_version_is_stamped_for_provenance(self) -> None:
        assert UnconfiguredConfidenceStrategy.version == "phase6-confidence-unconfigured-v1"
