"""Pydantic schemas for the questionnaire module (TASK-6.3).

Covers the definition response (`GET /api/v1/questionnaire`, §8.1), the
response-submission request/response (`POST /api/v1/questionnaire/responses`,
§8.2), and the response-detail read (`GET /api/v1/questionnaire/responses/{id}`,
§8.3) — matching `API_SPEC.md`'s documented shapes field-for-field.
"""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BranchConditionSchema(BaseModel):
    """One `show_if` predicate (`config.py`'s `BranchCondition`)."""

    kind: Literal["equals", "not_equals", "concern_detail_slot"]
    question: str | None = None
    value: str | None = None
    slot_index: int | None = None


class QuestionSchema(BaseModel):
    """A single questionnaire question, as served by `GET /api/v1/questionnaire`.

    `show_if`/`max_selections`/`max_length`/`options_by_area`/`area_slot_index`
    are optional, present only on questions that need them — see `config.py`'s
    module docstring for what each means and why they exist beyond the single
    `API_SPEC.md` §8.1 illustrative example.
    """

    id: str
    type: Literal["single_select", "multi_select", "text"]
    text: str
    options: list[str]
    next: dict[str, str]
    section: str
    required: bool
    show_if: list[BranchConditionSchema] | None = None
    max_selections: int | None = None
    max_length: int | None = None
    options_by_area: dict[str, list[str]] | None = None
    area_slot_index: int | None = None


class QuestionnaireDefinitionSchema(BaseModel):
    """The full versioned questionnaire definition (`API_SPEC.md` §8.1)."""

    version: str
    questions: list[QuestionSchema]


class QuestionnaireResponseCreateSchema(BaseModel):
    """Request body for `POST /api/v1/questionnaire/responses` (§8.2)."""

    responses: dict[str, Any]
    completed: bool = False

    @field_validator("responses")
    @classmethod
    def _responses_must_be_non_empty(cls, value: dict[str, Any]) -> dict[str, Any]:
        """Mirrors the DB check constraint (`DATABASE.md` §5.2) at the API boundary."""
        if not value:
            raise ValueError("responses must be a non-empty object.")
        return value


class QuestionnaireResponseCreatedSchema(BaseModel):
    """`201` response body for a newly saved response set (§8.2)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    completed_at: datetime | None
    created_at: datetime


class QuestionnaireResponseDetailSchema(BaseModel):
    """`200` response body for a retrieved response set (§8.3)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    responses: dict[str, Any] = Field(default_factory=dict)
    completed_at: datetime | None
    created_at: datetime
