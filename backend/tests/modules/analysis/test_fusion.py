"""Tests for the multi-view fusion boundary (P2-CV-005).

Per the task's Testing Notes: "verify the interface can be swapped in a
test double without touching calling code." Also covers
`PassthroughFusionStrategy`'s own behavior — it never blends values
(`fused` always `False`, BLK-16 is unresolved) and only evaluates
cross-view agreement using the tunable, unconfirmed threshold (BLK-15).
"""

from app.modules.analysis.fusion import FusionResult, FusionStrategy, PassthroughFusionStrategy


class _RecordingFusionStrategy:
    """A test double proving `FusionStrategy` is a swappable interface."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, float]]] = []

    def evaluate(
        self, feature: str, measurement_type: str, values_by_pose: dict[str, float]
    ) -> FusionResult:
        self.calls.append((feature, measurement_type, dict(values_by_pose)))
        return FusionResult(
            fused=True,
            cross_view_agreement={"evaluated": True, "disagreement_detected": False},
        )


def _call_through_interface(strategy: FusionStrategy) -> FusionResult:
    """Stand-in for how `phase2_pipeline.py` calls whatever strategy it's given."""
    return strategy.evaluate("nose", "nose_width_ratio", {"LEFT_45": 0.3, "RIGHT_45": 0.31})


class TestFusionStrategyIsSwappable:
    def test_a_test_double_can_stand_in_for_the_default_strategy(self) -> None:
        double = _RecordingFusionStrategy()

        result = _call_through_interface(double)

        assert result["fused"] is True
        assert double.calls == [("nose", "nose_width_ratio", {"LEFT_45": 0.3, "RIGHT_45": 0.31})]

    def test_default_strategy_also_satisfies_the_same_call_shape(self) -> None:
        default_strategy: FusionStrategy = PassthroughFusionStrategy(0.25)

        result = _call_through_interface(default_strategy)

        assert result["fused"] is False


class TestPassthroughFusionStrategy:
    def test_never_fuses_values_regardless_of_agreement(self) -> None:
        strategy = PassthroughFusionStrategy(0.25)
        result = strategy.evaluate("nose", "nose_width_ratio", {"LEFT_45": 0.3, "RIGHT_45": 0.9})
        assert result["fused"] is False

    def test_single_pose_contribution_is_not_evaluated(self) -> None:
        strategy = PassthroughFusionStrategy(0.25)
        result = strategy.evaluate("nose", "nose_width_ratio", {"LEFT_45": 0.3})
        assert result["cross_view_agreement"] == {
            "evaluated": False,
            "disagreement_detected": False,
        }

    def test_close_values_within_threshold_do_not_flag_disagreement(self) -> None:
        strategy = PassthroughFusionStrategy(0.25)
        result = strategy.evaluate(
            "nose", "nose_width_ratio", {"LEFT_45": 0.30, "RIGHT_45": 0.32}
        )
        assert result["cross_view_agreement"] == {"evaluated": True, "disagreement_detected": False}

    def test_wide_spread_beyond_threshold_flags_disagreement(self) -> None:
        strategy = PassthroughFusionStrategy(0.25)
        result = strategy.evaluate(
            "nose", "nose_width_ratio", {"LEFT_45": 0.20, "RIGHT_45": 0.40}
        )
        assert result["cross_view_agreement"] == {"evaluated": True, "disagreement_detected": True}

    def test_threshold_is_configurable_per_instance(self) -> None:
        lenient = PassthroughFusionStrategy(0.9)
        strict = PassthroughFusionStrategy(0.01)
        values = {"LEFT_45": 0.20, "RIGHT_45": 0.24}

        assert lenient.evaluate("nose", "nose_width_ratio", values)["cross_view_agreement"][
            "disagreement_detected"
        ] is False
        assert strict.evaluate("nose", "nose_width_ratio", values)["cross_view_agreement"][
            "disagreement_detected"
        ] is True

    def test_version_is_stamped_for_provenance(self) -> None:
        assert PassthroughFusionStrategy.version == "phase5-fusion-passthrough-v1"
