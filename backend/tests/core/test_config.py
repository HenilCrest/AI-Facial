"""Unit tests for the application settings loader (TASK-3.1).

`tests/conftest.py` imports `app.db.session`, which calls `load_dotenv()` at
module scope — so by the time these tests run, developer-local `.env`
values (e.g. a real `SESSION_SECRET`) are already sitting in `os.environ`.
Every test here explicitly clears the vars it cares about via `monkeypatch`
so it exercises `Settings` in isolation from whatever the local `.env`
happens to contain.
"""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

_OPTIONAL_ENV_VARS = (
    "STRIPE_SECRET_KEY",
    "STRIPE_WEBHOOK_SECRET",
    "LLM_RUNTIME_URL",
)
_REQUIRED_ENV_VARS = ("DATABASE_URL", "SESSION_SECRET")


@pytest.fixture(autouse=True)
def _clear_ambient_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (*_OPTIONAL_ENV_VARS, *_REQUIRED_ENV_VARS, "CORS_ALLOWED_ORIGINS"):
        monkeypatch.delenv(var, raising=False)


def test_settings_loads_from_explicit_values() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+psycopg://user:pass@localhost/db",
        session_secret="a-secret",
    )
    assert settings.database_url == "postgresql+psycopg://user:pass@localhost/db"
    assert settings.session_secret == "a-secret"


def test_settings_optional_fields_default_to_none() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+psycopg://user:pass@localhost/db",
        session_secret="a-secret",
    )
    assert settings.stripe_secret_key is None
    assert settings.stripe_webhook_secret is None
    assert settings.llm_runtime_url is None


def test_settings_missing_required_field_fails_fast() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql+psycopg://user:pass@localhost/db")  # type: ignore[call-arg]


def test_settings_cors_origins_parsed_from_comma_separated_string() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+psycopg://user:pass@localhost/db",
        session_secret="a-secret",
        cors_allowed_origins="http://localhost:3001, https://example.com",  # type: ignore[arg-type]
    )
    assert settings.cors_allowed_origins == ["http://localhost:3001", "https://example.com"]


def test_settings_rate_limit_defaults_are_conservative() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url="postgresql+psycopg://user:pass@localhost/db",
        session_secret="a-secret",
    )
    assert settings.rate_limit_analysis_max_requests > 0
    assert settings.rate_limit_checkout_max_requests > 0
