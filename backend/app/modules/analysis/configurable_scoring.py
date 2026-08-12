"""Configurable scoring engine — `FeatureScoringFormula`/`OverallAggregationStrategy`
implementations reading `scoring_config.py`'s declarative metric
definitions (explicit product direction, 2026-08-10 — see that module's
docstring for why this exists alongside, not instead of, the previous
`SymmetryOnlyScoringFormula`/`EqualWeightOverallAggregation` provisional
path).

Every metric is a self-referential comparison (a measurement against its
own paired counterpart) — never an external reference/ideal — computed by
one rule: `100 * (1 - |a - b| / max(|a|, |b|, epsilon))`, clamped to
`[0, 100]`. No per-feature special-casing lives in this module; all of
that is data in `scoring_config.py`.
"""

from __future__ import annotations

from typing import Any

from app.modules.analysis.feature_scoring import ScoringFormulaUnavailableError
from app.modules.analysis.overall_score import OverallAggregationResult
from app.modules.analysis.scoring_config import (
    DEFAULT_SCORING_CONFIG,
    BilateralMetricConfig,
    MetricConfig,
    ScoringConfig,
)

_EPSILON = 1e-9


def _find_entry(entries: list[Any], measurement_type: str, pose: str) -> Any | None:
    for entry in entries:
        if entry.get("type") == measurement_type and pose in (entry.get("source_poses") or []):
            return entry
    return None


def _entry_unreliable(entry: Any) -> bool:
    """Reuses Phase 5's own cross-view-disagreement flag (`cross_view_agreement`)
    as this engine's minimum-evidence gate, rather than inventing a new
    disagreement threshold — a metric built from an already-flagged
    unreliable reading (e.g. the 134° vs 3.7° jaw-angle disagreement seen
    in a real generated report) is excluded rather than scored."""
    agreement = entry.get("cross_view_agreement")
    return bool(agreement and agreement.get("disagreement_detected"))


def _compute_metric(metric: MetricConfig, entries: list[Any]) -> float | None:
    """Return one metric's 0-100 value, or `None` if it can't be responsibly computed."""
    if isinstance(metric, BilateralMetricConfig):
        entry_a = _find_entry(entries, metric.measurement_type, metric.pose_a)
        entry_b = _find_entry(entries, metric.measurement_type, metric.pose_b)
        if entry_a is None or entry_b is None:
            return None
        if _entry_unreliable(entry_a) or _entry_unreliable(entry_b):
            return None
        a, b = float(entry_a["raw_value"]), float(entry_b["raw_value"])
        denominator = max(abs(a), abs(b), _EPSILON)
        score = 100.0 * (1.0 - abs(a - b) / denominator)
        return max(0.0, min(100.0, score))

    entry = _find_entry(entries, metric.measurement_type, metric.pose)
    if entry is None or _entry_unreliable(entry):
        return None
    bounded = max(0.0, min(1.0, float(entry["raw_value"])))
    return max(0.0, min(100.0, bounded * metric.scale))


class ConfigurableScoringFormula:
    """`FeatureScoringFormula` driven entirely by `scoring_config.py`.

    Computes every metric `scoring_config.py` defines for `feature`
    (skipping any whose paired reading is missing or flagged unreliable),
    then returns the weighted mean of whichever metrics were actually
    computable — never fewer than `min_metrics_required`, else raises
    `ScoringFormulaUnavailableError` exactly like `SymmetryOnlyScoringFormula`
    does, so `phase2_scoring_pipeline.py` downgrades it to
    `insufficient_evidence` without any change to that orchestration code.
    """

    def __init__(self, config: ScoringConfig | None = None) -> None:
        self._config = config or DEFAULT_SCORING_CONFIG
        self.version = f"phase6-scoring-configurable-{self._config.version}"

    def compute(
        self,
        feature: str,
        normalized_signals: dict[str, float],
        raw_entries: list[Any] | None = None,
    ) -> float:
        feature_config = self._config.feature_config(feature)
        entries = raw_entries or []

        computed: list[tuple[float, float]] = []
        if feature_config is not None:
            for metric in feature_config.metrics:
                value = _compute_metric(metric, entries)
                if value is not None:
                    computed.append((value, metric.weight))

        min_required = feature_config.min_metrics_required if feature_config is not None else 1
        if len(computed) < min_required:
            raise ScoringFormulaUnavailableError(
                f"Feature {feature!r} has {len(computed)} computable metric(s), fewer than "
                f"the {min_required} required (scoring_config.py) — insufficient evidence, "
                "not a fabricated score."
            )

        total_weight = sum(weight for _, weight in computed)
        score = sum(value * weight for value, weight in computed) / total_weight
        return round(score, 1)


class ConfigurableOverallAggregation:
    """`OverallAggregationStrategy` driven by `scoring_config.py`'s per-feature weights.

    Same "never assume equal weighting without confirmation" posture
    `overall_score.py` documents — the weights are explicit configuration,
    not an implicit `1/n`. A feature with weight `0` (or absent from the
    config) never contributes even if it was independently scorable.
    """

    def __init__(self, config: ScoringConfig | None = None) -> None:
        self._config = config or DEFAULT_SCORING_CONFIG
        self.version = f"phase6-overall-aggregation-configurable-{self._config.version}"

    def aggregate(
        self, numerically_scorable_features: dict[str, float]
    ) -> OverallAggregationResult:
        weighted = [
            (feature, score, self._config.weight_for(feature))
            for feature, score in numerically_scorable_features.items()
        ]
        weighted = [(feature, score, weight) for feature, score, weight in weighted if weight > 0]
        if not weighted:
            return OverallAggregationResult(overall_score=None, contributing_features=[])

        total_weight = sum(weight for _, _, weight in weighted)
        overall = sum(score * weight for _, score, weight in weighted) / total_weight
        contributing = sorted(feature for feature, _, _ in weighted)
        return OverallAggregationResult(
            overall_score=round(overall, 1), contributing_features=contributing
        )
