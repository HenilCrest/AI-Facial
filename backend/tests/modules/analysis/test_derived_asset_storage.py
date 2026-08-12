"""Tests for `DerivedAssetStorage`/`build_derived_asset_key` (P2-DERIV-004)."""

import uuid

from app.core.storage.base import StorageBackend
from app.modules.analysis.derived_asset_storage import DerivedAssetStorage, build_derived_asset_key


class _FakeBackend(StorageBackend):
    def __init__(self) -> None:
        self.saved: dict[str, bytes] = {}

    def save(self, key: str, data: bytes) -> str:
        self.saved[key] = data
        return key

    def read(self, storage_reference: str) -> bytes:
        return self.saved[storage_reference]

    def get_url(self, storage_reference: str) -> str:
        return f"https://signed.example/{storage_reference}"

    def delete(self, storage_reference: str) -> None:
        self.saved.pop(storage_reference, None)

    def exists(self, storage_reference: str) -> bool:
        return storage_reference in self.saved


class TestBuildDerivedAssetKey:
    def test_key_is_namespaced_and_unique_per_call(self) -> None:
        user_id, analysis_id = uuid.uuid4(), uuid.uuid4()

        key_a = build_derived_asset_key(user_id, analysis_id, "eyes", "crop")
        key_b = build_derived_asset_key(user_id, analysis_id, "eyes", "crop")

        assert key_a.startswith(f"derived/{user_id}/{analysis_id}/eyes/crop/")
        assert key_a.endswith(".png")
        assert key_a != key_b  # fresh random token every call


class TestDerivedAssetStorage:
    def test_save_delegates_to_the_backend_under_the_key_convention(self) -> None:
        backend = _FakeBackend()
        storage = DerivedAssetStorage(backend)
        user_id, analysis_id = uuid.uuid4(), uuid.uuid4()

        reference = storage.save(user_id, analysis_id, "jaw", "annotation", b"png-bytes")

        assert backend.saved[reference] == b"png-bytes"
        assert f"derived/{user_id}/{analysis_id}/jaw/annotation/" in reference

    def test_get_url_delegates_to_the_backend(self) -> None:
        backend = _FakeBackend()
        storage = DerivedAssetStorage(backend)

        url = storage.get_url("derived/some/key.png")

        assert url == "https://signed.example/derived/some/key.png"
