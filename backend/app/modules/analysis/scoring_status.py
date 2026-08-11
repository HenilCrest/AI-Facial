"""Feature scoring eligibility / `scoring_status` determination (P2-SCORE-002,
`PHASE2_TASKS.md` §12).

Determines, per feature per analysis, which of the three
`feature_scores.SCORING_STATUSES` applies — the three-way split
`PHASE2_SCORING_SPEC.md` §16 requires: `structurally_non_scorable`
(methodology-level, decided once per feature independent of any one
analysis) vs. `scorable_insufficient_evidence` (per-instance, this
analysis's own evidence) vs. eligible-to-attempt-a-score.

This module answers only "is this feature eligible to receive a computed
score," never "what number should it get" — `feature_scoring.py`
(P2-SCORE-003) is the separate stage that actually attempts a formula,
and `phase2_scoring_pipeline.py` is what reconciles the two: an "eligible"
result here is downgraded to `insufficient_evidence` by the orchestrator
if the formula stage cannot responsibly produce a number (e.g. no
approved formula is configured yet — `BLK-10`), rather than either module
inventing a placeholder.
"""

from app.modules.analysis.feature_scores import SCORING_STATUSES

NOT_SCORABLE = "not_scorable"
INSUFFICIENT_EVIDENCE = "insufficient_evidence"
ELIGIBLE_CANDIDATE = "scorable_with_score"

assert set(SCORING_STATUSES) == {NOT_SCORABLE, INSUFFICIENT_EVIDENCE, ELIGIBLE_CANDIDATE}


def determine_eligibility(
    *,
    feature: str,
    structurally_non_scorable_features: frozenset[str],
    has_usable_evidence: bool,
) -> str:
    """Return `feature`'s `scoring_status` *before* a score is attempted.

    Args:
        feature: one of `app.core.report_features.REPORT_FEATURES`.
        structurally_non_scorable_features: the methodology-level
            determination `P2-SCORE-CAL-002` (register `BLK-11`) is
            responsible for producing — supplied explicitly by the
            caller, never hardcoded here. Until that calibration work
            resolves, an empty set is the only honest default: it means
            "no feature has yet been methodologically excluded," which is
            not the same claim as "every feature has been confirmed
            numerically scorable."
        has_usable_evidence: whether *this* analysis actually produced at
            least one candidate signal for `feature` (this analysis's own
            CV output — `phase2_pipeline.run_phase2_cv_pipeline`),
            independent of the methodology-level determination above.

    Returns:
        `not_scorable` if `feature` is methodology-level excluded;
        `insufficient_evidence` if this analysis has no usable evidence
        for it; otherwise `scorable_with_score`, meaning only "eligible to
        attempt a score" — see module docstring for why that is not the
        same as "a score exists."
    """
    if feature in structurally_non_scorable_features:
        return NOT_SCORABLE
    if not has_usable_evidence:
        return INSUFFICIENT_EVIDENCE
    return ELIGIBLE_CANDIDATE
