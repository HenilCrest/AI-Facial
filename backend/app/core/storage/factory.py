"""Storage backend selection (Open Item #3, resolved: Cloudflare R2).

Centralizing the choice here — rather than in each module that needs
storage — is what keeps the swap a one-file change: Upload (TASK-7.1) and,
later, Report (TASK-10.3) both go through `get_storage_backend` instead of
importing a concrete backend directly. Each module passes its own R2
bucket name (images vs. reports each get a dedicated bucket), while the
account/API-token credentials are shared.
"""

from app.core.config import Settings
from app.core.storage.base import StorageBackend
from app.core.storage.local_storage import LocalFilesystemStorage
from app.core.storage.r2_storage import R2Storage


def get_storage_backend(settings: Settings, r2_bucket_name: str | None) -> StorageBackend:
    """Return the configured storage backend for `r2_bucket_name`.

    Uses Cloudflare R2 when the account credentials and `r2_bucket_name`
    are all set; otherwise falls back to the local filesystem (local
    development/tests without an R2 account provisioned).

    Args:
        settings: App settings, providing the shared R2 account credentials.
        r2_bucket_name: The calling module's bucket
            (`settings.r2_images_bucket_name` / `settings.r2_reports_bucket_name`).
    """
    if (
        settings.r2_account_id
        and settings.r2_access_key_id
        and settings.r2_secret_access_key
        and r2_bucket_name
    ):
        return R2Storage(
            account_id=settings.r2_account_id,
            access_key_id=settings.r2_access_key_id,
            secret_access_key=settings.r2_secret_access_key,
            bucket_name=r2_bucket_name,
        )
    return LocalFilesystemStorage(settings.local_storage_root)
