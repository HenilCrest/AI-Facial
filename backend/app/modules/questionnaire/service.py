"""Questionnaire business logic (TASK-6.5): definition access plus the
validation rules from `docs/ONBOARDING_QUESTIONNAIRE_SPEC.md` that gate
`completed_at` and reject malformed answers.

`ARCHITECTURE.md` §10: "Server-side validation blocks progression to
upload" — a `completed: true` submission must actually have answered every
question its own answers led it into (respecting `show_if` skips), and every
answer actually submitted must be shape/option-valid — never trust a
client-computed branch path or a client-enforced max-length/max-selections
limit (`CLAUDE.md` §9).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.core.responses import ApiErrorDetail
from app.db.models.questionnaire_response import QuestionnaireResponse
from app.modules.questionnaire.config import (
    BranchCondition,
    QuestionDefinition,
    QuestionnaireDefinition,
    get_questionnaire_definition,
)
from app.modules.questionnaire.repository import QuestionnaireRepository

_ERROR_MESSAGES: dict[str, str] = {
    "QUESTION_NOT_ANSWERED": (
        "Please answer every question on your path through the questionnaire " "before submitting."
    ),
    "INVALID_OPTION": "One of your answers isn't a valid option for that question.",
    "INVALID_ANSWER_TYPE": "One of your answers is in an unexpected format.",
    "TOO_MANY_SELECTIONS": "You selected more options than allowed for that question.",
    "TEXT_TOO_LONG": "Your answer is longer than the allowed limit for that question.",
}


class QuestionnaireService:
    """Business logic for the branching onboarding questionnaire."""

    def __init__(self, repository: QuestionnaireRepository) -> None:
        self._repository = repository

    def get_definition(self) -> QuestionnaireDefinition:
        """Return the current versioned questionnaire definition (§8.1)."""
        return get_questionnaire_definition()

    def submit_response(
        self,
        user_id: uuid.UUID,
        responses: dict[str, Any],
        completed: bool,
    ) -> QuestionnaireResponse:
        """Validate and persist a new response set (§8.2).

        Always creates a new row — a resubmission is never an update to a
        prior one (`API_SPEC.md` §8.2 Business Rules).
        """
        error = self._validate_responses(responses, completed)
        if error is not None:
            raise ValidationError(_ERROR_MESSAGES[error["code"]], errors=[error])

        completed_at = datetime.now(UTC) if completed else None
        return self._repository.create(user_id, responses, completed_at)

    def get_response(self, user_id: uuid.UUID, response_id: uuid.UUID) -> QuestionnaireResponse:
        """Fetch a response set the caller owns (§8.3).

        Raises `NotFoundError` (`404`) when the row doesn't exist at all, and
        `ForbiddenError` (`403`) when it exists but belongs to someone else —
        `API_SPEC.md` §8.3 documents both as distinct status codes for this
        endpoint (unlike the stricter no-existence-leakage rule elsewhere in
        `CLAUDE.md` §14, which does not apply here since the spec is explicit).
        """
        response = self._repository.get_by_id(response_id)
        if response is None:
            raise NotFoundError("No questionnaire response was found with that id.")
        if response.user_id != user_id:
            raise ForbiddenError("You do not have access to this questionnaire response.")
        return response

    def _validate_responses(
        self, responses: dict[str, Any], completed: bool
    ) -> ApiErrorDetail | None:
        """Return the first validation problem found, or `None` if `responses` is clean.

        The 23-question flow is a fixed sequence (`config.py`'s module
        docstring) with `show_if`-gated skips, so a single left-to-right pass
        over the definition both (a) confirms every *shown, required*
        question was answered — only enforced when `completed` — and (b)
        validates the shape/options/limits of whatever *was* submitted,
        regardless of `completed`, since a partial (resumable) save still
        shouldn't persist a malformed answer.
        """
        questions = get_questionnaire_definition()["questions"]

        for question in questions:
            qid = question["id"]
            answer = responses.get(qid)
            is_present = answer is not None and not (isinstance(answer, list) and not answer)
            # Required text answers must be non-blank after trim (e.g. `q_name`).
            if isinstance(answer, str) and not answer.strip():
                is_present = False

            if not is_present:
                if completed and question["required"] and _is_shown(question, responses):
                    return {"field": qid, "code": "QUESTION_NOT_ANSWERED"}
                continue

            error = _validate_answer_value(question, answer, responses)
            if error is not None:
                return error

        return None


def _is_shown(question: QuestionDefinition, responses: dict[str, Any]) -> bool:
    """A question with no `show_if` is always shown; otherwise every condition must hold."""
    conditions = question.get("show_if")
    if not conditions:
        return True
    return all(_evaluate_condition(condition, responses) for condition in conditions)


def _evaluate_condition(condition: BranchCondition, responses: dict[str, Any]) -> bool:
    kind = condition["kind"]
    if kind == "equals":
        return responses.get(condition["question"]) == condition["value"]
    if kind == "not_equals":
        return responses.get(condition["question"]) != condition["value"]
    if kind == "concern_detail_slot":
        area = _resolve_concern_area(responses, condition["slot_index"])
        return area is not None and area != "Skin"
    raise AssertionError(f"Unknown show_if kind: {kind!r}")  # pragma: no cover


def _resolve_concern_area(responses: dict[str, Any], slot_index: int) -> str | None:
    """Return the area at `slot_index` (0-based) of `q_concern_areas`'s selections."""
    areas = responses.get("q_concern_areas")
    if not isinstance(areas, list) or slot_index >= len(areas):
        return None
    area = areas[slot_index]
    return area if isinstance(area, str) else None


