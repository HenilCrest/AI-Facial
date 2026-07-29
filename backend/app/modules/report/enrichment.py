"""Optional Gemini-based report content enrichment (Report Module only).

**Client-confirmed, scoped exception (2026-07-29)** to the "self-hosted
LLM only" AI-layer decision (`ARCHITECTURE.md` Open Item #2,
`docs/adr/0002-open-source-llm-layer.md`): the core Analysis pipeline
(Phase 8, `analysis/ai/*`) stays self-hosted Ollama, completely untouched
by this module. This is a separate, opt-in enrichment step that runs only
at PDF-render time (`report/service.py::render_and_store`), expanding the
terse `summary` each `facial_analyses.analysis_content` feature area
already has into the richer field set `REPORT_TEMPLATE.md` §6 describes
(`observations`, `strengths`, `weaknesses`, `recommendations`,
`confidence`) — `pdf_generator.py` already renders every one of those
fields defensively (it was written for exactly this eventuality), so no
PDF-generator change was needed to consume this.

Never mutates or replaces the persisted `facial_analyses.analysis_content`
— that stays the single source of truth (`DATABASE.md` §12,
`ARCHITECTURE.md` §6) for the on-screen report and the payment-gated API
response; only the on-screen report and the raw `GET /api/v1/reports/{id}`
response read that column directly. The enriched content exists only
transiently, for one PDF render, exactly like the per-feature photo crops
in `image_crops.py`.

Fully opt-in: if `Settings.gemini_api_key` is unset, or the Gemini call
fails for any reason (network, timeout, malformed response, both the
initial attempt and its one retry), `enrich_analysis_content` returns
`None` and the PDF falls back to rendering the original terse content —
enrichment failure never blocks report generation
(`REPORT_TEMPLATE.md` §12's graceful-degradation rule, applied here the
same as every other optional report input).
"""

import json
import logging
import time
from collections.abc import Callable, Mapping
from typing import Any, TypeVar

import httpx

from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.questionnaire.config import FEATURE_AREAS

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-2.0-flash"
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_BACKOFF_SECONDS = 2.0
_API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

T = TypeVar("T")


class EnrichmentError(Exception):
    """Base class for enrichment-stage failures (invocation or validation)."""


class GeminiTimeoutError(EnrichmentError):
    """Gemini did not respond within the configured timeout."""


class GeminiUnavailableError(EnrichmentError):
    """Gemini's API could not be reached (network error, DNS, etc.)."""


class InvalidEnrichmentResponseError(EnrichmentError):
    """Gemini's response failed structural validation."""


