"""Feature numeric score calculation (P2-SCORE-003, `PHASE2_TASKS.md` §12).

Status: ⛔ Blocked (Final Configuration) — `BLK-10` (`PHASE2_SCORING_SPEC.md`
§26/§28) leaves the final per-feature scoring formula, thresholds,
normalization functions, and weights undefined. What *may* proceed is the
interface/pipeline stage: the computation function's signature, its
signal routing (`phase2_pipeline.FEATURE_SIGNAL_SOURCES`), and its write
path (`phase2_scoring_pipeline.py` → `feature_scores.py`) are scaffolded
as a configurable/versioned component, mirroring `fusion.py`'s precedent
for the same "scaffold now, plug the blocked research item in later"
treatment.

Output must never be an LLM-generated value (`PHASE2_SCORING_SPEC.md`
§18) — nothing in this module or its callers ever routes through the LLM
client; the only two allowed outcomes are "a deterministically computed
number" or "no number," never a language-model guess standing in for
either.
"""

from typing import Any, Protocol


class ScoringFormulaUnavailableError(Exception):
    """Raised by `UnconfiguredScoringFormula` for every call.

    No caller may catch this and substitute a fabricated number —
    `phase2_scoring_pipeline.py` treats it identically to "this feature
    currently has no way to be responsibly scored" (register `BLK-10`),
    the same non-fabrication discipline `PHASE2_SCORING_SPEC.md` §16's
    hard rule requires end-to-end.
    """


class FeatureScoringFormula(Protocol):
    """The seam `phase2_scoring_pipeline.py` calls through for every
    eligible feature (per `scoring_status.determine_eligibility`).

    `version` lets `facial_analyses.scoring_version` (via the pipeline
    result) reflect whichever formula actually ran, the same provenance
    discipline `fusion.FusionStrategy.version` already established.

    `raw_entries` (added alongside `configurable_scoring.py`) carries this
    feature's full `phase2_measurements.Measurement` list — `normalized_signals`
    alone can't express "the same measurement type from two different
    poses" (its keys collapse by `type`, so two same-type entries from
    different poses collide) — a bilateral formula needs the untouched,
    per-pose raw values. Optional and unused by the pre-existing
    `Unconfigured*`/`SymmetryOnly*` formulas below.
    """

    version: str

    def compute(
        self,
        feature: str,
        normalized_signals: dict[str, float],
        raw_entries: list[Any] | None = None,
    ) -> float: ...


class UnconfiguredScoringFormula:
    """Default (and, until BLK-10 resolves, only) `FeatureScoringFormula`.

    Deliberately never returns a number, for any feature or input — every
    concrete per-feature scoring formula, threshold, weight, and
    normalization detail is 🔴 TBD (register `BLK-10`). This class exists
    only so the seam the orchestrator calls through is real and swappable
    (mirrors `fusion.FusionStrategy` / `fusion.PassthroughFusionStrategy`),
    not so it produces output. Deterministic in the sense this task's
    acceptance criteria require: the same input always produces the same
    (non-)result — it always raises.
    """

    version = "phase6-scoring-formula-unconfigured-v1"

    def compute(
        self,
        feature: str,
        normalized_signals: dict[str, float],
        raw_entries: list[Any] | None = None,
    ) -> float:
        raise ScoringFormulaUnavailableError(
            f"No approved scoring formula is configured for feature {feature!r} "
            "yet (register BLK-10) — normalized_signals="
            f"{sorted(normalized_signals)}. Callers must not substitute a "
            "fabricated value for this exception."
        )


class SymmetryOnlyScoringFormula:
    """Provisional `FeatureScoringFormula` (human-confirmed scope, 2026-08-06)
    — narrower than a real resolution of BLK-10.

    Scores a feature only from its normalized `symmetry_score` signal
    (`normalization.SymmetryOnlyNormalization`) — self-referential
    (one face's own left/right sides), so it needs no invented reference/
    ideal proportion. Every other measurement type is a proportion ratio
    with no defined "ideal"; scoring those would mean inventing one,
    i.e. exactly the excluded golden-ratio/beauty-score framing
    (`PHASE2_REQUIREMENTS_ANALYSIS.md` §11) — so a feature without a
    normalized `symmetry_score` still raises
    `ScoringFormulaUnavailableError`, which the orchestrator
    (`phase2_scoring_pipeline.py`) already downgrades to
    `insufficient_evidence` rather than treating as a crash, exactly as
    it does for `UnconfiguredScoringFormula`.

    Score scale: 0-100 (`PHASE2_SCORING_SPEC.md` §14's recommended,
    not-yet-confirmed default, register BLK-09) — `symmetry_score * 100`.
    """

    version = "phase6-scoring-symmetry-only-v1"

    def compute(
        self,
        feature: str,
        normalized_signals: dict[str, float],
        raw_entries: list[Any] | None = None,
    ) -> float:
        symmetry = normalized_signals.get("symmetry_score")
        if symmetry is None:
            raise ScoringFormulaUnavailableError(
                f"No approved scoring formula beyond the provisional symmetry-only "
                f"formula is configured for feature {feature!r} (register BLK-10), "
                "and no normalized symmetry_score is present — normalized_signals="
                f"{sorted(normalized_signals)}. Callers must not substitute a "
                "fabricated value for this exception."
            )
        return round(symmetry * 100, 1)
