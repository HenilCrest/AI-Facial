"""Derived-evidence generation orchestration (P2-DERIV-001..004,
`PHASE2_TASKS.md` §15).

Composes the pure CV crop/annotation generation (`cv/derived_evidence.py`)
with storage (`derived_asset_storage.py`) and persistence
(`derived_asset_repository.py`) into one per-analysis pass, called from the
Phase 2 CV stage (`analysis/service.py::_run_phase2_cv_stage`) right after
`measurements` is saved, reusing the same `pose_bytes` already loaded for
CV extraction rather than re-reading pose images from storage.

A P1 "valuable enhancement, exact form not fixed" (`PHASE2_TASKS.md` §15
priority note) — every failure mode here is caught and recorded as a
`'failed'` `analysis_derived_assets` row (or simply logged, for a failure
outside any single feature's scope) rather than propagated, so this can
never affect `facial_analyses.status` or block the scoring stage that
runs after it.
"""

import logging
import uuid

from app.core.report_features import REPORT_FEATURES
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_image import PoseImage
from app.modules.analysis.cv.derived_evidence import generate_derived_evidence
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.derived_asset_storage import DerivedAssetStorage
from app.modules.analysis.pose_routing import get_relevant_poses

logger = logging.getLogger(__name__)


def generate_and_persist_derived_assets(
    analysis: FacialAnalysis,
    pose_images: list[PoseImage],
    pose_bytes: dict[str, bytes],
    storage: DerivedAssetStorage,
    repository: AnalysisDerivedAssetRepository,
) -> None:
    """P2-DERIV-001..004: generate + persist a crop and an annotation asset
    for every one of the eleven report features.

    Writes exactly one `analysis_derived_assets` row per (feature,
    asset_type) pair — 22 rows per analysis — each `'generated'` (with a
    storage_reference) or `'failed'` (without one), per P2-DERIV-001's
    acceptance criteria. `source_pose_image_id` is always the `pose_images`
    row for that feature's primary routed pose
    (`pose_routing.get_relevant_poses(feature)[0]`), which always exists by
    the time this runs — `create_phase2_analysis` requires all seven poses
    `VALID` before an analysis can start (P2-DERIV-003).
    """
    pose_image_id_by_type = {pose_image.pose_type: pose_image.id for pose_image in pose_images}
    results = generate_derived_evidence(pose_bytes)

    for feature in REPORT_FEATURES:
        primary_pose = get_relevant_poses(feature)[0]
        source_pose_image_id = pose_image_id_by_type.get(primary_pose)
        if source_pose_image_id is None:
            # Defensive only — see docstring; every pose type always has a
            # `pose_images` row for a Phase 2 analysis in practice.
            logger.warning(
                "Analysis %s: no pose_images row for %s (feature %s's primary pose); "
                "skipping derived evidence for this feature.",
                analysis.id,
                primary_pose,
                feature,
            )
            continue

        result = results.get(feature)
        _persist_one(
            analysis.id,
            analysis.user_id,
            feature,
            "crop",
            result.crop if result else None,
            source_pose_image_id,
            storage,
            repository,
        )
        _persist_one(
            analysis.id,
            analysis.user_id,
            feature,
            "annotation",
            result.annotation if result else None,
            source_pose_image_id,
            storage,
            repository,
        )


def _persist_one(
    facial_analysis_id: uuid.UUID,
    user_id: uuid.UUID,
    feature: str,
    asset_type: str,
    image_bytes: bytes | None,
    source_pose_image_id: uuid.UUID,
    storage: DerivedAssetStorage,
    repository: AnalysisDerivedAssetRepository,
) -> None:
    if image_bytes is None:
        repository.create_failed(facial_analysis_id, feature, source_pose_image_id, asset_type)
        return
    try:
        storage_reference = storage.save(
            user_id, facial_analysis_id, feature, asset_type, image_bytes
        )
        repository.create_generated(
            facial_analysis_id, feature, source_pose_image_id, asset_type, storage_reference
        )
    except Exception:  # noqa: BLE001 - per-asset boundary; see module docstring
        # A storage write failure (or any other unexpected error) for one
        # asset must never abort the other 21 — each is an independent
        # attempt, exactly like `analysis_derived_assets`' own per-row
        # generated/failed status models it.
        logger.warning(
            "Analysis %s: failed to store %s %s asset.",
            facial_analysis_id,
            feature,
            asset_type,
            exc_info=True,
        )
        repository.create_failed(facial_analysis_id, feature, source_pose_image_id, asset_type)
