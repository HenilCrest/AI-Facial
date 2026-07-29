"""Unit tests for report-PDF storage key wiring (TASK-10.3)."""

import uuid
from pathlib import Path

from app.core.storage.local_storage import LocalFilesystemStorage
from app.modules.report.storage import ReportStorage, build_report_key


class TestBuildReportKey:
    def test_key_is_namespaced_under_user_and_analysis(self) -> None:
        user_id = uuid.uuid4()
        analysis_id = uuid.uuid4()

        key = build_report_key(user_id, analysis_id)

        assert key.startswith(f"reports/{user_id}/{analysis_id}/")
        assert key.endswith(".pdf")

    def test_repeated_calls_never_collide(self) -> None:
        user_id = uuid.uuid4()
        analysis_id = uuid.uuid4()

        keys = {build_report_key(user_id, analysis_id) for _ in range(100)}

        assert len(keys) == 100

    def test_key_does_not_expose_a_guessable_sequence(self) -> None:
        user_id = uuid.uuid4()
        analysis_id = uuid.uuid4()

        first = build_report_key(user_id, analysis_id)
        second = build_report_key(user_id, analysis_id)

        first_token = first.rsplit("/", 1)[-1].removesuffix(".pdf")
        second_token = second.rsplit("/", 1)[-1].removesuffix(".pdf")
        assert uuid.UUID(first_token)
        assert uuid.UUID(second_token)
        assert first_token != second_token


class TestReportStorage:
    def test_save_persists_bytes_under_a_fresh_key(self, tmp_path: Path) -> None:
        backend = LocalFilesystemStorage(tmp_path)
        storage = ReportStorage(backend)
        user_id = uuid.uuid4()
        analysis_id = uuid.uuid4()

        reference = storage.save(user_id, analysis_id, b"%PDF-fake-bytes")

        assert storage.read(reference) == b"%PDF-fake-bytes"
        assert reference.startswith(f"reports/{user_id}/{analysis_id}/")

    def test_get_url_delegates_to_backend(self, tmp_path: Path) -> None:
        backend = LocalFilesystemStorage(tmp_path)
        storage = ReportStorage(backend)
        reference = storage.save(uuid.uuid4(), uuid.uuid4(), b"data")

        url = storage.get_url(reference)

        # `LocalFilesystemStorage.get_url` returns an OS filesystem path
        # (backslash-separated on Windows), not a URL with forward slashes
        # like `reference` — compare the trailing filename token instead of
        # the whole reference string.
        assert reference.rsplit("/", 1)[-1] in url
