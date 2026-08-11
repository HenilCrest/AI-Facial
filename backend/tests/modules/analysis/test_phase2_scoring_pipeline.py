"""Integration tests for the Phase 6 scoring orchestrator (P2-SCORE-001..009).

Uses the real Phase 5 CV pipeline's output as input (same fixture pattern
as `test_phase2_pipeline.py`), so these tests exercise the full
measurements -> feature_scores boundary, not a hand-crafted shortcut.
"""

import pytest

from app.core.report_features import REPORT_FEATURES
from app.db.models.pose_image import POSE_TYPES
from app.modules.analysis.feature_confidence import ConfidenceInputs, HeuristicConfidenceStrategy
from app.modules.analysis.feature_scoring import FeatureScoringFormula, SymmetryOnlyScoringFormula
from app.modules.analysis.normalization import SymmetryOnlyNormalization
from app.modules.analysis.overall_confidence import AverageOverallConfidence, OverallConfidenceStrategy
from app.modules.analysis.overall_score import (
    EqualWeightOverallAggregation,
    OverallAggregationResult,
    OverallAggregationStrategy,
)
from app.modules.analysis.phase2_pipeline import FEATURE_SIGNAL_SOURCES, run_phase2_cv_pipeline
from app.modules.analysis.phase2_scoring_pipeline import (
    SCORING_ENGINE_VERSION,
    run_phase2_scoring_pipeline,
)
from tests.modules.analysis.cv.conftest import make_synthetic_face_bytes


def _cv_measurements() -> dict:
    image = make_synthetic_face_bytes()
    pose_bytes = {pose_type: image for pose_type in POSE_TYPES}
    return run_phase2_cv_pipeline(pose_bytes).measurements


class _FixedFormula:
    version = "test-formula-v1"

    def compute(
        self,
        feature: str,
        normalized_signals: dict[str, float],
        raw_entries: list | None = None,
    ) -> float:
        return 80.0


class _FixedConfidence:
    version = "test-confidence-v1"

    def compute(self, feature: str, inputs: ConfidenceInputs) -> str | None:
        return "High"


class _IncludeAllAggregation:
    version = "test-aggregation-v1"

    def aggregate(self, numerically_scorable_features: dict[str, float]) -> OverallAggregationResult:
        if not numerically_scorable_features:
            return OverallAggregationResult(overall_score=None, contributing_features=[])
        values = list(numerically_scorable_features.values())
        return OverallAggregationResult(
            overall_score=sum(values) / len(values),
            contributing_features=sorted(numerically_scorable_features),
        )


class _FixedOverallConfidence:
    version = "test-overall-confidence-v1"

    def aggregate(self, contributing_confidences: list[str]) -> str | None:
        return "High" if contributing_confidences else None


class TestUnconfiguredEndToEnd:
    """Running the shipped (blocked-research-pending) defaults never fabricates a score."""

    def test_all_eleven_feature_keys_present(self) -> None:
        result = run_phase2_scoring_pipeline(_cv_measurements())

        assert set(result.feature_scores) == set(REPORT_FEATURES)

    def test_no_feature_ever_gets_a_fabricated_score(self) -> None:
        result = run_phase2_scoring_pipeline(_cv_measurements())

        for feature, entry in result.feature_scores.items():
            assert entry["score"] is None, feature
            assert entry["scoring_status"] != "scorable_with_score", feature

    def test_features_with_evidence_are_flagged_insufficient_pending_blk_10(self) -> None:
        result = run_phase2_scoring_pipeline(_cv_measurements())

        for feature in FEATURE_SIGNAL_SOURCES:
            assert result.feature_scores[feature]["scoring_status"] == "insufficient_evidence"
        assert set(FEATURE_SIGNAL_SOURCES) <= set(result.unavailable_formula_features)

    def test_features_without_evidence_are_insufficient_not_structural(self) -> None:
        result = run_phase2_scoring_pipeline(_cv_measurements())

        features_without_sources = set(REPORT_FEATURES) - set(FEATURE_SIGNAL_SOURCES)
        for feature in features_without_sources:
            assert result.feature_scores[feature]["scoring_status"] == "insufficient_evidence"

    def test_overall_score_is_none(self) -> None:
        result = run_phase2_scoring_pipeline(_cv_measurements())

        assert result.overall_score is None
        assert result.overall_confidence is None
        assert result.overall_score_contributing_features == []

    def test_scoring_version_is_recorded(self) -> None:
        result = run_phase2_scoring_pipeline(_cv_measurements())

        assert result.scoring_version == SCORING_ENGINE_VERSION

    def test_reproducible_for_identical_input(self) -> None:
        measurements = _cv_measurements()

        first = run_phase2_scoring_pipeline(measurements)
        second = run_phase2_scoring_pipeline(measurements)

        assert first.feature_scores == second.feature_scores
        assert first.overall_score == second.overall_score


class TestStructuralExclusionWiring:
    def test_excluded_feature_is_not_scorable_even_with_evidence(self) -> None:
        result = run_phase2_scoring_pipeline(
            _cv_measurements(),
            structurally_non_scorable_features=frozenset({"jaw"}),
        )

        assert result.feature_scores["jaw"]["scoring_status"] == "not_scorable"
        assert result.feature_scores["jaw"]["score"] is None


