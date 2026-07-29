"""Open-source LLM runtime client (TASK-8.6 CHECKPOINT, Open Item #2).

Talks to a self-hosted, Ollama-compatible HTTP runtime reached via
`Settings.llm_runtime_url` (scaffolded since TASK-3.1/`.env.example`,
pending this checkpoint's resolution) — never a paid hosted API, per the
confirmed technology direction (`ARCHITECTURE.md` §8). Ollama exposes a
plain HTTP API well-suited to Replit's "the LLM runtime may be self-hosted
within Replit or run as a separate process" posture (`ARCHITECTURE.md`
§13) without requiring the FastAPI process itself to load model weights.

**Checkpoint status — spikes run 2026-07-28 against a local Ollama
instance (CPU-only, no GPU; `size_vram: 0` in every `ollama ps` reading):**

- `llama3.2:1b` (~1.45GB resident): 57–68s per generation, fairly
  consistent, but the output quality at 1B parameters is weak — generic,
  shallow write-ups that don't feel like a real analysis.
- `llama3.2:3b` (~2.56GB resident): **promoted to `DEFAULT_MODEL`** after
  a real quality comparison — its output was coherent, referenced the
  actual measurements and questionnaire answers, and passed schema
  validation (all 11 sections, non-empty) on the first attempt. Latency
  is noticeably more variable than 1B: observed 22s, 76s, and 113s across
  three separate generations against the identical prompt. `DEFAULT_TIMEOUT_SECONDS`
  is set with headroom above the slowest of those.

This developer's machine is not confirmed to represent the target Replit
tier — **still open** (TASK-13.3): re-run `python -m scripts.llm_feasibility_spike`
there before trusting these numbers for production sizing. CPU-only
inference in this range tolerates a single-request-per-analysis flow but
not concurrent analyses on modest hardware; if Replit is slower than this
baseline, the documented fallback is a smaller/quantized model (`llama3.2:1b`
is the tested fallback) or deferred/queued processing — never a silent
switch to a paid hosted API (`ARCHITECTURE.md` §8).
"""

import httpx

DEFAULT_MODEL = "llama3.2:3b"
# Slowest of three observed generations (22s/76s/113s) on CPU-only local
# hardware (see checkpoint note above) was 113s — set with real headroom
# above that so a legitimately slow but successful generation isn't
# mistaken for an unavailable runtime.
DEFAULT_TIMEOUT_SECONDS = 180.0


class LLMError(Exception):
    """Base class for LLM-stage invocation failures."""


class LLMTimeoutError(LLMError):
    """The runtime did not respond within the configured timeout."""


class LLMUnavailableError(LLMError):
    """The runtime could not be reached at all (connection refused, DNS, etc.)."""


class LLMClient:
    """Thin wrapper around one Ollama-compatible runtime endpoint.

    Isolates the third-party runtime's wire format from the rest of the
    AI stage, so a different self-hosted runtime can be swapped in later
    by changing only this file (`CLAUDE.md` §5 Dependency Injection /
    Composition over Inheritance).
    """

    def __init__(
        self,
        runtime_url: str,
        model: str = DEFAULT_MODEL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._runtime_url = runtime_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds

    def generate(self, prompt_text: str) -> str:
        """Invoke the LLM with `prompt_text`, returning its raw text response.

        Args:
            prompt_text: The fully-constructed prompt (`prompt_builder.py`).

        Returns:
            The model's raw text response — not yet validated as JSON or
            against the report schema; that's `response_validator.py`'s job.

        Raises:
            LLMTimeoutError: No response within `timeout_seconds`.
            LLMUnavailableError: The runtime could not be reached.
            LLMError: Any other invocation failure (non-2xx status, an
                unparseable or unexpectedly-shaped response body).
        """
        try:
            response = httpx.post(
                f"{self._runtime_url}/api/generate",
                json={
                    "model": self._model,
                    "prompt": prompt_text,
                    "stream": False,
                    "format": "json",
                },
                timeout=self._timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("The LLM runtime timed out.") from exc
        except httpx.HTTPError as exc:
            raise LLMUnavailableError("The LLM runtime could not be reached.") from exc

        if response.status_code != 200:
            raise LLMError(f"LLM runtime returned status {response.status_code}.")

        try:
            body = response.json()
        except ValueError as exc:
            raise LLMError("LLM runtime returned a non-JSON response envelope.") from exc

        raw_text = body.get("response")
        if not isinstance(raw_text, str):
            raise LLMError("LLM runtime response is missing the expected 'response' field.")
        return raw_text
