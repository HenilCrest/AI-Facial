"""Unit tests for analysis LLM selection — Ollama-only (Gemini removed 2026-07-30)."""

from app.core.config import Settings
from app.modules.analysis.ai.llm_client import LLMClient
from app.modules.analysis.ai.llm_factory import build_analysis_llm


def _settings(**overrides: object) -> Settings:
    base = {
        "database_url": "unused",
        "session_secret": "unused",
        "llm_runtime_url": "http://localhost:11434",
        "llm_model_name": "qwen2.5vl:3b",
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def test_returns_an_ollama_client() -> None:
    client = build_analysis_llm(_settings())
    assert isinstance(client, LLMClient)


def test_uses_the_configured_runtime_url_and_model() -> None:
    client = build_analysis_llm(
        _settings(llm_runtime_url="http://localhost:12345", llm_model_name="custom-model")
    )
    assert isinstance(client, LLMClient)
    assert client._runtime_url == "http://localhost:12345"
    assert client._model == "custom-model"