def _effective_options(question: QuestionDefinition, responses: dict[str, Any]) -> list[str]:
    """Resolve a question's valid option set — dynamic (per selected concern
    area) for `q_concern_detail_1..3`, static otherwise."""
    options_by_area = question.get("options_by_area")
    if options_by_area is None:
        return question["options"]
    area = _resolve_concern_area(responses, question["area_slot_index"])
    return options_by_area.get(area, []) if area is not None else []


def _validate_answer_value(
    question: QuestionDefinition, answer: Any, responses: dict[str, Any]
) -> ApiErrorDetail | None:
    """Validate one submitted answer's shape, option membership, and limits."""
    qid = question["id"]
    qtype = question["type"]

    if qtype == "text":
        if not isinstance(answer, str):
            return {"field": qid, "code": "INVALID_ANSWER_TYPE"}
        if "\x00" in answer:
            # PostgreSQL's JSONB type cannot represent a NUL byte and rejects the
            # INSERT with `UntranslatableCharacter` — which, without this
            # guard, escapes the service layer as an unhandled `DataError`
            # and reaches the client as an opaque `500`. Caught here so it
            # is a normal, documented `422` like every other bad answer
            # (`ARCHITECTURE.md` §9 server-side validation, `CLAUDE.md` §15
            # "graceful, specific failures"). Found by TASK-12.6's security
            # pass; see `tests/security/test_input_validation_edge_cases.py`.
            return {"field": qid, "code": "INVALID_ANSWER_TYPE"}
        max_length = question.get("max_length")
        if max_length is not None and len(answer.strip()) > max_length:
            return {"field": qid, "code": "TEXT_TOO_LONG"}
        return None

    effective_options = _effective_options(question, responses)

    if qtype == "single_select":
        if not isinstance(answer, str):
            return {"field": qid, "code": "INVALID_ANSWER_TYPE"}
        if answer not in effective_options:
            return {"field": qid, "code": "INVALID_OPTION"}
        return None

    # multi_select
    if not isinstance(answer, list) or not all(isinstance(item, str) for item in answer):
        return {"field": qid, "code": "INVALID_ANSWER_TYPE"}
    if any(item not in effective_options for item in answer):
        return {"field": qid, "code": "INVALID_OPTION"}
    max_selections = question.get("max_selections")
    if max_selections is not None and len(answer) > max_selections:
        return {"field": qid, "code": "TOO_MANY_SELECTIONS"}
    return None
