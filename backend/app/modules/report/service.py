"""Report orchestration service (TASK-10.4): report content/list lookups and
generate-on-demand PDF orchestration (TASK-10.2 -> TASK-10.3 -> TASK-10.1),
triggered from the download endpoint (TASK-10.7) when no `generated`
`report_files` row yet exists, per `ARCHITECTURE.md` §10 ("PDF generation is
retryable on demand").

Ownership enforcement here deliberately does not distinguish "resource does
not exist" from "resource belongs to someone else" — both raise the same
`NotFoundError` — per `API_SPEC.md` §13's explicit anti-enumeration rule for
the Report APIs ("a report belonging to another user returns `403`/`404`
identically to a nonexistent report"). This is a narrower rule than the
Payment module's (which does distinguish `403` vs `404`); Report is the one
module `API_SPEC.md` calls this out for by name.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.observability import record_stage_failure, stage_timer
from app.core.report_features import REPORT_FEATURES
from app.core.storage.base import StorageBackend, StorageError
from app.core.storage.r2_storage import PRESIGNED_URL_EXPIRY_SECONDS
from app.db.models.before_after_asset import BeforeAfterAsset
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.report_file import ReportFile
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.before_after_repository import BeforeAfterAssetRepository
from app.modules.analysis.derived_asset_repository import AnalysisDerivedAssetRepository
from app.modules.analysis.feature_scores import to_public_view
from app.modules.analysis.repository import FacialAnalysisRepository
from app.modules.capture.repository import PoseImageRepository
from app.modules.questionnaire.repository import QuestionnaireRepository
from app.modules.report.enrichment import SupportsGenerate, enrich_analysis_content
from app.modules.report.image_crops import build_feature_crops
from app.modules.report.pdf_generator import (
    TEMPLATE_VERSION,
    ReportGenerationError,
    generate_report_pdf,
)
from app.modules.report.repository import ReportFileRepository
from app.modules.report.storage import ReportStorage
from app.modules.upload.repository import UploadedImageRepository

logger = logging.getLogger(__name__)


class ReportFileMissingError(Exception):
    """A `generated` report_files row's stored PDF could not be read.

    Caught by the router and turned into the same `202 pending` shape a
    genuinely in-progress generation gets (`API_SPEC.md` §8.13) — the row
    has already been marked `failed` by the time this is raised, so the
    client's next request starts a fresh generation cycle.
    """


_BEFORE_AFTER_FAILURE_MESSAGE = "This visualization could not be generated."
_BEFORE_AFTER_AI_LABEL = "AI-generated / simulated"


@dataclass(frozen=True)
class BeforeAfterRetryState:
    """The result of resolving a Before/After retry request (P2-BA-010,
    `PHASE2_API_SPEC.md` §20.3-§20.4)."""

    feature: str
    status: str  # always "generating" — a successful retry request's post-state
    asset_id: uuid.UUID
    # True only when this call created the new attempt — mirrors
    # `DownloadState.just_created` below, so the router schedules exactly
    # one background generation run per retry, not one per poll that
    # observes an already-`generating` attempt.
    just_created: bool = False


@dataclass(frozen=True)
class DownloadState:
    """The result of resolving a download request (§8.13's `ready`/`pending` split)."""

    status: str  # "ready" | "pending"
    report_file: ReportFile
    # True only when this call is the one that created the `pending` row —
    # lets the router schedule exactly one background render per generation
    # cycle, rather than re-scheduling on every poll that observes `pending`.
    just_created: bool = False


class ReportService:
    """Business logic for the Report Module."""

    def __init__(
        self,
        analysis_repository: FacialAnalysisRepository,
        report_file_repository: ReportFileRepository,
        storage: ReportStorage,
        image_repository: UploadedImageRepository,
        image_storage: StorageBackend,
        questionnaire_repository: QuestionnaireRepository,
        enrichment_client: SupportsGenerate | None = None,
        derived_asset_repository: AnalysisDerivedAssetRepository | None = None,
        pose_image_repository: PoseImageRepository | None = None,
        before_after_repository: BeforeAfterAssetRepository | None = None,
    ) -> None:
        self._analysis_repository = analysis_repository
        self._report_file_repository = report_file_repository
        self._storage = storage
        # Reads the user's *original* uploaded photo (the images bucket,
        # not the reports bucket `storage` above) so `render_and_store` can
        # derive a per-feature-area crop for the PDF (image_crops.py).
        # Read-only here — the Upload module (Phase 7) owns writing to it.
        self._image_repository = image_repository
        self._image_storage = image_storage
        # For content enrichment (enrichment.py) — the questionnaire
        # context it grounds its prompt in. Read-only here, same posture
        # as `image_repository` above.
        self._questionnaire_repository = questionnaire_repository
        # `None` when no local Ollama runtime is configured
        # (`router.py::_build_enrichment_client`) — the enrichment step is
        # skipped entirely in that case (see `_build_pdf_content`), not
        # attempted-and-failed.
        self._enrichment_client = enrichment_client
        # Phase 9 (P2-DERIV-004) — `None` at every existing construction
        # site this class already had before Phase 9 (tests, older callers),
        # so `get_visual_evidence_derived` degrades to an empty list rather
        # than requiring every caller to be updated.
        self._derived_asset_repository = derived_asset_repository
        self._pose_image_repository = pose_image_repository
        # Phase 10 (P2-BA-008/010) — same optional-injection, empty-degrades
        # posture as `derived_asset_repository` above.
        self._before_after_repository = before_after_repository

    def list_reports(
        self, user_id: uuid.UUID, page: int, page_size: int
    ) -> tuple[list[FacialAnalysis], int]:
        """List the caller's own analyses for the dashboard (§8.11)."""
        return self._analysis_repository.list_by_user(user_id, page, page_size)

    def get_subject_names(self, analyses: list[FacialAnalysis]) -> dict[uuid.UUID, str | None]:
        """Map each analysis id → `q_name` from its questionnaire (or `None`).

        Used by `GET /api/v1/reports` so the dashboard can show the subject
        name without a separate round-trip. Older response sets without
        `q_name` yield `None`.
        """
        response_ids = [a.questionnaire_response_id for a in analyses]
        rows = self._questionnaire_repository.list_by_ids(response_ids)
        by_id = {row.id: row for row in rows}
        names: dict[uuid.UUID, str | None] = {}
        for analysis in analyses:
            row = by_id.get(analysis.questionnaire_response_id)
            name: str | None = None
            if row is not None and isinstance(row.responses, dict):
                raw = row.responses.get("q_name")
                if isinstance(raw, str):
                    stripped = raw.strip()
                    name = stripped or None
            names[analysis.id] = name
        return names

    def get_before_after_availability(self, analyses: list[FacialAnalysis]) -> set[uuid.UUID]:
        """Return the subset of `analyses`' ids that have any Before/After
        attempt at all (P2-DASH-001) — backs `before_after_available` on
        each `GET /reports` list row. A legacy analysis never has one
        (Before/After is keyed off pose images that only exist for
        `capture_model: phase2`), so this degrades to an empty set both
        when no analyses have `pose_capture_set_id` set and when no
        `before_after_repository` was injected (mirrors the same
        optional-injection posture as `get_before_after_available_features`).
        """
        if self._before_after_repository is None:
            return set()
        phase2_ids = [a.id for a in analyses if a.pose_capture_set_id is not None]
        if not phase2_ids:
            return set()
        return self._before_after_repository.list_analysis_ids_with_any_attempt(phase2_ids)

    def count_unlocked_reports(self, user_id: uuid.UUID) -> int:
        """Unlocked-report count for dashboard summary cards."""
        return self._analysis_repository.count_unlocked_by_user(user_id)

    def get_report_detail(self, user_id: uuid.UUID, analysis_id: uuid.UUID) -> FacialAnalysis:
        """Fetch the caller's own analysis for `GET /api/v1/reports/{id}` (§8.12).

        Raises:
            NotFoundError: No such analysis, or it belongs to someone else.
        """
        return self._get_owned_analysis_or_404(user_id, analysis_id)

    def get_visual_evidence_derived(
        self, user_id: uuid.UUID, analysis_id: uuid.UUID
    ) -> list[dict[str, Any]]:
        """Signed-URL descriptors for `analysis_id`'s generated derived assets
        (crops/annotations), for `visual_evidence.derived`
        (P2-DERIV-004, `PHASE2_API_SPEC.md` §19.1).

        Always a list, empty when there are none — never an error
        (`PHASE2_API_SPEC.md` §19.1: "may be an empty array... any of these
        is a valid response"). The caller (`router.py`) is responsible for
        only calling this once `analysis.is_unlocked` is confirmed, matching
        every other unlocked-only field in this response.

        Raises:
            NotFoundError: No such analysis, or it belongs to someone else.
        """
        analysis = self._get_owned_analysis_or_404(user_id, analysis_id)
        if self._derived_asset_repository is None or self._pose_image_repository is None:
            return []

        assets = self._derived_asset_repository.list_generated_by_analysis(analysis.id)
        if not assets:
            return []

        pose_images = self._pose_image_repository.list_by_capture_set(analysis.pose_capture_set_id)
        pose_type_by_id = {pose_image.id: pose_image.pose_type for pose_image in pose_images}
        expires_at = (
            datetime.now(UTC) + timedelta(seconds=PRESIGNED_URL_EXPIRY_SECONDS)
        ).isoformat()

        descriptors: list[dict[str, Any]] = []
        for asset in assets:
            if asset.storage_reference is None:
                continue
            try:
                url = self._image_storage.get_url(asset.storage_reference)
            except StorageError:
                logger.warning(
                    "Report %s: could not build a signed URL for derived asset %s; omitting it.",
                    analysis_id,
                    asset.id,
                    exc_info=True,
                )
                continue
            descriptors.append(
                {
                    "asset_id": str(asset.id),
                    "feature": asset.feature,
                    "asset_type": asset.asset_type,
                    "source_pose": pose_type_by_id.get(asset.source_pose_image_id),
                    "url": url,
                    "expires_at": expires_at,
                }
            )
        return descriptors

    def get_before_after_available_features(
        self, user_id: uuid.UUID, analysis_id: uuid.UUID
    ) -> list[str]:
        """`before_after_available_features` for `GET /reports/{id}` (P2-PAY-002,
        `PHASE2_API_SPEC.md` §18.1) — the lightweight, post-payment-only list of
        features that have **any** Before/After attempt at all, regardless of its
        generation status. Full per-feature detail is fetched separately via
        `GET /reports/{id}/before-after` (§20) only when the user opens that view.

        Always a list, empty when there are none — never an error, mirroring
        `get_visual_evidence_derived`'s posture. The caller (`router.py`) is
        responsible for only calling this once `analysis.is_unlocked` is
        confirmed, matching every other unlocked-only field in this response.

        Raises:
            NotFoundError: No such analysis, or it belongs to someone else.
        """
        analysis = self._get_owned_analysis_or_404(user_id, analysis_id)
        if self._before_after_repository is None:
            return []
        latest_by_feature = self._before_after_repository.list_latest_by_analysis(analysis.id)
        return sorted(latest_by_feature.keys())

    def get_before_after_status(
        self, user_id: uuid.UUID, analysis_id: uuid.UUID
    ) -> dict[str, dict[str, Any]]:
        """`GET /reports/{id}/before-after` (P2-BA-008, `PHASE2_API_SPEC.md` §20.2).

        Pre-payment: only `{"available": true, "is_locked": true}` per
        feature that has at least one attempt — no status, no images
        (§20.2's deliberately minimized locked contract). Post-payment: the
        full lifecycle per feature, with `before`/`after` always separate
        keys and `after.label` always present on a `generated` entry.

        A feature absent from the returned map has no eligible Before/After
        for this analysis at all — distinguishable from a locked-but-eligible
        feature by key presence/absence, per §20.2.

        Raises:
            NotFoundError: No such analysis, or it belongs to someone else.
        """
        analysis = self._get_owned_analysis_or_404(user_id, analysis_id)
        if self._before_after_repository is None:
            return {}

        latest_by_feature = self._before_after_repository.list_latest_by_analysis(analysis.id)
        if not latest_by_feature:
            return {}

        if not analysis.is_unlocked:
            return {
                feature: {"available": True, "is_locked": True} for feature in latest_by_feature
            }

        return {
            feature: self._describe_before_after_entry(asset)
            for feature, asset in latest_by_feature.items()
        }

    def _describe_before_after_entry(self, asset: BeforeAfterAsset) -> dict[str, Any]:
        if asset.status == "failed":
            return {"status": "failed", "failure_message": _BEFORE_AFTER_FAILURE_MESSAGE}
        if asset.status in ("pending", "generating"):
            return {"status": asset.status}

        # "generated" — before/after always visibly separate keys (§20.2).
        expires_at = (
            datetime.now(UTC) + timedelta(seconds=PRESIGNED_URL_EXPIRY_SECONDS)
        ).isoformat()
        entry: dict[str, Any] = {
            "status": "generated",
            "provider_model_version": asset.provider_model_version,
        }
        try:
            before_pose_image = (
                self._pose_image_repository.get_by_id(asset.source_pose_image_id)
                if self._pose_image_repository
                else None
            )
            if before_pose_image is not None and before_pose_image.storage_reference:
                entry["before"] = {
                    "asset_id": str(before_pose_image.id),
                    "url": self._image_storage.get_url(before_pose_image.storage_reference),
                    "expires_at": expires_at,
                }
        except StorageError:
            logger.warning(
                "Before/After asset %s: could not build a signed URL for the Before image.",
                asset.id,
                exc_info=True,
            )
        try:
            if asset.generated_storage_reference:
                entry["after"] = {
                    "asset_id": str(asset.id),
                    "url": self._image_storage.get_url(asset.generated_storage_reference),
                    "expires_at": expires_at,
                    "label": _BEFORE_AFTER_AI_LABEL,
                }
        except StorageError:
            logger.warning(
                "Before/After asset %s: could not build a signed URL for the After image.",
                asset.id,
                exc_info=True,
            )
        return entry

    def request_before_after_retry(
        self, user_id: uuid.UUID, analysis_id: uuid.UUID, feature: str
    ) -> BeforeAfterRetryState:
        """`POST /reports/{id}/before-after/{feature}/retry` (P2-BA-010,
        `PHASE2_API_SPEC.md` §20.3-§20.4).

        Does not require `is_unlocked = true` — retry is about generation,
        not visibility (§20.3, register BLK-24). Only creates the new
        `before_after_assets` row; the caller (router) is responsible for
        scheduling the actual generation run as a background task, exactly
        mirroring `get_download`/`_run_render_in_background`'s split.

        Raises:
            NotFoundError: No such analysis, it belongs to someone else, or
                `feature` isn't one of the eleven report features.
            ConflictError: The feature has no prior attempt, or its latest
                attempt isn't `failed` (`generated`/`pending` reject with
                `409`; an in-flight `generating` attempt returns its
                existing state instead, per the idempotency contract).
        """
        if feature not in REPORT_FEATURES:
            raise NotFoundError("Not a recognized feature area.")
        analysis = self._get_owned_analysis_or_404(user_id, analysis_id)
        if self._before_after_repository is None:
            raise ConflictError(
                "This visualization is not ready to retry.",
                errors=[{"field": "feature", "code": "BEFORE_AFTER_NOT_READY"}],
            )

        latest = self._before_after_repository.get_latest_by_feature(analysis.id, feature)
        if latest is None or latest.status not in ("generating", "failed"):
            raise ConflictError(
                "This visualization is not ready to retry.",
                errors=[{"field": "feature", "code": "BEFORE_AFTER_NOT_READY"}],
            )
        if latest.status == "generating":
            # Idempotent no-op: a retry already in flight for this feature.
            return BeforeAfterRetryState(
                feature=feature, status="generating", asset_id=latest.id, just_created=False
            )

        asset = self._before_after_repository.start_attempt(
            analysis.id, analysis.user_id, feature, latest.source_pose_image_id
        )
        return BeforeAfterRetryState(
            feature=feature, status="generating", asset_id=asset.id, just_created=True
        )

    def get_download(self, user_id: uuid.UUID, analysis_id: uuid.UUID) -> DownloadState:
        """Resolve a download request, starting generation on demand (§8.13).

        Raises:
            NotFoundError: No such analysis, or it belongs to someone else.
            ForbiddenError: The analysis exists and is owned by the caller,
                but is not unlocked (payment not confirmed) — the
                application-layer invariant that generation is only ever
                triggered for `is_unlocked = true` analyses (TASK-10.4
                acceptance criteria).
        """
        analysis = self._get_owned_analysis_or_404(user_id, analysis_id)
        if not analysis.is_unlocked:
            raise ForbiddenError("This report has not been unlocked yet.")

        latest_generated = self._report_file_repository.get_latest_generated(analysis_id)
        if latest_generated is not None:
            return DownloadState(status="ready", report_file=latest_generated)

        latest = self._report_file_repository.get_latest(analysis_id)
        if latest is not None and latest.status == "pending":
            return DownloadState(status="pending", report_file=latest)

        pending = self._report_file_repository.create_pending(
            facial_analysis_id=analysis_id, template_version=TEMPLATE_VERSION
        )
        return DownloadState(status="pending", report_file=pending, just_created=True)

    def get_report_photo(self, user_id: uuid.UUID, analysis_id: uuid.UUID) -> tuple[bytes, str]:
        """Return the caller's own originally-uploaded photo for the report page header.

        Gated the same way as `get_download` (ownership + `is_unlocked`) —
        the photo display is part of the paid report experience, not a
        separate resource with its own access rule.

        Raises:
            NotFoundError: No such analysis, it belongs to someone else, or
                the original image row/file is no longer available.
            ForbiddenError: The analysis exists and is owned by the caller
                but is not unlocked yet.
        """
        analysis = self._get_owned_analysis_or_404(user_id, analysis_id)
        if not analysis.is_unlocked:
            raise ForbiddenError("This report has not been unlocked yet.")

        if analysis.pose_capture_set_id is not None:
            # Phase 2 (seven-pose) — there is no single `uploaded_image_id`
            # (`capture_model` seam, CLAUDE.md §3.4.2). Bug fix: this method
            # only ever checked the legacy field, so every Phase 2 report's
            # header photo 404'd unconditionally — mirrors
            # `_build_pose_images_for_pdf`'s already-working Phase 2 lookup,
            # using `FRONT_FACE` as the one representative header photo.
            return self._get_front_face_photo(analysis)

        if analysis.uploaded_image_id is None:
            raise NotFoundError("No photo was found for this report.")
        image = self._image_repository.get_by_id(analysis.uploaded_image_id)
        if image is None or image.storage_reference is None:
            raise NotFoundError("No photo was found for this report.")
        try:
            image_bytes = self._image_storage.read(image.storage_reference)
        except StorageError as exc:
            raise NotFoundError("The original photo is no longer available.") from exc
        return image_bytes, image.mime_type

    def _get_front_face_photo(self, analysis: FacialAnalysis) -> tuple[bytes, str]:
        """The `FRONT_FACE` pose capture, as the Phase 2 equivalent of the
        legacy single `uploaded_image` — same graceful-degradation posture
        as `_build_pose_images_for_pdf` (a missing/unreadable pose is a
        `NotFoundError`, not a 500)."""
        if self._pose_image_repository is None or analysis.pose_capture_set_id is None:
            raise NotFoundError("No photo was found for this report.")
        pose_images = self._pose_image_repository.list_by_capture_set(analysis.pose_capture_set_id)
        front_face = next(
            (
                pose_image
                for pose_image in pose_images
                if pose_image.pose_type == "FRONT_FACE" and pose_image.status == "VALID"
            ),
            None,
        )
        if front_face is None or front_face.storage_reference is None:
            raise NotFoundError("No photo was found for this report.")
        try:
            image_bytes = self._image_storage.read(front_face.storage_reference)
        except StorageError as exc:
            raise NotFoundError("The original photo is no longer available.") from exc
        return image_bytes, front_face.mime_type or "image/jpeg"

    def get_report_feature_photo(
        self, user_id: uuid.UUID, analysis_id: uuid.UUID, feature_key: str
    ) -> bytes:
        """Return a close-up crop of `feature_key`'s region from the caller's
        own uploaded photo, for that feature area's on-screen report section.

        Reuses the same `image_crops.py::build_feature_crops` the PDF has
        used since the post-Phase-10 image-crops change (`CLAUDE.md`
        Project Context) — this is that same crop, exposed for the
        on-screen report too rather than PDF-only. Gated identically to
        `get_report_photo` (ownership + `is_unlocked`); not a separate
        access rule.

        Raises:
            NotFoundError: No such analysis, it belongs to someone else,
                `feature_key` isn't one of the 11 known areas, the original
                image is no longer available, or a crop for this specific
                area couldn't be computed (no face detected, degenerate
                region, etc. — `build_feature_crops` never raises, it just
                omits the key).
            ForbiddenError: The analysis exists and is owned by the caller
                but is not unlocked yet.
        """
        if feature_key not in REQUIRED_FEATURE_KEYS:
            raise NotFoundError("Not a recognized feature area.")

        analysis = self._get_owned_analysis_or_404(user_id, analysis_id)
        if not analysis.is_unlocked:
            raise ForbiddenError("This report has not been unlocked yet.")

        if analysis.pose_capture_set_id is not None:
            # Phase 2 — same bug/fix as `get_report_photo`: no legacy
            # `uploaded_image_id` to crop from. Reuses the same generated
            # derived-evidence "crop" asset the PDF's "Additional Evidence"
            # section already renders (`_build_derived_evidence_for_pdf`),
            # rather than the legacy `image_crops.build_feature_crops`.
            return self._get_derived_feature_crop(analysis, feature_key)

        if analysis.uploaded_image_id is None:
            raise NotFoundError("No photo was found for this report.")
        image = self._image_repository.get_by_id(analysis.uploaded_image_id)
        if image is None or image.storage_reference is None:
            raise NotFoundError("No photo was found for this report.")
        try:
            image_bytes = self._image_storage.read(image.storage_reference)
        except StorageError as exc:
            raise NotFoundError("The original photo is no longer available.") from exc

        crops = build_feature_crops(image_bytes)
        crop_bytes = crops.get(feature_key)
        if crop_bytes is None:
            raise NotFoundError("No image crop is available for this feature area.")
        return crop_bytes

    def _get_derived_feature_crop(self, analysis: FacialAnalysis, feature_key: str) -> bytes:
        """The generated `crop`-type derived asset for `feature_key`, the
        Phase 2 equivalent of the legacy `build_feature_crops` lookup."""
        if self._derived_asset_repository is None:
            raise NotFoundError("No image crop is available for this feature area.")
        assets = self._derived_asset_repository.list_generated_by_analysis(analysis.id)
        crop_asset = next(
            (
                asset
                for asset in assets
                if asset.feature == feature_key
                and asset.asset_type == "crop"
                and asset.storage_reference
            ),
            None,
        )
        if crop_asset is None or not crop_asset.storage_reference:
            raise NotFoundError("No image crop is available for this feature area.")
        try:
            return self._image_storage.read(crop_asset.storage_reference)
        except StorageError as exc:
            raise NotFoundError("The original photo is no longer available.") from exc

    def read_pdf_bytes(self, report_file: ReportFile) -> bytes:
        """Return the stored PDF bytes for an already-`generated` `report_file`.

        Raises:
            RuntimeError: `report_file.storage_reference` is unset despite
                the `generated` state — an invariant violation, not a
                checked business error.
            ReportFileMissingError: The stored PDF could not be read (e.g.
                deleted out-of-band from the storage backend). The row is
                marked `failed` so the next download request triggers a
                fresh generation cycle instead of repeating the same read
                failure (`ARCHITECTURE.md` §10: independently retryable).
        """
        if report_file.storage_reference is None:
            raise RuntimeError(
                f"report_file {report_file.id} is 'generated' but has no storage_reference."
            )
        try:
            return self._storage.read(report_file.storage_reference)
        except StorageError as exc:
            logger.error(
                "Report file %s (storage_reference=%r) could not be read; marking failed "
                "so the next download regenerates it.",
                report_file.id,
                report_file.storage_reference,
                exc_info=True,
            )
            self._report_file_repository.mark_failed(report_file)
            raise ReportFileMissingError(
                "The generated report file is unavailable. Please try downloading again."
            ) from exc

    def render_and_store(self, report_file_id: uuid.UUID, analysis_id: uuid.UUID) -> None:
        """Render the PDF and persist it, transitioning the `report_files` row.

        Meant to run either inline or as a background task (TASK-10.7's
        router wires it as a `BackgroundTasks` callback, mirroring
        `analysis/router.py`'s pipeline pattern). Never raises — a
        rendering/storage failure is caught here and recorded as `failed`
        on the `report_files` row, leaving `facial_analyses` untouched
        (`ARCHITECTURE.md` §10's isolated-failure-domain rule); the
        `report_files` row itself is independently retryable on the next
        download request.
        """
        report_file = self._report_file_repository.get_latest(analysis_id)
        if report_file is None or report_file.id != report_file_id:
            logger.error(
                "Report %s: report_files row %s not found for rendering.",
                analysis_id,
                report_file_id,
            )
            return

        analysis = self._analysis_repository.get_by_id(analysis_id)
        if analysis is None:
            logger.error("Report %s: facial_analyses row vanished before rendering.", analysis_id)
            self._report_file_repository.mark_failed(report_file)
            return

        feature_crops = self._build_feature_crops(analysis)
        pdf_content = self._build_pdf_content(analysis)
        scoring = self._build_scoring_for_pdf(analysis)
        pose_images = self._build_pose_images_for_pdf(analysis)
        derived_evidence = self._build_derived_evidence_for_pdf(analysis)
        before_after = self._build_before_after_for_pdf(analysis)

        try:
            # P2-OBS-003: PDF-generation stage duration.
            with stage_timer(
                logger,
                "pdf_generation",
                analysis_id=analysis.id,
                user_id=analysis.user_id,
                report_file_id=report_file.id,
            ):
                pdf_bytes = generate_report_pdf(
                    report_id=str(analysis.id),
                    generated_at=datetime.now(UTC),
                    schema_version=analysis.schema_version,
                    analysis_content=pdf_content,
                    feature_crops=feature_crops,
                    scoring=scoring,
                    scoring_version=analysis.scoring_version,
                    pose_images=pose_images,
                    derived_evidence=derived_evidence,
                    before_after=before_after,
                )
                storage_reference = self._storage.save(analysis.user_id, analysis.id, pdf_bytes)
        except ReportGenerationError:
            logger.exception("Report %s: PDF rendering failed.", analysis_id)
            record_stage_failure("pdf_generation")
            self._report_file_repository.mark_failed(report_file)
            return
        except Exception:
            logger.exception("Report %s: PDF storage failed.", analysis_id)
            record_stage_failure("pdf_generation")
            self._report_file_repository.mark_failed(report_file)
            return

        self._report_file_repository.mark_generated(
            report_file, storage_reference=storage_reference, file_size_bytes=len(pdf_bytes)
        )

    def _build_pdf_content(self, analysis: FacialAnalysis) -> dict[str, Any] | None:
        """Return the content to render in the PDF — enriched via the local
        Ollama runtime when configured, otherwise the original persisted
        `analysis_content` unchanged.

        Client-directed (2026-08-03): when enrichment succeeds, the richer
        content is also written back to `facial_analyses.analysis_content`
        so the on-screen report matches the detailed PDF (previously
        enrichment was PDF-only and transient). Failures still fall back
        to the original content and never block PDF generation.
        """
        base_content = analysis.analysis_content
        if self._enrichment_client is None:
            return base_content

        # Already enriched (e.g. a prior prefetch) — skip a second LLM pass.
        if _content_looks_enriched(base_content):
            return base_content

        questionnaire_response = self._questionnaire_repository.get_by_id(
            analysis.questionnaire_response_id
        )
        questionnaire_responses = questionnaire_response.responses if questionnaire_response else {}
        enriched = enrich_analysis_content(
            client=self._enrichment_client,
            analysis_content=base_content or {},
            measurements=analysis.measurements,
            questionnaire_responses=questionnaire_responses,
        )
        if enriched is None:
            return base_content

        self._analysis_repository.replace_analysis_content(analysis, enriched)
        logger.info(
            "Report %s: enriched analysis_content persisted for on-screen + PDF.",
            analysis.id,
        )
        return enriched

    def _build_feature_crops(self, analysis: FacialAnalysis) -> dict[str, bytes]:
        """Best-effort per-feature-area photo crops for `analysis` (`image_crops.py`).

        Never raises and never blocks generation — a missing image row, an
        unreadable file, or a landmark-detection failure all just mean the
        PDF renders without images for this report, the same graceful
        degradation every other optional report field already gets
        (`REPORT_TEMPLATE.md` §12).
        """
        try:
            if analysis.uploaded_image_id is None:
                return {}
            image = self._image_repository.get_by_id(analysis.uploaded_image_id)
            if image is None or image.storage_reference is None:
                return {}
            image_bytes = self._image_storage.read(image.storage_reference)
            return build_feature_crops(image_bytes)
        except Exception:
            logger.warning(
                "Report %s: could not build feature-area photo crops; continuing without them.",
                analysis.id,
                exc_info=True,
            )
            return {}

    def _build_scoring_for_pdf(self, analysis: FacialAnalysis) -> dict[str, Any] | None:
        """P2-PDF-001: the same `scoring` shape `GET /reports/{id}` returns
        (`router.py::get_report`) — `None` for a legacy analysis or a Phase 2
        one whose scoring stage hasn't run yet, exactly mirroring that
        endpoint's own `feature_scores is not None` gate so the PDF's score/
        chart values are always identical to the web report's.
        """
        if analysis.feature_scores is None:
            return None
        return {
            "overall_score": (
                float(analysis.overall_score) if analysis.overall_score is not None else None
            ),
            "overall_confidence": analysis.overall_confidence,
            "feature_scores": to_public_view(analysis.feature_scores),
        }

    def _build_pose_images_for_pdf(self, analysis: FacialAnalysis) -> dict[str, bytes]:
        """P2-PDF-002: raw bytes of `analysis`'s validated pose captures,
        keyed by pose type. Never raises and never blocks generation — a
        missing capture set, an unreadable file, or no `pose_image_repository`
        injected all just mean the PDF renders without the pose gallery page,
        the same graceful degradation `_build_feature_crops` already uses.
        """
        if analysis.pose_capture_set_id is None or self._pose_image_repository is None:
            return {}
        try:
            pose_images = self._pose_image_repository.list_by_capture_set(
                analysis.pose_capture_set_id
            )
            result: dict[str, bytes] = {}
            for pose_image in pose_images:
                if pose_image.status != "VALID" or not pose_image.storage_reference:
                    continue
                try:
                    result[pose_image.pose_type] = self._image_storage.read(
                        pose_image.storage_reference
                    )
                except StorageError:
                    logger.warning(
                        "Report %s: could not read pose image %s for the PDF gallery; omitting it.",
                        analysis.id,
                        pose_image.id,
                        exc_info=True,
                    )
            return result
        except Exception:
            logger.warning(
                "Report %s: could not build the pose gallery; continuing without it.",
                analysis.id,
                exc_info=True,
            )
            return {}

    def _build_derived_evidence_for_pdf(
        self, analysis: FacialAnalysis
    ) -> dict[str, list[dict[str, Any]]]:
        """P2-PDF-004: raw bytes of `analysis`'s generated derived assets
        (crops/annotations), grouped by feature. Always additive — an empty
        result is a fully valid state, never a broken-image placeholder.
        """
        if self._derived_asset_repository is None or analysis.pose_capture_set_id is None:
            return {}
        try:
            assets = self._derived_asset_repository.list_generated_by_analysis(analysis.id)
            if not assets:
                return {}
            pose_type_by_id: dict[uuid.UUID, str] = {}
            if self._pose_image_repository is not None:
                pose_images = self._pose_image_repository.list_by_capture_set(
                    analysis.pose_capture_set_id
                )
                pose_type_by_id = {pose_image.id: pose_image.pose_type for pose_image in pose_images}

            by_feature: dict[str, list[dict[str, Any]]] = {}
            for asset in assets:
                if not asset.storage_reference:
                    continue
                try:
                    image_bytes = self._image_storage.read(asset.storage_reference)
                except StorageError:
                    logger.warning(
                        "Report %s: could not read derived asset %s for the PDF; omitting it.",
                        analysis.id,
                        asset.id,
                        exc_info=True,
                    )
                    continue
                by_feature.setdefault(asset.feature, []).append(
                    {
                        "bytes": image_bytes,
                        "asset_type": asset.asset_type,
                        "source_pose": pose_type_by_id.get(asset.source_pose_image_id),
                    }
                )
            return by_feature
        except Exception:
            logger.warning(
                "Report %s: could not build derived evidence for the PDF; continuing without it.",
                analysis.id,
                exc_info=True,
            )
            return {}

    def _build_before_after_for_pdf(self, analysis: FacialAnalysis) -> dict[str, dict[str, Any]]:
        """P2-PDF-005: Before/After image pairs, unlocked-only.

        Gated on `analysis.is_unlocked` here (not just by the caller) so a
        PDF ever rendered for a locked analysis structurally cannot include
        Before/After content, independent of whether any attempt has
        already reached `generated` (`PHASE2_TASKS.md` P2-PDF-005 acceptance
        criteria). Only `generated` attempts with both a readable Before
        (the original pose image) and After (the generated image) are
        included — before/after are always rendered as two separate images
        together, never one without the other (mirrors
        `BeforeAfterPanel.tsx`'s same "if (!entry.before || !entry.after)
        return null" rule).
        """
        if not analysis.is_unlocked or self._before_after_repository is None:
            return {}
        try:
            latest_by_feature = self._before_after_repository.list_latest_by_analysis(analysis.id)
            result: dict[str, dict[str, Any]] = {}
            for feature, asset in latest_by_feature.items():
                if asset.status != "generated" or not asset.generated_storage_reference:
                    continue
                try:
                    after_bytes = self._image_storage.read(asset.generated_storage_reference)
                except StorageError:
                    logger.warning(
                        "Report %s: could not read the After image for Before/After asset %s; "
                        "omitting it from the PDF.",
                        analysis.id,
                        asset.id,
                        exc_info=True,
                    )
                    continue

                before_bytes: bytes | None = None
                if self._pose_image_repository is not None:
                    before_pose_image = self._pose_image_repository.get_by_id(
                        asset.source_pose_image_id
                    )
                    if before_pose_image is not None and before_pose_image.storage_reference:
                        try:
                            before_bytes = self._image_storage.read(
                                before_pose_image.storage_reference
                            )
                        except StorageError:
                            before_bytes = None
                if before_bytes is None:
                    continue

                result[feature] = {
                    "before_bytes": before_bytes,
                    "after_bytes": after_bytes,
                    "label": _BEFORE_AFTER_AI_LABEL,
                }
            return result
        except Exception:
            logger.warning(
                "Report %s: could not build Before/After for the PDF; continuing without it.",
                analysis.id,
                exc_info=True,
            )
            return {}

    def _get_owned_analysis_or_404(
        self, user_id: uuid.UUID, analysis_id: uuid.UUID
    ) -> FacialAnalysis:
        analysis = self._analysis_repository.get_by_id(analysis_id)
        if analysis is None or analysis.user_id != user_id:
            raise NotFoundError("No report was found with that id.")
        return analysis


def _content_looks_enriched(content: dict[str, Any] | None) -> bool:
    """True when most feature areas already carry richer optional fields.

    Used to skip a redundant Ollama enrichment pass when a prior prefetch
    (or an earlier download) already expanded and persisted the content.
    """
    if not content:
        return False
    enriched_count = 0
    for key in REQUIRED_FEATURE_KEYS:
        area = content.get(key)
        if not isinstance(area, dict):
            continue
        if area.get("observations") or area.get("strengths") or area.get("recommendations"):
            enriched_count += 1
    # Require a clear majority so a single stray optional field doesn't
    # short-circuit enrichment for the other ten areas.
    return enriched_count >= (len(REQUIRED_FEATURE_KEYS) // 2 + 1)
