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

**Client-directed change (2026-07-30):** default switched to `qwen2.5vl:3b`
— a vision-language model, chosen only because it's already pulled locally,
not for any need to send the photo itself (the prompt still carries only
CV measurements as text). This reverses the earlier text-only-model
preference noted above.

**Client-directed change (2026-07-30, same day): Gemini removed, targeting
30-60s total generation time.** Measured live against this actual machine
(CPU-only, `size_vram: 0`) with `qwen2.5vl:3b`: the *prior* terse prompt
(1-2 sentences per area) took **76.4s** for 11 areas and only needed
~330 output tokens to do it — i.e. this hardware generates roughly
4-5 tokens/second. A 30-60s budget only has room for ~130-260 output
tokens across all 11 areas combined (a few words each), so
`prompt_builder.py`'s schema was tightened to "one short phrase, 8 words
max" per area to fit that budget — full sentences are not achievable in
30-60s on this hardware, full stop; that trade-off was made deliberately,
not hidden.

**Client-directed change (2026-07-31): switched to `llama3.2:3b`.**
Hardware confirmed: Intel i7-1165G7 (4 cores/8 threads, no dedicated GPU —
only integrated Iris Xe, which Ollama cannot accelerate against), 16GB RAM.
Benchmarked all three locally-pulled models head-to-head on the identical
prompt: `llama3.2:1b` was fastest but produced generic, non-specific
filler and occasionally broke the JSON schema — rejected on quality, same
conclusion as the original 2026-07-28 spike. `qwen2.5vl:3b` and
`llama3.2:3b` were comparable in speed, but `llama3.2:3b` wrote
noticeably more descriptive, natural phrasing for the same 8-word budget
("Strong and angular with prominent bone structure" vs. terser
alternatives) — and at 2GB vs. `qwen2.5vl:3b`'s 3.2GB, it's the lighter
choice, which matters on a laptop observed with well under 1GB of free
RAM during normal use (many other applications running). `qwen2.5vl:3b`'s
vision capability was never used here anyway (only text measurements are
sent), so its extra weights were pure overhead for this task. Re-run
`python -m scripts.llm_feasibility_spike` if the target machine or its
typical memory pressure changes.
"""

import httpx

DEFAULT_MODEL = "llama3.2:3b"
DEFAULT_TIMEOUT_SECONDS = 180.0
# ~130-260 tokens is what an 11 x 8-word-phrase response actually needs;
# this stays a ceiling with headroom, not the expected token count.
DEFAULT_NUM_PREDICT = 400
DEFAULT_TEMPERATURE = 0.3
# Keep the model resident between requests so cold-load cost isn't paid
# on every analysis (`ollama ps` should show it after the first call).
DEFAULT_KEEP_ALIVE = "10m"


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
        num_predict: int = DEFAULT_NUM_PREDICT,
        temperature: float = DEFAULT_TEMPERATURE,
        keep_alive: str = DEFAULT_KEEP_ALIVE,
    ) -> None:
        self._runtime_url = runtime_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._num_predict = num_predict
        self._temperature = temperature
        self._keep_alive = keep_alive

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
                    "keep_alive": self._keep_alive,
                    "options": {
                        "num_predict": self._num_predict,
                        "temperature": self._temperature,
                    },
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
