"""Unit tests for image storage key wiring (TASK-7.1)."""

import uuid
from pathlib import Path

from app.core.storage.local_storage import LocalFilesystemStorage
from app.modules.upload.storage import ImageStorage, build_image_key


class TestBuildImageKey:
    def test_key_is_namespaced_under_the_owning_user(self) -> None:
        user_id = uuid.uuid4()

        key = build_image_key(user_id, "image/jpeg")

        assert key.startswith(f"images/{user_id}/")
        assert key.endswith(".jpg")

    def test_repeated_calls_never_collide(self) -> None:
        user_id = uuid.uuid4()

        keys = {build_image_key(user_id, "image/png") for _ in range(100)}

        assert len(keys) == 100

    def test_key_does_not_expose_a_guessable_sequence(self) -> None:
        """Two keys for the same user shouldn't differ by an incrementing id."""
        user_id = uuid.uuid4()

        first = build_image_key(user_id, "image/jpeg")
        second = build_image_key(user_id, "image/jpeg")

        first_token = first.split("/")[-1]
        second_token = second.split("/")[-1]
        assert uuid.UUID(first_token.removesuffix(".jpg"))
        assert uuid.UUID(second_token.removesuffix(".jpg"))
        assert first_token != second_token


class TestImageStorage:
    def test_save_persists_bytes_under_a_fresh_key(self, tmp_path: Path) -> None:
        backend = LocalFilesystemStorage(tmp_path)
        storage = ImageStorage(backend)
        user_id = uuid.uuid4()

        reference = storage.save(user_id, "image/webp", b"fake-image-bytes")

        assert backend.read(reference) == b"fake-image-bytes"
        assert reference.startswith(f"images/{user_id}/")
