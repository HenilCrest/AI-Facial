"""Unit tests for Gemini-based report content enrichment (`report/enrichment.py`).

External calls are always mocked, never live (`CODING_STANDARDS.md` §15) —
`httpx.post` is monkeypatched to a stub, mirroring
`tests/modules/analysis/ai/test_llm_client.py`'s pattern for the same reason.
"""

import json

import httpx
import pytest

from app.modules.report.enrichment import (
    EnrichmentError,
    GeminiClient,
    GeminiTimeoutError,
    GeminiUnavailableError,
    InvalidEnrichmentResponseError,
    _build_prompt,
    _validate_response,
    enrich_analysis_content,
)

API_KEY = "test-key-not-a-real-secret"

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
    body = {key: {"summary": f"{key} summary."} for key in _FEATURE_KEYS}
    for key, value in overrides.items():
        body[key] = value
    return json.dumps(body)


def _gemini_response_envelope(text: str) -> dict:
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


def _patch_post(monkeypatch: pytest.MonkeyPatch, handler) -> None:
    def fake_post(url: str, params: dict, json: dict, timeout: float) -> httpx.Response:
        return handler(url, params, json, timeout)

    monkeypatch.setattr(httpx, "post", fake_post)


class TestGeminiClientGenerate:
    def test_returns_the_candidate_text_on_success(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url, params, json_body, timeout):
            assert url.endswith(":generateContent")
            assert params["key"] == API_KEY
            assert json_body["contents"][0]["parts"][0]["text"] == "hello"
            return httpx.Response(200, json=_gemini_response_envelope("some text"))

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        assert client.generate("hello") == "some text"

    def test_sends_the_configured_model_in_the_url(self, monkeypatch: pytest.MonkeyPatch) -> None:
        captured = {}

        def handler(url, params, json_body, timeout):
            captured["url"] = url
            return httpx.Response(200, json=_gemini_response_envelope("{}"))

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY, model="custom-model")

        client.generate("hello")

        assert "custom-model" in captured["url"]

    def test_timeout_raises_gemini_timeout_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url, params, json_body, timeout):
            raise httpx.ReadTimeout("timed out", request=httpx.Request("POST", url))

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        with pytest.raises(GeminiTimeoutError):
            client.generate("hello")

    def test_connection_failure_raises_gemini_unavailable_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def handler(url, params, json_body, timeout):
            raise httpx.ConnectError("connection refused", request=httpx.Request("POST", url))

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        with pytest.raises(GeminiUnavailableError):
            client.generate("hello")

    def test_non_200_status_raises_enrichment_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url, params, json_body, timeout):
            return httpx.Response(403, json={"error": "invalid API key"})

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        with pytest.raises(EnrichmentError):
            client.generate("hello")

    def test_missing_candidates_raises_enrichment_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def handler(url, params, json_body, timeout):
            return httpx.Response(200, json={"unexpected": "shape"})

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        with pytest.raises(EnrichmentError):
            client.generate("hello")

    def test_non_json_body_raises_enrichment_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url, params, json_body, timeout):
            return httpx.Response(200, content=b"not json")

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        with pytest.raises(EnrichmentError):
            client.generate("hello")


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
    def test_returns_enriched_content_on_success(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url, params, json_body, timeout):
            return httpx.Response(200, json=_gemini_response_envelope(_valid_response_json()))

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        result = enrich_analysis_content(client, {"hair": {"summary": "x"}}, None, {})

        assert result is not None
        assert set(result.keys()) == set(_FEATURE_KEYS)

    def test_returns_none_when_both_attempts_fail(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls = {"count": 0}

        def handler(url, params, json_body, timeout):
            calls["count"] += 1
            return httpx.Response(500, json={"error": "internal"})

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is None
        assert calls["count"] == 2  # initial attempt + exactly one retry

    def test_recovers_on_the_retry_after_an_initial_failure(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls = {"count": 0}

        def handler(url, params, json_body, timeout):
            calls["count"] += 1
            if calls["count"] == 1:
                return httpx.Response(500, json={"error": "internal"})
            return httpx.Response(200, json=_gemini_response_envelope(_valid_response_json()))

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is not None
        assert calls["count"] == 2

    def test_never_raises_even_on_repeated_malformed_responses(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def handler(url, params, json_body, timeout):
            return httpx.Response(200, json=_gemini_response_envelope("not valid json"))

        _patch_post(monkeypatch, handler)
        client = GeminiClient(API_KEY)

        result = enrich_analysis_content(
            client, {"hair": {"summary": "x"}}, None, {}, sleep=lambda _seconds: None
        )

        assert result is None
