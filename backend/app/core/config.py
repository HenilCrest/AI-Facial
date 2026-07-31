"""Application configuration loader (environment variables).

Centralized, typed settings (TASK-3.1) covering every variable in
`.env.example` (`ARCHITECTURE.md` §9/§11) plus the operational knobs later
Phase 3 tasks need (log level, CORS origins, rate-limit thresholds).
"""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed, app-wide configuration loaded once from the environment."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Required now: DATABASE_URL backs the already-built database layer
    # (TASK-2.1); SESSION_SECRET signs the session primitives this same
    # phase introduces (TASK-3.7).
    database_url: str
    session_secret: str

    # Represented per the `.env.example` contract, but their owning phases
    # (Payment: Phase 9, AI layer: Phase 8) haven't been built yet and their
    # external credentials aren't provisioned (Open Items #2/#8) — so these
    # stay optional rather than failing startup today.
    stripe_secret_key: str | None = None
    stripe_webhook_secret: str | None = None
    llm_runtime_url: str | None = None
    # TASK-8.6 checkpoint. The sole generative backend for both the core
    # Analysis pipeline and Report enrichment (Gemini removed 2026-07-30,
    # see `analysis/ai/llm_factory.py` and `report/enrichment.py`).
    # Client-directed change (2026-07-31): llama3.2:3b — benchmarked
    # head-to-head against qwen2.5vl:3b and llama3.2:1b on this exact
    # laptop and chosen for the best descriptive-quality/speed/memory
    # balance (see `analysis/ai/llm_client.py` module docstring for the
    # full comparison). Tunable here without a code change.
    llm_model_name: str = "llama3.2:3b"

    # Logging (TASK-3.2).
    log_level: str = "INFO"

    # CORS (TASK-3.9) — comma-separated list of allowed frontend origins.
    cors_allowed_origins: list[str] = ["http://localhost:3001"]

    # Rate limiting (TASK-3.8). Conservative defaults per `ARCHITECTURE.md`
    # §9; exact thresholds are unconfirmed (`API_SPEC.md` §16 item 3) and
    # tunable here without a code change.
    rate_limit_analysis_max_requests: int = 5
    rate_limit_analysis_window_seconds: int = 60
    rate_limit_checkout_max_requests: int = 10
    rate_limit_checkout_window_seconds: int = 60

    # Payment (Phase 9). Frontend origin Stripe redirects back to after
    # checkout (TASK-9.3); defaults to the local Next.js dev server, matching
    # `cors_allowed_origins`' default.
    frontend_base_url: str = "http://localhost:3001"
    # 🔵 Report unlock price: no source document (BRD/PRD/API_SPEC) confirms
    # an exact amount — a genuine gap, not an oversight (CLAUDE.md §3.2 "on
    # silence"). A conservative placeholder is used, tunable here without a
    # code change, matching the treatment of other unconfirmed thresholds
    # (`rate_limit_*` above); confirm the real price before launch.
    report_unlock_amount_cents: int = 1999
    report_unlock_currency: str = "USD"

    # File storage (TASK-3.4) — local filesystem root used as the fallback
    # storage backend when Cloudflare R2 isn't configured (e.g. local dev).
    local_storage_root: str = "var/storage"

    # Cloudflare R2 object storage (Open Item #3, resolved: R2 chosen over
    # Replit-native storage for its free tier and private-by-default access
    # model). One R2 API token's credentials are shared across buckets;
    # each module gets its own bucket (images now, reports in Phase 10) so
    # the two kinds of files can't collide and can be managed/cleared
    # independently. See `core/storage/factory.py`. All optional so local
    # dev/tests work without a real R2 account provisioned.
    r2_account_id: str | None = None
    r2_access_key_id: str | None = None
    r2_secret_access_key: str | None = None
    r2_images_bucket_name: str | None = None
    r2_reports_bucket_name: str | None = None

    # Report Module content-enrichment layer (`report/enrichment.py`) —
    # expands the core pipeline's terse summaries into richer PDF-only
    # content. Runs as a background task (PDF render), so its timing isn't
    # bound by the core pipeline's 30-60s target. Client-directed change
    # (2026-07-30): Gemini removed — always the self-hosted Ollama runtime
    # now (`llm_runtime_url`/`llm_model_name`), or skipped entirely when
    # `llm_runtime_url` is unset.
    #
    # Needs more time than the core pipeline's LLMClient default (180s) —
    # its prompt asks for more content per feature area, which measurably
    # takes longer on CPU-only hardware (confirmed live, 2026-07-30).
    # Always a background task, so the extra headroom is free.
    report_enrichment_ollama_timeout_seconds: float = 300.0
    # `analysis/ai/llm_client.py::DEFAULT_NUM_PREDICT` (400) is sized for
    # the core pipeline's single-short-phrase-per-area summaries. The
    # enrichment prompt asks for a bit more per area (observations,
    # strengths, weaknesses, recommendations, confidence) — confirmed via
    # live testing (2026-07-30) that too-low a cap truncates the local
    # model's JSON output mid-response, silently discarding the richer
    # content and falling back to the unenriched original.
    report_enrichment_ollama_num_predict: int = 1200

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide `Settings` singleton (constructed once, cached)."""
    return Settings()  # type: ignore[call-arg]
