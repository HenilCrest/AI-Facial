"""Tests for the questionnaire definition/config (TASK-6.1),
per `docs/ONBOARDING_QUESTIONNAIRE_SPEC.md`."""

import pytest

from app.modules.questionnaire.config import (
    SECTION_ORDER,
    QuestionDefinition,
    QuestionnaireConfigError,
    _validate,
    get_first_question_id,
    get_questionnaire_definition,
    get_questions_by_id,
)


def test_definition_has_a_version_field_and_24_questions() -> None:
    definition = get_questionnaire_definition()

    assert definition["version"] == "2.1"
    assert len(definition["questions"]) == 24


def test_every_question_id_is_unique() -> None:
    definition = get_questionnaire_definition()

    ids = [question["id"] for question in definition["questions"]]
    assert len(ids) == len(set(ids))


def test_every_next_target_resolves_to_a_known_question_id() -> None:
    questions_by_id = get_questions_by_id()

    for question in questions_by_id.values():
        for target in question["next"].values():
            assert target in questions_by_id


def test_every_show_if_question_reference_resolves_to_a_known_question_id() -> None:
    questions_by_id = get_questions_by_id()

    for question in questions_by_id.values():
        for condition in question.get("show_if", []):
            referenced = condition.get("question")
            if referenced is not None:
                assert referenced in questions_by_id


def test_first_question_id_is_name() -> None:
    assert get_first_question_id() == "q_name"


def test_name_question_is_required_text_with_max_length() -> None:
    questions_by_id = get_questions_by_id()

    question = questions_by_id["q_name"]
    assert question["type"] == "text"
    assert question["required"] is True
    assert question["max_length"] == 80


def test_last_question_is_terminal() -> None:
    definition = get_questionnaire_definition()

    assert definition["questions"][-1]["id"] == "q_additional_context"
    assert definition["questions"][-1]["next"] == {}


def test_every_question_belongs_to_a_declared_section() -> None:
    definition = get_questionnaire_definition()

    for question in definition["questions"]:
        assert question["section"] in SECTION_ORDER


def test_concern_areas_offers_all_11_feature_areas_capped_at_3() -> None:
    questions_by_id = get_questions_by_id()

    concern_areas = questions_by_id["q_concern_areas"]
    assert len(concern_areas["options"]) == 11
    assert concern_areas["max_selections"] == 3


def test_concern_detail_slots_have_dynamic_options_and_no_static_options() -> None:
    questions_by_id = get_questions_by_id()

    for slot_index, qid in enumerate(
        ["q_concern_detail_1", "q_concern_detail_2", "q_concern_detail_3"]
    ):
        question = questions_by_id[qid]
        assert question["options"] == []
        assert question["area_slot_index"] == slot_index
        assert "Skin" not in question["options_by_area"]


def test_additional_context_is_text_type_and_optional_with_a_max_length() -> None:
    questions_by_id = get_questions_by_id()

    question = questions_by_id["q_additional_context"]
    assert question["type"] == "text"
    assert question["required"] is False
    assert question["max_length"] == 300


def test_validate_rejects_a_dangling_branch_target() -> None:
    bad: list[QuestionDefinition] = [
        {
            "id": "q_only",
            "type": "single_select",
            "text": "Only question",
            "options": ["A"],
            "next": {"A": "q_nonexistent"},
            "section": "About You",
            "required": True,
        }
    ]

    with pytest.raises(QuestionnaireConfigError):
        _validate(bad)


def test_validate_rejects_duplicate_question_ids() -> None:
    bad: list[QuestionDefinition] = [
        {
            "id": "q_dup",
            "type": "single_select",
            "text": "First",
            "options": [],
            "next": {},
            "section": "About You",
            "required": True,
        },
        {
            "id": "q_dup",
            "type": "single_select",
            "text": "Second",
            "options": [],
            "next": {},
            "section": "About You",
            "required": True,
        },
    ]

    with pytest.raises(QuestionnaireConfigError):
        _validate(bad)


def test_validate_rejects_an_empty_question_set() -> None:
    with pytest.raises(QuestionnaireConfigError):
        _validate([])


def test_validate_rejects_a_show_if_referencing_an_unknown_question() -> None:
    bad: list[QuestionDefinition] = [
        {
            "id": "q_only",
            "type": "single_select",
            "text": "Only question",
            "options": ["A"],
            "next": {},
            "section": "About You",
            "required": True,
            "show_if": [{"kind": "equals", "question": "q_ghost", "value": "A"}],
        }
    ]

    with pytest.raises(QuestionnaireConfigError):
        _validate(bad)


def test_validate_accepts_the_real_definition() -> None:
    _validate(get_questionnaire_definition()["questions"])  # does not raise
