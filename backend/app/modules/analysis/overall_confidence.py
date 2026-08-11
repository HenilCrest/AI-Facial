"""Overall confidence computation (P2-SCORE-006, `PHASE2_TASKS.md` §12).

Status: ⛔ Blocked (Final Configuration) — `BLK-14` (`PHASE2_SCORING_SPEC.md`
§15 RV-09) leaves confidence-level numeric thresholds undefined, which
also feeds this aggregation. What *may* proceed is the interface/pipeline
stage: an aggregation function's structure over the contributing
features' individual confidence values, scaffolded as a versioned,
swappable seam, mirroring `fusion.py`'s precedent.
"""

from typing import Protocol


class OverallConfidenceStrategy(Protocol):
    """The seam `phase2_scoring_pipeline.py` calls through once per
    analysis, given the confidence values of whichever features
    `overall_score.py` decided actually contributed to the overall score.

    `version` mirrors the provenance discipline every other Phase 6 seam
    follows (`fusion.FusionStrategy.version`).
    """

    version: str

    def aggregate(self, contributing_confidences: list[str]) -> str | None: ...


class UnconfiguredOverallConfidence:
    """Default (and, until BLK-14 resolves, only) `OverallConfidenceStrategy`.

    Deliberately never derives a level — the exact numeric thresholds a
    real aggregation would need are 🔴 TBD (register `BLK-14`, RV-09), and
    no threshold is invented here. Always returns `None`, which is
    independently derived from (never equal by construction to)
    `overall_score` — the two are separate function calls over separate
    inputs, so the structural-independence acceptance criterion holds
    regardless of whether a real aggregation is ever plugged in.
    """

    version = "phase6-overall-confidence-unconfigured-v1"

    def aggregate(self, contributing_confidences: list[str]) -> str | None:
        return None


_CONFIDENCE_RANK = {"Low": 0, "Medium": 1, "High": 2}
_RANK_TO_CONFIDENCE = {rank: level for level, rank in _CONFIDENCE_RANK.items()}


class AverageOverallConfidence:
    """Provisional `OverallConfidenceStrategy` (human-confirmed scope,
    2026-08-06) — narrower than a real resolution of BLK-14.

    Averages contributing features' confidence levels (ranked Low=0/
    Medium=1/High=2), rounded to the nearest level. A swappable default,
    not a confirmed final answer — mirrors `feature_confidence.
    HeuristicConfidenceStrategy`'s same provisional-evidence-quality
    framing, never an aesthetic judgment.
    """

    version = "phase6-overall-confidence-average-v1"

    def aggregate(self, contributing_confidences: list[str]) -> str | None:
        ranks = [_CONFIDENCE_RANK[level] for level in contributing_confidences if level in _CONFIDENCE_RANK]
        if not ranks:
            return None
        return _RANK_TO_CONFIDENCE[round(sum(ranks) / len(ranks))]
