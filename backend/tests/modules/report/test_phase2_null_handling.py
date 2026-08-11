"""Unit tests for Phase 2 null/missing-data graceful degradation (P2-RPT-010,
`PHASE2_REPORT_DATA_MAPPING.md` §20 matrix)."""

from app.modules.report.phase2_null_handling import (
    has_derived_evidence,
    is_questionnaire_field_present,
    narrative_score_state,
)


class TestNarrativeScoreState:
    def test_scorable_with_score(self) -> None:
        assert narrative_score_state("scorable_with_score") == "scorable"

    def test_structurally_non_scorable(self) -> None:
        assert narrative_score_state("not_scorable") == "structurally_non_scorable"

    def test_insufficient_evidence(self) -> None:
        assert narrative_score_state("insufficient_evidence") == "insufficient_evidence"

    def test_never_collapses_non_scorable_and_insufficient_evidence(self) -> None:
        assert narrative_score_state("not_scorable") != narrative_score_state("insufficient_evidence")

    def test_none_status_is_unknown_not_a_crash(self) -> None:
        assert narrative_score_state(None) == "unknown"


class TestIsQuestionnaireFieldPresent:
    def test_present_field(self) -> None:
        assert is_questionnaire_field_present({"q_skin_type": "oily"}, "q_skin_type") is True

    def test_designed_branch_skip_is_absent_not_an_error(self) -> None:
        assert is_questionnaire_field_present({}, "q_acne") is False

    def test_explicit_none_value_is_treated_as_absent(self) -> None:
        assert is_questionnaire_field_present({"q_acne": None}, "q_acne") is False


class TestHasDerivedEvidence:
    def test_empty_list_is_absent(self) -> None:
        assert has_derived_evidence([]) is False

    def test_none_is_absent(self) -> None:
        assert has_derived_evidence(None) is False

    def test_populated_list_is_present(self) -> None:
        assert has_derived_evidence([{"asset_type": "crop"}]) is True
