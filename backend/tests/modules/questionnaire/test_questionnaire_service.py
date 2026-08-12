"""Unit tests for `QuestionnaireService` (TASK-6.5), covering the 23-question
branch/validation rules in `docs/ONBOARDING_QUESTIONNAIRE_SPEC.md`.

The repository is faked, mirroring `tests/modules/user/test_user_service.py`
— these tests are about the validation rules themselves, not persistence
(persistence is covered by `test_questionnaire_repository.py`).
"""

import uuid
from datetime import datetime
from typing import Any

import pytest

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.modules.questionnaire.service import QuestionnaireService

# A minimal fully-answered path: Male + 1 concern area (Jaw, not Skin) so
# only q_concern_detail_1 is required, and every Yes/No gate answered "No"
# so no conditional detail question is required either.
VALID_MINIMAL_RESPONSES: dict[str, Any] = {
    "q_name": "Alex",
    "q_gender": "Male",
    "q_age_range": "25-34",
    "q_goal": "General curiosity",
    "q_concern_areas": ["Jaw"],
    "q_concern_detail_1": ["Weak definition"],
    "q_procedure_openness": "Open to any options including surgical",
    "q_skin_type": "Not sure",
    "q_acne": "No",
    "q_aging_signs": "No",
    "q_skincare_routine": "No",
    "q_sunscreen_daily": "No",
    "q_hair_concern": "No",
    "q_facial_hair": "No",
    "q_lifestyle_habits": ["None of these"],
    "q_sleep_quality": "Good (7-9 hrs, restful)",
    "q_previous_procedures": ["None"],
}


class _FakeQuestionnaireRepository:
    """Minimal stand-in for `QuestionnaireRepository`, tracking created rows."""

    def __init__(self) -> None:
        self.created: list[QuestionnaireResponse] = []

    def create(
        self, user_id: uuid.UUID, responses: dict[str, Any], completed_at: datetime | None
    ) -> QuestionnaireResponse:
        response = QuestionnaireResponse(
            id=uuid.uuid4(), user_id=user_id, responses=responses, completed_at=completed_at
        )
        self.created.append(response)
        return response

    def get_by_id(self, response_id: uuid.UUID) -> QuestionnaireResponse | None:
        return next((r for r in self.created if r.id == response_id), None)


def _service() -> QuestionnaireService:
    return QuestionnaireService(_FakeQuestionnaireRepository())  # type: ignore[arg-type]


def test_a_complete_minimal_path_is_accepted_and_sets_completed_at() -> None:
    response = _service().submit_response(uuid.uuid4(), VALID_MINIMAL_RESPONSES, completed=True)

    assert response.completed_at is not None


def test_optional_questions_can_be_omitted_even_when_completed() -> None:
    """q_ethnicity and q_additional_context are optional (§3) — not required for completion."""
    responses = dict(VALID_MINIMAL_RESPONSES)
    assert "q_ethnicity" not in responses
    assert "q_additional_context" not in responses

    response = _service().submit_response(uuid.uuid4(), responses, completed=True)

    assert response.completed_at is not None


def test_missing_required_question_is_rejected_when_completed() -> None:
    responses = dict(VALID_MINIMAL_RESPONSES)
    del responses["q_skin_type"]

    with pytest.raises(ValidationError) as exc_info:
        _service().submit_response(uuid.uuid4(), responses, completed=True)

    assert exc_info.value.errors == [{"field": "q_skin_type", "code": "QUESTION_NOT_ANSWERED"}]


def test_blank_name_is_rejected_when_completed() -> None:
    responses = dict(VALID_MINIMAL_RESPONSES)
    responses["q_name"] = "   "

    with pytest.raises(ValidationError) as exc_info:
        _service().submit_response(uuid.uuid4(), responses, completed=True)

    assert exc_info.value.errors == [{"field": "q_name", "code": "QUESTION_NOT_ANSWERED"}]


def test_in_progress_save_does_not_require_full_completeness() -> None:
    response = _service().submit_response(uuid.uuid4(), {"q_gender": "Male"}, completed=False)

    assert response.completed_at is None


