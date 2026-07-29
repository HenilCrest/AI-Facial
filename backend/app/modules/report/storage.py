"""Report-PDF-specific storage key wiring (TASK-10.3, `ARCHITECTURE.md` §4.8).

Builds the storage key naming convention for generated report PDFs on top
of the storage-backend-agnostic abstraction from `core/storage/base.py`
(TASK-3.4), analogous to `upload/storage.py`'s image key convention — so
the concrete backend (Cloudflare R2 vs. local filesystem, Open Item #3)
stays a one-file swap.
"""

import uuid

from app.core.storage.base import StorageBackend


def build_report_key(user_id: uuid.UUID, facial_analysis_id: uuid.UUID) -> str:
    """Build a collision-proof, non-guessable storage key for a report PDF.

    Nested under `reports/{user_id}/{facial_analysis_id}/` for per-user,
    per-analysis organization, with a fresh random token — never the
    `report_files` row's own id, which doesn't exist yet at save time —
    guaranteeing uniqueness and making enumeration of other users' report
    files infeasible (mirrors `upload/storage.py::build_image_key`'s
    acceptance criteria).
    """
    return f"reports/{user_id}/{facial_analysis_id}/{uuid.uuid4()}.pdf"


class ReportStorage:
    """Binds the generic `StorageBackend` to the report-file key convention."""

    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend

    def save(self, user_id: uuid.UUID, facial_analysis_id: uuid.UUID, data: bytes) -> str:
        """Persist `data` under a fresh report key and return its storage_reference."""
        key = build_report_key(user_id, facial_analysis_id)
        return self._backend.save(key, data)

    def get_url(self, storage_reference: str) -> str:
        """Return a URL/path the caller can use to retrieve the stored PDF."""
        return self._backend.get_url(storage_reference)

    def read(self, storage_reference: str) -> bytes:
        """Return the raw PDF bytes previously saved under `storage_reference`."""
        return self._backend.read(storage_reference)
