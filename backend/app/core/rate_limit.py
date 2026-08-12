"""Rate limiting for LLM invocation and checkout-session creation (ARCHITECTURE.md §9).

A generic, per-route-configurable limiter (TASK-3.8), applied later to
`POST /api/v1/analysis` (TASK-8.12) and `POST /api/v1/payments/checkout`
(TASK-9.3). Thresholds are read from `Settings` (TASK-3.1) rather than
hardcoded, since exact values are unconfirmed (`API_SPEC.md` §16 item 3).
"""

import time
from collections import defaultdict
from collections.abc import Callable

from fastapi import Request

from app.core.config import Settings
from app.core.exceptions import RateLimitedError


class InMemoryRateLimiter:
    """Fixed-window rate limiter, keyed by caller identity (e.g. client IP).

    In-process only, matching the single-deployable-unit MVP
    (`ARCHITECTURE.md` §2). A shared store (e.g. Redis) is a future scaling
    concern (`ARCHITECTURE.md` §12), not built here.
    """

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> None:
        """Raise `RateLimitedError` if `key` has exceeded the limit this window."""
        now = time.monotonic()
        window_start = now - self._window_seconds
        hits = self._hits[key]
        while hits and hits[0] < window_start:
            hits.pop(0)
        if len(hits) >= self._max_requests:
            raise RateLimitedError()
        hits.append(now)


def rate_limit_dependency(limiter: InMemoryRateLimiter) -> Callable[[Request], None]:
    """Build a FastAPI dependency enforcing `limiter` against the caller's IP."""

    def _check_rate_limit(request: Request) -> None:
        client_key = request.client.host if request.client else "unknown"
        limiter.check(client_key)

    return _check_rate_limit


def get_analysis_rate_limiter(settings: Settings) -> InMemoryRateLimiter:
    """Build the rate limiter for `POST /api/v1/analysis` (TASK-8.12)."""
    return InMemoryRateLimiter(
        max_requests=settings.rate_limit_analysis_max_requests,
        window_seconds=settings.rate_limit_analysis_window_seconds,
    )


def get_checkout_rate_limiter(settings: Settings) -> InMemoryRateLimiter:
    """Build the rate limiter for `POST /api/v1/payments/checkout` (TASK-9.3)."""
    return InMemoryRateLimiter(
        max_requests=settings.rate_limit_checkout_max_requests,
        window_seconds=settings.rate_limit_checkout_window_seconds,
    )


def get_pose_upload_rate_limiter(settings: Settings) -> InMemoryRateLimiter:
    """Build the rate limiter for `PUT .../capture-sets/{id}/poses/{poseType}` (P2-API-011).

    Mechanism-only per `PHASE2_TASKS.md` P2-API-011 — the threshold is read
    from `Settings`, never hardcoded here, and no production value is
    asserted by this task (BLK-19 remains open). Start Analysis's Phase 2
    path needs no separate limiter; it already shares
    `get_analysis_rate_limiter` via the unchanged `POST /analysis` route.
    """
    return InMemoryRateLimiter(
        max_requests=settings.rate_limit_pose_upload_max_requests,
        window_seconds=settings.rate_limit_pose_upload_window_seconds,
    )


def get_before_after_retry_rate_limiter(settings: Settings) -> InMemoryRateLimiter:
    """Build the rate limiter for `POST .../before-after/{feature}/retry` (P2-BA-010).

    Bounds repeated-generation abuse against a compute/cost-bearing
    pipeline, per `PHASE2_API_SPEC.md` §32's recommendation.
    """
    return InMemoryRateLimiter(
        max_requests=settings.rate_limit_before_after_retry_max_requests,
        window_seconds=settings.rate_limit_before_after_retry_window_seconds,
    )
