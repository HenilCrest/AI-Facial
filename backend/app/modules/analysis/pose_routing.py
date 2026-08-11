"""Pose-to-feature routing table (P2-CV-004, `PHASE2_ARCHITECTURE.md` §8).

`POSE_FEATURE_ROUTING` is the routing table verbatim: each of the eleven
report features (`app.core.report_features.REPORT_FEATURES`) draws
evidence only from the pose types the architecture doc names as relevant
to it, never all seven uniformly. This is the *scoping* table (which
poses are conceptually relevant to a feature) — a narrower, separate
mapping (`FEATURE_SIGNAL_SOURCES` in `cv/phase2_extraction.py`) tracks
which of those poses this codebase can currently derive an actual
geometric signal from (per §7.1's feasibility classification); the two
are allowed to diverge (a feature can be "relevant" to a pose the CV
stage doesn't yet extract a defensible measurement from) but the routing
table itself must match §8 exactly.
"""

from app.core.report_features import REPORT_FEATURES
from app.db.models.pose_image import POSE_TYPES

_POSE_TYPES_SET = frozenset(POSE_TYPES)

POSE_FEATURE_ROUTING: dict[str, tuple[str, ...]] = {
    "hair": ("FRONT_FACE", "TOP_OF_HEAD"),
    "brows": ("FRONT_FACE", "LEFT_45", "RIGHT_45"),
    "eyes": ("FRONT_FACE", "LEFT_45", "RIGHT_45", "SMILE"),
    "nose": ("FRONT_FACE", "LEFT_PROFILE", "RIGHT_PROFILE", "LEFT_45", "RIGHT_45"),
    "cheeks": ("FRONT_FACE", "LEFT_45", "RIGHT_45"),
    "jaw": ("FRONT_FACE", "LEFT_PROFILE", "RIGHT_PROFILE", "LEFT_45", "RIGHT_45"),
    "lips": ("FRONT_FACE", "SMILE", "LEFT_PROFILE", "RIGHT_PROFILE"),
    "chin": ("FRONT_FACE", "LEFT_PROFILE", "RIGHT_PROFILE"),
    "skin": (
        "FRONT_FACE",
        "LEFT_PROFILE",
        "RIGHT_PROFILE",
        "LEFT_45",
        "RIGHT_45",
        "SMILE",
        "TOP_OF_HEAD",
    ),
    "neck": ("FRONT_FACE", "LEFT_PROFILE", "RIGHT_PROFILE"),
    "ears": ("LEFT_PROFILE", "RIGHT_PROFILE"),
}

# Fail fast at import time if this table ever drifts from the fixed
# eleven-feature/seven-pose sets it's built on top of.
assert set(POSE_FEATURE_ROUTING) == set(REPORT_FEATURES)
for _poses in POSE_FEATURE_ROUTING.values():
    assert set(_poses) <= _POSE_TYPES_SET


def get_relevant_poses(feature: str) -> tuple[str, ...]:
    """Return the pose types §8 names as relevant to `feature`.

    Raises:
        KeyError: `feature` isn't one of the eleven fixed report features.
    """
    return POSE_FEATURE_ROUTING[feature]
