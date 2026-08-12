"""Generated Before/After asset storage key wiring (P2-BA-005,
`PHASE2_ARCHITECTURE.md` §5.2, §15.1).

Mirrors `derived_asset_storage.py::DerivedAssetStorage` — builds the
storage key convention for the `generated/` conceptual namespace on top of
the same backend-agnostic `StorageBackend` abstraction, sharing the images
bucket rather than introducing a new one. Structurally distinct from both
`originals/` (`capture/storage.py`) and `derived/` (`derived_asset_storage.py`)
key prefixes, so a generated asset can never collide with or be mistaken
for either (P2-BA-005 acceptance criteria).
"""

from __future__ import annotations

import uuid

from app.core.storage.base import StorageBackend


def build_generated_asset_key(
    user_id: uuid.UUID, facial_analysis_id: uuid.UUID, feature: str
) -> str:
    """Build a collision-proof, non-guessable storage key for one generated
    Before/After asset, under `generated/{user_id}/{facial_analysis_id}/{feature}/`.
    """
    return f"generated/{user_id}/{facial_analysis_id}/{feature}/{uuid.uuid4()}.png"


class BeforeAfterStorage:
    """Binds the generic `StorageBackend` to the `generated/` key convention."""

    def __init__(self, backend: StorageBackend) -> None:
        self._backend = backend

    def save(
        self, user_id: uuid.UUID, facial_analysis_id: uuid.UUID, feature: str, data: bytes
    ) -> str:
        """Persist `data` under a fresh generated-asset key and return its storage_reference."""
        key = build_generated_asset_key(user_id, facial_analysis_id, feature)
        return self._backend.save(key, data)

    def get_url(self, storage_reference: str) -> str:
        """Return a signed/brokered URL for `storage_reference` — never a
        raw storage key returned to a client (P2-SEC-003's brokered-access
        pattern, applied identically to this new asset category)."""
        return self._backend.get_url(storage_reference)
