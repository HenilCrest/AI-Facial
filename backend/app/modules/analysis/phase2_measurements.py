"""Phase 2 extension of `facial_analyses.measurements` (P2-DB-005).

`PHASE2_DATABASE.md` §6.2/§7 extends Phase 1's existing `measurements`
JSONB column (no schema change — same column) to carry per-feature,
per-measurement, multi-pose provenance. This is a distinct shape from
Phase 1's flat `FacialMeasurements` (`app.modules.analysis.cv.opencv_service`)
produced by the single-photo (`capture_model = legacy`) pipeline — the
two are never mixed in the same row (CLAUDE.md §3.4.2, no hybrid
report model).

No measurement formula, reference/ideal value, true-3D claim, or
demographic norm is ever written into this structure
(`PHASE2_SCORING_SPEC.md` §5, §9, §22) — `build_measurement` accepts
only the fields §6.2/§7 define, so there is no field to smuggle one
into.
"""

from typing import Any, TypedDict

from app.db.models.pose_image import POSE_TYPES

RELIABILITY_LEVELS = ("High", "Medium", "Low")
FUSION_TYPES = ("single-pose", "multi-pose-fused")

_POSE_TYPES_SET = frozenset(POSE_TYPES)

_MEASUREMENT_KEYS = frozenset(
    {
        "id",
        "type",
        "raw_value",
        "normalized_value",
        "unit",
        "source_poses",
        "reliability",
        "fusion",
        "algorithm_version",
        "cross_view_agreement",
    }
)


class CrossViewAgreement(TypedDict):
    evaluated: bool
    disagreement_detected: bool


class Measurement(TypedDict, total=False):
    id: str
    type: str
    raw_value: float
    normalized_value: float | None
    unit: str | None
    source_poses: list[str]
    reliability: str
    fusion: str
    algorithm_version: str
    cross_view_agreement: CrossViewAgreement


class FeatureMeasurements(TypedDict):
    measurements: list[Measurement]


def build_measurement(
    *,
    id: str,  # noqa: A002 — matches the §6.2 field name exactly
    type: str,  # noqa: A002
    raw_value: float,
    normalized_value: float | None,
    unit: str | None,
    source_poses: list[str],
    reliability: str,
    fusion: str,
    algorithm_version: str,
    cross_view_agreement: CrossViewAgreement | None = None,
) -> Measurement:
    """Construct one `measurements[]` entry matching §6.2/§7 exactly.

    Raises:
        ValueError: `reliability`/`fusion` is outside the confirmed
            enums, or `source_poses` contains a value that isn't one of
            the seven confirmed pose types.
    """
    if reliability not in RELIABILITY_LEVELS:
        raise ValueError(f"reliability must be one of {RELIABILITY_LEVELS}, got {reliability!r}")
    if fusion not in FUSION_TYPES:
        raise ValueError(f"fusion must be one of {FUSION_TYPES}, got {fusion!r}")
    unknown_poses = set(source_poses) - _POSE_TYPES_SET
    if unknown_poses:
        raise ValueError(f"source_poses contains unknown pose type(s): {sorted(unknown_poses)}")

    measurement = Measurement(
        id=id,
        type=type,
        raw_value=raw_value,
        normalized_value=normalized_value,
        unit=unit,
        source_poses=list(source_poses),
        reliability=reliability,
        fusion=fusion,
        algorithm_version=algorithm_version,
    )
    if cross_view_agreement is not None:
        measurement["cross_view_agreement"] = cross_view_agreement
    return measurement


def write_measurements(features: dict[str, list[Measurement]]) -> dict[str, Any]:
    """Validate and serialize the full `measurements` JSONB payload.

    Args:
        features: mapping of feature key -> list of `Measurement` entries
            already built via `build_measurement`.

    Raises:
        ValueError: any measurement entry carries an unrecognized key
            (the surface a reference/ideal/demographic-norm value would
            take, per the hard prohibition in §6.2).
    """
    payload: dict[str, Any] = {}
    for feature, measurements in features.items():
        for measurement in measurements:
            unexpected = set(measurement.keys()) - _MEASUREMENT_KEYS
            if unexpected:
                raise ValueError(
                    f"measurement for feature {feature!r} has unrecognized "
                    f"keys: {sorted(unexpected)}"
                )
        payload[feature] = {"measurements": [dict(m) for m in measurements]}
    return payload


def read_measurements(raw: dict[str, Any]) -> dict[str, FeatureMeasurements]:
    """Parse a JSONB-sourced `measurements` dict back into typed feature entries.

    Raises:
        ValueError: `raw` does not match the expected per-feature shape.
    """
    result: dict[str, FeatureMeasurements] = {}
    for feature, value in raw.items():
        if not isinstance(value, dict) or "measurements" not in value:
            raise ValueError(f"feature {feature!r} is missing a 'measurements' list")
        result[feature] = FeatureMeasurements(measurements=list(value["measurements"]))
    return result
