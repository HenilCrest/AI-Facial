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

    model_config = SettingsConfigDict(
        env_file=".env",
        # Local Windows editors often save `.env` as cp1252 (em dashes, etc.).
        env_file_encoding="cp1252",
        extra="ignore",
    )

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

    # Optional hosted-API narrative-generation backend, config-gated and
    # OFF by default — self-hosted Ollama remains the production default
    # per `analysis/ai/llm_client.py`'s confirmed "never a paid hosted
    # API" direction (`ARCHITECTURE.md` §8). Setting `llm_use_hosted_api`
    # true in a specific deployment's `.env` is an explicit, per-deployment
    # operational choice — it does NOT resolve register BLK-02 (AI-service
    # client alignment, `PHASE2_TASKS.md` §25), which stays open regardless
    # of this flag's value and still needs client/product-owner sign-off
    # before this becomes the default production path.
    #
    # Any provider that speaks the same `POST {base_url}/chat/completions`
    # wire format (OpenAI-chat-completions-compatible — DeepSeek and OpenAI
    # itself both qualify) can be swapped in by changing
    # `llm_hosted_api_base_url`/`llm_hosted_api_key`/`llm_hosted_model_name`
    # together, no code change. Gemini's native API is NOT wire-compatible
    # with this format and would need its own client
    # (`analysis/ai/hosted_llm_client.py`), not just new env values.
    llm_use_hosted_api: bool = False
    llm_hosted_api_key: str | None = None
    llm_hosted_api_base_url: str = "https://api.deepseek.com"
    # Confirmed live against the real API (2026-08-06): model IDs are
    # case-sensitive and lowercase-hyphenated — "DeepSeek-V4-Flash" 400s
    # with "The supported API model names are deepseek-v4-pro or
    # deepseek-v4-flash". "deepseek-chat" (the older, previously-documented
    # ID) was superseded before this was verified live; use whichever ID
    # DeepSeek's own error message/docs confirm if this changes again.
    llm_hosted_model_name: str = "deepseek-v4-flash"
    # Hosted-API timeout budget — distinct from `DEFAULT_TIMEOUT_SECONDS`/
    # `report_enrichment_ollama_timeout_seconds` below, which are sized for
    # ~4-5 tokens/sec CPU-only local Ollama inference (180s/900s). Live
    # measurement against DeepSeek (2026-08-08, deepseek-v4-flash, thinking
    # disabled): ~100 tokens/sec — a core-stage response (~130-400 tokens)
    # completes in a few seconds, and a full 11-area enrichment response
    # (~2700-2900 completion tokens) completes in ~27s. These stay a
    # ceiling with generous headroom over that measured baseline, not the
    # expected duration — sized so a genuine hang/outage on the hosted path
    # fails fast (and retries/falls back) in well under a minute instead of
    # the user waiting toward the Ollama-sized 180s/900s ceiling.
    llm_hosted_timeout_seconds: float = 60.0
    report_enrichment_hosted_timeout_seconds: float = 120.0

    # Logging (TASK-3.2).
    log_level: str = "INFO"

    # CORS (TASK-3.9) — comma-separated list of allowed frontend origins.
    cors_allowed_origins: list[str] = ["http://localhost:3001"]

    # Session cookie `Secure` flag. Must be `false` for local HTTP so the
    # browser will store the cookie; set `true` in production (HTTPS).
    # Pair the frontend `NEXT_PUBLIC_API_BASE_URL` host with the page host
    # (`localhost` with `localhost`, never mix `localhost` and `127.0.0.1`)
    # or SameSite=Lax will treat the cookie as cross-site and drop it.
    session_cookie_secure: bool = False

    # Rate limiting (TASK-3.8). Conservative defaults per `ARCHITECTURE.md`
    # §9; exact thresholds are unconfirmed (`API_SPEC.md` §16 item 3) and
    # tunable here without a code change.
    rate_limit_analysis_max_requests: int = 5
    rate_limit_analysis_window_seconds: int = 60
    rate_limit_checkout_max_requests: int = 10
    rate_limit_checkout_window_seconds: int = 60
    # Phase 2 pose upload (P2-API-011, `PHASE2_API_SPEC.md` §32). Mechanism-only:
    # BLK-19 leaves the production threshold unresolved for both Phase 1 and
    # Phase 2, so this default is the same kind of conservative, tunable
    # placeholder as `rate_limit_analysis_max_requests` above — not a
    # confirmed production value. `POST /analysis`'s Phase 2 path needs no
    # new setting; it shares `rate_limit_analysis_*` unchanged (§32).
    rate_limit_pose_upload_max_requests: int = 20
    rate_limit_pose_upload_window_seconds: int = 60
    # Phase 10 Before/After retry (P2-BA-010, `PHASE2_API_SPEC.md` §20.3/§32:
    # "🔵 recommended rate limit"). Same conservative, tunable-without-code-
    # change treatment as the other `rate_limit_*` settings above — no
    # production threshold is confirmed by any source document.
    rate_limit_before_after_retry_max_requests: int = 10
    rate_limit_before_after_retry_window_seconds: int = 60

    # Phase 4 pose/image-quality validation (P2-VAL-004/005, PHASE2_TASKS.md
    # §10). Mechanism-only: BLK-06 leaves the production pose-angle/blur/
    # lighting/framing/region-visibility thresholds unresolved pending
    # calibration against a labeled dataset (P2-VAL-CAL-001) — same
    # conservative, tunable-without-code-change treatment as rate_limit_*
    # above, not confirmed production values. Defaults are sized against
    # this repo's own synthetic-face test fixture
    # (tests/modules/analysis/cv/conftest.py::make_synthetic_face_bytes),
    # not a calibration dataset.
    pose_validation_sharpness_min_variance: float = 30.0
    pose_validation_lighting_min_mean_luma: float = 40.0
    pose_validation_lighting_max_mean_luma: float = 215.0
    pose_validation_lighting_max_side_luma_ratio: float = 2.2
    pose_validation_min_face_height_frac: float = 0.12
    pose_validation_max_face_height_frac: float = 0.92
    pose_validation_min_face_width_frac: float = 0.10
    pose_validation_max_face_width_frac: float = 0.95
    pose_validation_min_eye_span_frac: float = 0.015
    pose_validation_frontal_max_yaw_offset: float = 0.15
    pose_validation_angle45_min_yaw_offset: float = 0.08
    # Upper bound widened from 0.35 → 0.50 after real LEFT_45 / RIGHT_45
    # photos (including this repo's dummy-poses set) measured yaw ≈ 0.36 —
    # just above the old ceiling — and were falsely rejected as
    # `pose_specific_regions_visible` despite a correct halfway turn.
    pose_validation_angle45_max_yaw_offset: float = 0.50
    pose_validation_profile_min_yaw_offset: float = 0.20

    # Cross-slot duplicate-photo and cross-pose face-identity-consistency
    # checks (added on top of the original Phase 4 pipeline). Same
    # mechanism-only, tunable-without-code-change treatment as the
    # `pose_validation_*` block above: no calibration dataset exists for
    # these either, so these are uncalibrated defaults sized only against
    # this repo's synthetic-face test fixture, not confirmed production
    # values.
    # - `pose_validation_duplicate_hash_max_distance`: max Hamming distance
    #   (out of a 256-bit perceptual average-hash) below which two pose
    #   submissions are treated as the same underlying photo.
    # - `pose_validation_identity_max_ratio_deviation`: max allowed
    #   relative deviation between two same-pose-family landmark-ratio
    #   identity signatures before they're treated as different people.
    pose_validation_duplicate_hash_max_distance: int = 8
    pose_validation_identity_max_ratio_deviation: float = 0.12

    # Phase 5 multi-pose analysis pipeline (P2-CV-003/005/007,
    # `PHASE2_TASKS.md` §11). Mechanism-only, same "tunable, not confirmed
    # production value" treatment as `pose_validation_*` above:
    # - `cv_single_pose_exception_policy`: BLK-22 (single-pose CV
    #   exception handling) is explicitly undecided — `graceful_degrade`
    #   is the architecture doc's own 🔵 proposed (not confirmed)
    #   direction, kept swappable to `fail_analysis` without a code change
    #   once BLK-22 resolves.
    # - `cv_fusion_disagreement_relative_threshold`: BLK-15 (cross-view
    #   disagreement thresholds) is unresolved; this only flags
    #   `cross_view_agreement.disagreement_detected` (a boolean signal the
    #   architecture doc explicitly wants recorded even before BLK-15
    #   resolves, §9) — it never blends/fuses values, which stays
    #   unimplemented pending BLK-16 (see `analysis/fusion.py`).
    cv_single_pose_exception_policy: str = "graceful_degrade"
    cv_fusion_disagreement_relative_threshold: float = 0.25

    # Phase 6 scoring engine (P2-SCORE-002, `PHASE2_TASKS.md` §12).
    # Mechanism-only, same "tunable, not a confirmed production value"
    # treatment as `cv_*` above: the methodology-level per-feature
    # numerically-scorable determination (register `BLK-11`) is a
    # research/product decision `P2-SCORE-CAL-002` is responsible for
    # producing, not this codebase. Empty by default — see
    # `scoring_status.determine_eligibility` for why that is the only
    # honest default pending that calibration work, not a claim that
    # every feature is confirmed scorable.
    scoring_structurally_non_scorable_features: list[str] = []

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
    # expands the core pipeline's terse summaries into richer on-screen +
    # PDF fields at render time. Prefetch after payment (pipeline complete)
    # runs this in the background so Download is usually instant; keep the
    # default on so reports are detailed. Set false only when you need the
    # absolute fastest PDF and accept terse summaries.
    report_enrichment_enabled: bool = True
    #
    # Needs much more time than the core pipeline's LLMClient default
    # (180s) — its prompt asks for far more content per feature area.
    # Confirmed live (2026-08-04): at ~4-5 tokens/sec on this CPU-only
    # hardware (measured throughput, see CLAUDE.md), generating the full
    # richer per-area detail (observations/strengths/weaknesses/
    # recommendations x 11 areas) realistically takes several minutes,
    # not seconds — 240s was measured to reliably time out on both the
    # initial attempt and its retry. Raised to 900s: this step only ever
    # runs in the background (prefetch after payment, or best-effort
    # during on-demand PDF render) and never blocks the user-facing
    # Download click, so a long ceiling here costs nothing but worst-case
    # background CPU time.
    report_enrichment_ollama_timeout_seconds: float = 900.0
    # `analysis/ai/llm_client.py::DEFAULT_NUM_PREDICT` (400) is sized for
    # the core pipeline's single-short-phrase-per-area summaries. The
    # enrichment prompt asks for more per area (observations, strengths,
    # weaknesses, recommendations, confidence) — confirmed via live
    # testing (2026-07-30) that too-low a cap truncates the local model's
    # JSON output mid-response, silently discarding the richer content
    # and falling back to the unenriched original. Raised from 2000 to
    # 3200 to fit the longer per-area detail target (see enrichment.py)
    # across all 11 areas without truncating.
    report_enrichment_ollama_num_predict: int = 3200
    # Hosted-API output-token cap — distinct from `report_enrichment_ollama_
    # num_predict` above. Live E2E run (2026-08-08, deepseek-v4-flash):
    # the model's enrichment response hit the shared 3200-token cap mid-
    # string, producing invalid/truncated JSON on the first attempt
    # (`InvalidEnrichmentResponseError: ... Unterminated string`) — this
    # forced the mandatory retry and roughly doubled the enrichment
    # stage's wall time (66.8s instead of ~30s) for no content-quality
    # gain. DeepSeek's per-token cost is cheap relative to the retry it
    # avoids (~100 tokens/sec measured), so this stays generous rather
    # than tightly tuned like the Ollama value above.
    report_enrichment_hosted_num_predict: int = 4096

    @field_validator(
        "cors_allowed_origins", "scoring_structurally_non_scorable_features", mode="before"
    )
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide `Settings` singleton (constructed once, cached)."""
    return Settings()  # type: ignore[call-arg]
