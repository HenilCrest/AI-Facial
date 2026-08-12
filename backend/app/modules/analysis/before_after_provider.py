"""Before/After image-generation provider abstraction (P2-BA-002, P2-BA-006,
`PHASE2_TASKS.md` §16).

⛔ Blocked by BLK-07 (`PHASE2_TASKS.md` §25): no image-generation model,
provider, or hosting approach has been selected. Per P2-BA-002/P2-BA-006's
"Implementation Status", the mechanism — request construction, the
provider-agnostic interface, and the full generation-state pipeline built
on top of it — may proceed against a stub; only the actual model call is
blocked. `build_before_after_provider` always returns `StubBeforeAfterProvider`
today; swapping in a real provider once BLK-07 resolves is a one-function
change here, mirroring `analysis/ai/llm_factory.py`'s own
provider-selection-point pattern for the (already-resolved) LLM layer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from app.core.config import Settings

# PHASE2_REQUIREMENTS_ANALYSIS.md §12's confirmed allowed transformation
# categories, reproduced verbatim as the fixed scope every generation
# request is constructed against (P2-BA-006) — independent of whichever
# provider eventually resolves BLK-07. Never broad reshaping, medical, or
# surgical simulation categories.
ALLOWED_TRANSFORMATION_CATEGORIES: tuple[str, ...] = (
    "hairstyle_grooming",
    "eyebrow_styling",
    "facial_hair_styling",
    "skin_presentation",
    "other_conservative_appearance_change",
)


@dataclass(frozen=True)
class BeforeAfterGenerationRequest:
    """A single, scope-bounded generation request (P2-BA-006).

    Constructed only from the original validated pose image and the
    already-approved recommendation text for one feature — never a raw,
    unconstrained prompt — so the transformation-scope constraint holds
    independent of whichever provider eventually resolves BLK-07.
    """

    feature: str
    recommendation_text: str
    source_image_bytes: bytes
    allowed_categories: tuple[str, ...] = ALLOWED_TRANSFORMATION_CATEGORIES


@dataclass(frozen=True)
class BeforeAfterGenerationOutcome:
    """The result of one generation attempt, mapping directly onto
    `before_after_assets`' `generated`/`failed` outcome (P2-BA-003)."""

    success: bool
    image_bytes: bytes | None
    provider: str
    provider_model_version: str | None
    generation_params: dict[str, Any] = field(default_factory=dict)
    failure_reason: str | None = None


class BeforeAfterProvider(Protocol):
    """Provider-agnostic generation contract every concrete backend implements."""

    def generate(self, request: BeforeAfterGenerationRequest) -> BeforeAfterGenerationOutcome: ...


class StubBeforeAfterProvider:
    """No image-generation provider is selected (BLK-07) — always reports a
    failed outcome, so every other layer of the pipeline (state
    persistence, storage wiring, failure isolation, retry) can be built and
    tested end-to-end now, per P2-BA-002/P2-BA-006's "mechanism may
    proceed" implementation status. Never raises.
    """

    def generate(self, request: BeforeAfterGenerationRequest) -> BeforeAfterGenerationOutcome:
        return BeforeAfterGenerationOutcome(
            success=False,
            image_bytes=None,
            provider="stub",
            provider_model_version=None,
            generation_params={
                "allowed_categories": list(request.allowed_categories),
                "note": "No image-generation provider is selected yet (BLK-07).",
            },
            failure_reason="Image-generation provider not yet configured (BLK-07).",
        )


def build_before_after_provider(settings: Settings) -> BeforeAfterProvider:
    """Return the Before/After generation backend.

    Always the stub today — BLK-07 leaves no provider selected. Kept as a
    factory function (rather than instantiating `StubBeforeAfterProvider`
    directly at call sites) so a real provider can be wired in behind this
    one seam once BLK-07 resolves, without touching
    `before_after_generation.py`.
    """
    del settings  # unused until a real provider is selected (BLK-07)
    return StubBeforeAfterProvider()
