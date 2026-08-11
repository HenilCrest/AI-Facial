"""Tests for signal normalization staging (P2-SCORE-001).

Per the task's Testing Notes: reproducibility (same measurement input
twice produces identical normalized output). Also covers
`UnboundedPassthroughNormalization`'s own behavior — it classifies which
normalization approach applies but never applies the bounded mapping
itself (BLK-08 is unresolved).
"""

from app.modules.analysis.normalization import (
    BILATERAL_DIFFERENCE,
    FACE_RELATIVE,
    NONE_APPLICABLE,
    NormalizationInput,
    NormalizationResult,
    NormalizationStrategy,
    SymmetryOnlyNormalization,
    UnboundedPassthroughNormalization,
)


class _RecordingNormalizationStrategy:
    """A test double proving `NormalizationStrategy` is a swappable interface."""

    version = "test-double-v1"

    def __init__(self) -> None:
        self.calls: list[NormalizationInput] = []

    def normalize(self, signal: NormalizationInput) -> NormalizationResult:
        self.calls.append(signal)
        return NormalizationResult(normalized_value=0.42, approach=FACE_RELATIVE)


def _call_through_interface(strategy: NormalizationStrategy) -> NormalizationResult:
    signal = NormalizationInput(
        measurement_type="nose_width_ratio",
        raw_value=0.3,
        reference_value=0.9,
        is_bilateral_difference=False,
    )
    return strategy.normalize(signal)


class TestNormalizationStrategyIsSwappable:
    def test_a_test_double_can_stand_in_for_the_default_strategy(self) -> None:
        double = _RecordingNormalizationStrategy()

        result = _call_through_interface(double)

        assert result["normalized_value"] == 0.42
        assert len(double.calls) == 1

    def test_default_strategy_also_satisfies_the_same_call_shape(self) -> None:
        default_strategy: NormalizationStrategy = UnboundedPassthroughNormalization()

        result = _call_through_interface(default_strategy)

        assert result["normalized_value"] is None


class TestUnboundedPassthroughNormalization:
    def test_reproducible_for_identical_input(self) -> None:
        strategy = UnboundedPassthroughNormalization()
        signal = NormalizationInput(
            measurement_type="jaw_width_ratio",
            raw_value=0.55,
            reference_value=1.0,
            is_bilateral_difference=False,
        )

        first = strategy.normalize(signal)
        second = strategy.normalize(dict(signal))

        assert first == second

    def test_never_applies_a_bounded_mapping(self) -> None:
        strategy = UnboundedPassthroughNormalization()
        signal = NormalizationInput(
            measurement_type="jaw_width_ratio",
            raw_value=0.55,
            reference_value=1.0,
            is_bilateral_difference=False,
        )

        result = strategy.normalize(signal)

        assert result["normalized_value"] is None

    def test_classifies_bilateral_difference(self) -> None:
        strategy = UnboundedPassthroughNormalization()
        signal = NormalizationInput(
            measurement_type="symmetry_score",
            raw_value=0.1,
            reference_value=None,
            is_bilateral_difference=True,
        )

        result = strategy.normalize(signal)

        assert result["approach"] == BILATERAL_DIFFERENCE

    def test_classifies_face_relative_when_reference_available(self) -> None:
        strategy = UnboundedPassthroughNormalization()
        signal = NormalizationInput(
            measurement_type="nose_width_ratio",
            raw_value=0.3,
            reference_value=0.9,
            is_bilateral_difference=False,
        )

        result = strategy.normalize(signal)

        assert result["approach"] == FACE_RELATIVE

    def test_classifies_none_applicable_without_reference(self) -> None:
        strategy = UnboundedPassthroughNormalization()
        signal = NormalizationInput(
            measurement_type="jaw_angle_degrees",
            raw_value=110.0,
            reference_value=None,
            is_bilateral_difference=False,
        )

        result = strategy.normalize(signal)

        assert result["approach"] == NONE_APPLICABLE

    def test_version_is_stamped_for_provenance(self) -> None:
        assert UnboundedPassthroughNormalization.version == "phase6-normalization-unbounded-v1"


class TestSymmetryOnlyNormalization:
    def test_bounds_symmetry_score_into_normalized_value(self) -> None:
        strategy = SymmetryOnlyNormalization()
        signal = NormalizationInput(
            measurement_type="symmetry_score",
            raw_value=0.87,
            reference_value=None,
            is_bilateral_difference=True,
        )

        result = strategy.normalize(signal)

        assert result["normalized_value"] == 0.87
        assert result["approach"] == BILATERAL_DIFFERENCE

    def test_clamps_out_of_range_symmetry_score(self) -> None:
        strategy = SymmetryOnlyNormalization()
        signal = NormalizationInput(
            measurement_type="symmetry_score",
            raw_value=1.4,
            reference_value=None,
            is_bilateral_difference=True,
        )

        result = strategy.normalize(signal)

        assert result["normalized_value"] == 1.0

    def test_leaves_every_other_signal_unnormalized(self) -> None:
        strategy = SymmetryOnlyNormalization()
        signal = NormalizationInput(
            measurement_type="nose_width_ratio",
            raw_value=0.3,
            reference_value=0.9,
            is_bilateral_difference=False,
        )

        result = strategy.normalize(signal)

        assert result["normalized_value"] is None
        assert result["approach"] == FACE_RELATIVE

    def test_reproducible_for_identical_input(self) -> None:
        strategy = SymmetryOnlyNormalization()
        signal = NormalizationInput(
            measurement_type="symmetry_score",
            raw_value=0.6,
            reference_value=None,
            is_bilateral_difference=True,
        )

        assert strategy.normalize(signal) == strategy.normalize(dict(signal))
