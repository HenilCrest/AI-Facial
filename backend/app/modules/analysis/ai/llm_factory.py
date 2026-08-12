"""LLM client selection for the Analysis pipeline and Report enrichment.

**Client-directed change (2026-07-30): Gemini removed.** The generative
stage's production default is the self-hosted Ollama runtime (`llama3.2:3b`,
already pulled locally) — no hosted-API fallback by default. This reverses
the Gemini-with-Ollama-fallback cascade from the prior session (`CLAUDE.md`
§19 Fifth/Third post-Phase-10 changes): the client asked for local-only
generation, prioritizing a bounded, predictable latency over Gemini's
occasional availability. See `CLAUDE.md` §19 for the full history.

**Optional hosted-API backend, added later, OFF by default
(`Settings.llm_use_hosted_api`):** an explicit, config-gated alternative
(`hosted_llm_client.py`) for deployments that opt in — Ollama stays the
default for everyone else. Register BLK-02 (`PHASE2_TASKS.md` §25) remains
open regardless of this flag; flipping it for one deployment is an
operational choice, not a resolution of that register item.

**Client-directed change (2026-08-08): hosted API selection also requires
an API key.** `Settings.llm_use_hosted_api=true` with no
`Settings.llm_hosted_api_key` configured now falls back to Ollama instead
of constructing a `HostedLLMClient` that would 401 on every call — this is
a *config-time* fallback decided once at backend-selection time from
`.env`, not a per-request retry cascade. It deliberately does not retry a
failed hosted call against Ollama mid-request: that per-call cascade
pattern is the same one removed 2026-07-30 (see above) for unpredictable
latency, and that reasoning still applies here.
"""

from __future__ import annotations

import logging
from typing import Protocol

from app.core.config import Settings
from app.modules.analysis.ai.hosted_llm_client import HostedLLMClient
from app.modules.analysis.ai.llm_client import DEFAULT_NUM_PREDICT, DEFAULT_TIMEOUT_SECONDS, LLMClient

logger = logging.getLogger(__name__)


class LLMGenerator(Protocol):
    """Shared `generate(prompt) -> text` contract used by AnalysisService."""

    def generate(self, prompt_text: str) -> str: ...


def _build_backend(
    settings: Settings,
    *,
    ollama_timeout_seconds: float,
    hosted_timeout_seconds: float,
    ollama_max_output_tokens: int,
    hosted_max_output_tokens: int,
) -> LLMGenerator:
    """Select Ollama or the hosted API per `settings.llm_use_hosted_api`,
    applying whichever timeout/output-length budget the caller needs
    (the core analysis pipeline and report enrichment have different
    budgets — see `build_analysis_llm`/`build_enrichment_llm`).

    The two backends get separate timeout AND output-token budgets
    (`ollama_*` vs. `hosted_*`) because they behave differently: Ollama is
    slow enough that `ollama_timeout_seconds` needs real headroom, while
    the hosted path was observed (live E2E run, 2026-08-08) producing
    responses verbose enough to hit the Ollama-sized token cap mid-string,
    corrupting the JSON and forcing a full wasted retry — see
    `Settings.report_enrichment_hosted_num_predict`'s docstring. Applying
    the Ollama-tuned cap to the hosted client would reintroduce that
    truncation risk.

    Hosted is only selected when both `llm_use_hosted_api` is true AND an
    API key is actually configured — see module docstring's 2026-08-08
    note. `.env` alone decides this, once, before any call is made; a
    hosted call that fails at request time is never retried against Ollama
    (see module docstring for why).
    """
    hosted_requested = settings.llm_use_hosted_api
    hosted_key_present = bool(settings.llm_hosted_api_key)

    if hosted_requested and not hosted_key_present:
        logger.warning(
            "llm_use_hosted_api is true but llm_hosted_api_key is unset — "
            "falling back to self-hosted Ollama (%s).",
            settings.llm_model_name,
        )

    if hosted_requested and hosted_key_present:
        logger.info(
            "Narrative generation backend: hosted API (%s, %s).",
            settings.llm_hosted_api_base_url,
            settings.llm_hosted_model_name,
        )
        return HostedLLMClient(
            api_key=settings.llm_hosted_api_key or "",
            base_url=settings.llm_hosted_api_base_url,
            model=settings.llm_hosted_model_name,
            timeout_seconds=hosted_timeout_seconds,
            max_output_tokens=hosted_max_output_tokens,
        )
    logger.info("Narrative generation backend: self-hosted Ollama (%s).", settings.llm_model_name)
    return LLMClient(
        runtime_url=settings.llm_runtime_url or "",
        model=settings.llm_model_name,
        timeout_seconds=ollama_timeout_seconds,
        num_predict=ollama_max_output_tokens,
    )


def build_analysis_llm(settings: Settings) -> LLMGenerator:
    """Return the core Analysis pipeline's generative backend — Ollama by
    default, or the hosted API when `settings.llm_use_hosted_api` is true.

    Both backends share `DEFAULT_NUM_PREDICT` for this stage: the core
    prompt only asks for a short phrase per area (~130-260 tokens
    expected), well under that cap on either backend, so there's no
    truncation risk to split a hosted-specific budget for (unlike
    enrichment — see `build_enrichment_llm`).
    """
    return _build_backend(
        settings,
        ollama_timeout_seconds=DEFAULT_TIMEOUT_SECONDS,
        hosted_timeout_seconds=settings.llm_hosted_timeout_seconds,
        ollama_max_output_tokens=DEFAULT_NUM_PREDICT,
        hosted_max_output_tokens=DEFAULT_NUM_PREDICT,
    )


def build_enrichment_llm(settings: Settings) -> LLMGenerator:
    """Return the Report module's content-enrichment backend — same
    Ollama/hosted-API selection as `build_analysis_llm`, but with
    enrichment's own (larger) per-backend output-length budgets
    (`Settings.report_enrichment_ollama_num_predict`/
    `report_enrichment_hosted_num_predict`) and per-backend timeout
    budgets (`Settings.report_enrichment_ollama_timeout_seconds`/
    `report_enrichment_hosted_timeout_seconds`).
    """
    return _build_backend(
        settings,
        ollama_timeout_seconds=settings.report_enrichment_ollama_timeout_seconds,
        hosted_timeout_seconds=settings.report_enrichment_hosted_timeout_seconds,
        ollama_max_output_tokens=settings.report_enrichment_ollama_num_predict,
        hosted_max_output_tokens=settings.report_enrichment_hosted_num_predict,
    )
