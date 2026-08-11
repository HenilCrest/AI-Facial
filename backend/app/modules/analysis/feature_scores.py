"""`facial_analyses.feature_scores` population contract (P2-DB-008).

Implements the write-time guarantee `PHASE2_DATABASE.md` §8.2/§8.3
names as a hard rule the database itself cannot enforce (§16 invariant
table): every write always carries all eleven feature keys, and a
feature's `score` is `null` — never `0` or any other numeric
placeholder — whenever `scoring_status` is not `scorable_with_score`
(`PHASE2_SCORING_SPEC.md` §16, §25).
"""

from typing import Any, TypedDict

from app.core.report_features import REPORT_FEATURES

# The eleven fixed report/feature areas — PHASE2_SCORING_SPEC.md §12,
# PHASE2_DATABASE.md §8.3. This set never changes shape at runtime.
FEATURE_KEYS = frozenset(REPORT_FEATURES)

# PHASE2_SCORING_SPEC.md §25: "conceptually distinguishes ... structurally
# non-scorable ... vs. numerically scorable with a score present vs.
# numerically scorable but insufficient evidence" — exact enum values are
# an implementation detail not fixed upstream; `scorable_with_score` is
# the one name §8.2/§16 pins explicitly, the other two are named to match
# its pattern.
SCORING_STATUSES = ("scorable_with_score", "not_scorable", "insufficient_evidence")
SCORABLE_WITH_SCORE = "scorable_with_score"

CONFIDENCE_LEVELS = ("High", "Medium", "Low")


class FeatureScore(TypedDict, total=False):
    scoring_status: str
    score: float | None
    confidence: str | None
    signals: list[str]
    measurements_used: list[str]
    poses_used: list[str]
    explanation_inputs: dict[str, Any]


def build_feature_score(
    *,
    scoring_status: str,
    score: float | None,
    confidence: str | None,
    signals: list[str],
    measurements_used: list[str],
    poses_used: list[str],
    explanation_inputs: dict[str, Any],
) -> FeatureScore:
    """Construct one per-feature entry matching §25 exactly.

    Raises:
        ValueError: `scoring_status`/`confidence` is outside the confirmed
            enums, or `score` is a numeric placeholder for an unavailable
            score (the exact hard rule from §8.2/§16: `score` must be
            `None` whenever `scoring_status != 'scorable_with_score'`,
            and must be a real number when it is).
    """
    if scoring_status not in SCORING_STATUSES:
        raise ValueError(
            f"scoring_status must be one of {SCORING_STATUSES}, got {scoring_status!r}"
        )
    if confidence is not None and confidence not in CONFIDENCE_LEVELS:
        raise ValueError(f"confidence must be one of {CONFIDENCE_LEVELS}, got {confidence!r}")
    if scoring_status == SCORABLE_WITH_SCORE:
        if score is None:
            raise ValueError("score must not be None when scoring_status is 'scorable_with_score'")
    elif score is not None:
        raise ValueError(
            f"score must be None when scoring_status is {scoring_status!r} "
            f"(got numeric placeholder {score!r}) — PHASE2_SCORING_SPEC.md §16"
        )

    return FeatureScore(
        scoring_status=scoring_status,
        score=score,
        confidence=confidence,
        signals=list(signals),
        measurements_used=list(measurements_used),
        poses_used=list(poses_used),
        explanation_inputs=dict(explanation_inputs),
    )


def write_feature_scores(features: dict[str, FeatureScore]) -> dict[str, Any]:
    """Validate the full `feature_scores` JSONB payload before persisting it.

    Raises:
        ValueError: `features` is missing any of the eleven fixed keys,
            carries an unrecognized key, or any entry violates the
            `score`/`scoring_status` hard rule (re-checked here even
            though `build_feature_score` already enforces it, since a
            caller could otherwise hand-assemble a dict bypassing it).
    """
    actual_keys = set(features.keys())
    missing = FEATURE_KEYS - actual_keys
    if missing:
        raise ValueError(f"feature_scores missing required feature keys: {sorted(missing)}")
    unexpected = actual_keys - FEATURE_KEYS
    if unexpected:
        raise ValueError(f"feature_scores has unrecognized feature keys: {sorted(unexpected)}")

    payload: dict[str, Any] = {}
    for feature, entry in features.items():
        scoring_status = entry["scoring_status"]
        score = entry.get("score")
        if scoring_status == SCORABLE_WITH_SCORE and score is None:
            raise ValueError(f"feature {feature!r}: score must not be None when scorable")
        if scoring_status != SCORABLE_WITH_SCORE and score is not None:
            raise ValueError(
                f"feature {feature!r}: score must be None when scoring_status is "
                f"{scoring_status!r} (got {score!r})"
            )
        payload[feature] = dict(entry)
    return payload


_PUBLIC_KEYS = ("scoring_status", "score", "confidence")


def to_public_view(features: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Strip internal-only traceability fields for the API boundary (P2-SCORE-009).

    `signals`, `measurements_used`, `poses_used`, and `explanation_inputs`
    exist to support LLM explainability and internal debugging only
    (`PHASE2_API_SPEC.md` §15.2) — never returned to a client.
    """
    return {
        feature: {key: entry.get(key) for key in _PUBLIC_KEYS} for feature, entry in features.items()
    }


def read_feature_scores(raw: dict[str, Any]) -> dict[str, FeatureScore]:
    """Parse a JSONB-sourced `feature_scores` dict back into typed entries.

    Raises:
        ValueError: `raw` is missing any of the eleven fixed keys.
    """
    actual_keys = set(raw.keys())
    missing = FEATURE_KEYS - actual_keys
    if missing:
        raise ValueError(f"feature_scores missing required feature keys: {sorted(missing)}")
    return {feature: FeatureScore(**raw[feature]) for feature in raw}  # type: ignore[typeddict-item]
