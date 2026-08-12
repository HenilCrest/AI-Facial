"""Derived-asset storage key wiring (P2-DERIV-004, `PHASE2_ARCHITECTURE.md` §5.2).

Mirrors `capture/storage.py::PoseImageStorage` — builds the storage key
convention for Phase 2 derived evidence (crops/annotations) on top of the
same backend-agnostic `StorageBackend` abstraction, sharing the existing
`r2_images_bucket_name` bucket rather than introducing a new one (§5.2's
`derived/` conceptual namespace is a key prefix, not a separate bucket;
final R2 key-naming conventions are explicitly left as Phase 2
implementation work by that section).
"""

import uuid

from app.core.storage.base import StorageBackend


def build_derived_asset_key(
    user_id: uuid.UUID, facial_analysis_id: uuid.UUID, feature: str, asset_type: str
) -> str:
    """Build a collision-proof, non-guessable storage key for one derived asset.

    Nested under `derived/{user_id}/{facial_analysis_id}/{feature}/{asset_type}/`
    so every generated crop/annotation for an analysis is grouped per
    feature and asset type, with a fresh random token guaranteeing
    uniqueness — mirrors `capture/storage.py::build_pose_image_key`'s
    reasoning. Always a `.png` (`cv/derived_evidence.py`'s only output format).
    """
    return f"derived/{user_id}/{facial_analysis_id}/{feature}/{asset_type}/{uuid.uuid4()}.png"


class DerivedAssetStorage:
    """Binds the generic `StorageBackend` to the derived-asset key convention."""

    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend

    def save(
        self,
        user_id: uuid.UUID,
        facial_analysis_id: uuid.UUID,
        feature: str,
        asset_type: str,
        data: bytes,
    ) -> str:
        """Persist `data` under a fresh derived-asset key and return its storage_reference."""
        key = build_derived_asset_key(user_id, facial_analysis_id, feature, asset_type)
        return self._backend.save(key, data)

    def get_url(self, storage_reference: str) -> str:
        """Return a signed/brokered URL for `storage_reference` (P2-DERIV-004:
        never a raw `storage_reference` is returned to a client)."""
        return self._backend.get_url(storage_reference)
