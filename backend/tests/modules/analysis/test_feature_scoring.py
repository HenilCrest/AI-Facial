"""Tests for the feature scoring formula seam (P2-SCORE-003).

Covers determinism (the same input always produces the same (non-)result)
and that the seam is swappable, mirroring `test_fusion.py`'s pattern.
"""

import pytest

from app.modules.analysis.feature_scoring import (
    FeatureScoringFormula,
    ScoringFormulaUnavailableError,
    SymmetryOnlyScoringFormula,
    UnconfiguredScoringFormula,
)


class _FixedScoringFormula:
    """A test double proving `FeatureScoringFormula` is a swappable interface."""

    version = "test-double-v1"

    def compute(self, feature: str, normalized_signals: dict[str, float]) -> float:
        return 77.0


class TestFeatureScoringFormulaIsSwappable:
    def test_a_test_double_can_stand_in_for_the_default_formula(self) -> None:
        double: FeatureScoringFormula = _FixedScoringFormula()

        result = double.compute("jaw", {"jaw_width_ratio": 0.5})

        assert result == 77.0


class TestUnconfiguredScoringFormula:
    def test_never_returns_a_number(self) -> None:
        formula = UnconfiguredScoringFormula()

        with pytest.raises(ScoringFormulaUnavailableError):
            formula.compute("jaw", {"jaw_width_ratio": 0.5})

    def test_deterministic_non_result_for_identical_input(self) -> None:
        formula = UnconfiguredScoringFormula()

        with pytest.raises(ScoringFormulaUnavailableError) as first:
            formula.compute("nose", {"nose_width_ratio": 0.3})
        with pytest.raises(ScoringFormulaUnavailableError) as second:
            formula.compute("nose", {"nose_width_ratio": 0.3})

        assert str(first.value) == str(second.value)

    def test_error_names_the_blocked_register_item(self) -> None:
        formula = UnconfiguredScoringFormula()

        with pytest.raises(ScoringFormulaUnavailableError, match="BLK-10"):
            formula.compute("eyes", {})

    def test_version_is_stamped_for_provenance(self) -> None:
        assert UnconfiguredScoringFormula.version == "phase6-scoring-formula-unconfigured-v1"


class TestSymmetryOnlyScoringFormula:
    def test_scores_from_normalized_symmetry_on_a_0_to_100_scale(self) -> None:
        formula = SymmetryOnlyScoringFormula()

        result = formula.compute("cheeks", {"symmetry_score": 0.87})

        assert result == 87.0

    def test_raises_when_no_normalized_symmetry_signal_is_present(self) -> None:
        formula = SymmetryOnlyScoringFormula()

        with pytest.raises(ScoringFormulaUnavailableError, match="BLK-10"):
            formula.compute("nose", {"nose_width_ratio": 0.3})

    def test_deterministic_for_identical_input(self) -> None:
        formula = SymmetryOnlyScoringFormula()

        first = formula.compute("cheeks", {"symmetry_score": 0.72})
        second = formula.compute("cheeks", {"symmetry_score": 0.72})

        assert first == second

    def test_version_is_stamped_for_provenance(self) -> None:
        assert SymmetryOnlyScoringFormula.version == "phase6-scoring-symmetry-only-v1"
