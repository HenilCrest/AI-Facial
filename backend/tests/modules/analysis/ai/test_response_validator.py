"""Unit tests for LLM response schema validation (TASK-8.7)."""

import json
from typing import Any

import pytest

from app.modules.analysis.ai.response_validator import (
    InvalidLLMResponseError,
    validate_response,
)
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS


def _valid_response_dict() -> dict[str, Any]:
    return {key: {"summary": f"Analysis of {key}."} for key in REQUIRED_FEATURE_KEYS}


class TestValidateResponse:
    def test_accepts_a_fully_valid_response(self) -> None:
        raw = json.dumps(_valid_response_dict())

        result = validate_response(raw)

        assert set(result.keys()) >= set(REQUIRED_FEATURE_KEYS)

    def test_requires_all_eleven_feature_areas(self) -> None:
        assert len(REQUIRED_FEATURE_KEYS) == 11
        assert set(REQUIRED_FEATURE_KEYS) == {
            "hair",
            "brows",
            "eyes",
            "nose",
            "cheeks",
            "jaw",
            "lips",
            "chin",
            "skin",
            "neck",
            "ears",
        }

    def test_rejects_non_json_text(self) -> None:
        with pytest.raises(InvalidLLMResponseError):
            validate_response("this is not json")

    def test_rejects_a_json_array(self) -> None:
        with pytest.raises(InvalidLLMResponseError):
            validate_response(json.dumps([1, 2, 3]))

    def test_rejects_a_response_missing_a_feature_area(self) -> None:
        payload = _valid_response_dict()
        del payload["hair"]

        with pytest.raises(InvalidLLMResponseError):
            validate_response(json.dumps(payload))

    def test_rejects_a_feature_area_that_is_not_an_object(self) -> None:
        payload = _valid_response_dict()
        payload["hair"] = "not an object"

        with pytest.raises(InvalidLLMResponseError):
            validate_response(json.dumps(payload))

    def test_rejects_a_feature_area_missing_summary(self) -> None:
        payload = _valid_response_dict()
        payload["hair"] = {"not_summary": "x"}

        with pytest.raises(InvalidLLMResponseError):
            validate_response(json.dumps(payload))

    def test_rejects_an_empty_summary(self) -> None:
        payload = _valid_response_dict()
        payload["hair"] = {"summary": "   "}

        with pytest.raises(InvalidLLMResponseError):
            validate_response(json.dumps(payload))

    def test_rejects_a_summary_that_is_not_a_string(self) -> None:
        payload = _valid_response_dict()
        payload["hair"] = {"summary": 123}

        with pytest.raises(InvalidLLMResponseError):
            validate_response(json.dumps(payload))

    def test_extra_fields_are_passed_through(self) -> None:
        payload = _valid_response_dict()
        payload["hair"]["confidence"] = 0.9
        payload["extra_top_level_key"] = "ignored but not rejected"

        result = validate_response(json.dumps(payload))

        assert result["hair"]["confidence"] == 0.9
