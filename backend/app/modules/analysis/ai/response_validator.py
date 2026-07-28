"""Validates raw LLM output against the structured analysis schema (TASK-8.7).

"Never trust LLM output" (`CLAUDE.md` §13/`TESTING_PLAN.md`) — every
response is treated as untrusted input until it passes the structural
checks here: valid JSON, an object, all 11 feature areas present, each
mapping to an object with a non-empty `summary` string. A response
failing any of these is rejected outright, never silently persisted or
partially accepted.
"""

import json
from typing import Any

from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS


class InvalidLLMResponseError(Exception):
    """Raised when raw LLM output fails schema validation."""


def validate_response(raw_text: str) -> dict[str, Any]:
    """Parse and validate `raw_text` against the structured analysis schema.

    Args:
        raw_text: The LLM's raw text response (`llm_client.generate`'s output).

    Returns:
        The parsed, validated analysis content — safe to persist as
        `facial_analyses.analysis_content`.

    Raises:
        InvalidLLMResponseError: `raw_text` isn't valid JSON, isn't a JSON
            object, is missing a required feature area, or a feature
            area's value isn't `{"summary": <non-empty string>, ...}`.
    """
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise InvalidLLMResponseError("LLM response is not valid JSON.") from exc

    if not isinstance(parsed, dict):
        raise InvalidLLMResponseError("LLM response is not a JSON object.")

    missing = [key for key in REQUIRED_FEATURE_KEYS if key not in parsed]
    if missing:
        raise InvalidLLMResponseError(
            f"LLM response is missing required feature area(s): {missing}."
        )

    for key in REQUIRED_FEATURE_KEYS:
        area_value = parsed[key]
        if not isinstance(area_value, dict):
            raise InvalidLLMResponseError(f"Feature area '{key}' is not an object.")
        summary = area_value.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            raise InvalidLLMResponseError(
                f"Feature area '{key}' is missing a non-empty 'summary' field."
            )

    return parsed
