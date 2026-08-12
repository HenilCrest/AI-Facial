"""Optional report content enrichment (Report Module only).

**Client-directed change (2026-07-30): Gemini removed.** This step now
calls only the self-hosted Ollama runtime (`llama3.2:3b`) — the same
runtime the core Analysis pipeline uses. Expands the terse `summary` each
`facial_analyses.analysis_content` feature area already has into the
richer field set `REPORT_TEMPLATE.md` §6 describes (`observations`,
`strengths`, `weaknesses`, `recommendations`, `confidence`) at PDF-render
time (`report/service.py::render_and_store`) — `pdf_generator.py` already
renders every one of those fields defensively.

**Client-directed change (2026-08-03):** when enrichment succeeds, the
service also persists the enriched dict back onto
`facial_analyses.analysis_content` so the on-screen report matches the
detailed PDF. Prefetch after payment (pipeline complete) starts this work
in the background so Download rarely waits on generation.
"""

import json
import logging
import time
from collections.abc import Callable, Mapping
from typing import Any, Protocol, TypeVar

from app.core.observability import record_stage_failure, record_stage_retry, stage_timer
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.questionnaire.config import FEATURE_AREAS

logger = logging.getLogger(__name__)

DEFAULT_BACKOFF_SECONDS = 2.0

T = TypeVar("T")


class SupportsGenerate(Protocol):
    """Structural contract the enrichment generator must satisfy — the same
    `generate(prompt) -> str` shape `analysis/ai/llm_client.py::LLMClient`
    already has, so this module doesn't need to import it directly.
    """

    def generate(self, prompt_text: str) -> str: ...


class EnrichmentError(Exception):
    """Base class for enrichment-stage failures (invocation or validation)."""


class InvalidEnrichmentResponseError(EnrichmentError):
    """The generator's response failed structural validation."""


def _build_prompt(
    analysis_content: Mapping[str, Any],
    measurements: Mapping[str, Any] | None,
    questionnaire_responses: Mapping[str, Any],
) -> str:
    """Ask the local model to expand the existing terse per-feature summaries
    into the fuller field set `REPORT_TEMPLATE.md` §6 describes, grounded in
    the same measurements and summary the core stage already produced —
    never asked to invent a fresh, independent analysis.
    """
    feature_area_keys = ", ".join(area.lower() for area in FEATURE_AREAS)
    existing_summaries = "\n".join(
        f"- {key}: " f"{(analysis_content.get(key) or {}).get('summary', '(no summary available)')}"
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
        '"summary": "<1 clear overview sentence>", '
        '"observations": "<evidence-first narrative, 4-6 sentences grounded '
        "in the measurements and existing summary — cover proportion/shape, "
        'symmetry, and how this feature relates to the overall face>", '
        '"strengths": "<2-3 sentences on what already works well, specific '
        'to this feature, not generic praise>", '
        '"weaknesses": "<2-3 sentences on notable gaps, phrased descriptively, '
        'not judgmentally — omit this key entirely if none apply>", '
        '"recommendations": ["<short, concrete suggestion>", '
        '"<second suggestion>", "<optional third suggestion>"] (2-3 items), '
        '"confidence": "<a short qualitative phrase, e.g. \'Based on visible indicators\'>"'
        "}"
        for area in FEATURE_AREAS
    )

    return f"""You are a facial analysis report writer. Below is an existing, \
already-generated but terse analysis for {len(FEATURE_AREAS)} facial feature \
areas ({feature_area_keys}), along with the underlying measurements and the \
user's questionnaire context. Expand each feature area's existing summary \
into a richer, detailed write-up, staying grounded in that existing summary \
and the measurements below — do not invent findings unsupported by them.

Existing Summaries:
{existing_summaries}

Facial Measurements (geometric ratios derived from the uploaded photo):
{measurements_block}

Personalization Context (from the user's questionnaire):
{questionnaire_block}

Tone rules: objective, evidence-first, non-judgmental, never diagnostic, \
never shaming, balanced (always include genuine strengths). Prefer helpful \
detail over extreme brevity — follow the field lengths below, do not pad \
with filler, and do not invent unsupported claims.

Respond with ONLY a single JSON object, no surrounding prose or markdown \
fences, with exactly these keys:
{{
{schema_lines}
}}"""


