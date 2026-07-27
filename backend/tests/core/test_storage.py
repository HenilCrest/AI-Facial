"""Unit tests for the local filesystem storage backend (TASK-3.4)."""

from pathlib import Path

import pytest

from app.core.storage.local_storage import LocalFilesystemStorage


def test_save_read_delete_round_trip(tmp_path: Path) -> None:
    storage = LocalFilesystemStorage(tmp_path)

    reference = storage.save("images/user-1/photo.jpg", b"binary-image-data")

    assert storage.exists(reference) is True
    assert storage.read(reference) == b"binary-image-data"

    storage.delete(reference)

    assert storage.exists(reference) is False


def test_get_url_returns_a_resolvable_path(tmp_path: Path) -> None:
    storage = LocalFilesystemStorage(tmp_path)
    reference = storage.save("reports/report-1.pdf", b"%PDF-fake")

    url = storage.get_url(reference)

    assert Path(url).exists()
    assert Path(url).read_bytes() == b"%PDF-fake"


def test_save_creates_nested_directories(tmp_path: Path) -> None:
    storage = LocalFilesystemStorage(tmp_path)

    storage.save("images/user-42/nested/photo.png", b"data")

    assert (tmp_path / "images" / "user-42" / "nested" / "photo.png").exists()


def test_delete_missing_reference_does_not_raise(tmp_path: Path) -> None:
    storage = LocalFilesystemStorage(tmp_path)
    storage.delete("never/existed.jpg")


def test_exists_returns_false_for_missing_reference(tmp_path: Path) -> None:
    storage = LocalFilesystemStorage(tmp_path)
    assert storage.exists("never/existed.jpg") is False


def test_storage_reference_cannot_escape_root(tmp_path: Path) -> None:
    storage = LocalFilesystemStorage(tmp_path)

    with pytest.raises(ValueError):
        storage.save("../escape.txt", b"data")

    with pytest.raises(ValueError):
        storage.read("../../etc/passwd")
