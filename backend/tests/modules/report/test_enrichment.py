"""Unit tests for report content enrichment (`report/enrichment.py`),
Ollama-only (Gemini removed 2026-07-30) — a single `SupportsGenerate`
client, not a cascade.
"""

import json

import pytest

from app.modules.report.enrichment import (
    EnrichmentError,
    InvalidEnrichmentResponseError,
    _build_prompt,
    _validate_response,
    enrich_analysis_content,
)

_FEATURE_KEYS = [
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
]


def _valid_response_json(**overrides: object) -> str:
    body: dict[str, object] = {key: {"summary": f"{key} summary."} for key in _FEATURE_KEYS}
    for key, value in overrides.items():
        body[key] = value
    return json.dumps(body)


class _FakeClient:
    """A minimal `SupportsGenerate` stand-in — a fixed response, or a
    sequence of responses/exceptions consumed one per call."""

    def __init__(self, responses: list[object]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def generate(self, prompt_text: str) -> str:
        self.calls += 1
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        assert isinstance(response, str)
        return response


class TestBuildPrompt:
    def test_includes_every_feature_area_key(self) -> None:
        prompt = _build_prompt({}, None, {})

        for key in _FEATURE_KEYS:
            assert key in prompt

    def test_includes_the_existing_summary_for_grounding(self) -> None:
        prompt = _build_prompt({"hair": {"summary": "distinctive existing summary text"}}, None, {})

        assert "distinctive existing summary text" in prompt

    def test_handles_missing_measurements_and_questionnaire_gracefully(self) -> None:
        prompt = _build_prompt({}, None, {})

        assert "(not available)" in prompt
        assert "(no questionnaire context provided)" in prompt


class TestValidateResponse:
    def test_accepts_a_well_formed_response(self) -> None:
        result = _validate_response(_valid_response_json())

        assert set(result.keys()) == set(_FEATURE_KEYS)

    def test_rejects_non_json(self) -> None:
        with pytest.raises(InvalidEnrichmentResponseError):
            _validate_response("not json")

    def test_rejects_a_non_object_top_level_value(self) -> None:
        with pytest.raises(InvalidEnrichmentResponseError):
            _validate_response("[1, 2, 3]")

    def test_rejects_a_response_missing_a_required_feature_area(self) -> None:
        body = {key: {"summary": "x"} for key in _FEATURE_KEYS if key != "hair"}
        with pytest.raises(InvalidEnrichmentResponseError):
            _validate_response(json.dumps(body))

    def test_rejects_a_feature_area_with_an_empty_summary(self) -> None:
        with pytest.raises(InvalidEnrichmentResponseError):
            _validate_response(_valid_response_json(hair={"summary": ""}))

    def test_accepts_extra_optional_fields_alongside_summary(self) -> None:
        result = _validate_response(
            _valid_response_json(
                skin={
                    "summary": "x",
                    "observations": "long form text",
                    "strengths": "y",
                    "recommendations": ["a", "b"],
                    "confidence": "Based on visible indicators",
                }
            )
        )

        assert result["skin"]["observations"] == "long form text"
        assert result["skin"]["recommendations"] == ["a", "b"]


class TestEnrichAnalysisContent:
    def test_returns_enriched_content_on_success(self) -> None:
        client = _FakeClient([_valid_response_json()])

        result = enrich_analysis_content(client, {"hair": {"summary": "x"}}, None, {})

        assert result is not None
        assert set(result.keys()) == set(_FEATURE_KEYS)
        assert client.calls == 1

    def test_returns_none_when_both_attempts_fail(self) -> None:
        client = _FakeClient(["not valid json", "still not valid json"])

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is None
        assert client.calls == 2  # initial attempt + exactly one retry

    def test_recovers_on_the_retry_after_an_initial_failure(self) -> None:
        client = _FakeClient(["not valid json", _valid_response_json()])

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is not None
        assert client.calls == 2

    def test_never_raises_even_on_repeated_malformed_responses(self) -> None:
        client = _FakeClient(["not valid json", "not valid json"])

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is None

    def test_normalizes_the_clients_own_exception_family(self) -> None:
        """`_attempt_with` must catch whatever exception family the
        generator raises (e.g. `LLMClient` raises `llm_client.LLMError`
        subclasses, not `EnrichmentError`) — this stand-in raises a plain
        `RuntimeError` to prove no exception type is special-cased."""
        client = _FakeClient([RuntimeError("connection refused"), _valid_response_json()])

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is not None
        assert client.calls == 2

    def test_no_client_means_enrichment_is_skipped_without_error(self) -> None:
        result = enrich_analysis_content(None, {"hair": {"summary": "x"}}, None, {})

        assert result is None

    def test_failure_never_raises_enrichment_error_to_the_caller(self) -> None:
        client = _FakeClient([EnrichmentError("boom"), EnrichmentError("boom again")])

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is None