def _validate_response(raw_text: str) -> dict[str, Any]:
    """Parse and structurally validate the enrichment generator's response.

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
        raise InvalidEnrichmentResponseError("Enrichment response is not valid JSON.") from exc

    if not isinstance(parsed, dict):
        raise InvalidEnrichmentResponseError("Enrichment response is not a JSON object.")

    missing = [key for key in REQUIRED_FEATURE_KEYS if key not in parsed]
    if missing:
        raise InvalidEnrichmentResponseError(
            f"Enrichment response is missing required feature area(s): {missing}."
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
    policy `analysis/ai/retry.py` applies to the core stage
    (`ARCHITECTURE.md` §10: "retry once with backoff; on repeated failure...").
    """
    try:
        return attempt()
    except EnrichmentError:
        logger.warning("Enrichment: initial attempt failed, retrying once.", exc_info=True)
        record_stage_retry("report_enrichment")
        sleep(backoff_seconds)
        return attempt()


def _attempt_with(client: SupportsGenerate, prompt: str) -> dict[str, Any]:
    try:
        raw_text = client.generate(prompt)
    except EnrichmentError:
        raise
    except Exception as exc:
        # Normalizes whichever exception family the generator raises
        # (`LLMClient` raises `analysis.ai.llm_client.LLMError` subclasses,
        # not `EnrichmentError`) so `_call_with_retry` has one exception
        # type to catch.
        raise EnrichmentError(f"Enrichment generator failed: {exc}") from exc
    return _validate_response(raw_text)


def enrich_analysis_content(
    client: SupportsGenerate | None,
    analysis_content: Mapping[str, Any],
    measurements: Mapping[str, Any] | None,
    questionnaire_responses: Mapping[str, Any],
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any] | None:
    """Attempt to produce a richer version of `analysis_content`.

    Never raises: on failure (both the initial attempt and its one retry),
    this logs and returns `None`, so the caller falls back to the
    original, unenriched content — never blocking report generation
    (`REPORT_TEMPLATE.md` §12's graceful-degradation rule). On success the
    caller persists the result so the on-screen report matches the PDF.

    Args:
        client: The `SupportsGenerate` generator to use (the self-hosted
            Ollama client), or `None` to skip enrichment entirely (not
            attempted-and-failed) — e.g. when `LLM_RUNTIME_URL` is unset.
        analysis_content: The persisted, terse `facial_analyses.analysis_content`.
        measurements: The persisted `facial_analyses.measurements`, for grounding.
        questionnaire_responses: The user's `questionnaire_responses.responses`.
        sleep: Injectable backoff sleep, so tests don't actually wait
            (mirrors `analysis/ai/retry.py::call_with_retry`).

    Returns:
        The enriched content dict (schema-validated), or `None` if
        generation failed (or no client was configured).
    """
    if client is None:
        return None

    prompt = _build_prompt(analysis_content, measurements, questionnaire_responses)

    def attempt() -> dict[str, Any]:
        return _attempt_with(client, prompt)

    try:
        # P2-OBS-003: report-generation (narrative) stage duration.
        with stage_timer(logger, "report_enrichment"):
            return _call_with_retry(attempt, sleep=sleep)
    except EnrichmentError:
        logger.warning(
            "Report content enrichment failed on both attempts; "
            "falling back to the original report content.",
            exc_info=True,
        )
        # P2-OBS-005: the "LLM failure" row in `PHASE2_ARCHITECTURE.md` §21
        # — retryable independent of CV/scoring, counted the same way.
        record_stage_failure("report_enrichment")
        return None