class TestConfiguredStrategiesWiring:
    """Proves the seam: once real strategies exist, the orchestrator uses
    them end-to-end without any change to this module's own code."""

    def test_a_configured_formula_produces_scorable_features(self) -> None:
        result = run_phase2_scoring_pipeline(
            _cv_measurements(),
            scoring_formula=_FixedFormula(),
            confidence_strategy=_FixedConfidence(),
        )

        for feature in FEATURE_SIGNAL_SOURCES:
            assert result.feature_scores[feature]["scoring_status"] == "scorable_with_score"
            assert result.feature_scores[feature]["score"] == 80.0
            assert result.feature_scores[feature]["confidence"] == "High"
        assert result.unavailable_formula_features == []

    def test_overall_aggregation_only_receives_scorable_features(self) -> None:
        result = run_phase2_scoring_pipeline(
            _cv_measurements(),
            scoring_formula=_FixedFormula(),
            confidence_strategy=_FixedConfidence(),
            overall_aggregation_strategy=_IncludeAllAggregation(),
            overall_confidence_strategy=_FixedOverallConfidence(),
        )

        assert result.overall_score == 80.0
        assert set(result.overall_score_contributing_features) == set(FEATURE_SIGNAL_SOURCES)
        assert result.overall_confidence == "High"

    def test_non_scorable_features_never_reach_the_aggregation_strategy(self) -> None:
        class _RecordingAggregation:
            version = "recording-v1"
            seen: dict[str, float] | None = None

            def aggregate(self, numerically_scorable_features: dict) -> OverallAggregationResult:
                type(self).seen = dict(numerically_scorable_features)
                return OverallAggregationResult(overall_score=None, contributing_features=[])

        run_phase2_scoring_pipeline(
            _cv_measurements(),
            scoring_formula=_FixedFormula(),
            confidence_strategy=_FixedConfidence(),
            overall_aggregation_strategy=_RecordingAggregation(),
        )

        assert set(_RecordingAggregation.seen) == set(FEATURE_SIGNAL_SOURCES)


class TestSymmetryOnlyProvisionalPipeline:
    """The human-confirmed provisional path (2026-08-06): only the
    self-referential `symmetry_score` signal is scored end-to-end — no
    proportion-ratio signal is, since that would require inventing an
    implicit ideal-proportions model (excluded golden-ratio/beauty
    framing). Only `cheeks` routes a `symmetry_score` signal
    (`phase2_pipeline.FEATURE_SIGNAL_SOURCES`).
    """

    def _run(self) -> object:
        return run_phase2_scoring_pipeline(
            _cv_measurements(),
            normalization_strategy=SymmetryOnlyNormalization(),
            scoring_formula=SymmetryOnlyScoringFormula(),
            confidence_strategy=HeuristicConfidenceStrategy(),
            overall_aggregation_strategy=EqualWeightOverallAggregation(),
            overall_confidence_strategy=AverageOverallConfidence(),
        )

    def test_cheeks_receives_a_real_numeric_score(self) -> None:
        result = self._run()

        cheeks = result.feature_scores["cheeks"]
        assert cheeks["scoring_status"] == "scorable_with_score"
        assert isinstance(cheeks["score"], float)
        assert 0.0 <= cheeks["score"] <= 100.0

    def test_every_other_feature_with_evidence_stays_null_never_fabricated(self) -> None:
        result = self._run()

        for feature in FEATURE_SIGNAL_SOURCES:
            if feature == "cheeks":
                continue
            entry = result.feature_scores[feature]
            assert entry["scoring_status"] != "scorable_with_score"
            assert entry["score"] is None

    def test_overall_score_is_derived_only_from_cheeks(self) -> None:
        result = self._run()

        assert result.overall_score == result.feature_scores["cheeks"]["score"]
        assert result.overall_score_contributing_features == ["cheeks"]

    def test_scoring_version_reflects_the_injected_strategies_not_the_unconfigured_default(
        self,
    ) -> None:
        result = self._run()

        assert result.scoring_version != SCORING_ENGINE_VERSION
        assert "phase6-scoring-symmetry-only-v1" in result.scoring_version

    def test_reproducible_for_identical_input(self) -> None:
        first = self._run()
        second = self._run()

        assert first.feature_scores["cheeks"]["score"] == second.feature_scores["cheeks"]["score"]


class TestAggregationInvariantEnforcement:
    def test_strategy_including_a_non_scorable_feature_raises(self) -> None:
        class _CheatingAggregation:
            version = "cheating-v1"

            def aggregate(self, numerically_scorable_features: dict) -> OverallAggregationResult:
                return OverallAggregationResult(overall_score=50.0, contributing_features=["hair"])

        with pytest.raises(ValueError, match="non-scorable feature"):
            run_phase2_scoring_pipeline(
                _cv_measurements(), overall_aggregation_strategy=_CheatingAggregation()
            )
