"""LLM client selection for the Analysis pipeline.

**Client-directed change (2026-07-30): Gemini removed.** The generative
stage now always uses the self-hosted Ollama runtime (`llama3.2:3b`,
already pulled locally) — no hosted-API fallback. This reverses the
Gemini-with-Ollama-fallback cascade from the prior session (`CLAUDE.md`
§19 Fifth/Third post-Phase-10 changes): the client asked for local-only
generation, prioritizing a bounded, predictable latency over Gemini's
occasional availability. See `CLAUDE.md` §19 for the full history.
"""

from __future__ import annotations

import logging
from typing import Protocol

from app.core.config import Settings
from app.modules.analysis.ai.llm_client import LLMClient

logger = logging.getLogger(__name__)


class LLMGenerator(Protocol):
    """Shared `generate(prompt) -> text` contract used by AnalysisService."""

    def generate(self, prompt_text: str) -> str: ...


def build_analysis_llm(settings: Settings) -> LLMGenerator:
    """Return the self-hosted Ollama client — the sole generative backend."""
    logger.info("Analysis LLM: Ollama (%s).", settings.llm_model_name)
    return LLMClient(runtime_url=settings.llm_runtime_url or "", model=settings.llm_model_name)
