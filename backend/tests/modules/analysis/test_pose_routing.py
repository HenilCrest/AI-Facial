"""Tests for the pose-to-feature routing table (P2-CV-004).

Table-driven per the task's Testing Notes: asserts `POSE_FEATURE_ROUTING`
matches `PHASE2_ARCHITECTURE.md` §8 verbatim, not just that it's
internally consistent (the module's own import-time asserts already cover
that).
"""

import pytest

from app.core.report_features import REPORT_FEATURES
from app.modules.analysis.pose_routing import POSE_FEATURE_ROUTING, get_relevant_poses

# Transcribed directly from `PHASE2_ARCHITECTURE.md` §8's table — "(where
# useful)"/"(where relevant)" qualifiers are inclusion, not exclusion, per
# that section's own framing (a pose the table names for a feature).
_DOCUMENTED_ROUTING: dict[str, tuple[str, ...]] = {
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


class TestPoseFeatureRoutingMatchesArchitectureDoc:
    def test_covers_exactly_the_eleven_documented_features(self) -> None:
        assert set(_DOCUMENTED_ROUTING) == set(REPORT_FEATURES)
        assert set(POSE_FEATURE_ROUTING) == set(_DOCUMENTED_ROUTING)

    @pytest.mark.parametrize("feature", sorted(_DOCUMENTED_ROUTING))
    def test_feature_routing_matches_doc_as_a_set(self, feature: str) -> None:
        assert set(POSE_FEATURE_ROUTING[feature]) == set(_DOCUMENTED_ROUTING[feature])


class TestGetRelevantPoses:
    def test_returns_the_routing_table_entry(self) -> None:
        assert get_relevant_poses("ears") == POSE_FEATURE_ROUTING["ears"]

    def test_unknown_feature_raises_key_error(self) -> None:
        with pytest.raises(KeyError):
            get_relevant_poses("not_a_real_feature")
