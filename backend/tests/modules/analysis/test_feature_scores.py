"""Unit tests for the feature_scores population contract (P2-DB-008)."""

from collections.abc import Callable

import pytest

from app.modules.analysis.feature_scores import (
    FEATURE_KEYS,
    FeatureScore,
    build_feature_score,
    read_feature_scores,
    write_feature_scores,
)


def _scorable(score: float = 72.5) -> FeatureScore:
    return build_feature_score(
        scoring_status="scorable_with_score",
        score=score,
        confidence="High",
        signals=["bilateral_symmetry"],
        measurements_used=["jaw-angle-1"],
        poses_used=["FRONT_FACE"],
        explanation_inputs={"reason": "profile-angle consistency"},
    )


def _not_scorable() -> FeatureScore:
    return build_feature_score(
        scoring_status="not_scorable",
        score=None,
        confidence=None,
        signals=[],
        measurements_used=[],
        poses_used=[],
        explanation_inputs={},
    )


def _all_eleven(builder: Callable[[], FeatureScore] = _scorable) -> dict[str, FeatureScore]:
    return {feature: builder() for feature in FEATURE_KEYS}


def test_all_eleven_keys_present_round_trips() -> None:
    features = _all_eleven()
    stored = write_feature_scores(features)
    parsed = read_feature_scores(stored)
    assert set(parsed.keys()) == FEATURE_KEYS


def test_write_rejects_missing_feature_key() -> None:
    features = _all_eleven()
    del features["ears"]
    with pytest.raises(ValueError, match="missing required feature keys"):
        write_feature_scores(features)


def test_write_rejects_unrecognized_feature_key() -> None:
    features = _all_eleven()
    features["forehead"] = _scorable()
    with pytest.raises(ValueError, match="unrecognized feature keys"):
        write_feature_scores(features)


def test_build_rejects_score_zero_when_not_scorable() -> None:
    with pytest.raises(ValueError, match="score must be None"):
        build_feature_score(
            scoring_status="not_scorable",
            score=0,
            confidence=None,
            signals=[],
            measurements_used=[],
            poses_used=[],
            explanation_inputs={},
        )


def test_build_rejects_score_placeholder_when_insufficient_evidence() -> None:
    with pytest.raises(ValueError, match="score must be None"):
        build_feature_score(
            scoring_status="insufficient_evidence",
            score=0.0,
            confidence="Low",
            signals=[],
            measurements_used=[],
            poses_used=[],
            explanation_inputs={},
        )


def test_build_rejects_none_score_when_scorable() -> None:
    with pytest.raises(ValueError, match="score must not be None"):
        build_feature_score(
            scoring_status="scorable_with_score",
            score=None,
            confidence="High",
            signals=[],
            measurements_used=[],
            poses_used=[],
            explanation_inputs={},
        )


def test_write_rejects_hand_assembled_score_zero_bypassing_builder() -> None:
    """A caller that bypasses build_feature_score entirely must still be caught at write time."""
    features = _all_eleven()
    features["skin"] = {
        "scoring_status": "not_scorable",
        "score": 0,
        "confidence": None,
        "signals": [],
        "measurements_used": [],
        "poses_used": [],
        "explanation_inputs": {},
    }
    with pytest.raises(ValueError, match="score must be None"):
        write_feature_scores(features)


def test_invalid_scoring_status_rejected() -> None:
    with pytest.raises(ValueError, match="scoring_status"):
        build_feature_score(
            scoring_status="maybe_scorable",
            score=None,
            confidence=None,
            signals=[],
            measurements_used=[],
            poses_used=[],
            explanation_inputs={},
        )


def test_invalid_confidence_rejected() -> None:
    with pytest.raises(ValueError, match="confidence"):
        build_feature_score(
            scoring_status="scorable_with_score",
            score=50.0,
            confidence="Extremely High",
            signals=[],
            measurements_used=[],
            poses_used=[],
            explanation_inputs={},
        )


def test_mixed_scorable_and_not_scorable_features() -> None:
    features = _all_eleven()
    features["ears"] = _not_scorable()
    stored = write_feature_scores(features)
    assert stored["ears"]["score"] is None
    assert stored["hair"]["score"] == 72.5
