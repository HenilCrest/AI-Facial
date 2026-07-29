"""Report file repository (TASK-10.1).

The only code path that touches the `report_files` table directly
(`DATABASE.md` §5.6) — the service layer never issues raw SQLAlchemy
queries against it itself, matching the established pattern in every
other module's repository (e.g. `payment/repository.py`).
"""

import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.db.models.report_file import ReportFile


class ReportFileRepository:
    """Data access for the `report_files` table."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_pending(self, facial_analysis_id: uuid.UUID, template_version: str) -> ReportFile:
        """Persist a new `pending` report file row, ahead of rendering.

        Always an insert, never an update — a retried/re-triggered
        generation creates a new row rather than reusing an earlier
        `pending`/`failed` one, matching `DATABASE.md` §5.6 Notes
        ("multiple rows per analysis are expected: a failed render can be
        retried without disturbing the underlying analysis content").
        """
        report_file = ReportFile(
            facial_analysis_id=facial_analysis_id,
            template_version=template_version,
            status="pending",
        )
        self._db.add(report_file)
        self._db.flush()
        return report_file

    def mark_generated(
        self, report_file: ReportFile, storage_reference: str, file_size_bytes: int
    ) -> ReportFile:
        """Transition `pending -> generated`, recording the stored artifact."""
        report_file.storage_reference = storage_reference
        report_file.file_size_bytes = file_size_bytes
        report_file.generated_at = datetime.now()
        report_file.status = "generated"
        self._db.flush()
        return report_file

    def mark_failed(self, report_file: ReportFile) -> ReportFile:
        """Transition `pending -> failed` (rendering or storage error).

        Never touches `facial_analyses` — a failed render is independently
        retryable without re-running computer vision or the LLM
        (`ARCHITECTURE.md` §10).
        """
        report_file.status = "failed"
        self._db.flush()
        return report_file

    def get_latest_generated(self, facial_analysis_id: uuid.UUID) -> ReportFile | None:
        """Return the most recent `generated` file for `facial_analysis_id`, if any.

        Uses the `(facial_analysis_id, created_at DESC)` composite index
        (`DATABASE.md` §5.6/§9) — "fetching the most recent successfully
        generated PDF for a given analysis".
        """
        return (
            self._db.query(ReportFile)
            .filter(
                ReportFile.facial_analysis_id == facial_analysis_id,
                ReportFile.status == "generated",
            )
            .order_by(ReportFile.created_at.desc())
            .first()
        )

    def get_latest(self, facial_analysis_id: uuid.UUID) -> ReportFile | None:
        """Return the most recent row for `facial_analysis_id` regardless of status.

        Used to detect an in-progress (`pending`) generation so the
        download endpoint can return `202` instead of starting a second,
        redundant generation (§8.13).
        """
        return (
            self._db.query(ReportFile)
            .filter(ReportFile.facial_analysis_id == facial_analysis_id)
            .order_by(ReportFile.created_at.desc())
            .first()
        )
