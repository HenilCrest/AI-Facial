"""Before/After generation orchestration (P2-BA-002/003/004/005/006/009,
`PHASE2_TASKS.md` §16).

`generate_before_after_for_analysis` is the orchestrator-triggered branch
(P2-BA-002) — called from `analysis/router.py::run_pipeline_in_background`
once the enriched report (with its recommendation content, P2-RPT-007) is
ready, never from a client-callable endpoint. `run_attempt` performs one
attempt's actual generation work and is shared with the retry path
(`report/service.py::request_before_after_retry` creates the row; the
router schedules `run_attempt` as a background task the same way
`report/router.py::_run_render_in_background` does for PDF rendering).

Every attempt runs in its own DB session and never lets an exception
escape (P2-BA-009: a Before/After failure must have zero effect on
`facial_analyses.status`/`analysis_content`/PDF availability) — mirroring
`report/router.py::prefetch_report_pdf`'s own isolation posture.
"""

from __future__ import annotations

import logging
import uuid

from app.core.config import Settings
from app.core.observability import record_stage_failure, stage_timer
from app.core.storage.base import StorageError
from app.core.storage.factory import get_storage_backend
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.pose_image import PoseImage
from app.db.session import SessionLocal
from app.modules.analysis.before_after_eligibility import determine_eligible_features
from app.modules.analysis.before_after_provider import (
    BeforeAfterGenerationOutcome,
    BeforeAfterGenerationRequest,
    build_before_after_provider,
)
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.before_after_storage import BeforeAfterStorage
from app.modules.analysis.pose_routing import get_relevant_poses
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.capture.repository import PoseImageRepository

logger = logging.getLogger(__name__)

# An attempt already in one of these states must not be duplicated by a
# second orchestrator trigger (e.g. a retried Start Analysis) — only a
# `failed` (or absent) attempt is eligible for a fresh one, matching the
# retry endpoint's own idempotency posture (P2-BA-010).
_IN_FLIGHT_OR_SETTLED_STATUSES = ("pending", "generating", "generated")


def generate_before_after_for_analysis(analysis_id: uuid.UUID, settings: Settings) -> None:
    """P2-BA-002: the orchestrator-triggered generation branch.

    Runs as a branch off the finished report — called after
    `prefetch_report_pdf` so the enriched `analysis_content` (with
    recommendations) is available for eligibility determination (P2-BA-001).
    Never blocks or affects analysis/report completion: this always runs
    after `facial_analyses.status` is already `completed`, in its own DB
    session, and never raises.
    """
    session = SessionLocal()
    started_ids: list[uuid.UUID] = []
    try:
        analysis = FacialAnalysisRepository(session).get_by_id(analysis_id)
        if analysis is None or analysis.analysis_content is None:
            return
        if analysis.pose_capture_set_id is None:
            # Legacy Phase 1 (single-photo) analysis — Before/After is a
            # Phase 2-only feature (`capture_model` seam, CLAUDE.md §3.4.2).
            return

        eligible_features = determine_eligible_features(analysis.analysis_content)
        if not eligible_features:
            logger.info("Analysis %s: no Before/After-eligible features.", analysis_id)
            return

        ba_repo = BeforeAfterAssetRepository(session)
        pose_repo = PoseImageRepository(session)
        pose_images = pose_repo.list_by_capture_set(analysis.pose_capture_set_id)
        pose_image_by_type = {pose_image.pose_type: pose_image for pose_image in pose_images}
        existing = ba_repo.list_latest_by_analysis(analysis_id)

        for feature in eligible_features:
            latest = existing.get(feature)
            if latest is not None and latest.status in _IN_FLIGHT_OR_SETTLED_STATUSES:
                continue  # already attempted/succeeded — idempotent, no duplicate trigger.
            primary_pose = get_relevant_poses(feature)[0]
            pose_image = pose_image_by_type.get(primary_pose)
            if pose_image is None:
                continue
            asset = ba_repo.start_attempt(analysis.id, analysis.user_id, feature, pose_image.id)
            started_ids.append(asset.id)
        session.commit()
    except Exception:
        logger.exception(
            "Analysis %s: Before/After generation branch crashed unexpectedly.", analysis_id
        )
        session.rollback()
        return
    finally:
        session.close()

    for asset_id in started_ids:
        run_attempt(asset_id, settings)


