"""Default concrete storage implementation for Replit's filesystem.

A working default so the Upload (Phase 7) and Report (Phase 10) modules are
not blocked while Open Item #3 (Replit-native vs. external object store)
remains open (TASK-3.4).
"""

from pathlib import Path

from app.core.storage.base import StorageBackend


class LocalFilesystemStorage(StorageBackend):
    """Stores files on the local filesystem, rooted at a configured directory.

    The `storage_reference` this backend returns is the file's path relative
    to `root` — an opaque string from the caller's perspective, swappable for
    an external object store later without any caller-side change
    (Open Item #3, `ARCHITECTURE.md` §15 item 3).
    """

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def save(self, key: str, data: bytes) -> str:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def read(self, storage_reference: str) -> bytes:
        return self._resolve(storage_reference).read_bytes()

    def get_url(self, storage_reference: str) -> str:
        return str(self._resolve(storage_reference))

    def delete(self, storage_reference: str) -> None:
        self._resolve(storage_reference).unlink(missing_ok=True)

    def exists(self, storage_reference: str) -> bool:
        return self._resolve(storage_reference).exists()

    def _resolve(self, storage_reference: str) -> Path:
        """Resolve `storage_reference` to an absolute path confined to `root`.

        Rejects any reference that would escape `root` (e.g. via `..`
        segments), since this is the last line of defense before a
        filesystem read/write — untrusted input must never reach it
        unvalidated, per `ARCHITECTURE.md` §9.
        """
        path = (self._root / storage_reference).resolve()
        if path != self._root and self._root not in path.parents:
            raise ValueError(f"storage_reference escapes storage root: {storage_reference!r}")
        return path
