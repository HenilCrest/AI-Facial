"""Storage backend interface abstraction (ARCHITECTURE.md §4.11, Open Item #3).

Defines the storage-backend-agnostic contract used by the Upload and Report
modules, so the concrete backend (Replit-native filesystem vs. an external
object store) can be swapped without touching calling code (TASK-3.4).
"""

from abc import ABC, abstractmethod


class StorageError(Exception):
    """A storage backend operation failed (I/O or provider error).

    Raised by concrete `StorageBackend` implementations instead of letting
    a backend-specific exception (`OSError`, `botocore.exceptions.ClientError`,
    etc.) leak to callers — so module-level code can catch one type
    regardless of which backend is configured (`ARCHITECTURE.md` §4.11).
    """


class StorageBackend(ABC):
    """Backend-agnostic file storage contract.

    Callers persist the opaque `storage_reference` string this interface
    returns (matching the `storage_reference` column semantics in
    `DATABASE.md` §5.3/§5.6) — never a raw path/URL assumed to belong to a
    specific backend.
    """

    @abstractmethod
    def save(self, key: str, data: bytes) -> str:
        """Persist `data` under `key` and return its storage_reference."""

    @abstractmethod
    def read(self, storage_reference: str) -> bytes:
        """Return the raw bytes previously saved under `storage_reference`."""

    @abstractmethod
    def get_url(self, storage_reference: str) -> str:
        """Return a URL or path a caller can use to retrieve the file."""

    @abstractmethod
    def delete(self, storage_reference: str) -> None:
        """Remove the file at `storage_reference`, if it exists."""

    @abstractmethod
    def exists(self, storage_reference: str) -> bool:
        """Return whether a file exists at `storage_reference`."""
