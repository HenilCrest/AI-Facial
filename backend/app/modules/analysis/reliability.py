"""Measurement reliability assessment (P2-CV-003).

Populates the `High`/`Medium`/`Low` `reliability` field every
`phase2_measurements.Measurement` entry carries. Two inputs, matching
this task's `Implementation Scope`:

1. Which pose produced the measurement, via
   `PHASE2_ARCHITECTURE.md` §7.1's feasibility classification — only
   frontal (`FRONT_FACE`) landmark extraction is "✅ ESTABLISHED IN
   PHASE 1"; every non-frontal pose is at best "🔵 likely feasible,
   requires validation" (`P2-CV-CAL-001`, register `BLK-13`), so no
   non-frontal measurement is ever reported `High` regardless of image
   quality — that would overstate a precision nothing has validated yet.
2. Phase 4's `pose_images.validation_details` output (`P2-VAL-004`) for
   that pose, when available — a measurement derived from an image that
   only barely passed quality gating is downgraded one level.

The exact numeric thresholds a more granular assessment would need
(e.g. a blur-variance-to-confidence curve) are not defined upstream
(register `BLK-14`, RV-09) and are not invented here — this is a
three-level, rule-based assessment only, not a confidence score.
"""

RELIABILITY_LEVELS = ("High", "Medium", "Low")

# Per §7.1: the only pose type whose landmark-ratio extraction is
# established, not merely "likely feasible" — see module docstring.
_ESTABLISHED_POSES = frozenset({"FRONT_FACE"})


def _downgrade(level: str) -> str:
    index = RELIABILITY_LEVELS.index(level)
    return RELIABILITY_LEVELS[min(index + 1, len(RELIABILITY_LEVELS) - 1)]


def assess_reliability(pose_type: str, validation_details: dict | None) -> str:
    """Return the `High`/`Medium`/`Low` reliability for a measurement from `pose_type`.

    Args:
        pose_type: One of the seven confirmed `pose_type` values.
        validation_details: The pose image's Phase 4
            `validation_details` payload (`capture.validation_details`
            shape), or `None` if unavailable — treated as "no additional
            quality signal", not as a failure.
    """
    base = "High" if pose_type in _ESTABLISHED_POSES else "Medium"

    if validation_details is None:
        return base

    quality_signals = (
        validation_details.get("sharpness", {}).get("passed", True),
        validation_details.get("lighting", {}).get("passed", True),
        validation_details.get("overall_usable", True),
    )
    if not all(quality_signals):
        return _downgrade(base)
    return base
