"""Unit tests for the LLM runtime client (TASK-8.6).

`CODING_STANDARDS.md` §15 / `TESTING_PLAN.md`: external calls must be
mocked, never live — `httpx.post` is monkeypatched to a stub transport
rather than hitting a real (or absent) Ollama instance.
"""

from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.modules.analysis.ai.llm_client import (
    LLMClient,
    LLMError,
    LLMTimeoutError,
    LLMUnavailableError,
)

RUNTIME_URL = "http://localhost:11434"

_Handler = Callable[[str, dict[str, Any], float], httpx.Response]


def _patch_post(monkeypatch: pytest.MonkeyPatch, handler: _Handler) -> None:
    def fake_post(url: str, json: dict[str, Any], timeout: float) -> httpx.Response:
        return handler(url, json, timeout)

    monkeypatch.setattr(httpx, "post", fake_post)


class TestGenerate:
    def test_returns_the_response_text_on_success(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url: str, json_body: dict[str, Any], timeout: float) -> httpx.Response:
            assert url == f"{RUNTIME_URL}/api/generate"
            assert json_body["prompt"] == "hello"
            assert json_body["stream"] is False
            assert json_body["options"]["num_predict"] == 400
            assert json_body["options"]["temperature"] == 0.3
            assert json_body["keep_alive"] == "10m"
            return httpx.Response(200, json={"response": '{"hair": {"summary": "..."}}'})

        _patch_post(monkeypatch, handler)
        client = LLMClient(RUNTIME_URL)

        result = client.generate("hello")

        assert result == '{"hair": {"summary": "..."}}'

    def test_sends_the_configured_model_name(self, monkeypatch: pytest.MonkeyPatch) -> None:
        captured = {}

        def handler(url: str, json_body: dict[str, Any], timeout: float) -> httpx.Response:
            captured["model"] = json_body["model"]
            return httpx.Response(200, json={"response": "{}"})

        _patch_post(monkeypatch, handler)
        client = LLMClient(RUNTIME_URL, model="custom-model")

        client.generate("hello")

        assert captured["model"] == "custom-model"

    def test_timeout_raises_llm_timeout_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url: str, json_body: dict[str, Any], timeout: float) -> httpx.Response:
            raise httpx.ReadTimeout("timed out", request=httpx.Request("POST", url))

        _patch_post(monkeypatch, handler)
        client = LLMClient(RUNTIME_URL)

        with pytest.raises(LLMTimeoutError):
            client.generate("hello")

    def test_connection_failure_raises_llm_unavailable_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def handler(url: str, json_body: dict[str, Any], timeout: float) -> httpx.Response:
            raise httpx.ConnectError("connection refused", request=httpx.Request("POST", url))

        _patch_post(monkeypatch, handler)
        client = LLMClient(RUNTIME_URL)

        with pytest.raises(LLMUnavailableError):
            client.generate("hello")

    def test_non_200_status_raises_llm_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url: str, json_body: dict[str, Any], timeout: float) -> httpx.Response:
            return httpx.Response(500, json={"error": "internal error"})

        _patch_post(monkeypatch, handler)
        client = LLMClient(RUNTIME_URL)

        with pytest.raises(LLMError):
            client.generate("hello")

    def test_missing_response_field_raises_llm_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url: str, json_body: dict[str, Any], timeout: float) -> httpx.Response:
            return httpx.Response(200, json={"unexpected": "shape"})

        _patch_post(monkeypatch, handler)
        client = LLMClient(RUNTIME_URL)

        with pytest.raises(LLMError):
            client.generate("hello")

    def test_non_json_body_raises_llm_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(url: str, json_body: dict[str, Any], timeout: float) -> httpx.Response:
            return httpx.Response(200, content=b"not json")

        _patch_post(monkeypatch, handler)
        client = LLMClient(RUNTIME_URL)

        with pytest.raises(LLMError):
            client.generate("hello")
