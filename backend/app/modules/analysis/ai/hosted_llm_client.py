"""Hosted, OpenAI-chat-completions-compatible LLM backend.

Optional, config-gated via `Settings.llm_use_hosted_api` (default off —
self-hosted Ollama remains the production default per `llm_client.py`'s
confirmed "never a paid hosted API" direction, `ARCHITECTURE.md` §8). This
client exists as an explicit, opt-in alternative behind a boolean flag, not
a replacement of that default.

Switching hosted providers (DeepSeek, OpenAI, or any other provider that
speaks the same `POST {base_url}/chat/completions` wire format) is a matter
of changing `llm_hosted_api_base_url`/`llm_hosted_api_key`/
`llm_hosted_model_name` in `.env` — no code change needed. Gemini's native
API is NOT wire-compatible with this format and would need its own client,
not just new env values.

Register BLK-02 (AI-service client alignment, `PHASE2_TASKS.md` §25)
remains open regardless of whether this flag is set — toggling it on for a
given deployment is a per-deployment operational choice, not a resolution
of that register item.
"""

from __future__ import annotations

import logging

import httpx

from app.modules.analysis.ai.llm_client import LLMError, LLMTimeoutError, LLMUnavailableError

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 180.0
DEFAULT_MAX_OUTPUT_TOKENS = 400
DEFAULT_TEMPERATURE = 0.3


class HostedLLMClient:
    """Thin wrapper around one OpenAI-chat-completions-compatible hosted
    endpoint.

    Raises the same `LLMError`/`LLMTimeoutError`/`LLMUnavailableError`
    family as `LLMClient` (imported from there, not redefined) so callers
    (`analysis/service.py`, `report/enrichment.py`) don't need to know
    which backend is currently active.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
        temperature: float = DEFAULT_TEMPERATURE,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._max_output_tokens = max_output_tokens
        self._temperature = temperature

    def generate(self, prompt_text: str) -> str:
        """Invoke the hosted model with `prompt_text`, returning its raw text
        response.

        Args:
            prompt_text: The fully-constructed prompt.

        Returns:
            The model's raw text response — not yet validated as JSON or
            against the report schema; that's `response_validator.py`'s job,
            same as the Ollama path.

        Raises:
            LLMTimeoutError: No response within `timeout_seconds`.
            LLMUnavailableError: The API could not be reached at all.
            LLMError: Any other invocation failure (non-2xx status —
                including a missing/invalid `api_key`, which surfaces here
                as a 401 rather than a separate construction-time check, to
                match `LLMClient`'s "never raises at construction" pattern —
                or an unparseable/unexpectedly-shaped response body).
        """
        # Full prompt to the uvicorn console so report-generation calls
        # (analysis + PDF enrichment + Phase 2 narratives) are inspectable
        # when DeepSeek/hosted API is active — requested for debugging the
        # exact text sent as `messages[0].content`.
        logger.info(
            "Hosted LLM prompt → model=%s base=%s chars=%d\n"
            "---------- BEGIN HOSTED LLM PROMPT ----------\n"
            "%s\n"
            "---------- END HOSTED LLM PROMPT ----------",
            self._model,
            self._base_url,
            len(prompt_text),
            prompt_text,
        )
        try:
            response = httpx.post(
                f"{self._base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={
                    "model": self._model,
                    "messages": [{"role": "user", "content": prompt_text}],
                    "max_tokens": self._max_output_tokens,
                    "temperature": self._temperature,
                    "stream": False,
                    # Confirmed live (2026-08-06): reasoning-capable hosted
                    # models (e.g. deepseek-v4-flash) default to "thinking"
                    # mode, spending the entire `max_output_tokens` budget on
                    # `reasoning_content` and returning empty `content` with
                    # `finish_reason: "length"` — silently truncating every
                    # report-generation call. Disabling it here keeps output
                    # token usage predictable and matches the local Ollama
                    # path's behavior (direct content, no reasoning
                    # overhead). Not every OpenAI-compatible provider
                    # recognizes this field; providers that ignore unknown
                    # body fields (most do) are unaffected either way.
                    "thinking": {"type": "disabled"},
                },
                timeout=self._timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("The hosted LLM API timed out.") from exc
        except httpx.HTTPError as exc:
            raise LLMUnavailableError("The hosted LLM API could not be reached.") from exc

        if response.status_code != 200:
            raise LLMError(
                f"Hosted LLM API returned status {response.status_code}: {response.text[:200]}"
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise LLMError("Hosted LLM API returned a non-JSON response envelope.") from exc

        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(
                "Hosted LLM API response is missing the expected choices[0].message.content field."
            ) from exc

        if not isinstance(content, str):
            raise LLMError("Hosted LLM API response 'content' field is not a string.")
        return content
