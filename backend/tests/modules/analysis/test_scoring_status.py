"""Tests for scoring eligibility determination (P2-SCORE-002).

Per the task's Testing Notes: the structural (methodology-level) and
per-instance (evidence-level) paths are tested independently with
synthetic evidence.
"""

from app.modules.analysis.scoring_status import (
    ELIGIBLE_CANDIDATE,
    INSUFFICIENT_EVIDENCE,
    NOT_SCORABLE,
    determine_eligibility,
)


class TestStructuralNonScorability:
    def test_feature_in_the_excluded_set_is_never_scorable(self) -> None:
        status = determine_eligibility(
            feature="hair",
            structurally_non_scorable_features=frozenset({"hair", "skin", "ears"}),
            has_usable_evidence=True,
        )
        assert status == NOT_SCORABLE

    def test_structural_exclusion_wins_even_with_strong_evidence(self) -> None:
        status = determine_eligibility(
            feature="ears",
            structurally_non_scorable_features=frozenset({"ears"}),
            has_usable_evidence=True,
        )
        assert status == NOT_SCORABLE

    def test_empty_excluded_set_is_the_honest_default(self) -> None:
        status = determine_eligibility(
            feature="hair",
            structurally_non_scorable_features=frozenset(),
            has_usable_evidence=True,
        )
        assert status != NOT_SCORABLE


class TestPerInstanceInsufficientEvidence:
    def test_feature_without_evidence_is_insufficient_regardless_of_methodology(self) -> None:
        status = determine_eligibility(
            feature="nose",
            structurally_non_scorable_features=frozenset(),
            has_usable_evidence=False,
        )
        assert status == INSUFFICIENT_EVIDENCE

    def test_distinct_from_structural_non_scorability(self) -> None:
        insufficient = determine_eligibility(
            feature="nose",
            structurally_non_scorable_features=frozenset(),
            has_usable_evidence=False,
        )
        not_scorable = determine_eligibility(
            feature="nose",
            structurally_non_scorable_features=frozenset({"nose"}),
            has_usable_evidence=False,
        )
        assert insufficient != not_scorable


class TestEligibleCandidate:
    def test_feature_with_evidence_and_no_structural_exclusion_is_eligible(self) -> None:
        status = determine_eligibility(
            feature="jaw",
            structurally_non_scorable_features=frozenset({"hair"}),
            has_usable_evidence=True,
        )
        assert status == ELIGIBLE_CANDIDATE

    def test_never_transitions_to_eligible_once_structurally_excluded(self) -> None:
        for has_evidence in (True, False):
            status = determine_eligibility(
                feature="skin",
                structurally_non_scorable_features=frozenset({"skin"}),
                has_usable_evidence=has_evidence,
            )
            assert status == NOT_SCORABLE
