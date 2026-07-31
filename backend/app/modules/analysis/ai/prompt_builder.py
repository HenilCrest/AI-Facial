"""Constructs the LLM prompt from CV measurements + questionnaire context (TASK-8.5).

`ARCHITECTURE.md` §6: "Context Assembly -> Prompt Construction" — this is
the last deterministic step before the generative stage. Prompt
*construction* is deterministic (identical measurements + questionnaire
responses always produce an identical prompt string); the LLM's response
to that prompt is not — that non-determinism starts one step later, in
`llm_client.py` (TASK-8.6).

Reuses `questionnaire.config.FEATURE_AREAS` (rather than redeclaring the
11 areas here) so the questionnaire's concern-area options, the prompt's
required output sections, and the response schema (`ai/schema.py`,
TASK-8.7) can never silently drift apart (`CLAUDE.md` §5 DRY).
"""

from dataclasses import dataclass
from typing import Any

from app.modules.analysis.cv.opencv_service import FacialMeasurements
from app.modules.questionnaire.config import FEATURE_AREAS

PROMPT_VERSION = "1.3"


@dataclass(frozen=True)
class Prompt:
    """A constructed prompt, tagged with the version that produced it
    (`DATABASE.md` §5.4's `prompt_version` column)."""

    version: str
    text: str


def _format_measurements(measurements: FacialMeasurements) -> str:
    lines = [f"- {key}: {value}" for key, value in measurements.items() if key != "facial_thirds"]
    thirds = ", ".join(f"{k}={v}" for k, v in sorted(measurements["facial_thirds"].items()))
    lines.append(f"- facial_thirds: {thirds}")
    return "\n".join(lines)


def _format_questionnaire_context(responses: dict[str, Any]) -> str:
    # Sorted by key: JSONB round-tripping does not guarantee the original
    # insertion order is preserved, so an unsorted dump would not be
    # deterministic across otherwise-identical inputs.
    if not responses:
        return "(no questionnaire context provided)"
    lines = [f"- {key}: {value}" for key, value in sorted(responses.items())]
    return "\n".join(lines)


def build_prompt(
    measurements: FacialMeasurements, questionnaire_responses: dict[str, Any]
) -> Prompt:
    """Assemble the structured prompt for the AI Report Generation stage.

    Args:
        measurements: The CV stage's output (`cv/pipeline.py`).
        questionnaire_responses: The user's questionnaire answers
            (`questionnaire_responses.responses`), for personalization.

    Returns:
        A `Prompt` carrying both the prompt text and `PROMPT_VERSION`.
    """
    feature_area_keys = ", ".join(area.lower() for area in FEATURE_AREAS)
    first_area = FEATURE_AREAS[0].lower()

    # The schema is stated once with a single worked example, rather than
    # repeating a full `"<area>": {"summary": "..."}` line per feature area.
    # Both forms produce identical output, but the repeated form measured
    # ~220 of 566 input tokens — and on CPU-only hardware prompt evaluation
    # is a real cost (17.7s for 566 tokens, measured 2026-07-31), not free
    # like it is on a GPU. Keeping the input short is the cheapest latency
    # win available here.
    text = f"""You are a facial analysis assistant. Analyze the measurements and \
context below and produce a constructive analysis of all {len(FEATURE_AREAS)} feature areas.

Measurements (ratios from the uploaded photo):
{_format_measurements(measurements)}

Personalization context (from the questionnaire):
{_format_questionnaire_context(questionnaire_responses)}

Reply with ONLY a JSON object — no prose, no markdown fences — having exactly \
these {len(FEATURE_AREAS)} keys: {feature_area_keys}.
Each key maps to an object with one "summary" string: a single short phrase, \
8 words maximum. Brevity is required, not optional.
Example: {{"{first_area}": {{"summary": "Balanced and evenly proportioned"}}, ...}}"""

    return Prompt(version=PROMPT_VERSION, text=text)
