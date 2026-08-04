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
from datetime import UTC, datetime
from typing import Any

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.storage.base import StorageBackend, StorageError
from app.db.models.facial_analysis import FacialAnalysis
from app.db.models.report_file import ReportFile
from app.modules.analysis.ai.schema import REQUIRED_FEATURE_KEYS
from app.modules.analysis.repository import FacialAnalysisRepository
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

    def list_reports(
        self, user_id: uuid.UUID, page: int, page_size: int
    ) -> tuple[list[FacialAnalysis], int]:
        """List the caller's own analyses for the dashboard (§8.11)."""
        return self._analysis_repository.list_by_user(user_id, page, page_size)

    def count_unlocked_reports(self, user_id: uuid.UUID) -> int:
        """Unlocked-report count for dashboard summary cards."""
        return self._analysis_repository.count_unlocked_by_user(user_id)

    def get_report_detail(self, user_id: uuid.UUID, analysis_id: uuid.UUID) -> FacialAnalysis:
        """Fetch the caller's own analysis for `GET /api/v1/reports/{id}` (§8.12).

        Raises:
            NotFoundError: No such analysis, or it belongs to someone else.
        """
        return self._get_owned_analysis_or_404(user_id, analysis_id)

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

        image = self._image_repository.get_by_id(analysis.uploaded_image_id)
        if image is None:
            raise NotFoundError("No photo was found for this report.")
        try:
            image_bytes = self._image_storage.read(image.storage_reference)
        except StorageError as exc:
            raise NotFoundError("The original photo is no longer available.") from exc
        return image_bytes, image.mime_type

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

        image = self._image_repository.get_by_id(analysis.uploaded_image_id)
        if image is None:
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

        try:
            pdf_bytes = generate_report_pdf(
                report_id=str(analysis.id),
                generated_at=datetime.now(UTC),
                schema_version=analysis.schema_version,
                analysis_content=pdf_content,
                feature_crops=feature_crops,
            )
            storage_reference = self._storage.save(analysis.user_id, analysis.id, pdf_bytes)
        except ReportGenerationError:
            logger.exception("Report %s: PDF rendering failed.", analysis_id)
            self._report_file_repository.mark_failed(report_file)
            return
        except Exception:
            logger.exception("Report %s: PDF storage failed.", analysis_id)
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
        questionnaire_responses = (
            questionnaire_response.responses if questionnaire_response else {}
        )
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
            image = self._image_repository.get_by_id(analysis.uploaded_image_id)
            if image is None:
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
