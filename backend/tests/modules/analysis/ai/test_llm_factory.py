"""Unit tests for narrative-generation backend selection — Ollama by
default (Gemini removed 2026-07-30), or the optional hosted API when
`Settings.llm_use_hosted_api` is true AND an API key is configured
(falls back to Ollama otherwise, 2026-08-08 change).
"""

from app.core.config import Settings
from app.modules.analysis.ai.hosted_llm_client import HostedLLMClient
from app.modules.analysis.ai.llm_client import LLMClient
from app.modules.analysis.ai.llm_factory import build_analysis_llm, build_enrichment_llm


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "database_url": "unused",
        "session_secret": "unused",
        "llm_runtime_url": "http://localhost:11434",
        "llm_model_name": "qwen2.5vl:3b",
        # Explicit default so these tests are deterministic regardless of a
        # developer's local `.env` (which may legitimately set this true) —
        # tests that want the hosted path override it explicitly below.
        "llm_use_hosted_api": False,
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


class TestBuildAnalysisLlm:
    def test_returns_an_ollama_client_by_default(self) -> None:
        client = build_analysis_llm(_settings())
        assert isinstance(client, LLMClient)

    def test_uses_the_configured_runtime_url_and_model(self) -> None:
        client = build_analysis_llm(
            _settings(llm_runtime_url="http://localhost:12345", llm_model_name="custom-model")
        )
        assert isinstance(client, LLMClient)
        assert client._runtime_url == "http://localhost:12345"
        assert client._model == "custom-model"

    def test_returns_the_hosted_client_when_toggled_on(self) -> None:
        client = build_analysis_llm(
            _settings(
                llm_use_hosted_api=True,
                llm_hosted_api_key="sk-test",
                llm_hosted_api_base_url="https://api.deepseek.com",
                llm_hosted_model_name="deepseek-chat",
            )
        )
        assert isinstance(client, HostedLLMClient)
        assert client._api_key == "sk-test"
        assert client._base_url == "https://api.deepseek.com"
        assert client._model == "deepseek-chat"

    def test_ollama_settings_are_ignored_when_hosted_api_is_toggled_on(self) -> None:
        client = build_analysis_llm(
            _settings(llm_use_hosted_api=True, llm_hosted_api_key="sk-test")
        )
        assert isinstance(client, HostedLLMClient)

    def test_hosted_client_uses_its_own_timeout_not_the_ollama_one(self) -> None:
        client = build_analysis_llm(
            _settings(
                llm_use_hosted_api=True,
                llm_hosted_api_key="sk-test",
                llm_hosted_timeout_seconds=42.0,
            )
        )
        assert isinstance(client, HostedLLMClient)
        assert client._timeout_seconds == 42.0

    def test_falls_back_to_ollama_when_hosted_is_toggled_on_but_no_key_is_configured(
        self,
    ) -> None:
        client = build_analysis_llm(
            _settings(llm_use_hosted_api=True, llm_hosted_api_key=None)
        )
        assert isinstance(client, LLMClient)

    def test_falls_back_to_ollama_when_hosted_key_is_an_empty_string(self) -> None:
        client = build_analysis_llm(_settings(llm_use_hosted_api=True, llm_hosted_api_key=""))
        assert isinstance(client, LLMClient)


class TestBuildEnrichmentLlm:
    def test_returns_an_ollama_client_using_enrichments_own_budget(self) -> None:
        client = build_enrichment_llm(
            _settings(
                report_enrichment_ollama_timeout_seconds=900.0,
                report_enrichment_ollama_num_predict=3200,
            )
        )
        assert isinstance(client, LLMClient)
        assert client._timeout_seconds == 900.0
        assert client._num_predict == 3200

    def test_returns_the_hosted_client_when_toggled_on(self) -> None:
        client = build_enrichment_llm(
            _settings(llm_use_hosted_api=True, llm_hosted_api_key="sk-test")
        )
        assert isinstance(client, HostedLLMClient)

    def test_hosted_client_uses_its_own_enrichment_timeout_not_the_ollama_one(self) -> None:
        client = build_enrichment_llm(
            _settings(
                llm_use_hosted_api=True,
                llm_hosted_api_key="sk-test",
                report_enrichment_ollama_timeout_seconds=900.0,
                report_enrichment_hosted_timeout_seconds=75.0,
            )
        )
        assert isinstance(client, HostedLLMClient)
        assert client._timeout_seconds == 75.0

    def test_hosted_client_uses_its_own_enrichment_token_budget_not_the_ollama_one(
        self,
    ) -> None:
        client = build_enrichment_llm(
            _settings(
                llm_use_hosted_api=True,
                llm_hosted_api_key="sk-test",
                report_enrichment_ollama_num_predict=3200,
                report_enrichment_hosted_num_predict=4096,
            )
        )
        assert isinstance(client, HostedLLMClient)
        assert client._max_output_tokens == 4096

    def test_falls_back_to_ollama_when_hosted_is_toggled_on_but_no_key_is_configured(
        self,
    ) -> None:
        client = build_enrichment_llm(
            _settings(llm_use_hosted_api=True, llm_hosted_api_key=None)
        )
        assert isinstance(client, LLMClient)