class GeminiClient:
    """Thin wrapper around Google's Gemini `generateContent` REST endpoint.

    Deliberately mirrors `analysis/ai/llm_client.py::LLMClient`'s shape
    (a `generate(prompt) -> raw text` contract) purely for consistency of
    style — it does not import from or depend on that module in any way,
    keeping the self-hosted and hosted call sites fully separable
    (`CLAUDE.md` §6).
    """

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds

    def generate(self, prompt_text: str) -> str:
        """Invoke Gemini with `prompt_text`, returning its raw text response.

        Args:
            prompt_text: The fully-constructed prompt (`_build_prompt`).

        Returns:
            The model's raw text response — not yet validated as JSON or
            against the schema; that's `_validate_response`'s job.

        Raises:
            GeminiTimeoutError: No response within `timeout_seconds`.
            GeminiUnavailableError: The API could not be reached.
            EnrichmentError: Any other invocation failure (non-2xx
                status, an unparseable or unexpectedly-shaped response).
        """
        url = f"{_API_BASE_URL}/{self._model}:generateContent"
        try:
            response = httpx.post(
                url,
                params={"key": self._api_key},
                json={
                    "contents": [{"parts": [{"text": prompt_text}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
                timeout=self._timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise GeminiTimeoutError("The Gemini API timed out.") from exc
        except httpx.HTTPError as exc:
            raise GeminiUnavailableError("The Gemini API could not be reached.") from exc

        if response.status_code != 200:
            raise EnrichmentError(f"Gemini API returned status {response.status_code}.")

        try:
            body = response.json()
        except ValueError as exc:
            raise EnrichmentError("Gemini API returned a non-JSON response envelope.") from exc

        try:
            raw_text = body["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise EnrichmentError(
                "Gemini API response is missing the expected candidate text."
            ) from exc
        if not isinstance(raw_text, str):
            raise EnrichmentError("Gemini API response text was not a string.")
        return raw_text


def _build_prompt(
    analysis_content: Mapping[str, Any],
    measurements: Mapping[str, Any] | None,
    questionnaire_responses: Mapping[str, Any],
) -> str:
    """Ask Gemini to expand the existing terse per-feature summaries into
    the fuller field set `REPORT_TEMPLATE.md` §6 describes, grounded in
    the same measurements and summary the self-hosted stage already
    produced — never asked to invent a fresh, independent analysis.
    """
    feature_area_keys = ", ".join(area.lower() for area in FEATURE_AREAS)
    existing_summaries = "\n".join(
        f"- {key}: "
        f"{(analysis_content.get(key) or {}).get('summary', '(no summary available)')}"
        for key in REQUIRED_FEATURE_KEYS
    )
    measurements_block = (
        "\n".join(
            f"- {key}: {value}" for key, value in measurements.items() if key != "facial_thirds"
        )
        if measurements
        else "(not available)"
    )
    questionnaire_block = (
        "\n".join(f"- {key}: {value}" for key, value in sorted(questionnaire_responses.items()))
        if questionnaire_responses
        else "(no questionnaire context provided)"
    )
    schema_lines = "\n".join(
        f'  "{area.lower()}": {{'
        '"summary": "<2-4 sentence overview>", '
        '"observations": "<detailed evidence-first narrative, 4-6 sentences>", '
        '"strengths": "<1-2 sentences on what already works well>", '
        '"weaknesses": "<1-2 sentences on notable gaps, phrased descriptively, '
        'not judgmentally — omit this key entirely if none apply>", '
        '"recommendations": ["<short, concrete suggestion>", "..."], '
        '"confidence": "<a short qualitative phrase, e.g. \'Based on visible indicators\'>"'
        "}"
        for area in FEATURE_AREAS
    )

    return f"""You are a facial analysis report writer. Below is an existing, \
already-generated but terse analysis for {len(FEATURE_AREAS)} facial feature \
areas ({feature_area_keys}), along with the underlying measurements and the \
user's questionnaire context. Expand each feature area's existing summary \
into a richer, more detailed write-up, staying grounded in that existing \
summary and the measurements below — do not invent findings unsupported by them.

Existing Summaries:
{existing_summaries}

Facial Measurements (geometric ratios derived from the uploaded photo):
{measurements_block}

Personalization Context (from the user's questionnaire):
{questionnaire_block}

Tone rules: objective, evidence-first, non-judgmental, never diagnostic, \
never shaming, balanced (always include genuine strengths).

Respond with ONLY a single JSON object, no surrounding prose or markdown \
fences, with exactly these keys:
{{
{schema_lines}
}}"""


def _validate_response(raw_text: str) -> dict[str, Any]:
    """Parse and structurally validate Gemini's response.

    Mirrors `analysis/ai/response_validator.py`'s "never trust LLM
    output" posture (`CLAUDE.md` §13) — every response is untrusted input
    until it passes these checks.

    Raises:
        InvalidEnrichmentResponseError: Not valid JSON, not an object, a
            required feature area is missing, or a feature area's value
            isn't `{"summary": <non-empty string>, ...}`.
    """
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise InvalidEnrichmentResponseError("Gemini response is not valid JSON.") from exc

    if not isinstance(parsed, dict):
        raise InvalidEnrichmentResponseError("Gemini response is not a JSON object.")

    missing = [key for key in REQUIRED_FEATURE_KEYS if key not in parsed]
    if missing:
        raise InvalidEnrichmentResponseError(
            f"Gemini response is missing required feature area(s): {missing}."
        )

    for key in REQUIRED_FEATURE_KEYS:
        area_value = parsed[key]
        if not isinstance(area_value, dict):
            raise InvalidEnrichmentResponseError(f"Feature area '{key}' is not an object.")
        summary = area_value.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            raise InvalidEnrichmentResponseError(
                f"Feature area '{key}' is missing a non-empty 'summary' field."
            )

    return parsed


def _call_with_retry(
    attempt: Callable[[], T],
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Exactly one retry after `backoff_seconds` — the same bounded-retry
    policy `analysis/ai/retry.py` applies to the self-hosted stage
    (`ARCHITECTURE.md` §10: "retry once with backoff; on repeated failure...").
    Implemented separately here rather than imported, keeping this call
    site fully isolated from Phase 8 (module docstring).
    """
    try:
        return attempt()
    except EnrichmentError:
        logger.warning("Gemini enrichment: initial attempt failed, retrying once.", exc_info=True)
        sleep(backoff_seconds)
        return attempt()


def enrich_analysis_content(
    client: GeminiClient,
    analysis_content: Mapping[str, Any],
    measurements: Mapping[str, Any] | None,
    questionnaire_responses: Mapping[str, Any],
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any] | None:
    """Attempt to produce a richer version of `analysis_content` for the PDF.

    Never raises — any failure (network, timeout, malformed response, on
    both the initial attempt and its one retry) is logged and this
    returns `None`, so the caller falls back to the original content.

    Args:
        client: A configured `GeminiClient`.
        analysis_content: The persisted, terse `facial_analyses.analysis_content`.
        measurements: The persisted `facial_analyses.measurements`, for grounding.
        questionnaire_responses: The user's `questionnaire_responses.responses`.
        sleep: Injectable backoff sleep, so tests don't actually wait
            (mirrors `analysis/ai/retry.py::call_with_retry`).

    Returns:
        The enriched content dict (schema-validated), or `None` on any failure.
    """
    prompt = _build_prompt(analysis_content, measurements, questionnaire_responses)

    def attempt() -> dict[str, Any]:
        raw_text = client.generate(prompt)
        return _validate_response(raw_text)

    try:
        return _call_with_retry(attempt, sleep=sleep)
    except EnrichmentError:
        logger.warning(
            "Gemini enrichment failed on both the initial attempt and the retry; "
            "falling back to the original report content.",
            exc_info=True,
        )
        return None
