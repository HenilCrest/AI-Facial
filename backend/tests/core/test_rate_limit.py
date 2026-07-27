"""Unit tests for the rate-limiting dependency (TASK-3.8)."""

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import RateLimitedError, register_exception_handlers
from app.core.rate_limit import InMemoryRateLimiter, rate_limit_dependency


def test_under_limit_requests_pass() -> None:
    limiter = InMemoryRateLimiter(max_requests=3, window_seconds=60)

    limiter.check("client-a")
    limiter.check("client-a")
    limiter.check("client-a")


def test_over_limit_request_raises_rate_limited_error() -> None:
    limiter = InMemoryRateLimiter(max_requests=2, window_seconds=60)

    limiter.check("client-a")
    limiter.check("client-a")

    with pytest.raises(RateLimitedError):
        limiter.check("client-a")


def test_limit_is_tracked_independently_per_key() -> None:
    limiter = InMemoryRateLimiter(max_requests=1, window_seconds=60)

    limiter.check("client-a")
    limiter.check("client-b")  # different key — must not be blocked


@pytest.fixture()
def app() -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)
    limiter = InMemoryRateLimiter(max_requests=1, window_seconds=60)

    @application.get("/limited", dependencies=[Depends(rate_limit_dependency(limiter))])
    def _limited() -> dict[str, bool]:
        return {"ok": True}

    return application


def test_exceeding_limit_returns_429_via_exception_handler(app: FastAPI) -> None:
    client = TestClient(app)

    first = client.get("/limited")
    second = client.get("/limited")

    assert first.status_code == 200
    assert second.status_code == 429
    body = second.json()
    assert body["success"] is False
    assert isinstance(body["errors"], list)
