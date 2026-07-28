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

PROMPT_VERSION = "1.0"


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
    schema_lines = "\n".join(
        f'  "{area.lower()}": {{"summary": "<2-4 sentence analysis of the {area.lower()}>"}}'
        for area in FEATURE_AREAS
    )

    text = f"""You are a facial analysis assistant. Analyze the facial measurements \
and personalization context below and produce a structured, constructive analysis \
covering every one of the following {len(FEATURE_AREAS)} feature areas: {feature_area_keys}.

Facial Measurements (geometric ratios derived from the uploaded photo):
{_format_measurements(measurements)}

Personalization Context (from the user's questionnaire):
{_format_questionnaire_context(questionnaire_responses)}

Respond with ONLY a single JSON object, no surrounding prose or markdown \
fences, with exactly these keys, each mapping to an object with a "summary" \
string field:
{{
{schema_lines}
}}"""

    return Prompt(version=PROMPT_VERSION, text=text)
