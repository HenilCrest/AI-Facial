"""Overall score aggregation (P2-SCORE-005, `PHASE2_TASKS.md` §12).

Status: ⛔ Blocked (Final Configuration) — `BLK-12` (`PHASE2_SCORING_SPEC.md`
§13, RV-08/RV-16) leaves the overall-score relevance/weighting
determination undefined: which numerically scorable features actually
feed the overall score, and with what relative weight, is not decided.
What *may* proceed is the interface/pipeline stage: an aggregation
function reading `overall_score_contributing_features` as an explicit
input list — never assumed to be "all eleven features" or even "all
numerically scorable features" (`PHASE2_SCORING_SPEC.md` §13) —
scaffolded as a versioned, swappable seam, mirroring `fusion.py`'s
precedent.
"""

from typing import Protocol, TypedDict


class OverallAggregationResult(TypedDict):
    overall_score: float | None
    # Exactly the features that fed this aggregation — never a default
    # "all scorable features" list (`PHASE2_SCORING_SPEC.md` §13).
    contributing_features: list[str]


class OverallAggregationStrategy(Protocol):
    """The seam `phase2_scoring_pipeline.py` calls through once per
    analysis, given only the features that reached `scorable_with_score`.

    `version` mirrors the provenance discipline every other Phase 6 seam
    follows (`fusion.FusionStrategy.version`).
    """

    version: str

    def aggregate(self, numerically_scorable_features: dict[str, float]) -> OverallAggregationResult: ...


class UnconfiguredOverallAggregation:
    """Default (and, until BLK-12 resolves, only) `OverallAggregationStrategy`.

    Deliberately never combines the numerically scorable features it is
    handed, and never falls back to an implicit equal-weighting of "all
    of them" — `PHASE2_SCORING_SPEC.md` §13 explicitly forbids assuming a
    default equal-weighting scheme or that every numerically scorable
    feature automatically qualifies. `contributing_features` is always
    empty here, honestly reflecting that nothing fed an aggregation that
    never ran, rather than listing features that were merely eligible.
    """

    version = "phase6-overall-aggregation-unconfigured-v1"

    def aggregate(self, numerically_scorable_features: dict[str, float]) -> OverallAggregationResult:
        return OverallAggregationResult(overall_score=None, contributing_features=[])


class EqualWeightOverallAggregation:
    """Provisional `OverallAggregationStrategy` (human-confirmed scope,
    2026-08-06) — narrower than a real resolution of BLK-12.

    `PHASE2_SCORING_SPEC.md` §13 explicitly warns against assuming a
    default equal-weighting scheme without confirmation; this class
    exists only because a human explicitly authorized a provisional,
    swappable default so the pipeline can produce an actual end-to-end
    report today, not because BLK-12 is resolved. It never invents which
    features are "relevant" beyond whichever ones a real
    `FeatureScoringFormula` actually produced a score for (today, in
    practice, only features with a `symmetry_score` signal —
    `feature_scoring.SymmetryOnlyScoringFormula`) — every such feature
    contributes equally.
    """

    version = "phase6-overall-aggregation-equal-weight-v1"

    def aggregate(self, numerically_scorable_features: dict[str, float]) -> OverallAggregationResult:
        if not numerically_scorable_features:
            return OverallAggregationResult(overall_score=None, contributing_features=[])
        features = sorted(numerically_scorable_features)
        overall = sum(numerically_scorable_features[feature] for feature in features) / len(features)
        return OverallAggregationResult(overall_score=round(overall, 1), contributing_features=features)