class TestShowIfSkips:
    def test_acne_severity_not_required_when_acne_is_no(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_acne"] = "No"
        assert "q_acne_severity" not in responses

        response = _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert response.completed_at is not None

    def test_acne_severity_required_when_acne_is_yes(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_acne"] = "Yes"

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors[0]["field"] == "q_acne_severity"

    def test_aging_signs_detail_required_only_when_aging_signs_is_yes(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_aging_signs"] = "Yes"

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors[0]["field"] == "q_aging_signs_detail"

    def test_hair_concern_detail_required_only_when_hair_concern_is_yes(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_hair_concern"] = "Yes"

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors[0]["field"] == "q_hair_concern_detail"

    def test_facial_hair_skipped_when_gender_is_female(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_gender"] = "Female"
        del responses["q_facial_hair"]

        response = _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert response.completed_at is not None

    @pytest.mark.parametrize("gender", ["Male", "Non-binary", "Prefer not to say"])
    def test_facial_hair_required_for_every_gender_except_female(self, gender: str) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_gender"] = gender
        del responses["q_facial_hair"]

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors[0]["field"] == "q_facial_hair"


class TestConcernDeepDive:
    def test_two_selected_areas_require_two_detail_questions(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_concern_areas"] = ["Jaw", "Nose"]
        responses["q_concern_detail_1"] = ["Weak definition"]
        # q_concern_detail_2 deliberately omitted

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors[0]["field"] == "q_concern_detail_2"

        responses["q_concern_detail_2"] = ["Bridge shape"]
        response = _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert response.completed_at is not None

    def test_three_selected_areas_require_three_detail_questions(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_concern_areas"] = ["Jaw", "Nose", "Ears"]
        responses["q_concern_detail_1"] = ["Weak definition"]
        responses["q_concern_detail_2"] = ["Bridge shape"]
        responses["q_concern_detail_3"] = ["Prominence"]

        response = _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert response.completed_at is not None

    def test_skin_selected_as_a_concern_needs_no_detail_question_for_that_slot(self) -> None:
        """§3 Section 3 design note: Skin is a prioritization flag only."""
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_concern_areas"] = ["Skin", "Jaw"]
        responses["q_concern_detail_1"] = []  # Skin slot: nothing to answer
        responses["q_concern_detail_2"] = ["Weak definition"]  # Jaw slot

        response = _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert response.completed_at is not None

    def test_concern_detail_option_must_belong_to_the_slots_resolved_area(self) -> None:
        """q_concern_detail_1 maps to Jaw here — a Hair-only option is invalid."""
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_concern_areas"] = ["Jaw"]
        responses["q_concern_detail_1"] = ["Thinning at crown"]  # a Hair option, not Jaw

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors == [{"field": "q_concern_detail_1", "code": "INVALID_OPTION"}]


class TestAnswerValidation:
    def test_invalid_single_select_option_is_rejected(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_skin_type"] = "Not a real option"

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors == [{"field": "q_skin_type", "code": "INVALID_OPTION"}]

    def test_invalid_multi_select_option_is_rejected(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_lifestyle_habits"] = ["Not a real option"]

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors == [{"field": "q_lifestyle_habits", "code": "INVALID_OPTION"}]

    def test_too_many_selections_on_concern_areas_is_rejected(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_concern_areas"] = ["Jaw", "Nose", "Ears", "Eyes"]
        responses["q_concern_detail_1"] = ["Weak definition"]
        responses["q_concern_detail_2"] = ["Bridge shape"]
        responses["q_concern_detail_3"] = ["Prominence"]

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors == [
            {"field": "q_concern_areas", "code": "TOO_MANY_SELECTIONS"}
        ]

    def test_additional_context_over_300_characters_is_rejected(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_additional_context"] = "x" * 301

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors == [{"field": "q_additional_context", "code": "TEXT_TOO_LONG"}]

    def test_additional_context_at_exactly_300_characters_is_accepted(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_additional_context"] = "x" * 300

        response = _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert response.completed_at is not None

    def test_wrong_shape_for_single_select_is_rejected(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_skin_type"] = ["Oily"]  # a list, not a string

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors == [{"field": "q_skin_type", "code": "INVALID_ANSWER_TYPE"}]

    def test_wrong_shape_for_multi_select_is_rejected(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_lifestyle_habits"] = "Smoker"  # a string, not a list

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors == [
            {"field": "q_lifestyle_habits", "code": "INVALID_ANSWER_TYPE"}
        ]

    def test_an_empty_required_checkbox_answer_counts_as_unanswered(self) -> None:
        responses = dict(VALID_MINIMAL_RESPONSES)
        responses["q_lifestyle_habits"] = []

        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(uuid.uuid4(), responses, completed=True)
        assert exc_info.value.errors == [
            {"field": "q_lifestyle_habits", "code": "QUESTION_NOT_ANSWERED"}
        ]

    def test_invalid_values_are_rejected_even_on_an_in_progress_save(self) -> None:
        """A partial save (completed=False) still shouldn't persist a malformed answer."""
        with pytest.raises(ValidationError) as exc_info:
            _service().submit_response(
                uuid.uuid4(), {"q_skin_type": "Not a real option"}, completed=False
            )
        assert exc_info.value.errors == [{"field": "q_skin_type", "code": "INVALID_OPTION"}]


def test_repeat_submission_creates_a_new_row_not_an_update() -> None:
    service = QuestionnaireService(_FakeQuestionnaireRepository())  # type: ignore[arg-type]
    user_id = uuid.uuid4()

    first = service.submit_response(user_id, {"q_gender": "Male"}, completed=False)
    second = service.submit_response(user_id, {"q_gender": "Female"}, completed=False)

    assert first.id != second.id


def test_owner_can_retrieve_their_response() -> None:
    repo = _FakeQuestionnaireRepository()
    service = QuestionnaireService(repo)  # type: ignore[arg-type]
    user_id = uuid.uuid4()
    created = service.submit_response(user_id, {"q_gender": "Male"}, completed=False)

    fetched = service.get_response(user_id, created.id)

    assert fetched.id == created.id


def test_non_owner_gets_forbidden() -> None:
    repo = _FakeQuestionnaireRepository()
    service = QuestionnaireService(repo)  # type: ignore[arg-type]
    owner_id = uuid.uuid4()
    created = service.submit_response(owner_id, {"q_gender": "Male"}, completed=False)

    with pytest.raises(ForbiddenError):
        service.get_response(uuid.uuid4(), created.id)


def test_missing_response_gets_not_found() -> None:
    service = _service()

    with pytest.raises(NotFoundError):
        service.get_response(uuid.uuid4(), uuid.uuid4())
