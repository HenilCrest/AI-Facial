"""Unit tests for prompt construction (TASK-8.5)."""

from app.modules.analysis.ai.prompt_builder import PROMPT_VERSION, build_prompt
from app.modules.analysis.cv.opencv_service import FacialMeasurements
from app.modules.questionnaire.config import FEATURE_AREAS

_MEASUREMENTS: FacialMeasurements = {
    "face_width_to_height_ratio": 0.85,
    "face_shape": "oval",
    "symmetry_score": 0.92,
    "interocular_distance_ratio": 0.16,
    "eye_width_ratio": 0.12,
    "nose_width_ratio": 0.2,
    "nose_length_ratio": 0.25,
    "mouth_width_ratio": 0.45,
    "lip_fullness_ratio": 0.3,
    "jaw_width_ratio": 0.8,
    "chin_width_ratio": 0.3,
    "brow_to_eye_gap_ratio": 0.05,
    "facial_thirds": {"upper": 0.33, "middle": 0.34, "lower": 0.33},
}

_RESPONSES = {
    "q_goal": "General curiosity",
    "q_concern_areas": ["Skin", "Jaw"],
    "q_skin_type": "Combination",
}


class TestBuildPrompt:
    def test_tags_the_current_prompt_version(self) -> None:
        prompt = build_prompt(_MEASUREMENTS, _RESPONSES)

        assert prompt.version == PROMPT_VERSION

    def test_includes_every_feature_area(self) -> None:
        prompt = build_prompt(_MEASUREMENTS, _RESPONSES)

        for area in FEATURE_AREAS:
            assert area.lower() in prompt.text

    def test_includes_measurement_values(self) -> None:
        prompt = build_prompt(_MEASUREMENTS, _RESPONSES)

        assert "face_shape: oval" in prompt.text
        assert "symmetry_score: 0.92" in prompt.text

    def test_includes_questionnaire_context(self) -> None:
        prompt = build_prompt(_MEASUREMENTS, _RESPONSES)

        assert "q_goal: General curiosity" in prompt.text
        assert "q_skin_type: Combination" in prompt.text

    def test_handles_empty_questionnaire_context(self) -> None:
        prompt = build_prompt(_MEASUREMENTS, {})

        assert "(no questionnaire context provided)" in prompt.text

    def test_is_deterministic_given_identical_input(self) -> None:
        first = build_prompt(_MEASUREMENTS, _RESPONSES)
        second = build_prompt(_MEASUREMENTS, _RESPONSES)

        assert first == second

    def test_is_deterministic_regardless_of_dict_key_order(self) -> None:
        """JSONB round-tripping doesn't preserve insertion order — the
        prompt must not depend on it either."""
        reordered_responses = {
            "q_skin_type": "Combination",
            "q_goal": "General curiosity",
            "q_concern_areas": ["Skin", "Jaw"],
        }

        first = build_prompt(_MEASUREMENTS, _RESPONSES)
        second = build_prompt(_MEASUREMENTS, reordered_responses)

        assert first.text == second.text
