"""Unit tests for the optional hosted-API LLM client
(`analysis/ai/hosted_llm_client.py`).

External calls are mocked, never live — `httpx.post` is monkeypatched to a
stub transport, matching `test_llm_client.py`'s convention.
"""

from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.modules.analysis.ai.hosted_llm_client import HostedLLMClient
from app.modules.analysis.ai.llm_client import LLMError, LLMTimeoutError, LLMUnavailableError

BASE_URL = "https://api.deepseek.com"

_Handler = Callable[[str, dict[str, Any], dict[str, str], float], httpx.Response]


def _patch_post(monkeypatch: pytest.MonkeyPatch, handler: _Handler) -> None:
    def fake_post(
        url: str, headers: dict[str, str], json: dict[str, Any], timeout: float
    ) -> httpx.Response:
        return handler(url, json, headers, timeout)

    monkeypatch.setattr(httpx, "post", fake_post)


def _client(**overrides: object) -> HostedLLMClient:
    base: dict[str, object] = {
        "api_key": "sk-test-key",
        "base_url": BASE_URL,
        "model": "deepseek-chat",
    }
    base.update(overrides)
    return HostedLLMClient(**base)  # type: ignore[arg-type]


class TestGenerate:
    def test_returns_the_response_text_on_success(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(
            url: str, body: dict[str, Any], headers: dict[str, str], timeout: float
        ) -> httpx.Response:
            assert url == f"{BASE_URL}/chat/completions"
            assert body["messages"] == [{"role": "user", "content": "hello"}]
            assert body["stream"] is False
            return httpx.Response(
                200, json={"choices": [{"message": {"content": "generated narrative"}}]}
            )

        _patch_post(monkeypatch, handler)
        client = _client()

        result = client.generate("hello")

        assert result == "generated narrative"

    def test_sends_the_bearer_token_and_configured_model(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured = {}

        def handler(
            url: str, body: dict[str, Any], headers: dict[str, str], timeout: float
        ) -> httpx.Response:
            captured["authorization"] = headers["Authorization"]
            captured["model"] = body["model"]
            return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

        _patch_post(monkeypatch, handler)
        client = _client(api_key="sk-my-secret", model="custom-model")

        client.generate("hello")

        assert captured["authorization"] == "Bearer sk-my-secret"
        assert captured["model"] == "custom-model"

    def test_strips_trailing_slash_from_base_url(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(
            url: str, body: dict[str, Any], headers: dict[str, str], timeout: float
        ) -> httpx.Response:
            assert url == f"{BASE_URL}/chat/completions"
            return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

        _patch_post(monkeypatch, handler)
        client = _client(base_url=f"{BASE_URL}/")

        client.generate("hello")

    def test_timeout_raises_llm_timeout_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(
            url: str, body: dict[str, Any], headers: dict[str, str], timeout: float
        ) -> httpx.Response:
            raise httpx.TimeoutException("timed out")

        _patch_post(monkeypatch, handler)

        with pytest.raises(LLMTimeoutError):
            _client().generate("hello")

    def test_connection_failure_raises_llm_unavailable_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def handler(
            url: str, body: dict[str, Any], headers: dict[str, str], timeout: float
        ) -> httpx.Response:
            raise httpx.ConnectError("connection refused")

        _patch_post(monkeypatch, handler)

        with pytest.raises(LLMUnavailableError):
            _client().generate("hello")

    def test_non_200_status_raises_llm_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(
            url: str, body: dict[str, Any], headers: dict[str, str], timeout: float
        ) -> httpx.Response:
            return httpx.Response(401, text="Unauthorized")

        _patch_post(monkeypatch, handler)

        with pytest.raises(LLMError, match="401"):
            _client().generate("hello")

    def test_missing_choices_field_raises_llm_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(
            url: str, body: dict[str, Any], headers: dict[str, str], timeout: float
        ) -> httpx.Response:
            return httpx.Response(200, json={"unexpected": "shape"})

        _patch_post(monkeypatch, handler)

        with pytest.raises(LLMError, match="choices"):
            _client().generate("hello")

    def test_non_json_response_raises_llm_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def handler(
            url: str, body: dict[str, Any], headers: dict[str, str], timeout: float
        ) -> httpx.Response:
            return httpx.Response(200, content=b"not json", headers={"content-type": "text/plain"})

        _patch_post(monkeypatch, handler)

        with pytest.raises(LLMError, match="non-JSON"):
            _client().generate("hello")
