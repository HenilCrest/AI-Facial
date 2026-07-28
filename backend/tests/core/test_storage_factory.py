"""Unit tests for storage backend selection (Open Item #3, resolved: R2).

Every "unconfigured" case below passes R2 fields explicitly as `None`
constructor kwargs — the only override with high enough precedence to
matter here. `app/db/session.py` calls `load_dotenv()` at import time, so
by the time these tests run, `backend/.env`'s real R2 credentials already
sit in `os.environ`; `_env_file=None` alone would *not* help, since
pydantic-settings still reads `os.environ` regardless. Without the
explicit `None`s, `test_uses_r2_...`'s "credentials are complete" case
would be indistinguishable from "R2 unconfigured" tests accidentally
picking up the real account too.
"""

from app.core.config import Settings
from app.core.storage.factory import get_storage_backend
from app.core.storage.local_storage import LocalFilesystemStorage
from app.core.storage.r2_storage import R2Storage

REQUIRED_SETTINGS = {"database_url": "unused", "session_secret": "unused"}


def _settings(
    r2_account_id: str | None = None,
    r2_access_key_id: str | None = None,
    r2_secret_access_key: str | None = None,
    r2_images_bucket_name: str | None = None,
    r2_reports_bucket_name: str | None = None,
) -> Settings:
    return Settings(
        **REQUIRED_SETTINGS,
        r2_account_id=r2_account_id,
        r2_access_key_id=r2_access_key_id,
        r2_secret_access_key=r2_secret_access_key,
        r2_images_bucket_name=r2_images_bucket_name,
        r2_reports_bucket_name=r2_reports_bucket_name,
    )


def test_falls_back_to_local_filesystem_when_r2_is_unconfigured() -> None:
    settings = _settings()

    backend = get_storage_backend(settings, settings.r2_images_bucket_name)

    assert isinstance(backend, LocalFilesystemStorage)


def test_falls_back_to_local_filesystem_when_account_credentials_are_incomplete() -> None:
    settings = _settings(
        r2_account_id="acc",
        r2_access_key_id="key",
        # r2_secret_access_key deliberately left unset.
        r2_images_bucket_name="images-bucket",
    )

    backend = get_storage_backend(settings, settings.r2_images_bucket_name)

    assert isinstance(backend, LocalFilesystemStorage)


def test_falls_back_to_local_filesystem_when_no_bucket_name_is_passed() -> None:
    settings = _settings(
        r2_account_id="acc",
        r2_access_key_id="key",
        r2_secret_access_key="secret",
        # Neither r2_images_bucket_name nor r2_reports_bucket_name is set.
    )

    backend = get_storage_backend(settings, settings.r2_images_bucket_name)

    assert isinstance(backend, LocalFilesystemStorage)


def test_uses_r2_with_the_passed_bucket_when_account_credentials_are_complete() -> None:
    settings = _settings(
        r2_account_id="acc123",
        r2_access_key_id="key",
        r2_secret_access_key="secret",
        r2_images_bucket_name="images-bucket",
        r2_reports_bucket_name="reports-bucket",
    )

    backend = get_storage_backend(settings, settings.r2_images_bucket_name)

    assert isinstance(backend, R2Storage)
