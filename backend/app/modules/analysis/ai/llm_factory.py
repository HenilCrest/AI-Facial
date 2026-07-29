"""LLM client selection for the Analysis pipeline.

When `Settings.gemini_api_key` is set, the generative stage uses Google
Gemini (client-directed, 2026-07-29) instead of the self-hosted Ollama
runtime. The Ollama client remains the fallback when no Gemini key is
configured, so local/dev environments without a key still work.
"""

from typing import Protocol

from app.core.config import Settings
from app.modules.analysis.ai.llm_client import (
    LLMClient,
    LLMError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from app.modules.report.enrichment import (
    EnrichmentError,
    GeminiClient,
    GeminiTimeoutError,
    GeminiUnavailableError,
)

# Analysis prompts are larger than PDF-enrichment prompts — give Gemini
# more headroom than enrichment's 30s default.
_GEMINI_ANALYSIS_TIMEOUT_SECONDS = 120.0


class LLMGenerator(Protocol):
    """Shared `generate(prompt) -> text` contract used by AnalysisService."""

    def generate(self, prompt_text: str) -> str: ...


class GeminiAnalysisLLM:
    """Adapts `report.enrichment.GeminiClient` to the analysis LLM error types.

    `call_with_retry` only retries `LLMError` / `InvalidLLMResponseError`,
    so Gemini's enrichment-module exceptions must be remapped here.
    """

    def __init__(self, client: GeminiClient) -> None:
        self._client = client

    def generate(self, prompt_text: str) -> str:
        try:
            return self._client.generate(prompt_text)
        except GeminiTimeoutError as exc:
            raise LLMTimeoutError(str(exc)) from exc
        except GeminiUnavailableError as exc:
            raise LLMUnavailableError(str(exc)) from exc
        except EnrichmentError as exc:
            raise LLMError(str(exc)) from exc


def build_analysis_llm(settings: Settings) -> LLMGenerator:
    """Return Gemini when configured, otherwise the Ollama-compatible client."""
    if settings.gemini_api_key:
        return GeminiAnalysisLLM(
            GeminiClient(
                api_key=settings.gemini_api_key,
                model=settings.gemini_model_name,
                timeout_seconds=_GEMINI_ANALYSIS_TIMEOUT_SECONDS,
            )
        )
    return LLMClient(
        runtime_url=settings.llm_runtime_url or "",
        model=settings.llm_model_name,
    )