def run_attempt(before_after_asset_id: uuid.UUID, settings: Settings) -> None:
    """Run one `generating` attempt's actual generation work to completion.

    Shared by the orchestrator branch above and the retry endpoint
    (`report/router.py`'s retry route schedules this the same way
    `_run_render_in_background` schedules a PDF render). Own DB session;
    never raises — any failure here is recorded as `before_after_assets.
    status = 'failed'` and nothing else (P2-BA-009).
    """
    session = SessionLocal()
    try:
        ba_repo = BeforeAfterAssetRepository(session)
        asset = ba_repo.get_by_id(before_after_asset_id)
        if asset is None or asset.status != "generating":
            return  # already settled or vanished — nothing to do.

        analysis = FacialAnalysisRepository(session).get_by_id(asset.facial_analysis_id)
        pose_image = PoseImageRepository(session).get_by_id(asset.source_pose_image_id)
        if analysis is None or pose_image is None:
            ba_repo.mark_failed(asset, failure_reason="This visualization could not be generated.")
            session.commit()
            return

        # P2-OBS-004: generation duration, logged per attempt/per feature —
        # mechanism only (BLK-07: meaningful latency data depends on a
        # selected provider; `_attempt_provider_call` currently runs
        # whatever provider `build_before_after_provider` resolves to).
        with stage_timer(
            logger,
            "before_after_generation",
            analysis_id=analysis.id,
            user_id=analysis.user_id,
            feature=asset.feature,
            before_after_asset_id=asset.id,
        ):
            outcome_image_bytes, outcome = _attempt_provider_call(
                analysis, pose_image, asset.feature, settings
            )
        if outcome is None or not outcome.success or outcome_image_bytes is None:
            record_stage_failure("before_after_generation")
            ba_repo.mark_failed(asset, failure_reason="This visualization could not be generated.")
            session.commit()
            return

        image_backend = get_storage_backend(settings, settings.r2_images_bucket_name)
        storage = BeforeAfterStorage(image_backend)
        try:
            storage_reference = storage.save(
                analysis.user_id, analysis.id, asset.feature, outcome_image_bytes
            )
        except StorageError:
            logger.warning(
                "Before/After asset %s: storage write failed.", before_after_asset_id, exc_info=True
            )
            record_stage_failure("before_after_generation")
            ba_repo.mark_failed(asset, failure_reason="This visualization could not be generated.")
            session.commit()
            return

        ba_repo.mark_generated(
            asset,
            storage_reference=storage_reference,
            provider=outcome.provider,
            provider_model_version=outcome.provider_model_version,
            generation_params=outcome.generation_params,
        )
        session.commit()
    except Exception:
        logger.exception(
            "Before/After asset %s: generation run crashed unexpectedly.", before_after_asset_id
        )
        record_stage_failure("before_after_generation")
        session.rollback()
    finally:
        session.close()


def _attempt_provider_call(
    analysis: FacialAnalysis, pose_image: PoseImage, feature: str, settings: Settings
) -> tuple[bytes | None, BeforeAfterGenerationOutcome | None]:
    """Read the source pose image and call the generation provider.

    Isolated in its own try/except so a source-read failure or an
    unexpected provider exception is indistinguishable, from the caller's
    perspective, from a normal `success=False` outcome — both simply
    result in a `failed` attempt (P2-BA-009), never a propagated exception.
    """
    try:
        image_backend = get_storage_backend(settings, settings.r2_images_bucket_name)
        source_bytes = image_backend.read(pose_image.storage_reference)
        recommendation_text = _extract_recommendation_text(analysis.analysis_content, feature)
        provider = build_before_after_provider(settings)
        request = BeforeAfterGenerationRequest(
            feature=feature,
            recommendation_text=recommendation_text,
            source_image_bytes=source_bytes,
        )
        outcome = provider.generate(request)
        return outcome.image_bytes, outcome
    except Exception:
        logger.warning(
            "Analysis %s: Before/After generation attempt raised for feature %s.",
            analysis.id,
            feature,
            exc_info=True,
        )
        return None, None


def _extract_recommendation_text(analysis_content: dict | None, feature: str) -> str:
    """Best-effort join of `analysis_content[feature]`'s recommendation
    strings — the "approved recommendation" the generation request is
    grounded in (P2-BA-002). Empty string when absent; never raises."""
    if not analysis_content:
        return ""
    area = analysis_content.get(feature)
    if not isinstance(area, dict):
        return ""
    recommendations = area.get("recommendations")
    if isinstance(recommendations, str):
        return recommendations
    if isinstance(recommendations, list):
        return " ".join(item for item in recommendations if isinstance(item, str))
    return ""
