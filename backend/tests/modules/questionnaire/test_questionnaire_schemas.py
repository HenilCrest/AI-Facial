"""Tests for questionnaire Pydantic schemas (TASK-6.3)."""

import pytest
from pydantic import ValidationError

from app.modules.questionnaire.schemas import QuestionnaireResponseCreateSchema


def test_accepts_a_non_empty_responses_object() -> None:
    schema = QuestionnaireResponseCreateSchema(responses={"q_skin_concerns": "Aging"})

    assert schema.responses == {"q_skin_concerns": "Aging"}
    assert schema.completed is False


def test_completed_defaults_to_false() -> None:
    schema = QuestionnaireResponseCreateSchema(responses={"q_skin_concerns": "Aging"})

    assert schema.completed is False


def test_completed_can_be_set_true() -> None:
    schema = QuestionnaireResponseCreateSchema(
        responses={"q_skin_concerns": "Aging"}, completed=True
    )

    assert schema.completed is True


def test_rejects_an_empty_responses_object() -> None:
    with pytest.raises(ValidationError):
        QuestionnaireResponseCreateSchema(responses={})


def test_rejects_a_missing_responses_field() -> None:
    with pytest.raises(ValidationError):
        QuestionnaireResponseCreateSchema()  # type: ignore[call-arg]
